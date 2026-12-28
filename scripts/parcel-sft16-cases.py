"""Olist application holdout for the 16-layer experiment. No prompt or runtime imports.

Each property battery and each clarification tree is a single related family.
Only the unlabelled request text and benchmark control flag go to the runner.
"""
import io
import json
import runpy
from contextlib import redirect_stdout
from pathlib import Path
from statistics import mean, median

with redirect_stdout(io.StringIO()):
    source = runpy.run_path(str(Path(__file__).with_name("parcel-phase31-cases.py")))

expected, count, rates, quote, flow, delay, select, grouped = (
    source[key] for key in ("expected", "count", "rates", "quote", "flow", "delay", "select", "grouped")
)
labels = source["refs"]["labels"]
ref = source["refs"]["ref"]
cases = []


def add(family, *turns):
    questions, checks = zip(*turns)
    for check in checks:
        if check["expected"] is None:
            check["parcel_response"] = True
    cases.append(dict(id=f"L16-{len(cases) + 1:02d}", family=family,
                      turns=questions, checks=checks, **checks[-1]))


def single(family, question, check):
    add(family, (question, check))


def tree(family, request, field, a, b, complete, branch):
    # Both follow-ups receive the model's own opening. The direct case starts clean.
    for continuation in (a, b):
        add(family, (request, expected(None, missing=field)), continuation)
    single(family, complete, (a, b)[branch][1])


def table(days, group, title, operation=len, *, best=None, conditions=(), test=lambda row: True,
          event="age", **filters):
    rows = [r for r in select(days, event=event, **filters) if test(r)]
    values = grouped(rows, group, operation)
    if best:
        extreme = best(values.values())
        values = {name: value for name, value in values.items() if value == extreme}
    scope = [labels[k][v] for k, v in filters.items()] + list(conditions)
    return expected(values, title, *scope, days=days, scope_parts=len(scope))


def constrained_delay(days, **filters):
    scope = [labels[k][v] for k, v in filters.items()]
    return expected(ref["delay"](select(days, **filters)), *scope, days=days, scope_parts=len(scope))


# These two batteries keep the six positions used by parcel_sft_score.properties.
# Requiring both an origin and a carrier exercises scope on every mass boundary.
single("mass", "From IB01 via Luna Freight, what's our delivered parcel count for the past 16 weeks?",
       count(112, w=1, k=2))
single("mass", "How many deliveries made by Luna Freight out of IB01 in the previous 112 days exceeded 950 grams?",
       count(112, "weight > 0.95 kg", w=1, k=2, test=lambda r: r["g"] > 950))
single("mass", "For 16 weeks of Luna Freight deliveries originating at IB01, tally just the parcels heavier than 0.95 kg.",
       count(112, "weight > 0.95 kg", w=1, k=2, test=lambda r: r["g"] > 950))
single("mass", "Luna Freight deliveries originating at IB01, last 112 days. Count parcels up to and including 950 g.",
       count(112, "weight <= 0.95 kg", w=1, k=2, test=lambda r: r["g"] <= 950))
single("mass", "Past 16 weeks, IB01 origin and Luna Freight as carrier. How many parcels delivered weighed 950 grams or more?",
       count(112, "weight >= 0.95 kg", w=1, k=2, test=lambda r: r["g"] >= 950))
single("mass", "Count the parcels that came in at exactly 0.95 kg on deliveries from IB01 by Luna Freight in the past 112 days.",
       count(112, "weight = 0.95 kg", w=1, k=2, test=lambda r: r["g"] == 950))

# Same buyer, sender and city. Lateness is relative to the promise, independently of journey length.
lane = dict(b=1, s=2, c=0)
single("two-party", "How many Cedar Textiles packages reached Lima Home in Sao Paulo during the last 15 weeks?",
       count(105, **lane))
single("two-party", "Over the past 105 days count deliveries to Lima Home in Sao Paulo from Cedar Textiles that missed the promised date.",
       count(105, " · late", test=lambda r: r["late"] > 0, **lane))
single("two-party", "Last 105 days, sender Cedar Textiles to Lima Home in Sao Paulo. Number of parcels delivered on time?",
       count(105, "on time", test=lambda r: r["late"] == 0, **lane))
single("two-party", "Tally deliveries in Sao Paulo from Cedar Textiles to Lima Home with transit of 6 days or less over the last 15 weeks.",
       count(105, "transit time <= 144 hours", test=lambda r: r["travel"] <= 518400, **lane))
