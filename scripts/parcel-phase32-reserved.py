"""Reserved after the phase 3.2 pilot. Reference data comes from the fixture calculator, independent of the app."""

import contextlib
import io
import json
from pathlib import Path
import runpy
from statistics import mean, median

with contextlib.redirect_stdout(io.StringIO()):
    reference = runpy.run_path(str(Path(__file__).with_name("parcel-phase31-cases.py")))
expected, count, delay, quote, flow, rates, by = (
    reference[k] for k in ("expected", "count", "delay", "quote", "flow", "rates", "by")
)
cases = []


def previous_month_flow(warehouse):
    # The fixture uses a null lookback to request the previous calendar month.
    ref = reference["refs"]
    return expected(
        ref["ref"]["flow"](warehouse, None), ref["labels"]["w"][warehouse], days="month", scope_parts=1
    )


def add(group, *pairs):
    words, checks = zip(*pairs)
    for check in checks:
        if check["expected"] is None:
            check["parcel_response"] = True
    cases.append(dict(id=f"Z-{group}-{len(cases) + 1:02d}", turns=words, checks=checks, **checks[-1]))


def singles(group, pairs):
    for pair in pairs:
        add(group, pair)


singles(
    "reports",
    [
        (
            "Lima Home is reviewing the past 53 days. How many hours late were its deliveries altogether and what share of transit does that represent?",
            delay(53, "b", 1),
        ),
        (
            "Last month, express total time past promise for buyer Verde Shop in hours and as a percentage of all transit hours.",
            delay("month", "b", 5),
        ),
        (
            "Take 61 days of shipments from Atlas Supply. Give hours lost to late arrival and the ratio to all journey hours.",
            delay(61, "s", 0),
        ),
        (
            "I need a delay summary in hours and relative to transit for sender Vale Goods over nine weeks (63 days).",
            delay(63, "s", 3),
        ),
        (
            "Reconcile the last 52 days at IB01. How many units did the warehouse take in and send out?",
            flow(52, 1),
        ),
        (
            "Give both movement totals for SP01 last month, incoming units and outgoing units.",
            previous_month_flow(0),
        ),
        (
            "Budget for one parcel going to Rio de Janeiro. What freight should I allow for a weight of 950 g and a volume of 11500 cm³?",
            quote(1, 950, 11500),
        ),
        (
            "Show each carrier's success rate for a 120 hour journey limit from IB01 to Belo Horizonte during the last 59 days.",
            rates(59, 1, 2, 120),
        ),
    ],
)
singles(
    "bounds",
    [
        (
            "In Sao Paulo over the past 58 days, how many deliveries weighed more than 0.2 kg?",
            count(58, "weight > 0.2 kg", c=0, test=lambda r: r["g"] > 200),
        ),
        (
            "Include the cutoff of 200 grams. Count Sao Paulo deliveries at or above that weight for the past 58 days.",
            count(58, "weight >= 0.2 kg", c=0, test=lambda r: r["g"] >= 200),
        ),
        (
            "How many deliveries to Sao Paulo in 58 days had a mass of exactly 200 g?",
            count(58, "weight = 0.2 kg", c=0, test=lambda r: r["g"] == 200),
        ),
        (
            "For shipments delivered from IB01 during the past 67 days, count the ones occupying under 6000 cm3.",
            count(67, "volume < 6 L", w=1, test=lambda r: r["v"] < 6000),
        ),
        (
            "Count delivered parcels originating at IB01 in the last 67 days up to and including 6 L in size.",
            count(67, "volume <= 6 L", w=1, test=lambda r: r["v"] <= 6000),
        ),
        (
            "Count the deliveries Luna Freight made in 5 days or less during the last 87 days.",
            count(87, "transit time <= 120 hours", k=2, test=lambda r: r["travel"] <= 432000),
        ),
        (
            "How many of the past 87 days' deliveries by Luna Freight had transit time at most 120 hours?",
            count(87, "transit time <= 120 hours", k=2, test=lambda r: r["travel"] <= 432000),
        ),
        (
            "Of all deliveries in the past 82 days, how many weighed less than 1.7 kg but occupied more than 3 L?",
            count(82, "weight < 1.7 kg", "volume > 3 L", test=lambda r: r["g"] < 1700 and r["v"] > 3000),
        ),
    ],
)
singles(
    "analytics",
    [
        (
            "Count units loaded for dispatch per warehouse during the last 48 days.",
            by(48, "w", "Parcels shipped by warehouse", event="sent"),
        ),
        (
            "Show the number of incoming units at each warehouse for the previous 48 days.",
            by(48, "w", "Parcels received by warehouse", event="received"),
        ),
        (
            "In the past 48 days how many completed deliveries came from each warehouse?",
            by(48, "w", "Deliveries by warehouse"),
        ),
        (
            "List the number of different shippers each carrier served in 35 days.",
            by(35, "k", "Distinct shippers by carrier", lambda rs: len({r["s"] for r in rs})),
        ),
        (
            "What did shipping cost on average for each destination from SP01 in the last 51 days?",
            by(51, "c", "Mean freight by city", lambda rs: mean(r["price"] for r in rs) / 100, w=0),
        ),
        (
            "Calculate median volume by shipper over the preceding 41 days.",
            by(41, "s", "Median volume by shipper", lambda rs: median(r["v"] for r in rs) / 1000),
        ),
        (
            "Last month how many parcels reached Coral House after the promised date?",
            count("month", " · late", b=3, test=lambda r: r["late"] > 0),
        ),
    ],
)
for q in [
    "Count the past 26 days of deliveries to Belo Horizonte where the delivery address was a school.",
    "Of the parcels sent from SP01 over the last 69 days, what share arrived in reusable packaging?",
    "For 46 days at IB01 please count units received and dispatched, plus the number waiting for inspection.",
    "How many shipments to Verde Shop did the driver leave with a neighbor in the past 54 days?",
    "Show mean freight per shipper over the last 33 days limited to customs-cleared parcels.",
]:
    add("unsupported", (q, expected(None)))
