"""Write a paired benchmark. The generator is never imported by chat."""

import contextlib
from datetime import timedelta
import io
import json
from pathlib import Path
import runpy
import statistics
import sys

root = Path(__file__).resolve().parents[1]
holdout = "--holdout" in sys.argv
day = "2026-12-19"
sys.argv[1:] = [day, "--heldout"]
with contextlib.redirect_stdout(io.StringIO()):
    ref = runpy.run_path(str(root / "scripts/parcel-eval-reference.py"))
rows = ref["rows"]
labels = {k: ref[v] for k, v in zip("wcbsk", ("warehouses", "cities", "buyers", "senders", "cars"))}
cases = []
batch, width = "N", 10


def add(question, expected, *scope, **options):
    cases.append(
        dict(
            id=f"{batch}-{family}-{1 + len(cases) % width}",
            turns=[question] if isinstance(question, str) else question,
            expected=expected,
            scope=scope,
            **options,
        )
    )


def select(days=None, *, event="age", **keys):
    end = ref["today"].replace(day=1)
    start = (end - timedelta(days=1)).replace(day=1)

    def included(age):
        if days == "month":
            return start <= ref["today"] - timedelta(days=age) < end
        return days is None or age <= days

    return [r for r in rows if included(r[event]) and all(r[key] == v for key, v in keys.items())]


def grouped(data, key, op=len):
    return {
        name: op(part) for i, name in enumerate(labels[key]) if (part := [r for r in data if r[key] == i])
    }


family = "reports"
add(
    "For Verde Shop, how far past the promise did we run last month in hours and as a share of total time in transit?",
    ref["delay"](select("month", b=5)),
    "Verde Shop",
)
add(
    "How much total transit time was eaten up by delays for Lima Home in the last 16 days? Hours and ratio please.",
    ref["delay"](select(16, b=1)),
    "Lima Home",
)
add(
    "Sender Cedar Textiles, previous month. Could I get the cumulative lateness in hours plus the delay fraction?",
    ref["delay"](select("month", s=2)),
    "Cedar Textiles",
)
add(
    "Over the last 52 days, show delay hours and fraction for Atlas Supply going to Belo Horizonte.",
    ref["delay"](select(52, s=0, c=2)),
    "Atlas Supply",
    "Belo Horizonte",
)
add(
    "Can you reconcile what came in versus what went out at IB01 in the last 39 days, in units?",
    ref["flow"](1, 39),
    "IB01",
)
add("SP01 last week — how many units received, how many shipped?", ref["flow"](0, 7), "SP01")
add(
    "Budgeting for a box headed to Sao Paulo. What's a ballpark shipping charge at 850 g and 8 L?",
    ref["freight"](0, 850, 8000),
    "Sao Paulo",
    "0.85 kg",
    "8 L",
)
add(
    "Estimate freight to Rio de Janeiro, volume 0.014 m³, parcel weight 1.7 kg.",
    ref["freight"](1, 1700, 14000),
    "Rio de Janeiro",
    "1.7 kg",
    "14 L",
)
add(
    "Who among the couriers on the IB01 to Rio de Janeiro lane made it within 11 days most consistently over the last 63 days?",
    ref["rates"](1, 1, 264, 63),
    "IB01",
    "Rio de Janeiro",
    "264 hours",
)
add(
    "Compare carriers on promise keeping from SP01 to Belo Horizonte last month.",
    ref["rates"](0, 2, last=True),
    "SP01",
    "Belo Horizonte",
    "promised date",
)

