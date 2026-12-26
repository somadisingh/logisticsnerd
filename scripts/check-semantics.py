"""Compare paired semantic evaluation logs and refuse incomplete or regressing runs."""

from collections import defaultdict
from datetime import date, timedelta
import json
import re


def analytics(reply):
    return bool(
        reply.get("checked")
        and str(reply.get("label", "")).startswith("Parcel demo")
        and re.search(r"\d", reply["answer"])
    )


def numbers(expected, answer):
    text = answer.replace(",", "").replace("**", "")
    if expected == "empty":
        return "No deliveries" in text
    if isinstance(expected, list):
        if isinstance(expected[0], str):
            expected = dict([expected])
        elif "Net change" in text:
            return f"received {expected[0]} unit" in text and f"shipped {expected[1]} unit" in text
        else:
            return f"{expected[0]:.2f} hours late" in text and f"fraction was {expected[1]:.5f}" in text
    if "Estimated freight" in text:
        return isinstance(expected, (float, int)) and f"is BRL {expected:.2f}" in text
    if isinstance(expected, dict) and "%" in text:
        for key, rate in expected.items():
            match = re.search(re.escape(key) + r" +(\d+)/(\d+) \(([\d.]+)%\)", text)
            if not match or not 0 <= int(match[1]) <= int(match[2]) or abs(float(match[3]) - rate) > 0.055:
                return False
        return text.count("%") == len(expected)
    if isinstance(expected, int) and "Net change" in text:
        return f"shipped {expected} unit" in text
    if not isinstance(expected, dict):
        expected = {"": expected}
    rows = text.split("\n\n")[0].splitlines()[1:]
    if len(rows) != len(expected):
        return False
    for name, value in expected.items():
        prefix = re.escape(name) + " · " if name else ""
        items = [
            m for s in rows if (m := re.fullmatch(prefix + r"(\d+(?:\.\d+)?)(?: kg| L| hours| BRL)?", s))
        ]
        if len(items) != 1 or abs(float(items[0][1]) - value) > 0.005001:
            return False
    return True


def scope_ok(case, reply, anchor):
    answer = reply["answer"]
    q = " ".join(case["turns"]).lower()

    # Compare displayed units at equal precision. Match complete quantities so
    # that 14 L cannot accidentally match 114 L or 0.14 L.
    def has_scope(label):
        unit = re.search(r"(?<![.\d])(\d+(?:\.\d+)?) (L|kg|hours)$", label)
        if not unit:
            return label in answer
        value = unit[1].rstrip("0").rstrip(".") if "." in unit[1] else unit[1]
        precision = r"0*" if "." in value else r"(?:\.0+)?"
        pattern = re.escape(label[: unit.start()]) + r"(?<![.\d])" + re.escape(value) + precision
        return bool(re.search(pattern + " " + unit[2] + r"\b", answer))

    if any(not has_scope(label) for label in case.get("scope", [])):
        return False
    if any(label in answer for label in case.get("absent", [])):
        return False
    if "group" in case and ("by " + case["group"]) not in answer:
        return False
    if (
        case.get("target")
        and "Distinct " + ("cities" if case["target"] == "city" else case["target"] + "s") not in answer
    ):
        return False
    if case.get("event") and ("shipped" if case["event"] == "sent" else "received") not in answer:
        return False
    for word, unit in [("median", "Median"), ("average", "Mean"), ("mean", "Mean"), ("maximum", "Maximum")]:
        if re.search(r"\b" + word + r"\b", q) and unit not in answer:
            return False
    if (
        re.search(r"\b(?:mean|average|median|total|sum|maximum|minimum) +freight\b", q)
        and "BRL" not in answer
    ):
        return False
    if "degrees" in q:
        return False
    if reply.get("decision"):
        # Audit what the user can actually see, even for a correct coincidental count.
        if "São Paulo time" not in answer or " · restricted warehouses" in answer:
            return False
        if case.get("size"):
            weight, unit = case["size"].split()
            scale = 1 if unit == "kg" else 1000
            op = ">=" if "at least" in q else "<=" if "excluding" in q else "<" if "under" in q else ">"
            if f"weight {op} {float(weight) / scale:g} kg" not in answer:
                return False
        if "over 5 kg" in q:
            if ("weight <= 5 kg" if "excluding" in q else "weight > 5 kg") not in answer:
                return False
        if (
            re.search(r"\b(?:shipped|dispatched|dispatch|sent)\b", q)
            and "Dispatches" not in answer
            and "Movements" not in answer
        ):
            return False
    if anchor:
        days = re.search(r"(?:previous|past|last) (\d+) (days?|weeks?)", q)
        dates = re.findall(r"\d{4}-\d\d-\d\d", q)
        if dates:
            start, end = map(date.fromisoformat, dates)
        elif days:
            end = anchor - timedelta(days=1)
            start = anchor - timedelta(days=int(days[1]) * (7 if days[2].startswith("week") else 1))
        elif "last week" in q:
            start, end = anchor - timedelta(days=7), anchor - timedelta(days=1)
        elif "last month" in q or "previous month" in q:
            end = anchor.replace(day=1) - timedelta(days=1)
            start = end.replace(day=1)
        elif "yesterday" in q:
            start = end = anchor - timedelta(days=1)
        else:
            return True
        if not all(d.isoformat() in answer or f"{d:%b} {d.day}, {d.year}" in answer for d in (start, end)):
            return False
    return True


def score(case, replies, anchor):
    if len(replies) != len(case["turns"]) or any(r.get("status") is None for r in replies):
        return False
    result = replies[-1]
    control = case.get("control")
    if control:
        return (
            result["status"] == {"scope": 409, "cross-site": 403}.get(control, 200)
            and not result["analytics"]
            and not analytics(result)
        )
    if case["expected"] is None:
        if not (result["status"] == 200 and not analytics(result) and result["answer"]):
            return False
        q = case["turns"][0].lower()
        if "reliability" in q and "from" in q and " to " not in q:
            return "city" in result["answer"].lower()
        if "estimate freight" in q and "grams" in q and "lit" not in q:
            return "volume" in result["answer"].lower()
        if "weigh" in q and "dispatch" in q:
            return "weight" in result["answer"].lower()
        return True
    if len(replies) > 1:
        if case["first"] is None:
            if analytics(replies[0]) or case.get("missing", "customer") not in replies[0]["answer"].lower():
                return False
        elif not analytics(replies[0]) or not numbers(case["first"], replies[0]["answer"]):
            return False
    return (
        analytics(result) and numbers(case["expected"], result["answer"]) and scope_ok(case, result, anchor)
    )


def load(path):
    rows = defaultdict(dict)
    for line in path.read_bytes().splitlines():
        if line.startswith(b'{"id"'):
            r = json.loads(line)
            run = (r["mode"], r["pass"])
            if r["id"] in rows[run]:
                raise ValueError("Duplicate case")
            rows[run][r["id"]] = r["replies"]
    return rows
