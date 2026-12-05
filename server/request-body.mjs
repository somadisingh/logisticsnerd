export class BodyTooLarge extends Error {
  constructor() { super('The request body is too large.'); this.name = 'BodyTooLarge'; }
}
export class BodyNotUtf8 extends Error {
  constructor() { super('The request body is not valid UTF-8.'); this.name = 'BodyNotUtf8'; }
}

// Collect the raw bytes, count bytes (not characters) against the limit, and decode once at the end.
// Decoding each chunk on its own breaks a multi-byte character that is split across two chunks.
export async function readTextBody(req, limitBytes) {
  const chunks = [];
  let total = 0;
  for await (const chunk of req) {
    const bytes = typeof chunk === 'string' ? Buffer.from(chunk, 'utf8') : chunk;
    total += bytes.length;
    if (total > limitBytes) throw new BodyTooLarge();
    chunks.push(bytes);
  }
  try { return new TextDecoder('utf-8', { fatal: true }).decode(Buffer.concat(chunks)); }
  catch { throw new BodyNotUtf8(); }
}
