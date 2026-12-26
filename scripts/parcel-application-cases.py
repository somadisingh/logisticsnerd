"""New pre-training checks. The independent fixture supplies all numerical keys."""

from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import runpy

with redirect_stdout(StringIO()):
    ref = runpy.run_path(str(Path(__file__).with_name("parcel-condition-cases.py")))
expected, count, flow, quote, by = (ref[k] for k in ("expected", "count", "flow", "quote", "by"))
cases = []


def add(group, *turns):
    prompts, checks = zip(*turns)
    for check in checks:
        if check["expected"] is None:
            check["parcel_response"] = True
    cases.append(
        dict(id=f"APP-{group}-{len(cases) + 1:02d}", turns=prompts, checks=checks, **checks[-1])
    )


add(
    "quote",
    ("Estimate shipping to Sao Paulo for a box weighing 1.65 kg.", expected(None, missing="volume")),
    ("The box occupies 12500 cm³.", quote(0, 1650, 12500)),
)
add(
    "quote",
    (
        "What is the freight estimate to Rio de Janeiro for a parcel with a volume of 14.5 L?",
        expected(None, missing="weight"),
    ),
    ("It weighs 1750 grams.", quote(1, 1750, 14500)),
)
add(
    "quote",
    ("How much to send a 2 kg shipment of 16 litres to Belo Horizonte?", quote(2, 2000, 16000)),
    ("Revise the estimate for 1450 g.", quote(2, 1450, 16000)),
)
add(
    "quote",
    ("Estimate the freight for 1.2 kg and 8 L going to Rio de Janeiro.", quote(1, 1200, 8000)),
    ("Sorry, the volume is 10500 cm3.", quote(1, 1200, 10500)),
)
add(
    "scope",
    ("How many deliveries went from SP01 to Sao Paulo over the last 53 days?", count(53, w=0, c=0)),
    (
        "Out of that group how many arrived late?",
        count(53, " · late", w=0, c=0, test=lambda r: r["late"] > 0),
    ),
)
add(
    "scope",
    ("Count deliveries by Swift Parcel to Rio de Janeiro for the past 41 days.", count(41, k=0, c=1)),
    (
        "How many of those packages weighed over 1.15 kg?",
        count(41, "weight > 1.15 kg", k=0, c=1, test=lambda r: r["g"] > 1150),
    ),
)
add(
    "scope",
    ("Count parcels delivered to Serra Goods in the last 73 days.", count(73, b=4)),
    ("Split those deliveries by carrier.", by(73, "k", "Deliveries by carrier", b=4)),
)
add(
    "scope",
    ("Count the deliveries to Rio de Janeiro over the last 43 days.", count(43, c=1)),
    (
        "For a separate request, count all parcels delivered to Verde Shop over the past 72 days.",
        count(72, b=5),
    ),
)
add(
    "required",
    ("Show units received and shipped at IB01 during the last 44 days.", flow(44, 1)),
    ("Change the period for both totals to 16 days.", flow(16, 1)),
)
add(
    "required",
    ("How many goods came into SP01 and how many went out in the past 60 days?", flow(60, 0)),
    ("Only the units carried by a subcontractor.", expected(None)),
    ("Use 34 days for the original inbound and outbound figures.", flow(34, 0)),
)
add(
    "routing",
    (
        "Can I have counts by warehouse for parcels dispatched in the last 28 days?",
        by(28, "w", "Parcels shipped by warehouse", event="sent"),
    ),
)
add(
    "routing",
    (
        "For the prior 47 days what is the total number of parcels dispatched by each warehouse?",
        by(47, "w", "Parcels shipped by warehouse", event="sent"),
    ),
)
print(json.dumps(cases, ensure_ascii=False, indent=2))