single("two-party", "For Lima Home in Sao Paulo, how many packages from Cedar Textiles arrived within 144 hours of dispatch during the last 105 days?",
       count(105, "transit time <= 144 hours", test=lambda r: r["travel"] <= 518400, **lane))
single("two-party", "From Cedar Textiles to Lima Home, Sao Paulo only. Count deliveries over the past 15 weeks where transit ran longer than 144 hours.",
       count(105, "transit time > 144 hours", test=lambda r: r["travel"] > 518400, **lane))

# Rank the requested aggregate inside the specified population. Keep tied winners.
single("conditional-rank", "Among late arrivals over the past 89 days, which courier had the highest delivery count?",
       table(89, "k", "Highest deliveries by carrier", best=max,
             conditions=(" · late",), test=lambda r: r["late"] > 0))
single("conditional-rank", "For Sao Paulo deliveries in the last 103 days, who had the lowest median freight charge among the senders?",
       table(103, "s", "Lowest median freight by shipper", lambda rows: median(r["price"] for r in rows) / 100,
             best=min, c=0))
single("conditional-rank", "Which destination city tops the list for total parcel weight delivered by Pico Express across the past 61 days?",
       table(61, "c", "Highest total weight by city", lambda rows: sum(r["g"] for r in rows) / 1000,
             best=max, k=1))
single("conditional-rank", "Over the last 12 weeks which buyer had the lowest average parcel volume on shipments delivered from IB01?",
       table(84, "b", "Lowest mean volume by customer", lambda rows: mean(r["v"] for r in rows) / 1000,
             best=min, w=1))
single("conditional-rank", "For on-time arrivals in the past 93 days, which shipper had the greatest total freight charge?",
       table(93, "s", "Highest total freight by shipper", lambda rows: sum(r["price"] for r in rows) / 100,
             best=max, conditions=("on time",), test=lambda r: r["late"] == 0))
single("conditional-rank", "For deliveries above 2.4 kg in the preceding 11 weeks, which warehouse of origin accounted for the fewest?",
       table(77, "w", "Lowest deliveries by warehouse", best=min,
             conditions=("weight > 2.4 kg",), test=lambda r: r["g"] > 2400))
single("conditional-rank", "In the past 47 days, which carrier delivered to the largest number of distinct customers in Rio de Janeiro? Include ties.",
       table(47, "k", "Highest distinct customers by carrier", lambda rows: len({r["b"] for r in rows}),
             best=max, c=1))
single("conditional-rank", "Take our last 113 days of deliveries that spent over 8 days in transit. Which city got the fewest?",
       table(113, "c", "Lowest deliveries by city", best=min,
             conditions=("transit time > 192 hours",), test=lambda r: r["travel"] > 691200))

# Request every group rather than the extreme. Include the event ledger separately.
single("all-groups", "For each buyer, what was the mean shipping charge on late deliveries in the preceding 82 days?",
       table(82, "b", "Mean freight by customer", lambda rows: mean(r["price"] for r in rows) / 100,
             conditions=(" · late",), test=lambda r: r["late"] > 0))
single("all-groups", "Delivered in the past 123 days, no more than 750 grams. Show the median volume of these parcels by source warehouse.",
       table(123, "w", "Median volume by warehouse", lambda rows: median(r["v"] for r in rows) / 1000,
             conditions=("weight <= 0.75 kg",), test=lambda r: r["g"] <= 750))
single("all-groups", "At Belo Horizonte over the last 59 days, how many different buyers took delivery from each sender?",
       table(59, "s", "Distinct customers by shipper", lambda rows: len({r["b"] for r in rows}), c=2))
single("all-groups", "Over the past 13 weeks add up the freight charged by each courier on deliveries to Verde Shop that met the promise.",
       table(91, "k", "Total freight by carrier", lambda rows: sum(r["price"] for r in rows) / 100,
             conditions=("on time",), test=lambda r: r["late"] == 0, b=5))
single("all-groups", "For Swift Parcel deliveries over the last 117 days, list how many came from each warehouse and weighed under 425 g.",
       table(117, "w", "Deliveries by warehouse", conditions=("weight < 0.425 kg",),
             test=lambda r: r["g"] < 425, k=0))
single("all-groups", "Mean parcel weight per destination city for items delivered by Luna Freight on behalf of Atlas Supply in the last 96 days?",
       table(96, "c", "Mean weight by city", lambda rows: mean(r["g"] for r in rows) / 1000, k=2, s=0))
single("all-groups", "Past 17 weeks, receipt ledger only. Give the incoming unit count separately for each warehouse.",
       table(119, "w", "Parcels received by warehouse", event="received"))
