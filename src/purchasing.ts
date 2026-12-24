import { browserOnly } from './local-guide-chat';
import '@fontsource-variable/dm-sans';
import './styles.css';
import './purchasing.css';
import { navigation } from './navigation';
import { escapeHtml as escape } from './escape-html';
import { mountShippingChat } from './shipping-chat';
import { parseReceiptSplits, ReceiptFormError, receiptIssues, type ReceiptHelp, type ReceiptIssueCode, type ReceiptOutcome, type ReceiptStage } from './domain/receiving-guide';
import { PendingKeys } from './pending-keys';
import type { WorkspaceHelp, WorkspaceStage } from './domain/workspace-guide';

type Row = Record<string, unknown>;
interface Binding extends Row { id: number; kind: string; external_key: string; snapshot: Row; valid_to: string | null; }
interface Demand extends Row { id: number; external_key: string; order_ref: string; item_id: number; quantity: number; currency: string; }
interface Quote extends Row { id: number; supplier_id: number; item_id: number; quantity_priced: number; capacity_quantity: number; pricing_kind: 'unit' | 'total'; price_minor: number; currency: string; }
interface Purchase extends Row { id: number; supplier_id: number; status: string; currency: string; version: number; }
interface Line extends Row { id: number; purchase_order_id: number; item_id: number; quantity: number; }
interface Allocation extends Row { id: number; po_line_id: number; demand_line_id: number; quantity: number; }
interface Workspace { references: Binding[]; demands: Demand[]; quotes: Quote[]; purchase_orders: Purchase[]; purchase_lines: Line[]; allocations: Allocation[]; stock: Row[]; }

const app = document.querySelector<HTMLDivElement>('#app')!;
const endpoint = '/api/purchasing';
let loading = true;
let data: Workspace | undefined;
let busy = false;
let progress: Row | undefined;
let message = '';
let failed = false;
let lastReceipt: number | undefined;
let receiptAttempt: { outcome: ReceiptOutcome; issue?: ReceiptIssueCode } | undefined;
// Pending request identities survive network failures while this page remains open.
// Refreshing the page clears them. A delivery_ref also identifies physical goods.
// A key is kept until a refresh after the command succeeds: if the refresh fails,
// the write may still have landed, and a retry must reuse this key rather than
// become a second command.
const pendingKeys = new PendingKeys();
const field = (name: string, label: string, type = 'text', extra = '') => `<label>${label}<input name="${name}" type="${type}" required ${extra}></label>`;
const options = <T extends Row>(rows: T[], label: (row: T) => string) => rows.map(row => `<option value="${escape(row.id)}">${escape(label(row))}</option>`).join('');
const select = (name: string, label: string, rows: Row[], format: (row: Row) => string) => `<label>${label}<select name="${name}" required><option value="">Select…</option>${options(rows, format)}</select></label>`;
const refs = (kind: string) => data?.references.filter(ref => ref.kind === kind && !ref.valid_to && !ref.local_archived) ?? [];
const referenceName = (id: unknown) => {
  const ref = data?.references.find(binding => binding.id === Number(id));
  return String(ref?.snapshot?.name ?? ref?.snapshot?.label ?? ref?.external_key ?? `#${id}`);
};
const demandLabel = (row: Row) => row.order_number && row.order_number !== row.order_ref
  ? String(row.order_number) + ' · ' + row.order_ref : String(row.order_ref);
const quoteLimit = (quote: Quote) => Math.min(quote.quantity_priced, quote.capacity_quantity);
const eligibleQuote = (quote: Quote) => quoteLimit(quote) > 0
  && (quote.pricing_kind === 'unit' || quote.pricing_kind === 'total' && quote.capacity_quantity >= quote.quantity_priced)
  && quote.source === 'supplier' && Date.parse(String(quote.expires_at)) > Date.now()
  && String(quote.expected_date) >= new Date().toISOString().slice(0, 10);
