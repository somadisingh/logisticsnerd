import { describe, expect, it } from 'vitest';
import { normalizeAfterShip, normalizeSmklog } from '../server/shipping.mjs';
import { shippingMiddleware } from '../server/middleware.mjs';

const parcel = { product: 'One packed parcel of stationery', fromPostal: '07102', toPostal: '30303', lengthCm: 30, widthCm: 20, heightCm: 10, weightKg: 1, pickupTime: '2026-10-01T10:00', deadline: '2026-10-08', carrier: 'ups' };
const price = (amount) => normalizeSmklog({ rates: [{ carrier: 'X', service: 'Y', amount }] }, parcel)[0].costCents;

describe('shipping prices read as exact decimal text', () => {
  it.each([
    ['19.995', 2000],
    ['1.005', 101],
    ['0.285', 29],
    ['8.325', 833],
    ['10.10', 1010],
    ['11.01', 1101],
    ['0', 0],
    ['7', 700],
    ['12.5', 1250],
    ['12.344', 1234],
    [12.5, 1250],
  ])('%j becomes %j cents', (amount, expected) => {
    expect(price(amount)).toBe(expected);
  });

  it.each(['-1', '1e3', '$5.00', '1,000', '', ' 5', '5.', '.5', 'NaN', '99999999999999999999'])('refuses %j', (amount) => {
    expect(price(amount)).toBeNull();
  });
});

describe('AfterShip window with only an earliest date', () => {
  const assess = (earliest) => normalizeAfterShip({ data: { slug: 'ups', estimated_delivery_date_min: earliest } }, parcel)[0].deadlineAssessment;
  it('is late when the earliest date is already past the deadline', () => {
    expect(assess('2026-10-09')).toBe('estimated_late');
  });
  it('stays unknown when the earliest date is before the deadline', () => {
    expect(assess('2026-10-05')).toBe('unknown');
  });
  it('stays unknown when the earliest date is the deadline day', () => {
    expect(assess('2026-10-08')).toBe('unknown');
  });
});

function call(rawBody) {
  const handler = shippingMiddleware(() => ({}));
  const req = { url: '/api/shipping/compare', method: 'POST', headers: { host: 'x', 'content-type': 'application/json' }, async *[Symbol.asyncIterator]() { yield rawBody; } };
  const out = {};
  const res = { writeHead(status) { out.status = status; }, end(text) { out.body = JSON.parse(text); } };
  return handler(req, res, () => { out.next = true; }).then(() => out);
}

describe('compare endpoint request bodies', () => {
  it.each(['null', '[]', '5', '"text"', 'true'])('answers %s with the plain JSON message, not an internal error', async (raw) => {
    const out = await call(raw);
    expect(out.status).toBe(400);
    expect(out.body.error).toBe('Send a valid JSON parcel request.');
  });
  it('still answers malformed JSON the same way', async () => {
    const out = await call('{nope');
    expect(out.status).toBe(400);
    expect(out.body.error).toBe('Send a valid JSON parcel request.');
  });
  it('still rejects an object with no parcel using the parcel message', async () => {
    const out = await call('{}');
    expect(out.status).toBe(400);
    expect(out.body.error).toBe('Enter a parcel request.');
  });
});
