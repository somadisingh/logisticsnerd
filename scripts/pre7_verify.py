"""Offline paired audits of compiled parcel plans. Never used by inference."""
from collections import Counter
from itertools import product
import json
from pathlib import Path
import subprocess

from parcel16_data import Access, Selection, THROUGH, catalog, describe, offer, resolve

HERE = Path(__file__).resolve().parent
ACCESS = Access()

# Each template has one designated, independently varied decision. Within a
# block cross both wordings with both feasible proposals. Either proposal can
# be correct, and every question has an equally plausible incorrect audit.
# Last wording in each set is kept for development.
BOUNDS = (
    ('Count deliveries {bound} from {sender} in the past {days} days.', 'Count deliveries'),
    ('For {sender} over the last {days} days, how many packages were {bound} on arrival?', 'how many packages'),
    ('Over the last {days} days I need a delivery count for parcels {bound} from {sender}.', 'delivery count'),
    ('Show the parcel count for deliveries from {sender} {bound} over {days} days.', 'parcel count'),
    ('Restrict to boxes {bound} and tally deliveries for {sender} across {days} days.', 'tally deliveries'),
    ('Last {days} days of deliveries from {sender} to customers. How many were {bound} altogether?', 'How many'),
    ('Give me a delivery tally over {days} days, limited to {sender} shipments {bound} please.', 'delivery tally'),
)
DEADLINES = (
    ('Compare delivery rates by carrier from {dock} to {city} for arrivals {deadline} after dispatch.', 'rates by carrier'),
    ('From {dock} to {city}, what percentage by courier arrived {deadline} from shipment?', 'percentage by courier'),
    ('I need carrier performance on the {dock} to {city} route for a travel time of {deadline} per delivery.', 'carrier performance'),
    ('Rate each carrier by the fraction arriving {deadline} after leaving {dock} for {city}.', 'Rate each carrier'),
    ('For journeys from {dock} to {city}, how often did each courier manage {deadline} in transit?', 'how often did each'),
    ('Report each carrier’s success rate on trips from {dock} to {city} taking {deadline} in transit.', 'carrier’s success rate'),
    ('Show per-courier percentages on the lane leaving {dock} for {city}. Target journey time is {deadline} for each delivery.', 'per-courier percentages'),
)
PERIODS = (
    ('How many parcels reached {buyer} {when} via {courier}?', 'How many parcels'),
    ('I need delivery counts for {buyer} through {courier} {when} please.', 'delivery counts'),
    ('Find the shipment count delivered by {courier} to {buyer} {when} only.', 'shipment count'),
    ('Buyer {buyer}, carrier {courier}. Tally deliveries made {when} for my records.', 'Tally deliveries'),
    ('For {courier}, count deliveries to {buyer} {when} and use the delivery date.', 'count deliveries'),
    ('How many orders were delivered {when} to {buyer} by {courier}? Count parcels separately.', 'Count parcels separately.'),
    ('Give me the number of deliveries for {buyer} {when} with {courier} as the carrier.', 'number of deliveries'),
)
GROUPS = (
    ('Split the delivery count by {group} across {days} days.', 'delivery count'),
    ('In the last {days} days, how many parcels were delivered per {group} separately?', 'how many parcels'),
    ('Delivery totals for {days} days please, one count for each {group} listed.', 'Delivery totals'),
    ('Break down the parcel count over {days} days by {group} for me.', 'parcel count'),
    ('Group delivered parcels by {group} with a count for each over the last {days} days.', 'count for each'),
    ('For each {group} in our records give the number of deliveries in the last {days} days.', 'number of deliveries'),
    ('I need a separate row per {group} showing the delivery tally for the last {days} days.', 'delivery tally'),
)
RANKS = (
    ('Among all {group}s, show {rank} by total freight over the last {days} days.', 'total freight'),
    ('Compare total freight for the last {days} days by {group} and return {rank} in the table.', 'total freight'),
    ('Use {days} days of freight charges summed per {group} and list {rank} by that sum.', 'freight charges summed'),
    ('Based on combined freight per {group} for the past {days} days, identify {rank} by combined charge.', 'combined freight'),
    ('Add up shipping fees by {group} over {days} days. I want {rank} by total cost.', 'Add up shipping fees'),
    ('For {days} days of deliveries by {group} find {rank} in terms of total shipping charges.', 'total shipping charges.'),
    ('Using total freight expense in the previous {days} days, which {group}s should appear for a list containing {rank} by that amount?', 'total freight expense'),
)
MEASURES = (
    ('Report the {stat} of deliveries made by {courier} over {days} days.', '{stat}'),
    ('For {courier} in the past {days} days, calculate the {stat} of delivered packages.', '{stat}'),
    ('Compute the {stat} across all parcels delivered over {days} days via {courier}.', '{stat}'),
    ('What was the {stat} for shipments delivered through {courier} during the last {days} days?', '{stat}'),
    ('I am checking {days} days of deliveries handled by {courier}. Show me the {stat} over that set.', '{stat}'),
    ('With {courier} as carrier, I need the {stat} on deliveries in the last {days} days.', '{stat}'),
    ('Limit this review to parcels delivered in the last {days} days by {courier}. Can I get the {stat} in the report?', '{stat}'),
)
EVENTS = (
    ('Give the count of parcels {event} at {dock} in the last {days} days.', 'parcels {event}'),
    ('How many packages were {event} at {dock} across {days} days?', 'packages were {event}'),
    ('For warehouse {dock} show units {event} in the previous {days} days.', 'units {event}'),
    ('Use the {dock} ledger for {days} days. Total the parcels {event} there.', 'parcels {event}'),
    ('Working at {dock}, I need a tally of boxes {event} at this warehouse over {days} days.', 'boxes {event}'),
    ('In the last {days} days at {dock}, count every package {event} here.', 'every package {event}'),
    ('I am reconciling movements over {days} days. Find the number of parcels {event} at depot {dock}.', 'parcels {event}'),
)
# The two sides of an authored minimal pair share every other slot.
TRACKS = (
    ('bound', 'filter', BOUNDS),
    ('deadline', 'filter', DEADLINES),
    ('calendar', 'period', PERIODS),
    ('group', 'grouping', GROUPS),
    ('rank', 'rank', RANKS),
    ('statistic', 'measure', MEASURES),
    ('ledger', 'event', EVENTS),
)


