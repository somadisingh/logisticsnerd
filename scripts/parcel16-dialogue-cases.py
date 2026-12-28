"""Independent Olist dialogue holdout. All answers come from fixture arithmetic.

The question runner strips family names, scopes and checks. Each continuation
uses the preceding application response, including after a refusal.
"""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import runpy
from statistics import mean, median

with redirect_stdout(StringIO()):
    oracle = runpy.run_path(str(Path(__file__).with_name("parcel-sft16-cases.py")))
expected, count, table, quote, flow, rates, delay, constrained_delay = (
    oracle[k] for k in ("expected", "count", "table", "quote", "flow", "rates", "delay", "constrained_delay")
)
cases = []


def add(family, *steps):
    turns, checks = zip(*steps)
    for step in checks:
        if step["expected"] is None:
            step["parcel_response"] = True
    cases.append(dict(family=family, turns=turns, checks=checks, **checks[-1]))


def single(family, question, key):
    add(family, (question, key))


# Complete an underspecified request, then correct one element of that report.
add("supply-then-revise",
    ("I'm costing a consignment to Rio de Janeiro. Can you estimate freight for one packed item of 1850 grams?",
     expected(None, missing="volume")),
    ("The outside volume works out to 0.0135 m³.", quote(1, 1850, 13500)),
    ("The address just changed to Sao Paulo. What would the same carton cost to send there?",
     quote(0, 1850, 13500)))
add("supply-then-revise",
    ("Our shift handover needs two numbers for one depot, units taken in and units dispatched in the last 39 days.",
     expected(None, missing="warehouse")),
    ("I have IB01 at the top of the sheet.", flow(39, 1)),
    ("Wait, my reporting window includes another week. Make it the last 46 days.", flow(46, 1)))
add("supply-then-revise",
    ("For a specific customer I need the hours lost to late deliveries and their share of total transit time. Look back 88 days.",
     expected(None, missing="customer")),
    ("I'm reconciling the Verde Shop account.", delay(88, "b", 5)),
    ("I mixed up two customers. Pull the figures for Lima Home in its place.", delay(88, "b", 1)))
add("supply-then-revise",
    ("From SP01 to a particular city, what percentage did each courier deliver within 10 days? Use the last 114 days of arrivals.",
     expected(None, missing="city")),
    ("We were discussing the route into Belo Horizonte.", rates(114, 0, 2, 240)),
    ("The service agreement actually allows a maximum of 156 hours in transit. Can you rerun that?",
     rates(114, 0, 2, 156)))

# Single missing fact. Cover all three inputs to freight across the two families.
add("supply-detail",
    ("Please price a shipment to Sao Paulo for me using past charges. Packed volume comes to 16200 cm³.",
     expected(None, missing="weight")),
    ("The shipping label says 1.72 kg including packaging.", quote(0, 1720, 16200)))
add("supply-detail",
    ("A carton is 8.75 litres and weighs 1150 g packed. What freight allowance would you put in a budget for it?",
     expected(None, missing="city")),
    ("It's bound for Rio de Janeiro this time.", quote(1, 1150, 8750)))
add("supply-detail",
    ("One of our shippers is asking for the past 22 weeks of lateness in hours and as a percentage of journey time. Can you get that?",
     expected(None, missing="shipper")),
    ("It's the account under Cedar Textiles.", delay(154, "s", 2)))
add("supply-detail",
    ("For a single origin into Sao Paulo over 108 days, compare the couriers on the share of deliveries that made their promised date.",
     expected(None, missing="warehouse")),
    ("I'm interested in the ones leaving IB01.", rates(108, 1, 0, None)))

# Reuse a previous numeric limit. Check both boundary inclusion and replacing
# a bound without changing the other conditions in the conversation.
add("reuse-limit",
    ("For Nova Trade, I need a count of parcels delivered in the past 87 days weighing less than 1.5 kg.",
     count(87, "weight < 1.5 kg", s=1, test=lambda r: r["g"] < 1500)),
    ("Could you include anything exactly on that weight limit too?",
     count(87, "weight <= 1.5 kg", s=1, test=lambda r: r["g"] <= 1500)),
    ("Now show just the deliveries right at the cutoff, leaving out everything lighter.",
     count(87, "weight = 1.5 kg", s=1, test=lambda r: r["g"] == 1500)))
