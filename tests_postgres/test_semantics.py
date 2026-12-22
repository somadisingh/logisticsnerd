from datetime import date, timedelta
import os
from unittest.mock import patch
from fastapi.testclient import TestClient
from logistics_persistence.api import Settings, create_app
from logistics_persistence.db import connect
from logistics_persistence.migrate import initialize_database
from logistics_persistence.parcel_demo import preload
from logistics_persistence.semantics.catalog import Access, Plan, Condition
from logistics_persistence.semantics.planner import PlanningRequest, model_request
from logistics_persistence.parcel_reports import Clarify
from .common import PostgresCase
from . import test_parcel_demo


class SemanticApiTests(PostgresCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.demo = test_parcel_demo.ParcelDemoTests.new_database.__func__(cls)
        initialize_database(cls.demo, "parcel-demo")
        with connect(cls.demo, "parcel-demo") as conn, conn.transaction():
            preload(conn, replay=date(2026, 12, 19))

    def test_complement_partition_and_monotonicity(self):
        # Probe multiple windows and boundaries using the real compiled predicates.
        from logistics_persistence.semantics.execute import catalog, population

        with connect(self.demo, "parcel-demo") as conn, conn.transaction():
            conn.execute("SET TRANSACTION READ ONLY")
            conn.execute("SET LOCAL TIME ZONE 'America/Sao_Paulo'")
            catalog(conn, Access())
            # Materialize the reference once on the client. No application query builder.
            rows = conn.execute(
                "SELECT grams,delivered_at::date AS delivery_day FROM demo_deliveries"
            ).fetchall()
            through = date(2026, 12, 18)
            # 20 windows × 25 real thresholds × two sides of the boundary.
            # Use values present in the data so changing > to >= is observable.
            weights = sorted({r["grams"] for r in rows})
            thresholds = [weights[i * (len(weights) - 1) // 24] for i in range(25)]
            for days in (1, 2, 3, 6, 7, 8, 13, 14, 15, 28, 29, 30, 31, 45, 60, 90, 120, 150, 181, 182):
                last = [r["grams"] for r in rows if (through - r["delivery_day"]).days < days]
                before = len(last)
                for grams in thresholds:
                    counts = []
                    for op in (">", "<="):
                        p = Plan(
                            "count",
                            through - timedelta(days=days - 1),
                            through,
                            (Condition("weight", op, grams),),
                        ).validate(Access())
                        prefix, args = population(p, Access())
                        counts.append(
                            conn.execute(prefix + "SELECT count(*) AS n FROM eligible", args).fetchone()[
                                "n"
                            ]
                        )
                    self.assertEqual(counts[0], sum(w > grams for w in last))
                    self.assertEqual(sum(counts), len(last))
                    self.assertLessEqual(counts[0], before)
                    before = counts[0]

    @classmethod
    def scale_probe(cls, factor):
        from time import monotonic
        from logistics_persistence.semantics.execute import catalog, execute

        with connect(cls.demo, "parcel-demo") as conn:
            conn.execute(
                """CREATE TEMP TABLE demo_deliveries AS
                SELECT d.shipment_id+1000000::bigint*copy AS shipment_id,d.customer,d.shipper,d.warehouse,
                       d.carrier,d.destination,d.delivered_at,d.grams,d.promised_by,d.transit_seconds,d.late_seconds
                FROM logistics.demo_deliveries d CROSS JOIN generate_series(1,%s) copy""",
                (factor,),
            )
            conn.execute("ANALYZE pg_temp.demo_deliveries")
            started = monotonic()
            with conn.transaction():
                conn.execute("SET TRANSACTION READ ONLY")
                conn.execute("SET LOCAL TIME ZONE 'America/Sao_Paulo'")
                catalog(conn, Access())
                p = Plan("count", date(2026, 11, 1), date(2026, 11, 30), (), group="warehouse")
                result = execute(conn, p, Access())
            return result, round((monotonic() - started) * 1000)

    def test_scale_and_concurrent_reads(self):
        from concurrent.futures import ThreadPoolExecutor

        for factor in (1, 10, 100):
            result, ms = self.scale_probe(factor)
            self.assertIn(f"IB01 · {232 * factor:,}", result)
            self.assertIn(f"SP01 · {825 * factor:,}", result)
            print(f"\n{6718 * factor} temporary rows, lookup and grouped count {ms} ms", flush=True)
        with ThreadPoolExecutor(max_workers=4) as pool:
            outputs = list(pool.map(self.scale_probe, [1, 1, 1, 1]))
        self.assertEqual(len({o[0] for o in outputs}), 1)

    def test_skew_ties_and_invalid_sources(self):
        from logistics_persistence.semantics.execute import catalog, execute

        with connect(self.demo, "parcel-demo") as conn:
            conn.execute("""CREATE TEMP TABLE demo_deliveries AS
                SELECT id shipment_id,'River' customer,'Spring' shipper,wh warehouse,'Comet' carrier,
                       'Cork' destination,'2026-12-01'::date delivered_at,'2026-12-02'::date promised_by,
                       100::numeric transit_seconds,0::numeric late_seconds,amt freight_centavos
                FROM (VALUES (1,'West',100),(2,'West',101),(3,'East',102),(4,'East',100000)) f(id,wh,amt)""")
            access = Access()
            names = catalog(conn, access)

            def ask(metric, day=1, **fields):
                p = Plan(metric, date(2026, 12, day), date(2026, 12, 18), (), **fields)
                return execute(conn, p.validate(access), access)

            self.assertIn("1.02 BRL", ask("median", target="freight", group="customer"))
            self.assertIn("250.76 BRL", ask("avg", target="freight", group="customer"))
            self.assertIn("East · 2\nWest · 2", ask("count", group="warehouse", order="desc"))
            self.assertIn("No matching records", ask("median", 18, target="freight"))
            self.assertIn("\n0\n", ask("count", 18))
            for mutation in (
                "INSERT INTO demo_deliveries SELECT * FROM demo_deliveries LIMIT 1",
                "UPDATE demo_deliveries SET promised_by=NULL",
                "UPDATE demo_deliveries SET transit_seconds=0",
            ):
                with self.subTest(mutation=mutation), self.assertRaises(Clarify):
                    with conn.transaction():
                        conn.execute(mutation)
                        catalog(conn, access)
            self.assertEqual(catalog(conn, access), names)

    def test_every_carrier_uses_the_complete_filtered_denominator(self):
        from collections import Counter
        import re

        with connect(self.demo, "parcel-demo") as conn:
            # Reconstruct transit time from shipment events instead of consulting
            # the report view. Vary both filter and transit-target boundaries.
            with conn.transaction():
                conn.execute("SET LOCAL TIME ZONE 'America/Sao_Paulo'")
                rows = conn.execute("""SELECT d.carrier, p.grams, p.destination, w.external_key AS origin,
                    e.occurred_at - p.dispatched_at AS duration, e.occurred_at::date AS completed
                    FROM demo_parcels p JOIN shipment_events e USING(shipment_id)
                    JOIN shipment_dispatches d USING(shipment_id)
                    JOIN shipment_lines l USING(shipment_id)
                    JOIN stock_reservations r ON l.reservation_id=r.id
                    JOIN core_bindings w ON w.id=r.location_id WHERE e.event='delivered'""").fetchall()
            anchor = date(2026, 12, 19)
            self.assertEqual(len(rows), 6718)
            for origin in ("IB01", "SP01"):
                for city in ("Sao Paulo", "Belo Horizonte", "Rio de Janeiro"):
                    subset = [
                        r
                        for r in rows
                        if r["origin"] == origin
                        and r["destination"] == city
                        and (anchor - r["completed"]).days <= 84
                        and r["grams"] >= 800
                    ]
                    totals = Counter(r["carrier"] for r in subset)
                    for hours in (72, 168, 288):
                        hits = Counter(
                            r["carrier"] for r in subset if r["duration"].total_seconds() <= hours * 3600
                        )
                        q = (
                            f"Which carriers were reliable from {origin} to {city} within {hours} hours "
                            "for parcels weighing at least 800 g in the past 84 days?"
                        )
                        with self.subTest(question=q):
                            selection = dict(
                                measure="carrier_reliability",
                                calendar="default",
                                matching="include",
                                bindings={
                                    origin: "warehouse",
                                    city: "city",
                                    f"{hours} hours": "transit_at_most",
                                    "800 g": "weight_at_least",
                                    "84 days": "lookback",
                                },
                            )
                            result = model_request(
                                conn,
                                PlanningRequest(question=q, selection=selection),
                                Access(frozenset({origin})),
                            )
                            self.assertTrue(result["verified"], result)
                            text = result["answer"]
                            self.assertEqual(text.count("%"), len(totals))
                            for name, total in totals.items():
                                match = re.search(re.escape(name) + r" +(\d+)/(\d+) \(\*\*([\d.]+)%", text)
                                self.assertIsNotNone(match, text)
                                self.assertEqual((int(match[1]), int(match[2])), (hits[name], total))
                                self.assertLessEqual(
                                    abs(float(match[3]) - 100 * hits[name] / total), 0.05001
                                )

    def test_delay_duration_and_fraction_use_the_same_deliveries(self):
        from decimal import Decimal

        with connect(self.demo, "parcel-demo") as conn:
            with conn.transaction():
                conn.execute("SET LOCAL TIME ZONE 'America/Sao_Paulo'")
                rows = conn.execute("""SELECT c.external_key AS customer,s.external_key AS shipper,p.cm3,p.grams,
                    e.occurred_at, p.dispatched_at,p.promised_by FROM demo_parcels p
                    JOIN shipment_events e USING(shipment_id)
                    JOIN core_bindings c ON c.id=p.customer_id
                    JOIN core_bindings s ON s.id=p.shipper_id
                    WHERE e.event='delivered' AND e.occurred_at::date BETWEEN '2026-11-01' AND '2026-11-30'""").fetchall()
            for role in ("customer", "shipper"):
                for party in sorted({r[role] for r in rows}):
                    for gram_limit in (250, 1000, 3000):
                        eligible = [
                            r
                            for r in rows
                            if r[role] == party and r["grams"] <= gram_limit and r["cm3"] >= 5000
                        ]
                        late = [
                            max(0, int((r["occurred_at"] - r["promised_by"]).total_seconds()))
                            for r in eligible
                        ]
                        seconds = sum(
                            int((r["occurred_at"] - r["dispatched_at"]).total_seconds()) for r in eligible
                        )
                        q = (
                            f"Delay hours and fraction for {party} last month with weight no heavier than "
                            f"{gram_limit} grams and volume at least 5 litres"
                        )
                        with self.subTest(question=q):
                            selection = dict(
                                measure=role + "_delay",
                                calendar="last month",
                                matching="include",
                                bindings={
                                    party: role,
                                    f"{gram_limit} grams": "weight_at_most",
                                    "5 litres": "volume_at_least",
                                },
                            )
                            result = model_request(
                                conn, PlanningRequest(question=q, selection=selection), Access()
                            )
                            self.assertTrue(result["verified"], result)
                            text = result["answer"]
                            if not eligible:
                                self.assertIn("No deliveries", text)
                                continue
                            late_count = sum(n > 0 for n in late)
                            noun = "delivery" if late_count == 1 else "deliveries"
                            self.assertIn(f"{late_count} late {noun} out of {len(eligible)}.", text)
                            self.assertIn(f"{Decimal(sum(late)) / 3600:,.2f} hours late", text)
                            self.assertIn(f"{Decimal(seconds) / 3600:,.2f} hours in transit", text)
                            self.assertIn(f"fraction was {Decimal(sum(late)) / seconds:.5f}", text)

    def test_model_endpoint_scoped_and_requires_a_valid_selection(self):
        route = "/internal/parcel-plan"
        settings = Settings(self.demo, "parcel-demo", "owner-token", "local")
        headers = {"Authorization": "Bearer owner-token"}
        with patch.dict(
            os.environ,
            LOGISTICS_PARCEL_WAREHOUSES="IB01",
        ):
            client = TestClient(create_app(settings))
            other = create_app(Settings(self.demo, "other", "owner-token", "local"))
            self.assertFalse(any(r.path == route for r in other.routes))
        query = {"question": "Customer order profile in IB01"}
        self.assertEqual(client.post(route, json=query).status_code, 401)
        selection = dict(
            measure="count_deliveries",
            calendar="default",
            bindings={"IB01": "warehouse"},
            group_by="none",
            rank="none",
            status="all",
        )

        def call(payload):
            return client.post(route, json=payload, headers=headers)

        schema = call(query)
        self.assertEqual(schema.headers["cache-control"], "no-store")
        self.assertIn("schema", schema.json())
        self.assertNotIn("SP01", schema.text)
        self.assertNotIn("answer", schema.json())
        verified = call(dict(query, selection=selection)).json()
        self.assertTrue(verified["verified"], verified)
        self.assertEqual(verified["decision"], "model")
        self.assertIn("**Deliveries**\n1,451", verified["answer"])
        self.assertIn("warehouse IB01", verified["answer"])
        self.assertNotIn("SP01", verified["answer"])
        with patch("logistics_persistence.semantics.planner.execute") as execute:
            preview = call(dict(query, selection=selection, validate_only=True)).json()
            self.assertEqual(preview["resolved"]["group"], "")
            self.assertEqual(preview["resolved"]["filters"], [["warehouse", "=", "IB01"]])
            self.assertNotIn("answer", preview)
            denied = call(dict(query, selection=dict(selection, bindings={}), validate_only=True)).json()
            self.assertFalse(denied["incompatible"])
            self.assertNotIn("resolved", denied)
            for change in [
                dict(bindings={}),
                dict(bindings={"SP01": "warehouse"}),
                dict(measure="anything"),
                dict(group_by="bad"),
                dict(group_by="warehouse"),
                dict(rank="all"),
                dict(calendar="2018"),
                dict(measure="guide"),
            ]:
                denied = call(dict(query, selection={**selection, **change})).json()
                self.assertFalse(denied["verified"])
            denied = call(dict(question="SP01", selection={**selection, "bindings": {"SP01": "warehouse"}}))
            self.assertFalse(denied.json()["verified"])
            self.assertEqual(call(dict(query, selection=dict(selection, sql="SELECT 1"))).status_code, 422)
            execute.assert_not_called()

    def test_model_can_continue_with_missing_detail_under_current_access(self):
        first = dict(
            question="Which supplier's results?",
            selection=dict(measure="shipper_delay", calendar="last month"),
        )
        second = dict(
            question="Kimura",
            selection=dict(
                measure="refine",
                calendar="default",
                group_by="none",
                rank="none",
                status="all",
                bindings={"Kimura": "shipper"},
            ),
        )
        with connect(self.demo, "parcel-demo") as conn:
            pending = model_request(conn, PlanningRequest(**first), Access())
            self.assertTrue(pending["pending"])
            self.assertIn("shipper", pending["answer"])
            unbound = model_request(conn, PlanningRequest(**second, previous=[first]), Access())
            self.assertFalse(unbound["verified"])
            second["question"] = "Atlas Supply"
            second["selection"]["bindings"] = {"Atlas Supply": "shipper"}
            verified = model_request(conn, PlanningRequest(**second, previous=[first]), Access())
            self.assertIn("Atlas Supply", verified["answer"])
            self.assertIn("Nov 1, 2026", verified["answer"])
            self.assertTrue(verified["verified"])
            denied = model_request(
                conn, PlanningRequest(**second, previous=[first]), Access(measures=frozenset({"count"}))
            )
            self.assertFalse(denied["verified"])

    def test_warehouse_windows_against_receipts_and_dispatch_documents(self):
        # The production compiler uses the movement ledger. Independently
        # reconstruct both sides from the original receipt and shipment lines.
        with connect(self.demo, "parcel-demo") as conn:
            anchor = date(2026, 12, 19)
            for warehouse in ("SP01", "IB01"):
                for days in (1, 9, 30, 61, 182):
                    with conn.transaction():
                        source = conn.execute(
                            """
                            SELECT
                             (SELECT sum(l.quantity) FROM receipt_lines l
                              JOIN receipts r ON l.receipt_id=r.id
                              WHERE l.location_id=w.id AND r.received_on >= %s) AS units_in,
                             (SELECT sum(l.quantity) FROM shipment_lines l
                              JOIN shipment_dispatches d USING(shipment_id)
                              JOIN stock_reservations r ON l.reservation_id=r.id
                              WHERE r.location_id=w.id AND d.as_of >= %s) AS units_out
                            FROM core_bindings w
                            WHERE w.kind='location' AND w.external_key=%s""",
                            (anchor - timedelta(days=days), anchor - timedelta(days=days), warehouse),
                        ).fetchone()
                    duration = f"{days} days"
                    req = PlanningRequest(
                        question=f"{warehouse} {duration}",
                        selection=dict(
                            measure="warehouse_flow",
                            calendar="default",
                            bindings={warehouse: "warehouse", duration: "lookback"},
                        ),
                    )
                    result = model_request(conn, req, Access(frozenset({warehouse})))
                    self.assertTrue(result["verified"], result)
                    self.assertIn(f"received {source['units_in']} unit", result["answer"])
                    self.assertIn(f"shipped {source['units_out']} unit", result["answer"])
                    self.assertFalse(model_request(conn, req, Access(frozenset()))["verified"])

    def test_quote_equivalence_and_insufficient_history(self):
        from math import log
        from statistics import median_low

        with connect(self.demo, "parcel-demo") as conn:
            for city in ("Sao Paulo", "Rio de Janeiro", "Belo Horizonte"):
                with conn.transaction():
                    rows = conn.execute(
                        # Open shipments are present in demo_parcels. Only records
                        # with a delivery event can serve as price comparables.
                        """SELECT p.grams, p.cm3, p.freight_centavos, p.shipment_id
                           FROM demo_parcels p JOIN shipment_events e USING (shipment_id)
                           WHERE p.destination=%s AND e.event='delivered'
                             AND (e.occurred_at AT TIME ZONE 'America/Sao_Paulo')::date
                                 BETWEEN %s AND %s""",
                        (city, date(2026, 6, 20), date(2026, 12, 18)),
                    ).fetchall()
                    self.assertEqual(len(rows), len({r["shipment_id"] for r in rows}))
                for g, v in [(500, 5000), (1500, 16000), (900, 8000), (900000, 9000000)]:
                    near = sorted(
                        (
                            log(r["grams"] / g) ** 2 + log(r["cm3"] / v) ** 2,
                            r["shipment_id"],
                            r["freight_centavos"],
                        )
                        for r in rows
                        if g / 1.5 <= r["grams"] <= 1.5 * g and v / 1.5 <= r["cm3"] <= 1.5 * v
                    )[:25]
                    for mass, size in [(f"{g} g", f"{v} cm³"), (f"{g / 1000:g} kg", f"{v / 1000:g} l")]:
                        selection = dict(
                            measure="freight_quote",
                            calendar="default",
                            matching="include",
                            bindings={city: "city", mass: "weight_equal", size: "volume_equal"},
                        )
                        req = PlanningRequest(question=f"{mass} {size} {city}", selection=selection)
                        result = model_request(conn, req, Access())
                        self.assertTrue(result["verified"], result)
                        if len(near) < 5:
                            self.assertIn("at least 5", result["answer"])
                            self.assertNotIn("BRL", result["answer"])
                        else:
                            estimate = median_low(price for _, _, price in near) / 100
                            self.assertIn(f"BRL {estimate:.2f}", result["answer"])

    def test_branching_edits_equal_a_direct_request_or_fail_when_scope_changes(self):
        base = dict(
            measure="count_deliveries",
            calendar="last month",
            rank="none",
            group_by="carrier",
            status="late",
            bindings={"SP01": "warehouse"},
        )
        first = dict(question="SP01", selection=base)

        def change(amount):
            return dict(
                question=amount,
                selection=dict(
                    measure="refine",
                    calendar="default",
                    group_by="none",
                    rank="none",
                    status="all",
                    matching="include",
                    bindings={amount: "weight_greater_than"},
                ),
            )

        with connect(self.demo, "parcel-demo") as conn:
            for amount in ("1 kg", "2 kg", "4 kg"):
                prior = [first, change("500 g")]
                amendment = PlanningRequest(previous=prior, **change(amount))
                direct = PlanningRequest(
                    question="SP01 " + amount,
                    selection={
                        **base,
                        "matching": "include",
                        "bindings": {**base["bindings"], amount: "weight_greater_than"},
                    },
                )
                revised = model_request(conn, amendment, Access())
                self.assertTrue(revised["verified"], revised)
                self.assertEqual(revised, model_request(conn, direct, Access()))
                with patch("logistics_persistence.semantics.planner.execute") as execute:
                    denied = model_request(conn, amendment, Access(frozenset({"IB01"})))
                    self.assertFalse(denied["verified"])
                    execute.assert_not_called()

    def test_exposes_one_local_parcel_api(self):
        for business, expected in [("parcel-demo", {"/internal/parcel-plan"}), ("other", set())]:
            app = create_app(Settings(self.demo, business, "owner-token", "local"))
            self.assertEqual(
                {r.path for r in app.routes if r.path.startswith("/internal/parcel")}, expected
            )
