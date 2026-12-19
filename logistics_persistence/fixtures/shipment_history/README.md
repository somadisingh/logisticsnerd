# Shared fictional fixture for Logistics Nerd team testing

Everything here is invented. No real customer, carrier or shipment is represented.

## Files

- `shipments.csv` - 30 shipments over 1-30 November 2026, all times UTC.
  Columns: shipment_id, warehouse, destination_city, destination_state, customer, carrier,
  item, item_name, quantity, weight_kg, volume_m3, cost_usd, dispatched_at,
  promised_delivery, delivered_at, status.
  `delivered_at` is empty and status is `in_transit` for the one undelivered shipment.
- `warehouse_movements.csv` - goods in (receipts) and out (dispatches) for both warehouses,
  same window. Columns: movement_id, movement_type, warehouse, date, item, quantity,
  shipment_id, note.
- `expected_answers.md` - the five team-testing scenarios answered from these two files,
  with the arithmetic shown.

## Fixed facts

- Warehouses: W1 Northgate DC, W2 Riverside DC.
- Carriers: BlueRail, CoastalFreight, SummitExpress.
- Destinations: Boston MA, Philadelphia PA, Richmond VA, Columbus OH, Atlanta GA.
- Items: IT-100 Steel bracket 2.5 kg / 0.004 m3, IT-200 Ceramic tile case 18.0 kg / 0.032 m3,
  IT-300 Lamp assembly 6.4 kg / 0.055 m3.
- Cost rate card: lane base fee + 0.85 USD per kg + 45 USD per cubic metre on the full quantity.
  Base fees: L1 120, L2 135, L3 150, L4 165, L5 190.
- On time means delivered at or before the promised time.

## Status of the seed

Rows are unchanged from the files shared with the team on 2026-12-17.
`python -m logistics_persistence.seed --shipment-history` (after migrations)
loads them through the existing stock/shipment commands, replay-safely.
Shipment rows in the current schema carry carrier, dispatch date and tracking
events, but not destination city, weight, volume or promised date; the loader
keeps those exact values on the tracking-event detail, item/customer binding
snapshots and demand budget/required-by date, with these CSVs as the source
of truth for the five scenario answers.