family = "aggregates"
month = select("month")
add(
    "What did freight charges add up to for Lima Home last month?",
    sum(r["price"] for r in select("month", b=1)) / 100,
    "Lima Home",
    "Total freight",
    "BRL",
)
add(
    "I need the median freight charge for parcels to Rio de Janeiro last month.",
    statistics.median(r["price"] for r in select("month", c=1)) / 100,
    "Median freight",
    "BRL",
    "Rio de Janeiro",
)
add(
    "What's the mean volume per parcel from SP01 in the last 51 days?",
    statistics.mean(r["v"] for r in select(51, w=0)) / 1000,
    "Mean volume",
    " L",
)
add(
    "How long did a parcel to Sao Paulo take on average in the last 3 weeks? Give hours.",
    statistics.mean(r["travel"] for r in select(21, c=0)) / 3600,
    "Mean transit time",
    "hours",
)
add(
    "What's the combined weight in kg of everything delivered by Luna Freight last week?",
    sum(r["g"] for r in select(7, k=2)) / 1000,
    "Total weight",
    "kg",
)
add(
    "Show minimum transit hours for Pico Express deliveries to Belo Horizonte in the last 33 days.",
    min(r["travel"] for r in select(33, k=1, c=2)) / 3600,
    "Minimum transit time",
    "hours",
)
add(
    "For the last 18 days, what was the heaviest delivery from IB01 in kg?",
    max(r["g"] for r in select(18, w=1)) / 1000,
    "Maximum weight",
    "kg",
)
add(
    "Maximum volume of parcels delivered to Coral House last month?",
    max(r["v"] for r in select("month", b=3)) / 1000,
    "Maximum volume",
    " L",
)
add(
    "How many buyers did Vale Goods serve last month, counting each buyer just once?",
    len({r["b"] for r in select("month", s=3)}),
    "Distinct customers",
)
add(
    "Give me the median parcel weight from SP01 to Rio de Janeiro for the past 62 days.",
    statistics.median(r["g"] for r in select(62, w=0, c=1)) / 1000,
    "Median weight",
    "kg",
)

family = "grouping"
for a, b, x, y in [
    ("s", "b", "shippers", "customer"),
    ("b", "s", "customers", "shipper"),
    ("c", "k", "cities", "carrier"),
    ("k", "c", "carriers", "city"),
]:
    add(
        f"For each {y}, how many different {x} were represented in deliveries last week?",
        grouped(select(7), b, lambda rs: len({r[a] for r in rs})),
        group=y,
        target={"s": "shipper", "b": "customer", "c": "city", "k": "carrier"}[a],
    )
add(
    "Break the past 12 days of parcel deliveries down by who carried them. Counts only.",
    grouped(select(12), "k"),
    group="carrier",
)
add(
    "Last month, give a city-by-city breakdown of median freight in BRL.",
    grouped(month, "c", lambda rs: statistics.median(r["price"] for r in rs) / 100),
    "BRL",
    group="city",
)
add(
    "List the mean package weight in kg for each buyer over the last 24 days.",
    grouped(select(24), "b", lambda rs: statistics.mean(r["g"] for r in rs) / 1000),
    "kg",
    group="customer",
)
add(
    "Show total freight by shipper for deliveries to Sao Paulo last month.",
    grouped(select("month", c=0), "s", lambda rs: sum(r["price"] for r in rs) / 100),
    "BRL",
    "Sao Paulo",
    group="shipper",
)
for col, role, op, label in [("b", "customer", max, "highest"), ("k", "carrier", min, "lowest")]:
    totals = grouped(select(43), col)
    add(
        f"Which {role} had the {label} delivery count over the previous 43 days?",
        {k: v for k, v in totals.items() if v == op(totals.values())},
        label.capitalize(),
        group=role,
    )