const sameSupplier = (left: unknown, right: unknown) => {
  const a = data?.references.find(r => r.id === Number(left));
  const b = data?.references.find(r => r.id === Number(right));
  return Boolean(a && b && a.kind === 'supplier' && b.kind === 'supplier' && a.external_key === b.external_key);
};
const number = (form: FormData, name: string) => Number(form.get(name));
const text = (form: FormData, name: string) => String(form.get(name) ?? '').trim();
const dateNow = () => { const now = new Date(); return `${now.getFullYear()}-${String(now.getMonth()+1).padStart(2,'0')}-${String(now.getDate()).padStart(2,'0')}`; };
const button = (label: string) => `<button class="purchasing-button" ${busy ? 'disabled' : ''}>${label}</button>`;

class PurchasingRequestError extends Error {
  constructor(message: string, readonly code?: string, readonly issue?: string) { super(message); }
}

async function request(path: string, body?: Row): Promise<unknown> {
  const identity = `${path}:${JSON.stringify(body)}`;
  let key: string | undefined;
  if (body) {
    key = pendingKeys.keyFor(identity);
  }
  const response = await fetch(`${endpoint}${path}`, {
    method: body ? 'POST' : 'GET', headers: { ...(body ? { 'Content-Type': 'application/json' } : {}) },
    ...(body ? { body: JSON.stringify({ ...body, idempotency_key: key }) } : {}),
  });
  const value = await response.json() as { error?: { code?: string; issue?: string; message?: string; fields?: { location: unknown[]; message: string }[] }; detail?: string };
  if (!response.ok) {
    const fields = value.error?.fields?.map(issue => `${issue.location.slice(1).join('.')}: ${issue.message}`).join('; ');
    throw new PurchasingRequestError(fields || value.error?.message || value.detail || 'The request failed.', value.error?.code, value.error?.issue);
  }
  if (body) pendingKeys.remember(identity);
  return value;
}

async function refresh() {
  data = await request('/workspace') as Workspace;
  pendingKeys.settle();          // everything sent before this refresh is now confirmed
}