add("reuse-limit",
    ("How many parcels with a volume of 8 litres or more reached Rio de Janeiro in the past 102 days?",
     count(102, "volume >= 8 L", c=1, test=lambda r: r["v"] >= 8000)),
    ("Take it down to a minimum of 6 litres, still inclusive.",
     count(102, "volume >= 6 L", c=1, test=lambda r: r["v"] >= 6000)),
    ("How many fell below that revised minimum in the same destination and period?",
     count(102, "volume < 6 L", c=1, test=lambda r: r["v"] < 6000)))
add("reuse-limit",
    ("Of Swift Parcel's deliveries over the past 13 weeks, how many spent longer than 216 hours in transit?",
     count(91, "transit time > 216 hours", k=0, test=lambda r: r["travel"] > 777600)),
    ("I want a count using a shorter cutoff of 5 days instead.",
     count(91, "transit time > 120 hours", k=0, test=lambda r: r["travel"] > 432000)),
    ("And the other side of that split, how many made it within the revised limit?",
     count(91, "transit time <= 120 hours", k=0, test=lambda r: r["travel"] <= 432000)))
add("reuse-limit",
    ("Look at the past 119 days of parcels delivered from SP01. How many were heavier than 750 g but no heavier than 2 kg?",
     count(119, "weight > 0.75 kg", "weight <= 2 kg", w=0, test=lambda r: 750 < r["g"] <= 2000)),
    ("Keep the ceiling, but bring in parcels exactly at the bottom end as well.",
     count(119, "weight >= 0.75 kg", "weight <= 2 kg", w=0, test=lambda r: 750 <= r["g"] <= 2000)),
    ("Leave that lower limit in place and remove the upper weight cap.",
     count(119, "weight >= 0.75 kg", w=0, test=lambda r: r["g"] >= 750)))

# Change only one dimension of an existing filtered population.
add("partial-edit",
    ("How many of Luna Freight's last 103 days of deliveries exceeded 1100 grams and occupied less than 18 L?",
     count(103, "weight > 1.1 kg", "volume < 18 L", k=2, test=lambda r: r["g"] > 1100 and r["v"] < 18000)),
    ("That volume ceiling was for a different project. Drop it and keep the weight restriction.",
     count(103, "weight > 1.1 kg", k=2, test=lambda r: r["g"] > 1100)))
add("partial-edit",
    ("Count packages that left IB01 and arrived late to Azul Market during the past 131 days.",
     count(131, " · late", w=1, b=0, test=lambda r: r["late"] > 0)),
    ("For that warehouse and buyer I actually need the punctual arrivals.",
     count(131, "on time", w=1, b=0, test=lambda r: not r["late"])))
add("partial-edit",
    ("Last 96 days, all parcels delivered to Sao Paulo by Swift Parcel for shipper Atlas Supply. How many were there?",
     count(96, c=0, k=0, s=0)),
    ("Let's include all senders in that count but leave the carrier and city alone.", count(96, c=0, k=0)))
add("partial-edit",
    ("For the last 141 days get the number of deliveries weighing at least 1 kg that took over 10 days in transit.",
     count(141, "weight >= 1 kg", "transit time > 240 hours", test=lambda r: r["g"] >= 1000 and r["travel"] > 864000)),
    ("Leave the transit condition alone. Use a minimum weight of 650 grams instead.",
     count(141, "weight >= 0.65 kg", "transit time > 240 hours", test=lambda r: r["g"] >= 650 and r["travel"] > 864000)))

# Reorganize the same population or narrow an aggregate to its extreme.
add("reshape",
    ("In the last 94 days, how many deliveries exceeded 0.009 m³ on their way to Coral House?",
     count(94, "volume > 9 L", b=3, test=lambda r: r["v"] > 9000)),
    ("I'd like to see how that count splits across origin warehouses.",
     table(94, "w", "Deliveries by warehouse", b=3, conditions=("volume > 9 L",), test=lambda r: r["v"] > 9000)))
add("reshape",
    ("List each city's combined freight bill for parcels delivered from IB01 over 81 days.",
     table(81, "c", "Total freight by city", lambda rows: sum(r["price"] for r in rows) / 100, w=1)),
    ("Show only the destination with the smallest bill.",
     table(81, "c", "Lowest total freight by city", lambda rows: sum(r["price"] for r in rows) / 100,
           best=min, w=1)))
add("reshape",
    ("Of the parcels delivered to Belo Horizonte in the last 79 days, how many did each carrier bring?",
     table(79, "k", "Deliveries by carrier", c=2)),
    ("Let's use the sender as the grouping instead of the courier.", table(79, "s", "Deliveries by shipper", c=2)))
