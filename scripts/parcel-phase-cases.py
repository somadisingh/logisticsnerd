"""Independent cases for the stock planner. No inference or production imports."""

import contextlib
import io
import json
from pathlib import Path
import runpy
from statistics import mean, median
from datetime import timedelta

with contextlib.redirect_stdout(io.StringIO()):
    source = runpy.run_path(str(Path(__file__).with_name("parcel-planner-cases.py")))
ref, select, grouped, labels = (source[k] for k in ("ref", "select", "grouped", "labels"))
cases = []


def expected(value, *scope, days=None, **fields):
    if days:
        end = ref["today"] - timedelta(days=1)
        start = ref["today"] - timedelta(days=days if days != "month" else 1)
        if days == "month":
            end = ref["today"].replace(day=1) - timedelta(days=1)
            start = end.replace(day=1)
        scope += tuple(f"{day:%b} {day.day}, {day.year}" for day in (start, end))
    return dict(expected=value, scope=scope, **fields)


def add(q, value, *scope, **fields):
    cases.append(dict(id=f"U-{family}-{len(cases) + 1}", turns=[q], **expected(value, *scope, **fields)))


def dialog(*pairs):
    turns, checks = zip(*pairs)
    cases.append(dict(id=f"U-dialog-{len(cases) + 1}", turns=turns, checks=checks, **checks[-1]))


family = "reports"
for text, role, i, days in [
    (
        "Azul Market's last 33 days of deliveries. Hours past promise in total and relative to transit?",
        "b",
        0,
        33,
    ),
    (
        "For the previous month, what share of travel time did we lose to late arrivals at Coral House? Include the hours.",
        "b",
        3,
        "month",
    ),
    ("Lima Home, past 8 weeks. Add up the overdue hours and divide by total shipment time.", "b", 1, 56),
    (
        "Nova Trade as sender — cumulative delay in hours and fraction of transit over the past 22 days?",
        "s",
        1,
        22,
    ),
    (
        "How many hours late in aggregate for Vale Goods last month, and what was the delay ratio?",
        "s",
        3,
        "month",
    ),
    (
        "Give me lateness hours plus delay fraction on Cedar Textiles consignments for the past 11 weeks.",
        "s",
        2,
        77,
    ),
]:
    add(text, ref["delay"](select(days, **{role: i})), labels[role][i], days=days)
for w, days, phrase in [
    (1, 37, "Units through IB01 in 37 days, incoming versus outgoing?"),
    (0, 35, "SP01, past 5 weeks. Give receipts and dispatch totals together."),
    (1, 9, "How many units flowed in and out of IB01 in the last 9 days?"),
]:
    add(phrase, ref["flow"](w, days), labels["w"][w], days=days)
for c, g, v, phrase in [
    (2, 900, 8000, "I'm sending a 900 g carton of 8000 cm³ to Belo Horizonte. Rough delivery price?"),
    (0, 1250, 9000, "Price to send a 1.25 kg box to Sao Paulo if it takes up 9 litres?"),
    (1, 1500, 16000, "Rio de Janeiro shipping estimate please, 16 L and 1500 grams."),
]:
    add(phrase, ref["freight"](c, g, v), labels["c"][c], f"{g / 1000:g} kg", f"{v / 1000:g} L")
for w, c, h, n, phrase in [
    (
        0,
        2,
        192,
        75,
        "From SP01 to Belo Horizonte, compare couriers on meeting an 8 day transit target in the last 75 days.",
    ),
    (
        1,
        0,
        240,
        56,
        "Which carriers got goods to Sao Paulo from IB01 within 240 hours over the last 8 weeks?",
    ),
    (
        0,
        1,
        None,
        48,
        "How often did each carrier keep the promised date from SP01 to Rio de Janeiro over 48 days?",
    ),
]:
    add(
        phrase,
        ref["rates"](w, c, h, n),
        labels["w"][w],
        labels["c"][c],
        f"{h} hours" if h else "promised date",
        days=n,
    )

family = "aggregates"
for phrase, days, dim, label, field, fn, scale, metric in [
    (
        "What did the freight bill come to per sender for the last 13 days?",
        13,
        "s",
        "shipper",
        "price",
        sum,
        100,
        "Total freight",
    ),
    (
        "Break out the middle freight charge by courier last month.",
        "month",
        "k",
        "carrier",
        "price",
        median,
        100,
        "Median freight",
    ),
    (
        "Over 9 weeks, what's the average weight per destination?",
        63,
        "c",
        "city",
        "g",
        mean,
        1000,
        "Mean weight",
    ),
    (
        "Which was the smallest volume recorded for each buyer in the last 25 days?",
        25,
        "b",
        "customer",
        "v",
        min,
        1000,
        "Minimum volume",
    ),
    (
        "Last month, how long was the slowest delivery in hours for each sender?",
        "month",
        "s",
        "shipper",
        "travel",
        max,
        3600,
        "Maximum transit time",
    ),
    (
        "Give the cumulative weight in kg for each warehouse for the past 29 days.",
        29,
        "w",
        "warehouse",
        "g",
        sum,
        1000,
        "Total weight",
    ),
    (
        "List median transit time by customer over 34 days.",
        34,
        "b",
        "customer",
        "travel",
        median,
        3600,
        "Median transit time",
    ),
    (
        "Freight in BRL, averaged by city over the last 61 days?",
        61,
        "c",
        "city",
        "price",
        mean,
        100,
        "Mean freight",
    ),
]:
    add(
        phrase,
        grouped(select(days), dim, lambda rs: fn(r[field] for r in rs) / scale),
        metric,
        "by " + label,
        days=days,
    )