function table(headers: string[], rows: unknown[][]) {
  if (!rows.length) return '<p class="purchasing-empty">No records yet.</p>';
  return `<div class="purchasing-table-wrap"><table class="purchasing-table"><thead><tr>${headers.map(h => `<th>${escape(h)}</th>`).join('')}</tr></thead><tbody>${rows.map(row => `<tr>${row.map(cell => `<td>${escape(cell)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
}

function progressReport() {
  if (!progress || !Array.isArray(progress.lines)) return '<p>Choose a purchase to read its current received and outstanding quantities.</p>';
  const lines = progress.lines as Row[];
  return `<h3>Purchase #${escape(progress.id)} · ${escape(progress.status)}</h3>${table(['Line','Ordered','Received','Outstanding'], lines.map(line => [line.id,line.quantity,line.received_quantity,line.outstanding_quantity]))}${lines.map(line => {
    const allocations = Array.isArray(line.allocations) ? line.allocations as Row[] : [];
    return allocations.length ? `<h3>Customer allocations for line #${escape(line.id)}</h3>${table(['Customer line','Allocated','Received','Outstanding'],allocations.map(a=>[a.demand_line_id,a.quantity,a.received_quantity,a.outstanding_quantity]))}` : '';
  }).join('')}`;
}

function render() {
  const loaded = Boolean(data);
  const draft = data?.purchase_orders.filter(po => po.status === 'draft') ?? [];
  const approved = data?.purchase_orders.filter(po => po.status === 'approved') ?? [];
  const draftLines = data?.purchase_lines.filter(line => draft.some(po => po.id === line.purchase_order_id)) ?? [];
  app.innerHTML = `<main class="purchasing-page">${navigation('purchasing')}<header class="purchasing-header"><div><div class="eyebrow">PURCHASING WORKSPACE</div><h1>From quote to receipt.</h1><p>Save supplier terms, approve purchases and receive deliveries. Approval commits the purchase; stock changes only when goods arrive.</p></div>${loaded ? '<button class="purchasing-button secondary" id="refresh-workspace">Refresh</button>' : ''}</header>
    <div class="purchasing-message${failed ? ' error' : ''}" role="status" aria-live="polite">${escape(message)}</div>
    ${!loaded ? `<section class="purchasing-panel"><p>${loading ? 'Loading purchasing…' : 'Could not load purchasing. Start the backend and try again.'}</p>${!loading ? '<button class="purchasing-button" id="retry-load">Retry</button>' : ''}</section>` : `
    <p class="purchasing-connection">Purchasing</p>
    <div class="purchasing-grid">
      <section class="purchasing-panel purchasing-wide"><h2>Customer demand</h2>${table(['Line', 'Order', 'Item', 'Required by', 'Ordered', 'Reserved', 'Inbound', 'Remaining to buy', 'Currency'], data!.demands.map(d => [d.id, demandLabel(d), referenceName(d.item_id), d.required_by ?? '—', d.quantity, d.reserved_quantity, d.inbound_quantity, d.remaining_to_buy, d.currency]))}</section>
      <section class="purchasing-panel"><h2>1. Record a supplier quote</h2><p>Each saved version preserves its terms. Enter unit prices in minor units. For USD, enter 100 for $1.00.</p><form id="quote"><div class="purchasing-fields">${select('supplier_id','Supplier',refs('supplier'),r=>referenceName(r.id))}${select('item_id','Item',refs('item'),r=>referenceName(r.id))}${field('quantity_priced','Priced quantity','number','min="1" step="1"')}${field('capacity_quantity','Available quantity','number','min="1" step="1"')}${field('price_minor','Unit price in minor units','number','min="0" step="1" data-guide-format="minor-money"')}${field('currency','Currency','text','pattern="[A-Z]{3}" maxlength="3" value="USD"')}${field('expected_date','Expected delivery date','date')}${field('expires_at','Quote expiry','datetime-local')}</div>${button('Save quote version')}</form></section>
      <section class="purchasing-panel"><h2>2. Create a purchase draft</h2><p>Choose one supplier for this purchase. Add lines and customer allocations below.</p><form id="draft"><div class="purchasing-fields">${select('supplier_id','Supplier',refs('supplier'),r=>referenceName(r.id))}${field('currency','Currency','text','pattern="[A-Z]{3}" maxlength="3" value="USD"')}</div>${button('Create draft')}</form><h3>Saved quote versions</h3>${table(['Quote', 'Supplier', 'Item', 'Priced quantity', 'Capacity', 'Price (minor units)', 'Expected', 'Expires'], data!.quotes.map(q => [q.id, referenceName(q.supplier_id), referenceName(q.item_id), q.quantity_priced, q.capacity_quantity, `${q.price_minor} ${q.currency} (${q.pricing_kind})`, q.expected_date, new Date(String(q.expires_at)).toLocaleString()]))}</section>
      <section class="purchasing-panel"><h2>3. Add a purchase line</h2><p>The quote must belong to the purchase’s supplier and currency. For a unit price, choose how many you need within the quote limit. A fixed total requires the full quoted quantity.</p><form id="line"><div class="purchasing-fields">${select('purchase_order_id','Draft purchase',draft,r=>`PO #${r.id} · ${referenceName(r.supplier_id)}`)}${select('quote_version_id','Quote version',[],r=>`#${r.id} · ${referenceName(r.supplier_id)} · ${referenceName(r.item_id)}`)}${field('quantity','Quantity','number','min="1" step="1"')}</div>${button('Add line')}</form></section>
      <section class="purchasing-panel"><h2>4. Allocate to a customer</h2><p>A purchase line can supply several customer lines. This interface keeps each customer shortage with one supplier; the data model also supports split sourcing.</p><form id="allocation"><div class="purchasing-fields">${select('po_line_id','Draft purchase line',draftLines,r=>`Line #${r.id} · PO #${r.purchase_order_id} · ${referenceName(r.item_id)}`)}${select('demand_line_id','Customer line',data!.demands,r=>`#${r.id} · ${demandLabel(r)} · ${referenceName(r.item_id)}`)}${field('quantity','Allocated quantity','number','min="1" step="1"')}<label>Cost share in minor units (if required)<input name="cost_share_minor" type="number" min="0" step="1" data-guide-format="minor-money"></label></div>${button('Save allocation')}</form></section>
      <section class="purchasing-panel purchasing-wide"><h2>5. Review and approve</h2><p>Approval freezes the purchase terms and allocations. It adds no stock. Approved amendments and cancellation need a separate policy.</p>${table(['PO', 'Supplier', 'Currency', 'Status'], data!.purchase_orders.map(po => [po.id, referenceName(po.supplier_id), po.currency, po.status]))}<h3>Purchase lines</h3>${table(['Line','PO','Quote','Item','Quantity'],data!.purchase_lines.map(l=>[l.id,l.purchase_order_id,l.quote_version_id,referenceName(l.item_id),l.quantity]))}<h3>Customer allocations</h3>${table(['Allocation','Purchase line','Customer line','Quantity'],data!.allocations.map(a=>[a.id,a.po_line_id,a.demand_line_id,a.quantity]))}<form id="approve"><div class="purchasing-fields">${select('purchase_order_id','Draft purchase to approve',draft,r=>`PO #${r.id} · ${referenceName(r.supplier_id)}`)}</div>${button('Approve purchase')}</form></section>
      <section class="purchasing-panel purchasing-wide"><h2>6. Receive a whole delivery</h2><p>Enter the actual received portions. Each portion can reserve stock for several waiting customer lines. All portions and reservations save together. Reuse the same delivery reference for the same physical delivery.</p><form id="delivery"><div class="purchasing-fields">${field('delivery_ref','Delivery / supplier document reference')}${field('received_on','Received date','date',`value="${dateNow()}"`)}</div><div id="receipt-portions"></div><button type="button" class="purchasing-button secondary" id="add-portion">Add received portion</button><p>Each row is physical stock received once. Allocations divide that quantity; they do not create additional stock.</p>${button('Record delivery and reservations')}</form></section>
      <section class="purchasing-panel"><h2>Purchase progress</h2><form id="progress"><div class="purchasing-fields">${select('purchase_order_id','Purchase order',data!.purchase_orders,r=>`PO #${r.id} · ${r.status}`)}</div>${button('Read progress')}</form>${progressReport()}${browserOnly ? '' : `<label>Receipt number for chat<input id="saved-receipt" type="number" min="1" step="1" value="${lastReceipt || ''}"></label><p>To check a saved delivery, enter its receipt number. In chat, choose Saved receipt and ask which purchase order it belongs to.</p>`}</section>
      <section class="purchasing-panel"><h2>Stock by location</h2>${table(['Item','Location','On hand','Reserved','Available'],data!.stock.map(s=>[referenceName(s.item_id),referenceName(s.location_id),s.on_hand,s.reserved,s.available]))}</section>
    </div><p class="purchasing-note">Missing an item, supplier or stock location? Add it in <a href="/business.html">Business setup & records</a>, then refresh this page.</p>`}
  </main>`;
  bind();
  if (loaded && approved.length) addPortion();
}

