"""Cross-check numeric references against disposable PostgreSQL without a language model.

Only synthetic answer metadata enters a catalog Plan. No questions are parsed here.
"""

import argparse
import atexit
from datetime import date, datetime
from decimal import Decimal
import json
from pathlib import Path
import runpy
import sys
import tempfile

import fasteners
import pgserver
from pgserver.postgres_server import PostgresServer

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from logistics_persistence.db import connect  # noqa: E402
from logistics_persistence.migrate import initialize_database  # noqa: E402
from logistics_persistence.parcel_demo import preload  # noqa: E402
from logistics_persistence.semantics.catalog import Plan, Condition, Access  # noqa: E402
from logistics_persistence.semantics.execute import execute, catalog  # noqa: E402


def key_plan(key, names):
    start, end = (datetime.strptime(v, "%b %d, %Y").date() for v in key["scope"][-2:])
    filters = []
    opts = {"metric": "count", "event": "delivery"}
    for label in key["scope"][:-2]:
        if label.startswith(("Highest ", "Lowest ")):
            rank, label = label.split(" ", 1)
            opts.update(order="desc" if rank == "Highest" else "asc")
            label = label.capitalize()
        if label in names:
            filters.append(Condition(names[label], "=", label))
        elif label in ("on time", " · late"):
            filters.append(Condition("status", "=", int(label == "on time")))
        elif " by " in label:
            op, group = label.split(" by ")
            opts.update(group=group)
            if op.startswith("Distinct"):
                opts.update(metric="distinct", target="city" if op.endswith("cities") else op[9:-1])
            elif op.startswith("Parcels"):
                opts.update(event="shipment" if op.endswith("shipped") else "receipt")
            elif op != "Deliveries":
                action, target = op.split()
                opts.update(
                    metric={"Total": "sum", "Mean": "avg", "Median": "median"}[action], target=target
                )
        elif label.startswith(("volume ", "weight ", "transit time ")):
            field, op, n, unit = label.replace("transit time", "transit").split()
            filters.append(Condition(field, op, Decimal(n) * (3600 if unit == "hours" else 1000)))
        elif label.endswith((" kg", " L")):
            opts.update(metric="cost")
            opts["mass" if label.endswith("kg") else "size"] = Decimal(label.split()[0]) * 1000
        elif label.endswith(" hours"):
            opts.update(metric="reliability", seconds=Decimal(label.split()[0]) * 3600)
        elif label == "promised date":
            opts.update(metric="reliability")
        elif label not in ("**Deliveries**", "historical Olist"):
            raise ValueError(label)
    if isinstance(key["expected"], list):
        if filters[0].field == "warehouse":
            opts.update(metric="flow", event="flow")
        else:
            opts.update(metric="delay", party=filters[0].field)
    return Plan(start=start, end=end, filters=tuple(filters), **opts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--expected-total", type=int, default=72)
    args = parser.parse_args()
    score = runpy.run_path(str(HERE / "benchmark-parcel-planner.py"))["trajectory"]
    steps = json.loads((args.folder / "unseen-keys.json").read_text())
    with tempfile.TemporaryDirectory(prefix="condition-check-", dir="/tmp") as tmp:
        PostgresServer._lock = fasteners.InterProcessLock(str(Path(tmp) / "pg.lock"))
        db = pgserver.get_server(Path(tmp) / "data", cleanup_mode="stop")
        try:
            url = db.get_uri()
            initialize_database(url, "parcel-demo", parcel_demo=False)
            with connect(url, "parcel-demo") as conn, conn.transaction():
                preload(conn, replay=date(2026, 12, 19))
                conn.execute("SET LOCAL TIME ZONE 'America/Sao_Paulo'")
                names = {
                    value: field for field, values in catalog(conn, Access()).items() for value in values
                }
                total, bad = 0, 0
                for case in steps:
                    for i, step in enumerate(case.get("checks", [])):
                        if step["expected"] is None:
                            continue
                        plan = key_plan(step, names)
                        text = execute(conn, plan, Access())
                        mock = {
                            "status": 200,
                            "checked": True,
                            "label": "Parcel demo",
                            "decision": "model",
                            "answer": text,
                        }
                        total += 1
                        if score({"checks": [step]}, [mock]) != "passed":
                            bad += 1
                            print(case["id"], i, step, text, sep="\n")
                print("Checked", total, "mismatched", bad)
                if bad or total != args.expected_total:
                    raise ValueError("Missing or inconsistent reference answers")
        finally:
            db._cleanup()
            atexit.unregister(db._cleanup)


if __name__ == "__main__":
    main()
