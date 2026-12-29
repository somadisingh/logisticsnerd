"""Offline teaching material for the disputed-context review in Phase pre7.

A scenario header, one accepted history (| separates its turns), three dependent
requests, three independent requests, and three unresolved requests. No case or
template text is loaded by the application. The labels describe reference only.
"""
from collections import Counter, defaultdict
from hashlib import sha256
import json
import random
import subprocess

from p6r_common import FOLDER, HERE, lab
from parcel16_data import catalog
from parcel_dialogue_train import digest as legacy_digest

LEGACY = lab.ROOT/'docs/parcel-sft16-split'
MATERIALIZER = HERE/'parcel5-context-relations.mjs'
RELATIONS = ('continuation', 'independent', 'ambiguous')


def fill(index, variant, names):
    """Vary labels' shared business context. Use only recognized names and units."""
    rng = random.Random(879*index+5)
    fields = {}
    for dim, letter in [('warehouse','w'), ('city','c'), ('shipper','s'),
                        ('customer','b'), ('carrier','r')]:
        items = rng.sample(names[dim],len(names[dim]))
        fields[letter] = items[variant%len(items)]
        fields[letter+'2'] = items[(variant+1)%len(items)]
    for dim, numbers in [('d',range(12,102)), ('e',range(9,90)), ('a',range(1,8)),
                         ('l',range(10,32)), ('h',range(55,167)), ('g',range(400,1950,25))]:
        fields[dim] = rng.sample(numbers,5)[variant]
    if fields['e']==fields['d']:
        fields['e'] += 2
    return fields


def archived():
    rows = json.loads((LEGACY/'training.json').read_bytes())
    lock = json.loads((LEGACY/'training-lock.json').read_bytes())
    if legacy_digest(rows)!=lock['training'] or len(rows)!=112:
        raise ValueError('Previously collected disputed review material changed')
    for row in rows:
        payload = json.loads(row['user'])
        root = payload['previousRequest'].splitlines()[0]
        family = 'history-'+sha256(root.encode()).hexdigest()[:16]
        yield dict(id='pre7-c-legacy-'+row['id'],family=family, split='train',
                   **payload,target=row['target'])