function addPortion() {
  if (!data) return;
  const approved = data.purchase_orders.filter(po => po.status === 'approved');
  const lines = data.purchase_lines.filter(line => approved.some(po => po.id === line.purchase_order_id));
  const container = document.createElement('fieldset');
  container.className = 'purchasing-panel';
  container.innerHTML = `<legend>Received portion</legend><div class="purchasing-fields">${select('po_line_id','Approved PO line',lines,r=>`Line #${r.id} · PO #${r.purchase_order_id} · ${referenceName(r.item_id)}`)}${select('location_id','Stock location',refs('location'),r=>referenceName(r.id))}${field('quantity','Physical quantity received','number','min="1" step="1"')}<label>Lot number (optional)<input name="lot_number"></label><label>Expiry date (optional)<input name="expiry_date" type="date"></label></div><label>Reservation splits (one per line: allocation ID, customer line ID, quantity)<textarea name="allocations" placeholder="12, 5, 3&#10;13, 6, 2" aria-label="Reservation splits"></textarea></label><p>Leave splits empty to receive free stock.</p><button type="button" class="purchasing-button secondary" data-remove-portion>Remove portion</button>`;
  const splits = container.querySelector<HTMLTextAreaElement>('[name=allocations]')!;
  const received = container.querySelector<HTMLInputElement>('[name=quantity]')!;
  const validateSplits = () => {
    splits.setCustomValidity('');
    delete splits.dataset.issue;
    try {
      const total = parseReceiptSplits(splits.value).reduce((sum, row) => sum + row.quantity, 0);
      if (received.validity.valid && received.value && total > received.valueAsNumber) {
        throw new ReceiptFormError('portion-limit', `You want to reserve ${total} units, but you received ${received.value} here. Check the quantities in each row.`);
      }
    } catch (error) {
      if (!(error instanceof ReceiptFormError)) throw error;
      splits.setCustomValidity(error.message);
      splits.dataset.issue = error.issue;
    }
  };
  container.addEventListener('input', validateSplits);
  container.querySelector('[data-remove-portion]')?.addEventListener('click', () => {
    container.remove();
    receiptEdited();
    invalidateGuide();
  });
  document.querySelector('#receipt-portions')?.append(container);
}

