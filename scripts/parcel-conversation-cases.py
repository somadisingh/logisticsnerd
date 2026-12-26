"""Separate conversation holdout written after the first phases 1–3 experiment."""

import contextlib
import io
import json
from pathlib import Path
import runpy

with contextlib.redirect_stdout(io.StringIO()):
    data = runpy.run_path(str(Path(__file__).with_name("parcel-phase-cases.py")))
select, ref, grouped, expected = (data[k] for k in ("select", "ref", "grouped", "expected"))
conversations = []


def chat(family, *turns):
    prompts, answers = zip(*turns)
    conversations.append(
        dict(id=f"V-{family}-{len(conversations) + 1}", turns=prompts, checks=answers, **answers[-1])
    )


for index in (1, 3):
    sender = ref["senders"][index]
    chat(
        "clarification",
        (
            "What were the sender's delay hours and delay fraction during the past 38 days?",
            expected(None, missing="shipper"),
        ),
        (f"The shipper is {sender}.", expected(ref["delay"](select(38, s=index)), sender, days=38)),
    )
for i in (0, 1):
    wh = ref["warehouses"][i]
    chat(
        "clarification",
        (
            "For the last 17 days, how many units were received and shipped at the depot?",
            expected(None, missing="warehouse"),
        ),
        (f"Please use warehouse {wh}", expected(ref["flow"](i, 17), wh, days=17)),
    )
for i in (0, 2):
    name = ref["cities"][i]
    chat(
        "clarification",
        (
            "Compare carriers leaving SP01 by the percentage that delivered within 96 hours.",
            expected(None, missing="city"),
        ),
        (f"Going to {name}.", expected(ref["rates"](0, i, 96), "SP01", name, "96 hours")),
    )

chat(
    "correction",
    (
        "Get the number of deliveries to Verde Shop last month.",
        expected(len(select("month", b=5)), "Verde Shop", days="month"),
    ),
    (
        "I meant Lima Home.",
        expected(len(select("month", b=1)), "Lima Home", days="month", absent=["Verde Shop"]),
    ),
    ("Use 19 days instead.", expected(len(select(19, b=1)), "Lima Home", days=19)),
)
chat(
    "correction",
    (
        "Total units entering and leaving SP01 over the past 32 days?",
        expected(ref["flow"](0, 32), "SP01", days=32),
    ),
    ("Correction, use IB01.", expected(ref["flow"](1, 32), "IB01", days=32, absent=["SP01"])),
    ("Sorry, 20 days.", expected(ref["flow"](1, 20), "IB01", days=20)),
)
chat(
    "correction",
    (
        "Quote freight to Sao Paulo for 8 L and 1 kg.",
        expected(ref["freight"](0, 1000, 8000), "Sao Paulo", "1 kg", "8 L"),
    ),
    ("Revise the volume to 6 litres.", expected(ref["freight"](0, 1000, 6000), "Sao Paulo", "1 kg", "6 L")),
)
for b in (0, 4):
    who = ref["buyers"][b]
    rows = select(36, b=b)
    chat(
        "correction",
        (
            f"Count parcels under 3 kg delivered to {who} in the last 36 days.",
            expected(sum(r["g"] < 3000 for r in rows), who, "weight < 3 kg", days=36),
        ),
        (
            "I meant 1800 grams.",
            expected(sum(r["g"] < 1800 for r in rows), who, "weight < 1.8 kg", days=36),
        ),
    )
chat(
    "restriction",
    (
        "Show delivery counts per destination city over the last 55 days.",
        expected(grouped(select(55), "c"), "Deliveries by city", days=55),
    ),
    (
        "Just Swift Parcel.",
        expected(grouped(select(55, k=0), "c"), "Swift Parcel", "Deliveries by city", days=55),
    ),
)
chat(
    "restriction",
    (
        "How many parcels were delivered to Belo Horizonte over 43 days?",
        expected(len(select(43, c=2)), "Belo Horizonte", days=43),
    ),
    (
        "Restrict that to on-time deliveries.",
        expected(sum(r["late"] == 0 for r in select(43, c=2)), "Belo Horizonte", "on time", days=43),
    ),
)
chat(
    "restriction",
    (
        "Total shipments delivered for Azul Market last month?",
        expected(len(select("month", b=0)), "Azul Market", days="month"),
    ),
    (
        "Of those, how many came from IB01?",
        expected(len(select("month", b=0, w=1)), "Azul Market", "IB01", days="month"),
    ),
)
chat(
    "switch",
    ("Count deliveries from SP01 over the past 18 days.", expected(len(select(18, w=0)), "SP01", days=18)),
    (
        "What is the median freight by shipper last month?",
        expected(
            grouped(select("month"), "s", lambda rows: data["median"](r["price"] for r in rows) / 100),
            "Median freight by shipper",
            days="month",
            absent=["SP01"],
        ),
    ),
)
chat(
    "switch",
    (
        "Give inbound and outbound totals at IB01 in the last 4 weeks.",
        expected(ref["flow"](1, 28), "IB01", days=28),
    ),
    (
        "How many deliveries did Coral House receive in the last 10 days?",
        expected(len(select(10, b=3)), "Coral House", days=10, absent=["IB01"]),
    ),
)
chat(
    "unsupported",
    (
        "Count shipments delivered to Lima Home over the past 47 days.",
        expected(len(select(47, b=1)), "Lima Home", days=47),
    ),
    ("Include only those which were gift wrapped.", expected(None)),
)
chat(
    "unsupported",
    (
        "Show delivery counts by carrier in the last 27 days.",
        expected(grouped(select(27), "k"), "Deliveries by carrier", days=27),
    ),
    ("Limit the count to deliveries that required two drivers.", expected(None)),
)
print(json.dumps(conversations, ensure_ascii=False, indent=1))