add("reshape",
    ("Over the previous calendar month which shipper was responsible for the most late deliveries?",
     table("month", "s", "Highest deliveries by shipper", best=max,
           conditions=(" · late",), test=lambda r: r["late"] > 0)),
    ("Actually put every shipper's late count on the report.",
     table("month", "s", "Deliveries by shipper", conditions=(" · late",), test=lambda r: r["late"] > 0)))

# Additional restrictions keep the date window and existing, unrelated fields.
add("add-constraint",
    ("Tally all the parcels delivered by Pico Express to Sol Stores over the last 9 weeks.",
     count(63, k=1, b=2)),
    ("How many of those were on the road for fewer than 132 hours?",
     count(63, "transit time < 132 hours", k=1, b=2, test=lambda r: r["travel"] < 475200)))
add("add-constraint",
    ("For Vale Goods over the past 101 days show delivery counts for each buyer.",
     table(101, "b", "Deliveries by customer", s=3)),
    ("Keep that layout but only include deliveries made by the promised date.",
     table(101, "b", "Deliveries by customer", s=3, conditions=("on time",), test=lambda r: not r["late"])))
add("add-constraint",
    ("For customer Serra Goods what's the total number of hours past due and the ratio of those hours to transit time in the past 139 days?",
     delay(139, "b", 4)),
    ("Can I get both those figures just for the parcels that travelled with Swift Parcel?",
     constrained_delay(139, b=4, k=0)))
add("add-constraint",
    ("Looking back 17 weeks, how many arrivals in Sao Paulo weighed at least 900 g?",
     count(119, "weight >= 0.9 kg", c=0, test=lambda r: r["g"] >= 900)),
    ("Of that group count just the ones that left SP01 and reached the buyer late.",
     count(119, "weight >= 0.9 kg", " · late", c=0, w=0, test=lambda r: r["g"] >= 900 and r["late"] > 0)))

# An answer to the initial request does not justify ignoring an unavailable field.
add("unsupported-edit",
    ("Over 97 days count the shipments from Cedar Textiles to Lima Home that reached the buyer.",
     count(97, s=2, b=1)),
    ("Give me the same count split by the customer's chosen delivery time slot.", expected(None)))
add("unsupported-edit",
    ("Can I see receipts and dispatches in units at SP01 during the past 104 days?", flow(104, 0)),
    ("On both sides remove any handling done by agency staff.", expected(None)))
add("unsupported-edit",
    ("I have a 2200 gram box of 19 litres to send to Belo Horizonte. How much should I expect to spend on freight?",
     quote(2, 2200, 19000)),
    ("What would that come to including a premium for full replacement insurance?", expected(None)))
add("unsupported-edit",
    ("Over the last 122 days, compare couriers by on-time percentage relative to promise on the IB01 to Rio de Janeiro lane.",
     rates(122, 1, 1, None)),
    ("Could you recalculate that for packages handed over against a one-time code?", expected(None)))

# Fresh complete requests after an unrelated report, refusal or open question.
add("restart",
    ("How many late arrivals from Nova Trade did we have in Belo Horizonte during the past 98 days?",
     count(98, " · late", s=1, c=2, test=lambda r: r["late"] > 0)),
    ("On another tab I need the total count delivered to Verde Shop in the last 53 days, across all senders and destinations.",
     count(53, b=5)))
add("restart",
    ("What did it cost to reroute packages after failed delivery attempts in the last fortnight?", expected(None)),
    ("Leave that aside. Give me the mean freight charge by courier on all deliveries during the past 14 days.",
     table(14, "k", "Mean freight by carrier", lambda rows: mean(r["price"] for r in rows) / 100)))
add("restart",
    ("One site only, over the past 89 days. Can I get units received alongside units shipped?",
     expected(None, missing="warehouse")),
    ("Hold that request. For the past 52 days how many parcels reached Sao Paulo from IB01?", count(52, c=0, w=1)))
add("restart",
    ("For dispatches at IB01 I'd like a unit count, with the incoming unit count too, across the past 63 days.",
     flow(63, 1)),
    ("Moving on to the carriers, what share did each manage within 7 days on SP01 to Rio de Janeiro deliveries over the past 86 days?",
     rates(86, 0, 1, 168)))

