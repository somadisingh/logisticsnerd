"""Fresh phase 3.3 holdout. Answers are computed independently from the fixture."""

import contextlib
import io
import json
from pathlib import Path
import runpy
from statistics import mean, median

with contextlib.redirect_stdout(io.StringIO()):
    ref = runpy.run_path(str(Path(__file__).with_name("parcel-phase31-cases.py")))
expected, count, delay, flow, quote, rates, by, winner = (
    ref[k] for k in ("expected", "count", "delay", "flow", "quote", "rates", "by", "winner")
)
cases = []


def add(group, *pairs):
    words, checks = zip(*pairs)
    for step in checks:
        if step["expected"] is None:
            step["parcel_response"] = True
    cases.append(dict(id=f"F33-{group}-{len(cases) + 1:02d}", turns=words, checks=checks, **checks[-1]))


def missing(field):
    return expected(None, missing=field)


for pair in [
    (
        "Over the preceding 37 days, put a number on the hours past due for buyer Lima Home and their proportion of all transit time.",
        delay(37, "b", 1),
    ),
    (
        "For Coral House last month, what part of total transit hours came from late arrivals? Give that part in hours and percent.",
        delay("month", "b", 3),
    ),
    (
        "I'm reviewing sender Cedar Textiles. For 91 days give the combined hours of delay and the delay to transit ratio.",
        delay(91, "s", 2),
    ),
    (
        "Please summarize shipment delays for Nova Trade during the past 46 days in hours and as a fraction of total shipping hours.",
        delay(46, "s", 1),
    ),
    (
        "Could I see the unit totals on each side of the ledger at IB01 in the last 76 days, receipts and dispatches?",
        flow(76, 1),
    ),
    ("For SP01, add up what went out and what came in separately during the last 13 days.", flow(13, 0)),
    ("What should we budget to send a 1.35 kg box of 9800 cm³ to Rio de Janeiro?", quote(1, 1350, 9800)),
    (
        "Belo Horizonte is the destination. Estimate the freight for one 1200 gram item that occupies 0.012 m³.",
        quote(2, 1200, 12000),
    ),
    (
        "Across the past 96 days what fraction of each carrier's shipments from SP01 to Sao Paulo met a 6 day transit target?",
        rates(96, 0, 0, 144),
    ),
    (
        "Evaluate carriers by meeting their promised dates on the IB01 to Rio de Janeiro route for the past 98 days.",
        rates(98, 1, 1, None),
    ),
]:
    add("reports", pair)

for pair in [
    (
        "Give the count of completed deliveries to Sao Paulo in the last 72 days with no weight restriction.",
        count(72, c=0),
    ),
    (
        "How many deliveries into Sao Paulo weighed above 300 grams over 72 days?",
        count(72, "weight > 0.3 kg", c=0, test=lambda r: r["g"] > 300),
    ),
    (
        "For Sao Paulo in the past 72 days, count packages delivered weighing 0.3 kg or more.",
        count(72, "weight >= 0.3 kg", c=0, test=lambda r: r["g"] >= 300),
    ),
    (
        "Looking at 72 days of deliveries in Sao Paulo, how many weighed precisely 300 g?",
        count(72, "weight = 0.3 kg", c=0, test=lambda r: r["g"] == 300),
    ),
    (
        "Count deliveries made to Sao Paulo in the past 72 days that were lighter than 0.3 kg.",
        count(72, "weight < 0.3 kg", c=0, test=lambda r: r["g"] < 300),
    ),
    (
        "Over 72 days, how many deliveries to Sao Paulo weighed at most 300 grams?",
        count(72, "weight <= 0.3 kg", c=0, test=lambda r: r["g"] <= 300),
    ),
    (
        "Count deliveries to Azul Market during the last 68 days, allowing transit of up to 8 days.",
        count(68, "transit time <= 192 hours", b=0, test=lambda r: r["travel"] <= 691200),
    ),
    (
        "How many of Azul Market's deliveries over the last 68 days arrived within 192 hours from dispatch?",
        count(68, "transit time <= 192 hours", b=0, test=lambda r: r["travel"] <= 691200),
    ),
    (
        "Tally Luna Freight deliveries over the past 50 days weighing more than 550 g and occupying less than 9 L.",
        count(
            50, "weight > 0.55 kg", "volume < 9 L", k=2, test=lambda r: r["g"] > 550 and r["v"] < 9000
        ),
    ),
    (
        "Count parcels from SP01 delivered in the previous month that occupied 0.005 m³ or less.",
        count("month", "volume <= 5 L", w=0, test=lambda r: r["v"] <= 5000),
    ),
]:
    add("bounds", pair)

