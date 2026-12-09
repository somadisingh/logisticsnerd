import { afterEach, describe, expect, it, vi } from 'vitest';
import { confirmSplit, prepareSplit, readShippingSnapshot, splitInstructions } from '../src/shipping-guidance';

const first = { id: 4, item: 'Toy trucks', location: 'South', remaining: 12, on_drafts: 2, available: 10 };
const second = { id: 7, item: 'Toy trucks', location: 'North', remaining: 4, on_drafts: 0, available: 4 };
const snapshot = { order_ref: 'order/42', order_number: 'ORDER-42', reservations: [first, second] };

afterEach(() => vi.unstubAllGlobals());

describe('confirmed local split guidance', () => {
  it('deducts the first planned portion once when both drafts share a reservation', () => {
    const review = prepareSplit(snapshot, 4, 6, 4, 4);
    const result = splitInstructions(confirmSplit(review, snapshot));
    expect(result.steps[1]).toContain('reservation #4 still has at least 4');
    expect(result.code).toContain('second_fits = first_fits and 4 <= 4');
  });

  it('uses the second reservation by identity without subtracting the first portion', () => {
    const result = splitInstructions(prepareSplit(snapshot, 4, 6, 7, 4));
    expect(result.steps[1]).toContain('reservation #7 still has at least 4');
  });

  it('withholds first-draft steps for a short first portion and keeps a short or unverified second portion pending', () => {
    expect(splitInstructions(prepareSplit(snapshot, 7, 6, null, 4))).toMatchObject({ steps: [], code: '' });
    const named = splitInstructions(prepareSplit(snapshot, 4, 8, 4, 4));
    expect(named.steps[1]).toContain('Keep the second shipment pending');
    expect(named.steps[1]).toContain('reservation #4 for Toy trucks at South');
    const unknown = splitInstructions(prepareSplit(snapshot, 4, 8, null, 4));
    expect(unknown.steps[1]).toContain('Identify the intended item and reservation');
  });

  it('rejects changed identity, quantities and availability before producing steps', () => {
    const review = prepareSplit(snapshot, 4, 6, 7, 4);
    const mismatches = [
      { ...snapshot, order_ref: 'order/43' },
      { ...snapshot, order_number: 'ORDER-43' },
      { ...snapshot, reservations: [first] },
      { ...snapshot, reservations: [{ ...first, on_drafts: 3, available: 9 }, second] },
    ];
    for (const changed of mismatches) expect(() => confirmSplit(review, changed)).toThrow('changed');
    expect(() => prepareSplit(snapshot, 7, 1.25, null, 4)).toThrow('whole quantity');
    expect(() => prepareSplit(snapshot, 8, 6, null, 4)).toThrow('Choose the reservations');
  });

  it('restricts reads to the loopback origin and withholds a denied or mismatched snapshot', async () => {
    const signal = new AbortController().signal;
    const fetch = vi.fn()
      .mockResolvedValueOnce(new Response(null, { status: 403 }))
      .mockResolvedValueOnce(Response.json({ ...snapshot, order_ref: 'other' }))
      .mockResolvedValueOnce(Response.json(snapshot));
    vi.stubGlobal('fetch', fetch);
    vi.stubGlobal('location', { hostname: 'hosted.example' });
    await expect(readShippingSnapshot(snapshot.order_ref, signal)).rejects.toThrow('on this device');
    expect(fetch).not.toHaveBeenCalled();
    vi.stubGlobal('location', { hostname: '127.0.0.1' });
    await expect(readShippingSnapshot(snapshot.order_ref, signal)).rejects.toThrow('verify your access');
    await expect(readShippingSnapshot(snapshot.order_ref, signal)).rejects.toThrow('invalid order snapshot');
    await expect(readShippingSnapshot(snapshot.order_ref, signal)).resolves.toEqual(snapshot);
    expect(fetch).toHaveBeenCalledWith('/internal/local-shipping-guidance?order_ref=order%2F42',
      { cache: 'no-store', redirect: 'error', mode: 'same-origin', signal });
  });
});
