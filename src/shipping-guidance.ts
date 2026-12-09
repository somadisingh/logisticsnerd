import knowledge from '../docs/standalone/local-ai/knowledge.2.json';

export interface Reservation {
  id: number;
  item: string;
  location: string;
  remaining: number;
  on_drafts: number;
  available: number;
}

export interface ShippingSnapshot {
  order_ref: string;
  order_number: string;
  reservations: Reservation[];
}

interface Portion { reservation: Reservation | null; quantity: number; }
export interface SplitReview {
  order: string;
  orderRef: string;
  first: Portion & { reservation: Reservation };
  second: Portion;
}

const guideIds = ['shipping.split-and-carriers', 'shipping.plan-quantity', 'shipping.dispatch'];
export const splitGuides = guideIds.map(id => knowledge.articles.find(guide => guide.id === id)!);

const whole = (value: number) => Number.isSafeInteger(value) && value >= 0;
const reservationExists = (row: Reservation) => row && whole(row.id) && row.id > 0
  && typeof row.item === 'string' && typeof row.location === 'string'
  && whole(row.remaining) && whole(row.on_drafts)
  && row.available === Math.max(0, row.remaining - row.on_drafts);

export async function readShippingSnapshot(orderRef: string, signal: AbortSignal): Promise<ShippingSnapshot> {
  if (!['127.0.0.1', 'localhost', '[::1]'].includes(location.hostname)) {
    throw new Error('Open Shipping on this device to use local guidance.');
  }
  const response = await fetch(`/internal/local-shipping-guidance?${new URLSearchParams({ order_ref: orderRef })}`,
    { cache: 'no-store', redirect: 'error', mode: 'same-origin', signal });
  if (response.status === 401 || response.status === 403) throw new Error('The local workspace could not verify your access.');
  if (response.status === 404) throw new Error('This order is no longer available. Refresh Shipping and choose an order again.');
  if (!response.ok) throw new Error('Could not read current reservations. Check that Shipping is using a working local PostgreSQL workspace.');
  const value: ShippingSnapshot = await response.json();
  if (value?.order_ref !== orderRef || typeof value.order_number !== 'string'
    || !Array.isArray(value.reservations) || !value.reservations.every(reservationExists)
    || new Set(value.reservations.map(row => row.id)).size !== value.reservations.length) {
    throw new Error('The workspace returned an invalid order snapshot. Refresh Shipping and try again.');
  }
  return value;
}

export function prepareSplit(snapshot: ShippingSnapshot, firstId: number, firstQuantity: number,
  secondId: number | null, secondQuantity: number): SplitReview {
  const first = snapshot.reservations.find(row => row.id === firstId);
  const second = secondId === null ? null : snapshot.reservations.find(row => row.id === secondId);
  if (!first || second === undefined || !whole(firstQuantity) || firstQuantity === 0
    || !whole(secondQuantity) || secondQuantity === 0) {
    throw new Error('Choose the reservations and enter a positive whole quantity for each shipment.');
  }
  return { order: snapshot.order_number, orderRef: snapshot.order_ref,
    first: { reservation: first, quantity: firstQuantity }, second: { reservation: second, quantity: secondQuantity } };
}

export function confirmSplit(review: SplitReview, fresh: ShippingSnapshot): SplitReview {
  if (fresh.order_ref !== review.orderRef
    || ![review.first.reservation, review.second.reservation].every(row =>
      !row || fresh.reservations.some(current => current.id === row.id))) {
    throw new Error('The order or its selected reservations changed. Review the current quantities before confirming again.');
  }
  const updated = prepareSplit(fresh, review.first.reservation.id, review.first.quantity,
    review.second.reservation?.id ?? null, review.second.quantity);
  if (JSON.stringify(review) !== JSON.stringify(updated)) {
    throw new Error('The order or its selected reservations changed. Review the current quantities before confirming again.');
  }
  return updated;
}

export function splitInstructions({ order, first, second }: SplitReview) {
  const cap = first.reservation.available;
  const secondCap = second.reservation
    ? second.reservation.available - (first.reservation.id === second.reservation.id ? first.quantity : 0)
    : null;
  if (first.quantity > cap) return {
    summary: `Reservation #${first.reservation.id} has ${cap} units available to plan. The first shipment needs ${first.quantity}.`,
    steps: [], code: '',
  };
  const secondFits = second.reservation && secondCap !== null && second.quantity <= secondCap;
  const secondStep = secondFits
    ? `For the second draft, verify the outstanding quantity and that reservation #${second.reservation!.id} still has at least ${second.quantity} Available to plan after the first portion is planned. Keep the two portions on separate drafts for ${order}.`
    : second.reservation
      ? `Keep the second shipment pending. Verify the outstanding quantity and wait until reservation #${second.reservation.id} for ${second.reservation.item} at ${second.reservation.location} has at least ${second.quantity} Available to plan. Confirm any replacement reservation separately before preparing only the outstanding shipment.`
      : `Keep the second shipment pending. Identify the intended item and reservation for the outstanding ${second.quantity} units in Shipping. Verify the order, allocation and Available to plan before preparing a separate draft for only the outstanding shipment.`;
  const steps = [
    `For the first draft for ${order}, plan ${first.quantity} units of ${first.reservation.item} from reservation #${first.reservation.id} at ${first.reservation.location}. Recheck Available to plan in Shipping before preparing the draft.`,
    secondStep,
    'Drafts can stay open until the goods are ready. Each later dispatch requires its own carrier, date and existing tracking or label reference.',
  ];
  return {
    summary: secondCap !== null && !secondFits
      ? `The first portion fits. The second reservation would have ${secondCap} units available to plan after the first portion. It needs ${second.quantity}.`
      : 'Plan one draft per portion. Each shipment can use its own carrier.',
    steps,
    code: [
      '# Dry run using the reviewed quantities. No network or record changes.',
      `first_fits = ${first.quantity} <= ${cap}`,
      ...(secondCap === null ? ['second_fits = None  # Verify a reservation for the second shipment.']
        : [`second_fits = first_fits and ${second.quantity} <= ${secondCap}`]),
      'print(first_fits, second_fits)',
    ].join('\n'),
  };
}