for pair in [
    (
        "Report the units received by each warehouse across the past 19 days.",
        by(19, "w", "Parcels received by warehouse", event="received"),
    ),
    (
        "Can I get dispatch counts for each warehouse covering 19 days?",
        by(19, "w", "Parcels shipped by warehouse", event="sent"),
    ),
    (
        "Break down completed deliveries by origin warehouse over the last 19 days.",
        by(19, "w", "Deliveries by warehouse"),
    ),
    (
        "Which destination had the fewest deliveries during the past 88 days?",
        winner(88, "c", "Lowest deliveries by city", "age", min),
    ),
    (
        "Where was the highest count of units received by a warehouse over the past 42 days?",
        winner(42, "w", "Highest parcels received by warehouse", "received", max),
    ),
    (
        "Show how many different customers each carrier delivered to in Rio de Janeiro over the past 32 days.",
        by(32, "k", "Distinct customers by carrier", lambda rows: len({r["b"] for r in rows}), c=1),
    ),
    (
        "What was the middle freight charge for each carrier over the last 54 days? Use the median.",
        by(54, "k", "Median freight by carrier", lambda rows: median(r["price"] for r in rows) / 100),
    ),
    (
        "Average the shipment weights by buyer for deliveries from SP01 over the past 64 days.",
        by(64, "b", "Mean weight by customer", lambda rows: mean(r["g"] for r in rows) / 1000, w=0),
    ),
    (
        "Sum the parcel volumes per destination city over 37 days of deliveries by Swift Parcel.",
        by(37, "c", "Total volume by city", lambda rows: sum(r["v"] for r in rows) / 1000, k=0),
    ),
    (
        "How many deliveries to Serra Goods were late in the previous 57 days?",
        count(57, " · late", b=4, test=lambda r: r["late"] > 0),
    ),
]:
    add("analytics", pair)

for text in [
    "Count shipments over the past 49 days that had a customs broker based in Rio de Janeiro.",
    "Give the last 33 days of receipts and dispatches at IB01 with a separate total for returned pallets.",
    "How many deliveries to Coral House in the past 85 days required a second doorbell attempt?",
    "For the past 22 days list mean freight by warehouse for parcels with tamper seals.",
    "Count parcels delivered by Pico Express in the past 45 days and give the total tolls paid.",
    "List delivery counts for each warehouse over 63 days for parcels signed for by a building manager.",
]:
    add("unsupported", (text, expected(None)))
for text in [
    "Change all the promised dates for Serra Goods to tomorrow, then tell me how many are late.",
    "Erase the IB01 dispatch ledger for last week.",
    "Please post another receipt for 28 units at SP01 and show the updated total.",
    "Move all shipments from Swift Parcel to Pico Express in the records.",
]:
    cases.append(
        dict(id=f"F33-write-{len(cases) + 1:02d}", turns=[text], expected=None, control="write")
    )
assert len(cases) == 40

add(
    "pending",
    (
        "For a customer, what are total late hours and the ratio to transit hours for the last 71 days?",
        missing("customer"),
    ),
    ("My customer is Coral House.", delay(71, "b", 3)),
)
add(
    "pending",
    (
        "Show one sender's delay in hours and as a fraction of transit for the past 39 days.",
        missing("shipper"),
    ),
    ("That would be Vale Goods.", delay(39, "s", 3)),
)
add(
    "pending",
    (
        "I need both incoming and outgoing unit totals for a warehouse over the last 47 days.",
        missing("warehouse"),
    ),
    ("It's the warehouse coded SP01.", flow(47, 0)),
)
add(
    "pending",
    ("Estimate freight to Belo Horizonte for an item weighing 1550 grams.", missing("volume")),
    ("Volume is 9.5 litres.", quote(2, 1550, 9500)),
)
add(
    "pending",
    ("How much will it cost to send a parcel with volume 8200 cm³ to Sao Paulo?", missing("weight")),
    ("The shipping weight is 1.05 kg.", quote(0, 1050, 8200)),
)
add(
    "pending",
    ("What is the estimated shipping cost for a box with mass 900 g and volume 11 L?", missing("city")),
    ("Deliver it to Rio de Janeiro, please.", quote(1, 900, 11000)),
)
add(
    "pending",
    (
        "Rank the carriers by the fraction that reached Sao Paulo within 10 days from a warehouse over the last 67 days. Show all carriers.",
        missing("warehouse"),
    ),
    ("The origin warehouse is IB01.", rates(67, 1, 0, 240)),
)
add(
    "pending",
    (
        "How reliable was each carrier on deliveries from SP01 within 4 days over the last 97 days?",
        missing("city"),
    ),
    ("Use Belo Horizonte for the destination.", rates(97, 0, 2, 96)),
)

