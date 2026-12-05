import { Readable } from 'node:stream';
import { describe, expect, it } from 'vitest';
import { BodyNotUtf8, BodyTooLarge, readTextBody } from '../server/request-body.mjs';
import { shippingMiddleware } from '../server/middleware.mjs';
import { procurementMiddleware } from '../server/procurement-middleware.mjs';

const stream = (...chunks) => Readable.from(chunks, { objectMode: true });
const bytes = (text) => Buffer.from(text, 'utf8');
const split = (text, at) => [bytes(text).subarray(0, at), bytes(text).subarray(at)];

function call(middleware, { url, method = 'POST', headers = { 'content-type': 'application/json', host: 'localhost:5173' }, chunks = [] }) {
  const req = Object.assign(stream(...chunks), { url, method, headers });
  return new Promise((resolve) => {
    const res = {
      destroyed: false, once() {}, off() {},
      writeHead(status) { this.status = status; },
      end(text) { resolve({ status: this.status, body: JSON.parse(text) }); },
    };
    Promise.resolve(middleware(req, res, () => resolve({ status: 'next' })));
  });
}

describe('readTextBody', () => {
  it('reads a single chunk', async () => { expect(await readTextBody(stream(bytes('{"a":1}')), 100)).toBe('{"a":1}'); });
  it('joins several chunks', async () => { expect(await readTextBody(stream(bytes('{"a"'), bytes(':1}')), 100)).toBe('{"a":1}'); });
  it('keeps a two-byte character split across chunks', async () => {
    const [a, b] = split('café', 4);
    expect(await readTextBody(stream(a, b), 100)).toBe('café');
  });
  it('keeps a four-byte emoji split across chunks', async () => {
    const [a, b] = split('box 📦 ok', 6);
    expect(await readTextBody(stream(a, b), 100)).toBe('box 📦 ok');
  });
  it('keeps a three-byte character split one byte at a time', async () => {
    const parts = [...bytes('€5')].map((value) => Buffer.from([value]));
    expect(await readTextBody(stream(...parts), 100)).toBe('€5');
  });
  it('accepts string chunks', async () => { expect(await readTextBody(stream('ab', 'cd'), 100)).toBe('abcd'); });
  it('counts bytes, not characters, against the limit', async () => {
    await expect(readTextBody(stream(bytes('é'.repeat(60))), 100)).rejects.toBeInstanceOf(BodyTooLarge);
  });
  it('accepts a body of exactly the limit', async () => { expect(await readTextBody(stream(bytes('a'.repeat(100))), 100)).toHaveLength(100); });
  it('rejects a body one byte over the limit', async () => {
    await expect(readTextBody(stream(bytes('a'.repeat(101))), 100)).rejects.toBeInstanceOf(BodyTooLarge);
  });
  it('rejects invalid UTF-8 instead of replacing it', async () => {
    await expect(readTextBody(stream(Buffer.from([0x7b, 0xff, 0x7d])), 100)).rejects.toBeInstanceOf(BodyNotUtf8);
  });
  it('reads an empty body as an empty string', async () => { expect(await readTextBody(stream(), 100)).toBe(''); });
});

describe('request size and encoding at the API', () => {
  const shipping = shippingMiddleware(() => ({}));
  const procurement = procurementMiddleware(() => ({}), {}, []);
  it.each([
    ['shipping', shipping, '/api/shipping/compare'],
    ['procurement', procurement, '/api/procurement/estimates'],
  ])('%s: a body over 16384 bytes gets 413 even when it has fewer than 16384 characters', async (_name, middleware, url) => {
    const text = JSON.stringify({ note: 'é'.repeat(9000) });
    expect(text.length).toBeLessThan(16384);
    const result = await call(middleware, { url, chunks: [bytes(text)] });
    expect(result.status).toBe(413);
  });
  it.each([
    ['shipping', shipping, '/api/shipping/compare'],
    ['procurement', procurement, '/api/procurement/estimates'],
  ])('%s: invalid UTF-8 gets 400', async (_name, middleware, url) => {
    const result = await call(middleware, { url, chunks: [Buffer.from([0x7b, 0x22, 0xff, 0x22, 0x7d])] });
    expect(result.status).toBe(400);
  });
  it.each([
    ['shipping', shipping, '/api/shipping/compare'],
    ['procurement', procurement, '/api/procurement/estimates'],
  ])('%s: malformed JSON still gets 400', async (_name, middleware, url) => {
    const result = await call(middleware, { url, chunks: [bytes('{nope')] });
    expect(result.status).toBe(400);
  });
});
