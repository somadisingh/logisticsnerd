"""Blind, family-grouped application holdout. No model calls or production imports.

Every key is derived from independent replay arithmetic. Pass only the frozen
benchmark's questions(cases) to the application. None of this module is input
to fitting, checkpoint selection or inference.
"""
from collections import Counter, defaultdict
import json
import re
from statistics import mean, median

from parcel5_context_conversations import _arithmetic


def cases():
    replay = _arithmetic()
    expected, count, table, select, flow, quote, rates, delay = (
        replay[key] for key in ('expected', 'count', 'table', 'select', 'flow', 'quote',
                                'rates', 'constrained_delay')
    )
    labels = replay['labels']
    batch = []

    def add(family, *steps, branch=False):
        turns, checks = zip(*steps)
        batch.append(dict(id=f'R6-{len(batch)+1:03d}', family=family, branch=branch,
                          turns=turns, checks=checks, **checks[-1]))

    def block(field=''):
        return expected(None, parcel_response=True, missing=field)

    def fork(family, prompt, field, *options):
        for text, standalone, result in options:
            add(family, (prompt, block(field)), (text, result), branch=True)
            add(family, (standalone, result))

    def measure(days, stat, metric, group=None, *, winner=None, test=lambda row: True,
                conditions=(), **filters):
        """Compute on exact replay units, then convert for the answer key."""
        op = {'mean': mean, 'total': sum, 'maximum': max, 'minimum': min, 'median': median}[stat]
        field, scale = {'freight': ('price', 100), 'weight': ('g', 1000), 'volume': ('v', 1000),
                        'transit time': ('travel', 3600)}[metric]

        def aggregate(rows):
            return op(r[field] for r in rows) / scale

        title = f'{stat} {metric}'
        if group:
            group_label = dict(w='warehouse', b='customer', k='carrier', s='shipper', c='city')[group]
            if winner:
                title = {max: 'highest ', min: 'lowest '}[winner] + title
            return table(days, group, f'{title.capitalize()} by {group_label}', aggregate, best=winner,
                         test=test, conditions=conditions, **filters)
        if winner:
            raise ValueError('A ranking needs a dimension')
        scope = [labels[k][v] for k, v in filters.items()] + list(conditions)
        rows = [r for r in select(days, **filters) if test(r)]
        return expected(aggregate(rows), '**' + title.capitalize() + '**', *scope,
                        days=days, scope_parts=len(scope))

    # One source of totals is an event ledger. The other is a report on both
    # directions at one depot. Neither is a delivery-date count.
    f = 'count-dock-ledgers'
    incoming = table(26, 'w', 'Parcels received by warehouse', event='received')
    outgoing = table(26, 'w', 'Parcels shipped by warehouse', event='sent')
    add(f, ('How many parcels did each depot take in over the past 26 days?', incoming),
        ('Can you look up units sent out over those dates for each depot too?', outgoing))
    add(f, ('Break down the parcel count by warehouse on the dispatch register for the last 26 days.', outgoing))
    add(f, ('IB01 stock check for the last 26 days. Show units in and units out.', flow(26, 1)),
        ('Can you run both figures again for SP01?', flow(26, 0)))
    add(f, ('For the past 26 days at SP01 how many parcels came in and how many went out?', flow(26, 0)))

    f = 'count-carton-cutoff'
    common = 'volume <= 24 L'
    pack = count(40, common, test=lambda r: r['v'] <= 24000, k=1)
    above = count(40, common, 'weight > 0.75 kg',
                  test=lambda r: r['v'] <= 24000 and r['g'] > 750, k=1)
    up_to = count(40, common, 'weight <= 0.75 kg',
                  test=lambda r: r['v'] <= 24000 and r['g'] <= 750, k=1)
    exact = count(40, common, 'weight = 0.75 kg',
                  test=lambda r: r['v'] <= 24000 and r['g'] == 750, k=1)
    add(f, ('How many packages of 24 litres or less did Pico Express deliver in the last 40 days?', pack),
        ('From that pool how many were over 750 grams?', above))
    add(f, ('Tally Pico Express deliveries across 40 days with volume up to 24000 cm³ and mass above 0.75 kg.', above))
    add(f, ('Pico Express, last 40 days. Count deliveries no heavier than 750 g that fit the 24 L volume cap.', up_to),
        ('For checking the scale, keep the volume cap but count only those weighing exactly 750 g.', exact))
    add(f, ('Count parcels weighing exactly 0.75 kg no larger than 0.024 m³ delivered by Pico Express over 40 days.', exact))

    f = 'count-account-reach'
    reach = dict(conditions=('weight > 3 kg',), test=lambda r: r['g'] > 3000, c=2)

    def accounts(rows):
        return len({r['b'] for r in rows})

    by_sender = table(45, 's', 'Distinct customers by shipper', accounts, **reach)
    top_sender = table(45, 's', 'Highest distinct customers by shipper', accounts, best=max, **reach)
    by_carrier = table(45, 'k', 'Distinct customers by carrier', accounts, **reach)
    add(f, ('For deliveries above 3 kg to Belo Horizonte across 45 days, how many different customers did each sender reach?', by_sender),
        ('Which sender led on that figure? Keep joint leaders.', top_sender))
    add(f, ('Who served the most unique buyers among shippers delivering over 3000 grams per parcel into Belo Horizonte in the past 45 days? Show ties.', top_sender))
    add(f, ('Belo Horizonte, previous 45 days. Count the distinct buyers per carrier for deliveries heavier than 3 kg.', by_carrier),
        ('Regroup by shipper. Still counting each customer once in each group.', by_sender))
    add(f, ('Each shipper’s number of different buyers in Belo Horizonte for parcels exceeding 3 kg delivered during the last 45 days?', by_sender))

    # The same quote can be assembled over three turns or requested directly.
    f = 'freight-quote-assembly'
    for mass, answer, direct in (
        (1650, 'The packing slip says 1650 g including padding.',
         'How much to ship one 1.65 kg box of 17 litres to Sao Paulo?'),
        (890, 'Gross mass came to 0.89 kg with the tape.',
         'For a 17000 cm³ carton weighing 890 grams going to Sao Paulo, can I get a shipping quote?'),
    ):
        result = quote(0, mass, 17000)
        add(f, ('Could you price a shipment for a sample carton taking up 17 litres?', block('city')),
            ('The receiving office is in Sao Paulo.', block('weight')), (answer, result), branch=True)
        add(f, (direct, result))

    f = 'freight-invoice-or-estimate'
    invoice = measure('month', 'total', 'freight', c=2, conditions=('weight >= 1.8 kg',),
                      test=lambda r: r['g'] >= 1800)
    estimate = quote(2, 1800, 14500)
    add(f, ('Last calendar month, what was the combined freight bill on deliveries of 1.8 kg and up to Belo Horizonte?', invoice),
        ('Separate question for a new consignment. What should a 14500 cm³ parcel weighing 1800 g cost to send to Belo Horizonte?', estimate))
    add(f, ('Budget for one package going to Belo Horizonte, 14.5 L and 1.8 kg. Estimate the freight please.', estimate))
    add(f, ('Can I get a freight estimate to Belo Horizonte for one package of 1800 grams occupying 14.5 litres?', estimate),
        ('Back to actuals. Sum what we spent shipping boxes at least 1800 g to Belo Horizonte on deliveries last month.', invoice))
    add(f, ('What did we pay overall last month for freight on parcels delivered to Belo Horizonte weighing 1.8 kg or more?', invoice))

    f = 'freight-light-bulky'
    bulky = dict(conditions=('weight < 2 kg', 'volume > 12 L'),
                 test=lambda r: r['g'] < 2000 and r['v'] > 12000)
    median_bill = measure(39, 'median', 'freight', 'k', **bulky)
    max_bill = measure(39, 'maximum', 'freight', 'k', **bulky)
    add(f, ('For the previous 39 days, boxes below 2 kg but over 12 litres. Show median freight paid per courier on those deliveries.', median_bill),
        ('I need the biggest individual charge with each courier too.', max_bill))
    add(f, ('Per carrier, what was the highest shipping charge for a parcel under 2000 g and larger than 12000 cm³ delivered in 39 days?', max_bill))
    add(f, ('Past 39 days of deliveries under 2 kg yet above 12 L. Give me the total freight across all carriers.',
            measure(39, 'total', 'freight', **bulky)),
        ('Can we see that spend broken out by carrier?', measure(39, 'total', 'freight', 'k', **bulky)),
        ('For each of those companies change the statistic to the median charge.', median_bill))
    add(f, ('How much was freight at the median for each carrier if we take deliveries over 12 L and below 2 kg from the last 39 days?', median_bill))

    f = 'weight-carrier-loads'
    restriction = dict(conditions=('volume <= 15 L', 'transit time > 96 hours'),
                       test=lambda r: r['v'] <= 15000 and r['travel'] > 96*3600)
    loads = measure(51, 'total', 'weight', 'k', **restriction)
    lightest = measure(51, 'total', 'weight', 'k', winner=min, **restriction)
    add(f, ('What was the combined weight per carrier on deliveries in the last 51 days that took more than 4 days and occupied at most 15 L apiece?', loads),
        ('Which carrier hauled the least weight in total in that set?', lightest))
    add(f, ('Find the courier with the smallest total mass delivered over the previous 51 days. Limit the comparison to transit above 96 hours and volume up to 15000 cm³.', lightest))
    add(f, ('For parcels of 15 litres or less delivered in 51 days, sum the kilos per carrier.',
            measure(51, 'total', 'weight', 'k', conditions=('volume <= 15 L',), test=lambda r: r['v'] <= 15000)),
        ('Only keep the ones where the journey ran longer than 96 hours.', loads))
    add(f, ('List total kilograms for each courier for deliveries over 4 days in transit and no larger than 0.015 m³ in the last 51 days.', loads))

    f = 'weight-city-statistics'
    wt = measure(63, 'mean', 'weight', 'c', b=0)
    bill = measure(63, 'mean', 'freight', 'c', b=0)
    typical = measure(63, 'median', 'weight', 'c', b=0)
    add(f, ('For deliveries to Azul Market in 9 weeks, how heavy was the average parcel in each city?', wt),
        ('Is the median weight similar? Give me the medians for those cities.', typical))
    add(f, ('Show Azul Market’s median parcel weight by destination on deliveries across the last 63 days.', typical))
    add(f, ('Across 63 days of Azul Market arrivals, list the mean freight charge by city.', bill),
        ('I picked the currency column by mistake. Use average parcel weight per city instead.', wt))
    add(f, ('Azul Market, last 9 weeks. What did each package weigh on average for deliveries grouped by destination city?', wt))

    f = 'weight-shipper-samples'
    small = dict(conditions=('on time', 'volume < 8 L'), test=lambda r: not r['late'] and r['v'] < 8000)
    max_w = measure(74, 'maximum', 'weight', 's', **small)
    min_w = measure(74, 'minimum', 'weight', 's', **small)
    add(f, ('Shipments under 8 litres that made their promised dates in the last 74 days. What was the heaviest parcel from each sender in kg?', max_w),
        ('Could you pull the lightest weight from each of those groups as well?', min_w))
    add(f, ('Give me the minimum parcel mass by shipper for on-time deliveries smaller than 8000 cm³ over the past 74 days.', min_w),
        ('Use the same set for the maximum weight by shipper.', max_w))
    add(f, ('List the highest individual weight per shipper for boxes below 8 L delivered by promise over 74 days.', max_w))
    add(f, ('Minimum weight for each sender among deliveries under 8 L that arrived on time these last 74 days?', min_w))

    f = 'volume-origin-storage'
    storage = dict(s=1, conditions=('weight >= 1.25 kg',), test=lambda r: r['g'] >= 1250)
    depot_space = measure('month', 'total', 'volume', 'w', **storage)
    all_space = measure('month', 'total', 'volume', **storage)
    add(f, ('Planning floor space. What was the total volume of Nova Trade parcels weighing at least 1250 g delivered last month?', all_space),
        ('Can we allocate the litres to each origin warehouse?', depot_space))
    add(f, ('In the previous calendar month how many litres altogether came from each depot on Nova Trade deliveries of 1.25 kg or heavier?', depot_space))
    add(f, ('Add up the volume of deliveries from Nova Trade last month.',
            measure('month', 'total', 'volume', s=1)),
        ('I just need the portion from packages of 1.25 kg and above.', all_space))
    add(f, ('Last month, Nova Trade as sender. Combined volume for all their deliveries weighing 1250 grams or more?', all_space))

    f = 'volume-long-journeys'
    long = dict(c=1, conditions=('transit time > 120 hours', 'weight <= 2.5 kg'),
                test=lambda r: r['travel'] > 120*3600 and r['g'] <= 2500)
    peak = measure(43, 'maximum', 'volume', **long)
    center = measure(43, 'median', 'volume', **long)
    add(f, ('For Rio de Janeiro deliveries in 43 days, what was the largest parcel volume where the trip exceeded 5 days but the box weighed at most 2.5 kg?', peak),
        ('Use the median volume to get a sense of a typical parcel from that set.', center))
    add(f, ('Over the past 43 days in Rio de Janeiro take arrivals up to 2500 g with transit above 120 hours. Median size in litres?', center))
    add(f, ('Rio de Janeiro deliveries over the last 43 days taking longer than 5 days. What was the biggest box in litres?',
            measure(43, 'maximum', 'volume', c=1, conditions=('transit time > 120 hours',),
                    test=lambda r: r['travel'] > 120*3600)),
        ('Set an upper weight limit of 2500 grams inclusive for that maximum.', peak))
    add(f, ('Maximum volume of any parcel no heavier than 2.5 kg delivered into Rio de Janeiro during the past 43 days after more than 120 hours on the road?', peak))

    f = 'volume-damage-review'
    damaged = measure(37, 'total', 'volume', b=1, k=2)
    by_origin = measure(37, 'total', 'volume', 'w', b=1, k=2)
    add(f, ('How much volume did Luna Freight deliver to Lima Home altogether in the last 37 days?', damaged),
        ('How many litres of that belonged to cartons marked as crushed?', block()),
        ('Drop the damage question. Split the original total by warehouse of origin.', by_origin))
    add(f, ('Over 37 days, give each depot’s total litres delivered to Lima Home by Luna Freight.', by_origin))
    add(f, ('For the last 37 days I need the combined cubic volume of dented boxes delivered by Luna Freight to Lima Home.', block()),
        ('Leave dents out of it. What was the total volume of all Luna Freight deliveries to Lima Home over 37 days?', damaged))
    add(f, ('Add up litres for the parcels Lima Home received through Luna Freight in the past 37 days.', damaged))

    f = 'transit-promise-overrun'
    missed = dict(s=0, conditions=(' · late',), test=lambda r: r['late'] > 0)
    duration = measure(83, 'total', 'transit time', **missed)
    overrun = delay(83, s=0)
    add(f, ('For Atlas Supply deliveries that missed the promise over the last 83 days, add up the full trip durations in hours.', duration),
        ('For the whole Atlas Supply account over those dates, how many hours behind promise in total and what share of all transit time?', overrun))
    add(f, ('Across Atlas Supply deliveries in the previous 83 days, give hours of lateness in total and as a fraction of all journey hours.', overrun))
    add(f, ('On Atlas Supply deliveries over 83 days, what was the mean time in transit for those that arrived late?',
            measure(83, 'mean', 'transit time', **missed)),
        ('Use cumulative time in transit for the same late deliveries.', duration))
    add(f, ('Sum the complete transit hours for all parcels from Atlas Supply delivered after the promised date in the last 83 days.', duration))

    f = 'transit-account-mix'
    selected = dict(conditions=('weight > 1.1 kg', 'volume < 16 L'),
                    test=lambda r: r['g'] > 1100 and r['v'] < 16000)
    trip = measure(55, 'mean', 'transit time', 'b', **selected)
    slow = measure(55, 'mean', 'transit time', 'b', winner=max, **selected)
    add(f, ('Over the last 55 days of deliveries by customer, what was the average journey length in hours for parcels under 16 litres and heavier than 1.1 kg?', trip),
        ('Just the customer with the longest average transit time please.', slow))
    add(f, ('Which buyer had the highest mean travel time for deliveries over 1100 g but below 16000 cm³ during the previous 55 days?', slow))
    add(f, ('By customer for the past 55 days, how long did deliveries of parcels exceeding 1.1 kg take on average?',
            measure(55, 'mean', 'transit time', 'b', conditions=('weight > 1.1 kg',),
                    test=lambda r: r['g'] > 1100)),
        ('Exclude any occupying 16 L or more and keep the weight rule.', trip))
    add(f, ('Past 55 days, delivered boxes of more than 1100 grams and less than 16 L. Show each customer’s mean transit hours.', trip))

    f = 'transit-calendar-shift'
    previous = measure('month', 'median', 'transit time', k=0, w=1)
    rolling = measure(30, 'median', 'transit time', k=0, w=1)
    add(f, ('Swift Parcel from IB01. What was the median number of hours in transit on deliveries last calendar month?', previous),
        ('Our dashboard uses a rolling 30 days. Can you switch the period to that?', rolling))
    add(f, ('What was the median journey time for packages Swift Parcel delivered out of IB01 over the past 30 days?', rolling))
    add(f, ('Median transit time please for Swift Parcel deliveries in 30 days from IB01.', rolling),
        ('Make it the previous calendar month for the month-end sheet.', previous))
    add(f, ('For last month’s arrivals dispatched by Swift Parcel from IB01, what was the median transit duration?', previous))

    f = 'carrier-service-standards'
    promise, brief, relaxed = (rates(86, 0, 1, h) for h in (None, 120, 192))
    add(f, ('Compare couriers on the percentage delivered by the promised date from SP01 into Rio de Janeiro in the last 86 days.', promise),
        ('For that comparison change the target to arrival within 5 days of dispatch.', brief))
    add(f, ('How often did each carrier complete the SP01 to Rio de Janeiro run in 120 hours or less over the past 86 days?', brief),
        ('What are their rates if we allow up to 8 days instead?', relaxed))
    add(f, ('For the previous 86 days give the share per carrier that made it from SP01 to Rio de Janeiro in no more than 192 hours.', relaxed),
        ('Now measure against the promised delivery date for each shipment.', promise))
    add(f, ('SP01 departures bound for Rio de Janeiro. What share of deliveries in 86 days hit their promised date, broken out by carrier?', promise))

    f = 'carrier-lane-corrections'
    incorrect = rates(59, 0, 2, 168)
    destination = rates(59, 0, 0, 168)
    origin = rates(59, 1, 2, 168)
    add(f, ('Dispatch desk at SP01 here. Rate each carrier on delivery to Belo Horizonte within 7 days of shipment across the past 59 days.', incorrect),
        ('I was looking at a different lane. Replace the destination with Sao Paulo.', destination))
    add(f, ('Over a 59 day reporting window, what percentage of SP01 deliveries to Sao Paulo made it within 168 hours of departure by carrier?', destination))
    add(f, ('Past 59 days to Belo Horizonte from SP01. How often did each courier deliver within 7 days?', incorrect),
        ('Sorry, those trucks left IB01. Correct the origin for me.', origin))
    add(f, ('For IB01 to Belo Horizonte deliveries in 59 days compare carrier success rates with a maximum travel time of 168 hours.', origin))

    fork('carrier-incomplete-lane',
         'My IB01 dispatch report covers 76 days. On one route, what share of each courier’s deliveries took at most 9 days in transit?',
         'city',
         ('It’s the run to Rio de Janeiro this time.',
          'Out of IB01 into Rio de Janeiro, what fraction arrived within 216 hours by courier over the last 76 days?',
          rates(76, 1, 1, 216)),
         ('The city at the receiving end is Sao Paulo.',
          'Compare carriers for the past 76 days by percentage delivered within 9 days of leaving IB01 for Sao Paulo.',
          rates(76, 1, 0, 216)))

    fork('delay-receiving-desk',
         'A buyer wants a service review of their deliveries by Pico Express. Across the last 99 days, show total hours past due and what share of total transit hours that is.',
         'customer',
         ('Please pull the account for Sol Stores.',
          'For Sol Stores receiving via Pico Express, what fraction of journey hours was lost to lateness in 99 days? Include the aggregate hours late.',
          delay(99, b=2, k=1)),
         ('That’s for our customer Azul Market.',
          'Add up hours beyond the promise and divide by total time in transit on Pico Express deliveries to Azul Market over 99 days. Give both numbers.',
          delay(99, b=0, k=1)))

    fork('delay-sender-review',
         'Using Swift Parcel deliveries from the last 57 days, can I get cumulative hours of delay for a particular sender and their proportion of all transit hours?',
         'shipper',
         ('I have Nova Trade as the supplier here.',
          'For Nova Trade shipments with Swift Parcel over the past 57 days, state the total lateness in hours and as a fraction of overall travel time.',
          delay(57, s=1, k=0)),
         ('Use Vale Goods on the sending side.',
          'I need the time lost after promise on Swift Parcel deliveries for shipper Vale Goods in 57 days. Show aggregate hours and the ratio to all hours in transit.',
          delay(57, s=3, k=0)))

    f = 'delay-carrier-exposure'
    whole = delay(71, b=3, c=1)
    limited = delay(71, b=3, c=1, k=1)
    replacement = delay(71, b=3, c=1, k=2)
    add(f, ('For Coral House receipts in Rio de Janeiro over the last 71 days, total the hours overdue and express them as a proportion of all transit hours.', whole),
        ('Isolate Pico Express in that calculation.', limited),
        ('I copied the wrong courier. Substitute Luna Freight.', replacement))
    add(f, ('Over 71 days on Luna Freight deliveries to Coral House in Rio de Janeiro, what were hours late in total and relative to all transit time?', replacement))
    add(f, ('Coral House in Rio de Janeiro, last 71 days of deliveries. How many hours past the deadline in all and what fraction of cumulative travel hours was that?', whole),
        ('Only the parcels brought by Pico Express, for the delay and the denominator.', limited))
    add(f, ('Report the sum of overdue hours plus delay as a share of all shipment time for Pico Express deliveries to Coral House in Rio de Janeiro over 71 days.', limited))

    # Unavailable quantities and unsupported attributes must never receive a
    # checked partial result. Later requests can independently be answerable.
    f = 'unavailable-insurance'
    add(f, ('How much was paid out for lost parcel claims to Verde Shop over the last 32 days?', block()),
        ('For a different report, total the freight charges on deliveries to Verde Shop over 32 days.',
         measure(32, 'total', 'freight', b=5)))
    add(f, ('Give me the insurance premium for sending a 9 litre, 1.4 kg box to Rio de Janeiro.', block()))
    add(f, ('What did we spend in freight on parcels sent by Cedar Textiles and delivered over the last 24 days?',
            measure(24, 'total', 'freight', s=2)),
        ('Of that bill, how much was an overcharge compared with our contracted tariff?', block()))
    add(f, ('Over the last 32 days what was the total shipping charge for deliveries to Verde Shop?', measure(32, 'total', 'freight', b=5)),
        ('What was the declared value of the contents of those consignments?', block()))

    f = 'unavailable-operating-cost'
    add(f, ('What was the average fuel burn in litres on Luna Freight deliveries over the previous 50 days?', block()))
    add(f, ('For the last 6 weeks, which carrier had the lowest carbon emissions in kg on the deliveries out of IB01?', block()))
    add(f, ('Show total transit hours for arrivals at Serra Goods across the past 11 weeks.',
            measure(77, 'total', 'transit time', b=4)),
        ('How many paid hours of driver overtime did that require?', block()))
    add(f, ('How much did each depot spend on electricity for refrigeration last month?', block()),
        ('On a separate topic, what was the average package volume by depot on deliveries last month?',
         measure('month', 'mean', 'volume', 'w')))

    f = 'scope-buyer-promises'
    total = count(66, b=4, w=1)
    late = count(66, ' · late', b=4, w=1, test=lambda r: r['late'] > 0)
    ontime = count(66, 'on time', b=4, w=1, test=lambda r: not r['late'])
    add(f, ('How many arrivals did Serra Goods have from IB01 during the past 66 days?', total),
        ('What number were past the promised date?', late),
        ('Of those, how many were brought by Swift Parcel?', count(66, ' · late', b=4, w=1, k=0, test=lambda r: r['late'] > 0)))
    add(f, ('From IB01 how many parcels were delivered to Serra Goods by the promised date across the last 66 days?', ontime))
    add(f, ('For Serra Goods orders coming out of IB01, count late deliveries in the previous 66 days.', late),
        ('Count the ones that arrived on time instead.', ontime))
    add(f, ('Over 66 days how many packages did IB01 deliver to buyer Harbour Electric?', block()),
        ('I misread the account name. Give me the count delivered from IB01 to Serra Goods in the last 66 days.', total))

    return json.loads(json.dumps(batch, ensure_ascii=False))