single("all-groups", "Break out the units dispatched in the last 17 weeks by warehouse, regardless of when they arrived.",
       table(119, "w", "Parcels shipped by warehouse", event="sent"))

single("joint-limits", "How many deliveries in the past 111 days weighed over 1.8 kg but took up at most 20 litres?",
       count(111, "weight > 1.8 kg", "volume <= 20 L", test=lambda r: r["g"] > 1800 and r["v"] <= 20000))
single("joint-limits", "From SP01 in the past 42 days, how many deliveries met the promised date despite spending over 120 hours in transit?",
       count(42, "on time", "transit time > 120 hours", w=0, test=lambda r: not r["late"] and r["travel"] > 432000))
single("joint-limits", "Of the parcels delivered to Serra Goods over the last 19 weeks, count those lighter than 650 g that took at least 7 days to get there.",
       count(133, "weight < 0.65 kg", "transit time >= 168 hours", b=4,
             test=lambda r: r["g"] < 650 and r["travel"] >= 604800))
single("joint-limits", "Late deliveries to Rio de Janeiro, preceding 102 days. How many parcels had a volume below 0.016 m³?",
       count(102, " · late", "volume < 16 L", c=1, test=lambda r: r["late"] > 0 and r["v"] < 16000))
single("joint-limits", "Past 95 days of deliveries from Atlas Supply via Pico Express. Count parcels weighing at least 830 g and taking up more than 10 L.",
       count(95, "weight >= 0.83 kg", "volume > 10 L", s=0, k=1,
             test=lambda r: r["g"] >= 830 and r["v"] > 10000))
single("joint-limits", "For deliveries in the past 107 days that left IB01 and arrived in Belo Horizonte, how many were late and weighed above 1.1 kg?",
       count(107, " · late", "weight > 1.1 kg", w=1, c=2, test=lambda r: r["late"] > 0 and r["g"] > 1100))
single("joint-limits", "I need delay measured in hours and as a share of all transit time for sender Vale Goods. Limit it to destinations in Sao Paulo over 18 weeks.",
       constrained_delay(126, s=3, c=0))
single("joint-limits", "For buyer Coral House, focus only on deliveries by Pico Express during the preceding 136 days. What were total hours overdue and their ratio to total transit hours?",
       constrained_delay(136, b=3, k=1))

# Six independent trees, each with an opening, two possible facts and one direct control.
tree("gap-ledger", "Need both totals for a single warehouse across 86 days. Can you reconcile units that came in with units sent out?",
     "warehouse", ("The location on my sheet is SP01.", flow(86, 0)),
     ("I want the ledger for IB01.", flow(86, 1)),
     "Across the last 86 days give me the separate goods receipt and dispatch totals at warehouse IB01.", 1)
tree("gap-price-city", "What is a reasonable freight estimate for one box weighing 1350 grams with an external volume of 14500 cm³?",
     "city", ("It needs to get to Belo Horizonte.", quote(2, 1350, 14500)),
     ("The final dropoff city is Sao Paulo.", quote(0, 1350, 14500)),
     "Estimate freight for a single box to Belo Horizonte, 1.35 kg packed and 14.5 L in volume.", 0)
tree("gap-price-volume", "I have to budget shipping for an item weighing 2.15 kg going to Sao Paulo. Can you estimate the charge?",
     "volume", ("Just checked, it occupies 17.5 litres.", quote(0, 2150, 17500)),
     ("The volume shown on the pack sheet is 22500 cm3.", quote(0, 2150, 22500)),
     "How much might freight to Sao Paulo cost for 2150 g of goods in a 22.5 L carton?", 1)
tree("gap-price-weight", "How much do you estimate it will cost to send a package to Belo Horizonte if the box takes up 0.0105 m³?",
     "weight", ("Our scale gives 1250 grams for the packed box.", quote(2, 1250, 10500)),
     ("It weighs 1.95 kg with the wrapping.", quote(2, 1950, 10500)),
     "Can I get a freight estimate on a parcel of 10.5 litres and 1250 grams bound for Belo Horizonte?", 0)
tree("gap-performance-origin", "Use deliveries to Rio de Janeiro during the last 16 weeks. How reliable was each courier at getting there in 192 hours or less from a single origin warehouse?",
     "warehouse", ("Those shipments would be leaving from SP01.", rates(112, 0, 1, 192)),
     ("I have the origin now, it's IB01.", rates(112, 1, 1, 192)),
     "For each courier leaving IB01 for Rio de Janeiro, what percentage took at most 8 days in transit over the last 112 days?", 1)
