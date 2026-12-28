"""Everyday freight and parcel questions scored against the independent Olist replay."""

import json
from statistics import mean

from parcel5_context_conversations import _arithmetic


def cases():
    oracle = _arithmetic()
    expected, quote, table, count, select = (
        oracle[key] for key in ("expected", "quote", "table", "count", "select")
    )
    result = []

    def add(family, *steps):
        turns, checks = zip(*steps)
        for check in checks:
            if check["expected"] is None:
                check["parcel_response"] = True
        result.append(dict(id=f"DC-{len(result) + 1:02d}", family="cost-" + family,
                           turns=turns, checks=checks, **checks[-1]))

    def scalar(days, title, operation, **filters):
        names = [oracle["labels"][key][v] for key, v in filters.items()]
        return expected(operation(select(days, **filters)), f"**{title}**", *names,
                        days=days, scope_parts=len(names))

    def freight(rows):
        return sum(r["price"] for r in rows) / 100

    def average_charge(rows):
        return mean(r["price"] for r in rows) / 100

    def weight(rows):
        return sum(r["g"] for r in rows) / 1000

    def volume(rows):
        return sum(r["v"] for r in rows) / 1000

    def average_volume(rows):
        return mean(r["v"] for r in rows) / 1000

    # Supply the details at the point where the packing team has them.
    add("quote-details",
        ("How much to ship a 2.4 kg box of books? It's 18 L.", expected(None, missing="city")),
        ("They're going to São Paulo.", quote(0, 2400, 18000)))
    add("quote-details",
        ("Need a quote to Rio de Janeiro. The carton is 10 litres.", expected(None, missing="weight")),
        ("Just weighed it, 1.2 kg.", quote(1, 1200, 10000)))
    add("quote-details",
        ("What would it cost to send 1 kg of samples to Belo Horizonte?", expected(None, missing="volume")),
        ("It's a 5 L mailer.", quote(2, 1000, 5000)))
    add("quote-details",
        ("Could I get a shipping estimate for São Paulo?", expected(None, missing="weight")),
        ("600 grams with the packaging.", expected(None, missing="volume")),
        ("The box is 4 litres.", quote(0, 600, 4000)))

    # A complete quote can stand alone or get revised after packing.
    add("parcel-price",
        ("Shipping quote to Rio de Janeiro? Packed carton, 2 kg, 15 L.", quote(1, 2000, 15000)),
        ("Sorry, the packed weight is 3 kg. How much now?", quote(1, 3000, 15000)))
    add("parcel-price",
        ("Shipping to Belo Horizonte, 1 kg in an 8 L box. Any idea how much?", quote(2, 1000, 8000)),
        ("We switched to a 15 L carton. Can you update the quote?", quote(2, 1000, 15000)))
    add("parcel-price",
        ("Can you quote delivery to São Paulo for a 1.5 kg parcel, 12 L?", quote(0, 1500, 12000)),
        ("Same parcel, but the address is in Rio de Janeiro.", quote(1, 1500, 12000)))
    add("parcel-price",
        ("How much to ship a lamp to Belo Horizonte? Packed, it's 2.5 kg and 25 L.", quote(2, 2500, 25000)))

    add("freight-bill",
        ("How much did we spend on freight for yesterday's deliveries?", scalar(1, "Total freight", freight)))
    add("freight-bill",
        ("Can I get last month's freight bill split by shipper?",
         table("month", "s", "Total freight by shipper", freight)))
    add("freight-bill",
        ("What did deliveries to Rio de Janeiro cost us in freight last week?",
         scalar(7, "Total freight", freight, c=1)),
        ("And for last month?", scalar("month", "Total freight", freight, c=1)))
    add("freight-bill",
        ("How much did Swift Parcel charge us in total for deliveries in the last 30 days?",
         scalar(30, "Total freight", freight, k=0)),
        ("How much of that was shipping insurance?", expected(None)))

    add("average-charge",
        ("What was the average shipping charge per delivery to Lima Home last month?",
         scalar("month", "Mean freight", average_charge, b=1)))
    add("average-charge",
        ("Can you compare average shipping costs per parcel by city for the last 30 days?",
         table(30, "c", "Mean freight by city", average_charge)),
        ("Just the ones from SP01, please.", table(30, "c", "Mean freight by city", average_charge, w=0)))
    add("average-charge",
        ("What did shipping cost per parcel on average last week?", scalar(7, "Mean freight", average_charge)),
        ("Can you break that down by carrier?", table(7, "k", "Mean freight by carrier", average_charge)),
        ("Which of those had the lowest average?",
         table(7, "k", "Lowest mean freight by carrier", average_charge, best=min)))
    add("average-charge",
        ("On yesterday's deliveries, what was the average freight charge for Pico Express?",
         scalar(1, "Mean freight", average_charge, k=1)),
        ("Different question. What did we spend on freight across all carriers last month?",
         scalar("month", "Total freight", freight)))

    add("weight",
        ("How heavy was the average parcel we delivered yesterday?",
         scalar(1, "Mean weight", lambda rows: mean(r["g"] for r in rows) / 1000)))
    add("weight",
        ("Which shipper's deliveries added up to the most weight last month?",
         table("month", "s", "Highest total weight by shipper", weight, best=max)))
    add("weight",
        ("How many deliveries to Azul Market weighed over 5 kg last week?",
         count(7, "weight > 5 kg", b=0, test=lambda r: r["g"] > 5000)),
        ("Can you run that again for boxes over 2 kg?",
         count(7, "weight > 2 kg", b=0, test=lambda r: r["g"] > 2000)))
    add("weight",
        ("What was the total weight of last week's deliveries from IB01?",
         scalar(7, "Total weight", weight, w=1)),
        ("Can you show the kilos for each destination city?", table(7, "c", "Total weight by city", weight, w=1)))

    add("volume",
        ("How many packages under 10 litres did we deliver yesterday?",
         count(1, "volume < 10 L", test=lambda r: r["v"] < 10000)))
    add("volume",
        ("What was the total parcel volume delivered to Sol Stores last month?",
         scalar("month", "Total volume", volume, b=2)))
    add("volume",
        ("What was the combined volume of the boxes delivered last week?", scalar(7, "Total volume", volume)),
        ("Can I get that by warehouse?", table(7, "w", "Total volume by warehouse", volume)))
    add("volume",
        ("Average box volume for Luna Freight deliveries over the past 30 days?",
         scalar(30, "Mean volume", average_volume, k=2)),
        ("How about Swift Parcel?", scalar(30, "Mean volume", average_volume, k=0)))

    return json.loads(json.dumps(result))


if __name__ in ("__main__", "<run_path>"):
    print(json.dumps(cases(), ensure_ascii=False, indent=2))