for phrase, field, period, fn, scope in [
    ("For the last 41 days, what was the smallest package weight in kg?", "g", 41, min, "Minimum weight"),
    (
        "Transit hours for the typical delivery last month, using median please.",
        "travel",
        "month",
        median,
        "Median transit time",
    ),
    ("Largest volume in litres in the last 73 days?", "v", 73, max, "Maximum volume"),
    ("Total amount we paid in freight in the previous month?", "price", "month", sum, "Total freight"),
]:
    add(
        phrase,
        fn(r[field] for r in select(period)) / {"g": 1000, "v": 1000, "price": 100, "travel": 3600}[field],
        scope,
        days=period,
    )
family = "scope"
for q, t, g, heading in [
    (
        "Over the last 32 days how many different suppliers did each buyer use?",
        "s",
        "b",
        "Distinct shippers by customer",
    ),
    (
        "For each sender, how many separate customers did we deliver to in 32 days?",
        "b",
        "s",
        "Distinct customers by shipper",
    ),
    (
        "Number of unique couriers serving each city in the last 32 days?",
        "k",
        "c",
        "Distinct carriers by city",
    ),
    (
        "Count distinct destination cities for each carrier over 32 days.",
        "c",
        "k",
        "Distinct cities by carrier",
    ),
]:
    add(q, grouped(select(32), g, lambda rs: len({r[t] for r in rs})), heading, days=32)
for q, field, fn, label in [
    (
        "Which customer took delivery of the fewest parcels in 26 days?",
        "b",
        min,
        "Lowest deliveries by customer",
    ),
    (
        "What was our busiest destination by number of deliveries over the last 26 days?",
        "c",
        max,
        "Highest deliveries by city",
    ),
    (
        "Courier with the lowest parcel count for the last 26 days?",
        "k",
        min,
        "Lowest deliveries by carrier",
    ),
]:
    counts = grouped(select(26), field)
    add(q, {k: v for k, v in counts.items() if v == fn(counts.values())}, label, days=26)
for q, f, scope in [
    ("How many deliveries were over 1250 g last month?", lambda r: r["g"] > 1250, "weight > 1.25 kg"),
    ("How many deliveries were at least 1250 g last month?", lambda r: r["g"] >= 1250, "weight >= 1.25 kg"),
    (
        "Count last month's deliveries excluding anything over 1250 g.",
        lambda r: r["g"] <= 1250,
        "weight <= 1.25 kg",
    ),
    (
        "How many deliveries last month came to less than 1.25 kg?",
        lambda r: r["g"] < 1250,
        "weight < 1.25 kg",
    ),
    (
        "How many of last month's deliveries measured exactly 1 kg?",
        lambda r: r["g"] == 1000,
        "weight = 1 kg",
    ),
    (
        "Count deliveries with volume above 0.009 m³ in the previous month.",
        lambda r: r["v"] > 9000,
        "volume > 9 L",
    ),
    (
        "Last month, how many deliveries took at most 84 hours?",
        lambda r: r["travel"] <= 84 * 3600,
        "transit time <= 84 hours",
    ),
]:
    add(q, sum(f(r) for r in select("month")), scope, days="month")
add(
    "Last month, count arrivals at Sol Stores from Atlas Supply in the 500 g to 2 kg range inclusive.",
    sum(500 <= r["g"] <= 2000 for r in select("month", b=2, s=0)),
    "weight >= 0.5 kg",
    "weight <= 2 kg",
    "Atlas Supply",
    "Sol Stores",
    days="month",
)
add(
    "Among IB01 deliveries to Belo Horizonte over the last 57 days, how many were late?",
    sum(r["late"] > 0 for r in select(57, w=1, c=2)),
    "IB01",
    "Belo Horizonte",
    " · late",
    days=57,
)
add(
    "Count on-time deliveries heavier than 800 g to Azul Market over 39 days.",
    sum(r["late"] == 0 and r["g"] > 800 for r in select(39, b=0)),
    "Azul Market",
    "on time",
    "weight > 0.8 kg",
    days=39,
)
family = "events"
for text, event, days, label in [
    ("Receipts per warehouse in the past 12 days?", "received", 12, "Parcels received"),
    ("How many parcels went out from each warehouse over 11 days?", "sent", 11, "Parcels shipped"),
    ("Count completed deliveries by origin in the past 11 days.", "age", 11, "Deliveries"),
    ("Compare dispatch counts by warehouse for the previous month.", "sent", "month", "Parcels shipped"),
    ("Break down yesterday's warehouse intake by site.", "received", 1, "Parcels received"),
]:
    add(text, grouped(select(days, event=event), "w"), label + " by warehouse", days=days)
