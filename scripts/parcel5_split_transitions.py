"""Fresh evaluation of active and pending report transitions on the Olist replay.

The fixture arithmetic supplies the keys independently of the planner. Each
scenario starts a clean conversation. Family membership is used for scoring.
"""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import runpy
import sys


def _fixture():
    saved = sys.argv
    try:
        # The standalone oracle uses argv to set its replay date.
        sys.argv = [__file__]
        with redirect_stdout(StringIO()):
            return runpy.run_path(str(Path(__file__).with_name("parcel-sft16-cases.py")))
    finally:
        sys.argv = saved


def cases():
    oracle = _fixture()
    expected, count, table, quote, flow, rates, delay, constrained_delay = (
        oracle[key] for key in ("expected", "count", "table", "quote", "flow", "rates", "delay", "constrained_delay")
    )
    result = []

    def add(family, *steps):
        questions, keys = zip(*steps)
        for key in keys:
            if key["expected"] is None:
                key["parcel_response"] = True
        result.append(dict(id=f"ST-{len(result)+1:02d}", family="st-" + family,
                           turns=questions, checks=keys, **keys[-1]))

    # A quote has one outstanding input. Some customers subsequently correct a
    # different field, which requires both earlier turns to remain in scope.
    add("quote-detail",
        ("The lab wants a shipping estimate to Belo Horizonte for an instrument in an 11.1 L case.",
         expected(None, missing="weight")),
        ("The courier scale registered 1720 grams including the case.", quote(2, 1720, 11100)),
        ("Can I get the price to Sao Paulo for that very same instrument and case?", quote(0, 1720, 11100)))
    add("quote-detail",
        ("What should I allow for freight on a box of replacement fittings weighing 840 g and taking up 6.7 L?",
         expected(None, missing="city")),
        ("The delivery slip gives Rio de Janeiro as the final stop.", quote(1, 840, 6700)))
    add("quote-detail",
        ("Will you estimate carriage to Sao Paulo for a 2.65 kg carton of printed manuals?",
         expected(None, missing="volume")),
        ("It's 0.0176 m³ once we seal it.", quote(0, 2650, 17600)),
        ("What would it cost to ship that carton if the packed weight came to 3100 grams instead?",
         quote(0, 3100, 17600)))
    add("quote-detail",
        ("I have a sample reel in a cylinder with a volume of 9700 cm³ going to Rio de Janeiro. Estimated freight?",
         expected(None, missing="weight")),
        ("With the end caps in place, 1.46 kg.", quote(1, 1460, 9700)))

    # Resolve an account or location and retain the requested period. For a delay
    # summary, any existing carrier restriction survives the missing party input.
    add("account-or-dock",
        ("My inventory check covers the last 62 days at one depot. Can I have units in and units out separately?",
         expected(None, missing="warehouse")),
        ("Use the figures from the IB01 stock book.", flow(62, 1)),
        ("Could you pull both of those movement counts for the past 19 days at that site?", flow(19, 1)))
    add("account-or-dock",
        ("For one buyer's deliveries by Pico Express in the past 86 days, add up hours after promise and divide by total hours in transit. Show both.",
         expected(None, missing="customer")),
        ("I need those two delay figures for the buyer Serra Goods.", constrained_delay(86, b=4, k=1)))
    add("account-or-dock",
        ("I need a warehouse reconciliation for the past 17 weeks showing the number of units that came in and the number sent out.",
         expected(None, missing="warehouse")),
        ("The site on the reconciliation form is SP01.", flow(119, 0)))
    add("account-or-dock",
        ("I'm preparing a sender review covering 99 days of deliveries. How many hours overdue altogether, and what share of all transit hours is that?",
         expected(None, missing="shipper")),
        ("The account manager wants this for Atlas Supply as sender.", delay(99, "s", 0)),
        ("For that same review, how many hours and what share do we get on deliveries to Belo Horizonte alone?",
         constrained_delay(99, s=0, c=2)))

    # Either endpoint can arrive late. The other endpoint, service standard
    # and reporting period come only from the user's previous request.
    add("lane-endpoint",
        ("Compare couriers on a lane into Belo Horizonte over 131 days of deliveries. What percent made it in at most 180 hours from dispatch?",
         expected(None, missing="warehouse")),
        ("The loads I'm asking about leave SP01.", rates(131, 0, 2, 180)))
    add("lane-endpoint",
        ("Give me each carrier's success percentage against the promised date on one lane leaving IB01 for the last 114 days of arrivals.",
         expected(None, missing="city")),
        ("Our inbound team on the other end is in Sao Paulo.", rates(114, 1, 0, None)),
        ("Can we compare the carriers on that lane for just the last 57 days of deliveries?", rates(57, 1, 0, None)))
    add("lane-endpoint",
        ("For a route out of SP01, what fraction of each courier's deliveries arrived within 156 hours of dispatch during the past 137 days?",
         expected(None, missing="city")),
        ("The lane I have in mind serves Rio de Janeiro.", rates(137, 0, 1, 156)))
    add("lane-endpoint",
        ("Over the last 129 days I need carrier percentages for keeping promises on a route ending in Rio de Janeiro. Could you compare them?",
         expected(None, missing="warehouse")),
        ("All departures for that lane are from IB01.", rates(129, 1, 1, None)),
        ("What are the promised date percentages on the matching route to Belo Horizonte out of the same depot?",
         rates(129, 1, 2, None)))

    # Similar vocabulary can refer to a new calculation. Each second request
    # establishes its own measure and population even when the subject overlaps.
    add("related-new-report",
        ("For the SP01 dispatch team, count parcels delivered to Lima Home in Sao Paulo during the past 59 days.", count(59, b=1, c=0, w=0)),
        ("For our separate network review, how many deliveries reached Sao Paulo from all depots for all buyers over 109 days?",
         count(109, c=0)),
        ("How many of those citywide deliveries did Swift Parcel make?", count(109, c=0, k=0)))
    add("related-new-report",
        ("Price a shipment to Belo Horizonte for me. The packed weight is 1.92 kg.", expected(None, missing="volume")),
        ("While I get the measurements, what's the total freight bill by carrier for all deliveries to Belo Horizonte over 67 days?",
         table(67, "k", "Total freight by carrier", lambda rows: sum(r["price"] for r in rows)/100, c=2)))
    add("related-new-report",
        ("For the last 26 days at IB01 can we reconcile the unit counts received and dispatched?", flow(26, 1)),
        ("I also need to know how many parcels from IB01 reached buyers in Rio de Janeiro in the last 74 days.",
         count(74, w=1, c=1)),
        ("From that delivery count, how many went to Coral House?", count(74, w=1, c=1, b=3)))
    add("related-new-report",
        ("For one shipper using Luna Freight, what's the sum of delay hours and the fraction of transit hours lost over the last 88 days?",
         expected(None, missing="shipper")),
        ("Put the review on hold. For all carriers combined, how many deliveries did Vale Goods send to Azul Market over the past 72 days?",
         count(72, s=3, b=0)))

    # Unknown replacement values must not result in a report on the old value.
    add("unlisted-change",
        ("For my 84 days of Belo Horizonte arrivals out of IB01, give me a count of parcels delivered by Pico Express.",
         count(84, k=1, c=2, w=1)),
        ("Can you pull that exact delivery count for courier Serra Azul Transportes?", expected(None)),
        ("I found the correct carrier on the manifest. Please use Swift Parcel in the original city report.",
         count(84, k=0, c=2, w=1)))
    add("unlisted-change",
        ("Over the past 121 days compare carriers on the share of deliveries from SP01 to Sao Paulo that met their promise.",
         rates(121, 0, 0, None)),
        ("What are the same carrier percentages if the destination is Juiz de Fora?", expected(None)))
    add("unlisted-change",
        ("For the past 69 days show the incoming and outgoing unit counts at SP01.", flow(69, 0)),
        ("Actually I need those stock movements at the Pontal depot.", expected(None)),
        ("Use our other listed site IB01 for the two counts after all.", flow(69, 1)))
    add("unlisted-change",
        ("For the last 16 weeks of deliveries to Lima Home, how many arrived from shipper Atlas Supply?",
         count(112, b=1, s=0)),
        ("Please look up the corresponding delivery count for customer Cedro Office Supplies instead.", expected(None)))

    # The previous approved scope should remain intact after an unsupported ask.
    add("missing-attribute",
        ("Last 106 days of deliveries to Azul Market via Luna Freight. Can I have the parcel count?",
         count(106, b=0, k=2)),
        ("How many of those parcels needed a second delivery attempt?", expected(None)),
        ("Set the attempt issue aside. How many of the original deliveries were sent by Nova Trade?",
         count(106, b=0, k=2, s=1)))
    add("missing-attribute",
        ("For 124 days of Cedar Textiles deliveries, add the freight charges by destination city.",
         table(124, "c", "Total freight by city", lambda rows: sum(r["price"] for r in rows)/100, s=2)),
        ("Can you restate those subtotals net of the carrier's fuel surcharge?", expected(None)))
    add("missing-attribute",
        ("Can you count the parcels delivered to Sol Stores from Vale Goods during the last 91 days?", count(91, b=2, s=3)),
        ("Separate those orders according to whether the buyer paid by card or bank transfer.", expected(None)),
        ("Forget the payment details. I need the count from my first request broken out by carrier.",
         table(91, "k", "Deliveries by carrier", b=2, s=3)))
    add("missing-attribute",
        ("Over 132 days of arrivals from IB01 into Sao Paulo, how often did each courier meet a transit limit of 192 hours or less?",
         rates(132, 1, 0, 192)),
        ("Can we see those carrier percentages for parcels sent on the express tariff only?", expected(None)))

    return json.loads(json.dumps(result))


if __name__ in ("__main__", "<run_path>"):
    print(json.dumps(cases(), ensure_ascii=False, indent=2))