const receiptFields: Record<string, ReceiptStage> = {
  delivery_ref: 'reference', received_on: 'date', po_line_id: 'line', location_id: 'location', quantity: 'quantity',
};
const uncertainReceipt = () => receiptAttempt?.outcome === 'uncertain' || receiptAttempt?.outcome === 'reference-conflict';

function receiptEdited() {
  if (!uncertainReceipt()) receiptAttempt = undefined;
}

function receiptFieldProblem(form: HTMLFormElement) {
  for (const control of form.elements) {
    if (!(control instanceof HTMLInputElement || control instanceof HTMLSelectElement)) continue;
    const stage = receiptFields[control.name];
    if (stage && (!control.value.trim() || !control.validity.valid)) return stage;
  }
}

function splitProblem(form: HTMLFormElement) {
  const issue = form.querySelector<HTMLTextAreaElement>('textarea[data-issue]')?.dataset.issue;
  return receiptIssues.find(code => code === issue);
}

function receiptHelp(): ReceiptHelp | undefined {
  const form = app.querySelector<HTMLFormElement>('#delivery');
  if (!form || !data || loading || busy) return;
  let stage: ReceiptStage = 'review';
  if (!data.purchase_orders.some(order => order.status === 'approved')) stage = 'approval';
  else if (!form.querySelector('#receipt-portions fieldset')) stage = 'portion';
  else stage = receiptFieldProblem(form) ?? stage;
  const issue = splitProblem(form);
  if (issue && !uncertainReceipt()) return { workflow: 'receiving', stage, outcome:'invalid', issue };
  return { workflow: 'receiving', stage, ...receiptAttempt };
}

const rejectedCodes = new Set(['invalid_request', 'ValidationError', 'AuthorizationError', 'NotFound', 'InsufficientStock']);
function failedReceipt(error: unknown, acknowledged: boolean): NonNullable<typeof receiptAttempt> {
  if (acknowledged) return { outcome: 'saved-refresh-failed' };
  if (error instanceof PurchasingRequestError && (error.issue === 'reference-conflict' || error.code === 'IdempotencyConflict')) {
    return { outcome: 'reference-conflict' };
  }
  if (uncertainReceipt()) return { outcome: 'uncertain' };
  if (error instanceof ReceiptFormError) return { outcome: 'invalid', issue: error.issue };
  if (error instanceof PurchasingRequestError && error.code && rejectedCodes.has(error.code)) {
    const issue = receiptIssues.find(code => code === error.issue) ?? 'other';
    return { outcome: 'rejected', issue };
  }
  return { outcome: 'uncertain' };
}

async function submit(form: HTMLFormElement, work: (fields: FormData) => Promise<unknown>, success: string) {
  if (busy) return;
  busy = true;
  invalidateGuide();
  form.querySelectorAll<HTMLButtonElement>('button').forEach(b => b.disabled = true);
  const receiving = form.id === 'delivery';
  let acknowledged = false;
  try {
    const value = await work(new FormData(form));
    acknowledged = true;
    if (receiving) {
      receiptAttempt = { outcome: 'saved' };
      lastReceipt = Number((value as Row).receipt_id);
      if (Number.isSafeInteger(lastReceipt)) success += ' Receipt #' + lastReceipt + '.';
    }
    await refresh();
    progress = form.id === 'progress' ? value as Row : undefined;
    message = success; failed = false;
    busy = false;
    render();
  } catch (error) {
    if (receiving) receiptAttempt = failedReceipt(error, acknowledged);
    message = error instanceof Error ? error.message : 'The request failed.';
    if (receiving && acknowledged) message = 'Delivery saved. The latest view could not be loaded. Refresh Purchasing to check the result.';
    else if (receiving && uncertainReceipt()) message += ' Verify the original delivery reference before submitting again.';
    failed = true;
    const feedback = document.querySelector('.purchasing-message')!;
    feedback.textContent = message;
    feedback.classList.add('error');
  } finally {
    busy = false;
    if (receiving) invalidateGuide();
    form.querySelectorAll<HTMLButtonElement>('button').forEach(b => b.disabled = false);
  }
}