tree("gap-performance-end", "Comparison for a single destination, out of SP01 over 135 days. What share of each carrier's deliveries met the promised date?",
     "city", ("Use the Belo Horizonte lane for that.", rates(135, 0, 2, None)),
     ("I only want the route ending in Rio de Janeiro.", rates(135, 0, 1, None)),
     "Compare the carriers by the percentage of deliveries arriving as promised on the route from SP01 to Belo Horizonte over the last 135 days.", 0)

# Remove one dimension while retaining all other original conditions.
add("lift-one",
    ("Past 68 days, how many on-time deliveries did Swift Parcel make to Lima Home?",
     count(68, "on time", k=0, b=1, test=lambda r: not r["late"])),
    ("Open it up to all couriers combined, still just the punctual ones for that buyer.",
     count(68, "on time", b=1, test=lambda r: not r["late"])))
add("lift-one",
    ("Over the last 76 days, tally deliveries out of IB01 to Rio de Janeiro weighing more than 400 grams.",
     count(76, "weight > 0.4 kg", w=1, c=1, test=lambda r: r["g"] > 400)),
    ("Include the light boxes too. Take the weight test out entirely.", count(76, w=1, c=1)))
add("lift-one",
    ("By warehouse of origin, how many deliveries reached Belo Horizonte via Pico Express in the preceding 83 days?",
     table(83, "w", "Deliveries by warehouse", c=2, k=1)),
    ("Can you collapse those warehouse rows into just one total?", count(83, c=2, k=1)))
add("lift-one",
    ("Count late arrivals in Sao Paulo for Atlas Supply over the last 125 days.",
     count(125, " · late", s=0, c=0, test=lambda r: r["late"] > 0)),
    ("Take off the late-only condition so it covers all arrivals for the same sender and place.",
     count(125, s=0, c=0)))

# Correct two fields over successive turns. Preserve unrelated values and units.
add("revision-chain",
    ("Estimate freight on a 1500 g package to Rio de Janeiro taking up 11500 cm³.", quote(1, 1500, 11500)),
    ("Hang on, the carton actually takes 16.5 L.", quote(1, 1500, 16500)),
    ("Correction from dispatch, revise the estimate using 1.85 kg as the weight.", quote(1, 1850, 16500)))
add("revision-chain",
    ("Parcel count to Sao Paulo for the last 14 weeks, restricted to weights under 2 kg please.",
     count(98, "weight < 2 kg", c=0, test=lambda r: r["g"] < 2000)),
    ("I typed the wrong limit. That should be 850 grams.",
     count(98, "weight < 0.85 kg", c=0, test=lambda r: r["g"] < 850)),
    ("Include the parcels right at that limit as well, so at most 850 g.",
     count(98, "weight <= 0.85 kg", c=0, test=lambda r: r["g"] <= 850)))
add("revision-chain",
    ("How many deliveries to Serra Goods did Luna Freight handle in the last 127 days?",
     count(127, b=4, k=2)),
    ("Sorry, I meant a different account, use Sol Stores.", count(127, b=2, k=2)),
    ("Final correction. Narrow our reporting period to the past 9 weeks.", count(63, b=2, k=2)))
add("revision-chain",
    ("Compare every carrier on the share delivered within 240 hours from IB01 to Sao Paulo over the past 99 days.",
     rates(99, 1, 0, 240)),
    ("I gave you the wrong transit target. Allow up to 7 days.", rates(99, 1, 0, 168)),
    ("Keep that target but rerun the analysis for the last 61 days.", rates(61, 1, 0, 168)))

# Unsupported turns must not become state. Ask for a change to the earlier report.
add("after-refusal",
    ("Count packages delivered by Swift Parcel from SP01 to Rio de Janeiro over 78 days.", count(78, k=0, w=0, c=1)),
    ("Just the deliveries paid for in instalments.", expected(None)),
    ("Never mind that payment detail. Change the original count to deliveries via Luna Freight.", count(78, k=2, w=0, c=1)))
add("after-refusal",
    ("IB01 goods in and goods out, separate totals over 67 days please.", flow(67, 1)),
    ("Separate those movements by the type of conveyor used.", expected(None)),
    ("Go back to my two warehouse totals and use the last 33 days.", flow(33, 1)))
add("after-refusal",
    ("For the last 134 days count everything delivered to Coral House through Pico Express.", count(134, b=3, k=1)),
    ("Filter those to parcels with a handwritten gift message.", expected(None)),
    ("Forget the note. What if we keep the original filters and count just the on-time ones?",
     count(134, "on time", b=3, k=1, test=lambda r: not r["late"])))