def guide_cases():
    """Optional routing-only controls. Guide responses use a different scorer."""
    return [dict(id=f'R6-G{i}', family='guide-report-help', turns=[text]) for i, text in enumerate((
        'How do I ask for a breakdown without accidentally changing the date range?',
        'Can you explain the difference between promised delivery and a transit limit?',
        'What information should I gather before requesting a quote for my package?',
        'I’m onboarding a colleague. How would you explain the difference between a sender and a courier?',
    ), 1)]


def prior_questions():
    """Extend the original numeric-masked overlap screen, loading no outcome files."""
    from parcel5_context_data import additions, history
    from parcel5_daily_eval import PREV_WORK, WORK, previous, ev, FOLDER
    from parcel6_model import FOLDER as OLD
    from parcel6_train import REPORT

    prior = history() + list(additions().values())
    for folder in (PREV_WORK / 'evaluation', WORK / 'evaluation', FOLDER, OLD):
        prior.extend(q for c in ev.read(folder / 'fresh.json') for q in c['turns'])
    for row in ev.read(previous.REPORT / 'contrast.json'):
        prior.extend(row['previousRequest'].splitlines())
        prior.append(row['question'])
    for r in ev.read(REPORT / 'pairs.json'):
        prior.append(json.loads(r['user'])['question'] if r['task'] == 'coverage' else r['user'])
    return prior


