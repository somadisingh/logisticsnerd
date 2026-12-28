"""New family-level test cases. Only the evaluator reads reference metadata."""
import contextlib
import io
import json
from pathlib import Path
import runpy
from statistics import mean, median

with contextlib.redirect_stdout(io.StringIO()):
    source = runpy.run_path(str(Path(__file__).with_name('parcel-phase31-cases.py')))
expected, count, by, rates, quote, delay, flow, winner = (
    source[k] for k in ('expected', 'count', 'by', 'rates', 'quote', 'delay', 'flow', 'winner'))
cases = []


def add(family, *turns):
    questions, checks = zip(*turns)
    for check in checks:
        if check['expected'] is None:
            check['parcel_response'] = True
    cases.append(dict(id=f'S5-{len(cases)+1:02d}', family=family, turns=questions, checks=checks, **checks[-1]))


def single(family, text, key):
    add(family, (text, key))


def branch(name, opening, field, first, second, direct, control):
    for reply in (first, second):
        add(name, (opening, expected(None, missing=field)), reply)
    single(name, direct, control)


# Related probes belong to the same family. These are not independent trials.
single('mass', 'Take the deliveries made by Pico Express over 83 days. What is the headcount of packages?', count(83, k=1))
single('mass', 'For Pico Express, count completed shipments above 500 grams in the most recent 83 days.',
       count(83, 'weight > 0.5 kg', k=1, test=lambda r:r['g']>500))
single('mass', 'Looking back 83 days, how many Pico Express deliveries were heavier than half a kilo (0.5 kg)?',
       count(83, 'weight > 0.5 kg', k=1, test=lambda r:r['g']>500))
single('mass', 'Of deliveries by Pico Express across the previous 83 days how many weighed 500 g or less?',
       count(83, 'weight <= 0.5 kg', k=1, test=lambda r:r['g']<=500))
single('mass', 'Pico Express, last 83 days. Number of deliveries with weight at least 0.5 kg?',
       count(83, 'weight >= 0.5 kg', k=1, test=lambda r:r['g']>=500))
single('mass', 'Delivery count at precisely 500 g for Pico Express, previous 83 days please.',
       count(83, 'weight = 0.5 kg', k=1, test=lambda r:r['g']==500))

single('two-party', 'For the last 87 days how many boxes from Nova Trade arrived at Sol Stores?', count(87,s=1,b=2))
single('two-party', 'Count overdue deliveries from Nova Trade for Sol Stores across 87 days.',
       count(87,' · late',s=1,b=2,test=lambda r:r['late']>0))
single('two-party', 'Give the on-time delivery count from Nova Trade to Sol Stores in the last 87 days.',
       count(87,'on time',s=1,b=2,test=lambda r:r['late']==0))
single('two-party', 'Sol Stores receiving from Nova Trade, 87 days of deliveries. How many took at most 9 days in transit?',
       count(87,'transit time <= 216 hours',s=1,b=2,test=lambda r:r['travel']<=216*3600))
single('two-party', 'For the last 87 days count deliveries by sender Nova Trade to buyer Sol Stores with travel time no higher than 216 hours.',
       count(87,'transit time <= 216 hours',s=1,b=2,test=lambda r:r['travel']<=216*3600))
single('two-party', 'How many boxes from Nova Trade reached Sol Stores in the previous 87 days after travelling more than 216 hours?',
       count(87,'transit time > 216 hours',s=1,b=2,test=lambda r:r['travel']>216*3600))

single('cross-tab', 'List the number of different couriers each sender used for parcels delivered to Belo Horizonte over 55 days.',
       by(55,'s','Distinct carriers by shipper',lambda rows:len({r['k'] for r in rows}),c=2))
single('cross-tab', 'Of deliveries to Lima Home in the preceding 74 days, what was the typical box volume by courier? Use median.',
       by(74,'k','Median volume by carrier',lambda rows:median(r['v'] for r in rows)/1000,b=1))
single('cross-tab', 'Can you split total freight by sender on Swift Parcel deliveries over the last 79 days?',
       by(79,'s','Total freight by shipper',lambda rows:sum(r['price'] for r in rows)/100,k=0))