function bindForm(id: string, work: (fields: FormData) => Promise<unknown>, success: string) {
  const form = document.querySelector<HTMLFormElement>(`#${id}`);
  form?.addEventListener('submit', event => { event.preventDefault(); void submit(form, work, success); });
}

function bind() {
  document.querySelector('#retry-load')?.addEventListener('click', () => { void loadWorkspace(); });
  document.querySelector('#refresh-workspace')?.addEventListener('click', () => { void loadWorkspace(); });
  bindForm('quote', f => request('/quotes', { supplier_id:number(f,'supplier_id'), item_id:number(f,'item_id'), quantity_priced:number(f,'quantity_priced'),capacity_quantity:number(f,'capacity_quantity'),price_minor:number(f,'price_minor'),pricing_kind:'unit',currency:text(f,'currency'),expected_date:text(f,'expected_date'),expires_at:new Date(text(f,'expires_at')).toISOString() }), 'Quote version saved.');
  bindForm('draft', f => request('/orders',{supplier_id:number(f,'supplier_id'),currency:text(f,'currency')}),'Purchase draft saved.');
  bindForm('line', f => { const po = data!.purchase_orders.find(p=>p.id===number(f,'purchase_order_id'))!; return request(`/orders/${po.id}/lines`,{quote_version_id:number(f,'quote_version_id'),quantity:number(f,'quantity'),expected_version:po.version}); },'Purchase line saved.');
  bindForm('allocation', f => { const line = data!.purchase_lines.find(l=>l.id===number(f,'po_line_id'))!; const po=data!.purchase_orders.find(p=>p.id===line.purchase_order_id)!; return request(`/lines/${line.id}/allocations`,{demand_line_id:number(f,'demand_line_id'),quantity:number(f,'quantity'),expected_version:po.version,...(text(f,'cost_share_minor') ? {cost_share_minor:number(f,'cost_share_minor')} : {})}); },'Allocation saved.');
  bindForm('approve', f => { const po = data!.purchase_orders.find(p=>p.id===number(f,'purchase_order_id'))!; return request(`/orders/${po.id}/approve`,{expected_version:po.version}); },'Purchase approved. Stock is unchanged.');
  bindForm('progress', f => request(`/orders/${number(f,'purchase_order_id')}/progress`),'Progress calculated from receipt records.');
  const purchaseSelect = document.querySelector<HTMLSelectElement>('#line [name="purchase_order_id"]');
  purchaseSelect?.addEventListener('change', () => {
    const po = data!.purchase_orders.find(p => p.id === Number(purchaseSelect.value));
    const quoteSelect = document.querySelector<HTMLSelectElement>('#line [name="quote_version_id"]')!;
    const quantity = document.querySelector<HTMLInputElement>('#line [name="quantity"]')!;
    quantity.value = '';
    quantity.min = '1';
    quantity.removeAttribute('max');
    const available = data!.quotes.filter(q => eligibleQuote(q) && !data!.purchase_lines.some(line => line.quote_version_id === q.id) && sameSupplier(q.supplier_id, po?.supplier_id) && q.currency === po?.currency);
    quoteSelect.innerHTML = '<option value="">Select…</option>' + options(available, q => `#${q.id} · ${referenceName(q.item_id)} · ${q.pricing_kind === 'unit' ? 'up to ' : 'exactly '}${quoteLimit(q)} units`);
  });
  document.querySelector<HTMLSelectElement>('#line [name="quote_version_id"]')?.addEventListener('change', event => {
    const quote = data!.quotes.find(q => q.id === Number((event.target as HTMLSelectElement).value));
    const quantity = document.querySelector<HTMLInputElement>('#line [name="quantity"]')!;
    quantity.min = quote?.pricing_kind === 'total' ? String(quote.quantity_priced) : '1';
    if (quote) quantity.max = String(quoteLimit(quote));
    else quantity.removeAttribute('max');
    quantity.value = quote ? String(quoteLimit(quote)) : '';
  });
  const allocationLine = document.querySelector<HTMLSelectElement>('#allocation [name="po_line_id"]');
  allocationLine?.addEventListener('change', () => {
    const line = data!.purchase_lines.find(l => l.id === Number(allocationLine.value));
    const po = data!.purchase_orders.find(p => p.id === line?.purchase_order_id);
    const available = data!.demands.filter(demand => demand.item_id === line?.item_id && demand.currency === po?.currency && Number(demand.remaining_to_buy) > 0 && !data!.allocations.some(allocation => {
      if (allocation.demand_line_id !== demand.id) return false;
      if (allocation.po_line_id === line?.id) return true;
      const allocatedLine = data!.purchase_lines.find(l => l.id === allocation.po_line_id);
      const allocatedOrder = data!.purchase_orders.find(p => p.id === allocatedLine?.purchase_order_id);
      return !sameSupplier(allocatedOrder?.supplier_id, po?.supplier_id);
    }));
    document.querySelector<HTMLSelectElement>('#allocation [name="demand_line_id"]')!.innerHTML = '<option value="">Select…</option>' + options(available, d => `#${d.id} · ${demandLabel(d)} · ${referenceName(d.item_id)}`);
  });
  const customerLine = document.querySelector<HTMLSelectElement>('#allocation [name=demand_line_id]');
  const allocationQuantity = document.querySelector<HTMLInputElement>('#allocation [name=quantity]');
  function updateAllocationLimit() {
    if (!allocationQuantity) return;
    allocationQuantity.removeAttribute('max');
    const line = data?.purchase_lines.find(row => row.id === Number(allocationLine?.value));
    const demand = data?.demands.find(row => row.id === Number(customerLine?.value));
    if (!line || !demand || !data) return;
    const assigned = data.allocations.filter(row => row.po_line_id === line.id)
      .reduce((total, row) => total + row.quantity, 0);
    const limit = Math.min(line.quantity - assigned, Number(demand.remaining_to_buy));
    if (Number.isSafeInteger(limit)) allocationQuantity.max = String(Math.max(0, limit));
  }
  allocationLine?.addEventListener('change', updateAllocationLimit);
  customerLine?.addEventListener('change', updateAllocationLimit);
  document.querySelector('#add-portion')?.addEventListener('click', () => {
    addPortion();
    receiptEdited();
    invalidateGuide();
  });
  const delivery = app.querySelector<HTMLFormElement>('#delivery');
  delivery?.addEventListener('input', receiptEdited);
  delivery?.addEventListener('change', receiptEdited);
  delivery?.addEventListener('invalid', () => {
    const stage = receiptFieldProblem(delivery);
    const issue = splitProblem(delivery) ?? receiptIssues.find(code => code === stage);
    if (!uncertainReceipt() && issue) receiptAttempt = { outcome: 'invalid', issue };
    invalidateGuide();
  }, true);
  bindForm('delivery', f => {
    const portions = [...document.querySelectorAll<HTMLFieldSetElement>('#receipt-portions fieldset')];
    if (!portions.length) throw new ReceiptFormError('portion', 'Add at least one received portion.');
    const lines = portions.map(portion => {
      const read = (name:string) => (portion.querySelector(`[name="${name}"]`) as HTMLInputElement|HTMLTextAreaElement).value.trim();
      const poLine = data!.purchase_lines.find(l=>l.id===Number(read('po_line_id')));
      if (!poLine) throw new ReceiptFormError('line', 'Choose an approved purchase line.');
      const allocations = parseReceiptSplits(read('allocations'));
      return {po_line_id:poLine.id,item_id:poLine.item_id,location_id:Number(read('location_id')),quantity:Number(read('quantity')),allocations,...(read('lot_number')?{lot_number:read('lot_number')} : {}),...(read('expiry_date')?{expiry_date:read('expiry_date')} : {})};
    });
    return request('/deliveries',{delivery_ref:text(f,'delivery_ref'),received_on:text(f,'received_on'),lines});
  },'Delivery recorded. All receipt portions and reservations were committed together.');
}

