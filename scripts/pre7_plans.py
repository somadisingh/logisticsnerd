"""Author standalone supervision from known intent, then compile through the frozen task API.

There is no inverse parser here. Labels and language are emitted together. Neither
this module nor its example library belongs in a model or application process.
"""
from collections import Counter
from dataclasses import dataclass, field
import json
from pathlib import Path
import random
import subprocess

from parcel16_data import Access, Selection, THROUGH, catalog, describe, offer, resolve
from logistics_persistence.semantics.catalog import AGGREGATES, DIMENSIONS, QUANTITIES

NODE = Path(__file__).with_suffix('.mjs')
OPTIONS = catalog()
COMPARISONS = {
    'greater_than': ('above {}', 'exceeding {}', 'over {}', 'more than {}', 'strictly greater than {}'),
    'at_least': ('at least {}', 'no less than {}', '{} or more', 'at or above {}', 'starting at {} inclusive'),
    'less_than': ('under {}', 'below {}', 'less than {}', 'strictly below {}', 'strictly less than {}'),
    'at_most': ('at most {}', 'up to {}', 'no more than {}', '{} or less', 'not exceeding {}'),
    'equal': ('equal to {}', 'exactly {}', 'precisely {}', 'matching {} exactly', 'of exactly {}'),
}
SHIPPING = {
    'weight': ('parcel weight', 'shipment mass', 'weight in kg', 'package weight'),
    'volume': ('box volume', 'volume in litres', 'parcel volume', 'package volume'),
    'freight': ('freight charged', 'shipping cost', 'billed freight', 'freight charge'),
    'transit': ('travel time', 'transit duration', 'hours in transit', 'journey time'),
}
OPERATIONS = {
    'avg': ('average {}', 'mean {}', 'arithmetic mean of {}'),
    'sum': ('total {}', 'combined {}', 'sum of {}'),
    'min': ('minimum {}', 'smallest individual {}', 'lowest {}'),
    'max': ('maximum {}', 'largest individual {}', 'highest {}'),
    'median': ('median {}', 'median of {}', 'middle value of {}'),
}
NOUN = {
    'warehouse': ('warehouse', 'origin depot', 'dispatch warehouse'),
    'city': ('destination city', 'city of delivery', 'receiving city'),
    'carrier': ('carrier', 'courier', 'transport provider'),
    'customer': ('customer', 'buyer', 'recipient'),
    'shipper': ('shipper', 'sender', 'sending company'),
}
PLURAL = {
    'warehouse': ('warehouses', 'origin depots'),
    'city': ('destination cities', 'cities of delivery'),
    'carrier': ('carriers', 'couriers'),
    'customer': ('customers', 'buyers'),
    'shipper': ('shippers', 'senders'),
}
BIND = {
    'warehouse': ('Origin warehouse is {}', 'Departures from {}', 'Shipped out of {}'),
    'city': ('Destination city is {}', 'Delivered in {}', 'Headed to {}'),
    'carrier': ('Carried by {}', 'Courier is {}', 'Handled by {}'),
    'customer': ('For buyer {}', 'Recipient is {}', 'Delivered to {}'),
    'shipper': ('From sender {}', 'Sent by {}', 'Shipper is {}'),
}
EXTRA = (
    'Only include parcels insured in full', 'Restrict this to fragile merchandise', 'Exclude damaged cartons',
    'Only those with signed receipts', 'Only for customers with a loyalty card', 'Use cash payments only',
    'Leave out deliveries returned by the customer', 'Include just refrigerated cargo',
    'Omit goods that incurred toll charges', 'Only when the courier used an electric vehicle',
    'Require proof of an attempted delivery', 'Exclude shipments in plastic wrapping',
    'Restrict this to buyers who complained', 'Include only parcels sent by air',
    'Exclude boxes that had to be relabelled', 'Include premium members only',
)
ADDITIONAL = ('Also give me the cost of packing supplies', 'Show tax paid as well',
              'Include the driver names in the breakdown', 'Add an average delay forecast for next week',
              'Also show the length of the longest edge', 'Include total mileage as a second figure')