def alternatives(track, i, j):
    """Generate evidence phrases and their intended typed values together."""
    if track=='bound':
        # Opposite direction as well as strict versus inclusive on each side.
        styles = (
            ('above', 'at least', 'below', 'at most'),
            ('over', 'at least', 'under', 'at most'),
            ('more than', 'at least', 'less than', 'at most'),
            ('above', 'at least', 'below', 'up to'),
            ('over', 'at least', 'under', 'up to'),
            ('more than', 'at least', 'under', 'up to'),
            ('greater than', 'at least', 'less than', 'up to'),
        )
        left, right = ((0,1),(2,3),(0,2),(1,3),(2,3),(0,1),(0,3))[j]
        opts = ('greater_than','at_least','less_than','at_most')
        return [(styles[i][k],opts[k]) for k in (left,right)]
    if track=='deadline':
        pair = [('under','within'),('less than','up to'),('under','at most'),('under','within'),
                ('less than','at most'),('under','at most'),('below','at most')][i]
        return list(zip(pair, ('less_than','at_most')))
    if track=='calendar':
        words = ('yesterday','last week','this month','last month')
        return [(w,w) for w in (words[j%4], words[(j+1+i%3)%4])]
    if track=='group':
        targets = (('warehouse','warehouse'),('carrier','carrier'),('city','city'),('customer','customer'),
                   ('shipper','shipper'),('buyer','customer'),('sender','shipper'))
        return [targets[j],targets[(j+1)%7]]
    if track=='rank':
        standings = (('the highest','highest'),('the lowest','lowest'),('all groups','none'))
        return [standings[j%3],standings[(j+1)%3]]
    if track=='statistic':
        noun, attr = [('weight','weight'),('volume','volume'),('transit time','transit'),
                      ('freight charge','freight')][(i+j)%4]
        operations = [('mean','avg'),('median','median'),('minimum','min'),('maximum','max'),('total','sum')]
        return [(f'{operations[v][0]} {noun}', f'{operations[v][1]}_{attr}')
                for v in (j%5,(j+1+i%4)%5)]
    if track=='ledger':
        return [('received','count_receipts'),('dispatched','count_dispatches')]
    raise ValueError(track)


