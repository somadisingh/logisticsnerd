# Parcel reports in Ask LogisticsNerd

## Try the five questions

On the provisioned Mac, run `npm run demo:parcels` from the repository. Wait for the temporary demo message, open [LogisticsNerd](http://127.0.0.1:5187/), and click **Ask LogisticsNerd**. The **Try a parcel demo question** menu fills the composer. Edit the text and press Enter. No business setup or record selection is needed. Ctrl+C stops the services and discards this temporary database. Relaunching moves the sample to the latest 26 weeks.

| Example question | Example result from the December 18, 2026 replay |
| --- | --- |
| How late were shipments to customer Sol Stores last month, in hours and as a fraction of transit time? | November 1–30. 13 of 132 deliveries were late. 3,356.78 late hours divided by 38,537.58 transit hours gives 8.71%. |
| Show the delay for shipper Atlas Supply in the last 30 days. | November 18–December 17. 28 of 470 deliveries were late. 4,395.62 late hours divided by 60,970.58 transit hours gives 7.21%. |
| How many goods entered warehouse SP01 over the last 30 days? How many left? | 874 units received and 911 shipped. The warehouse used 37 units of earlier stock. |
| How much does it cost to ship a 1 kg, 10 L item to Rio de Janeiro? | Historical median BRL 16.47 across 25 similar parcels. The middle half cost BRL 15.67–17.73. |
| Which carriers delivered within 7 days from SP01 to Rio de Janeiro? | Pico Express 154/370 (41.6%), Swift Parcel 147/400 (36.8%), Luna Freight 158/437 (36.2%). All missed the target more often than they met it. |

Use a complete question each time. Try other names or a shorter period.

| Field | Supported values |
| --- | --- |
| Customers | Azul Market, Lima Home, Sol Stores, Coral House, Serra Goods, Verde Shop |
| Shippers (senders) | Atlas Supply and Nova Trade at SP01, Cedar Textiles and Vale Goods at IB01 |
| Warehouse | SP01 in São Paulo or IB01 in Ibitinga |
| Destination | São Paulo, Rio de Janeiro, Belo Horizonte |
| Period | Last month, last 30 days, past 2 weeks, last 3 months, yesterday, this month, or two inclusive YYYY-MM-DD dates in the replay window |
| Parcel size | Grams or kg and cm³, L or m³. Use digits and a decimal point. |
| Transit goal | Within 72 hours or within 7 days, for example. Without a goal the comparison uses each promised date. |

Stock Ministral selects the operation, filters, grouping, ordering and dates. A local authenticated service checks these against the authorized catalog, converts measurements and executes parameterized SQL. Analytics require the local model and the parcel workspace. Hosted and ordinary workspaces do not expose the demo. Check the displayed scope before relying on a result.

## What the numbers mean

- **Delay** uses completed deliveries in the requested period. Each late duration is the positive part of delivery time minus the end of the promised day. The fraction divides the sum of those durations by all dispatch-to-delivery hours, including early and on-time trips. Early deliveries cannot offset late ones. The default period is 30 days.
- **Warehouse flow** sums received units and the magnitude of negative shipment movements by their actual movement dates. The default is 30 days. The ledger includes receipts for stock still on hand and dispatches still in transit. The delivery reports exclude those open movements.
- **Freight** uses BRL centavos and one item per shipment. Comparisons use the same city and optionally a named warehouse. Each dimension must be between 1/1.5 and 1.5 times the request. The estimate uses the median and quartiles of up to 25 nearest matches by squared log ratios of grams and cubic centimeters. Fewer than five matches produce no estimate. These are historical charges, with no adjustment for inflation, packing, speed or current tariffs.
- **Carrier performance** shows successes, deliveries and percentages. The threshold uses elapsed hours from dispatch. Results with fewer than ten observations appear last and carry a warning. Carrier identities are fictional. Differences between their rates reflect sampling variation and cannot establish real carrier quality.
- Freight and carrier reports default to the full 182 days. All dates use São Paulo local time. The last complete calendar month differs from a rolling 30-day window. A persistent demo stays anchored to its first load date. The reply displays the actual date range.

## Data and validation

The data in [olist.sql](../supabase/demo/olist.sql) is adapted from the [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), distributed here for educational use under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). Retain attribution and the same license when sharing adapted data. Keep it out of commercial installations. No source customer identifiers, addresses, reviews or order IDs are in the SQL.

The builder joins orders, order items, products, sellers and customers from the Kaggle archive. The source contains 99,441 orders. Filtering retains delivered single-item orders on six routes with positive freight, weight and volume, ordered timestamps and a promise after dispatch. Transit is capped by excluding 11 observations over 60 days. The source's midnight estimated dates are interpreted as allowing the full day. The resulting 6,718 parcels include 423 late deliveries (6.30%).

