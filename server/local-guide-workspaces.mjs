import { workspaceStages } from '../src/domain/workspace-guide.ts';
import { asksNext, checkedHelp, guideText, helpForm, mentions } from './local-guide-help.mjs';

const pages = { '/business.html': 'business', '/purchasing.html': 'purchasing', '/shipments.html': 'shipping' };
const business = '/business.html';
const purchasing = '/purchasing.html';

// Each milestone names controls from the audited guide and the corresponding workspace.
const guides = {
  business: {
    setup: ['business.setup', 'Enter your business name and currency in the setup form. Select **Create my workspace**. The record tables will appear.', 'Enter the business name and currency, then select **Create my workspace**.'],
    item: ['business.records', 'Open **Items**. Enter a **SKU** (your code for the item) and **Name**, then select **Add record**. Put the quantity on a customer order line.', 'In **Items**, enter **SKU** and **Name**. Quantity belongs on the order line.'],
    customer: ['business.records', 'Open **Customers**, enter the customer’s **Name**, and select **Add record**. You can then choose that customer when you create an order.', 'In **Customers**, enter **Name** and select **Add record**.'],
    supplier: ['business.records', 'Open **Suppliers**, enter the supplier’s **Name**, and select **Add record**. Purchasing uses this record in its **Supplier** list.', 'In **Suppliers**, enter **Name** and select **Add record**.'],
    location: ['business.records', 'Open **Locations**, enter the name of the place where you keep the goods, and select **Add record**. Choose that place in the receiving form later.', 'In **Locations**, enter **Name** and select **Add record**.'],
    order: ['business.draft-order', 'Open **Customer orders**. Enter **Order number**, **Customer**, **Order date**, and **Currency**, then select **Add record**. Add the goods on a separate order line.', 'In **Customer orders**, create the header with order number, customer, date, and currency.'],
    line: ['business.draft-order', 'Open **Customer order lines**. Choose the exact **Customer order** and **Item**. Enter **Quantity** and **Unit price (minor units)**, then select **Add record**. For USD, enter cents. Add **Required by** if the customer gave you a deadline.', 'In **Customer order lines**, enter the matching order, item, quantity, and unit price in minor units. Add the deadline if one applies.'],
    submit: ['business.submit-order', 'In **Customer orders**, find the exact order number and check its saved lines. Use **Submit to purchasing** on that order and read the confirmation. Submission locks the order and its lines.', 'Verify the order and its active lines, then use **Submit to purchasing** on that order. Submission locks the records.'],
    purchasing: ['business.submit-order', 'Open **Purchasing** and find the submitted line in **Customer demand**. Compare the item and ordered quantity before you buy anything.', 'Open **Purchasing → Customer demand** and verify the submitted line.', purchasing],
  },
  purchasing: {
    demand: ['purchasing.read-demand', 'Check **Customer demand** for your order and item. If the order is missing, open **Business setup & records** and check that you submitted it to Purchasing.', 'Verify the line in **Customer demand**. Submit the order in Business if it is still a draft.', business],
    supplier: ['purchasing.quote', 'The **Supplier** list needs an active supplier. Open **Business setup & records → Suppliers**, add the supplier’s name, then return to Purchasing and refresh.', 'Add or restore the supplier in **Business setup & records → Suppliers**, then refresh Purchasing.', business],
    item: ['purchasing.quote', 'The **Item** list needs an active item. Open **Business setup & records → Items**, add or restore it, then return to Purchasing and refresh.', 'Add or restore the item in **Business setup & records → Items**, then refresh Purchasing.', business],
    quote: ['purchasing.quote', 'In **Record a supplier quote**, choose the supplier and item from the actual quote. Enter **Priced quantity**, **Available quantity**, **Unit price in minor units**, **Currency**, **Expected delivery date**, and **Quote expiry**. Compare the form with the quote before using **Save quote version**.', 'Enter supplier, item, priced quantity, capacity, unit price in minor units, currency, delivery date and expiry in **Record a supplier quote**. Verify the actual terms before saving.'],
    draft: ['purchasing.draft-and-line', 'In **Create a purchase draft**, pick the quote’s supplier and currency. Use **Create draft**. The new purchase appears as an option under **Add a purchase line**.', 'Create the purchase draft for the quote’s supplier and currency.'],
    line: ['purchasing.draft-and-line', 'In **Add a purchase line**, choose the **Draft purchase** and the matching **Quote version**. Check the exact priced **Quantity** the form fills in, then use **Add line**.', 'Match the draft and quote version. Confirm the exact priced quantity in **Add a purchase line**.'],
    allocation: ['purchasing.allocate', 'In **Allocate to a customer**, match the draft purchase line to the intended customer demand line and enter the quantity. Use **Review a form action → Save allocation** in chat to verify the exact records before getting save instructions.', 'Match both lines and quantity, then use **Review a form action → Save allocation** for the verified records.'],
    approval: ['purchasing.approve', 'An authorized person must check the draft’s quote terms and expiry, dates, shortage, stock, full allocation and cost. In **Review and approve**, choose the exact **Draft purchase to approve**. **Approve purchase** is the form’s approval control. Approval adds no stock.', 'Verify authorization, quote and expiry, dates, usable stock, shortage, allocation and cost. Use the **Review and approve** form for the exact draft.'],
    receiving: ['receiving.record-delivery', 'When the physical goods arrive, open **Help with receiving**. Have the supplier’s delivery document ready so you can check the original reference.', 'Use **Help with receiving** when the physical goods and their delivery reference are available.'],
  },
  shipping: {
    order: ['shipping.plan-quantity', 'In **Choose a customer order**, select the exact **Customer order**. Compare the order number and item before you plan a shipment.', 'Select and verify the exact **Customer order** in Shipping.'],
    stock: ['shipping.plan-quantity', 'There are no units available to plan for the current order selection. Check **Available to plan** in Shipping. If the goods have not arrived yet, open **Purchasing** to check the receipt.', 'Check **Available to plan** for this order. Check the receipt in Purchasing if goods are still due.', purchasing],
    draft: ['shipping.create-draft', 'Check the **Customer order**, then enter a unique **Shipment number** under **Prepare a shipment**. Use **Review a form action → Create shipment draft** in chat. A draft records the plan and keeps the stock in the warehouse.', 'Enter a unique shipment number, then use **Review a form action → Create shipment draft** for the exact order.'],
    items: ['shipping.plan-quantity', 'In **Add reserved items**, choose the **Reserved stock** for the intended draft. Enter a **Quantity** at or below **Available to plan**. **Add shipment line** is the form’s save control. Check the saved quantity on that shipment.', 'Select matching **Reserved stock**. Stay within **Available to plan** when adding the shipment line.'],
    dispatch: ['shipping.dispatch', 'Check the draft’s saved items. Under **Dispatch this shipment**, enter **Carrier**, **Dispatch date**, and either an existing **Tracking reference** or **Label reference**. Then use **Review a form action → Dispatch shipment** for the exact shipment.', 'For the verified draft, enter carrier, dispatch date, and a tracking or label reference. Use **Review a form action → Dispatch shipment**.'],
    delivery: ['shipping.delivery-events', 'After the carrier confirms delivery, verify the shipment. In **Record a carrier update**, choose **Delivered** and enter its actual date and time. **Save carrier update** records the event. The stock already left at dispatch.', 'On the matching shipment, choose **Delivered** and the actual event time in **Record a carrier update**. The update leaves inventory unchanged.'],
    complete: ['shipping.delivery-events', 'The selected shipment shows **Delivered**. Check the order’s **Delivered** quantity. If units remain, plan another shipment when the reserved stock is available.', 'This shipment shows **Delivered**. Check the order’s delivered total and any outstanding units.'],
    split: ['shipping.split-and-carriers', 'Choose the exact order, then open **Plan a split shipment** in chat. Enter the first and second quantities. If stock for the second shipment has yet to arrive, leave its reservation on **Check availability later**. Review and confirm the plan.', 'Use **Plan a split shipment**. Check each reservation cap and plan a separate draft and carrier reference for each shipment.'],
  },
};