def scenario(track, i, j, side, template, names):
    """Materialize the intended plan/quotes before crossing with its foil."""
    days = 13 + 2*i + 9*j
    def name(key):
        return names[key][(3*i + j)%len(names[key])]
    phrase, label = alternatives(track,i,j)[side]
    args = dict(days=days, buyer=name('customer'), courier=names['carrier'][(i+j+j//6)%len(names['carrier'])], sender=name('shipper'),
                city=name('city'), dock=name('warehouse'), group=('carrier','customer','shipper','warehouse')[j%4],
                event=phrase, rank=phrase, stat=phrase, when=phrase)
    core = dict(measure='count_deliveries',calendar='default',status='all',group_by='none',rank='none')
    slots, quotes = {}, {}
    if track not in ('deadline','calendar'):
        slot = f'{days} days'
        slots[slot] = 'lookback'
    if track=='bound':
        unit, kind = [('kg','weight'),('L','volume'),('g','weight'),('litres','volume')][(i+j)%4]
        value = (j+2) * (100 if unit=='g' else 1)
        slot = f'{value} {unit.lower()}'
        slots[slot] = kind+'_'+label
        args['bound'] = f'{phrase} {value} {unit}'
        quotes[slot] = args['bound']
    elif track=='deadline':
        unit, n = ('hours',24*(j+2)) if j%2 else ('days',j+2)
        slot = f'{n} {unit}'
        slots[slot] = 'transit_'+label
        args['deadline'] = f'{phrase} {slot}'
        quotes[slot] = args['deadline']
        core = dict(measure='carrier_reliability',calendar='default')
    elif track=='calendar':
        core['calendar'] = label
        quotes['calendar'] = phrase
    elif track=='group':
        core['group_by'] = label
        args['group'] = phrase
        quotes['group_by'] = phrase
    elif track=='rank':
        core.update(measure='sum_freight',group_by=args['group'],rank=label)
        quotes.update(group_by=args['group']+('s,' if i==0 else 's' if i==6 else ''),rank=phrase)
    elif track=='statistic':
        core['measure'] = label
    elif track=='ledger':
        core['measure'] = label
    question, cue = [part.format(**args) for part in template]
    quotes['measure'] = cue
    if 'lookback' in slots.values():
        raw = f'{days} days'
        words = question.split()
        index = words.index(str(days))
        quotes[raw] = ' '.join(words[index-1:index+2])
    spec = offer(question, names, ACCESS, THROUGH)
    if spec.unbound:
        raise ValueError(question)
    return question, core, slots, quotes, spec


def material():
    names = catalog()
    for track,issue,templates in TRACKS:
        for i,template in enumerate(templates):
            split = 'dev' if i==len(templates)-1 else 'train'
            family = f'p7-verify-{track}-{i}'
            for j in range(7):
                block = [scenario(track,i,j,b,template,names) for b in range(2)]
                resolved = {}
                for text, plan in product(range(2),repeat=2):
                    question, _, _, quotes, spec = block[text]
                    _, core, slots, _, _ = block[plan]
                    entities = {k:next(iter(opts)) for k,opts in spec.bindings.items() if k not in slots}
                    ordered = {k:slots[k] for k in spec.bindings if k in slots}
                    if set(ordered)!=set(slots) or any(len(spec.bindings[k])!=1 for k in entities):
                        raise ValueError((question,slots,spec.bindings))
                    raw = dict(core,**ordered)
                    selection = dict(core)
                    props = next(x['properties'] for x in spec.variants()
                                 if core['measure'] in x['properties']['measure']['enum'])
                    if 'matching' in props:
                        selection['matching'] = 'include'
                    if 'bindings' in props:
                        selection['bindings'] = dict(entities,**ordered)
                    compiled = describe(resolve(spec,Selection(**selection),THROUGH,ACCESS))
                    if compiled['missing'] or compiled!=resolved.setdefault(plan,compiled):
                        raise ValueError('Mismatched plans')
                    submitted = dict(input=spec.message(question,None),schema=spec.schema(),outcomes=spec.outcomes())
                    output = next(label for label, ms in spec.outcomes().items() if core['measure'] in ms)
                    scope = dict(output=output,coverage='available',rank=core.get('rank','none'),
                                 status=core.get('status','all'))
                    for token, role in ordered.items():
                        if role=='lookback' or role.startswith('transit_'):
                            scope[token] = 'lookback' if role=='lookback' else 'transit'
                    yield dict(id=f'{family}-{j}-{text}{plan}', family=family,split=split,offer=submitted,
                               scope=scope, raw=raw,expected=selection,quotes=quotes,resolved=compiled,
                               target=dict(missing='none', verdict='correct' if text==plan else issue))
                if resolved[0]==resolved[1]:
                    raise ValueError(('No contrast',track,i,j))


def build():
    data = list(material())
    rows = json.loads(subprocess.check_output(['node', HERE/'pre7_verify.mjs'],
                      input=json.dumps(data,ensure_ascii=False).encode()))
    if len(rows)!=len(data) or len({r['user'] for r in rows})!=len(rows):
        raise ValueError('Duplicate or incomplete audit rows')
    # Balance survives the real JSON materializer, independently by question
    # and by the pair of submitted and resolved plans.
    for offset in range(0,len(rows),4):
        block = rows[offset:offset+4]
        if len({(r['family'],r['split']) for r in block})!=1:
            raise ValueError('Split block')
        for keys in [('question',), ('proposal','resolved')]:
            def signature(r):
                body = json.loads(r['user'])
                return json.dumps([body[k] for k in keys])
            accepted = Counter(signature(r) for r in block if r['target']['verdict']=='correct')
            rejected = Counter(signature(r) for r in block if r['target']['verdict']!='correct')
            if len(accepted)!=2 or accepted!=rejected:
                raise ValueError('Unmatched plan or question')
    for split in ('train','dev'):
        section = [r for r in rows if r['split']==split]
        counts = Counter(r['target']['verdict'] for r in section)
        if len(section)!=2*counts['correct']:
            raise ValueError('Imbalanced audit')
    return rows


if __name__=='__main__':
    items = build()
    print(Counter((r['split'],r['target']['verdict']) for r in items))
