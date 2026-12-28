"""Everyday Phase 5 warehouse and delivery conversations on the Olist replay."""
import json

from parcel5_context_conversations import _arithmetic


def cases():
    oracle = _arithmetic()
    count, table, flow, expected = (oracle[k] for k in ("count", "table", "flow", "expected"))
    result = []

    def add(family, *steps):
        turns, checks = zip(*steps)
        for key in checks:
            if key["expected"] is None:
                key["parcel_response"] = True
        result.append(dict(id=f"DO-{len(result) + 1:02d}", family="ops-" + family,
                           turns=turns, checks=checks, **checks[-1]))

    # Receipts, dispatches and completed deliveries each have their own dates.
    add("receiving",
        ("How many parcels came into each warehouse last week?",
         table(7, "w", "Parcels received by warehouse", event="received")))
    add("receiving",
        ("Can I get the inbound unit totals by depot for the past 30 days?",
         table(30, "w", "Parcels received by warehouse", event="received")),
        ("Which one took in the most?",
         table(30, "w", "Highest parcels received by warehouse", event="received", best=max)))
    add("receiving",
        ("How many units did each site book in over the last 2 weeks?",
         table(14, "w", "Parcels received by warehouse", event="received")),
        ("How many people were on the receiving team at each site?", expected(None)))
    add("receiving",
        ("Which warehouse took in the fewest parcels yesterday?",
         table(1, "w", "Lowest parcels received by warehouse", event="received", best=min)))

    add("dispatch",
        ("Which warehouse shipped the most units last month?",
         table("month", "w", "Highest parcels shipped by warehouse", event="sent", best=max)))
    add("dispatch",
        ("How many packages went out of each warehouse last week?",
         table(7, "w", "Parcels shipped by warehouse", event="sent")),
        ("Can you pull the same dispatch figures for 4 weeks?",
         table(28, "w", "Parcels shipped by warehouse", event="sent")))
    add("dispatch",
        ("I need the outbound parcel count per depot for the last 30 days.",
         table(30, "w", "Parcels shipped by warehouse", event="sent")),
        ("Which depot sent out the fewest?",
         table(30, "w", "Lowest parcels shipped by warehouse", event="sent", best=min)))
    add("dispatch",
        ("Which site dispatched the most parcels yesterday?",
         table(1, "w", "Highest parcels shipped by warehouse", event="sent", best=max)))

    add("flow",
        ("What are the inbound and outbound unit totals for my warehouse for the past 14 days?",
         expected(None, missing="warehouse")),
        ("It's the IB01 warehouse.", flow(14, 1)))
    add("flow",
        ("What were yesterday's receiving and shipping totals at SP01?", flow(1, 0)),
        ("What were those numbers at IB01?", flow(1, 1)),
        ("Can I get the past 30 days for that second site too?", flow(30, 1)))
    add("flow",
        ("SP01 stock check for the past 4 weeks. Units in and units out please.", flow(28, 0)))
    add("flow",
        ("I need both the inbound and outbound counts for IB01 over the last 3 days.", flow(3, 1)),
        ("Separate question. How many parcels were delivered in Sao Paulo yesterday?", count(1, c=0)))

    add("network",
        ("What's our total for completed deliveries yesterday?", count(1)))
    add("network",
        ("How many packages did we deliver across the network last week?", count(7)),
        ("How does that break down by city?", table(7, "c", "Deliveries by city")))
    add("network",
        ("What was the company total for parcels delivered last month?", count("month")),
        ("Can I see a count for each carrier?", table("month", "k", "Deliveries by carrier")),
        ("Who handled the most?", table("month", "k", "Highest deliveries by carrier", best=max)))
    add("network",
        ("Can I get a delivery count by destination city for the past 30 days?",
         table(30, "c", "Deliveries by city")),
        ("Which city got the fewest packages?", table(30, "c", "Lowest deliveries by city", best=min)))

    add("route",
        ("How many packages from IB01 made it to Belo Horizonte last week?", count(7, w=1, c=2)))
    add("route",
        ("What's the parcel count for deliveries into Rio de Janeiro last month?", count("month", c=1)),
        ("Just the ones out of SP01 please.", count("month", c=1, w=0)))
    add("route",
        ("Over the past 2 weeks how many parcels did we deliver from IB01 to Sao Paulo?",
         count(14, w=1, c=0)),
        ("What about the same route over 30 days?", count(30, w=1, c=0)))
    add("route",
        ("For SP01, how many parcels reached customers in the last 7 days?", count(7, w=0)),
        ("Can you split those arrivals by destination city?", table(7, "c", "Deliveries by city", w=0)))

    add("carrier",
        ("How many deliveries did Luna Freight complete yesterday?", count(1, k=2)))
    add("carrier",
        ("Can you check how many parcels Pico Express delivered last week?", count(7, k=1)),
        ("How many went to Belo Horizonte?", count(7, k=1, c=2)))
    add("carrier",
        ("What was Swift Parcel's delivery count for the past 4 weeks?", count(28, k=0)),
        ("And the figure for Luna Freight?", count(28, k=2)))
    add("carrier",
        ("For the last 14 days, show me deliveries per courier.", table(14, "k", "Deliveries by carrier")),
        ("Just the deliveries to Sao Paulo please.", table(14, "k", "Deliveries by carrier", c=0)))

    return json.loads(json.dumps(result))
