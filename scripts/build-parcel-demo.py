"""Build the opt-in SQL fixture from the Olist Kaggle archive without extracting personal fields."""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime, timedelta
from decimal import Decimal
from hashlib import sha256
import io
from math import log
from pathlib import Path
from statistics import median, median_low, quantiles
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
ORIGINS = ['sao paulo', 'ibitinga']
CITIES = ['sao paulo', 'rio de janeiro', 'belo horizonte']
ARCHIVE_SHA = '967e41e04fc306fe604e2a693f488995a8b41e5047418f8a5c8e4abd6deca784'


def observations(archive):
    def rows(name):
        with archive.open(f'olist_{name}_dataset.csv') as stream:
            yield from csv.DictReader(io.TextIOWrapper(stream, encoding='utf-8'))

    customers = {r['customer_id']: r['customer_city'] for r in rows('customers')}
    sellers = {r['seller_id']: r['seller_city'] for r in rows('sellers')}
    products = {r['product_id']: r for r in rows('products')}
    counts = Counter(r['order_id'] for r in rows('order_items'))
    items = {r['order_id']: r for r in rows('order_items') if counts[r['order_id']] == 1}
    for r in rows('orders'):
        item = items.get(r['order_id'])
        if not item or r['order_status'] != 'delivered':
            continue
        origin, city = sellers[item['seller_id']], customers[r['customer_id']]
        if origin not in ORIGINS or city not in CITIES:
            continue
        product = products[item['product_id']]
        grams = int(product['product_weight_g'] or 0)
        volume = 1
        for dim in ('length', 'height', 'width'):
            volume *= int(product[f'product_{dim}_cm'] or 0)
        cents = int(Decimal(item['freight_value']) * 100)
        if min(grams, volume, cents) <= 0 or not r['order_delivered_carrier_date'] or not r['order_delivered_customer_date']:
            continue
        sent = datetime.fromisoformat(r['order_delivered_carrier_date'])
        delivered = datetime.fromisoformat(r['order_delivered_customer_date'])
        # Estimated dates are midnight placeholders. Allow the entire promised calendar day.
        due = datetime.fromisoformat(r['order_estimated_delivery_date']) + timedelta(days=1)
        if not sent < delivered <= sent + timedelta(days=60) or due <= sent:
            continue
        yield (ORIGINS.index(origin), CITIES.index(city)), (
            (product['product_category_name'], grams // 1000), grams, volume, cents, delivered,
            int((delivered-sent).total_seconds()), int((due-sent).total_seconds()), int(item['product_id'], 16) % 5 == 0)


def validate_freight(lanes):
    """Hold out whole products across origins. Compare against destination-only pricing."""
    errors, baseline, attempted = [], [], 0
    for city in range(len(CITIES)):
        rows = [row for (_, dest), group in lanes.items() if dest == city for row in group]
        train = [(r[1], r[2], r[3]) for r in rows if not r[-1]]
        typical = median_low(price for _, _, price in train)
        for row in rows:
            if not row[-1]:
                continue
            attempted += 1
            grams, volume, actual = row[1:4]
            scores = [(log(g/grams)**2 + log(v/volume)**2, i, price)
                      for i, (g, v, price) in enumerate(train)
                      if grams/1.5 <= g <= grams*1.5 and volume/1.5 <= v <= volume*1.5]
            if len(scores) < 5:
                continue
            estimate = median_low(price for _, _, price in sorted(scores)[:25])
            errors.append(abs(estimate - actual)/actual)
            baseline.append(abs(typical - actual)/actual)
    print(f'Freight holdout {len(errors)}/{attempted} answered, median absolute percentage error '
          f'{median(errors):.2%}, city baseline {median(baseline):.2%}, p90 error {quantiles(errors,n=10)[8]:.2%}')
    if len(errors) < 0.8 * attempted or median(errors) >= median(baseline):
        raise ValueError('Freight estimator failed coverage or baseline check')


def build(path):
    if sha256(path.read_bytes()).hexdigest() != ARCHIVE_SHA:
        raise ValueError('Unexpected archive. Review source changes before recalibrating.')
    lanes = defaultdict(list)
    with ZipFile(path) as archive:
        for lane, row in observations(archive):
            lanes[lane].append(row)
    if len(lanes) != len(ORIGINS) * len(CITIES):
        raise ValueError('Missing route')
    validate_freight(lanes)
    products = {}
    values = []
    for (origin, city), rows in sorted(lanes.items()):
        # The verified archive has a fixed row order. Hash the position
        # separately for each fictional attribute so no performance ranking is imposed.
        groups = Counter()
        for i, (sku, grams, volume, cents, delivered, transit, promise, _) in enumerate(rows):
            def draw(field, size):
                key = f'olist-v1/{origin}/{city}/{i}/{field}'.encode()
                return int.from_bytes(sha256(key).digest()[:8], 'big') % size

            customer = city * 2 + draw('buyer', 2)
            shipper = origin * 2 + draw('sender', 2)
            carrier = draw('carrier', 3)
            groups[carrier] += 1
            # Preserve weekday and local wall clock. SQL places this week in the last 26.
            clock = delivered.hour * 3600 + delivered.minute * 60 + delivered.second
            fields = (products.setdefault(sku, len(products)+1), origin, city, customer,
                      shipper, carrier, draw('week', 26), delivered.weekday(), clock,
                      transit, promise, grams, volume, cents, 1 + draw('stock', 5))
            values.append('(' + ','.join(map(str, fields)) + ')')
        if len(groups) != 3 or min(groups.values()) < 30:
            raise ValueError('Too few deliveries per carrier')
        durations = [r[5]/3600 for r in rows]
        print(ORIGINS[origin], '->', CITIES[city], len(rows), 'late', sum(r[5]>r[6] for r in rows),
              'median/p90 hours', round(median(durations), 2), round(quantiles(durations, n=10)[8], 2),
              'median BRL', median(r[3] for r in rows)/100, 'carrier min', min(groups.values()))
    print(len(products), 'inventory groups,', len(values), 'deliveries')
    return """-- Adapted from Brazilian E-Commerce Public Dataset by Olist (CC BY-NC-SA 4.0).
-- https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce
-- https://creativecommons.org/licenses/by-nc-sa/4.0/
-- Re-keyed single-item deliveries, synthetic parties, calendar and stock. See docs/parcel-demo.md.
-- Generated by scripts/build-parcel-demo.py. No original identifiers.
CREATE TEMP TABLE parcel_source (
 sku int, origin int, city int, buyer int, sender int, courier int,
 week_back int, weekday int, clock_seconds int, transit_seconds int, promised_seconds int,
 grams int, cm3 int, freight_centavos int, stock_days int
) ON COMMIT DROP;
INSERT INTO parcel_source VALUES
""" + ',\n'.join(values) + ';\n'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    target = ROOT / 'supabase/demo/olist.sql'
    data = build(args.archive).encode()
    if args.check:
        if data != target.read_bytes():
            raise SystemExit('Fixture differs from the checked public source')
    else:
        target.write_bytes(data)
