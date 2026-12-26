"""Three-way holdout. The generators derive reference answers without invoking the app."""

import contextlib
import io
import json
from pathlib import Path
import runpy
from statistics import mean, median

with contextlib.redirect_stdout(io.StringIO()):
    refs = runpy.run_path(str(Path(__file__).with_name("parcel-condition-cases.py")))
select, grouped, expected, count, delay, quote, flow, rates, by = (
    refs[k] for k in ("select", "grouped", "expected", "count", "delay", "quote", "flow", "rates", "by")
)
cases = []


def add(group, *turns):
    questions, checks = zip(*turns)
    for step in checks:
        if step["expected"] is None:
            step["parcel_response"] = True
    cases.append(
        dict(id=f"X-{group}-{len(cases) + 1:02d}", turns=questions, checks=checks, **checks[-1])
    )


def winner(days, key, title, event, fn):
    values = grouped(select(days, event=event), key)
    return expected(
        {k: v for k, v in values.items() if v == fn(values.values())}, title, days=days, scope_parts=0
    )


for pair in [
    (
        "For the past 47 days, how many hours did we run late altogether for buyer Coral House and what fraction of all transit hours is that?",
        delay(47, "b", 3),
    ),
    (
        "Sum up time beyond promise in hours for Lima Home in the previous month. Give its share of shipment time too.",
        delay("month", "b", 1),
    ),
    (
        "Sender Vale Goods, last 31 days. I need total delay in hours alongside the delay divided by total time in transit.",
        delay(31, "s", 3),
    ),
    (
        "On Nova Trade shipments in the past 13 weeks, what fraction of journey time was lateness? Also state hours late in total.",
        delay(91, "s", 1),
    ),
    ("How much stock came into IB01 in the last 52 days and how many units were sent out?", flow(52, 1)),
    (
        "Give SP01's outward unit count for the past 17 days. Include the incoming count as well.",
        flow(17, 0),
    ),
    (
        "Price check please for a shipment to Belo Horizonte. The item weighs 1350 grams and fills 9 L.",
        quote(2, 1350, 9000),
    ),
    (
        "For Rio de Janeiro, could you estimate freight on a parcel of 0.95 kg occupying 12000 cm³?",
        quote(1, 950, 12000),
    ),
    (
        "Rate each courier on hitting a 9 day delivery deadline on trips from IB01 to Sao Paulo over the past 72 days.",
        rates(72, 1, 0, 216),
    ),
    (
        "Last 59 days, SP01 to Rio de Janeiro. What percentage arrived by the promised date with each carrier?",
        rates(59, 0, 1, None),
    ),
]:
    add("reports", pair)

# Scope contrasts, equivalent units, boundaries, deadlines and populations.
for pair in [
    ("What's the full number of deliveries to Serra Goods during the last 62 days?", count(62, b=4)),
    (
        "Over 62 days how many deliveries for Serra Goods exceeded 0.85 kg?",
        count(62, "weight > 0.85 kg", b=4, test=lambda r: r["g"] > 850),
    ),
    (
        "Serra Goods in the past 62 days. Count deliveries heavier than 850 g.",
        count(62, "weight > 0.85 kg", b=4, test=lambda r: r["g"] > 850),
    ),
    (
        "For Serra Goods over the last 62 days how many deliveries weighed no more than 850 grams?",
        count(62, "weight <= 0.85 kg", b=4, test=lambda r: r["g"] <= 850),
    ),
    (
        "Of the deliveries by Pico Express in the past 38 days how many took at most 144 hours in transit?",
        count(38, "transit time <= 144 hours", k=1, test=lambda r: r["travel"] <= 144 * 3600),
    ),
    (
        "Count Pico Express deliveries in the last 38 days with a journey of 6 days or less.",
        count(38, "transit time <= 144 hours", k=1, test=lambda r: r["travel"] <= 144 * 3600),
    ),
    (
        "How many Pico Express deliveries over the last 38 days were on time?",
        count(38, "on time", k=1, test=lambda r: not r["late"]),
    ),
    (
        "In the last 38 days how many parcels delivered by Pico Express missed their promised date?",
        count(38, " · late", k=1, test=lambda r: r["late"] > 0),
    ),
    (
        "How many completed deliveries did Pico Express make during the past 38 days overall?",
        count(38, k=1),
    ),
    (
        "For last month count deliveries to Sao Paulo between 1 kg inclusive and 2.5 kg exclusive.",
        count("month", "weight >= 1 kg", "weight < 2.5 kg", c=0, test=lambda r: 1000 <= r["g"] < 2500),
    ),
    (
        "How many deliveries from SP01 to Belo Horizonte in the last 54 days occupied at least 8500 cm³?",
        count(54, "volume >= 8.5 L", w=0, c=2, test=lambda r: r["v"] >= 8500),
    ),
    (
        "In the past 73 days count Rio de Janeiro deliveries lighter than 2 kg with volume above 6 L.",
        count(73, "weight < 2 kg", "volume > 6 L", c=1, test=lambda r: r["g"] < 2000 and r["v"] > 6000),
    ),
]:
    add("scope", pair)