async function loadWorkspace() {
  loading = true;
  invalidateGuide();
  message = '';
  failed = false;
  render();
  try {
    await refresh();
    progress = undefined;
    if (receiptAttempt?.outcome === 'saved-refresh-failed') receiptAttempt = { outcome: 'saved' };
  }
  catch (error) {
    message = error instanceof Error ? error.message : 'Could not load purchasing.';
    failed = true;
  } finally { loading = false; render(); }
}

const selectedId = (selector: string) => {
  const value = Number(app.querySelector<HTMLSelectElement>(selector)?.value);
  return Number.isSafeInteger(value) && value > 0 ? value : undefined;
};
function purchasingHelp(): WorkspaceHelp | undefined {
  if (!data || busy || loading) return;
  const stage = (): WorkspaceStage<'purchasing'> => {
    if (!data?.demands.length) return 'demand';
    if (data.demands.every(d => d.order_progress === 'delivered')) return 'delivered';
    if (data.demands.every(d => ['shipped','delivered'].includes(String(d.order_progress)))) return 'shipped';
    if (data.demands.every(d => !Number(d.remaining_to_buy) && !Number(d.inbound_quantity))) return 'covered';
    if (!refs('supplier').length) return 'supplier';
    if (!refs('item').length) return 'item';
    if (!data.quotes.length) return 'quote';
    const drafts = new Set(data.purchase_orders.filter(order => order.status === 'draft').map(order => order.id));
    if (drafts.size > 1 || data.demands.filter(demand => Number(demand.remaining_to_buy) > 0).length > 1) return 'choose';
    if (!drafts.size) {
      if (!data.demands.some(demand => Number(demand.remaining_to_buy) > 0)) return 'receiving';
      const used = new Set(data.purchase_lines.map(line => line.quote_version_id));
      return data.quotes.some(quote => !used.has(quote.id) && eligibleQuote(quote) && data!.demands.some(demand =>
        demand.item_id === quote.item_id && demand.currency === quote.currency && Number(demand.remaining_to_buy) > 0))
        ? 'draft' : 'quote';
    }
    const lines = data.purchase_lines.filter(line => drafts.has(line.purchase_order_id));
    if (!lines.length) return 'line';
    const allocated = new Map<number, number>();
    for (const value of data.allocations) allocated.set(value.po_line_id, (allocated.get(value.po_line_id) ?? 0) + value.quantity);
    return lines.every(line => (allocated.get(line.id) ?? 0) === line.quantity) ? 'approval' : 'allocation';
  };
  return { workflow: 'purchasing', stage: stage(), ...(failed && !receiptAttempt ? { problem: 'check-form' } : {}) };
}