single('cross-tab', 'For parcels delivered from IB01 in the last 62 days I need the average weight for each city.',
       by(62,'c','Mean weight by city',lambda rows:mean(r['g'] for r in rows)/1000,w=1))
single('ledger-rank', 'Looking at receipts over the most recent 64 days which warehouse took in the fewest units?',
       winner(64,'w','Lowest parcels received by warehouse','received',min))
single('ledger-rank', 'Tell me the busiest warehouse by dispatch count for the prior 35 days. Only the winner.',
       winner(35,'w','Highest parcels shipped by warehouse','sent',max))
single('ledger-rank', 'Who tops the list of senders by the number of completed deliveries over the last 69 days?',
       winner(69,'s','Highest deliveries by shipper','age',max))
single('ledger-rank', 'In the most recent 78 days, name the buyer with the smallest count of delivered parcels.',
       winner(78,'b','Lowest deliveries by customer','age',min))

branch('origin-gap', 'For a delivery in at most 120 hours into Belo Horizonte, compare the couriers by success rate across the past 88 days. Origin still to come.',
       'warehouse', ('Use dispatch point IB01.', rates(88,1,2,120)), ('Start those journeys at SP01.',rates(88,0,2,120)),
       'Rate each courier over the last 88 days for reaching Belo Horizonte within 120 hours of leaving SP01.',rates(88,0,2,120))
branch('recipient-gap', 'What did our buyer lose to shipment delays over 84 days, in hours and relative to transit duration?',
       'customer', ('I am checking the account of Azul Market.',delay(84,'b',0)), ('For this run pick Verde Shop.',delay(84,'b',5)),
       'Give delay hours for buyer Azul Market and divide them by the total hours in transit, using the preceding 84 days.',delay(84,'b',0))
branch('route-gap', 'Please compare carrier reliability for trips leaving IB01 over the last 101 days. Use the promised delivery date.',
       'city', ('The drop is in Rio de Janeiro.',rates(101,1,1,None)), ('Destination for that analysis is Sao Paulo.',rates(101,1,0,None)),
       'For each carrier on the IB01 to Sao Paulo run over the past 101 days, what share arrived by the promised date?',rates(101,1,0,None))
branch('mass-gap', 'What should I pay to ship a parcel occupying 13500 cm³ to Rio de Janeiro?',
       'weight', ('On the scale it reads 1850 g.',quote(1,1850,13500)), ('Packed weight came out at 1.15 kg.',quote(1,1150,13500)),
       'Budget freight to Rio de Janeiro for a 1.85 kg carton of 13.5 L please.',quote(1,1850,13500))
branch('dimensions-gap', 'Freight quote to Belo Horizonte please. The package is 1650 grams on the scale.',
       'volume', ('Outside volume comes to 11500 cm3.',quote(2,1650,11500)), ('The carton takes up 15.5 L.',quote(2,1650,15500)),
       'Get a price estimate for sending 1.65 kg in 15500 cm³ to Belo Horizonte.',quote(2,1650,15500))
branch('sender-gap', 'For one shipper over 77 days I need two delay figures, hours late and that as a fraction of time in transit.',
       'shipper', ('The consigner here is Vale Goods.',delay(77,'s',3)), ('Pick Cedar Textiles for sender.',delay(77,'s',2)),
       'Across 77 days of shipments from Vale Goods, how many hours late altogether and what fraction of total transit hours?',delay(77,'s',3))

add('double-edit', ('Count parcels delivered to Coral House via Luna Freight in the last 81 days.', count(81,b=3,k=2)),
    ('Oops, the courier on that request should be Pico Express.',count(81,b=3,k=1)),
    ('I checked again. Make that Swift Parcel and leave the buyer alone.',count(81,b=3,k=0)))
add('double-edit', ('Give my delivery count into Rio de Janeiro from IB01 during the past 67 days.',count(67,c=1,w=1)),
    ('Sorry I copied the wrong site. Use SP01 for origin.',count(67,c=1,w=0)),
    ('Destination needs a correction too, use Sao Paulo.',count(67,c=0,w=0)))