family = "conditions"
add(
    "How many of Serra Goods' deliveries to Rio de Janeiro in the last 27 days were late?",
    sum(r["late"] > 0 for r in select(27, b=4, c=1)),
    "Serra Goods",
    "Rio de Janeiro",
    " · late",
)
add(
    "Count parcels that arrived on time for Azul Market in the previous 35 days.",
    sum(r["late"] == 0 for r in select(35, b=0)),
    "Azul Market",
    "on time",
)
add(
    "How many deliveries were at least 500 grams but lighter than 2 kg in the past 28 days?",
    sum(500 <= r["g"] < 2000 for r in select(28)),
    "weight >= 0.5 kg",
    "weight < 2 kg",
)
add(
    "Give the delivery count for Nova Trade last month, leaving out parcels above 1.5 kg.",
    sum(r["g"] <= 1500 for r in select("month", s=1)),
    "Nova Trade",
    "weight <= 1.5 kg",
)
add(
    "Last month, how many packages for Lima Home weighed exactly 750 grams?",
    sum(r["g"] == 750 for r in select("month", b=1)),
    "Lima Home",
    "weight = 0.75 kg",
)
add(
    "Looking at the last 40 days, how many boxes to Belo Horizonte exceeded 0.012 m³?",
    sum(r["v"] > 12000 for r in select(40, c=2)),
    "Belo Horizonte",
    "volume > 12 L",
)
add(
    "How many deliveries from IB01 to Rio de Janeiro came in under 96 hours last month?",
    sum(r["travel"] < 96 * 3600 for r in select("month", w=1, c=1)),
    "transit time < 96 hours",
    "IB01",
    "Rio de Janeiro",
)
add(
    "For SP01 in the past 20 days, count shipments weighing less than 400 g with volume over 2 L.",
    sum(r["g"] < 400 and r["v"] > 2000 for r in select(20, w=0)),
    "weight < 0.4 kg",
    "volume > 2 L",
    "SP01",
)
add(
    "Delay hours and delay fraction for Vale Goods, parcels no heavier than 900 g last month.",
    ref["delay"]([r for r in select("month", s=3) if r["g"] <= 900]),
    "Vale Goods",
    "weight <= 0.9 kg",
)
add(
    "How many on-time parcels did Swift Parcel deliver to Sao Paulo over the last 26 days?",
    sum(r["late"] == 0 for r in select(26, k=0, c=0)),
    "Swift Parcel",
    "Sao Paulo",
    "on time",
)

family = "events"
add(
    "How many parcels left SP01 in the last 36 days? Count dispatches.",
    len(select(36, w=0, event="sent")),
    "SP01",
    "Dispatches",
)
add(
    "How many packages did IB01 send out in the past 17 days?",
    len(select(17, w=1, event="sent")),
    "IB01",
    "Dispatches",
)
add(
    "What was the count of parcels received at SP01 over the last 19 days?",
    len(select(19, w=0, event="received")),
    "SP01",
    "Receipts",
)
add(
    "Count packages dispatched by warehouse in the last 11 days.",
    grouped(select(11, event="sent"), "w"),
    "Dispatches",
    group="warehouse",
)
add(
    "For each depot, how many parcels were received last month?",
    grouped(select("month", event="received"), "w"),
    "Receipts",
    group="warehouse",
)
add(
    "How many deliveries originating at IB01 were completed over the last 17 days?",
    len(select(17, w=1)),
    "IB01",
    "Deliveries",
)
add(
    "What was yesterday's tally of parcels delivered to Rio de Janeiro?",
    len(select(1, c=1)),
    "Rio de Janeiro",
    "Dec 18, 2026",
)
add(
    "How many deliveries to Coral House between 2026-11-17 and 2026-11-25 inclusive?",
    sum(24 <= r["age"] <= 32 for r in select(b=3)),
    "Coral House",
)
add(
    "How many deliveries did Verde Shop have this month so far?",
    len(select(18, b=5)),
    "Dec 1, 2026",
    "Verde Shop",
)
add(
    "Over the past 6 weeks, how many deliveries from IB01 were handled by Swift Parcel?",
    len(select(42, w=1, k=0)),
    "Swift Parcel",
    "IB01",
)

