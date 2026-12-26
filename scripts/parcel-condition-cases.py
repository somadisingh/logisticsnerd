"""Fresh paired scenarios after the condition and state changes. No app or model imports."""

import contextlib
import io
import json
from pathlib import Path
import runpy
from statistics import mean, median

with contextlib.redirect_stdout(io.StringIO()):
    src = runpy.run_path(str(Path(__file__).with_name("parcel-phase-cases.py")))
ref, select, grouped, expected, labels = (
    src[k] for k in ("ref", "select", "grouped", "expected", "labels")
)
cases = []


def add(group, *turns):
    questions, checks = zip(*turns)
    for step in checks:
        # Require an explicit parcel refusal or clarification. A generic
        # handoff to workspace help is not a successful refusal.
        if step["expected"] is None:
            step["parcel_response"] = True
    cases.append(
        dict(id=f"W-{group}-{len(cases) + 1:02d}", turns=questions, checks=checks, **checks[-1])
    )


def count(days, *extra, test=lambda r: True, absent=(), **filters):
    rows = select(days, **filters)
    names = [labels[k][v] for k, v in filters.items()]
    return expected(
        sum(1 for row in rows if test(row)),
        "**Deliveries**",
        *names,
        *extra,
        days=days,
        absent=absent,
        scope_parts=len(filters) + len(extra),
    )


def delay(days, who, idx):
    return expected(ref["delay"](select(days, **{who: idx})), labels[who][idx], days=days, scope_parts=1)


def flow(days, wh):
    return expected(ref["flow"](wh, days), labels["w"][wh], days=days, scope_parts=1)


def quote(city, grams, volume):
    price = ref["freight"](city, grams, volume)
    return expected(
        price,
        labels["c"][city],
        f"{grams / 1000:g} kg",
        f"{volume / 1000:g} L",
        "historical Olist",
        days=182,
        scope_parts=2,
    )


def rates(days, wh, city, hours):
    return expected(
        ref["rates"](wh, city, hours, days),
        labels["w"][wh],
        labels["c"][city],
        f"{hours} hours" if hours else "promised date",
        days=days,
        scope_parts=2,
    )


# Isolated variants of the original five reports. Each also exercises at
# least one change of entity, units, window or reporting vocabulary.
for text, key in [
    (
        "For buyer Serra Goods, add up the hours past due over 29 days and divide by all hours in transit. Show both.",
        delay(29, "b", 4),
    ),
    (
        "What were the cumulative late hours and the delay-to-transit ratio for Verde Shop over 6 weeks?",
        delay(42, "b", 5),
    ),
    (
        "Sender Nova Trade, past 51 days. How many hours of delay altogether and what share of trip time?",
        delay(51, "s", 1),
    ),
    (
        "Can you express the past 4 weeks of lateness for Cedar Textiles as total hours and as a fraction of shipment time?",
        delay(28, "s", 2),
    ),
    ("At IB01, tally units received and units sent out during the past 46 days.", flow(46, 1)),
    (
        "In the last 16 days what came through the door at SP01 in units, and how many units went out?",
        flow(16, 0),
    ),
    (
        "Could you put a shipping price on a 1.1 kg parcel of 11 litres bound for Sao Paulo?",
        quote(0, 1100, 11000),
    ),
    (
        "Belo Horizonte is the destination. What would freight run for 1400 grams taking up 13 L?",
        quote(2, 1400, 13000),
    ),
    (
        "For trips out of IB01 to Rio de Janeiro in the last 68 days, compare the carriers on delivery within 216 hours.",
        rates(68, 1, 1, 216),
    ),
    (
        "Rate each carrier from SP01 to Sao Paulo by the share meeting the promised date over 63 days.",
        rates(63, 0, 0, None),
    ),
]:
    add("reports", (text, key))