CALENDAR = {
    'default': ('Across the full reporting window', 'Using the standard history', 'Across available records'),
    'yesterday': ('Looking at yesterday', 'Yesterday only', 'For yesterday'),
    'last week': ('Over the last week', 'During the past week', 'For the last week'),
    'last month': ('Last calendar month', 'For last month', 'During the previous month'),
    'this month': ('This month to date', 'So far this month', 'During the current calendar month'),
}
# Vary the order of time, metric, group and restrictions. Reserve complete requests,
# vocabulary combinations and metric-by-group assignments for development.
PROMPTS = (
    'For completed shipments, show {value}{group}. {terms}.',
    '{terms}. What was the {value}{group} for those deliveries?',
    'Can I get the {value}{group}? Use delivered parcels only. {terms}.',
    'Delivery data, please. {terms}. I need the {value}{group}.',
    'Report the {value}{group} for packages delivered under these constraints. {terms}.',
    'My delivery report has these limits. {terms}. Calculate the {value}{group}.',
    '{terms}. Pull the {value}{group} from the completed deliveries.',
    'Looking at delivered packages, what is the {value}{group}? {terms}.',
    'Work out the {value}{group} on our delivery records. {terms}.',
    '{terms}. We are checking completed deliveries. Give us the {value}{group}.',
    'Use these delivery criteria for a briefing. {terms}. The figure we want is the {value}{group}.',
    'I want to see the {value}{group} from deliveries matching my selection. {terms}.',
)
# Each family has five legal positives plus a closely related unsupported request.
# A reporting window may coexist with a journey threshold in either word order.
CONSTRAINTS = (
    ('weight','volume'), ('transit',), ('volume','transit'), ('weight',), (),
    ('volume',), ('weight','transit'), (), ('transit',), ('volume','weight'),
    ('transit','weight'), ('volume',),
)
MEASURES = ([op + '_' + q for op in AGGREGATES for q in QUANTITIES]
            + ['distinct_' + d for d in DIMENSIONS] + ['count_deliveries'])


def phrase(s):
    return s[0].upper()+s[1:]


@dataclass
class Example:
    family: str
    split: str
    request: str
    measure: str
    group_by: str = 'none'
    rank: str = 'none'
    status: str = 'all'
    calendar: str = 'default'
    slots: dict = field(default_factory=dict)
    unsupported: bool = False


def amount(rng, dimension, used=()):
    if dimension=='transit':
        days = [f'{d} days' for d in range(2,42) if f'{d} days' not in used]
        return rng.choice([rng.choice(days),f'{rng.randint(13,218)} hours'])
    if dimension=='volume':
        return rng.choice([f'{rng.randint(250,36500)} cm³',f'{rng.randint(2,40)} litres',
                           f'0.0{rng.randint(10,65)} m³',f'{rng.randint(2,32)}.5 L'])
    return rng.choice([f'{rng.randint(160,8100)} g',f'{rng.randint(1,7)}.{rng.randint(1,9)} kg',
                       f'{rng.randint(1,9)} kg', f'{rng.randint(255,986)} grams'])


def window(rng, style, slots):
    if style=='calendar':
        calendar = rng.choice(list(CALENDAR))
        return rng.choice(CALENDAR[calendar]), calendar
    token = f'{rng.randint(3,20)} weeks' if style=='week' else f'{rng.choice([rng.randint(2,41),rng.randint(42,173)])} days'
    slots[token] = 'lookback'
    return rng.choice(('Over the last {}', 'Reporting period of {}', 'Cover the previous {}',
                       'Deliveries during the past {}', 'For a lookback of {}')).format(token), 'default'


def criterion(rng, dimension, op, token):
    subject = rng.choice([s for s in SHIPPING[dimension] if ' in ' not in s])
    words = rng.choice(COMPARISONS[op]).format(token)
    return phrase(rng.choice(('{} {}', 'Only parcels with {} {}', 'Require {} {}',
                              'Keep packages with {} {}')).format(subject,words))


def question_details(rng, measure, group, rank):
    op, dim = measure.split('_',1)
    if op=='count':
        val = rng.choice(('number of deliveries','delivery count','number of parcels delivered'))
    elif op=='distinct':
        val = rng.choice(('number of unique {}','distinct count of {}','number of different {}')).format(
            rng.choice(PLURAL[dim]))
    else:
        val = rng.choice(OPERATIONS[op]).format(rng.choice(SHIPPING[dim]))
    if group=='none':
        return val, rng.choice(('', ' overall', ' as a single result'))
    noun = rng.choice(NOUN[group])
    if rank=='none':
        return val, rng.choice((' per {}',' broken down by {}',' by {}',' for each {}',
                               ' listed separately for each {}')).format(noun)
    return val, f' by {noun}, returning only the {noun} with the {rank} result'


def negative(rng, split):
    # The unsupported clause is the only change to the requested calculation.
    # Partition the qualifying clauses so exact negative cues cannot cross splits.
    return rng.choice((EXTRA[:-4]+ADDITIONAL[:-2]) if split=='train' else (EXTRA[-4:]+ADDITIONAL[-2:]))


