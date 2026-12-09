# First-time LogisticsNerd walkthrough

December 8, 2026

## What I tested

I opened LogisticsNerd in a clean browser and treated the chat as the instruction manual. I used the app’s normal controls and asked the chat again when its directions did not match the screen. The practice order used the built-in example. The workspaces used fictional records in a disposable local PostgreSQL database. The assistant ran the cached Ministral 3 8B model on-device. The user still chose each action in the browser.

## Practice order

The first model-only pass mixed demo receiving with the persistent Purchasing form. It asked for a warehouse and a delivery reference that the demo does not ask for. It also said eight units would still be missing after receiving seven. The actual order already had four reserved, so that receipt brought it to 11 of 15 and left four missing. More screen context alone still produced an unavailable reserve button after purchase approval.

The app then supplied a checked next step for the prepared demo. The retest reached **Fulfilled** by following seven chat instructions in order. The user created the order, reserved stock, compared suppliers, approved both purchases, received seven and four units, and fulfilled the order. Two units remained on hand for the other order. The checked practice instructions were labelled separately from model replies.

## Persistent workspace

| Milestone | What happened |
| --- | --- |
| Business setup | Ministral found Business setup & records and guided me through creating the fictional workspace after I described the setup form. |
| Item and customer | Ministral initially invented quantity and price fields for Items. Giving it the actual labels removed the invented fields but it still misclassified Description. Giving it explicit required flags resolved the tested case. It identified SKU and Name as required and the order line as the place for the ten units. |
| Order and Purchasing handoff | I created the order header and opened its order lines. Ministral twice told me that `1000` minor units equalled USD 1.00. I stopped before saving. I wired the app’s existing money parser into guidance for explicit USD amounts on a visible unit-price field. The browser then showed **Checked price** and `100`. I saved the line, confirmed the stored amount, and submitted the order to Purchasing. |
| Supplier, quote and draft | Ministral initially sent me to the quote form despite the missing supplier. After I reported the empty dropdown, it correctly guided me to Suppliers in Business setup & records. I added a fictional supplier, then created and saved the quote, draft purchase and ten-unit purchase line. |
| Allocation | Purchasing displayed customer line `#4 · local:customer_orders:1 · Wooden Train`. I asked how to verify it belonged to `ORD-001`. Ministral first told me to select it after refreshing without checking the order. When asked again, it redirected me to the Order workflow demo. I stopped before saving the allocation. A separate read-only check confirmed that the actual **Customer orders** table in **Business setup & records** lists `ORD-001` as record `#1`. |

Required-field flags describe the current browser form. More conditions may apply when the app validates a record. The guide receives labels and required flags from the form. Entered field values are excluded from that automatic context.

## Result

The redesigned chat supported the full practice order with app-checked steps. The persistent walkthrough reached the purchase draft and failed at verifying the customer order for allocation. Approval, receiving and shipping were outside the completed portion of this test. The final browser run had zero external requests and zero page errors. The production build and 312 automated tests passed.

## Try the local preview

Run the cached model and app in separate terminals on the development Mac:

```sh
bash scripts/run-local-guide.sh
LOGISTICS_GUIDE_OLLAMA_PORT=11438 npm run dev
```

Open **Ask LogisticsNerd** and choose **Walk me through my first order**. The practice workflow runs without a database. Persistent workspaces use the app’s normal local backend. The assistant is a read-only preview for the local development or preview server.

## December 9 supervised rerun

The fictional order reached **Delivered**. One shipment carried six units and the other carried four, each with a different carrier and tracking reference. The local app read back ten shipped, ten delivered and zero remaining reserved. Each shipment had one inventory movement and one delivered event.

This browser walkthrough started with an empty workspace and a provisioned fictional approver. It used the cached Ministral 3 8B model, a disposable local PostgreSQL database, one customer, one item and one supplier. The browser asked the chat for guidance before each unfamiliar operation and used the normal workspace controls to complete it. The supervisor supplied missing directions, reviewed approval and verified the exact references and allocations for both physical receipts. The browser recorded 23 workspace writes, zero external requests and zero page errors.

| Milestone | What happened |
| --- | --- |
| Start and submit the order | The first question got a generic clarification. The setup and submission answers described what the features do but omitted the fields and controls needed to finish. The supervisor pointed out the Business workspace and **Submit to purchasing**. The price check accurately converted USD 2.00 to 200 minor units. |
| Quote, draft and purchase line | The empty Supplier dropdown got a generic clarification. The combined quote question triggered a request to choose a price field and left the quote terms unanswered. Naming the field gave the correct 100 minor units. The draft answer explained the supplier, currency and quote relationship. The supervisor supplied the form sequence. |
| Verify and allocate | The chat correctly explained how to match the Business **Record** number to Purchasing’s internal order reference and then verify the demand line. The action review verified the selected purchase and demand lines and the quantity of ten before showing **Save allocation**. |
| Approve and receive | The guide correctly described approval as partial and listed what the authorized approver still had to verify. The first receipt question inherited the approval selector and got an instruction to choose a purchase for approval. The second receipt question got a generic clarification. The supervisor checked the original delivery references, allocation ID, customer line and outstanding quantities before recording either receipt. |
| Split, dispatch and deliver | The split planner verified six units available and kept the other four pending. The draft and dispatch reviews confirmed the exact order and shipments. When asked how to add reserved items, the chat repeated draft-creation instructions. The delivery answer described the status change and omitted the carrier-update control and the effect on stock. The supervisor used the relevant form in both cases. |

The walkthrough completed under supervision. The action reviews worked, and a first-time user still needed help with setup, purchasing, receiving and delivery controls. The test’s initial final assertion looked for a quantity on the shipment detail response. The corrected verification summed the saved shipment lines and matched them to the inventory movements.

## December 9 walkthrough after workspace guidance

Two separate browser runs exercised **Guided** and **Concise** receiving. Both covered a normal receipt, a missing field, a malformed split, a wrong allocation, a quantity above the outstanding limit, a saved receipt with a failed refresh, and a lost save response. In the lost-response case, the database contained the receipt while the browser lacked confirmation. The guide told the operator to check the original reference before submitting again.

A separate browser run used **Guide me through my own order** from a blank workspace. It required the chat to identify the relevant control or check at 37 checkpoints and stopped if an answer was missing. It completed setup, customer order submission, one quote-backed purchase, allocation, authorized approval, two partial receipts, split planning, and delivery. The chat identified a missing business name and a missing dispatch reference during the run. The order finished with 10 units delivered across two shipments of 6 and 4, with one carrier per shipment, no remaining reservation, no external requests and no browser errors.

The core handoffs used the app’s checked controls and form state. Offline Ministral selected the audited guide for matching the Business order number to the Purchasing demand line. The scripted operator supplied fictional purchase and delivery documents and followed the app’s approval and receipt checks. This exercised one complete workflow. A usability session with people new to logistics is still needed to measure how easily they discover the guide and recover from unfamiliar errors.