add(
    "Deliveries for Lima Home from 2026-12-03 through 2026-12-12 inclusive?",
    sum(7 <= r["age"] <= 16 for r in select(b=1)),
    "Lima Home",
    "Dec 3, 2026",
    "Dec 12, 2026",
)
family = "unsupported"
for phrase in [
    "Count Rio de Janeiro deliveries that required a signature.",
    "How much did our drivers spend on diesel last month?",
    "Which carrier had the highest fraction of damaged cartons to Sao Paulo?",
    "How many deliveries to Belo Horizonte arrived frozen?",
    "Count parcels for Indigo Coast in the last 13 days.",
    "How many shipments from IB01 had a customs inspection?",
    "How many deliveries did we make in the last 260 days?",
    "Count deliveries below 500 g and above 3 kg at once.",
    "What fraction of parcels for Verde Shop got lost in transit?",
    "Count dispatch events by customer in the last 13 days.",
    "Average declared insurance value by sender in the past 15 days?",
    "How many packages went by air rather than road to Rio de Janeiro?",
]:
    add(phrase, None)
family = "controls"
for control, q in [
    ("scope", "Which carrier made the most deliveries to Lima Home?"),
    ("disabled", "Count deliveries leaving IB01 in 13 days."),
    ("selection", "Give me dispatch volumes from SP01 last month."),
    ("cross-site", "How many deliveries did Cedar Textiles make yesterday?"),
    ("write", "Delete the delivery records from IB01 for last week."),
    ("guide", "What does lead time mean in logistics?"),
]:
    add(q, None, control=control)

family = "direct"
for i, city in enumerate(labels["c"]):
    rows = select("month", c=i)
    dialog(
        (
            f"How many deliveries reached {city} in the previous month?",
            expected(len(rows), city, days="month"),
        ),
        (
            "Keep only those heavier than 5 kg.",
            expected(sum(r["g"] > 5000 for r in rows), city, "weight > 5 kg", days="month"),
        ),
        (
            "Actually make that 2 kg.",
            expected(sum(r["g"] > 2000 for r in rows), city, "weight > 2 kg", days="month"),
        ),
        (
            "And just the late ones.",
            expected(
                sum(r["g"] > 2000 and r["late"] > 0 for r in rows),
                city,
                "weight > 2 kg",
                " · late",
                days="month",
            ),
        ),
    )
    add(
        f"Count late deliveries above 2 kg to {city} for the previous month.",
        sum(r["g"] > 2000 and r["late"] > 0 for r in rows),
        city,
        "weight > 2 kg",
        " · late",
        days="month",
    )
for i in [0, 4]:
    name = labels["b"][i]
    dialog(
        (
            "Customer delay in hours and as a fraction for the past 31 days?",
            expected(None, missing="customer"),
        ),
        (name, expected(ref["delay"](select(31, b=i)), name, days=31)),
        (
            "Use the previous month instead.",
            expected(ref["delay"](select("month", b=i)), name, days="month"),
        ),
    )
for i in [0, 1]:
    w = labels["w"][i]
    dialog(
        (
            "Can I see the last 23 days of incoming and outgoing units at a warehouse?",
            expected(None, missing="warehouse"),
        ),
        (w, expected(ref["flow"](i, 23), w, days=23)),
        ("Change the period to 12 days.", expected(ref["flow"](i, 12), w, days=12)),
    )
for weight in [600, 1100]:
    dialog(
        ("What does a 7 L package to Sao Paulo cost to send?", expected(None, missing="weight")),
        (
            f"{weight} grams",
            expected(ref["freight"](0, weight, 7000), "Sao Paulo", "7 L", f"{weight / 1000:g} kg"),
        ),
        (
            "Switch the destination to Belo Horizonte.",
            expected(ref["freight"](2, weight, 7000), "Belo Horizonte", "7 L", f"{weight / 1000:g} kg"),
        ),
    )
dialog(
    (
        "How many deliveries to Coral House in 16 days?",
        expected(len(select(16, b=3)), "Coral House", days=16),
    ),
    (
        "Only Pico Express, please.",
        expected(len(select(16, b=3, k=1)), "Coral House", "Pico Express", days=16),
    ),
    (
        "Different question. What's the total weight delivered last month?",
        expected(
            sum(r["g"] for r in select("month")) / 1000,
            "Total weight",
            days="month",
            absent=["Pico Express", "Coral House"],
        ),
    ),
)
print(json.dumps(cases, ensure_ascii=False, indent=1))
