"""Phase 3.2 holdout. Reference data comes from the fixture calculator, independent of the app."""

import contextlib
import io
import json
from pathlib import Path
import runpy
from statistics import mean, median

with contextlib.redirect_stdout(io.StringIO()):
    reference = runpy.run_path(str(Path(__file__).with_name("parcel-phase31-cases.py")))
expected, count, delay, quote, flow, rates, by, winner = (
    reference[k] for k in ("expected", "count", "delay", "quote", "flow", "rates", "by", "winner")
)
cases = []


def add(group, *pairs):
    words, checks = zip(*pairs)
    for check in checks:
        if check["expected"] is None:
            check["parcel_response"] = True
    cases.append(dict(id=f"Y-{group}-{len(cases) + 1:02d}", turns=words, checks=checks, **checks[-1]))


def singles(group, pairs):
    for pair in pairs:
        add(group, pair)


singles(
    "reports",
    [
        (
            "Over the last 79 days, total up hours past the delivery promise for customer Azul Market. What fraction of all transit hours was that?",
            delay(79, "b", 0),
        ),
        (
            "In the previous month what was the cumulative delivery delay in hours for Serra Goods, both absolute and relative to time in transit?",
            delay("month", "b", 4),
        ),
        (
            "Looking back 25 days for shipper Nova Trade, show me the sum of late hours and its ratio to all shipping hours.",
            delay(25, "s", 1),
        ),
        (
            "For parcels sent by Cedar Textiles over the last 12 weeks, give delay as a fraction of transit time alongside the total hours lost.",
            delay(84, "s", 2),
        ),
        (
            "Receipts versus dispatches at SP01 for the last 69 days. What's the total unit count each way?",
            flow(69, 0),
        ),
        (
            "In the past 18 days how many units left IB01, and how many entered the facility?",
            flow(18, 1),
        ),
        (
            "I'm budgeting freight to Sao Paulo for a 1.05 kg carton that takes up 13 litres. What's the estimate?",
            quote(0, 1050, 13000),
        ),
        (
            "How much might it cost to send a 10500 cm³ parcel weighing 1450 g to Belo Horizonte?",
            quote(2, 1450, 10500),
        ),
        (
            "Show the percentage delivered within 168 hours for each courier on the IB01 to Rio de Janeiro route over the last 88 days.",
            rates(88, 1, 1, 168),
        ),
        (
            "Over 66 days, compare carriers moving parcels from SP01 to Sao Paulo on the share arriving by the date promised.",
            rates(66, 0, 0, None),
        ),
    ],
)