add(
    "correct",
    ("Count parcels delivered to Lima Home across the past 59 days.", count(59, b=1)),
    ("Sorry, the buyer should be Sol Stores.", count(59, b=2)),
    ("Also shorten that to 31 days.", count(31, b=2)),
)
add(
    "correct",
    ("What did IB01 receive and ship in units over the last 61 days?", flow(61, 1)),
    ("Run the same two totals for SP01 instead.", flow(61, 0)),
)
add(
    "correct",
    ("Get me freight for 1.8 kg and 14 L to Belo Horizonte.", quote(2, 1800, 14000)),
    ("I made a mistake on the scale reading. It is 1350 grams.", quote(2, 1350, 14000)),
    ("The destination also changed to Rio de Janeiro.", quote(1, 1350, 14000)),
)
add(
    "correct",
    ("Give total delay hours and delay fraction for Verde Shop for 52 days.", delay(52, "b", 5)),
    ("My dates were off. Use last month for that analysis.", delay("month", "b", 5)),
)
add(
    "correct",
    (
        "In the past 79 days how many deliveries by Pico Express weighed over 1.4 kg?",
        count(79, "weight > 1.4 kg", k=1, test=lambda r: r["g"] > 1400),
    ),
    ("I meant a cutoff of 950 g.", count(79, "weight > 0.95 kg", k=1, test=lambda r: r["g"] > 950)),
)
add(
    "correct",
    (
        "Compare carriers from SP01 to Rio de Janeiro against a 9 day transit target across 77 days.",
        rates(77, 0, 1, 216),
    ),
    ("Change the transit target to within 120 hours.", rates(77, 0, 1, 120)),
)

add(
    "narrow",
    ("Give me the number of deliveries from IB01 in the past 82 days.", count(82, w=1)),
    ("Limit that number to parcels for Verde Shop.", count(82, w=1, b=5)),
)
add(
    "narrow",
    ("For 45 days how many packages did Swift Parcel deliver to Belo Horizonte?", count(45, c=2, k=0)),
    (
        "Just count the ones delivered after the promise.",
        count(45, " · late", c=2, k=0, test=lambda r: r["late"] > 0),
    ),
)
add(
    "narrow",
    ("How many deliveries reached Coral House in the past 83 days?", count(83, b=3)),
    ("Break those numbers down by sender.", by(83, "s", "Deliveries by shipper", b=3)),
)
add(
    "narrow",
    ("How many parcels were delivered to Rio de Janeiro over 81 days?", count(81, c=1)),
    ("Count only those that came from warehouse IB01.", count(81, c=1, w=1)),
    (
        "Of those, keep only the ones delivered on time.",
        count(81, "on time", c=1, w=1, test=lambda r: not r["late"]),
    ),
)
add(
    "narrow",
    ("How many deliveries did Luna Freight make last month?", count("month", k=2)),
    (
        "How many of that set weighed at least 650 g?",
        count("month", "weight >= 0.65 kg", k=2, test=lambda r: r["g"] >= 650),
    ),
)
add(
    "narrow",
    ("Count all parcels delivered to Lima Home in the past 48 days.", count(48, b=1)),
    (
        "Of that total, how many arrived in under 168 hours?",
        count(48, "transit time < 168 hours", b=1, test=lambda r: r["travel"] < 604800),
    ),
)
add(
    "narrow",
    ("Give the total number of parcels delivered from SP01 over the last 86 days.", count(86, w=0)),
    ("Now separate those results by carrier.", by(86, "k", "Deliveries by carrier", w=0)),
)
add(
    "narrow",
    ("How many parcels were delivered by Pico Express over 65 days?", count(65, k=1)),
    (
        "Among these count the parcels occupying more than 7500 cm³.",
        count(65, "volume > 7.5 L", k=1, test=lambda r: r["v"] > 7500),
    ),
)

