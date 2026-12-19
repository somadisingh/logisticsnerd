# Expected answers for the shared fixture (computed from the CSVs)

Window: 1 November 2026 to 30 November 2026, all times UTC. Thirty shipments, five lanes, three carriers.

## 1. Delay by customer, November

| Customer | Delivered | Late | Total hours late | Total hours in shipment | Hours late / hours in shipment |
|---|---|---|---|---|---|
| Acme Foods | 6 | 3 | 92.0 | 572.0 | 0.1608 |
| Bellwether Toys | 6 | 5 | 121.0 | 607.0 | 0.1993 |
| Cedar Hardware | 6 | 5 | 140.0 | 768.0 | 0.1823 |
| Dunmore Pharma | 6 | 4 | 180.0 | 810.0 | 0.2222 |
| Eastline Apparel | 5 | 4 | 64.0 | 709.0 | 0.0903 |

## 2. Delay by carrier (shipper), November

| Carrier | Delivered | Late | Total hours late | Total hours in shipment | Hours late / hours in shipment |
|---|---|---|---|---|---|
| BlueRail | 10 | 4 | 30.0 | 1024.0 | 0.0293 |
| CoastalFreight | 10 | 10 | 299.0 | 1301.0 | 0.2298 |
| SummitExpress | 9 | 7 | 268.0 | 1141.0 | 0.2349 |

## 3. Goods in and out by warehouse, November

| Warehouse | Receipts (lines) | Units received | Dispatches (lines) | Units dispatched |
|---|---|---|---|---|
| W1 Northgate DC | 5 | 1210 | 18 | 442 |
| W2 Riverside DC | 4 | 1090 | 12 | 282 |

## 4. Shipping cost

Cost is a fixed rate card: lane base fee + 0.85 USD per kg + 45 USD per cubic metre, on the full shipment quantity.

| Lane | Warehouse to city | Base fee |
|---|---|---|
| L1 | W1 Northgate DC to Boston, MA | 120 |
| L2 | W1 Northgate DC to Philadelphia, PA | 135 |
| L3 | W2 Riverside DC to Richmond, VA | 150 |
| L4 | W2 Riverside DC to Columbus, OH | 165 |
| L5 | W1 Northgate DC to Atlanta, GA | 190 |

Worked example: 10 units of IT-100 (2.5 kg, 0.004 m3 each, so 25 kg and 0.04 m3) from W1 to Boston, MA: 120 + 0.85*25 + 45*0.04 = 143.05 USD.

## 5. Carrier reliability by lane, November

On time means delivered at or before the promised time. The undelivered shipment counts as a failure and is listed separately.

| Lane | Carrier | Shipments | On time | Late | Undelivered | On-time rate |
|---|---|---|---|---|---|---|
| W1 to Boston | BlueRail | 2 | 2 | 0 | 0 | 1.000 |
| W1 to Boston | CoastalFreight | 2 | 0 | 2 | 0 | 0.000 |
| W1 to Boston | SummitExpress | 2 | 1 | 1 | 0 | 0.500 |
| W1 to Philadelphia | BlueRail | 2 | 1 | 1 | 0 | 0.500 |
| W1 to Philadelphia | CoastalFreight | 2 | 0 | 2 | 0 | 0.000 |
| W1 to Philadelphia | SummitExpress | 2 | 0 | 2 | 0 | 0.000 |
| W2 to Richmond | BlueRail | 2 | 1 | 1 | 0 | 0.500 |
| W2 to Richmond | CoastalFreight | 2 | 0 | 2 | 0 | 0.000 |
| W2 to Richmond | SummitExpress | 2 | 0 | 2 | 0 | 0.000 |
| W2 to Columbus | BlueRail | 2 | 2 | 0 | 0 | 1.000 |
| W2 to Columbus | CoastalFreight | 2 | 0 | 2 | 0 | 0.000 |
| W2 to Columbus | SummitExpress | 2 | 0 | 2 | 0 | 0.000 |
| W1 to Atlanta | BlueRail | 2 | 0 | 2 | 0 | 0.000 |
| W1 to Atlanta | CoastalFreight | 2 | 0 | 2 | 0 | 0.000 |
| W1 to Atlanta | SummitExpress | 2 | 1 | 0 | 1 | 0.500 |
