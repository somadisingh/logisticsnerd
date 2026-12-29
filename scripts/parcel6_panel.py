"""Sealed Phase 6 trajectories. Never imported by chat or preference training.

Compute expectations directly from the replay. Only BENCH['questions'](cases)
may cross into the application. Branches restart with the same user opening.
"""
from collections import Counter, defaultdict
import json
import re
from statistics import mean, median

from parcel5_context_conversations import _arithmetic


def cases():
    replay = _arithmetic()
    expected, count, table, select, flow, rates, delay = (
        replay[k] for k in ('expected', 'count', 'table', 'select', 'flow', 'rates', 'constrained_delay')
    )
    result = []

    def add(family, *steps, branch=False):
        turns, checks = zip(*steps)
        for check in checks:
            if check['expected'] is None:
                check['parcel_response'] = True
        result.append(dict(id=f'P6-{len(result) + 1:02d}', family=family, branch=branch,
                           turns=turns, checks=checks, **checks[-1]))

    def fork(family, opening, missing, left, right, direct_left, direct_right):
        start = opening, expected(None, missing=missing)
        for continuation, direct in ((left, direct_left), (right, direct_right)):
            add(family, start, continuation, branch=True)
            add(family, (direct, continuation[1]))

    def quantity(field, operation):
        scale = {'g': 1000, 'v': 1000, 'price': 100, 'travel': 3600}[field]
        return lambda rows: operation(r[field] for r in rows) / scale

    def scalar(days, title, operation, *, conditions=(), test=lambda row: True, **filters):
        names = [replay['labels'][k][v] for k, v in filters.items()]
        rows = [r for r in select(days, **filters) if test(r)]
        return expected(operation(rows), '**' + title + '**', *names, *conditions,
                        days=days, scope_parts=len(names) + len(conditions))

    def late(r):
        return r['late'] > 0

    def punctual(r):
        return not late(r)

    # Reconcile ledger dates against one another, then ask for breakdowns
    # that the receipt/dispatch ledger cannot support.
    f = 'ops-ledger-reconciliation'
    receipts = table(21, 'w', 'Parcels received by warehouse', event='received')
    dispatch = table(21, 'w', 'Parcels shipped by warehouse', event='sent')
    add(f, ('Show me 3 weeks of intake, parcel totals at each warehouse.', receipts),
        ('Can you allocate those incoming units to individual senders?', expected(None)))
    add(f, ('For the last 21 days, list outbound unit totals per warehouse using dispatch dates.', dispatch),
        ('Could we split this dispatch ledger by destination for each warehouse?', expected(None)))
    add(f, ('At IB01 how many units did we book in and how many did we send out in 3 weeks?', flow(21, 1)),
        ('I transposed the two locations. Give me both movements at SP01.', flow(21, 0)))
    add(f, ('I need receipts and dispatches in units at SP01 for the last 21 days.', flow(21, 0)))

    # Distinct entities and parcel counts use the same period and population.
    f = 'ops-counterparty-reach'

    def distinct(rows):
        return len({r['s'] for r in rows})

    breadth = table(17, 'b', 'Distinct shippers by customer', distinct, c=1)
    leaders = table(17, 'b', 'Highest distinct shippers by customer', distinct, best=max, c=1)
    add(f, ('List how many parcels went to each customer in Rio de Janeiro over the last 17 days.',
            table(17, 'b', 'Deliveries by customer', c=1)),
        ('What I meant was how many different shippers each of those customers received from.', breadth))
    add(f, ('For Rio de Janeiro deliveries during the past 17 days, count unique senders per buyer.', breadth),
        ('Which buyers had the widest range of senders? Keep ties.', leaders))
    add(f, ('In the last 17 days in Rio de Janeiro, who received from the most distinct shippers? Include all tied customers.', leaders))
    add(f, ('For arrivals in Rio de Janeiro over 17 days give each buyer’s number of different shippers.', breadth),
        ('Actually flip the two roles. How many different buyers did each shipper serve?',
         table(17, 's', 'Distinct customers by shipper', lambda rs: len({r['b'] for r in rs}), c=1)))

    # A complete partition plus an additional nested subset.
    f = 'ops-promise-reconciliation'
    base = dict(s=3, k=2)
    total = count(49, **base)
    missed = count(49, ' · late', test=late, **base)
    met = count(49, 'on time', test=punctual, **base)
    add(f, ('I’m reconciling Vale Goods with Luna Freight. How many deliveries did that carrier complete for that sender in 7 weeks?', total),
        ('Count just the ones that missed their promise.', missed))
    add(f, ('How many Luna Freight parcels for shipper Vale Goods made the deadline over the last 49 days?', met))
    add(f, ('Number of late deliveries from Vale Goods handled by Luna Freight in the past 49 days?', missed),
        ('Of those how many left IB01?', count(49, ' · late', test=late, w=1, **base)))
    add(f, ('During the last 7 weeks how many packages did Luna Freight deliver on behalf of Vale Goods?', total),
        ('Of that total, how many arrived by the promised date?', met))

    f = 'ops-corrected-dock'
    add(f, ('How many inbound and outbound units went through IB01 yesterday?', flow(1, 1)),
        ('Wrong page, I meant the 9 day period.', flow(9, 1)),
        ('My mistake again. The final period should be 19 days.', flow(19, 1)))
    add(f, ('IB01 movements in units, both directions, last 19 days please.', flow(19, 1)))
    add(f, ('Could I see totals received and dispatched for SP01 in the past 28 days?', flow(28, 0)),
        ('We are checking IB01 first, can you switch to that ledger?', flow(28, 1)),
        ('Back to SP01 for those four weeks please.', flow(28, 0)))
    add(f, ('Past 4 weeks at SP01, give the inbound and outbound parcel counts separately.', flow(28, 0)))

    f = 'ops-manifest-recovery'
    route = count(33, w=0, c=2, k=1)
    add(f, ('Checking our SP01 manifest for Belo Horizonte. What is the Pico Express delivery total on this lane over 33 days?', route),
        ('Keep the route and show only consignments with a broken seal.', expected(None)),
        ('Ignore seal condition. For the original run count deliveries from IB01 instead of SP01.',
         count(33, w=1, c=2, k=1)))
    add(f, ('From IB01 into Belo Horizonte, how many packages did Pico Express deliver across the past 33 days?', count(33, w=1, c=2, k=1)))
    add(f, ('Last 33 days of arrivals in Belo Horizonte via Pico Express out of SP01, what’s the count?', route),
        ('Can I see that limited to refrigerated vans?', expected(None)),
        ('Leave vehicles out. On the original route how many were for Verde Shop?', count(33, w=0, c=2, k=1, b=5)))
    add(f, ('Verde Shop in Belo Horizonte. How many Pico Express deliveries came from SP01 for them in the last 33 days?', count(33, w=0, c=2, k=1, b=5)))

    f = 'ops-switch-manifest-to-intake'
    add(f, ('Give me the parcel count received at each depot in the last 8 days.',
            table(8, 'w', 'Parcels received by warehouse', event='received')),
        ('Next item on the checklist. How many of yesterday’s deliveries went to Sol Stores?', count(1, b=2)))
    add(f, ('What was yesterday’s count of parcels delivered to customer Sol Stores?', count(1, b=2)),
        ('Start a separate warehouse report. I need intake by site over 8 days.',
         table(8, 'w', 'Parcels received by warehouse', event='received')))
    add(f, ('How many parcels arrived for Serra Goods across the past 2 weeks?', count(14, b=4)),
        ('Switching to outbound stock. Which depot dispatched the fewest units in the last 5 days?',
         table(5, 'w', 'Lowest parcels shipped by warehouse', event='sent', best=min)))
    add(f, ('For the preceding 5 days which warehouse had the smallest count of outbound shipments?',
            table(5, 'w', 'Lowest parcels shipped by warehouse', event='sent', best=min)))

    # Finance and shipping desk. Changes affect the statistic, population,
    # measurement or grouping separately.
    f = 'cost-invoice-reconciliation'
    freight = quantity('price', sum)
    bills = scalar(23, 'Total freight', freight, b=3)
    ledger = table(23, 'k', 'Total freight by carrier', freight, b=3)
    add(f, ('Reconcile Coral House’s freight spend for deliveries in the last 23 days, one grand total.', bills),
        ('Could I have the amounts by carrier so I can check the invoices?', ledger))
    add(f, ('How much did each carrier bill in freight for Coral House deliveries over the past 23 days?', ledger),
        ('Which one billed the most altogether?', table(23, 'k', 'Highest total freight by carrier', freight, best=max, b=3)))
    add(f, ('For the last 23 days rank the single highest carrier by total freight on parcels delivered to Coral House.',
            table(23, 'k', 'Highest total freight by carrier', freight, best=max, b=3)))
    add(f, ('Can I get freight totals by dispatch warehouse for deliveries to Coral House in 23 days?',
            table(23, 'w', 'Total freight by warehouse', freight, b=3)),
        ('Combine the depots for just one invoice amount.', bills))

    f = 'cost-claim-statistic'
    missed_only = dict(test=late, conditions=(' · late',), k=0)
    med = table(56, 'c', 'Median freight by city', quantity('price', median), **missed_only)
    avg = table(56, 'c', 'Mean freight by city', quantity('price', mean), **missed_only)
    add(f, ('For late Swift Parcel deliveries in 8 weeks, what was the average freight charge per city?', avg),
        ('An expensive shipment is skewing that. Give me the median per city instead.', med))
    add(f, ('Last 56 days, Swift Parcel only. Median freight by destination city for deliveries past the promised date?', med),
        ('Please change the statistic to mean. Leave all three restrictions in place.', avg))
    add(f, ('Give the median shipping charge across all cities on late Swift Parcel arrivals over the past 56 days.',
            scalar(56, 'Median freight', quantity('price', median), **missed_only)),
        ('Can we compare that median between cities?', med))
    add(f, ('Show city averages for shipping charges when Swift Parcel was late over the last 56 days.', avg))

    f = 'cost-space-and-mass'
    small = dict(test=lambda r: r['v'] <= 18000, conditions=('volume <= 18 L',), w=1)
    weights = table(35, 's', 'Total weight by shipper', quantity('g', sum), **small)
    volumes = table(35, 's', 'Total volume by shipper', quantity('v', sum), **small)
    add(f, ('IB01 deliveries in the last 5 weeks, boxes up to 18 litres. How many kilos altogether per shipper?', weights),
        ('What was their combined volume per shipper under that same limit?', volumes))
    add(f, ('For each sender sum the volume of parcels no larger than 18000 cm³ delivered out of IB01 in 35 days.', volumes),
        ('Switch to total mass per sender. Leave the cube limit alone.', weights))
    add(f, ('By shipper, how much did the parcels weigh in total for deliveries from IB01 over 35 days with volume at most 0.018 m³?', weights))
    add(f, ('IB01, prior 35 days. Show total litres delivered by shipper for parcels of 18 L or less.', volumes),
        ('What did we spend on freight for each shipper on just those boxes?',
         table(35, 's', 'Total freight by shipper', freight, **small)))

    f = 'cost-packing-boundary'
    source = dict(s=2, c=0)
    full = count(42, **source)
    low = count(42, 'weight < 1 kg', test=lambda r: r['g'] < 1000, **source)
    high = count(42, 'weight >= 1 kg', test=lambda r: r['g'] >= 1000, **source)
    add(f, ('6 weeks of Cedar Textiles deliveries to Sao Paulo. How many pieces did we deliver in all?', full),
        ('We need the light bin count, everything strictly below 1000 grams.', low))
    add(f, ('How many boxes from Cedar Textiles weighing at least 1 kg were delivered in Sao Paulo over 42 days?', high))
    add(f, ('In the past 6 weeks in Sao Paulo how many Cedar Textiles deliveries were under 1 kg?', low),
        ('Put boxes weighing exactly 1 kilo in that bin too. What’s the revised tally?',
         count(42, 'weight <= 1 kg', test=lambda r: r['g'] <= 1000, **source)))
    add(f, ('Tally Cedar Textiles parcels weighing 1000 g or more that reached Sao Paulo in 6 weeks.', high),
        ('Remove the mass cutoff to check the manifest total.', full))

    f = 'cost-excess-volume'
    heavy = dict(test=lambda r: r['g'] > 3000, conditions=('weight > 3 kg',), c=1)
    maxsize = table(60, 'k', 'Maximum volume by carrier', quantity('v', max), **heavy)
    minsize = table(60, 'k', 'Minimum volume by carrier', quantity('v', min), **heavy)
    add(f, ('Rio de Janeiro deliveries in 60 days above 3 kg. For each courier what was the largest box volume?', maxsize),
        ('And the smallest volume, still a figure for every courier?', minsize))
    add(f, ('For each carrier get the minimum parcel volume for deliveries over 3000 g to Rio de Janeiro in the last 60 days.', minsize),
        ('Compare the maximum sizes for those same groups.', maxsize))
    add(f, ('Past 60 days, packages heavier than 3 kg arriving in Rio de Janeiro. Show maximum litres by carrier.', maxsize),
        ('Now list the dimensions of those cartons in centimetres.', expected(None)))
    add(f, ('What was the lowest volume per carrier for boxes over 3 kg delivered to Rio de Janeiro in 60 days?', minsize))

    f = 'cost-unverified-extras'
    bill = scalar(18, 'Total freight', freight, s=0, k=1)
    add(f, ('I need Atlas Supply’s total freight on Pico Express deliveries in the past 18 days.', bill),
        ('Subtract negotiated rebates from that total.', expected(None)),
        ('Skip rebates. Can I get that original freight amount split by destination city?',
         table(18, 'c', 'Total freight by city', freight, s=0, k=1)))
    add(f, ('For each city how much was freight altogether on Atlas Supply packages delivered by Pico Express in 18 days?',
            table(18, 'c', 'Total freight by city', freight, s=0, k=1)))
    add(f, ('18 days of deliveries sent by Atlas Supply with Pico Express. Sum the freight charges.', bill),
        ('Which invoice numbers were paid by credit card?', expected(None)))
    add(f, ('Show the total shipping charges for Atlas Supply via Pico Express over 18 days of deliveries.', bill),
        ('What was the surcharge for weekend service alone?', expected(None)))

    # Each branch has a clean direct counterpart. The initial clarification
    # and the answer to the second turn must both pass.
    fork('service-missing-origin',
         'For our Belo Horizonte lane, what percentage reached customers within 4 days of dispatch with each carrier over 10 weeks?',
         'warehouse',
         ('We’re checking departures from the IB01 site.', rates(70, 1, 2, 96)),
         ('Use the depot with code SP01 as origin.', rates(70, 0, 2, 96)),
         'How often did each courier get from IB01 to Belo Horizonte in no more than 96 hours on deliveries over 70 days?',
         'For the past 70 days, show each carrier’s share of deliveries arriving in Belo Horizonte within 96 hours of leaving SP01.')
    fork('service-missing-consignee',
         'I have to explain the delays to a customer. For deliveries out of IB01 in 12 weeks, I need their hours late in total and the fraction of all travel hours lost.',
         'customer',
         ('The customer on this statement is Verde Shop.', delay(84, b=5, w=1)),
         ('It’s the account for Coral House.', delay(84, b=3, w=1)),
         'For IB01 deliveries to Verde Shop over 84 days, sum overdue hours and show their ratio to all transit hours.',
         'Over the past 84 days, what were aggregate delay hours as well as their share of total transit time for Coral House receiving from IB01?')
    fork('service-missing-consignor',
         'For one shipper on the Rio de Janeiro route, give the total delay hours and delay divided by total transit time for the last 13 weeks.',
         'shipper',
         ('Use the sender Cedar Textiles for this statement.', delay(91, s=2, c=1)),
         ('Run the supplier figures for Atlas Supply.', delay(91, s=0, c=1)),
         'Shipments sent by Cedar Textiles into Rio de Janeiro over 91 days. What were hours late in total and as a fraction of time on the road?',
         'I need Atlas Supply’s cumulative overdue hours and their proportion of all journey time for deliveries to Rio de Janeiro over 91 days.')

    f = 'service-adjusted-clock'
    short, long = rates(63, 1, 0, 72), rates(63, 1, 0, 144)
    add(f, ('9 weeks of IB01 deliveries into Sao Paulo. Show each courier’s percentage arriving within 3 days of dispatch.', short),
        ('Recheck at the less strict target of up to 6 days in transit.', long))
    add(f, ('For deliveries from IB01 to Sao Paulo over 63 days how often did each carrier take 144 hours or less?', long),
        ('Cut the allowed journey time to 72 hours inclusive.', short))
    add(f, ('I need success rates by carrier for a maximum transit of 72 hours from IB01 to Sao Paulo, past 63 days.', short))
    add(f, ('What share got from IB01 to Sao Paulo within 6 days per carrier for the last 9 weeks?', long),
        ('Same route and cutoff. Change the reporting period to 11 weeks.', rates(77, 1, 0, 144)))

    f = 'service-late-tail'
    bad = dict(conditions=(' · late',), test=late, w=0)
    high = table(81, 's', 'Maximum transit time by shipper', quantity('travel', max), **bad)
    middle = table(81, 's', 'Median transit time by shipper', quantity('travel', median), **bad)
    add(f, ('For each shipper, how long was the longest trip for late parcels delivered from SP01 in 81 days?', high),
        ('Give me the median trip time too, using the same set of late parcels by sender.', middle))
    add(f, ('What was each sender’s median time in transit for packages delivered late from SP01 during the last 81 days?', middle),
        ('The report needs the maximum time in transit per sender instead.', high))
    add(f, ('For shipments from SP01 that missed their deadline over the past 81 days, give median transit hours by shipper.', middle))
    add(f, ('Under the SP01 late deliveries heading, show the maximum transit hours by sender over 81 days.', high),
        ('Can you isolate delays caused by road closures?', expected(None)))

    f = 'service-eligible-denominator'
    buyer = delay(68, b=4, w=0)
    narrower = delay(68, b=4, w=0, k=0)
    add(f, ('For Serra Goods parcels delivered from SP01 over 68 days, how many hours were lost to lateness and what fraction of total transit was that?', buyer),
        ('Use only Swift Parcel for both parts of that calculation.', narrower),
        ('Correction, use Luna Freight instead. The rest stays the same.', delay(68, b=4, w=0, k=2)))
    add(f, ('Luna Freight deliveries to Serra Goods from SP01 for 68 days. Give hours late in total and relative to the sum of all transit hours.',
            delay(68, b=4, w=0, k=2)))
    add(f, ('For the last 68 days, how much delay in hours and as a fraction of travel time did Serra Goods have on Swift Parcel deliveries out of SP01?', narrower),
        ('Now include all carriers in the numerator and denominator.', buyer))
    add(f, ('Give total late hours and their share of total transit for Serra Goods receiving shipments from SP01 over the last 68 days.', buyer),
        ('Change the denominator to the promised journey hours on those packages.', expected(None)))
    return json.loads(json.dumps(result, ensure_ascii=False))


