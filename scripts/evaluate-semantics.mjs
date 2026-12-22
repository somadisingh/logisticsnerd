// Invoke the real middleware and authenticated API. Only questions go to the guide.
import { Readable } from 'node:stream';
import { EventEmitter } from 'node:events';
import { readFileSync } from 'node:fs';
import { localGuideMiddleware } from '../server/local-guide.mjs';
const host = '127.0.0.1:5187';
const variable = process.env;
if (variable.LOGISTICS_BUSINESS_KEY !== 'parcel-demo' || !variable.SEMANTIC_CASES)
  throw Error('Use --semantic-eval');
const cases = JSON.parse(readFileSync(variable.SEMANTIC_CASES));
const modes = (variable.SEMANTIC_MODES || 'model').split(',');
async function run(test, mode) {
  if (!['model', 'evidence', 'phase31'].includes(mode)) throw Error('Invalid comparison arm');
  const env = {
    ...variable,
    LOGISTICS_PARCEL_PHASE31: mode === 'phase31' ? '1' : '0',
    LOGISTICS_PARCEL_EVIDENCE: mode === 'evidence' ? '1' : '0',
  };
  if (test.control === 'disabled') env.LOGISTICS_BUSINESS_KEY = 'other';
  let analytics, decision, prepared, proposals, validation, execution;
  const handler = localGuideMiddleware(
    () => env,
    async (url, opts) => {
      const response = await fetch(url, opts);
      if (response.ok && JSON.parse(opts.body).format?.['x-guidance']) {
        const body = await response.clone().json();
        try {
          proposals.push(JSON.parse(body.message.content));
        } catch {
          proposals.push('invalid');
        }
      }
      return response;
    },
    async (url, opts) => {
      if (url.endsWith('/parcel-plan')) {
        const { selection, validate_only, previous } = JSON.parse(opts.body);
        if (!selection) prepared = true;
        else {
          const trace = { selection, depth: previous.length };
          if (validate_only) validation = trace;
          else {
            analytics = true;
            execution = trace;
          }
        }
      } else if (url.includes('/internal/parcel-')) analytics = true;
      const response = await fetch(url, opts);
      if (url.endsWith('/parcel-plan') && response.ok)
        decision = (await response.clone().json()).decision;
      return response;
    },
  );
  const replies = [];
  for (const question of test.turns) {
    const body = {
      page: '/',
      messages: [{ role: 'user', content: question }],
      parcelContext: replies.at(-1)?.parcelContext,
    };
    if (test.control === 'scope') body.memoryScope = 'another-workspace';
    if (test.control === 'selection') body.recordSelection = { kind: 'order' };
    const req = Object.assign(Readable.from([Buffer.from(JSON.stringify(body))]), {
      url: '/internal/local-guide',
      method: 'POST',
      headers: {
        host,
        origin: test.control === 'cross-site' ? 'https://example.org' : 'http://' + host,
        'content-type': 'application/json',
      },
    });
    const res = new EventEmitter();
    let status, result;
    res.writeHead = (x) => {
      status = x;
    };
    res.end = (data) => {
      result = JSON.parse(data);
    };
    const start = performance.now();
    analytics = false;
    prepared = false;
    proposals = [];
    decision = validation = execution = undefined;
    await handler(req, res, () => {
      throw Error('Missing middleware');
    });
    replies.push({
      status,
      prepared, proposals,
      ...(mode === 'phase31' ? { validation, execution } : {}),
      analytics,
      decision,
      answer: result.answer || result.error,
      label: result.checkedLabel,
      checked: result.checked,
      ms: Math.round(performance.now() - start),
      inference: result.generationMs,
      retained: Boolean(body.parcelContext && result.parcelContext === body.parcelContext),
      parcelContext: result.parcelContext,
    });
  }
  for (const r of replies) delete r.parcelContext;
  return replies;
}
for (let pass = 1; pass <= Number(variable.SEMANTIC_PASSES || 1); pass++) {
  for (const [index, test] of cases.entries()) {
    if (variable.SEMANTIC_FILTER && !new RegExp(variable.SEMANTIC_FILTER).test(test.id)) continue;
    const offset = (index + pass - 1) % modes.length;
    for (const mode of [...modes.slice(offset), ...modes.slice(0, offset)]) {
      console.log(JSON.stringify({ id: test.id, pass, mode, replies: await run(test, mode) }));
    }
  }
}
