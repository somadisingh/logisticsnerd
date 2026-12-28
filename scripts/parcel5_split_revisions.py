"""Fresh Phase 5 conversations about revisions and related new reports.

This generator is for offline scoring only. Each family includes three changes
to an established calculation and one independent request on a similar topic.
No model answer or planner decision is used to construct the references.
"""
import json
from statistics import mean, median

from parcel5_context_conversations import _arithmetic


def cases():
    oracle = _arithmetic()
    count, table, flow, rates = (oracle[k] for k in ("count", "table", "flow", "rates"))
    result = []

    def add(family, *steps):
        turns, checks = zip(*steps)
        result.append(dict(id=f"SR-{len(result) + 1:02d}", family="sr-" + family,
                           turns=list(turns), checks=list(checks), **checks[-1]))

    def freight(rows):
        return sum(r["price"] for r in rows) / 100

    def mass(rows):
        return sum(r["g"] for r in rows) / 1000

    # Replace just one part of a physical specification. A standalone request
    # would lose the account or the delivery window, often both.
    add("packing",
        ("For the last 97 days, how many Verde Shop deliveries from SP01 fit our small bin of at most 11 L?",
         count(97, "volume <= 11 L", b=5, w=0, test=lambda r: r["v"] <= 11000)),
        ("How many deliveries from that same run go in the other bin, strictly over 11 L?",
         count(97, "volume > 11 L", b=5, w=0, test=lambda r: r["v"] > 11000)),
        ("Of the larger boxes, how many weighed less than 2400 g?",
         count(97, "volume > 11 L", "weight < 2.4 kg", b=5, w=0,
               test=lambda r: r["v"] > 11000 and r["g"] < 2400)))
    add("packing",
        ("Count the packages over 650 g that Swift Parcel delivered for Nova Trade over the past 19 weeks.",
         count(133, "weight > 0.65 kg", k=0, s=1, test=lambda r: r["g"] > 650)),
        ("What would our delivery count be if the scale cutoff on that job were strictly above 1.7 kg?",
         count(133, "weight > 1.7 kg", k=0, s=1, test=lambda r: r["g"] > 1700)))
    add("packing",
        ("How many parcels did Pico Express deliver to Belo Horizonte in the last 123 days with volume under 35 L?",
         count(123, "volume < 35 L", k=1, c=2, test=lambda r: r["v"] < 35000)),
        ("The box spec I gave you was wrong. How many deliveries qualify with a ceiling of 18500 cm³ inclusive?",
         count(123, "volume <= 18.5 L", k=1, c=2, test=lambda r: r["v"] <= 18500)))
    add("packing",
        ("From SP01, count the deliveries to Serra Goods below 900 grams in the past 144 days.",
         count(144, "weight < 0.9 kg", w=0, b=4, test=lambda r: r["g"] < 900)),
        ("For a separate network total, how many parcels under 900 g were delivered to all buyers from all sites over the last 38 days?",
         count(38, "weight < 0.9 kg", test=lambda r: r["g"] < 900)))

    # The new rank applies to the already selected metric, population and group.
    add("standings",
        ("Using 106 days of deliveries to Sol Stores, list the combined freight charges for each shipper.",
         table(106, "s", "Total freight by shipper", freight, b=2)),
        ("Which sender was responsible for the largest bill in that breakdown?",
         table(106, "s", "Highest total freight by shipper", freight, best=max, b=2)))
    add("standings",
        ("Over the last 141 days of deliveries out of IB01, which carrier moved the most weight in total?",
         table(141, "k", "Highest total weight by carrier", mass, best=max, w=1)),
        ("Which courier was at the bottom of the same list by total weight?",
         table(141, "k", "Lowest total weight by carrier", mass, best=min, w=1)))
    add("standings",
        ("Give me the delivery counts per destination for Luna Freight consignments heavier than 2.15 kg in the past 129 days.",
         table(129, "c", "Deliveries by city", k=2, conditions=("weight > 2.15 kg",), test=lambda r: r["g"] > 2150)),
        ("Which of those cities received the fewest qualifying parcels?",
         table(129, "c", "Lowest deliveries by city", best=min, k=2,
               conditions=("weight > 2.15 kg",), test=lambda r: r["g"] > 2150)),
        ("Which city would be last on that list at a cutoff of over 4 kg, and how many boxes did it receive?",
         table(129, "c", "Lowest deliveries by city", best=min, k=2,
               conditions=("weight > 4 kg",), test=lambda r: r["g"] > 4000)))
    add("standings",
        ("Rank the carriers and give only the one with the most deliveries for Azul Market in the last 148 days.",
         table(148, "k", "Highest deliveries by carrier", best=max, b=0)),
        ("I need another leader for a different chart. Across every buyer in the past 52 days which carrier delivered the most parcels?",
         table(52, "k", "Highest deliveries by carrier", best=max)))

    # Changing dates has different implications for each event ledger.
    add("calendar",
        ("For IB01 I need the last 66 days of dock activity, incoming units and outgoing units separately.",
         flow(66, 1)),
        ("What were the two movement totals for that depot in just the latest 17 days?",
         flow(17, 1)))
    add("calendar",
        ("For Coral House, count the parcels delivered late by Swift Parcel during the past 96 days.",
         count(96, " · late", b=3, k=0, test=lambda r: r["late"] > 0)),
        ("How many late deliveries did that account have with the same courier for the last 22 weeks instead?",
         count(154, " · late", b=3, k=0, test=lambda r: r["late"] > 0)))
    add("calendar",
        ("Which warehouse received the fewest units over the last 112 days, based on the day of receipt?",
         table(112, "w", "Lowest parcels received by warehouse", best=min, event="received")),
        ("Which site would be last on that measure if we looked back only 27 days?",
         table(27, "w", "Lowest parcels received by warehouse", best=min, event="received")),
        ("Can I have both sites' numbers for that shorter period without the ranking?",
         table(27, "w", "Parcels received by warehouse", event="received")))
    add("calendar",
        ("How many completed deliveries from SP01 to Sao Paulo did we log during the previous 92 days?",
         count(92, w=0, c=0)),
        ("Leaving that lane report aside, how many parcels went out of each warehouse in the past 11 days by dispatch date, all destinations?",
         table(11, "w", "Parcels shipped by warehouse", event="sent")))

    # A request can replace a breakdown while retaining the exact population.
    add("regroup",
        ("I need the total freight billed per city on deliveries from Vale Goods over the past 101 days.",
         table(101, "c", "Total freight by city", freight, s=3)),
        ("How much did each carrier charge in total for that business? Replace the destination columns.",
         table(101, "k", "Total freight by carrier", freight, s=3)))
    add("regroup",
        ("For deliveries to Rio de Janeiro over the past 122 days, what's the mean package weight for each sender?",
         table(122, "s", "Mean weight by shipper", lambda rows: mean(r["g"] for r in rows) / 1000, c=1)),
        ("What is the average weight by customer for the very same shipments instead of by sender?",
         table(122, "b", "Mean weight by customer", lambda rows: mean(r["g"] for r in rows) / 1000, c=1)),
        ("Could I see those buyer averages for the parcels sent through Pico Express only?",
         table(122, "b", "Mean weight by customer", lambda rows: mean(r["g"] for r in rows) / 1000, c=1, k=1)))
    add("regroup",
        ("For Cedar Textiles, how many deliveries arrived in strictly under 120 hours from dispatch during the past 78 days?",
         count(78, "transit time < 120 hours", s=2, test=lambda r: r["travel"] < 432000)),
        ("What are the individual courier counts that make up that total?",
         table(78, "k", "Deliveries by carrier", s=2,
               conditions=("transit time < 120 hours",), test=lambda r: r["travel"] < 432000)))
    add("regroup",
        ("Break out the median freight charge by shipper on Lima Home deliveries over the past 154 days.",
         table(154, "s", "Median freight by shipper", lambda rows: median(r["price"] for r in rows) / 100, b=1)),
        ("For the separate companywide view across all customers, what's the median freight per warehouse on deliveries over the past 76 days?",
         table(76, "w", "Median freight by warehouse", lambda rows: median(r["price"] for r in rows) / 100)))

    # Revisions supply a corrected name or role while leaving others intact.
    add("account",
        ("How many deliveries from Atlas Supply to Coral House went via Pico Express in the last 135 days?",
         count(135, s=0, b=3, k=1)),
        ("The order list was for Nova Trade. What is the corrected count with them as sender?",
         count(135, s=1, b=3, k=1)))
    add("account",
        ("From warehouse IB01 to Sao Paulo, tally deliveries to Azul Market over the last 139 days.",
         count(139, w=1, c=0, b=0)),
        ("How many deliveries did that route handle for Lima Home in place of the buyer I gave you?",
         count(139, w=1, c=0, b=1)),
        ("And how many of this second buyer's deliveries missed the promised date?",
         count(139, " · late", w=1, c=0, b=1, test=lambda r: r["late"] > 0)))
    add("account",
        ("What were the total kilograms delivered by each courier from SP01 to Belo Horizonte in the last 86 days?",
         table(86, "k", "Total weight by carrier", mass, w=0, c=2)),
        ("How many kilos did each carrier handle if the dispatch warehouse in that report is IB01 instead?",
         table(86, "k", "Total weight by carrier", mass, w=1, c=2)))
    add("account",
        ("Please count Serra Goods deliveries made by Luna Freight for Atlas Supply in the past 156 days.",
         count(156, b=4, k=2, s=0)),
        ("Put that account aside. For the past 71 days what's the delivery count for Luna Freight across every buyer and sender?",
         count(71, k=2)))

    # Compare a revised service target with a different carrier study.
    add("service",
        ("From IB01 into Rio de Janeiro, how often did each carrier meet a maximum journey time of 156 hours in the past 102 days?",
         rates(102, 1, 1, 156)),
        ("What share of that same traffic met a tighter target of at most 120 hours for each carrier?",
         rates(102, 1, 1, 120)))
    add("service",
        ("For SP01 to Sao Paulo, show each courier's percentage of trips meeting promise in the last 149 days.",
         rates(149, 0, 0, None)),
        ("How often did each carrier keep the promise for that comparison, with only the destination changed to Belo Horizonte?",
         rates(149, 0, 2, None)))
    add("service",
        ("Compare carriers on arrivals within 174 hours from IB01 to Belo Horizonte over the last 131 days.",
         rates(131, 1, 2, 174)),
        ("How well did they hit that deadline for deliveries over the most recent 49 days alone?",
         rates(49, 1, 2, 174)),
        ("Instead of the fixed deadline, use the promised date on each parcel for that shorter comparison.",
         rates(49, 1, 2, None)))
    add("service",
        ("For Sao Paulo deliveries out of SP01 in the last 119 days, compare carrier percentages for arrival within 96 hours.",
         rates(119, 0, 0, 96)),
        ("On a separate scorecard, how often did every courier meet the promised date from IB01 to Rio de Janeiro over the last 62 days?",
         rates(62, 1, 1, None)))

    return json.loads(json.dumps(result))


if __name__ in ("__main__", "<run_path>"):
    print(json.dumps(cases(), ensure_ascii=False, indent=2))
