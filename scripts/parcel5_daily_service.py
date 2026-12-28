"""Everyday service desk questions with independent Olist replay answers."""
import json
from statistics import mean

from parcel5_context_conversations import _arithmetic


def cases():
    oracle = _arithmetic()
    expected, count, table, rates, delay, constrained_delay, select = (
        oracle[key] for key in ("expected", "count", "table", "rates", "delay", "constrained_delay", "select")
    )
    result = []

    def add(family, *steps):
        turns, checks = zip(*steps)
        for check in checks:
            if check["expected"] is None:
                check["parcel_response"] = True
        result.append(dict(id=f"DS-{len(result) + 1:02d}", family="service-" + family,
                           turns=turns, checks=checks, **checks[-1]))

    def late(row):
        return row["late"] > 0

    def on_time(row):
        return row["late"] == 0

    def mean_hours(rows):
        return mean(row["travel"] for row in rows) / 3600

    def transit(days, **filters):
        labels = [oracle["labels"][key][index] for key, index in filters.items()]
        return expected(mean_hours(select(days, **filters)), "**Mean transit time**", *labels,
                        days=days, scope_parts=len(labels))

    # Compare carriers on one lane, using the delivery promise or a transit target.
    add("lanes",
        ("What was each carrier's on-time rate last week on the SP01 to Rio de Janeiro run?",
         rates(7, 0, 1, None)))
    add("lanes",
        ("Can I get on-time percentages by carrier for the Sao Paulo lane over the last 30 days?",
         expected(None, missing="warehouse")),
        ("We ship out of IB01.", rates(30, 1, 0, None)),
        ("And how did that lane look last week?", rates(7, 1, 0, None)))
    add("lanes",
        ("SP01 to Belo Horizonte, last 2 weeks. How often did each carrier meet the promised date?",
         rates(14, 0, 2, None)),
        ("What about the run to Sao Paulo from the same depot?", rates(14, 0, 0, None)))
    add("lanes",
        ("For IB01 to Rio de Janeiro over the past 30 days, what percentage did each carrier deliver within 7 days?",
         rates(30, 1, 1, 168)))

    # Late arrivals and a request for documentation that the replay doesn't carry.
    add("late-arrivals",
        ("How many parcels came in late yesterday?", count(1, " · late", test=late)))
    add("late-arrivals",
        ("Which carrier had the most late deliveries in the last 30 days?",
         table(30, "k", "Highest deliveries by carrier", best=max, conditions=(" · late",), test=late)),
        ("Who tops that list for Belo Horizonte alone?",
         table(30, "k", "Highest deliveries by carrier", best=max, c=2, conditions=(" · late",), test=late)))
    add("late-arrivals",
        ("Lima Home called about delays. How many of their deliveries were late last week?",
         count(7, " · late", b=1, test=late)),
        ("Can you split those by shipper?",
         table(7, "s", "Deliveries by shipper", b=1, conditions=(" · late",), test=late)))
    add("late-arrivals",
        ("How many parcels from Nova Trade arrived after the promised date last month?",
         count("month", " · late", s=1, test=late)),
        ("Can you pull the signed proof of delivery for those?", expected(None)))

    # Deliveries that met the promise, regardless of time in transit.
    add("on-time",
        ("How many of yesterday's deliveries from SP01 were on time?", count(1, "on time", w=0, test=on_time)))
    add("on-time",
        ("I need last week's on-time delivery counts for each city.",
         table(7, "c", "Deliveries by city", conditions=("on time",), test=on_time)),
        ("Which city had the most?",
         table(7, "c", "Highest deliveries by city", best=max, conditions=("on time",), test=on_time)))
    add("on-time",
        ("How many deliveries made it to Azul Market on time last month?",
         count("month", "on time", b=0, test=on_time)),
        ("Just the ones we sent with Pico Express.", count("month", "on time", b=0, k=1, test=on_time)),
        ("And how many of their Pico Express deliveries were late?", count("month", " · late", b=0, k=1, test=late)))
    add("on-time",
        ("For Atlas Supply, how many shipments arrived as promised last week?",
         count(7, "on time", s=0, test=on_time)),
        ("Actually, use Cedar Textiles. Their review is first.", count(7, "on time", s=2, test=on_time)))

    # Elapsed time is measured from dispatch to delivery.
    add("transit-time",
        ("How long did deliveries to Belo Horizonte take on average last month?", transit("month", c=2)))
    add("transit-time",
        ("Which carrier had the shortest average transit time into Sao Paulo over the last 30 days?",
         table(30, "k", "Lowest mean transit time by carrier", mean_hours, best=min, c=0)))
    add("transit-time",
        ("What was the average time in transit for Swift Parcel deliveries last week?", transit(7, k=0)),
        ("Could you break that average down by city?",
         table(7, "c", "Mean transit time by city", mean_hours, k=0)))
    add("transit-time",
        ("For parcels delivered from SP01 last month, how long did each carrier take on average?",
         table("month", "k", "Mean transit time by carrier", mean_hours, w=0)),
        ("How about just the late ones?",
         table("month", "k", "Mean transit time by carrier", mean_hours, w=0, conditions=(" · late",), test=late)))

    # A transit limit can be changed without changing the reporting period.
    add("transit-limits",
        ("Of the parcels delivered last month, how many spent more than 10 days in transit?",
         count("month", "transit time > 240 hours", test=lambda row: row["travel"] > 10 * 86400)))
    add("transit-limits",
        ("For Serra Goods deliveries over the last 30 days, how many got there within 3 days of dispatch?",
         count(30, "transit time <= 72 hours", b=4, test=lambda row: row["travel"] <= 3 * 86400)),
        ("What if we allow up to 5 days?",
         count(30, "transit time <= 120 hours", b=4, test=lambda row: row["travel"] <= 5 * 86400)))
    add("transit-limits",
        ("By warehouse, how many of last month's deliveries took over 7 days?",
         table("month", "w", "Deliveries by warehouse", conditions=("transit time > 168 hours",),
               test=lambda row: row["travel"] > 7 * 86400)),
        ("Show me those counts by carrier instead.",
         table("month", "k", "Deliveries by carrier", conditions=("transit time > 168 hours",),
               test=lambda row: row["travel"] > 7 * 86400)))
    add("transit-limits",
        ("How many parcels delivered in Sao Paulo yesterday spent less than 48 hours in transit?",
         count(1, "transit time < 48 hours", c=0, test=lambda row: row["travel"] < 48 * 3600)),
        ("Separate question for Rio de Janeiro. Which customer received the most late parcels last month?",
         table("month", "b", "Highest deliveries by customer", best=max, c=1, conditions=(" · late",), test=late)))

    # Both numbers in an account review use the same set of deliveries.
    add("account-delays",
        ("For Coral House last week, how many hours late were we in total and what share of transit time was that?",
         delay(7, "b", 3)))
    add("account-delays",
        ("I need last month's delay figures for one shipper, total hours late and share of all transit hours.",
         expected(None, missing="shipper")),
        ("It's Vale Goods.", delay("month", "s", 3)))
    add("account-delays",
        ("Sol Stores wants last month's delay in hours and as a fraction of total time in transit.",
         delay("month", "b", 2)),
        ("Can we see just the deliveries via Luna Freight?", constrained_delay("month", b=2, k=2)))
    add("account-delays",
        ("Nova Trade, last 30 days. What's the total delay in hours and as a share of transit time?",
         delay(30, "s", 1)),
        ("Same two numbers for last week?", delay(7, "s", 1)))

    return json.loads(json.dumps(result))


if __name__ in ("__main__", "<run_path>"):
    print(json.dumps(cases(), ensure_ascii=False, indent=2))