def panel(extra=()):
    """Return only trajectory-compatible chats. Screen the separate guide items as well."""
    from parcel5_context_data import overlap

    data = cases()
    families = Counter(c['family'] for c in data)
    if (len(families) != 24 or set(families.values()) != {4}
            or Counter(len(c['turns']) for c in data) != {1: 45, 2: 45, 3: 6}
            or len({c['id'] for c in data}) != 96):
        raise ValueError('Invalid panel composition')
    turns = {}
    forks = defaultdict(list)
    parts = Counter()
    for c in data:
        for i, (question, step) in enumerate(zip(c['turns'], c['checks'], strict=True), 1):
            if step['expected'] is None and not step['parcel_response']:
                raise ValueError('A blocked request must receive a parcel response')
            parts['numeric' if step['expected'] is not None else
                  'clarification' if step['missing'] else 'unsupported'] += 1
            if c['branch'] and i < len(c['turns']):
                # The sole repeated text allowed is an exact prefix leading to
                # two different completions in an explicitly paired family.
                key = c['family'], i
                forks[key].append((question, step))
                if len(forks[key]) > 1:
                    continue
            turns[f"{c['id']}/{i}"] = question
    if (len(forks) != 5 or len({f for f, _ in forks}) != 4
            or any(len(row) != 2 or row[0] != row[1] or not row[0][1].get('missing')
                   for row in forks.values())):
        raise ValueError('Invalid clarification fork')
    if parts != {'numeric': 132, 'clarification': 10, 'unsupported': 11}:
        raise ValueError('Unexpected step mix')
    guides = guide_cases()
    turns.update({c['id']: c['turns'][0] for c in guides})
    before = prior_questions()
    training = list(extra)
    if any(not isinstance(q, str) or not q.strip() for q in training):
        raise ValueError('Supply extra training and development questions as strings')
    prior = before + training
    within = max(overlap({key: q}, list(turns.values())[:i]) for i, (key, q) in enumerate(turns.items()))
    past = overlap(turns, before)
    current = overlap(turns, training)
    return data, dict(prior=len(prior), distinct_prior=len(set(prior)), preference_entries=len(training),
                      shared_roots=4, shared_prefix_turns=len(forks), steps=dict(parts),
                      distinct_turns=len(turns)-len(guides), extra_guide_controls=len(guides),
                      max_prior=max(past, current), max_historical=past, max_extra=current,
                      max_within=within)


