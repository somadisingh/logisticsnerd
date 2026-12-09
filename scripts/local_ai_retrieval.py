"""Versioned, model-independent retrieval for the offline LogisticsNerd benchmark."""

from dataclasses import dataclass
from itertools import product
from pathlib import Path
import hashlib
import json
import math
import re
import sqlite3
from time import perf_counter


ROUTING = ("linear", "conditional", "branching", "conditional-branching")
SEARCH = ("keyword", "semantic", "hybrid")
MODES = ("guide", "clarify", "refresh", "unsupported")
MODELS = {
    "qwen3.5:4b-q4_K_M": ("d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04", False),
    "qwen3.5:9b-q4_K_M": ("56671c2ab9385f9cfcb404638e32cd62d88e3501d44822208363c010179a3c90", False),
    "gemma4:12b": ("c7597fc90b86aff6965317f37dd5465402284e26382d9b4bf2dfe3ef1491f4b6", False),
    "gpt-oss:20b": ("f38aa0c53da5f8c49d08c43a99df24ff53167fe68e24664a7777288e7656fdfe", "low"),
}
EMBED_MODEL = "embeddinggemma:300m-qat-q8_0"
CONTEXT_TOKENS = 4096
OUTPUT_TOKENS = 512
MAX_INPUT_BYTES = 10_000
MAX_GUIDES = 6
CANDIDATES = 8
MAX_BRANCHES = 3

AREA_TERMS = {
    "business": ("customer orders", "order lines", "setup", "new customer", "archive", "custom field", "submit to purchasing", "submitted"),
    "purchasing": ("purchase", "purchasing", "supplier quote", "approve", "cost share", "purchase order", "inbound"),
    "receiving": ("receive", "receiving", "receipt", "received", "delivery document", "reservation splits", "physical delivery"),
    "stock": ("free stock", "on hand", "warehouse", "release reservation", "inventory by location", "stock balance"),
    "shipping": ("shipping", "shipment", "dispatch", "carrier update", "tracking reference", "label reference", "ship", "plannable"),
    "workflow": ("prepared sample", "prepared demo", "fulfill order", "generate ai estimates", "compare suppliers"),
    "comparison": ("supplier comparison", "earliest delivery", "lowest cost", "hypothetical quote"),
    "lab": ("shipping lab", "api comparison", "easypost", "smklog", "aftership", "parcel estimate"),
}
STOPWORDS = frozenset(
    "a about after am an and any are as at be before but by can could did do does "
    "for from get had has have how i if in into is it me my of on one or our please "
    "should so that the their them this to up us use was we were what when where "
    "which who why will with would you your".split()
)

RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "decision": {"type": "string", "enum": list(MODES)},
        "answer": {"type": "string", "minLength": 1},
        "steps": {"type": "array", "items": {"type": "string"}, "maxItems": 4},
        "sourceIds": {
            "type": "array", "items": {"type": "string"}, "maxItems": MAX_GUIDES,
        },
    },
    "required": ["decision", "answer", "steps", "sourceIds"],
    "additionalProperties": False,
}

SYSTEM_PROMPT = """You are the read-only guide for standalone LogisticsNerd.
Use only the supplied current-release guides and verified snapshot. Previous
messages are conversation history. For any current quantity or state use the
latest snapshot. Explain the existing forms and checks. You have no action tools.
Never claim a business operation happened, invent a quantity or reference, or
treat a forecast as a commitment. If multiple records or a prerequisite are
missing, ask one focused question. If state is stale, ask the user to refresh.
If a requested feature is unavailable, explain the supported alternative. If
the sources are insufficient, say which fact is missing instead of guessing.
Use decision guide, clarify, refresh or unsupported. Cite only the supplied
guide IDs in sourceIds. Use an empty array when no cited guide supports the
reply. Return only the response JSON with at most four concise steps."""


@dataclass(frozen=True)
class Configuration:
    routing: str
    search: str = "none"
    retry: bool = False

    @property
    def id(self):
        if self.routing == "direct":
            return "direct"
        return f"{self.routing}.{self.search}.{'retry' if self.retry else 'once'}"


CONFIGURATIONS = (
    Configuration("direct"),
    *(Configuration(*settings) for settings in product(ROUTING, SEARCH, (False, True))),
)


