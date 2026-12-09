import { isDeepStrictEqual } from 'node:util';

const scopes = {
  allocation: { page: '/purchasing.html', inputs: ['purchase_line_id', 'demand_line_id'],
    needed: 'Choose a draft purchase line and a customer line in Allocate to a customer.' },
  approval: { page: '/purchasing.html', inputs: ['purchase_order_id'],
    needed: 'Choose the purchase in Draft purchase to approve.' },
  receipt: { page: '/purchasing.html', inputs: ['purchase_line_id'],
    needed: 'Choose the Approved PO line on exactly one received portion.' },
  shipping: { page: '/shipments.html', inputs: ['order_ref'], optional: ['shipment_id'],
    needed: 'Choose a customer order in Shipping and, if needed, its shipment.' },
};

const guideRecords = {
  'purchasing.allocate': ['allocation', 'allocate'],
  'purchasing.approve': ['approval', 'approve'],
  'receiving.record-delivery': ['receipt', 'receive'],
  'receiving.reservation-splits': ['receipt', 'reserve-receipt'],
  'shipping.create-draft': ['shipping', 'plan'],
  'shipping.plan-quantity': ['shipping', 'plan'],
  'shipping.split-and-carriers': ['shipping', 'plan'],
  'shipping.dispatch': ['shipping', 'dispatch'],
  'shipping.delivery-events': ['shipping', 'delivery-event'],
};

export const staleRecords = 'The selected records changed while I was checking them. Refresh and select them again.';
const unavailable = 'I couldn’t verify those records in the local workspace. Refresh and check the selected records before continuing.';

export function verifyRecordSelection(selection, page) {
  if (selection == null) return { selection: null };
  const { kind } = selection;
  const scope = typeof kind === 'string' && Object.hasOwn(scopes, kind) ? scopes[kind] : null;
  if (scope?.page !== page) return { error: 'Choose record context from the matching workspace.' };
  const keys = [...scope.inputs, ...(scope.optional ?? [])];
  if (Object.keys(selection).some(key => key !== 'kind' && !keys.includes(key))) return { error: scope.needed };
  const verified = { kind };
  for (const key of keys) {
    const value = selection[key];
    if (value == null && scope.optional?.includes(key)) continue;
    if (key === 'order_ref' ? typeof value !== 'string' || !value.trim() || value.length > 200
      : !Number.isSafeInteger(value) || value <= 0) return { error: scope.needed };
    verified[key] = value;
  }
  return { selection: verified };
}

export async function readGuideRecords(selection, token, signal, request) {
  if (!token?.trim()) return { error: unavailable };
  try {
    const url = new URL('/internal/local-guide-records', 'http://127.0.0.1:8001');
    url.search = new URLSearchParams(selection).toString();
    const response = await request(url.href, {
      headers: { Authorization: `Bearer ${token.trim()}`, Accept: 'application/json' },
      redirect: 'error', cache: 'no-store', signal: AbortSignal.any([signal, AbortSignal.timeout(5000)]),
    });
    if (!response.ok) return { error: unavailable };
    const { selection: match, facts, blockers } = await response.json();
    if (!isDeepStrictEqual(match, selection) || !facts || !blockers || Array.isArray(facts) || Array.isArray(blockers)
      || typeof facts !== 'object' || typeof blockers !== 'object' || !Object.keys(facts).length
      || Object.keys(facts).length > 120
      || Object.values(facts).some(value => typeof value === 'string' ? value.length > 450 : !Number.isSafeInteger(value))
      || Object.values(blockers).some(value => typeof value !== 'string' || value.length > 300)) return { error: unavailable };
    return { records: { kind: selection.kind, facts, blockers } };
  } catch { return { error: unavailable }; }
}

export function recordRequirements(guideId, records) {
  const requirement = Object.hasOwn(guideRecords, guideId) ? guideRecords[guideId] : null;
  if (!requirement) return undefined;
  const [kind, operation] = requirement;
  if (records?.kind !== kind) return `${scopes[kind].needed} Then choose that record context in chat to verify the selection before using these steps.`;
  return Object.hasOwn(records.blockers, operation) ? records.blockers[operation] : undefined;
}

export function guideRecordKind(guideId) {
  return Object.hasOwn(guideRecords, guideId) ? guideRecords[guideId][0] : undefined;
}

export function sameGuideRecords(first, second) {
  return isDeepStrictEqual(first, second);
}