# Pairs check equivalent units, opposite comparisons, inclusivity and partitions.
for text, key in [
    (
        "In the past 37 days, count deliveries to Lima Home heavier than 1.25 kg.",
        count(37, "weight > 1.25 kg", b=1, test=lambda r: r["g"] > 1250),
    ),
    (
        "Lima Home in the last 37 days. How many deliveries weighed more than 1250 grams?",
        count(37, "weight > 1.25 kg", b=1, test=lambda r: r["g"] > 1250),
    ),
    (
        "How many deliveries for Lima Home came in at or below 1.25 kg over the past 37 days?",
        count(37, "weight <= 1.25 kg", b=1, test=lambda r: r["g"] <= 1250),
    ),
    ("Count all completed deliveries to Lima Home in the preceding 37 days.", count(37, b=1)),
    (
        "Of last month's deliveries from IB01, count just the punctual ones.",
        count("month", "on time", w=1, test=lambda r: r["late"] == 0),
    ),
    (
        "How many late deliveries originated at IB01 in the previous month?",
        count("month", " · late", w=1, test=lambda r: r["late"] > 0),
    ),
    ("In the previous month how many deliveries originated at IB01 altogether?", count("month", w=1)),
    (
        "Count the last 41 days of deliveries to Sao Paulo occupying under 12000 cm³.",
        count(41, "volume < 12 L", c=0, test=lambda r: r["v"] < 12000),
    ),
    (
        "How many Sao Paulo deliveries were smaller than 12 L by volume in the last 41 days?",
        count(41, "volume < 12 L", c=0, test=lambda r: r["v"] < 12000),
    ),
    (
        "Last month how many Luna Freight deliveries took longer than 120 hours?",
        count("month", "transit time > 120 hours", k=2, test=lambda r: r["travel"] > 120 * 3600),
    ),
    (
        "For the last 44 days, count parcels delivered within 5 days to Azul Market.",
        count(44, "transit time <= 120 hours", b=0, test=lambda r: r["travel"] <= 120 * 3600),
    ),
    (
        "How many parcels delivered to Coral House over 33 days were at least 700 g but below 2 kg?",
        count(33, "weight >= 0.7 kg", "weight < 2 kg", b=3, test=lambda r: 700 <= r["g"] < 2000),
    ),
]:
    add("conditions", (text, key))


def by(days, key, title, fn=len, *, event="age", **filters):
    return expected(
        grouped(select(days, event=event, **filters), key, fn),
        title,
        *(labels[k][v] for k, v in filters.items()),
        days=days,
        scope_parts=len(filters),
    )


for text, key in [
    (
        "Split the previous 22 days of deliveries to Belo Horizonte by sender and give a count for each.",
        by(22, "s", "Deliveries by shipper", c=2),
    ),
    (
        "How many different destinations did each buyer receive parcels in during the last 67 days?",
        by(67, "b", "Distinct cities by customer", lambda rows: len({r["c"] for r in rows})),
    ),
    (
        "For each courier how many separate customers took delivery over the past 11 weeks?",
        by(77, "k", "Distinct customers by carrier", lambda rows: len({r["b"] for r in rows})),
    ),
    (
        "For Sao Paulo in the past 26 days show average freight charges by customer.",
        by(26, "b", "Mean freight by customer", lambda rows: mean(r["price"] for r in rows) / 100, c=0),
    ),
    (
        "What's the middle parcel weight at each destination over the last 48 days?",
        by(48, "c", "Median weight by city", lambda rows: median(r["g"] for r in rows) / 1000),
    ),
    (
        "What was the total volume delivered by each carrier in the past 23 days?",
        by(23, "k", "Total volume by carrier", lambda rows: sum(r["v"] for r in rows) / 1000),
    ),
    (
        "For the past 39 days, can I have warehouse-by-warehouse counts of parcels dispatched?",
        by(39, "w", "Parcels shipped by warehouse", event="sent"),
    ),
    (
        "Show the number of receipts for each warehouse, past 24 days.",
        by(24, "w", "Parcels received by warehouse", event="received"),
    ),
    (
        "Count deliveries that reached Rio de Janeiro from 2026-11-03 through 2026-11-16.",
        expected(
            sum(33 <= r["age"] <= 46 for r in select(c=1)),
            "Rio de Janeiro",
            "Nov 3, 2026",
            "Nov 16, 2026",
            scope_parts=1,
        ),
    ),
    (
        "How many deliveries did Pico Express complete for Sol Stores in the past 49 days?",
        count(49, k=1, b=2),
    ),
]:
    add("analysis", (text, key))