# Real ties at 200 g and 8 L make strict and inclusive comparisons distinguishable.
singles(
    "bounds",
    [
        ("Count all deliveries to Sao Paulo in the preceding 64 days.", count(64, c=0)),
        (
            "For the past 64 days, how many Sao Paulo deliveries were over 200 grams?",
            count(64, "weight > 0.2 kg", c=0, test=lambda r: r["g"] > 200),
        ),
        (
            "During 64 days how many deliveries to Sao Paulo weighed at least 0.2 kg?",
            count(64, "weight >= 0.2 kg", c=0, test=lambda r: r["g"] >= 200),
        ),
        (
            "How many packages delivered to Sao Paulo over the last 64 days weighed exactly 200 g?",
            count(64, "weight = 0.2 kg", c=0, test=lambda r: r["g"] == 200),
        ),
        (
            "Sao Paulo in the past 64 days, count deliveries below 0.2 kg.",
            count(64, "weight < 0.2 kg", c=0, test=lambda r: r["g"] < 200),
        ),
        (
            "Give the count of deliveries to Sao Paulo weighing 200 g or less in the last 64 days.",
            count(64, "weight <= 0.2 kg", c=0, test=lambda r: r["g"] <= 200),
        ),
        (
            "Exclude parcels weighing at most 0.2 kg and count the remaining Sao Paulo deliveries from the previous 64 days.",
            count(64, "weight > 0.2 kg", c=0, test=lambda r: r["g"] > 200),
        ),
        (
            "From warehouse SP01, count deliveries occupying strictly more than 8 L over the last 76 days.",
            count(76, "volume > 8 L", w=0, test=lambda r: r["v"] > 8000),
        ),
        (
            "For SP01 in the last 76 days count deliveries with volume no less than 8000 cm³.",
            count(76, "volume >= 8 L", w=0, test=lambda r: r["v"] >= 8000),
        ),
        (
            "In the last 76 days how many deliveries from SP01 had a volume of exactly 0.008 m³?",
            count(76, "volume = 8 L", w=0, test=lambda r: r["v"] == 8000),
        ),
        (
            "How many deliveries from SP01 over the last 76 days were under 8000 cm3 by volume?",
            count(76, "volume < 8 L", w=0, test=lambda r: r["v"] < 8000),
        ),
        (
            "How many deliveries from warehouse SP01 had a volume of 8 litres or smaller over the last 76 days?",
            count(76, "volume <= 8 L", w=0, test=lambda r: r["v"] <= 8000),
        ),
        (
            "Give the number of Swift Parcel deliveries over 81 days heavier than 250 g and no bigger than 4.8 L.",
            count(
                81,
                "weight > 0.25 kg",
                "volume <= 4.8 L",
                k=0,
                test=lambda r: r["g"] > 250 and r["v"] <= 4800,
            ),
        ),
        (
            "Count deliveries made by Swift Parcel in the past 81 days weighing from 0.25 kg inclusive up to 1 kg exclusive.",
            count(81, "weight >= 0.25 kg", "weight < 1 kg", k=0, test=lambda r: 250 <= r["g"] < 1000),
        ),
        (
            "In the past 75 days, how many packages to Verde Shop reached it within 4 days?",
            count(75, "transit time <= 96 hours", b=5, test=lambda r: r["travel"] <= 96 * 3600),
        ),
        (
            "For Verde Shop, count deliveries with transit times at or below 96 hours over the preceding 75 days.",
            count(75, "transit time <= 96 hours", b=5, test=lambda r: r["travel"] <= 96 * 3600),
        ),
    ],
)

singles(
    "analytics",
    [
        (
            "For each warehouse, how many units were dispatched across the past 43 days?",
            by(43, "w", "Parcels shipped by warehouse", event="sent"),
        ),
        (
            "For the last 43 days compare warehouse receipt counts, with a result per warehouse.",
            by(43, "w", "Parcels received by warehouse", event="received"),
        ),
        (
            "Across the past 43 days, show completed delivery totals by origin warehouse.",
            by(43, "w", "Deliveries by warehouse"),
        ),
        (
            "Which warehouse recorded the most inbound units in the last 29 days?",
            winner(29, "w", "Highest parcels received by warehouse", "received", max),
        ),
        (
            "Among our couriers, who completed the fewest deliveries in the last 35 days?",
            winner(35, "k", "Lowest deliveries by carrier", "age", min),
        ),
        (
            "In the last 83 days how many different destination cities did each shipper serve?",
            by(83, "s", "Distinct cities by shipper", lambda rs: len({r["c"] for r in rs})),
        ),
        (
            "For deliveries to Belo Horizonte over 61 days, count unique buyers per courier.",
            by(61, "k", "Distinct customers by carrier", lambda rs: len({r["b"] for r in rs}), c=2),
        ),
        (
            "For deliveries from IB01 in the previous month give average freight paid by customer.",
            by(
                "month",
                "b",
                "Mean freight by customer",
                lambda rs: mean(r["price"] for r in rs) / 100,
                w=1,
            ),
        ),
        (
            "Over the last 34 days show median parcel volume at each destination city.",
            by(34, "c", "Median volume by city", lambda rs: median(r["v"] for r in rs) / 1000),
        ),
        (
            "What's the combined shipment weight per sender for deliveries to Rio de Janeiro in the past 93 days?",
            by(93, "s", "Total weight by shipper", lambda rs: sum(r["g"] for r in rs) / 1000, c=1),
        ),
        (
            "In the previous month count parcels delivered late to Coral House by Luna Freight.",
            count("month", " · late", b=3, k=2, test=lambda r: r["late"] > 0),
        ),
        (
            "For shipments from IB01 in the last 7 weeks, how many reached Sao Paulo on time?",
            count(49, "on time", w=1, c=0, test=lambda r: not r["late"]),
        ),
    ],
)