const routes = {
  business: [
    ['supplier', ['add a supplier', 'add supplier', 'create a supplier', 'supplier record']],
    ['location', ['add a location', 'add a warehouse', 'stock location']],
    ['item', ['items form', 'add an item', 'add item', 'required item fields']],
    ['customer', ['add a customer', 'add customer', 'customer record']],
    ['submit', ['submit to purchasing', 'already visible in purchasing', 'send the order there', 'send the order to purchasing']],
    ['line', ['open order lines', 'add an order line', 'add the order line', 'which order line fields']],
    ['order', ['make an order', 'create an order', 'start a customer order', 'create a customer order']],
    ['setup', ['create my workspace', 'create my usd workspace', 'set up my business']],
  ],
  purchasing: [
    ['allocation', ['check my allocation', 'save allocation', 'allocate to a customer']],
    ['approval', ['ready for approval', 'approve this purchase', 'review and approve']],
    ['draft', ['create the draft purchase', 'create a purchase draft', 'create a draft purchase']],
    ['line', ['add a purchase line', 'add the purchase line']],
    ['quote', ['supplier dropdown', 'record a supplier quote', 'save a supplier quote', 'quote expiry', 'quote terms']],
  ],
  shipping: [
    ['split', ['split shipment', 'different carrier', 'two carriers']],
    ['items', ['add reserved items', 'add reserved units', 'add a shipment line', 'quantity limit']],
    ['delivery', ['record delivered', 'save carrier update', 'record a carrier update', 'carrier confirmed delivery']],
    ['draft', ['create a shipment draft', 'create a draft shipment', 'new shipment draft', 'prepare a shipment']],
    ['dispatch', ['prepare for dispatch', 'existing reference', 'dispatch this shipment', 'dispatch the shipment']],
  ],
};