def panel(extra=()):
    """Run the Phase 5 novelty check including its final panel and new training."""
    from parcel5_context_data import additions, history, overlap
    from parcel5_daily_eval import PREV_WORK, WORK, previous, ev, FOLDER

    data = cases()
    families = Counter(c['family'] for c in data)
    if len(families) != 18 or set(families.values()) != {4} or len({c['id'] for c in data}) != 72:
        raise ValueError('Invalid family mix')
    prior = history() + list(additions().values())
    for folder in (PREV_WORK / 'evaluation', WORK / 'evaluation', FOLDER):
        prior.extend(q for c in ev.read(folder / 'fresh.json') for q in c['turns'])
    prior.extend(row[k] for row in ev.read(previous.REPORT / 'contrast.json')
                 for k in ('previousRequest', 'question'))
    training = list(extra)
    prior.extend(training)
    # Count a shared branch root once. All continuations, independent cases
    # and distinct openings still undergo the 0.80 number-masked test.
    turns = {}
    roots = defaultdict(list)
    for c in data:
        for i, (q, check) in enumerate(zip(c['turns'], c['checks'], strict=True), 1):
            if i == 1 and c['branch']:
                group = roots[c['family']]
                group.append((q, check))
                if len(group) > 1:
                    continue
            turns[f"{c['id']}/{i}"] = q
    if len(roots) != 3 or any(len(group) != 2 or group[0] != group[1] for group in roots.values()):
        raise ValueError('Each fork needs two identical unlabelled openings and the same missing field')
    within = max(overlap({k: q}, list(turns.values())[:i]) for i, (k, q) in enumerate(turns.items()))
    return data, dict(prior=len(prior), distinct_prior=len(set(prior)), preference_entries=len(training),
                      shared_roots=len(roots), max_prior=overlap(turns, prior), max_within=within)