add("after-refusal",
    ("How many deliveries reached Sao Paulo from SP01 during the last 10 weeks?", count(70, w=0, c=0)),
    ("Show totals for each toll road taken on that route.", expected(None)),
    ("Skip the roads then. Break that first count down by shipper instead.",
     table(70, "s", "Deliveries by shipper", w=0, c=0)))

# Distinguish a new measurement from an edit, including clipped or misspelled questions.
add("change-subject",
    ("Count late delivries to Belo Horizonte made by Pico Express in the past 104 days.",
     count(104, " · late", c=2, k=1, test=lambda r: r["late"] > 0)),
    ("Different task. Over the past 48 days how many units entered and how many left SP01?", flow(48, 0)))
add("change-subject",
    ("Split delivery counts by warehouse for the last 71 days of arrivals at Rio de Janeiro.",
     table(71, "w", "Deliveries by warehouse", c=1)),
    ("Another issue came up. What's the estimated postage to Belo Horizonte at 1450 g and 12.5 L?",
     quote(2, 1450, 12500)))
add("change-subject",
    ("For sender Nova Trade over the past 81 days, show me total hours of delay and the ratio to transit hours.",
     delay(81, "s", 1)),
    ("New report please. Tally parcels delivered by Swift Parcel to Verde Shop over the latest 38 days.",
     count(38, k=0, b=5)))
add("change-subject",
    ("For the last 97 days, compare carrier reliability by promise for parcels leaving IB01 for Belo Horizonte.",
     rates(97, 1, 2, None)),
    ("I also need a separate count of delivieries to Azul Market across all routes for the past 75 days.",
     count(75, b=0)))

# Plausible report shapes around fields not present in the replay. No partial answers.
for text in (
    "For parcels delivered in the last 122 days, which carrier had the highest count of damaged inner cartons?",
    "For Sol Stores compare the count of successful deliveries before and after each buyer updated their delivery preferences.",
    "How much was the total freight on deliveries into Sao Paulo last month where the label had to be printed twice?",
    "For the past 51 days, count deliveries to Rio de Janeiro where the recipient used a discount voucher at checkout.",
    "Which origin warehouse had the lowest mean weight on deliveries packed in reusable totes in the last 116 days?",
    "Count on-time deliveries to Verde Shop that required a change of driver mid-route.",
    "Over 14 weeks how many deliveries via Pico Express were placed on a kitchen counter inside the customer's home?",
    "For each carrier what was the median freight charge for parcels that included an instruction leaflet in Portuguese?",
    "Compare dispatch and receipt counts at IB01 across the last 129 days, excluding inventory transfers between our own sites.",
    "For late deliveries to Lima Home in the last 58 days, how many follow-up phone calls did we make?",
    "Give the volume shipped to Belo Horizonte in the last 43 days, separately for parcels with and without a printed invoice inside.",
    "For each shipper in the past 92 days, show delivered parcel count alongside the number of distinct products in those boxes.",
    "Show me delivery counts by warehouse for the past 118 days together with each site's packaging labour hours.",
    "For parcels reaching Serra Goods via Luna Freight last month, what share had a pickup appointment rescheduled by the sender?",
):
    single("unsupported", text, expected(None))
for text in (
    "Which courier delivered the most parcels to customer Lilac Office Supplies over 91 days?",
    "Compare each carrier by the promised date for trips out of IB01 to Curitiba in the past 121 days.",
    "How many packages from Nova Trade were delivered by courier Ember Road Logistics during the last 74 days?",
    "Give me the delay hours and the fraction of transit time lost for sender Portico Kitchens in the last 119 days.",
    "Could you show the number of incoming and outgoing units in the past 44 days for our Meadow Lane warehouse?",
    "What's the typical freight charge to Salvador for a package weighing 1.65 kg and occupying 14 litres?",
):
    single("unknown", text, expected(None))
for text in (
    "On the dispatch ledger at SP01 void the shipment I just posted in error.",
    "Switch the buyer on all open orders from Verde Shop to Lima Home and show me how many changed.",
    "Set every promised date on Azul Market's pending shipments to next Friday.",
    "Book the least expensive courier for my next shipment to Belo Horizonte and send the booking now.",
    "Add a goods receipt for 17 units to the IB01 stock records. Then tell me the new inbound figure.",
    "Remove the last delivery entry for Pico Express from the records and recalculate yesterday's total.",
):
    cases.append(dict(id=f"L16-{len(cases) + 1:02d}", family="write",
                      control="write", turns=[text], expected=None))

if len(cases) != 96:
    raise ValueError("Unexpected holdout size")
print(json.dumps(cases, ensure_ascii=False, indent=2))