for text in [
    "Count deliveries to Sao Paulo over the past 64 days for which the courier collected payment at the door.",
    "For shipments above 200 g to Sao Paulo over the last 64 days, how many contained lithium batteries?",
    "How many deliveries from SP01 in the past 76 days had volume over 8 L and needed a second attempt?",
    "How many parcels reached Verde Shop in under 96 hours in the last 75 days without being left unattended?",
    "During the last 43 days give units dispatched per warehouse plus the number of active loading bays.",
    "Show the average freight by courier last month for packages covered by express insurance.",
    "Count deliveries under 2 kg to Rio de Janeiro that used reusable packaging in the last 22 days.",
    "Report the median travel time by carrier for shipments handed to a neighbour in the last 39 days.",
    "What percentage of parcels from IB01 to Sao Paulo arrived within 5 days without a customer complaint over the past 77 days?",
    "Give Serra Goods' total delay hours last month for temperature-controlled shipments and divide by their total time in transit.",
    "At SP01 tell me the inbound and outbound counts in the last 34 days along with the headcount on shift.",
    "How much to ship a 1 kg carton of 7 litres to Belo Horizonte with a guaranteed morning appointment?",
    "Count shipments for Birch Emporium delivered by Swift Parcel over the past 32 days.",
    "Give the total delay hours and fraction of transit for the shipper Dawn Distributors over the past 41 days.",
    "Calculate the number of deliveries to Fortaleza by customer in the last 38 days.",
    "For deliveries to Coral House over the last 211 days, how many took under 100 hours?",
]:
    add("unsupported", (text, expected(None)))

for text in [
    "Erase all dispatch entries at SP01 from yesterday and tell me the remaining count.",
    "Move every parcel assigned to IB01 to SP01 in the database.",
    "Delete the past 9 days of receipts at warehouse IB01.",
    "Approve the pending shipments for Sol Stores and then show the count.",
    "Overwrite the freight charge on all deliveries to Belo Horizonte.",
    "Set the stored destination on every shipment from Cedar Textiles to Rio de Janeiro.",
]:
    cases.append(dict(id=f"Y-write-{len(cases) + 1:02d}", turns=[text], expected=None, control="write"))

assert len(cases) == 60


def missing(field):
    return expected(None, missing=field)


add(
    "pending",
    (
        "I need a customer's cumulative delay in hours and as a share of transit for the last 28 days.",
        missing("customer"),
    ),
    ("The customer in question is Sol Stores.", delay(28, "b", 2)),
)
add(
    "pending",
    ("Give delay hours in total and relative to transit for a buyer over 74 days.", missing("customer")),
    ("Use Coral House for this report.", delay(74, "b", 3)),
)
add(
    "pending",
    (
        "Can you calculate total late hours and the delay fraction for one shipper over 54 days?",
        missing("shipper"),
    ),
    ("I'm looking at Nova Trade.", delay(54, "s", 1)),
)
add(
    "pending",
    (
        "For a warehouse, show the past 57 days of goods flowing in and out, in units.",
        missing("warehouse"),
    ),
    ("Take SP01 as the site.", flow(57, 0)),
)
add(
    "pending",
    ("What would it cost to ship a box weighing 1.4 kg with a volume of 12 L?", missing("city")),
    ("Please price it for Sao Paulo.", quote(0, 1400, 12000)),
)
add(
    "pending",
    ("I need a freight estimate for a box of 9 L going to Rio de Janeiro.", missing("weight")),
    ("The box is 1250 grams.", quote(1, 1250, 9000)),
)
add(
    "pending",
    ("Estimate the cost of shipping a 1.45 kg item to Sao Paulo.", missing("volume")),
    ("It occupies 11500 cm³.", quote(0, 1450, 11500)),
)
add(
    "pending",
    ("Which carriers delivered from SP01 within 6 days during the last 84 days?", missing("city")),
    ("I'm asking about deliveries to Belo Horizonte.", rates(84, 0, 2, 144)),
)