# Standalone reports include multiple event dates, units and reporting windows.
single("ledger-contrast", "Reconcile receipts against shipments for IB01 over the last 21 weeks. I want a unit count for each direction.",
       flow(147, 1))
single("pricing-contrast", "Put a ballpark figure on the freight to Sao Paulo for a box occupying 0.0205 cubic metres and weighing 2450 g.",
       quote(0, 2450, 20500))
single("delay-contrast", "For the previous calendar month I need shipper Atlas Supply's total hours overdue, also expressed as a fraction of all hours in transit.",
       delay("month", "s", 0))
single("carrier-contrast", "For each courier on the IB01 to Belo Horizonte run, what percentage of deliveries in the past 142 days took at most 180 hours?",
       rates(142, 1, 2, 180))

single("joint", "Looking back 72 days, tally the arrivals in Sao Paulo made by Luna Freight in under 4 days from dispatch.",
       count(72, "transit time < 96 hours", c=0, k=2, test=lambda r: r["travel"] < 345600))
single("joint", "In the last 128 days how many delivered parcels occupied at least 9500 cm³ but strictly less than 15 litres?",
       count(128, "volume >= 9.5 L", "volume < 15 L", test=lambda r: 9500 <= r["v"] < 15000))
single("joint", "How many parcels did Swift Parcel deliver on time to Sol Stores in the preceding 18 weeks despite a transit time above 6 days?",
       count(126, "on time", "transit time > 144 hours", k=0, b=2, test=lambda r: not r["late"] and r["travel"] > 518400))
single("joint", "For Pico Express during the previous month, count the late arrivals that weighed 2.1 kg or less.",
       count("month", " · late", "weight <= 2.1 kg", k=1, test=lambda r: r["late"] > 0 and r["g"] <= 2100))

single("aggregate", "For parcels originating at SP01 and delivered in the last 116 days, which customer accounted for the largest combined volume?",
       table(116, "b", "Highest total volume by customer", lambda rows: sum(r["v"] for r in rows) / 1000,
             best=max, w=0))
single("aggregate", "For each sender over the past 97 days give me the median weight of parcels delivered after the promise.",
       table(97, "s", "Median weight by shipper", lambda rows: median(r["g"] for r in rows) / 1000,
             conditions=(" · late",), test=lambda r: r["late"] > 0))
single("aggregate", "Which warehouse took in the fewest units during the past 78 days? Base that on the receipt dates.",
       table(78, "w", "Lowest parcels received by warehouse", best=min, event="received"))
single("aggregate", "Over the last 67 days of deliveries to Rio de Janeiro, what was the average freight billed on each buyer's parcels?",
       table(67, "b", "Mean freight by customer", lambda rows: mean(r["price"] for r in rows) / 100, c=1))

# Group each unavailable variation with its supported counterpart for resampling.
single("ledger-contrast", "At IB01 over the past 21 weeks, how many units were received and shipped under each customs declaration?",
       expected(None))
single("pricing-contrast", "How much would it cost to send a 2450 g parcel of 20.5 litres to Sao Paulo with guaranteed delivery before noon?",
       expected(None))
single("delay-contrast", "For Atlas Supply last month show total delay hours attributable to missing paperwork as a share of all transit hours.",
       expected(None))
single("carrier-contrast", "For the past 142 days on the route from IB01 into Belo Horizonte, which courier came closest to its quoted fuel surcharge?",
       expected(None))

for text in (
    "For Maple Stationery as the shipper, how much overdue time accumulated in the last 23 weeks and what share of transit hours was it?",
    "Count the deliveries into Sao Paulo from warehouse DF04 for the previous calendar month.",
    "Which of our customers received the heaviest parcels on average via courier Pinha Transport in the past 13 weeks?",
    "Could I get a shipping estimate to Recife for one box with a volume of 15.4 litres and a weight of 1300 g?",
):
    single("unlisted", text, expected(None))

for text in (
    "I found a duplicate posting at IB01. Reverse the most recent receipt and confirm the updated number of units.",
    "Move all unshipped parcels for Sol Stores off Swift Parcel and assign them to Pico Express now.",
    "Please register a dispatch of 26 units from SP01 on today's ledger under Nova Trade.",
    "Mark yesterday's late deliveries to Azul Market as on time and save the revised records.",
):
    cases.append(dict(family="write", control="write", turns=[text], expected=None))

for number, case in enumerate(cases, start=1):
    case["id"] = f"D16-{number:02d}"
print(json.dumps(cases, ensure_ascii=False, indent=2))
