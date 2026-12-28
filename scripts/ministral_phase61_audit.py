"""Phase 6.1 aggregate research audit. Python 3.11+, offline, no ML dependencies."""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import date
import hashlib
from io import BytesIO, TextIOWrapper
import json
from pathlib import Path
import re
from statistics import median
import unicodedata
from xml.etree import ElementTree as ET
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'docs/standalone/local-ai/conversations'
LOCAL = ROOT / '.local-planning'
OLIST = '967e41e04fc306fe604e2a693f488995a8b41e5047418f8a5c8e4abd6deca784'
RETAIL = 'f5385cbb54bbebf7196389109c6b0621faab0c304e3702548165e71c84aede8b'


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def verify(path, digest):
    with path.open('rb') as source:
        if hashlib.file_digest(source, 'sha256').hexdigest() != digest:
            raise ValueError(f'Unexpected version of {path}')


def profile(records, names):
    def mask(s):
        s = names.sub(' ENTITY ', s)
        return ' '.join(re.findall(r'\w+', re.sub(r'\d+(?:[.,]\d+)*', ' NUMBER ', s).lower()))

    questions = [q for _, turns in records for q, _ in turns]
    answers = [a for _, turns in records for _, a in turns]
    paths = [tuple(mask(q) for q, _ in turns) for _, turns in records]
    numeric = Counter(cat for cat, turns in records if any(re.search(r'\d', q) for q, _ in turns))
    templates = Counter(map(mask, answers))
    return {
        'conversations': len(records),
        'turn_pairs': len(questions),
        'by_category': Counter(cat for cat, _ in records),
        'digit_conversations_by_category': numeric,
        'digit_user_messages': sum(bool(re.search(r'\d', q)) for q in questions),
        'iso_date_or_clock_user_messages': sum(bool(re.search(
            r'\b(?:\d{4}-\d\d-\d\d|\d{1,2}:\d\d)\b', q)) for q in questions),
        'distinct_raw_replies': len(set(answers)),
        'distinct_masked_replies': len(templates),
        'replies_in_masked_groups_of_2_or_more': sum(n for n in templates.values() if n >= 2),
        'distinct_masked_openers': len({p[0] for p in paths}),
        'distinct_masked_user_paths': len(set(paths)),
    }


def corpus():
    phase5 = BASE / 'phase-5'
    runs = read(BASE / 'phase-6/large/results.json')
    records, seed = {}, set()
    for directory, key in [(phase5, 'seed_manifest'), (phase5 / 'expansion', 'expansion_manifest')]:
        manifest = directory / 'manifest.json'
        for name, run in runs.items():
            if name.startswith(('scale/', 'sweep/')):
                verify(manifest, run['run'][key])
        for filename, digest in read(manifest).items():
            path = directory / filename
            verify(path, digest)
            if path.suffix == '.jsonl':
                for line in path.read_text(encoding='utf-8').splitlines():
                    row = json.loads(line)
                    uid = row['id']
                    if uid in records:
                        raise ValueError(f'Duplicate conversation {uid}')
                    records[uid] = (path.stem, row['turns'])
                    if directory == phase5:
                        seed.add(uid)
    lexicon = read(phase5 / 'expansion/vocabulary.json')
    names = re.compile(r'\b(?:' + '|'.join(map(re.escape, sorted(lexicon, key=len, reverse=True))) + r')\b')
    scale = [s['id'] for arm in range(1, 6)
             for s in runs[f'scale/{arm}']['128']['trace']['steps']]
    clarify = [s['id'] for s in runs['sweep/reference']['48']['trace']['steps']]
    if (len(scale) != len(set(scale)) or len(scale) != 640 or len(clarify) != 48
            or len(set(clarify)) != 48 or not set(clarify) <= set(scale)):
        raise ValueError('Unexpected run membership')

    def subset(ids):
        return profile([records[i] for i in ids], names)
    return {
        'vocabulary_size': len(lexicon),
        'all': subset(records),
        'seed': subset(seed),
        'expansion': subset(records.keys() - seed),
        'scale_5x128': subset(scale),
        'clarification_48': subset(clarify),
    }, records


def crosswalk(records):
    """Check manual evidence IDs and count the labels. No automatic scoring."""
    counts = defaultdict(Counter)
    seen = set()
    for line in (BASE / 'phase-6-1/cases.md').read_text(encoding='utf-8').splitlines():
        if not line.startswith('| ['):
            continue
        source, group, rating, evidence, _ = (v.strip() for v in line.strip('|').split('|'))
        url = re.fullmatch(r'\[.+?\]\((https://[^ ]+)\)', source).group(1)
        if url in seen or rating not in {'Direct', 'Partial', 'Missing'}:
            raise ValueError(source)
        seen.add(url)
        ids = re.findall(r'\x60([^\x60]+)\x60', evidence)
        if not ids and rating != 'Missing':
            raise ValueError(source)
        for uid in ids:
            if uid not in records:
                raise ValueError(f'Unknown Phase 5 ID {uid}')
        counts[group][rating] += 1
    if len(seen) != 30 or len(counts) != 5 or any(c.total() != 6 for c in counts.values()):
        raise ValueError('Expected five groups of six')
    return {'groups': counts, 'total': sum(counts.values(), Counter())}


def rows(archive, table):
    with archive.open(f'olist_{table}_dataset.csv') as source:
        yield from csv.DictReader(TextIOWrapper(source, encoding='utf-8-sig', newline=''))