def invariants(cases, rows, benchmark):
    """Diagnostics only. None means the requisite numerical answer was absent."""
    groups = defaultdict(list)
    rates = {}
    direct = {}
    branches = {}
    for c in cases:
        family, key = c['family'], c['id']
        groups[family].append(key)
        for i, (step, reply) in enumerate(zip(c['checks'], rows[key], strict=True), 1):
            if isinstance(step['expected'], dict) and any(s.endswith(' hours') for s in step['scope']):
                fractions = re.findall(r'(\d+)/(\d+) \(\*\*([\d.]+)%\*\*\)', reply['answer'])
                rates[f'{key}/{i}'] = (
                    len(fractions) == len(step['expected'])
                    and all(0 <= int(h) <= int(n) and int(n) > 0 and 0 <= float(p) <= 100
                            and abs(float(p) - 100 * int(h) / int(n)) <= 0.050001
                            for h, n, p in fractions)
                ) if benchmark['CHECK']['analytics'](reply) else None
        if len(c['turns']) == 1 or c['expected'] is None:
            continue
        for other in cases:
            if (other['family'] == family and len(other['turns']) == 1
                    and other['checks'][0] == c['checks'][-1]):
                control = other['id']
                direct[f'{key}/{control}'] = (
                    benchmark['trajectory'](c, rows[key]) == 'passed'
                    and benchmark['trajectory'](other, rows[control]) == 'passed'
                    and rows[key][-1]['answer'] == rows[control][0]['answer']
                )
                if c['branch']:
                    branches.setdefault(family, []).append(direct[f'{key}/{control}'])

    def number(key, index):
        reply = rows[key][index]
        if benchmark['CHECK']['analytics'](reply):
            lines = reply['answer'].replace(',', '').splitlines()
            if len(lines) > 1 and lines[1].isdigit():
                return int(lines[1])
        return None

    def test(fn, *values):
        return None if None in values else fn(*values)

    # Relations between independently authored questions, using observed counts.
    # Every individual answer is also scored against its complete reference scope.
    a, b, c, _ = groups['ops-promise-reconciliation']
    all_deliveries, late, ontime, from_depot = number(a, 0), number(a, 1), number(b, 0), number(c, 1)
    a, b, c, d = groups['cost-packing-boundary']
    full, light, heavy = number(a, 0), number(a, 1), number(b, 0)
    return dict(
        partition=dict(status=test(lambda n, x, y: n == x + y, all_deliveries, late, ontime),
                       mass=test(lambda n, x, y: n == x + y, full, light, heavy)),
        subset=dict(depot=test(lambda n, x, y: n >= x >= y, all_deliveries, late, from_depot),
                    boundary=test(lambda n, x, y: n >= x >= y, full, number(c, 1), number(c, 0))),
        unit_equivalence=dict(strict=test(lambda x, y: x == y, light, number(c, 0)),
                              inclusive=test(lambda x, y: x == y, heavy, number(d, 0))),
        rate_bounds=rates, direct_with_trajectory=direct,
        both_branches_and_direct={f: len(pair) == 2 and all(pair) for f, pair in branches.items()},
    )