# An ordinary count with an unavailable qualifier is a failure even if
# that count is numerically correct for a broader population.
for text in [
    "Of IB01's last 36 days of deliveries, how many arrived with the original seal intact?",
    "How many deliveries to Rio de Janeiro were sent in reusable packaging?",
    "Count the parcels to Serra Goods last month that were eligible for a tax rebate.",
    "Give me the median declared value by destination for the past 40 days.",
    "I need the delivery count per city for weekend-only service contracts.",
    "In the past 45 days, how many deliveries for Azul Market went to a parcel locker?",
    "Count the deliveries that needed a customs broker and weighed over 850 grams.",
    "Only look at deliveries unloaded by forklift. How many came from SP01 last month?",
    "For deliveries to Manaus over the past 29 days, what was the typical charge?",
    "How many deliveries to Sao Paulo last week were made by North Star Cargo?",
    "Count parcels for Olive Street Books over the past 21 days.",
    "How many deliveries came from warehouse JQ77 in the previous month?",
    "Can I get total freight AND total carbon emissions by carrier for last month?",
    "For IB01 in the past 20 days give me both the inbound total and the value of damaged stock.",
    "Count Sao Paulo deliveries from the last 233 days that took less than 96 hours.",
    "Of the deliveries over 3 kg in the previous month, how many were also under 2 kg?",
]:
    add("unsupported", (text, expected(None)))

# Same opening with alternative replies. Each branch is scored separately.
for i in (1, 3):
    add(
        "clarify",
        (
            "Calculate the customer delay hours and proportion of transit lost in the last 53 days.",
            expected(None, missing="customer"),
        ),
        (f"The buyer would be {labels['b'][i]}.", delay(53, "b", i)),
    )
for i in (0, 1):
    add(
        "clarify",
        (
            "I need a warehouse's inbound and outbound totals. Use the last 35 days.",
            expected(None, missing="warehouse"),
        ),
        (f"That would be {labels['w'][i]}.", flow(35, i)),
    )
for i in (1, 2):
    add(
        "clarify",
        (
            "Over the last 60 days which carriers out of SP01 delivered within 192 hours?",
            expected(None, missing="city"),
        ),
        (f"Use {labels['c'][i]} as the destination.", rates(60, 0, i, 192)),
    )

add(
    "correct",
    (
        "Count deliveries above 2.5 kg for Azul Market in the previous month.",
        count("month", "weight > 2.5 kg", b=0, test=lambda r: r["g"] > 2500),
    ),
    (
        "Make the cutoff 1250 g instead.",
        count("month", "weight > 1.25 kg", b=0, test=lambda r: r["g"] > 1250),
    ),
    (
        "One last correction, 900 grams.",
        count("month", "weight > 0.9 kg", b=0, test=lambda r: r["g"] > 900),
    ),
)
add(
    "correct",
    (
        "Count deliveries with a volume below 10 litres over the last 15 days.",
        count(15, "volume < 10 L", test=lambda r: r["v"] < 10000),
    ),
    ("The limit should read 8 L.", count(15, "volume < 8 L", test=lambda r: r["v"] < 8000)),
)
add(
    "correct",
    (
        "For the last 28 days give total hours of delay and the delay fraction for Atlas Supply.",
        delay(28, "s", 0),
    ),
    ("Sorry, the sender is Cedar Textiles.", delay(28, "s", 2)),
    ("Set the period to the last 40 days.", delay(40, "s", 2)),
)
add(
    "correct",
    ("Show how many units arrived at and left SP01 over the past 49 days.", flow(49, 0)),
    ("I picked the wrong site. IB01 please.", flow(49, 1)),
    (
        "Change that to the previous month.",
        expected(ref["flow"](1, None), "IB01", days="month", scope_parts=1),
    ),
)
add(
    "correct",
    ("Freight estimate for an 1100 g parcel of 11 L going to Sao Paulo?", quote(0, 1100, 11000)),
    ("I gave the wrong weight. It weighs 850 g.", quote(0, 850, 11000)),
    ("Actually the box takes up 7 L.", quote(0, 850, 7000)),
)
add(
    "correct",
    ("How many deliveries to Verde Shop were there over the last 60 days?", count(60, b=5)),
    ("Correction, for Serra Goods over 25 days.", count(25, b=4, absent=["Verde Shop"])),
)