| Origin | Destination | Deliveries | Late | Median transit hours | Median freight BRL |
| --- | --- | ---: | ---: | ---: | ---: |
| SP01 | São Paulo | 3,567 | 116 | 43.20 | 8.72 |
| SP01 | Rio de Janeiro | 1,207 | 139 | 195.66 | 15.37 |
| SP01 | Belo Horizonte | 493 | 33 | 150.24 | 15.28 |
| IB01 | São Paulo | 890 | 55 | 150.39 | 13.37 |
| IB01 | Rio de Janeiro | 407 | 71 | 290.86 | 18.04 |
| IB01 | Belo Horizonte | 154 | 9 | 210.82 | 17.68 |

Each original parcel appears once in delivery reports. The builder keeps the route, delivery weekday, clock time, weight, volume, freight and both time intervals together. A deterministic hash assigns a recent week, a repeat customer in the same city, a sender at the same origin and a fictional carrier. A warehouse represents the seller city. Receipts are simulated one to five days before dispatch and grouped by warehouse and day. Inventory groups use product category and one-kilogram weight bands. Parcel measurements remain exact. To avoid a drop in recent dispatches caused by selecting only completed deliveries, the SQL repeats the schedule one cycle (182 days) ahead and retains only receipts and dispatches that would already have occurred. These extra parcels have no delivery event. Checks require one prior matching receipt for each shipped unit, no future events, and the same total of 6,718 units in and out over a complete cycle. Shorter periods can have a net gain or loss. This models steady demand without seasonal trends or observed warehouse operations.

[parcels.sql](../supabase/demo/parcels.sql) fills the existing bindings, receipts, reservations, shipments, dispatches, events and stock ledger with normal guards active. The demo-only parcel table supplies party links, destination, precise dispatch and promise times, size and freight. No operational customer orders are submitted. The import rolls back on missing joins, duplicate deliveries, incorrect late counts, sparse carrier groups, unmatched stock or any difference in the multiset of route, size, freight, transit and lateness values. Every carrier has at least 46 deliveries on each route in the full replay.

The builder's holdout check excludes entire products using the original product ID modulo five. It could estimate 1,173 of 1,214 held-out deliveries (96.6%). On those same cases the median absolute percentage error was 6.64% versus 18.29% for a city-only median. The 90th percentile was 29.69%. This checks historical interpolation within the six selected routes. It does not test present-day rates.

## Run or reproduce

The SQL is self-contained. No download or cloud database is needed to run the demo. The temporary launcher uses the project's development dependencies, ports 5187 and 8001, and the provisioned Mac stock Ministral MLX cache on port 11439. The launcher verifies the bundled previous 109 adapter and activates it for the coverage decision. See the [evaluation and known limits](parcel-sft16-daily/README.md).

For a persistent test, configure a **separate empty local PostgreSQL database** with the usual local settings and `LOGISTICS_BUSINESS_KEY=parcel-demo`. Set the same business key for Vite and the API. Run the following command before starting the normal local API and Vite. The parcel planner uses the local MLX backend with the 109 coverage adapter. Use `LOGISTICS_GUIDE_BACKEND=mlx` for local parcel testing.

```sh
.venv/bin/python -m logistics_persistence.migrate --parcel-demo
```

The flag loads the fixture after standard migrations in the same transaction. Identical reruns preserve the original dates and row counts. The preload refuses other business keys, occupied workspaces or changed fixture versions. Normal migrations skip it.

To reproduce the calibration, save the [Kaggle archive](https://www.kaggle.com/api/v1/datasets/download/olistbr/brazilian-ecommerce) as `.local-planning/olist/olist.zip`. The builder checks the archive digest and compares generated SQL byte for byte. Omit `--check` only when intentionally rebuilding the fixture.

```sh
.venv/bin/python scripts/build-parcel-demo.py .local-planning/olist/olist.zip --check
.venv/bin/python scripts/test-postgres.py -p test_parcel_demo.py
.venv/bin/python scripts/test-postgres.py -p test_semantics.py
npm run test:parcels
```

The browser suite checks 24 turns including menu examples, counts, grouped statistics, corrections and unavailable conditions. It reports known interpretation failures and exits with a failure status when a response misses its expectation. PostgreSQL tests reconstruct delays and carrier performance from shipment events, check warehouse and price calculations, and verify isolation, replay and rollback.

To capture a fresh set of shareable PNGs, leave `npm run demo:parcels` running, then run `node scripts/capture-parcel-chat.mjs` from a second terminal. The capture uses a new browser context per question, requires live inference and checks that the conversation and controls fit on screen. Files go to `.local/parcel-screenshots/` by default. Pass an output directory as the first argument to change it.