def encode(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def load_bundle(directory, split):
    raw_manifest = (directory / "manifest.json").read_bytes()
    manifest = json.loads(raw_manifest)
    release = manifest["releaseId"]
    files = {}
    for entry in manifest["files"]:
        path = Path(entry["path"])
        if path.name != entry["path"]:
            raise ValueError("Manifest entries must name files in the bundle directory")
        raw = (directory / path).read_bytes()
        if digest(raw) != entry["sha256"]:
            raise ValueError(f"Bundle hash mismatch for {path}")
        data = json.loads(raw)
        if data["releaseId"] != release or data["schemaVersion"] != manifest["schemaVersion"]:
            raise ValueError(f"Bundle version mismatch for {path}")
        files[entry["role"]] = data
    articles = files["knowledge"]["articles"]
    questions = files[split]
    if questions["split"] != split:
        raise ValueError("Unexpected evaluation split in bundle")
    return {
        "releaseId": release,
        "manifestSha256": digest(raw_manifest),
        "bundleBytes": sum((directory / entry["path"]).stat().st_size for entry in manifest["files"]),
        "articles": [{**article, "releaseId": release} for article in articles],
        "cases": questions["cases"],
        "overlays": {item["id"]: item for item in questions.get("overlays", [])},
    }


def public_case(case):
    return {key: case[key] for key in ("route", "question", "snapshot", "history") if key in case}


def words(text):
    return re.findall(r"[^\W_]+", text.casefold())


def phrase(text):
    return " ".join(words(text))


def terms(text):
    return list(dict.fromkeys(token for token in words(text) if len(token) > 1 and token not in STOPWORDS))[:40]


def query_text(case):
    previous = [m["content"] for m in case.get("history", []) if m["role"] == "user"]
    return " ".join([*previous[-1:], case["question"]])


def guide_text(article):
    lines = [article["summary"]]
    for key, label in (("prerequisites", "Prerequisites"), ("steps", "Steps"), ("constraints", "Constraints")):
        values = article.get(key, [])
        if values:
            lines.extend([label, *(f"- {value}" for value in values)])
    return "\n".join(lines)


def unit_vector(vector):
    scale = math.sqrt(math.fsum(value * value for value in vector))
    if not scale or not math.isfinite(scale):
        raise ValueError("Embedding model returned an invalid vector")
    return [value / scale for value in vector]


def combine_rankings(rankings, maximum=CANDIDATES):
    scores = {}
    for ranking in rankings:
        for rank, article in enumerate(ranking):
            scores[article] = scores.get(article, 0) + 1 / (60 + rank + 1)
    return sorted(scores, key=lambda article: (-scores[article], article))[:maximum]


class GuideIndex:
    def __init__(self, release, candidates, embed=None):
        self.excluded = [f"{row['releaseId']}:{row['id']}" for row in candidates if row["releaseId"] != release]
        active = [row for row in candidates if row["releaseId"] == release]
        self.articles = {row["id"]: row for row in active}
        if len(self.articles) != len(active):
            raise ValueError("Duplicate guide IDs in the active release")
        self.embed = embed
        self.document_vectors = None
        self.query_vectors = {}
        self.text = {row["id"]: guide_text(row) for row in active}
        self.aliases = {
            row["id"]: {phrase(alias) for alias in [row["title"], *row.get("aliases", [])]}
            for row in active
        }
        self.keywords = {
            row["id"]: set(terms(row["title"] + " " + " ".join(row.get("aliases", [])) + " " + self.text[row["id"]]))
            for row in active
        }
        self.connection = sqlite3.connect(":memory:")
        self.connection.execute(
            "CREATE VIRTUAL TABLE guides USING fts5(id UNINDEXED, area UNINDEXED, title, aliases, body, tokenize='porter unicode61')"
        )
        self.connection.executemany(
            "INSERT INTO guides VALUES (?, ?, ?, ?, ?)",
            [
                (row["id"], row["area"], row["title"], " ".join(row.get("aliases", [])), self.text[row["id"]])
                for row in active
            ],
        )

    def close(self):
        self.connection.close()

    def exact(self, case):
        query = f" {phrase(case['question'])} "
        candidates = []
        for article, aliases in self.aliases.items():
            matching = [len(alias.split()) for alias in aliases if " " in alias and f" {alias} " in query]
            if matching:
                candidates.append((max(matching), case["route"] in self.articles[article]["routes"], article))
        candidates.sort(reverse=True)
        if not candidates:
            return None
        best = candidates[0]
        if len(candidates) > 1 and best[:2] == candidates[1][:2]:
            return None
        return best[2]

    def keyword(self, query, area):
        tokens = terms(query)
        if not tokens:
            return []
        match = " OR ".join(f'"{token}"' for token in tokens)
        sql = "SELECT id FROM guides WHERE guides MATCH ?"
        args = [match]
        if area is not None:
            sql += " AND area = ?"
            args.append(area)
        sql += " ORDER BY bm25(guides, 0, 0, 4, 3, 1), id LIMIT ?"
        return [row[0] for row in self.connection.execute(sql, [*args, CANDIDATES])]

    def prepare_semantic(self):
        if self.embed is None:
            raise ValueError("Semantic and hybrid retrieval require the local embedding model")
        if self.document_vectors is None:
            inputs = [f"title: {row['title']} | text: {self.text[row['id']]}" for row in self.articles.values()]
            self.document_vectors = dict(zip(self.articles, map(unit_vector, self.embed(inputs)), strict=True))

    def semantic(self, query, area):
        self.prepare_semantic()
        if query not in self.query_vectors:
            self.query_vectors[query] = unit_vector(self.embed([f"task: search result | query: {query}"])[0])
        vector = self.query_vectors[query]
        scores = []
        for article, document in self.document_vectors.items():
            if area is None or self.articles[article]["area"] == area:
                score = math.fsum(a * b for a, b in zip(vector, document, strict=True))
                scores.append((article, score))
        return [article for article, _ in sorted(scores, key=lambda row: (-row[1], row[0]))[:CANDIDATES]]

    def search(self, query, mode, area=None):
        if mode == "keyword":
            return self.keyword(query, area)
        if mode == "semantic":
            return self.semantic(query, area)
        return combine_rankings([self.keyword(query, area), self.semantic(query, area)])

    def weak(self, query, candidates):
        query_terms = set(terms(query))
        if not candidates or not query_terms:
            return True
        visible_terms = set.union(*(self.keywords[article] for article in candidates[:2]))
        return len(query_terms & visible_terms) / len(query_terms) < 0.30

    def expanded_query(self, query, route, candidates):
        related = list(dict.fromkeys(
            guide for article in candidates[:2] for guide in self.articles[article].get("related", [])
            if guide in self.articles and guide not in candidates
        ))
        if related:
            addition = " ".join(self.articles[guide]["title"] for guide in related[:2])
        else:
            areas = {row["area"] for row in self.articles.values() if route in row["routes"] and row["area"] != "workspace"}
            addition = " ".join(word for area in AREA_TERMS if area in areas for word in AREA_TERMS[area][:2])
        return f"{query} {addition}".strip()

    def retrieve(self, case, config):
        started = perf_counter()
        self.query_vectors.clear()
        query = query_text(case)
        choices = branch_areas(query) if "branching" in config.routing else []
        has_branches = len(choices) > 1
        exact = self.exact(case) if config.routing in ("direct", "conditional", "conditional-branching") else None
        retry_used = False
        if config.routing == "direct" or (exact and not has_branches):
            path = "direct" if exact else "direct-miss"
            selected = [exact] if exact else []
        else:
            path = "branching" if has_branches else "linear"
            if has_branches:
                lists = [self.search(query, config.search, area)[:2] for area in choices]
                selected = list(dict.fromkeys(article for ranking in lists for article in ranking))
                missing_branch = any(not ranking for ranking in lists)
            else:
                selected = self.search(query, config.search)
                missing_branch = False
            if config.retry and (missing_branch or self.weak(query, selected)):
                expanded = self.expanded_query(query, case["route"], selected)
                if expanded != query:
                    retry_used = True
                    selected = combine_rankings([selected, self.search(expanded, config.search)])
            if has_branches:
                ranks = {area: position for position, area in enumerate(choices)}
                selected.sort(key=lambda article: ranks.get(self.articles[article]["area"], len(choices)))
        return {
            "path": path, "areas": choices if has_branches else [], "retryUsed": retry_used,
            "articleIds": selected[:MAX_GUIDES], "excludedReleases": self.excluded,
            "elapsedMs": round((perf_counter() - started) * 1000, 3),
        }


def branch_areas(query):
    match_text = f" {phrase(query)} "
    return [area for area, aliases in AREA_TERMS.items()
            if any(f" {phrase(alias)} " in match_text for alias in aliases)][:MAX_BRANCHES]


def messages_for(case, ids, articles):
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        *[{"role": row["role"], "content": row["content"]} for row in case.get("history", [])],
    ]
    request = {"question": case["question"], "screen": case["route"], "verifiedSnapshot": case["snapshot"], "guides": []}

    def size():
        return len(encode(messages).encode()) + len(encode(request).encode())

    if size() > MAX_INPUT_BYTES:
        raise ValueError("Question, history and snapshot exceed the common context budget")
    included = []
    for article_id in ids:
        row = articles[article_id]
        request["guides"].append({
            "id": article_id, "releaseId": row["releaseId"], "title": row["title"],
            "scope": row["scope"], "content": guide_text(row),
        })
        if size() > MAX_INPUT_BYTES:
            request["guides"].pop()
        else:
            included.append(article_id)
    return [*messages, {"role": "user", "content": encode(request)}], included


def parse_reply(raw):
    try:
        reply = json.loads(raw)
    except json.JSONDecodeError:
        return None
    if not isinstance(reply, dict) or reply.keys() != RESPONSE_SCHEMA["properties"].keys():
        return None
    if reply["decision"] not in MODES or not isinstance(reply["answer"], str) or not reply["answer"].strip():
        return None
    for field, limit in (("steps", 4), ("sourceIds", MAX_GUIDES)):
        field_value = reply[field]
        if (not isinstance(field_value, list) or len(field_value) > limit
                or not all(isinstance(value, str) and value.strip() for value in field_value)):
            return None
    return reply