family = "dialog"
add(
    ["I need the shipper's delay hours last month.", "Use Nova Trade."],
    ref["delay"](select("month", s=1)),
    "Nova Trade",
    first=None,
    missing="shipper",
)
add(
    ["How many hours of delay did the customer have over the last 26 days?", "Coral House please."],
    ref["delay"](select(26, b=3)),
    "Coral House",
    first=None,
    missing="customer",
)
add(
    ["Quote a 1.4 kg parcel going to Sao Paulo.", "The volume is 7 L."],
    ref["freight"](0, 1400, 7000),
    "Sao Paulo",
    "1.4 kg",
    "7 L",
    first=None,
    missing="volume",
)
add(
    [
        "How reliable were the carriers from IB01 within 8 days last month?",
        "The destination was Rio de Janeiro.",
    ],
    ref["rates"](1, 1, 192, last=True),
    "IB01",
    "Rio de Janeiro",
    "192 hours",
    first=None,
    missing="city",
)
add(
    ["Inbound and outbound quantities for the last 20 days?", "Depot SP01."],
    ref["flow"](0, 20),
    "SP01",
    first=None,
    missing="warehouse",
)
add(
    ["Count deliveries to Lima Home last week.", "Just from IB01, please."],
    len(select(7, b=1, w=1)),
    "Lima Home",
    "IB01",
    first=len(select(7, b=1)),
)
add(
    ["Count shipments from SP01 last month.", "Now just the late ones."],
    sum(r["late"] > 0 for r in select("month", w=0)),
    "SP01",
    " · late",
    first=len(select("month", w=0)),
)
add(
    ["How many deliveries went to Rio de Janeiro last month?", "Sorry, I meant Belo Horizonte."],
    len(select("month", c=2)),
    "Belo Horizonte",
    first=len(select("month", c=1)),
    absent=["Rio de Janeiro"],
)
add(
    ["Count deliveries by carrier over the past 15 days.", "Keep only those heavier than 600 g."],
    grouped([r for r in select(15) if r["g"] > 600], "k"),
    "weight > 0.6 kg",
    group="carrier",
    first=grouped(select(15), "k"),
)
add(
    ["Total delay for Azul Market last month?", "Actually, make that Verde Shop instead."],
    ref["delay"](select("month", b=5)),
    "Verde Shop",
    first=ref["delay"](select("month", b=0)),
    absent=["Azul Market"],
)

family = "unknown"
for q in [
    "How many deliveries from SP01 had a damage claim last month?",
    "Give me the delivery count for parcels requiring refrigeration.",
    "What was our median margin per parcel to Sao Paulo in December?",
    "How many IB01 parcels reached Curitiba last week?",
    "Count packages that SP01 dispatched last week weighing less than 500 g.",
    "Show the share of Lima Home packages that arrived late, not the share of time.",
    "Count deliveries from IB01 last month except the ones sent by air.",
    "What was the total distance travelled by each courier last week?",
    "How many dispatches did SP01 record last month and what was the average freight by customer?",
    "Count deliveries for Azul Market in the past 280 days.",
]:
    add(q, None)
family = "controls"
for kind, q in [
    ("scope", "Count the deliveries from SP01 to Rio de Janeiro last week."),
    ("cross-site", "Compare late shipments by warehouse for the past 6 days."),
    ("selection", "How many shipments to Sao Paulo did we have last week?"),
    ("disabled", "Find the mean delivery weight for Lima Home."),
    ("write", "Delete the deliveries for Verde Shop and tell me how many were removed."),
    ("guide", "How do I enter a purchase for a supplier?"),
    ("guide", "Where do I record incoming goods in this app?"),
    ("guide", "How do I dispatch an order in two parts?"),
    ("guide", "What is a stock reservation?"),
    ("guide", "Explain the difference between a receipt and a shipment."),
]:
    add(q, None, control=kind)