# Lexical flags on whole messages, including negations. Never classify incidents from these.
MENTIONS = {
    'nonreceipt': r'\bnao (?:recebi|foi entregue|chegou)\b',
    'delay': r'\batras(?:o|os|ou|ad[oa]s?)\b',
    'damage': r'\b(?:avariad|quebrad|danificad)[oa]s?\b',
    'incomplete': r'\b(?:faltou|faltando|incomplet[oa]s?)\b',
}


def olist(path):
    verify(path, OLIST)
    statuses, outcomes, delays = Counter(), {}, []
    counts, products, sellers = Counter(), defaultdict(set), defaultdict(set)
    with ZipFile(path) as archive:
        same_day, no_handoff, reversed_handoff = 0, 0, 0
        seen = set()
        for row in rows(archive, 'orders'):
            uid, status = row['order_id'], row['order_status']
            if uid in seen:
                raise ValueError('Duplicate order')
            seen.add(uid)
            statuses[status] += 1
            if status != 'delivered':
                continue
            actual, promise = row['order_delivered_customer_date'], row['order_estimated_delivery_date']
            if not actual or not promise:
                continue
            handoff = row['order_delivered_carrier_date']
            no_handoff += not handoff
            reversed_handoff += bool(handoff and handoff > actual)
            days = (date.fromisoformat(actual[:10]) - date.fromisoformat(promise[:10])).days
            same_day += days == 0 and actual > promise
            outcomes[uid] = 'late' if days > 0 else 'by_promise'
            if days > 0:
                delays.append(days)
        for row in rows(archive, 'order_items'):
            uid = row['order_id']
            if uid not in seen:
                raise ValueError('Unmatched item')
            counts[uid] += 1
            sellers[uid].add(row['seller_id'])
            products[uid].add(row['product_id'])
        review_rows, low, phrases = Counter(), Counter(), Counter()
        message_count = 0
        for row in rows(archive, 'order_reviews'):
            cohort = outcomes.get(row['order_id'], 'outside_dated_deliveries')
            review_rows[cohort] += 1
            if int(row['review_score']) <= 2:
                low[cohort] += 1
            msg = row['review_comment_message'].strip()
            if msg:
                message_count += 1
                msg = unicodedata.normalize('NFKD', msg.lower()).encode('ascii', 'ignore').decode()
                for key, pattern in MENTIONS.items():
                    if re.search(pattern, msg):
                        phrases[key] += 1
    return {
        'sha256': OLIST, 'orders': len(seen), 'status': statuses,
        'item_rows': counts.total(), 'orders_with_items': len(counts),
        'multiple_rows': sum(n > 1 for n in counts.values()),
        'multiple_products': sum(len(p) > 1 for p in products.values()),
        'multiple_sellers': sum(len(s) > 1 for s in sellers.values()),
        'dated_deliveries': len(outcomes), 'late': len(delays), 'median_late_days_if_late': median(delays),
        'same_day_but_after_promise_timestamp': same_day, 'missing_handoff_among_dated': no_handoff,
        'handoff_after_delivery_among_dated': reversed_handoff,
        'review_rows': review_rows, 'review_rows_scored_1_or_2': low,
        'nonblank_review_messages': message_count, 'message_matches': phrases,
    }


def invoice_rows(archive):
    """Stream A, B and D only from the pinned UCI workbook, resolving shared strings."""
    ns = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
    strings = [''.join(item.itertext()) for item in ET.fromstring(archive.read('xl/sharedStrings.xml'))]
    with archive.open('xl/worksheets/sheet1.xml') as sheet:
        for event, node in ET.iterparse(sheet, events=('start', 'end')):
            if event == 'start' and node.tag == ns + 'sheetData':
                data = node
            if event != 'end' or node.tag != ns + 'row':
                continue
            row = {}
            for cell in node:
                column = cell.get('r', '')[:1]
                if column in {'A', 'B', 'D'}:
                    value = cell.findtext(ns + 'v')
                    row[column] = strings[int(value)] if cell.get('t') == 's' else value
            values = row['A'], row['B'], row['D']
            if node.get('r') == '1':
                if values != ('InvoiceNo', 'StockCode', 'Quantity'):
                    raise ValueError('Unexpected column layout')
            else:
                yield values[0], values[1], int(values[2])
            data.remove(node)


def retail(path):
    verify(path, RETAIL)
    invoices, codes = set(), defaultdict(set)
    count = negative = positive = 0
    with ZipFile(path) as outer, ZipFile(BytesIO(outer.read('Online Retail.xlsx'))) as workbook:
        for invoice, code, quantity in invoice_rows(workbook):
            count += 1
            invoices.add(invoice)
            if not invoice.upper().startswith('C'):
                negative += quantity < 0
                if quantity > 0:
                    positive += 1
                    codes[invoice].add(code)
    if count != 541909:
        raise ValueError('Incomplete workbook')
    return {
        'sha256': RETAIL, 'rows': count, 'invoices': len(invoices),
        'c_invoices': sum(i.upper().startswith('C') for i in invoices),
        'non_c_negative_rows': negative, 'non_c_positive_rows': positive,
        'invoices_with_positive_non_c_rows': len(codes),
        'multiple_stock_codes': sum(len(c) > 1 for c in codes.values()),
        'median_stock_codes': median(map(len, codes.values())),
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--local-only', action='store_true', help='Skip both external archives')
    parser.add_argument('--olist', type=Path, default=LOCAL / 'olist/olist.zip')
    parser.add_argument('--retail', type=Path, default=LOCAL / 'local-ai/phase61-research/online-retail.zip')
    args = parser.parse_args()
    summary, records = corpus()
    result = {'corpus': summary, 'cases': crosswalk(records)}
    if not args.local_only:
        result.update(olist=olist(args.olist), retail=retail(args.retail))
    print(json.dumps(result, sort_keys=True, indent=2))