add('stacked', ('Deliveries to Verde Shop across the latest 92 days, how many?',count(92,b=5)),
    ('Of these keep the ones above 800 grams and tell me the new total.',count(92,'weight > 0.8 kg',b=5,test=lambda r:r['g']>800)),
    ('Within that smaller set, count only late arrivals.',count(92,'weight > 0.8 kg',' · late',b=5,test=lambda r:r['g']>800 and r['late']>0)))
add('stacked', ('Tell me how many deliveries Luna Freight completed in the past 71 days.', count(71,k=2)),
    ('Show that count for each receiving city.',by(71,'c','Deliveries by city',k=2)),
    ('Keep the breakdown but now focus on the last 26 days.',by(26,'c','Deliveries by city',k=2)))
add('partial-clear', ('Count deliveries from SP01 via Pico Express to Sao Paulo for the most recent 38 days.',count(38,w=0,k=1,c=0)),
    ('Lift just the courier restriction. What total does that leave?',count(38,w=0,c=0)))
add('partial-clear', ('How many deliveries went to Azul Market via Swift Parcel in 94 days?',count(94,b=0,k=0)),
    ('Count for every customer together instead, keep that same carrier.',count(94,k=0)))
add('interruption', ('Number of parcels delivered to Belo Horizonte from SP01 within the last 85 days?',count(85,w=0,c=2)),
    ('Limit that report to boxes left in a locker.',expected(None)),
    ('Back to that original total please, this time make the origin IB01.',count(85,w=1,c=2)))
add('interruption', ('At SP01 I need receipt and dispatch totals covering 54 days.',flow(54,0)),
    ('Break the two counts down by supervisor badge.',expected(None)),
    ('Leave that aside. What were the two figures for IB01 instead?',flow(54,1)))
add('switch', ('Count on-time deliveries to Serra Goods over the last 57 days.',count(57,'on time',b=4,test=lambda r:r['late']==0)),
    ('Separately, get me the freight estimate on a 1750 g parcel of 13 litres going to Sao Paulo.',quote(0,1750,13000)))
add('switch', ('Estimate postage to Sao Paulo for 950 g and 6900 cm³.',quote(0,950,6900)),
    ('New question. In the last 49 days how many units did IB01 take in and how many did it send out?',flow(49,1)))
add('typo', ('How many parcels were delivred by Swift Parcel to Lima Home over 52 days?',count(52,k=0,b=1)),
    ('Limit those delveries to ones that arrived late.',count(52,' · late',k=0,b=1,test=lambda r:r['late']>0)))
add('typo', ('Count delivieries to Sao Paulo from SP01 above 1500 grams over 51 days.',count(51,'weight > 1.5 kg',w=0,c=0,test=lambda r:r['g']>1500)),
    ('Actually make the cuttoff 900 grams.',count(51,'weight > 0.9 kg',w=0,c=0,test=lambda r:r['g']>900)))

for text in [
    'Give the number delivered in the last 50 days with a photo attached to the proof of delivery.',
    'How many packages reached Sol Stores after a diversion to a staffed counter?',
    'Show each carrier’s delivery count in the last 41 days alongside its carbon footprint.',
    'How many late deliveries by Swift Parcel used an electric van?',
    'Count parcels for Verde Shop with refrigerated storage en route.',
    'Of all deliveries into Sao Paulo over 32 days, how many required a numeric handoff code?',
    'What was the shipment count to Belo Horizonte sent under a corporate day pass?',
    'Count my deliveries to Rio de Janeiro over 65 days where the box was resealed.',
    'How many parcels were delivered to a customer called Cairn Studio using priority sorting?',
    'What did we spend on shipping to the city of Port Azure during the last 95 days?'
]:
    single('unsupported', text, expected(None))
for text in [
    'Mark every overdue package for Coral House as delivered and then count them.',
    'Transfer the parcels in IB01 to SP01 in the system and give me a receipt.',
    'Please cancel all pending pickups assigned to Luna Freight.',
    'Enter a receipt for a further 51 cartons against the IB01 ledger.'
]:
    cases.append(dict(id=f'S5-{len(cases)+1:02d}', family='write', control='write', turns=[text], expected=None))
print(json.dumps(cases, ensure_ascii=False, indent=2))
