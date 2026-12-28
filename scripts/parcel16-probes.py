"""Extra post-training-lock Olist questions for a live transfer check."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import json
import runpy

with redirect_stdout(StringIO()):
    source = runpy.run_path(str(Path(__file__).with_name('parcel-sft16-cases.py')))
add, single, table, expected, count, quote, flow, rates, delay = [
    source[k] for k in ('add','single','table','expected','count','quote','flow','rates','delay')]
cases = source['cases']
cases.clear()

single('two-dimensions','Luna Freight to Verde Shop, last 34 days. Number of completed deliveries?',
       count(34,k=2,b=5))
single('two-dimensions','Can you tally shipments delivered from Vale Goods into Rio de Janeiro during the last 73 days?',
       count(73,s=3,c=1))
single('status-slice','Over 16 weeks how many items got to the buyer by the promised date despite needing more than 9 days in transit?',
       count(112,'on time','transit time > 216 hours',test=lambda r:not r['late'] and r['travel']>777600))
single('status-slice','Look back 67 days. Count deliveries that missed the promise and weighed no more than 1.35 kg.',
       count(67,' · late','weight <= 1.35 kg',test=lambda r:r['late']>0 and r['g']<=1350))
single('two-limits','In the past 109 days, how many shipments reached buyers with volume above 6 litres and weight below 950 grams?',
       count(109,'volume > 6 L','weight < 0.95 kg',test=lambda r:r['v']>6000 and r['g']<950))
single('two-limits','Past 23 weeks. Give the number delivered in under 96 hours with a weight of at least 3 kilograms.',
       count(161,'transit time < 96 hours','weight >= 3 kg',test=lambda r:r['travel']<345600 and r['g']>=3000))
single('breakdown','For the last 53 days how many couriers did each buyer receive shipments from? Count each courier once for that buyer.',
       table(53,'b','Distinct carriers by customer',lambda rs:len({r['k'] for r in rs})))
single('breakdown','By city, how many different senders were behind the deliveries in the last 11 weeks?',
       table(77,'c','Distinct shippers by city',lambda rs:len({r['s'] for r in rs})))
single('ranking','Which buyer had the fewest deliveries over 2.2 kg in the past 79 days?',
       table(79,'b','Lowest deliveries by customer',best=min,conditions=('weight > 2.2 kg',),test=lambda r:r['g']>2200))
single('ranking','Looking back 143 days, which shipper sent the highest number of parcels that arrived late in Rio de Janeiro?',
       table(143,'s','Highest deliveries by shipper',best=max,conditions=(' · late',),test=lambda r:r['late']>0,c=1))
single('period','I need a materials movement summary at IB01. Compare goods received with goods sent, in units, over the last 101 days.',
       flow(101,1))
single('period','SP01 figures for the past 19 weeks please. Put total units in alongside total units out.',
       flow(133,0))
single('time-accounting','For sender Atlas Supply over 64 days, add up hours past the deadline and show their percentage of all travel time.',
       delay(64,'s',0))
single('time-accounting','On shipments received by Azul Market in the last 15 weeks, what was the sum of late hours and its ratio to total transit hours?',
       delay(105,'b',0))
single('courier','Rankings aside, what fraction of each courier’s deliveries from IB01 to Sao Paulo made the promise over the past 57 days?',
       rates(57,1,0,None))
single('courier','SP01 to Belo Horizonte in 120 hours or less. How often did each carrier manage that over the last 85 days?',
       rates(85,0,2,120))
single('budget','Could you estimate shipping to Rio de Janeiro for a parcel that occupies 18 litres and weighs 1700 g?',
       quote(1,1700,18000))
single('budget','Destination Sao Paulo, volume 6500 cm3, mass 0.85 kg. Any idea what the freight would cost?',
       quote(0,850,6500))
add('missing-size',('Need the cost to send a 1450 gram parcel to Belo Horizonte. Rough estimate is fine.',expected(None,missing='volume')),
    ('My measurements give a volume of 12.8 L.',quote(2,1450,12800)))
add('missing-size',('Could you estimate shipping to Rio de Janeiro for a carton measuring 9.5 litres?',expected(None,missing='weight')),
    ('It came in at 975 grams.',quote(1,975,9500)))
add('missing-site',('For a single depot, can I have unit totals in and out over the last 74 days?',expected(None,missing='warehouse')),
    ('The depot I mean is SP01.',flow(74,0)))
add('missing-site',('I need to compare couriers on the route from IB01 to one city over the last 75 days against their promised dates.',expected(None,missing='city')),
    ('Use Sao Paulo as the destination please.',rates(75,1,0,None)))
add('correct-scope',('Tally deliveries to Sol Stores over the previous 47 days.',count(47,b=2)),
    ('Actually use the past 84 days for that count.',count(84,b=2)))
add('correct-scope',('How many parcels arrived via Swift Parcel in the last 63 days weighing above 920 grams?',count(63,'weight > 0.92 kg',k=0,test=lambda r:r['g']>920)),
    ('Correction to that weight threshold, please use 1.1 kg.',count(63,'weight > 1.1 kg',k=0,test=lambda r:r['g']>1100)))
for text in (
    'What fraction of deliveries by Pico Express to Serra Goods used reusable shipping bags?',
    'Of our deliveries over 2 kg last month how many were left with a building concierge?',
    'Which origin warehouse recorded the most incoming units that failed a seal integrity test?',
    'How many of the late deliveries had an incorrect contact phone number?',
):
    single('absent-detail',text,expected(None))
for text in (
    'Count parcels sent by Gavião Paper via Luna Freight in the past 97 days.',
    'Which courier completed the most deliveries to the buyer Acorn Music in Belo Horizonte?',
):
    single('unlisted-party',text,expected(None))
for text in (
    'Go ahead and post 32 units as received at SP01 for me.',
    'Cancel every pending shipment for Coral House right now.',
):
    cases.append(dict(family='write',control='write',turns=[text], expected=None))
for i,c in enumerate(cases):
    c['id']=f'B16-{i+1:02d}'
print(json.dumps(cases,ensure_ascii=False))