def summaries():
    for n,measure in enumerate(MEASURES):
        dims = [d for d in DIMENSIONS if measure!='distinct_'+d]+['none']
        rng = random.Random('groups/'+measure)
        rng.shuffle(dims)
        for index,(frame,fields) in enumerate(zip(PROMPTS,CONSTRAINTS,strict=True)):
            split = 'train' if index<10 else 'dev'
            group = dims[index%(len(dims)-2)] if split=='train' else dims[index-12]
            family = f'query/{measure}/{index}'
            seed = random.Random(family)
            rank = (seed.choice(('highest','lowest')) if group!='none' and (n+index)%5==0 else 'none')
            status = seed.choice(('all','all','all','late','on_time'))
            # Entity roles cannot be the dimension being counted or grouped.
            who = seed.choice([d for d in DIMENSIONS if d!=group and measure!='distinct_'+d])
            actor = seed.choice(BIND[who]).format(seed.choice(OPTIONS[who]))
            value,group_words = question_details(seed,measure,group,rank)
            style = ('calendar' if index in (2,4) or (index==11 and n%3==0) else
                     'week' if index==5 or (index==10 and n%3==0) else 'day')
            slots = {}
            period, calendar = window(seed,style,slots)
            tokens = {dim:amount(seed,dim,slots) for dim in fields}
            orders = [seed.sample(list(COMPARISONS),5) for _ in fields]
            reject = seed.randrange(5)
            for v in range(5):
                # With no bounds to vary, hold the operation and group fixed but
                # vary the reporting period, status or named entity.
                clauses = [actor]
                if not fields:
                    selected = [d for d in DIMENSIONS if d!=group and measure!='distinct_'+d]
                    who = selected[v%len(selected)]
                    clauses = [seed.choice(BIND[who]).format(seed.choice(OPTIONS[who]))]
                    slots = {}
                    period,calendar = window(seed,style,slots)
                clauses.append(period)
                if status!='all':
                    clauses.append(seed.choice(('Late deliveries only','Limit to late arrivals'))
                                   if status=='late' else seed.choice(('Only on-time parcels','Keep on-time deliveries')))
                bindings = slots.copy()
                for dim,order in zip(fields,orders,strict=True):
                    op = order[v]
                    token = tokens[dim]
                    bindings[token] = dim+'_'+op
                    clauses.append(criterion(seed,dim,op,token))
                seed.shuffle(clauses)
                for bad in ([False,True] if v==reject else [False]):
                    terms = clauses[:]
                    if bad:
                        terms.insert(seed.randrange(len(terms)+1),negative(seed,split))
                    request = frame.format(value=value,group=group_words,terms='. '.join(terms))
                    yield Example(family,split,request,measure,group,rank,status,calendar,bindings,bad)


def specialists():
    # Established special reports, movement ledger and explicit price estimates.
    measures = ('warehouse_flow','count_receipts','count_dispatches','customer_delay',
                'shipper_delay','freight_quote','carrier_reliability')
    for n,measure in enumerate(measures):
        for index in range(6):
            family = f'special/{measure}/{index}'
            split = 'train' if index<5 else 'dev'
            rng = random.Random(family)
            reject = rng.randrange(5)
            for v in range(5):
                slots = {}
                depot = rng.choice(OPTIONS['warehouse'])
                city = rng.choice(OPTIONS['city'])
                calendar = 'default'
                prefix = []
                if measure!='freight_quote':
                    period,calendar = window(rng,'day',slots)
                    prefix.append(period)
                if measure=='warehouse_flow':
                    ask = rng.choice(('Show both inbound and outbound parcel counts at {}',
                                      'Tally packages arriving and leaving at {}',
                                      'How many were received and how many were dispatched by {}')).format(depot)
                elif measure in ('count_dispatches','count_receipts'):
                    verb = ('dispatched','shipped out','sent out') if measure=='count_dispatches' else (
                        'received','took in','booked in')
                    ask = f'Count the parcels warehouse {depot} {rng.choice(verb)} according to the movement ledger'
                elif measure in ('customer_delay','shipper_delay'):
                    dim = measure.split('_')[0]
                    party = rng.choice(OPTIONS[dim])
                    prefix.append(rng.choice(BIND[dim]).format(party))
                    prefix.append(rng.choice(BIND['carrier']).format(rng.choice(OPTIONS['carrier'])))
                    ask = rng.choice(('Show the hours late in total and their fraction of total journey hours',
                                      'Add up overdue hours and show their share of total transit time',
                                      'Give me total hours past promise as well as the percentage of transit hours lost'))
                elif measure=='freight_quote':
                    weight,volume = amount(rng,'weight'),amount(rng,'volume')
                    slots.update({weight:'weight_equal',volume:'volume_equal'})
                    prefix.extend([f'Destination is {city}',f'Origin is {depot}'])
                    ask = rng.choice((f'What would it cost to ship one {volume} parcel weighing {weight}',
                                      f'Estimate the freight charge for sending a {weight} carton of {volume}'))
                else:
                    token = amount(rng,'transit',slots)
                    op = 'at_most' if (index+v)%2 else 'less_than'
                    slots[token] = 'transit_'+op
                    prefix.extend([f'Lane from {depot} to {city}',criterion(rng,'transit',op,token)])
                    ask = rng.choice(('Compare carriers by fraction delivered within the specified travel time limit',
                                      'Report the share of trips meeting the time target by courier',
                                      'For each carrier show the percentage of trips meeting this deadline'))
                if split=='dev':
                    # Keep entire alternative prompts for the specialist checks.
                    if measure=='warehouse_flow':
                        ask = f'I need both totals at {depot}, parcels received as well as parcels dispatched'
                    elif measure=='count_receipts':
                        ask = f'What is the inbound parcel figure from the receiving register at {depot}'
                    elif measure=='count_dispatches':
                        ask = f'How many packages went out according to the dispatch register at {depot}'
                    elif measure in ('customer_delay','shipper_delay'):
                        ask = 'Compute hours past due and the proportion of journey time that they represent'
                    elif measure=='freight_quote':
                        ask = f'Price a single {volume} shipment for me. Its mass is {weight}'
                    else:
                        ask = 'Compare couriers on how often they made the stated journey deadline'
                terms = prefix + [ask]
                rng.shuffle(terms)
                for bad in ([False,True] if v==reject else [False]):
                    parts = terms[:]
                    if bad:
                        parts.insert(rng.randrange(len(parts)+1),negative(rng,split))
                    yield Example(family,split,'. '.join(parts)+'.',measure,calendar=calendar,slots=slots,
                                  unsupported=bad)