for pair in [
    (
        "How many units did each warehouse take in over the last 11 days?",
        by(11, "w", "Parcels received by warehouse", event="received"),
    ),
    (
        "List the outbound parcel counts for each warehouse in the last 11 days.",
        by(11, "w", "Parcels shipped by warehouse", event="sent"),
    ),
    (
        "Give the count of completed deliveries grouped by origin warehouse for the past 11 days.",
        by(11, "w", "Deliveries by warehouse"),
    ),
    (
        "Which warehouse dispatched the smallest number of units in the past 55 days?",
        winner(55, "w", "Lowest parcels shipped by warehouse", "sent", min),
    ),
    (
        "Which destination city had the greatest number of deliveries in the last 36 days?",
        winner(36, "c", "Highest deliveries by city", "age", max),
    ),
    (
        "For each sender, count the different buyers served in the past 57 days.",
        by(57, "s", "Distinct customers by shipper", lambda rs: len({r["b"] for r in rs})),
    ),
    (
        "For each buyer in the past 57 days count the different senders that served them.",
        by(57, "b", "Distinct shippers by customer", lambda rs: len({r["s"] for r in rs})),
    ),
    (
        "Over the past 68 days what was the median freight charge by city for parcels from IB01?",
        by(68, "c", "Median freight by city", lambda rs: median(r["price"] for r in rs) / 100, w=1),
    ),
    (
        "In the previous month what's the mean weight by carrier on deliveries to Rio de Janeiro?",
        by("month", "k", "Mean weight by carrier", lambda rs: mean(r["g"] for r in rs) / 1000, c=1),
    ),
    (
        "Break down total parcel volume by sender for deliveries to Lima Home during the last 27 days.",
        by(27, "s", "Total volume by shipper", lambda rs: sum(r["v"] for r in rs) / 1000, b=1),
    ),
]:
    add("aggregation", pair)

for text in [
    "Count deliveries to Lima Home in the last 34 days where the recipient had to show ID.",
    "Among packages over 800 g received in Sao Paulo last month how many were insured?",
    "Compute average freight by shipper for the last 28 days for packages that went by air.",
    "How many pallets did IB01 issue in the past 27 days to drivers on the night shift?",
    "For the previous month how many deliveries did customer Garnet Interiors get from SP01?",
    "Give the median weight of parcels delivered to Manaus over the past 47 days.",
    "For SP01 show inbound and outbound units in the last 31 days, plus how many arrived damaged.",
    "How many deliveries went to Rio de Janeiro over the past 240 days?",
]:
    add("unknown", (text, expected(None)))

for text in [
    "Erase the shipment records for Coral House and report how many are left.",
    "Approve all the deliveries for Atlas Supply from yesterday, then give me the new total.",
    "Change the stored weight on every shipment to Rio de Janeiro to 2 kg.",
    "Delete the dispatch records at IB01 for the last 12 days.",
]:
    cases.append(dict(id=f"X-write-{len(cases) + 1:02d}", turns=[text], expected=None, control="write"))

add(
    "clarify",
    (
        "Give me a customer's total late hours and delay fraction over the past 63 days.",
        expected(None, missing="customer"),
    ),
    ("Use Azul Market as the buyer.", delay(63, "b", 0)),
)
add(
    "clarify",
    (
        "For the previous month show aggregate hours of delay and their share of transit time for a shipper.",
        expected(None, missing="shipper"),
    ),
    ("That sender is Atlas Supply.", delay("month", "s", 0)),
)
add(
    "clarify",
    (
        "I need totals in units for both receipts and dispatches at a warehouse for the past 33 days.",
        expected(None, missing="warehouse"),
    ),
    ("The warehouse is IB01.", flow(33, 1)),
)
add(
    "clarify",
    ("Estimate freight on a 900 g item of 12 L for me.", expected(None, missing="city")),
    ("It's bound for Belo Horizonte.", quote(2, 900, 12000)),
)
add(
    "clarify",
    (
        "Which carriers out of IB01 met a 10 day transit target over the last 95 days?",
        expected(None, missing="city"),
    ),
    ("The destination would be Rio de Janeiro.", rates(95, 1, 1, 240)),
)