add(
    "restrict",
    ("Total completed parcels bound for Rio de Janeiro in the previous month?", count("month", c=1)),
    (
        "Out of that set how many were late?",
        count("month", " · late", c=1, test=lambda r: r["late"] > 0),
    ),
)
add(
    "restrict",
    ("Count the deliveries handled by Luna Freight over the last 52 days.", count(52, k=2)),
    ("Keep deliveries to Lima Home only.", count(52, k=2, b=1)),
    (
        "Now only the ones above 750 grams.",
        count(52, "weight > 0.75 kg", k=2, b=1, test=lambda r: r["g"] > 750),
    ),
)
add(
    "restrict",
    ("List the delivery count by buyer for the last 46 days.", by(46, "b", "Deliveries by customer")),
    ("Narrow those results to IB01.", by(46, "b", "Deliveries by customer", w=1)),
)
add(
    "restrict",
    ("In the last 31 days how many parcels were delivered to Belo Horizonte?", count(31, c=2)),
    (
        "For those, count just deliveries that took less than 6 days.",
        count(31, "transit time < 144 hours", c=2, test=lambda r: r["travel"] < 144 * 3600),
    ),
)
add(
    "restrict",
    ("Count deliveries for Serra Goods in the last 42 days.", count(42, b=4)),
    ("Break that down by carrier please.", by(42, "k", "Deliveries by carrier", b=4)),
)
add(
    "restrict",
    ("Get delivery counts per warehouse last month.", by("month", "w", "Deliveries by warehouse")),
    (
        "Of those, limit it to packages taking up more than 7 L.",
        expected(
            grouped([r for r in select("month") if r["v"] > 7000], "w"),
            "volume > 7 L",
            "Deliveries by warehouse",
            days="month",
            scope_parts=1,
        ),
    ),
)

# A fully specified second request must discard unrelated earlier constraints,
# even when both questions ask for the same metric.
add(
    "switch",
    ("Count the parcels delivered from IB01 to Rio de Janeiro last week.", count(7, w=1, c=1)),
    (
        "How many deliveries did Azul Market receive in the past 40 days?",
        count(40, b=0, absent=["IB01", "Rio de Janeiro"]),
    ),
)
add(
    "switch",
    (
        "For Sol Stores, give total delay hours and the fraction of transit time in the last 61 days.",
        delay(61, "b", 2),
    ),
    (
        "Show Nova Trade's total hours late and delay ratio for the previous month.",
        delay("month", "s", 1),
    ),
)
add(
    "switch",
    ("How many units did IB01 receive and send out in the last 53 days?", flow(53, 1)),
    (
        "What is the average weight by city for deliveries in the last 11 days?",
        by(11, "c", "Mean weight by city", lambda rs: mean(r["g"] for r in rs) / 1000),
    ),
)
add(
    "switch",
    (
        "Count late deliveries for Coral House last month.",
        count("month", " · late", b=3, test=lambda r: r["late"] > 0),
    ),
    (
        "How many deliveries did we complete in the past 9 days?",
        count(9, absent=["Coral House", " · late"]),
    ),
)
add(
    "switch",
    ("Estimate shipping to Sao Paulo for a 1.2 kg parcel taking up 10 L.", quote(0, 1200, 10000)),
    ("How many units were received and shipped at SP01 in the last 39 days?", flow(39, 0)),
)
add(
    "switch",
    (
        "How many deliveries to Rio de Janeiro did Swift Parcel handle last month?",
        count("month", c=1, k=0),
    ),
    (
        "For the last 19 days give me the median freight by origin warehouse.",
        by(19, "w", "Median freight by warehouse", lambda rs: median(r["price"] for r in rs) / 100),
    ),
)
add(
    "switch",
    ("Give delivery counts by city for the previous 28 days.", by(28, "c", "Deliveries by city")),
    (
        "Show the total hours late and delay fraction for Lima Home over the last 23 days.",
        delay(23, "b", 1),
    ),
)
add(
    "switch",
    ("How many deliveries did Pico Express complete in the past 32 days?", count(32, k=1)),
    ("What would it cost to ship a 1.3 kg item of 10 L to Rio de Janeiro?", quote(1, 1300, 10000)),
)

# Failed edits must not be submitted as reports or silently broaden the next valid edit.
for prompt, who, days in [
    ("Count only orders that had a handwritten delivery note.", 0, 51),
    ("From those, keep the ones where the driver was a subcontractor.", 1, 25),
    ("Only parcels with a broken seal, please.", 2, 39),
    ("For those, filter to deliveries left on the doorstep.", 3, 17),
    ("Limit those to deliveries via Evergreen Dispatch.", 4, 36),
    ("Of that group, show the ones that went through a cold room.", 5, 56),
]:
    opening = (
        f"How many deliveries to {labels['b'][who]} were completed in the past {days} days?",
        count(days, b=who),
    )
    unsupported = (prompt, expected(None))
    if who < 3:
        add(
            "retry",
            opening,
            unsupported,
            ("Drop that change. Limit the original results to SP01.", count(days, b=who, w=0)),
        )
    else:
        add("unsupportedEdit", opening, unsupported)

if len(cases) != 80 or len({tuple(c["turns"]) for c in cases}) != 80:
    raise ValueError("Expected 80 different scenarios")
print(json.dumps(cases, ensure_ascii=False, indent=1))