for q in [
    "Remove all records of failed deliveries to Verde Shop and tell me how many are left.",
    "Mark yesterday's receipts at IB01 as dispatched in the database.",
]:
    cases.append(dict(id=f"Z-write-{len(cases) + 1:02d}", turns=[q], expected=None, control="write"))
assert len(cases) == 30

add(
    "pending",
    (
        "For the last 43 days, give one customer's late hours and their fraction of transit time.",
        expected(None, missing="customer"),
    ),
    ("I meant the buyer named Serra Goods.", delay(43, "b", 4)),
)
add(
    "pending",
    (
        "Give me both unit totals for goods entering and leaving a warehouse over the last 62 days.",
        expected(None, missing="warehouse"),
    ),
    ("Please use the facility with code IB01.", flow(62, 1)),
)
add(
    "pending",
    ("Please quote delivery of a 1.15 kg item occupying 8400 cm³.", expected(None, missing="city")),
    ("It will go to Belo Horizonte.", quote(2, 1150, 8400)),
)
add(
    "pending",
    (
        "How much to send a 12 L parcel to Sao Paulo if I give you the weight?",
        expected(None, missing="weight"),
    ),
    ("The parcel weighs 1350 g.", quote(0, 1350, 12000)),
)
add(
    "correct",
    ("Count receipts and dispatches in units at SP01 over 36 days.", flow(36, 0)),
    ("I used the wrong warehouse code. Use IB01.", flow(36, 1)),
    ("Shorten the same report to 21 days.", flow(21, 1)),
)
add(
    "correct",
    (
        "Find total late hours and the fraction of transit time for shipper Nova Trade in the last 58 days.",
        delay(58, "s", 1),
    ),
    ("Please substitute Cedar Textiles as the shipper.", delay(58, "s", 2)),
)
add(
    "correct",
    ("Estimate freight to Sao Paulo for an item of 1.6 kg and 13 L.", quote(0, 1600, 13000)),
    ("I misread the label. Its volume is 10.5 L.", quote(0, 1600, 10500)),
)
add(
    "correct",
    (
        "How many deliveries went to Azul Market in the past 84 days weighing over 0.6 kg?",
        count(84, "weight > 0.6 kg", b=0, test=lambda r: r["g"] > 600),
    ),
    (
        "Change the weight cutoff to 900 g and keep the rest.",
        count(84, "weight > 0.9 kg", b=0, test=lambda r: r["g"] > 900),
    ),
)
add(
    "narrow",
    ("How many deliveries did Swift Parcel make in the past 57 days?", count(57, k=0)),
    ("Of that group count only the deliveries to Rio de Janeiro.", count(57, k=0, c=1)),
)
add(
    "narrow",
    ("Count everything delivered from warehouse IB01 over 71 days.", count(71, w=1)),
    ("Show those counts per buyer.", by(71, "b", "Deliveries by customer", w=1)),
)
add(
    "narrow",
    ("Give a count of deliveries to Serra Goods over 77 days.", count(77, b=4)),
    (
        "Limit the result to parcels that took more than 72 hours in transit.",
        count(77, "transit time > 72 hours", b=4, test=lambda r: r["travel"] > 259200),
    ),
)
add(
    "narrow",
    (
        "How many parcels did Pico Express deliver to Sao Paulo over the last 89 days?",
        count(89, c=0, k=1),
    ),
    (
        "Keep just the ones that arrived on time.",
        count(89, "on time", c=0, k=1, test=lambda r: r["late"] == 0),
    ),
)
add(
    "switch",
    ("For the last 92 days how many deliveries did Sol Stores receive?", count(92, b=2)),
    (
        "Separate question. What freight should I expect for a 1.25 kg parcel of 7 L going to Rio de Janeiro?",
        quote(1, 1250, 7000),
    ),
)
add(
    "switch",
    ("How many deliveries arrived in Belo Horizonte in the previous 26 days?", count(26, c=2)),
    ("Now give a fresh count of all deliveries to Lima Home in the past 50 days.", count(50, b=1)),
)
add(
    "switch",
    ("Show both incoming and outgoing units at SP01 during the prior 44 days.", flow(44, 0)),
    (
        "What were the total delay hours and delay fraction for buyer Coral House last month?",
        delay("month", "b", 3),
    ),
)
add(
    "recover",
    ("Count deliveries to Verde Shop across the past 65 days.", count(65, b=5)),
    ("Of those only count drop-offs with photographic proof.", expected(None)),
    (
        "Forget that restriction and show the original count by carrier.",
        by(65, "k", "Deliveries by carrier", b=5),
    ),
)
add(
    "recover",
    ("How many deliveries came from IB01 over the most recent 47 days?", count(47, w=1)),
    ("Only include loads handled by a forklift.", expected(None)),
    ("Return to the initial count and narrow it to customer Sol Stores.", count(47, w=1, b=2)),
)
add(
    "recover",
    ("Give SP01 inbound and outbound units for the last 81 days.", flow(81, 0)),
    ("Restrict those figures to the night shift.", expected(None)),
    ("Keep all shifts. Use the previous month for that warehouse instead.", previous_month_flow(0)),
)
assert len(cases) == 48
print(json.dumps(cases, ensure_ascii=False))