def synthesize():
    names = catalog()
    for index,record in enumerate(SCENARIOS.strip().split('\n\n')):
        heading,history,*questions = record.splitlines()
        split, family = heading.split()
        if len(questions)!=9 or split not in ('train','dev'):
            raise ValueError('Invalid scenario '+family)
        for v in range(5):
            fields = fill(index,v,names)
            previous = history.format(**fields).replace('|','\n')
            for i, template in enumerate(questions):
                question = template.format(**fields)
                # The span is a noisy training input. Its position and length
                # depend only on question bytes, never on label or history.
                tokens = question.split()
                rng = random.Random(sha256(question.encode()).digest())
                length = rng.randint(min(2,len(tokens)),min(4,len(tokens)))
                first = rng.randrange(len(tokens)-length+1)
                focus = ' '.join(tokens[first:first+length])
                yield dict(id=f'pre7-c-{family}-{v+1}-{i+1}',family=family,split=split,
                    previousRequest=previous,question=question,focus=focus,
                    target=dict(relation=RELATIONS[i//3]))


def normalized(text):
    return ' '.join(text.casefold().split())


def build():
    raw = [*archived(), *synthesize()]
    ordered = json.loads(subprocess.check_output(['node',MATERIALIZER],
                         input=json.dumps(raw).encode(),cwd=lab.ROOT))
    rows, prompts, families, users, texts = [], set(), {}, {}, {}
    for item, packed in zip(raw,ordered,strict=True):
        key,group,split = item['id'],item['family'],item['split']
        if packed['id']!=key or packed['target']!=item['target']:
            raise ValueError('Changed conversation ordering')
        if families.setdefault(group,split)!=split:
            raise ValueError('Cross-split dialogue family')
        user = packed['user']
        if user in users:
            raise ValueError(('Repeated decision',users[user],key))
        users[user] = key
        for turn in [*item['previousRequest'].splitlines(),item['question']]:
            if texts.setdefault(normalized(turn),split)!=split:
                raise ValueError('Turn repeated across partitions: '+turn)
        prompts.add((packed['prompt'],json.dumps(packed['schema'])))
        rows.append(dict(id=key,family=group,split=split,task='relation',prompt=packed['prompt'],
                         user=user,schema=packed['schema'],target=packed['target']))
    if len(prompts)!=1 or len({r['id'] for r in rows})!=len(rows):
        raise ValueError('Schema or ID collision')
    evaluation = {normalized(turn) for suite in ('fresh','prior','everyday','regression')
                  for entry in json.loads((FOLDER/f'{suite}.json').read_bytes()) for turn in entry['turns']}
    if evaluation.intersection(texts):
        raise ValueError('Training overlap detected')
    return rows


SCENARIOS = """
train courier-minimum
Which courier took the fewest deliveries to {c} in the past {d} days?
How would that ranking look over just {e} days?
Apply a minimum mass of {g} g before picking the winner.
For the same city give me every carrier on the list.
How many parcels reached {c} via {r} in {d} days?
What was the median courier charge in {c} over {e} days?
Send a {g} g parcel to {c} for how much?
Am I looking at the lowest one or the count for {r} now?
I need that ranking over {e} days and the original period as one figure.
Keep the city filter but ignore where parcels arrived, what's the new minimum?

train volume-surcharge
Add up freight paid on parcels larger than {l} L from {s} over {d} days.
I got the capacity wrong, use {g} cubic centimetres as the cutoff.
Which customer accounts for most of that money?
For the revised bill include boxes that hit exactly {l} litres as well.
Total freight from {s} for the past {e} days, all parcel sizes.
Can I see how much space parcels from {s} take up on average this month?
Quote delivery for a {l} L box to {c}.
Total it again but either keep the box size or forget the size.
I need fewer restrictions on that bill, which ones was it?
Should be {s2}, or leave {s} in their place. One name please.

train buyer-fill
I need the lateness hours and percentage of transit lost for a particular buyer over {d} days.
The buyer I meant is {b}.
For that delay inquiry use the customer {b2} and limit the figures to {r}.
Can we finish that calculation for {b} with {e} days of data?
What did {b} spend on freight last month?
{r} to {c} in the last {d} days, how many arrived?
What share of transit was late for shipper {s} over {e} days?
Their account. Do I mean {b} or {b2}?
Apply that to {b}, unless it was the other buyer after all.
For one of those customers, use the number we talked about earlier.

train quote-mass
Could I get a freight estimate for {l} litres going to {c}?
Scale says {g} grams for the sample.
Consignment weighs {a} kilos, that was the missing input.
Add the weight of {g} g to my request and quote it from {w}.
Please estimate another shipment of {a} kg and {l} litres to {c2}.
What's the typical freight paid on completed deliveries to {c}?
Show a count of parcels from {w} below {g} g.
Use that same example, or start with another parcel if that's what this is.
It's {g} g or {a} kg, take the correct one.
Actually use {c2} for that or a separate quotation, whichever I asked about.

train loading-register
List receipts in units by depot for the previous {d} days.
Which site has the highest such receipt total?
Could you restrict that ledger to {w} from now on?
Recount those using last month on the calendar.
How many parcels did {w} send out in the last {e} days?
Show receipts at {w} in the past {d} days, only that warehouse.
Delivered orders by receiver this month?
Which side of this ledger, or was it the other one?
Try {w} again on the other count, same ledger or the new one.
I need the total without a separate figure but keep each depot separate.

train correcting-deadline
Compare carrier success within {a} days from {w} to {c} over the previous {d} days.
Make the service target {h} hours, same comparison and lane.
I'd like that success rate for the other direction's depot, use {w2} as origin.
On the route we're discussing can you rate performance by the promise instead?
For {w} to {c}, what is the median travel time?
Show the share of parcels from {w2} to {c2} arriving on time by courier this month.
How many packages reached {c} within {h} hours?
Change it to {e} days, I don't remember whether that was the goal or reporting period.
Same dates but a fresh period for exactly that calculation.
Make it {w2} or don't change the depot, which did my team want?

train mass-stats
Average parcel mass by vendor in {c} for the last {d} days.|Use deliveries under {l} litres.
On the smaller boxes, who has the largest mean?
Take that cube restriction away while keeping the breakdown.
Average those packages for each carrier in place of the vendor detail.
What were the total kilos delivered to {c} across all vendors in {e} days?
How much does it cost to send {l} litres to {c}?
Could you count delivery runs by seller for this month?
Use the first or second version, whichever I meant.
For that average report no size limit, also don't remove the litre cap.
Which vendor on the other table has the same one?

train successive-filter
Count {b} deliveries through {r} this month.|Limit that to the late arrivals.
Can you narrow the remaining parcels to weights below {g} grams?
Take out the latest restriction and use all statuses again.
Can we see which warehouse supplied the most of the remaining deliveries?
How many shipments did {b2} receive from {s} last month?
What's the charge for a {g} g package going to {c}?
List total weights by buyer for {r} deliveries, previous {e} days.
Keep the late filter on this, take that same filter off too.
I need the details from that version or the earlier version.
Was it the carrier or the buyer we wanted excluded? Recalculate for me.

train freight-actuals
Highest actual freight charge by customer from {s} in the past {d} days.
Limit this review to trips that took over {h} hours, please.
Can we redo each of those maxima for {s2}?
From that analysis, only the customer with the largest maximum.
Which buyer got the most parcels from {s}?
Median freight charge by destination over the last {d} days.
Give me volume in litres on all deliveries from {s2} in {e} days.
Show the average from a fresh report while keeping that one exactly as it was.
Could you pick their higher one for the other account?
Do I need this report or the minimum report? Run the one I need.

train status-master
Delivered units by shipper in {d} days to {b}.
Can we do the punctual ones from that list?
Of those, senders using {r} only.
Same count by customer please, drop the buyer restriction.
For {b}, mean transit duration on late deliveries across {e} days.
How many units did {s} get into {c} in the last {d} days?
Count on-time arrivals at {b} regardless of shipper or period.
The previous buyer, whichever one it was before this one.
Which of both those reports is mine? I'd like that total.
Choose the late ones, but only if they weren't late.

train pending-space
I have a {g} gram parcel for {c}. How much for freight?
The carton volume we needed is {l} litres.
Could we price it now with {l} L from {w}?
Use {l} litres, but I need delivery to {c2} for this estimate.
Separate shipment going to {c}, weight {a} kg. Freight estimate?
What are the average cubic centimetres shipped by {s} per parcel?
How many consignments have travelled from {w} to {c}?
I have two cartons at {a} and {l} litres, use the one you meant.
Quote the same package with none of those details kept.
Do you want the volume for this one or the next one? Please calculate.

train time-services
Median transit time by carrier from {w} for deliveries in the last {d} days.
Which outfit has the shortest median in that report?
Repeat for {w2} but compare across destinations this time.
What were those medians for parcels weighing over {g} g?
Can I get the mean journey duration from {w} last month?
How many deliveries from {w} took at most {h} hours in {e} days?
Compare on-time rates for carriers going from {w} to {c}.
Replace that time with {h} hours, or was it the reporting window that changed?
Keep that breakdown and give me the single number with no breakdown.
I can't tell which comparison to use. Do the usual calculation.

train capacity-buyer
Give me total cubic volume for {b} deliveries over {d} days.
Separate those litres by shipper so I can allocate space.
Use only orders taking longer than {h} hours on that same account.
What volume do we get instead if we switch the buyer to {b2}?
Make a new estimate for {l} L going to {c} please.
I need median size for completed deliveries to {b} over {e} days.
List the combined volume by carrier for all customers in {c} last month.
New account for that report? Either {b} or {b2} I think.
Give me those litres from the revised job or the original one.
Run both as one request, volume for this customer and volume ignoring the customer.

train sender-fill
Please calculate the delay hours and the part of transit they account for, for a specific sender using {r} over {e} days.
{s} is the shipper to use.
I'd like that delay report for {s2} with {d} days in scope.
Apply the shipper name {s} to the calculation above and show the percentage.
How many packages did {s} send last month?
How much of its travel time did buyer {b} lose to lateness in {d} days?
New shipper delay report for {s2}, all couriers over the previous {e} days.
It's {s}, unless the name I meant to put in was {s2}.
No need to know the sender, but calculate the delay for that precise sender.
I meant the customer or the seller from our other conversation.

train outgoing-shares
Which depot sent out the most parcels in {d} days?
Can I see the figures for every depot in that ranking?
Rerun over {e} days to check whether the leader changes.
Show the smallest rather than the largest of those totals.
What came into {w} last month in units?
Show parcel dispatch and receipt counts for {w2} in the past {e} days.
Count of completed deliveries heavier than {g} grams by origin.
Take the depot I didn't mention. Or leave the depots alone.
Change that to the first number for the other one.
I want that comparison from another report, for the same period or maybe a new one.

train full-lane
What percentage of parcels got from {w} to {c} within {h} hours on each carrier?|Limit the arrivals to last month.
Do that with {c2} on the receiving end.
Could you give my dispatcher the same chart for the past {d} days?
Set the threshold on those journeys at {a} days inclusive.
For the whole network, which carrier had the shortest average transit over {d} days?
I need carrier comparisons for {w2} to {c} by promise in {e} days.
What did recipients pay to ship into {c} last month in total?
Does the old target go on this one? Compare them anyway.
Use the second destination, whichever it was.
Undo one thing from the previous run for {w}.

train count-over-time
In {d} days of deliveries what was the count per customer for {r}?
Could you run the very same query with {r2}?
Within those totals, keep only parcels under {a} kg.
I want the breakdown switched from buyer to depot on that report.
Delivered parcel count for {r} last month?
Which carrier delivered the most packages for {b} in {e} days?
How many distinct customers got deliveries from {s} this year?
Use their account from the other query, if it was theirs.
Can you roll things back for one of those dimensions?
Start that same count from scratch, leaving the original filters on and off.

train precise-mass
How many boxes weighed exactly {g} g in {d} days?
Look at weights at or above my target, including ties.
Do that tally by buyer with the grams unchanged.
Only {s} consignments in that result.
Sum the kilograms received by {b} over {d} days.
Get delivery counts for parcels lighter than {g} grams last month.
How many packages did {r} carry in {e} days?
Is the revised cutoff bigger or smaller? Run it.
Round that one back to what it was before.
Use a different comparison unless we agreed to keep that comparison.

train second-price
Estimate freight into {c} for {g} grams in {l} L.
Is the estimate different if I send it from {w}?
For that box replace the weight with {a} kg.
What if the consignee for the same parcel were in {c2}?
What price to ship a separate {a} kg carton to {c2}?
Get average freight on all deliveries to {c} this month.
How much weight arrived in {c} over {d} days?
Their other parcel, what was the price?
Fix one measurement on the estimate, {a} or {l}.
Any idea which address that was for? Requote the previous address instead.

train late-proportion
Show delay hours as a fraction of transport hours for {s} shipments over {d} days.
On that same basis check the orders handled by {r}.
Keep my measure and dates and use {s2} as sender.
Shorten this to {a} weeks so I can show the latest delay.
What fraction of transit was late for {b} in the last {e} days?
How many packages from {s} missed their delivery promise?
Sum transit time for deliveries handled by {r} over {d} days.
It's overdue, was that their percentage or their number?
Move it to the other relationship but leave the original side as well.
Would you take one company off that previous list?

train buyer-city
What is the highest volume on one delivery to {b} over {d} days?|Break it down by carrier instead of giving the overall figure.
Which of those carriers had the smallest maximum?
Start with that output. Could you keep only the {c} destination?
Give us the original combined result again without the split.
Could I get the maximum volume for every buyer in {c} this quarter?
How many deliveries did {b} receive over {e} days?
What's the biggest parcel {r} took to {c2} in {d} days, in litres?
Can you resend the other volume result, whichever it was?
Pick one of those two reports and change it.
Would the latest one be the first one? Use that volume.

train ranking-ties
Who received the smallest number of parcels through {r} over {d} days?
Give me all the buyers on that report as well as the minimum.
Can we find the opposite end of that ranking for the same courier?
Same question. I only need the on-time parcels this time.
Most units delivered by warehouse in the past {e} days?
Count deliveries by carrier for {b} last month.
Number of different buyers served by {r} in {d} days?
That buyer in the other ranking, who was it?
Can we use their second set of records for the winner?
Use all couriers but stick to just {r} in the count.

train distinct-vendors
Per carrier, count distinct shippers delivering over the last {d} days.
Of these carriers tell me the one that worked with most senders.
Retain the distinct count and put {c} as destination.
Can you recalculate those figures with {e} days of arrivals?
Count distinct carriers for each shipper over {d} days.
For all shipments to {c} how many different senders do you see this month?
How much time on average did {s} packages spend travelling?
Which of their company counts? Use the previous one.
I need the other number by sender or by carrier.
Either keep the comparison as it is or use the older comparison.

train period-and-threshold
Count arrivals over {d} days that took longer than {h} hours.
Set that travel limit to {a} days.
Please keep the travel condition for the previous calendar month.
Now let through consignments with a journey of exactly {h} hours too.
How many parcels arrived over the past {e} days regardless of trip time?
Median elapsed hours on arrivals through {r} last month?
What's the total freight on shipments taking longer than {h} hours?
Change the days, I meant {a} for one of those times.
Both windows have to stay. Please remove one window.
What about the second time period against the first one?

train parcel-split
How many shipments arrived at {b} in {d} days from {s}?
Can you group that by the courier we used?
Actually {b2} was the recipient. Redo the count.
Include just the deliveries of at least {a} kilograms in my existing tally.
How many deliveries did {b} receive from all suppliers this month?
Price a shipment of {a} kg from {w} to {c}.
New question about {s}. How many different buyers in {e} days?
Is the company the buyer or the sender here? Could you change their side?
The other consignee for that other total, please.
Can you use a fresh buyer without revising the buyer on this report?

train partial-route
Starting at {w} I need the delivery success percentage by carrier for a particular destination over {d} days.
The destination to finish the comparison is {c}.
I need the same rates to {c2} based on arrival within {h} hours.
Delivering to {c} for this, and could we allow {a} days on the road?
What percentage did each carrier deliver from {w2} to {c} on time over {e} days?
All outbound parcels at {w} this week, how many?
Total freight into {c2} for deliveries during {d} days?
The city on our other route, whichever one that means.
Can you compare it using the other end of this route?
Please take the destination from the original report which is missing it.

train single-party-cost
Show the median freight on {s} deliveries to {b} over {d} days.
Can I have that middle charge for every carrier?
For the calculation above I need any customer, keep the shipper.
Please filter those figures to {w} only.
Freight paid by {b} over the previous {d} days, all sellers, total?
What was the median price in {c} last week?
List deliveries from {s} by customer in {e} days.
Use {s2} with the other one, not sure which name to change.
Can you keep both parties and forget one of them?
How about the other number for this customer or seller?

train rolling-exception
Number of late deliveries from {w} for the last {d} days.|Include only {r}.
What if you set that period to {e} days instead?
I'd like the earlier all-courier version back.
Retain those criteria for the other depot {w2}.
Show me the count of all arrivals for {r} over {d} days.
How many deliveries via {r2} reached {c} last month?
Weight in total sent by {s}, over {e} days.
Set the report back to whichever version we liked.
Drop the latest limit but keep every change.
On time or late, use the option I had in mind.

train delivery-clock
How many hours in total did parcels spend in transit to {b} in {d} days?
If you only use {s} as sender what does that total come to?
Use shipments on time for the previous sum.
Spread our result out by delivery city.
What's the percentage of trip time lost to delay for {b} last month?
Find the average time in transit for {s} over {e} days.
Compare elapsed time totals for carriers in {c} this month.
That one in days or on the other date please.
Can we keep the transit result and replace the total with the same one?
Was it the time or the other amount? Repeat it with {r}.

train amount-floor
In {d} days how much freight in total did we pay for parcels at least {g} grams?
Use {a} kilos instead as our existing lower bound.
For that total count equality on the other side, exclude parcels weighing exactly {g} g.
Can we remove the minimum weight and leave the rest?
What's the bill for one {g} gram parcel to {c}?
In the past {e} days, how many parcels weighed above {a} kilograms?
What was the highest freight on a delivery heavier than {g} grams?
We need the other amount on that minimum, whichever one is right.
Use the same floor and no weight restrictions.
Take it from the previous bill or start a completely separate bill.

train urgent-service
For arrivals from {w} in {c}, compare the carriers by promise over {d} days.|Could we switch the service test to at most {h} hours?
Now put that comparison back on the promised delivery date.
For our current deadline I need arrivals to {c2}.
Could you put this in a {e} day reporting period?
Count late deliveries from {w} to {c} over {d} days.
Compare carriers by promise from {w2} to {c2} for the previous month.
What share of time travelling was late on {s} deliveries in {c}?
The earlier performance target for the new one, which should I use?
Switch the service comparison around between the two, either way works.
Compare that carrier with the other one on the route you mean.

train quote-origin
What would a {g} gram package of {l} litres cost going from {w} to {c}?
Would sending that box from {w2} be any different?
Take the starting depot off my estimate.
Run the quotation again at {a} kg please.
Quote a new delivery to {c2} from {w}, {a} kg in {l} litres.
How many parcels left {w} in {d} days?
What did deliveries from {w} to {c} cost in total last month?
Use the second pickup point for the earlier package, or the other way around.
Give me another quote, either the same carton or a different one.
One of those measurements has changed to {a}. Please adjust.

train city-limit
How many parcels up to {l} litres did {r} take to {c} over {d} days?
Can you do that again leaving the destination unrestricted?
Provide a count per originating warehouse for that batch.
Make that maximum strict, I don't want parcels at exactly {l} litres.
What was the largest parcel by volume for {r} in {d} days?
Count all shipments delivered to {c2} in {e} days.
How much volume altogether arrived in {c} last month?
Could we take their earlier cap for the next count?
Set one of those filters to the value we discussed.
What if it isn't the city? Use that one.

train breakdown-correction
How many packages from {s} did each customer receive over {d} days?|Show the same numbers by courier instead.
Can you return to the first breakdown?
Just the top courier on this list please.
Keep my latest groups but switch to {s2} goods.
For the whole of last month, how many deliveries reached {b}?
Count all shipments from {s} in the last {e} days, one figure.
Which city received the most parcels from {s} last month?
Please take off one of those groups, whichever you think I mean.
I want both the first and second layout as one breakdown.
Which was the other list again? Use the other one instead.

dev quote-final-city
Price for a package with {l} litres of space weighing {g} g shipped from {w}, please.
Delivering the parcel in question to {c}.
Can I have the price now if we set the drop-off point to {c2} and keep the weight?
I found the address on my slip. It's {c}.
How much have shipments from {w} cost during the last {d} days?
I have another freight request for a {a} kg box to {c}, no fixed origin.
What would you charge to take {l} litres from {w2} into {c2} for my next parcel?
The drop-off address for this job might belong to a different job.
That city I gave my colleague, if she used the same package.
I can't remember if we're costing the new parcel or the old one.

dev account-high-cost
By seller, what was the most expensive single delivery received by {b} over {d} days?
I'm interested in what you get after excluding every courier except {r} from those figures.
Same maxima now showing where they went, by destination instead.
Apologies, our client for this is {b2}. Could you correct that and preserve everything else?
Can I get one freight maximum for {b} last month across all sellers?
Average charge by courier on all deliveries from {s} over {e} days?
What weight across all deliveries has {b} received over {d} days?
Remove the split I told you about on the other job from this job.
Could you give me their other price, the one before that?
I might have confused two accounts. Use the other account's conditions.

dev depot-directions
For the past {d} days, how many units went into {w} and how many left?|I noticed a mistake in the period. The figure should be for {e} days.
Use the shorter of our two periods for both columns.
Try the other warehouse {w2} and leave both movements in.
I'm after those same balances for last month now.
What was shipped out of {w2} last month, in units?
Counting only receipts at {w}, how many units in {d} days?
Count all delivered boxes above {g} grams dispatched from {w} over {e} days.
Which month's totals did I ask you for? Rework one of those months.
Do you think that new window applies to this report or a different report?
I'd like just that column from the last set, not sure which one.

dev duration-by-weight
Find the average trip time per seller where the shipment weighed below {g} g over the previous {d} days.
If we include parcels right on that weight boundary how do the averages look?
Show me the seller at the longest end of that list.
Weight should be {a} kg for this exercise, not what I sent earlier.
Which seller shipped the heaviest parcel in {d} days?
What was the average trip duration for {s} for all parcel weights over the past {e} days?
How many trips lasting beyond {h} hours ended last month?
That original number of mine was off. Change one of them to {a}.
Should this be a separate job at the old threshold? Go ahead.
I'm referring to the first seller on the other list, if we used one.

dev promise-by-route
For {w} departures into {c} over {d} days, what share on each carrier took no more than {h} hours?
For these same trips compare each courier with the promised date instead.
Keep the test and the start point but change the end point to {c2}.
On the last comparison restrict success to strictly less than the time I gave you.
Give me carrier success against promise on the lane from {w2} to {c2}, {e} days of arrivals.
How many arrivals in {c} took less than {h} hours from dispatch over {d} days?
Rank couriers by their mean trip time for the past {e} days.
Are we measuring by the due date or waiting for the earlier target to apply?
I was looking at the old route, whichever route the old one was.
That deadline could be for another client. Keep it if it isn't.

dev second-revision
Find total weight in kg by city on deliveries from {s} over {d} days.|Use deliveries by {r} only.
Could you leave the carrier field open again and take just late arrivals?
For the portion we just discussed separate the kilos by buyer instead of town.
What does the second result look like in a {e} day window?
How many different cities did {r} serve over the last {d} days?
Add up shipment weights from {s2} by recipient across all couriers last month.
What's the typical weight by destination using the median for {r} in {e} days?
Was the first or second set of figures for my other account? Use that set.
I was referring to the change before the last change, not sure which.
Please count the other loads unless those were the original ones.
"""


if __name__=='__main__':
    rows = build()
    print('Counts', Counter((r['split'],r['target']['relation']) for r in rows))
    print('Families',Counter(s for s,f in {(r['split'],r['family']) for r in rows}))
