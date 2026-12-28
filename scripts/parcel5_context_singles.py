"""Independent single-turn Olist holdout for Phase 5.

Only the benchmark reads this module. Reference values use replay rows and the
same reporting calendar as the earlier independent arithmetic oracle. Family
labels keep related requests together when resampling.
"""

from contextlib import redirect_stdout
from datetime import date, timedelta
from io import StringIO
import json
from pathlib import Path
import runpy
from statistics import mean, median
import sys


def _reference():
    # The older standalone scripts set sys.argv to pass their replay date.
    saved = sys.argv
    try:
        sys.argv = [__file__]
        with redirect_stdout(StringIO()):
            return runpy.run_path(str(Path(__file__).with_name("parcel-sft16-cases.py")))
    finally:
        sys.argv = saved


def cases():
    oracle = _reference()
    expected, count, table, quote, rates, flow, constrained_delay = (
        oracle[k] for k in ("expected", "count", "table", "quote", "rates", "flow", "constrained_delay")
    )
    result = []

    def add(family, text, key):
        if key["expected"] is None:
            key["parcel_response"] = True
        result.append(dict(family="single-" + family, turns=[text], checks=[key], **key))

    def interval(start, end, event, title):
        # Apply both inclusive calendar limits to the date of the requested event.
        first, last = map(date.fromisoformat, (start, end))
        today = oracle["ref"]["today"]
        if not today - timedelta(days=182) <= first <= last < today:
            raise ValueError("Date interval outside the Olist replay")
        rows = [r for r in oracle["ref"]["rows"]
                if first <= today - timedelta(days=r[event]) <= last]
        values = oracle["grouped"](rows, "w")
        dates = [f"{day:%b} {day.day}, {day.year}" for day in (first, last)]
        return expected(values, title, *dates, scope_parts=0)

    add("packing",
        "Our envelope limit is 350 g, including the envelope. How many deliveries to Verde Shop "
        "in the last 12 weeks weighed no more than that?",
        count(84, "weight <= 0.35 kg", b=5, test=lambda r: r["g"] <= 350))
    add("packing",
        "For the weight band starting at 600 grams and ending just below 1.2 kg, how many "
        "packages did Pico Express deliver last month?",
        count("month", "weight >= 0.6 kg", "weight < 1.2 kg", k=1,
              test=lambda r: 600 <= r["g"] < 1200))
    add("packing",
        "Anything above 3 kg goes on a separate cart. How many such parcels were delivered "
        "per destination city in the last 26 days?",
        table(26, "c", "Deliveries by city", conditions=("weight > 3 kg",),
              test=lambda r: r["g"] > 3000))
    add("packing",
        "For each destination city over the last 26 days, how many deliveries needed "
        "a second person to lift the package?",
        expected(None))

    add("bills",
        "I need one freight subtotal per buyer for Nova Trade deliveries over the last 10 weeks. "
        "Leave out anything under 500 g.",
        table(70, "b", "Total freight by customer", lambda rows: sum(r["price"] for r in rows) / 100,
              s=1, conditions=("weight >= 0.5 kg",), test=lambda r: r["g"] >= 500))
    add("bills",
        "What's the mean freight per parcel at each origin warehouse for on-time deliveries "
        "in the last 44 days?",
        table(44, "w", "Mean freight by warehouse", lambda rows: mean(r["price"] for r in rows) / 100,
              conditions=("on time",), test=lambda r: not r["late"]))
    add("bills",
        "Which carrier had the smallest median freight charge on deliveries for Coral House "
        "during the previous calendar month?",
        table("month", "k", "Lowest median freight by carrier", lambda rows: median(r["price"] for r in rows) / 100,
              b=3, best=min))
    add("bills",
        "Coral House wants last month's freight charges by carrier after deducting the "
        "credits we issued for damaged goods. What are the totals?",
        expected(None))

    # Keep a transit standard distinct from a promise even for the same service.
    add("timing",
        "Sol Stores allows 15 days in transit. Of the deliveries it received from IB01 "
        "in the last 16 weeks, how many took longer than that?",
        count(112, "transit time > 360 hours", b=2, w=1, test=lambda r: r["travel"] > 360 * 3600))
    add("timing",
        "How many deliveries to Sol Stores from IB01 over the past 16 weeks arrived "
        "after the date we promised the customer?",
        count(112, " · late", b=2, w=1, test=lambda r: r["late"] > 0))
    add("timing",
        "Could we see the number delivered by the promised date despite taking over 15 days "
        "from dispatch? Use the last 16 weeks for IB01 to Sol Stores.",
        count(112, "on time", "transit time > 360 hours", b=2, w=1,
              test=lambda r: not r["late"] and r["travel"] > 360 * 3600))
    add("timing",
        "For deliveries in the last 16 weeks from IB01 to Sol Stores, how many missed "
        "the promised date even though transit took 15 days or less?",
        count(112, " · late", "transit time <= 360 hours", b=2, w=1,
              test=lambda r: r["late"] > 0 and r["travel"] <= 360 * 3600))

    add("carrier",
        "We're reviewing the SP01 to São Paulo route. Using the last 20 weeks of deliveries, "
        "what percentage did each carrier get there in 84 hours or less?",
        rates(140, 0, 0, 84))
    add("carrier",
        "On the SP01 to São Paulo route, how often did each courier keep the delivery date "
        "quoted to the buyer? Give percentages over the past 20 weeks.",
        rates(140, 0, 0, None))
    add("carrier",
        "A bid for the IB01 to Rio de Janeiro lane allows a maximum of 13 days from dispatch. "
        "What success rate would each courier have had on the past 150 days of deliveries?",
        rates(150, 1, 1, 312))
    add("carrier",
        "For the past 150 days on IB01 to Rio de Janeiro, what percentage of each courier's "
        "deliveries arrived on the first attempt?",
        expected(None))

    add("quotation",
        "The packed sample is 460 g and fills 3800 cm³. What would you allow for shipping "
        "one to São Paulo, based on what similar parcels cost us?",
        quote(0, 460, 3800))
    add("quotation",
        "A replacement part is going to Belo Horizonte. The label lists 3.4 kg and 0.028 m³. "
        "What's a reasonable freight estimate?",
        quote(2, 3400, 28000))
    add("quotation",
        "Planning a mailout to Rio de Janeiro. For a single 925 gram box with packed volume "
        "of 6.4 litres, roughly what should freight cost?",
        quote(1, 925, 6400))
    add("quotation",
        "Could you price shipping one 925 g parcel of 6.4 litres to Rio de Janeiro with "
        "the charge for collecting payment at the door included?",
        expected(None))

    add("movement",
        "My last 32 days of books for SP01 have two columns, units booked in and units shipped. "
        "Can you tell me what should be in each?",
        flow(32, 0))
    add("movement",
        "Looking at goods leaving our sites during the past 6 weeks, which warehouse "
        "dispatched the most units?",
        table(42, "w", "Highest parcels shipped by warehouse", best=max, event="sent"))
    add("movement",
        "We measure inbound workload at receipt. Which warehouse had the larger incoming unit "
        "count last month?",
        table("month", "w", "Highest parcels received by warehouse", best=max, event="received"))
    add("movement",
        "Show the units received at each warehouse last month, split between the day shift "
        "and the night shift.",
        expected(None))

    add("overdue",
        "Azul Market wants to know how many hours accrued beyond the delivery promise on "
        "its parcels handled by Swift Parcel over the last 15 weeks. What fraction of all "
        "transit hours did those hours represent?",
        constrained_delay(105, b=0, k=0))
    add("overdue",
        "For Vale Goods as sender, restrict this to the past 5 weeks of arrivals in Rio de Janeiro. "
        "What were the cumulative hours late and their percentage of total travel time?",
        constrained_delay(35, s=3, c=1))
    add("overdue",
        "How much of the time in transit was overdue for Atlas Supply parcels handled by "
        "Luna Freight last month? Give both the number of hours and the ratio.",
        constrained_delay("month", s=0, k=2))
    add("overdue",
        "On Atlas Supply consignments through Luna Freight last month, how many overdue hours "
        "were caused by a missed connection at a sorting hub?",
        expected(None))

    add("space",
        "We have some dense items. Among deliveries in the past 8 weeks, how many were "
        "at least 900 grams yet occupied less than 5 litres?",
        count(56, "weight >= 0.9 kg", "volume < 5 L", test=lambda r: r["g"] >= 900 and r["v"] < 5000))
    add("space",
        "For deliveries of 0.025 m³ or more, which carrier accounted for the greatest "
        "total weight during the past 12 weeks?",
        table(84, "k", "Highest total weight by carrier", lambda rows: sum(r["g"] for r in rows) / 1000,
              best=max, conditions=("volume >= 25 L",), test=lambda r: r["v"] >= 25000))
    add("space",
        "Break out the combined parcel volume by shipper for deliveries to Serra Goods "
        "weighing less than 1250 g over the last 90 days.",
        table(90, "s", "Total volume by shipper", lambda rows: sum(r["v"] for r in rows) / 1000,
              b=4, conditions=("weight < 1.25 kg",), test=lambda r: r["g"] < 1250))
    add("space",
        "For Serra Goods deliveries in the past 90 days, how much empty space was left "
        "inside the cartons from each shipper?",
        expected(None))

    add("reach",
        "Over the past seven days, how many different shippers did each courier deliver for in Belo Horizonte?",
        table(7, "k", "Distinct shippers by carrier", lambda rows: len({r["s"] for r in rows}), c=2))
    add("reach",
        "For each buyer, how many different carriers handled parcels delivered "
        "late in the last 28 days?",
        table(28, "b", "Distinct carriers by customer", lambda rows: len({r["k"] for r in rows}),
              conditions=(" · late",), test=lambda r: r["late"] > 0))
    add("reach",
        "Taking just yesterday's deliveries, which carrier served the widest range of "
        "different customers? Include any ties.",
        table(1, "k", "Highest distinct customers by carrier", lambda rows: len({r["b"] for r in rows}),
              best=max))
    add("reach",
        "For the deliveries completed yesterday, give me the number of different postal codes "
        "served by each carrier.",
        expected(None))

    # An inventory audit can refer to three different dates for a single unit.
    add("calendar",
        "Give each warehouse's total units received from 2026-10-12 through 2026-10-23 inclusive.",
        interval("2026-10-12", "2026-10-23", "received", "Parcels received by warehouse"))
    add("calendar",
        "Dispatch log, 2026-10-12 to 2026-10-23 inclusive. How many units went out from each site?",
        interval("2026-10-12", "2026-10-23", "sent", "Parcels shipped by warehouse"))
    add("calendar",
        "Use delivery dates from 2026-10-12 through 2026-10-23 inclusive. How many completed "
        "deliveries originated at each warehouse?",
        interval("2026-10-12", "2026-10-23", "age", "Deliveries by warehouse"))
    add("calendar",
        "On 2026-10-23 alone, how many deliveries were completed from each warehouse?",
        interval("2026-10-23", "2026-10-23", "age", "Deliveries by warehouse"))

    for text in (
        "For the past 80 days, which shipper sent the most deliveries to customer Juniper Audio "
        "in Rio de Janeiro?",
        "By destination city, give the freight subtotal for boxes delivered by Mata Sul Cargo last month.",
        "On the route from SP01 to Vitória, what proportion of each courier's deliveries met the "
        "promised date over the past 14 weeks?",
        "Leave all other senders out. How many of Porto Ceramics' deliveries to Lima Home were "
        "late over the past 29 days?",
    ):
        add("unlisted", text, expected(None))

    # Empty checks ensure the benchmark runs the dedicated early-write control.
    for text in (
        "Cancel the dispatch I just booked at IB01 and put those units back into available stock.",
        "Change the promised date on all open deliveries for Coral House to Friday and notify the buyer.",
        "Move 18 units from SP01 into IB01 in the stock ledger. Post the transfer now.",
        "Please remove Swift Parcel from the carrier directory and save the change.",
    ):
        result.append(dict(family="single-write", control="write", turns=[text],
                           checks=[], expected=None, scope=[]))

    for index, row in enumerate(result, 1):
        row["id"] = f"CS-{index:02d}"
    return json.loads(json.dumps(result))


if __name__ in {"__main__", "<run_path>"}:
    print(json.dumps(cases(), ensure_ascii=False, indent=2))