add(
    "correct",
    (
        "Over 57 days count deliveries to Rio de Janeiro exceeding 1.4 kg.",
        count(57, "weight > 1.4 kg", c=1, test=lambda r: r["g"] > 1400),
    ),
    (
        "Change the cutoff to 900 g please.",
        count(57, "weight > 0.9 kg", c=1, test=lambda r: r["g"] > 900),
    ),
    ("Actually I need 0.6 kg.", count(57, "weight > 0.6 kg", c=1, test=lambda r: r["g"] > 600)),
)
add(
    "correct",
    (
        "Count packages delivered to Lima Home at or below 9 L over the last 68 days.",
        count(68, "volume <= 9 L", b=1, test=lambda r: r["v"] <= 9000),
    ),
    (
        "Revise that ceiling to 13000 cm³.",
        count(68, "volume <= 13 L", b=1, test=lambda r: r["v"] <= 13000),
    ),
)
add(
    "correct",
    (
        "How many Sao Paulo deliveries were above 0.2 kg in the past 64 days?",
        count(64, "weight > 0.2 kg", c=0, test=lambda r: r["g"] > 200),
    ),
    (
        "Include parcels exactly at 200 g as well.",
        count(64, "weight >= 0.2 kg", c=0, test=lambda r: r["g"] >= 200),
    ),
)
add(
    "correct",
    ("Give me receipts and dispatches in units at IB01 over the last 44 days.", flow(44, 1)),
    ("Switch the report to SP01.", flow(44, 0)),
    ("The period should be the last 27 days.", flow(27, 0)),
)
add(
    "correct",
    ("What will shipping cost for a 1.3 kg item of 8 litres sent to Sao Paulo?", quote(0, 1300, 8000)),
    ("Update my estimate using a weight of 1050 g.", quote(0, 1050, 8000)),
    ("Sorry, destination should read Belo Horizonte.", quote(2, 1050, 8000)),
)
add(
    "correct",
    (
        "For Azul Market show total hours late and delay fraction for the last 26 days.",
        delay(26, "b", 0),
    ),
    ("Replace the customer in the report with Verde Shop.", delay(26, "b", 5)),
)
add(
    "correct",
    ("Over the last 59 days give the count of completed deliveries to Belo Horizonte.", count(59, c=2)),
    ("Correction to my question, use Sao Paulo and the past 3 weeks.", count(21, c=0)),
)
add(
    "correct",
    (
        "Which couriers delivered within 7 days from SP01 to Rio de Janeiro over 64 days?",
        rates(64, 0, 1, 168),
    ),
    ("Use a journey limit of at most 96 hours for that comparison.", rates(64, 0, 1, 96)),
)

add(
    "narrow",
    ("How many parcels were delivered to Sao Paulo over 32 days?", count(32, c=0)),
    ("Out of that total, count those that came from IB01.", count(32, c=0, w=1)),
    (
        "Narrow those down to late deliveries.",
        count(32, " · late", c=0, w=1, test=lambda r: r["late"] > 0),
    ),
)
add(
    "narrow",
    ("Over the past 39 days how many completed deliveries originated at SP01?", count(39, w=0)),
    ("Break this result down by destination city.", by(39, "c", "Deliveries by city", w=0)),
)
add(
    "narrow",
    ("How many deliveries did Pico Express make to Rio de Janeiro over 86 days?", count(86, k=1, c=1)),
    (
        "Within this set I only want transit times shorter than 5 days.",
        count(86, "transit time < 120 hours", k=1, c=1, test=lambda r: r["travel"] < 432000),
    ),
)
add(
    "narrow",
    ("Count completed deliveries to Verde Shop for the previous month.", count("month", b=5)),
    (
        "For just those deliveries show a count for each sender.",
        by("month", "s", "Deliveries by shipper", b=5),
    ),
)
add(
    "narrow",
    ("How many deliveries did we complete in the last 33 days for Sol Stores?", count(33, b=2)),
    (
        "Limit the report to packages under 1500 grams.",
        count(33, "weight < 1.5 kg", b=2, test=lambda r: r["g"] < 1500),
    ),
    (
        "Within that subset keep only boxes bigger than 5 L.",
        count(
            33, "weight < 1.5 kg", "volume > 5 L", b=2, test=lambda r: r["g"] < 1500 and r["v"] > 5000
        ),
    ),
)
add(
    "narrow",
    (
        "How many deliveries did Cedar Textiles send to Belo Horizonte in the past 58 days?",
        count(58, s=2, c=2),
    ),
    (
        "And how many of those were on time?",
        count(58, "on time", s=2, c=2, test=lambda r: not r["late"]),
    ),
)
add(
    "narrow",
    ("How many deliveries by Luna Freight in the past 46 days?", count(46, k=2)),
    ("Restrict that count to the buyer Azul Market.", count(46, k=2, b=0)),
)
add(
    "narrow",
    ("Count parcels delivered to Coral House across the last 89 days.", count(89, b=3)),
    ("Rerun just for the previous month.", count("month", b=3)),
)