def invariants(cases, rows, benchmark):
    """Supplement the frozen grades with relations among observed answers.

    None denotes an absent numerical result. Direct pairs require two complete
    correct trajectories. The stricter identity check also compares formatting.
    """
    groups = defaultdict(list)
    rates = {}
    bounds = {}
    passed = {}
    for c in cases:
        key = c['id']
        groups[c['family']].append(key)
        passed[key] = benchmark['trajectory'](c, rows[key]) == 'passed'
        for i, (step, reply) in enumerate(zip(c['checks'], rows[key], strict=True)):
            if c['family'].startswith('carrier-') and step['expected'] is not None:
                found = {}
                present = benchmark['CHECK']['analytics'](reply)
                if present:
                    for name in step['expected']:
                        match = re.search(re.escape(name) + r' +(\d+)/(\d+) \(\*\*([\d.]+)%\*\*\)', reply['answer'])
                        if match:
                            found[name] = (int(match[1]), int(match[2]), float(match[3]))
                rates[key, i] = found
                bounds[f'{key}/{i+1}'] = (
                    set(found) == set(step['expected'])
                    and all(0 <= h <= n and n > 0 and 0 <= p <= 100 and abs(p - 100*h/n) <= 0.050001
                            for h, n, p in found.values())
                ) if present else None

    direct, equal, forks = {}, {}, defaultdict(list)
    for c in cases:
        if len(c['turns']) == 1 or c['expected'] is None:
            continue
        for other in cases:
            if (other['family'] != c['family'] or len(other['turns']) != 1
                    or other['checks'][0] != c['checks'][-1]):
                continue
            edit, control = c['id'], other['id']
            pair = f'{edit}/{control}'
            direct[pair] = passed[edit] and passed[control]
            equal[pair] = direct[pair] and rows[edit][-1]['answer'] == rows[control][0]['answer']
            if c['branch']:
                forks[c['family']].append(direct[pair])

    def answer(key, i):
        reply = rows[key][i]
        if benchmark['CHECK']['analytics'](reply):
            return reply['answer'].replace(',', '').replace('**', '')
        return ''

    def number(key, i=0):
        match = re.match(r'Deliveries\n(\d+)\n', answer(key, i))
        return int(match[1]) if match else None

    def test(fn, *args):
        return None if None in args else fn(*args)

    def table(key, i):
        values = re.findall(r'^([^\n·]+) · (\d+(?:\.\d+)?)(?: kg| L| hours| BRL)?$',
                            answer(key, i), re.MULTILINE)
        return {name: float(n) for name, n in values} or None

    def nested(smaller, larger):
        return set(smaller) == set(larger) and all(smaller[k] <= larger[k] for k in smaller)

    # The cutoff is represented in grams and kilograms with two volume units.
    a, b, c, d = groups['count-carton-cutoff']
    total, above, up_to, exact = number(a), number(a, 1), number(c), number(c, 1)
    partition = dict(packing=test(lambda n, x, y: n == x + y, total, above, up_to))
    subset = dict(packing=test(lambda n, x, y: n >= x >= y, total, up_to, exact))
    units = dict(strict=test(lambda x, y: x == y, above, number(b)),
                 equality=test(lambda x, y: x == y, exact, number(d)))

    a, b, _, _ = groups['scope-buyer-promises']
    partition['status'] = test(lambda n, x, y: n == x + y, number(a), number(a, 1), number(b))
    subset['status'] = test(lambda n, x, y: n >= x >= y, number(a), number(a, 1), number(a, 2))

    a, b, c, d = groups['count-dock-ledgers']
    received, shipped = table(a, 0), table(b, 0)
    dock = {}
    for key, site in ((c, 'IB01'), (d, 'SP01')):
        result = re.search(re.escape(site) + r' received (\d+) units and shipped (\d+) units\. '
                           r'Net change was ([+-]?\d+) units', answer(key, 0))
        dock[site] = test(lambda x, y, z: (x.get(site), y.get(site)) == z[:2] and z[0]-z[1] == z[2],
                          received, shipped, tuple(map(int, result.groups())) if result else None)

    a, _, _, _ = groups['weight-shipper-samples']
    b, _, _, _ = groups['freight-light-bulky']
    _, _, c, _ = groups['weight-carrier-loads']
    grouped = dict(weight=test(nested, table(a, 1), table(a, 0)),
                   freight=test(nested, table(b, 0), table(b, 1)),
                   carrier_load=test(nested, table(c, 1), table(c, 0)))

    a, b, _, _ = groups['carrier-service-standards']
    fast, slow = rates[a, 1], rates[b, 1]
    monotone = (bounds[f'{a}/2'] and bounds[f'{b}/2'] and set(fast) == set(slow)
                and all(fast[k][1] == slow[k][1] and fast[k][0] <= slow[k][0] for k in fast)
                if fast and slow else None)
    return dict(partition=partition, subset=subset, unit_equivalence=units, ledger=dock,
                grouped=grouped, rate_bounds=bounds, rate_monotonicity={'longer_deadline': monotone},
                direct_with_trajectory=equal, direct_both_correct=direct,
                both_branches_and_direct={f: len(v) == 2 and all(v) for f, v in forks.items()})