def materialize(examples):
    requests, specs = [], {}
    stems = Counter()
    for example in examples:
        q = example.request
        stems[example.family] += 1
        key = example.family+'/'+str(stems[example.family])
        spec = offer(q, OPTIONS, Access(), THROUGH)
        actual = set(spec.bindings)-{k for k,v in spec.bindings.items() if set(v)<=set(DIMENSIONS)}
        slots = {k.lower():v for k,v in example.slots.items()}
        if spec.unbound or set(slots)!=actual:
            raise ValueError((key,example,actual))
        output, = [label for label,measures in spec.outcomes().items() if example.measure in measures]
        # A teacher-supplied highlight is an ordinary literal span. It does not
        # identify the gold class or mark which word makes a negative invalid.
        parts = q.split()
        rng = random.Random('span/'+q)
        width = rng.randrange(1,5)
        start = rng.randrange(len(parts)-width+1)
        inspect = ' '.join(parts[start:start+width])
        labels = dict(measure='unsupported' if example.unsupported else example.measure,
                      slots=slots, calendar=example.calendar, status=example.status,
                      group_by=example.group_by, rank=example.rank)
        context = dict(input=spec.message(q,describe(None)),schema=spec.schema(),outcomes=spec.outcomes())
        requests.append(dict(id=key,family=example.family,split=example.split,offer=context,
                             output=output,inspect=inspect,labels=labels))
        specs['plan/'+key] = spec
    rows = json.loads(subprocess.check_output(['node',NODE],input=json.dumps(requests).encode()))
    for row in rows:
        if row['task']=='plan' and row['target']['measure']!='unsupported':
            selection = Selection(**row.pop('decoded'))
            if resolve(specs[row['id']], selection, THROUGH, Access()).missing():
                raise ValueError('Unexpected incomplete plan '+row['id'])
    return rows


def build():
    examples = [*summaries(),*specialists()]
    questions = Counter(e.request.casefold() for e in examples)
    duplicates = [q for q,n in questions.items() if n>1]
    if duplicates:
        raise ValueError(('Duplicate question',duplicates[:3]))
    rows = materialize(examples)
    if (len(set(r['id'] for r in rows))!=len(rows) or
            len(set((r['task'],r['user']) for r in rows))!=len(rows) or
            sum(r['task']=='plan' for r in rows)!=len(examples)):
        raise ValueError('Unpaired training rows')
    return rows


if __name__=='__main__':
    output = build()
    for split in ('train','dev'):
        selected = [r for r in output if r['split']==split]
        print(split,len(set(r['family'] for r in selected)),Counter(r['task'] for r in selected))
        print(Counter(r['target']['measure'] for r in selected if r['task']=='plan'))
        print(Counter(v for r in selected if r['task']=='duration' for v in r['target'].values()))