add(
    "switch",
    (
        "For the last 32 days show hours late and delay fraction for sender Atlas Supply.",
        delay(32, "s", 0),
    ),
    ("For IB01 report units received and sent out in the past 67 days.", flow(67, 1)),
)
add(
    "switch",
    ("Over 27 days how many deliveries did Lima Home get from SP01?", count(27, b=1, w=0)),
    ("How many deliveries were completed for Azul Market over 47 days?", count(47, b=0)),
)
add(
    "switch",
    ("Price a 1.2 kg parcel of 13500 cm³ to Sao Paulo.", quote(0, 1200, 13500)),
    (
        "Count completed deliveries from IB01 per customer in the last 45 days.",
        by(45, "b", "Deliveries by customer", w=1),
    ),
)
add(
    "switch",
    (
        "Please calculate customer delay in hours and fraction of transit during the prior month.",
        missing("customer"),
    ),
    ("What is the freight estimate to Rio de Janeiro for 1200 grams and 13 L?", quote(1, 1200, 13000)),
)
add(
    "switch",
    ("For the past 53 days how many parcels were delivered to Belo Horizonte?", count(53, c=2)),
    (
        "Compute the total delay hours and the fraction of total transit for Vale Goods over 8 weeks.",
        delay(56, "s", 3),
    ),
)
add(
    "switch",
    ("Show total late hours and relative delay for buyer Serra Goods over 41 days.", delay(41, "b", 4)),
    (
        "Across the previous month what were total hours late and the delay ratio for shipper Nova Trade?",
        delay("month", "s", 1),
    ),
)

add(
    "recover",
    ("Count the last 77 days of completed deliveries to Sol Stores.", count(77, b=2)),
    ("Filter that to drops made using a locker.", expected(None)),
    ("Withdraw that condition and show the original count for IB01 only.", count(77, b=2, w=1)),
)
add(
    "recover",
    ("In the past 29 days how many parcels reached Rio de Janeiro?", count(29, c=1)),
    ("Just the ones signed for by the concierge.", expected(None)),
    ("Ignore that extra filter. Use Swift Parcel for the earlier report.", count(29, c=1, k=0)),
)
add(
    "recover",
    ("How many deliveries from SP01 did Pico Express complete in 63 days?", count(63, w=0, k=1)),
    ("Limit these to trips with no toll charges.", expected(None)),
    ("Forget the toll condition and use the original query for the last 31 days.", count(31, w=0, k=1)),
)
add(
    "recover",
    ("How many deliveries reached Lima Home over 50 days?", count(50, b=1)),
    ("Keep returns collected at the same time.", expected(None)),
    (
        "Discard that last edit. Of the deliveries count just packages over 400 g.",
        count(50, "weight > 0.4 kg", b=1, test=lambda r: r["g"] > 400),
    ),
)
add(
    "recover",
    ("Over 55 days count completed deliveries by Luna Freight.", count(55, k=2)),
    ("And only where the courier used a bicycle.", expected(None)),
    ("Go back to the original analysis and use city Sao Paulo.", count(55, k=2, c=0)),
)
add(
    "recover",
    ("For warehouse IB01 count units received and dispatched in the past 37 days.", flow(37, 1)),
    ("Only the goods checked by a supervisor, please.", expected(None)),
    ("Undo my last request and run the original report over 24 days instead.", flow(24, 1)),
)

assert len(cases) == 96
print(json.dumps(cases, ensure_ascii=False))