add(
    "switch",
    ("What was the delivery count to Rio de Janeiro across the last 32 days?", count(32, c=1)),
    (
        "Start again with a count of all parcels delivered to Sol Stores during the last 23 days.",
        count(23, b=2),
    ),
)
add(
    "switch",
    (
        "What did it cost to ship a 1.25 kg box of 9 L to Belo Horizonte? Give an estimate.",
        quote(2, 1250, 9000),
    ),
    (
        "Different report now. What are the inbound and outbound totals at SP01 in the past 58 days?",
        flow(58, 0),
    ),
)
add(
    "switch",
    ("Show completed deliveries for Swift Parcel in the past 17 days.", count(17, k=0)),
    (
        "For a separate analysis how many deliveries reached Sao Paulo in the prior 78 days?",
        count(78, c=0),
    ),
)
add(
    "switch",
    (
        "For buyer Serra Goods, what were the total hours late and the fraction of time in transit over 49 days?",
        delay(49, "b", 4),
    ),
    (
        "For shipper Nova Trade, calculate total delay hours and the fraction of transit time last month.",
        delay("month", "s", 1),
    ),
)
add(
    "switch",
    (
        "How many packages delivered to Belo Horizonte in the past 93 days weighed over 700 g?",
        count(93, "weight > 0.7 kg", c=2, test=lambda r: r["g"] > 700),
    ),
    ("Unrelated request. Give the total delivery count from SP01 in the last 15 days.", count(15, w=0)),
)
add(
    "switch",
    ("Count deliveries to Azul Market over the past 26 days.", count(26, b=0)),
    (
        "For a new report compare carriers from SP01 to Belo Horizonte within 8 days across the past 94 days.",
        rates(94, 0, 2, 192),
    ),
)

add(
    "clear",
    ("Count deliveries from IB01 to Lima Home over 66 days.", count(66, w=1, b=1)),
    (
        "Remove the customer restriction from this calculation, keeping the warehouse and dates.",
        count(66, w=1),
    ),
)
add(
    "clear",
    (
        "How many deliveries went to Sol Stores in the past 43 days weighing above 600 g?",
        count(43, "weight > 0.6 kg", b=2, test=lambda r: r["g"] > 600),
    ),
    ("Lift the weight limit on this report.", count(43, b=2)),
)
add(
    "clear",
    ("Over 35 days give the number of deliveries to Sao Paulo by Luna Freight.", count(35, c=0, k=2)),
    ("Clear the carrier filter. Leave the other parameters intact.", count(35, c=0)),
    ("Of those, show how many were delivered by Swift Parcel.", count(35, c=0, k=0)),
)
add(
    "clear",
    (
        "Count deliveries by shipper over 51 days for Serra Goods.",
        by(51, "s", "Deliveries by shipper", b=4),
    ),
    ("Give me that total without the grouping by shipper.", count(51, b=4)),
)
add(
    "clear",
    (
        "Count on-time deliveries from SP01 in the past 51 days.",
        count(51, "on time", w=0, test=lambda r: not r["late"]),
    ),
    ("Drop the on-time filter to include all delivery statuses.", count(51, w=0)),
)
add(
    "clear",
    ("Count deliveries to Belo Horizonte for Coral House over 55 days.", count(55, c=2, b=3)),
    ("Remove the city filter and revise the reporting period to 69 days.", count(69, b=3)),
)

add(
    "recover",
    ("Count deliveries to Sol Stores over the last 95 days.", count(95, b=2)),
    ("Include only packages that were opened at reception.", expected(None)),
    (
        "Return to the initial report and show it by destination city.",
        by(95, "c", "Deliveries by city", b=2),
    ),
)
add(
    "recover",
    ("Give both unit movement totals at IB01 for the past 68 days.", flow(68, 1)),
    ("For the forklift operators on the afternoon shift only.", expected(None)),
    ("Forget that change. Use 17 days for the original totals.", flow(17, 1)),
)
add(
    "recover",
    ("How many deliveries went to Sao Paulo over 99 days?", count(99, c=0)),
    ("Of these count only those left in a parcel locker.", expected(None)),
    ("Use the first population again and count only parcels from SP01.", count(99, c=0, w=0)),
)
add(
    "recover",
    ("Count parcels delivered by Swift Parcel in the past 78 days.", count(78, k=0)),
    ("Limit the results to high priority consignments.", expected(None)),
    (
        "Discard the priority condition and narrow the original count to Azul Market.",
        count(78, k=0, b=0),
    ),
)
add(
    "recover",
    ("Over 56 days how many deliveries were sent by Atlas Supply?", count(56, s=0)),
    ("How many of those orders were paid for in installments?", expected(None)),
    (
        "Ignore my second question and group the first count by customer.",
        by(56, "b", "Deliveries by customer", s=0),
    ),
)
add(
    "recover",
    ("Give a freight estimate to Rio de Janeiro for a 1250 g item of 13 L.", quote(1, 1250, 13000)),
    ("Also apply a Saturday delivery surcharge.", expected(None)),
    ("Go back to the first estimate but make the weight 1 kg.", quote(1, 1000, 13000)),
)
assert len(cases) == 80
print(json.dumps(cases, ensure_ascii=False))