const corrections = {
  'reservation-limit': 'The quantity exceeds the reservation’s **Available to plan**. Refresh Shipping and enter a quantity within the current limit for that reservation.',
  'dispatch-reference': 'The dispatch form needs a **Tracking reference** or an existing **Label reference**. Check the carrier document and enter one of those references.',
  'check-form': 'Check the highlighted field or the workspace message. If a save might have reached the app, verify the existing record before submitting again.',
};

function nativeCorrection(issue, workflow, forms) {
  if (issue?.workflow !== workflow || !forms.some(form => form.id === issue.form
    && form.fields.some(field => field.name === issue.field))) return null;
  const label = `**${issue.field}**`;
  if (issue.problem === 'required') return `The form needs a value for ${label}. Fill in that field to continue.`;
  if (issue.problem === 'outside-range') return `The value in ${label} is outside the allowed range. Check the limits shown on the form.`;
  if (issue.problem === 'format') return `Check the format of ${label}. Use the format or example shown beside the field.`;
  return null;
}

export function workspaceReply(page, question, help, articles, pickedArticle, forms) {
  const text = guideText(question);
  if (page === '/' && mentions(text, ['my own records', 'real order', 'actual customer order', 'empty workspace'])
    && mentions(text, ['start', 'first time', 'walk me through', 'where do i begin'])) {
    return checkedHelp(articles, 'workspace.choose-surface', {
      answer: 'Open **Business setup & records** to enter your own customer orders. Start by creating your business workspace.',
      href: business, checkedLabel: 'Workspace guide',
    });
  }
  const workflow = pages[page];
  if (!workflow) return null;
  const form = helpForm(help, workflow);
  if (!form || !workspaceStages[workflow].includes(form.stage)) return null;
  const fromQuestion = routes[workflow].find(([, cues]) => mentions(text, cues))?.[0]
    ?? (workflow === 'shipping' && mentions(text, ['add']) && mentions(text, ['reserved']) ? 'items' : undefined);
  const errors = mentions(text, ['why did it fail', 'what did i do wrong', 'which field is missing', 'how do i fix this']);
  const fieldProblem = nativeCorrection(help?.invalidField, workflow, forms);
  const next = help?.focus === workflow || ((help?.active === workflow || !help?.active) && asksNext(text));
  const matches = pickedArticle ? Object.keys(guides[workflow]).filter(stage => guides[workflow][stage][0] === pickedArticle) : [];
  const source = matches.includes(form.stage) ? form.stage : matches.length === 1 ? matches[0] : undefined;
  let stage = fromQuestion ?? (next || (errors && (form.problem || fieldProblem)) ? form.stage : source);
  if (stage && workflow === 'business' && form.stage === 'setup') stage = 'setup';
  if (stage === 'quote' && ['supplier', 'item'].includes(form.stage)) stage = form.stage;
  if (stage === 'delivery' && form.stage === 'complete') stage = 'complete';
  if (stage && workflow === 'shipping' && form.stage === 'order') stage = 'order';
  if (['draft', 'items', 'dispatch'].includes(stage) && workflow === 'shipping' && form.stage === 'stock') stage = 'stock';
  if (!stage) return null;
  const [article, guided, concise, href] = guides[workflow][stage];
  const currentProblem = Object.hasOwn(corrections, form.problem) ? corrections[form.problem] : null;
  const correction = errors || (next && !fromQuestion)
    ? form.problem === 'check-form' ? fieldProblem ?? currentProblem : currentProblem ?? fieldProblem
    : null;
  return checkedHelp(articles, article, {
    answer: correction || (help?.depth === 'concise' ? concise : guided), href: correction ? undefined : href,
    recordBound: true, checkedLabel: 'Workspace guide', helpWorkflow: workflow,
  });
}