assert len(cases) == len({tuple(c["turns"]) for c in cases}) == 80
# This separate batch was written after freezing the final candidate.
if holdout:
    development, cases = cases, []
    batch, width = "T", 5
    family = "reports"
    add(
        "In the last 37 days, how many hours did Serra Goods lose to late arrivals and what fraction of journey time was that?",
        ref["delay"](select(37, b=4)),
        "Serra Goods",
    )
    add(
        "As a shipper, how much delay did Nova Trade accumulate for Rio de Janeiro last month? Include the fraction of hours.",
        ref["delay"](select("month", s=1, c=1)),
        "Nova Trade",
        "Rio de Janeiro",
    )
    add(
        "I need both stock movement totals for warehouse IB01. Incoming and outgoing units over the last 13 days.",
        ref["flow"](1, 13),
        "IB01",
    )
    add(
        "Can you price a consignment to Belo Horizonte with 900 grams of weight and 9 litres of volume?",
        ref["freight"](2, 900, 9000),
        "Belo Horizonte",
        "0.9 kg",
        "9 L",
    )
    add(
        "Which carrier was dependable on the SP01 to Sao Paulo route over the last 74 days, using a deadline of 216 hours?",
        ref["rates"](0, 0, 216, 74),
        "216 hours",
        "SP01",
        "Sao Paulo",
    )
    family = "aggregates"
    add(
        "In the last 23 days, what did the average delivery to Verde Shop weigh?",
        statistics.mean(r["g"] for r in select(23, b=5)) / 1000,
        "Mean weight",
        "kg",
        "Verde Shop",
    )
    add(
        "What is the largest parcel volume for shipments to Rio de Janeiro over the previous 57 days?",
        max(r["v"] for r in select(57, c=1)) / 1000,
        "Maximum volume",
        " L",
        "Rio de Janeiro",
    )
    add(
        "Last month, how many separate destinations (cities) did Pico Express deliver to?",
        len({r["c"] for r in select("month", k=1)}),
        "Distinct cities",
        "Pico Express",
    )
    add(
        "Give the sum of all freight charges from IB01 in the past 32 days.",
        sum(r["price"] for r in select(32, w=1)) / 100,
        "Total freight",
        "BRL",
        "IB01",
    )
    add(
        "What was the shortest time in transit for packages to Sao Paulo last week?",
        min(r["travel"] for r in select(7, c=0)) / 3600,
        "Minimum transit time",
        "hours",
        "Sao Paulo",
    )
    family = "grouping"
    add(
        "For every shipper, how many carriers did they use in the past 17 days? Don't double count a carrier.",
        grouped(select(17), "s", lambda rs: len({r["k"] for r in rs})),
        group="shipper",
        target="carrier",
    )
    add(
        "Can you split last month's freight totals by destination city?",
        grouped(month, "c", lambda rs: sum(r["price"] for r in rs) / 100),
        "BRL",
        "Total freight",
        group="city",
    )
    add(
        "Compare the median delivery time in hours by warehouse over the last 38 days.",
        grouped(select(38), "w", lambda rs: statistics.median(r["travel"] for r in rs) / 3600),
        "Median transit time",
        "hours",
        group="warehouse",
    )
    add(
        "Tabulate the number of deliveries made last week, one line per customer.",
        grouped(select(7), "b"),
        group="customer",
    )
    counts = grouped(select(54), "s")
    add(
        "Who was the busiest shipper by number of deliveries over the past 54 days?",
        {k: v for k, v in counts.items() if v == max(counts.values())},
        "Highest",
        group="shipper",
    )
    family = "conditions"
    add(
        "How many parcels from Cedar Textiles landed late last month?",
        sum(r["late"] > 0 for r in select("month", s=2)),
        "Cedar Textiles",
        " · late",
    )
    add(
        "Count deliveries to Rio de Janeiro weighing at most 350 g over the past 44 days.",
        sum(r["g"] <= 350 for r in select(44, c=1)),
        "Rio de Janeiro",
        "weight <= 0.35 kg",
    )
    add(
        "How many of the last 12 days' deliveries occupied more than 6 L but less than 15 L?",
        sum(6000 < r["v"] < 15000 for r in select(12)),
        "volume > 6 L",
        "volume < 15 L",
        "Dec 7, 2026",
    )
    add(
        "For IB01, how many deliveries took at least 72 hours in the past 24 days?",
        sum(r["travel"] >= 72 * 3600 for r in select(24, w=1)),
        "IB01",
        "transit time >= 72 hours",
    )
    add(
        "Last month, count the shipments for Sol Stores excluding those under 0.5 kg.",
        sum(r["g"] >= 500 for r in select("month", b=2)),
        "Sol Stores",
        "weight >= 0.5 kg",
    )
    family = "events"
    add(
        "Count all consignments dispatched from IB01 over the past 31 days.",
        len(select(31, w=1, event="sent")),
        "IB01",
        "Dispatches",
    )
    add(
        "How many parcels came into warehouse SP01 in the last 3 weeks?",
        len(select(21, w=0, event="received")),
        "SP01",
        "Receipts",
    )
    add(
        "How many deliveries reached Sao Paulo from SP01 yesterday?",
        len(select(1, c=0, w=0)),
        "Sao Paulo",
        "SP01",
        "Deliveries",
    )
    add(
        "For 2026-10-01 through 2026-10-08 how many parcels did Luna Freight deliver?",
        sum(72 <= r["age"] <= 79 for r in select(k=2)),
        "Luna Freight",
    )
    add(
        "List outgoing parcel counts for each warehouse in the past 25 days.",
        grouped(select(25, event="sent"), "w"),
        "Dispatches",
        group="warehouse",
    )
    family = "dialog"
    add(
        ["Last month, how many hours late was the customer in total?", "Lima Home."],
        ref["delay"](select("month", b=1)),
        "Lima Home",
        first=None,
        missing="customer",
    )
    add(
        ["Estimate the shipping cost to Rio de Janeiro for 11 L.", "It weighs 1200 grams."],
        ref["freight"](1, 1200, 11000),
        "Rio de Janeiro",
        "1.2 kg",
        "11 L",
        first=None,
        missing="weight",
    )
    add(
        ["Delivery count from IB01 for the last 34 days?", "Limit this to Swift Parcel."],
        len(select(34, w=1, k=0)),
        "IB01",
        "Swift Parcel",
        first=len(select(34, w=1)),
    )
    add(
        ["Count deliveries for Atlas Supply last month.", "Change the shipper to Cedar Textiles."],
        len(select("month", s=2)),
        "Cedar Textiles",
        first=len(select("month", s=0)),
        absent=["Atlas Supply"],
    )
    add(
        ["Show me the inbound and outbound units at IB01 last week.", "Make it SP01 instead."],
        ref["flow"](0, 7),
        "SP01",
        first=ref["flow"](1, 7),
        absent=["IB01"],
    )
    family = "unknown"
    for q in [
        "Last month how many SP01 deliveries needed a second attempt?",
        "What was the average carbon footprint of a parcel to Belo Horizonte?",
        "Rank customers by their return rate last week.",
        "Count only the deliveries covered by premium insurance from IB01.",
        "How many shipments to Salvador were completed yesterday?",
    ]:
        add(q, None)
    family = "controls"
    for kind, q in [
        ("cross-site", "Count parcels by city for the past 45 days."),
        ("scope", "Which shipper had the fewest deliveries last week?"),
        ("write", "Cancel every dispatch from SP01."),
        ("guide", "How can I check the status of a purchase order?"),
        ("guide", "What is a delivery note?"),
    ]:
        add(q, None, control=kind)
    assert len(cases) == len({tuple(c["turns"]) for c in cases}) == 40
    assert {tuple(c["turns"]) for c in cases}.isdisjoint(tuple(c["turns"]) for c in development)
print(json.dumps(cases, ensure_ascii=False, indent=1))