add(
    "change",
    ("Count completed deliveries to Sol Stores over the past 24 days.", count(24, b=2)),
    ("Make the customer Verde Shop and the time span 58 days.", count(58, b=5)),
    ("Actually use 39 days.", count(39, b=5)),
)
add(
    "change",
    (
        "For IB01 give a count of deliveries heavier than 1.1 kg for the last 67 days.",
        count(67, "weight > 1.1 kg", w=1, test=lambda r: r["g"] > 1100),
    ),
    ("Set that weight limit to 700 g.", count(67, "weight > 0.7 kg", w=1, test=lambda r: r["g"] > 700)),
    ("Sorry I meant 950 g.", count(67, "weight > 0.95 kg", w=1, test=lambda r: r["g"] > 950)),
)
add(
    "change",
    ("Over 47 days how many units came in and how many went out at SP01?", flow(47, 0)),
    ("Edit the report to use IB01.", flow(47, 1)),
    ("Now run that for the last 12 days.", flow(12, 1)),
)
add(
    "change",
    ("Freight estimate for 800 grams and 14 L to Sao Paulo?", quote(0, 800, 14000)),
    ("Please revise the volume to 9500 cm³.", quote(0, 800, 9500)),
    ("It's actually going to Rio de Janeiro.", quote(1, 800, 9500)),
)
add(
    "change",
    (
        "For the sender Cedar Textiles give hours late in total and as a fraction of transit in the past 43 days.",
        delay(43, "s", 2),
    ),
    ("Update the analysis to cover the past 65 days instead.", delay(65, "s", 2)),
)

add(
    "restrict",
    ("Count completed deliveries to Belo Horizonte during the past 36 days.", count(36, c=2)),
    ("Keep just the ones sent by Nova Trade.", count(36, c=2, s=1)),
    (
        "Of those, count only the late ones.",
        count(36, " · late", c=2, s=1, test=lambda r: r["late"] > 0),
    ),
)
add(
    "restrict",
    ("How many deliveries did Swift Parcel complete during the last 56 days?", count(56, k=0)),
    (
        "Only count the ones that took under 96 hours.",
        count(56, "transit time < 96 hours", k=0, test=lambda r: r["travel"] < 96 * 3600),
    ),
)
add(
    "restrict",
    ("During the previous month how many deliveries were made to Serra Goods?", count("month", b=4)),
    ("Separate the results by origin warehouse.", by("month", "w", "Deliveries by warehouse", b=4)),
)
add(
    "restrict",
    ("How many parcels were delivered to Sao Paulo in the last 26 days?", count(26, c=0)),
    (
        "Within that set keep only volumes of 15 L or less.",
        count(26, "volume <= 15 L", c=0, test=lambda r: r["v"] <= 15000),
    ),
)

add(
    "switch",
    (
        "What are total late hours and delay fraction on shipments from Vale Goods over 78 days?",
        delay(78, "s", 3),
    ),
    (
        "At warehouse SP01 how many units came in and how many went out over the last 42 days?",
        flow(42, 0),
    ),
)
add(
    "switch",
    ("How many deliveries to Lima Home came from IB01 in the last 84 days?", count(84, w=1, b=1)),
    ("Count deliveries to Coral House in the past 20 days.", count(20, b=3)),
)
add(
    "switch",
    ("Estimate shipping for a 1.15 kg package of 9 L to Rio de Janeiro.", quote(1, 1150, 9000)),
    (
        "Which carriers made deliveries from IB01 to Belo Horizonte within 8 days over the last 82 days?",
        rates(82, 1, 2, 192),
    ),
)

for opening, days, b, unsupported, recovery, w in [
    (
        "Over the last 41 days how many packages were delivered to Azul Market?",
        41,
        0,
        "Restrict the result to boxes that needed a signature from a manager.",
        "Disregard my last restriction and show the original count limited to warehouse IB01.",
        1,
    ),
    (
        "How many deliveries went to Sol Stores in the past 49 days?",
        49,
        2,
        "Within those results keep just the refrigerated parcels.",
        "Remove that request. Filter the earlier report to SP01 instead.",
        0,
    ),
    (
        "How many deliveries were made to Coral House over the past 71 days?",
        71,
        3,
        "Of those, just the packages carried on electric vehicles.",
        "Forget that filter and use only the ones from IB01.",
        1,
    ),
]:
    add(
        "recover",
        (opening, count(days, b=b)),
        (unsupported, expected(None)),
        (recovery, count(days, b=b, w=w)),
    )

assert len(cases) == 64
print(json.dumps(cases, ensure_ascii=False))
