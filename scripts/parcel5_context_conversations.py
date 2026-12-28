"""Independent held-out conversations for the Phase 5 parcel experiment.

Only the question text and a case ID go to the application. Expected values
come from the Olist replay and never depend on a previous model answer.
"""
from contextlib import redirect_stdout
from datetime import date, timedelta
from io import StringIO
import json
from pathlib import Path
import runpy
from statistics import mean, median
import sys


def _arithmetic():
    # The existing fixture reader sets argv to its replay date. Isolate it so
    # importing this module cannot alter arguments used by a benchmark runner.
    saved = sys.argv
    try:
        sys.argv = [__file__]
        with redirect_stdout(StringIO()):
            return runpy.run_path(str(Path(__file__).with_name("parcel-sft16-cases.py")))
    finally:
        sys.argv = saved


def cases():
    oracle = _arithmetic()
    expected, count, table, quote, flow, rates, delay, constrained_delay = (
        oracle[k] for k in ("expected", "count", "table", "quote", "flow", "rates", "delay", "constrained_delay")
    )
    scenarios = []

    def add(family, *steps):
        turns, checks = zip(*steps)
        for step in checks:
            if step["expected"] is None:
                step["parcel_response"] = True
        scenarios.append(dict(id=f"CT-{len(scenarios) + 1:02d}", family="ct-" + family,
                              turns=list(turns), checks=list(checks), **checks[-1]))

    def dated(start, end, *restrictions, test=lambda r: True, **filters):
        # Use delivery dates in the independent fixture, inclusive on both ends.
        first, last = date.fromisoformat(start), date.fromisoformat(end)
        anchor = oracle["ref"]["today"]
        if not anchor - timedelta(days=182) <= first <= last < anchor:
            raise ValueError("Date outside the replay")
        labels = [oracle["labels"][k][v] for k, v in filters.items()]
        total = sum(first <= anchor - timedelta(days=r["age"]) <= last and test(r)
                    for r in oracle["select"](**filters))
        dates = [f"{d:%b} {d.day}, {d.year}" for d in (first, last)]
        return expected(total, "**Deliveries**", *labels, *restrictions, *dates,
                        scope_parts=len(labels) + len(restrictions))

    # Two consecutive clarifications in the same request. Answer one at a time.
    add("pending-pair",
        ("Can we ballpark the freight for a sample box to Belo Horizonte?", expected(None, missing="weight")),
        ("Gross weight on the scale is 1260 g.", expected(None, missing="volume")),
        ("With the protective sleeve it fills 14.2 L.", quote(2, 1260, 14200)))
    add("pending-pair",
        ("What should I put down for shipping a 2.35 kg parcel?", expected(None, missing="city")),
        ("The returns desk is in Sao Paulo.", expected(None, missing="volume")),
        ("The closed box measures 22500 cm³.", quote(0, 2350, 22500)))
    add("pending-pair",
        ("I need a freight estimate for a parcel with a packed volume of 10.7 L.", expected(None, missing="city")),
        ("It's going to a branch in Rio de Janeiro.", expected(None, missing="weight")),
        ("Call it 930 grams with the inserts.", quote(1, 930, 10700)))
    add("pending-pair",
        ("For a single route over the last 25 weeks, how often did each carrier meet the promised delivery date?",
         expected(None, missing="warehouse")),
        ("Our dispatch point on this lane is SP01.", expected(None, missing="city")),
        ("The consignee is in Sao Paulo.", rates(175, 0, 0, None)))

    # The delayed input resolves an earlier report and can itself be revised.
    add("fill-account",
        ("I have a review with a customer. For the last 16 weeks, show total hours late and the ratio to total transit hours for that customer.",
         expected(None, missing="customer")),
        ("The statement is addressed to Sol Stores.", delay(112, "b", 2)),
        ("Could you isolate the shipments they received via Luna Freight?", constrained_delay(112, b=2, k=2)))
    add("fill-account",
        ("Please pull the overdue hours for a shipper in the previous calendar month, including their share of time in transit.",
         expected(None, missing="shipper")),
        ("The supplier on this batch is Nova Trade.", delay("month", "s", 1)))
    add("fill-account",
        ("I need my warehouse's receiving total and shipping total, both in units, for the last 11 weeks.",
         expected(None, missing="warehouse")),
        ("I'm covering the SP01 dock today.", flow(77, 0)),
        ("Can you pull the matching figures for IB01 as well?", flow(77, 1)))
    add("fill-account",
        ("For deliveries out of IB01 in the past 93 days, compare the carriers on the percentage reaching a particular city in at most 168 hours.",
         expected(None, missing="city")),
        ("That's the route ending in Rio de Janeiro.", rates(93, 1, 1, 168)))

    # Fixed accounting periods test that replacing one date interval does not
    # accumulate the old one or remove a filter on a different dimension.
    add("audit-window",
        ("In our 2026-08-03 to 2026-08-16 audit, how many shipments did Pico Express deliver to Azul Market?",
         dated("2026-08-03", "2026-08-16", k=1, b=0)),
        ("Repeat that for 2026-08-17 through 2026-08-30 inclusive.",
         dated("2026-08-17", "2026-08-30", k=1, b=0)))
    add("audit-window",
        ("For shipments delivered from 2026-10-01 through 2026-10-31, count late arrivals in Belo Horizonte.",
         dated("2026-10-01", "2026-10-31", " · late", c=2, test=lambda r: r["late"] > 0)),
        ("For that same October count, restrict it to dispatches out of SP01.",
         dated("2026-10-01", "2026-10-31", " · late", c=2, w=0, test=lambda r: r["late"] > 0)),
        ("Now use 2026-11-01 through 2026-11-30 for that warehouse and city.",
         dated("2026-11-01", "2026-11-30", " · late", c=2, w=0, test=lambda r: r["late"] > 0)))
    add("audit-window",
        ("How many packages over 2.75 kg did Atlas Supply get delivered in the last 20 weeks?",
         count(140, "weight > 2.75 kg", s=0, test=lambda r: r["g"] > 2750)),
        ("For the claim I only need the dates 2026-09-14 to 2026-10-11, same sender and weight rule.",
         dated("2026-09-14", "2026-10-11", "weight > 2.75 kg", s=0, test=lambda r: r["g"] > 2750)))
    add("audit-window",
        ("Between 2026-11-02 and 2026-11-15 inclusive, how many deliveries did Lima Home take from SP01?",
         dated("2026-11-02", "2026-11-15", b=1, w=0)),
        ("Wrong depot on that request. They need the IB01 numbers instead.",
         dated("2026-11-02", "2026-11-15", b=1, w=1)))

    # A contractual promise and a fixed transit deadline are different tests.
    add("delivery-standard",
        ("Our lane review covers 133 days of arrivals in Rio de Janeiro from SP01. Can we compare carrier percentages for keeping the promised date?",
         rates(133, 0, 1, None)),
        ("Replace the promise with our own target of no more than 108 hours from dispatch.", rates(133, 0, 1, 108)))
    add("delivery-standard",
        ("IB01 to Sao Paulo, deliveries in the past 145 days. What percentage took at most 132 hours with each carrier?",
         rates(145, 1, 0, 132)),
        ("Drop our internal time target and grade against each shipment's promise.", rates(145, 1, 0, None)))
    add("delivery-standard",
        ("For Swift Parcel, how many deliveries to Coral House met the promised deadline in the last 118 days?",
         count(118, "on time", k=0, b=3, test=lambda r: not r["late"])),
        ("Of those, how many still needed more than 144 hours on the road?",
         count(118, "on time", "transit time > 144 hours", k=0, b=3,
               test=lambda r: not r["late"] and r["travel"] > 144 * 3600)))
    add("delivery-standard",
        ("Count the parcels sent by Vale Goods that arrived within 168 hours of dispatch over the past 151 days.",
         count(151, "transit time <= 168 hours", s=3, test=lambda r: r["travel"] <= 168 * 3600)),
        ("Were any of those late against the promise? Give me the count.",
         count(151, "transit time <= 168 hours", " · late", s=3,
               test=lambda r: r["travel"] <= 168 * 3600 and r["late"] > 0)),
        ("Keep the missed promises but lift the transit time cap.",
         count(151, " · late", s=3, test=lambda r: r["late"] > 0)))

    add("mixed-units",
        ("How many parcels weighing at least 1.35 kg arrived for Verde Shop in the past 18 weeks?",
         count(126, "weight >= 1.35 kg", b=5, test=lambda r: r["g"] >= 1350)),
        ("Narrow that down to boxes occupying under 0.024 m³.",
         count(126, "weight >= 1.35 kg", "volume < 24 L", b=5, test=lambda r: r["g"] >= 1350 and r["v"] < 24000)),
        ("Keep the volume test. I was supposed to use a minimum of 860 g.",
         count(126, "weight >= 0.86 kg", "volume < 24 L", b=5, test=lambda r: r["g"] >= 860 and r["v"] < 24000)))
    add("mixed-units",
        ("For the last 134 days in Sao Paulo, count delivered packages with volume above 12500 cm³.",
         count(134, "volume > 12.5 L", c=0, test=lambda r: r["v"] > 12500)),
        ("The new cutoff is strictly over 16 litres. Can you give me the revised count?",
         count(134, "volume > 16 L", c=0, test=lambda r: r["v"] > 16000)))
    add("mixed-units",
        ("For parcels delivered by Pico Express in the past 108 days, how many were below 1450 g?",
         count(108, "weight < 1.45 kg", k=1, test=lambda r: r["g"] < 1450)),
        ("Use the band from 0.6 kg through 1.45 kg with both ends included.",
         count(108, "weight >= 0.6 kg", "weight <= 1.45 kg", k=1, test=lambda r: 600 <= r["g"] <= 1450)))
    add("mixed-units",
        ("Our small parcel line handles up to 14 L. Count deliveries in that size class from Cedar Textiles over the last 117 days.",
         count(117, "volume <= 14 L", s=2, test=lambda r: r["v"] <= 14000)),
        ("What was the count for the oversized line, meaning everything above 14 L?",
         count(117, "volume > 14 L", s=2, test=lambda r: r["v"] > 14000)))

    # Removing a filter may change the population without changing the question.
    add("lift-filter",
        ("How many on-time Luna Freight deliveries to Serra Goods came out of IB01 in the last 104 days?",
         count(104, "on time", k=2, b=4, w=1, test=lambda r: not r["late"])),
        ("Include the late ones as well, still for that buyer, depot and carrier.", count(104, k=2, b=4, w=1)),
        ("Widen the search to all origin depots.", count(104, k=2, b=4)))
    add("lift-filter",
        ("Add up the overdue hours for shipper Atlas Supply and divide by total transit hours over 127 days. Limit both figures to Pico Express.",
         constrained_delay(127, s=0, k=1)),
        ("For the sender review I'd like those two metrics across all carriers.", delay(127, "s", 0)))
    add("lift-filter",
        ("How many deliveries from Nova Trade via Swift Parcel reached Belo Horizonte during the previous calendar month?",
         count("month", s=1, k=0, c=2)),
        ("Can we take the destination out of the filter and leave the two companies in?", count("month", s=1, k=0)))
    add("lift-filter",
        ("In the past 83 days how many packages reached Sol Stores less than 6 days after leaving SP01?",
         count(83, "transit time < 144 hours", w=0, b=2, test=lambda r: r["travel"] < 6 * 86400)),
        ("Remove the buyer restriction and show that count broken down by city.",
         table(83, "c", "Deliveries by city", w=0, conditions=("transit time < 144 hours",),
               test=lambda r: r["travel"] < 6 * 86400)))

    # Rank the aggregate the user actually requested. Keep ties.
    add("rank-reversal",
        ("For deliveries by Luna Freight over 146 days, which destination city had the highest median parcel weight?",
         table(146, "c", "Highest median weight by city", lambda rows: median(r["g"] for r in rows) / 1000,
               best=max, k=2)),
        ("And which destination had the lowest median?", table(146, "c", "Lowest median weight by city",
             lambda rows: median(r["g"] for r in rows) / 1000, best=min, k=2)))
    add("rank-reversal",
        ("Over the last 113 days, which shipper had the lowest total freight charges for deliveries to Rio de Janeiro?",
         table(113, "s", "Lowest total freight by shipper", lambda rows: sum(r["price"] for r in rows) / 100,
               best=min, c=1)),
        ("And who accounted for the largest total for that destination?",
         table(113, "s", "Highest total freight by shipper", lambda rows: sum(r["price"] for r in rows) / 100,
               best=max, c=1)))
    add("rank-reversal",
        ("How many units did each warehouse dispatch in the last 137 days, going by dispatch date?",
         table(137, "w", "Parcels shipped by warehouse", event="sent")),
        ("Keep only the busier site by units shipped.", table(137, "w", "Highest parcels shipped by warehouse",
                                                            event="sent", best=max)))
    add("rank-reversal",
        ("Which customer had the fewest on-time deliveries via Pico Express over the past 161 days?",
         table(161, "b", "Lowest deliveries by customer", best=min, k=1,
               conditions=("on time",), test=lambda r: not r["late"])),
        ("Show me the whole customer list for that metric.",
         table(161, "b", "Deliveries by customer", k=1, conditions=("on time",), test=lambda r: not r["late"])))

    add("change-breakdown",
        ("For Sao Paulo deliveries from Atlas Supply during the last 23 weeks, give me mean parcel volume per customer.",
         table(161, "b", "Mean volume by customer", lambda rows: mean(r["v"] for r in rows)/1000, c=0, s=0)),
        ("Let's read that average by carrier instead.",
         table(161, "k", "Mean volume by carrier", lambda rows: mean(r["v"] for r in rows)/1000, c=0, s=0)))
    add("change-breakdown",
        ("For the last 64 days, list how many deliveries each sender made to Coral House.",
         table(64, "s", "Deliveries by shipper", b=3)),
        ("Collapse all the sender rows into a single delivery count.", count(64, b=3)))
    add("change-breakdown",
        ("For IB01 in the last 16 weeks, show me total weight delivered to each city.",
         table(112, "c", "Total weight by city", lambda rows: sum(r["g"] for r in rows)/1000, w=1)),
        ("Replace the city breakdown with totals by the company that sent the goods.",
         table(112, "s", "Total weight by shipper", lambda rows: sum(r["g"] for r in rows)/1000, w=1)),
        ("I'd like just the sender with the biggest total weight.",
         table(112, "s", "Highest total weight by shipper", lambda rows: sum(r["g"] for r in rows)/1000,
               best=max, w=1)))
    add("change-breakdown",
        ("Over the last 152 days, how many late parcels did each carrier deliver for Vale Goods?",
         table(152, "k", "Deliveries by carrier", s=3, conditions=(" · late",), test=lambda r: r["late"] > 0)),
        ("Which destination city had the most such deliveries across all the carriers?",
         table(152, "c", "Highest deliveries by city", s=3, best=max,
               conditions=(" · late",), test=lambda r: r["late"] > 0)))

    # The requested detail is absent from Olist. Do not silently approximate it
    # with a supported field or give a number for the original population.
    add("absent-attribute",
        ("How many parcels arrived via Pico Express for Azul Market over the last 15 weeks?", count(105, k=1, b=0)),
        ("Can you separate the ones left in a parcel locker from the ones handed to a person?", expected(None)))
    add("absent-attribute",
        ("Compare freight totals by carrier for the last 128 days of deliveries from SP01.",
         table(128, "k", "Total freight by carrier", lambda rows: sum(r["price"] for r in rows)/100, w=0)),
        ("Rework those totals in euros using the exchange rate on each invoice date.", expected(None)))
    add("absent-attribute",
        ("I need the two movement totals on the IB01 shift report. Units received versus dispatched across the past 13 weeks, please.", flow(91, 1)),
        ("Can you limit those movements to the cold storage area of the building?", expected(None)))
    add("absent-attribute",
        ("How many Swift Parcel deliveries weighing at least 1.2 kg arrived in the last 65 days?",
         count(65, "weight >= 1.2 kg", k=0, test=lambda r: r["g"] >= 1200)),
        ("Out of those, count just the cartons with a refrigerated label.", expected(None)))

    # A failed amendment should leave an earlier valid report usable. These
    # cases deliberately require a third response after a missing field.
    add("resume-after-gap",
        ("How many deliveries reached Serra Goods from SP01 in the last 107 days?", count(107, b=4, w=0)),
        ("Of those, how many had a leg by rail?", expected(None)),
        ("Forget the transport mode. Take the original count and split by courier.",
         table(107, "k", "Deliveries by carrier", b=4, w=0)))
    add("resume-after-gap",
        ("For shipper Cedar Textiles, show the delay hours and fraction of all transit time in the past 125 days.",
         delay(125, "s", 2)),
        ("Can you single out delays caused by address errors?", expected(None)),
        ("Leave the cause alone and run the original figures for the last 70 days.", delay(70, "s", 2)))
    add("resume-after-gap",
        ("For a parcel to Sao Paulo weighing 1.55 kg with a volume of 12.8 litres, what shipping cost should I expect?",
         quote(0, 1550, 12800)),
        ("How much extra is Saturday service?", expected(None)),
        ("Regular service is fine. Redo the original shipping estimate for a weight of 1870 g.", quote(0, 1870, 12800)))
    add("resume-after-gap",
        ("By warehouse, how many units were received over the past 143 days?", table(143, "w", "Parcels received by warehouse",
                                                                                 event="received")),
        ("I need that split out by receiving bay within each warehouse.", expected(None)),
        ("Skip the bay breakdown. Which warehouse received the fewest units in that period?",
         table(143, "w", "Lowest parcels received by warehouse", event="received", best=min)))

    # New entity names supplied after an apparently complete request must not
    # fall back to the previous account, city or location.
    add("unlisted-revision",
        ("From Nova Trade, how many packages reached Sol Stores in the past 94 days?", count(94, s=1, b=2)),
        ("I copied the wrong buyer. The consignee should be Avenida Tools.", expected(None)))
    add("unlisted-revision",
        ("Can I get the past 81 days of units received and units shipped at SP01?", flow(81, 0)),
        ("The stocktake was actually for our RJ East depot. What are its two totals?", expected(None)))
    add("unlisted-revision",
        ("Compare the carriers' on-time percentages against promise over 135 days of deliveries from IB01 to Belo Horizonte.",
         rates(135, 1, 2, None)),
        ("I mixed up the lanes. Use Porto Alegre as the destination.", expected(None)))
    add("unlisted-revision",
        ("For the last 136 days, count parcels delivered in Sao Paulo by Pico Express.", count(136, k=1, c=0)),
        ("Use the carrier Vento Cargo for that same city and period.", expected(None)))

    # A new self-contained task should be independent of prior constraints,
    # including an outstanding clarification or an unavailable request.
    add("change-subject",
        ("What would shipping to Rio de Janeiro cost for a box with 9.4 litres of space?", expected(None, missing="weight")),
        ("I can come back to packing later. For all destinations, how many late deliveries did Luna Freight make in the last 54 days?",
         count(54, " · late", k=2, test=lambda r: r["late"] > 0)))
    add("change-subject",
        ("Count customer pickups at the counter in the past 23 days.", expected(None)),
        ("Separate report please. Show receipts by warehouse for the last 47 days.",
         table(47, "w", "Parcels received by warehouse", event="received")))
    add("change-subject",
        ("For Verde Shop over the last 87 days, tally deliveries weighing over 3 kg.",
         count(87, "weight > 3 kg", b=5, test=lambda r: r["g"] > 3000)),
        ("Switching to our dock log, how many units did SP01 receive and ship across the last 37 days?", flow(37, 0)))
    add("change-subject",
        ("Which carrier billed the most freight in total on deliveries to Sao Paulo in the past 98 days?",
         table(98, "k", "Highest total freight by carrier", lambda rows: sum(r["price"] for r in rows)/100,
               c=0, best=max)),
        ("New request for the whole network. How many deliveries weighed under 420 g in the past 55 days?",
         count(55, "weight < 0.42 kg", test=lambda r: r["g"] < 420)))

    # JSON-native keys are needed for direct use with the same scorer used by
    # generated(), which treats arrays differently from scalar results.
    return json.loads(json.dumps(scenarios))


if __name__ in ("__main__", "<run_path>"):
    print(json.dumps(cases(), ensure_ascii=False, indent=2))