const invalidateGuide = mountShippingChat(document.querySelector<HTMLElement>('#purchasing-chat')!, undefined, {
  choices: [
    {kind:'allocation', label:'Selected allocation lines'},
    {kind:'approval', label:'Selected purchase for approval'},
    {kind:'receipt', label:'Selected receipt line'},
    {kind:'saved', label:'Saved receipt'},
  ],
  selection(kind) {
    if (!data || loading || busy) return { kind };
    if (kind === 'allocation') return { kind, purchase_line_id: selectedId('#allocation [name=po_line_id]'),
      demand_line_id: selectedId('#allocation [name=demand_line_id]') };
    if (kind === 'approval') return { kind, purchase_order_id: selectedId('#approve [name=purchase_order_id]') };
    if (kind === 'saved') return { kind, receipt_id: selectedId('#saved-receipt') };
    const portions = app.querySelectorAll('#delivery [name=po_line_id]');
    return { kind, purchase_line_id: portions.length === 1 ? selectedId('#delivery [name=po_line_id]') : undefined };
  },
}, [
  { workflow: 'purchasing', formIds: ['quote', 'draft', 'line', 'allocation', 'approve'], label: 'Help with purchasing',
    prompt: 'What should I do next in Purchasing?', snapshot: purchasingHelp },
  { workflow: 'receiving', formIds: ['delivery'], label: 'Help with receiving',
    prompt: 'What should I do next to record this delivery?', snapshot: receiptHelp },
]);
void loadWorkspace();
