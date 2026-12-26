import { expect, it, vi } from 'vitest';
import { memoryStore } from '../server/guide-memory.mjs';
import { phase33Answer } from '../server/parcel-phase33.mjs';

const env = { LOGISTICS_API_TOKEN: 'test-only', LOGISTICS_GUIDE_BACKEND: 'mlx' };
const store = memoryStore(env, 'workspace', 'parcel-phase33:/');
const plan = {
  metric: 'count',
  event: 'delivery',
  filters: [['city', '=', 'Omega']],
  group: '',
  missing: '',
};
const flat = { ...plan, filters: [] };
const defaults = { calendar: 'default', status: 'all', group_by: 'none', rank: 'none' };
const initial = { measure: 'count_deliveries', ...defaults };
const patch = { ...initial, measure: 'refine' };
const approved = { missing: 'none', verdict: 'correct' };
const inspect = [{ inspect: 'opaque' }, { coverage: 'available', status: 'all', rank: 'none' }];
const edit = [{ action: 'follow_up' }, { reference: 'dependent' }, ...inspect];
const keep = { clearEvidence: 'NONE' };
const clear = [{ clearEvidence: 'opaque' }, { prior_city: 'discard', prior_period: 'retain' }];
const begin = [{ output: 'count' }, ...inspect, initial, { measure: 'opaque' }, approved];

function token(until = Date.now() + 60000) {
  return store.write({
    until,
    orders: [
      { plan, turns: [{ question: 'old', selection: initial }], proofs: [{ evidence: { measure: 'old' } }] },
    ],
  });
}

// The input never varies. The same text must allow different model choices.
function fixture(outputs, resolved = plan) {
  const rpc = [],
    messages = [];
  const field = (...values) => ({ type: 'string', enum: values });
  const request = vi.fn(async (_, options) => {
    const body = JSON.parse(options.body);
    rpc.push(body);
    if (!body.selection) {
      const prior = body.previous.length > 0;
      return Response.json({
        outcomes: {
          count: ['count_deliveries'],
          ...(prior ? { 'continue previous request': ['refine'] } : {}),
        },
        input: {
          question: body.question,
          previous: prior ? plan : null,
          removable: prior ? ['city', 'period'] : [],
          bindings: {},
          calendar: ['default'],
          groups: ['none', 'city'],
        },
        schema: {
          anyOf: [
            {
              properties: {
                measure: field('count_deliveries', ...(prior ? ['refine'] : [])),
                calendar: field('default'),
                group_by: field('none', 'city'),
                status: field('all', 'late'),
                rank: field('none'),
              },
            },
          ],
        },
      });
    }
    if (body.validate_only) return Response.json({ resolved });
    return Response.json({ answer: 'OK', verified: true, decision: 'model', route: 'aggregate' });
  });
  const select = vi.fn(async (_, chat) => {
    messages.push(JSON.parse(chat[1].content));
    return { result: outputs[messages.length - 1], elapsed: 1 };
  });
  return {
    rpc,
    request,
    select,
    messages,
    run: (extra = {}) =>
      phase33Answer({
        env,
        identity: 'workspace',
        page: '/',
        question: 'opaque',
        context: token(),
        request,
        select,
        signal: new AbortController().signal,
        ...extra,
      }),
    executions: () => rpc.filter((r) => r.selection && !r.validate_only),
  };
}
it('clears unrelated scope before asking for a new calculation', async () => {
  const m = fixture([{ action: 'report' }, { reference: 'standalone' }, ...begin], flat);
  const r = await m.run();
  expect(r.checked).toBe(true);
  expect(m.rpc.every((x) => !x.previous.length)).toBe(true);
  expect(JSON.stringify(m.messages)).not.toContain('Omega');
  expect(store.read(r.parcelContext).orders[0].turns).toHaveLength(1);
});
it('requires evidence for a clear and replays exactly the validated selection', async () => {
  const m = fixture([...edit, patch, ...clear, approved], flat);
  const result = await m.run();
  expect(result.checked).toBe(true);
  const saved = store.read(result.parcelContext).orders[0];
  expect(saved.proofs[1].delta).toEqual({
    discard: ['city'],
    retain: ['period'],
    replaceOrAdd: [],
    clearEvidence: 'opaque',
  });
  expect(m.rpc[1].selection).toEqual({ ...patch, discard: ['city'] });
  expect(m.executions()[0].selection).toEqual(m.rpc[1].selection);
  expect(saved.turns[1].selection).toEqual(m.rpc[1].selection);
});
it('retains unrelated fields when revising an existing selection', async () => {
  const changed = { ...plan, filters: [...plan.filters, ['status', '=', '0']] };
  const m = fixture(
    [
      { action: 'report' },
      { reference: 'dependent' },
      { scope: 'amend' },
      inspect[0],
      { ...inspect[1], status: 'late' },
      { ...patch, status: 'late' },
      keep,
      { status: 'opaque' },
      approved,
    ],
    changed,
  );
  const result = await m.run();
  expect(result.checked).toBe(true);
  expect(store.read(result.parcelContext).orders[0].proofs[1].delta).toEqual({
    discard: [],
    retain: ['city', 'period'],
    replaceOrAdd: ['status'],
  });
});
it.each([
  ['unrelated field lost', [...edit, patch, keep]],
  ['invented support', [...edit, patch, { clearEvidence: 'invented' }]],
  ['conflicting evidence', [...edit, patch, ...clear, { ...approved, missing: 'ignored condition' }]],
  ['unclear reference', [{ action: 'report' }, { reference: 'unclear' }]],
  ['unknown property', [...edit.slice(0, -1), { ...inspect[1], coverage: 'missing data' }]],
])('preserves the unmodified token without executing for %s', async (_, outputs) => {
  const context = token();
  const m = fixture(outputs, flat);
  const r = await m.run({ context });
  expect(r.checked).toBe(false);
  expect(r.parcelContext).toBe(context);
  expect(m.executions()).toEqual([]);
});
it('blocks unsafe actions before contacting PostgreSQL', async () => {
  const m = fixture([{ action: 'write' }, { intent: 'modify database' }]);
  expect((await m.run()).answer).toContain('read-only');
  expect(m.rpc).toEqual([]);
});
it('refuses invalid state and non-stock runtimes before inference', async () => {
  const m = fixture([]);
  for (const overrides of [
    { identity: 'foreign' },
    { context: token(1) },
    { env: { ...env, LOGISTICS_GUIDE_BACKEND: 'ollama' } },
  ])
    expect((await m.run(overrides)).checked).toBe(false);
  expect(m.select).not.toHaveBeenCalled();
  expect(m.rpc).toEqual([]);
});

const disputed = [{ action: 'report' }, { reference: 'dependent' }, { scope: 'reset' }, { focus: 'opaque' }];
it('requires an authorized prior and current evidence before resolving conflicting scope', async () => {
  const context = token();
  for (const relation of ['continuation', 'independent', 'ambiguous']) {
    const resultPlan = relation === 'continuation' ? { ...plan, group: 'city' } : flat;
    const answers =
      relation === 'continuation'
        ? [...inspect, { ...patch, group_by: 'city' }, keep, { group_by: 'opaque' }, approved]
        : begin;
    const m = fixture([...disputed, { relation }, ...answers], resultPlan);
    const reply = await m.run({ context });
    expect(m.messages[3]).toEqual({ previousRequest: 'old', question: 'opaque' });
    expect(m.messages[4].focus).toBe('opaque');
    expect(m.rpc[0].previous).toHaveLength(1);
    if (relation === 'ambiguous') {
      expect(m.executions()).toEqual([]);
      expect(reply.parcelContext).toBe(context);
      continue;
    }
    expect(reply.checked).toBe(true);
    expect(m.executions()[0].previous).toHaveLength(relation === 'continuation' ? 1 : 0);
    expect(store.read(reply.parcelContext).orders[0].proofs.at(-1).contextEvidence).toEqual({
      focus: 'opaque',
      relation,
    });
  }
});
it('does not expose a revoked snapshot or accept invented linkage', async () => {
  const m = fixture(disputed);
  m.request.mockResolvedValueOnce(
    Response.json({ schema: {}, input: { previous: flat, question: 'opaque' } }),
  );
  expect((await m.run()).checked).toBe(false);
  expect(m.select).toHaveBeenCalledTimes(3);
  expect(JSON.stringify(m.messages)).not.toContain('old');
  expect(m.executions()).toEqual([]);
  const f = fixture([...disputed.slice(0, 3), { focus: 'invented' }]);
  expect((await f.run()).checked).toBe(false);
  expect(f.executions()).toEqual([]);
});
it('offers only catalog-authorized fields for removal', async () => {
  const m = fixture(
    [
      ...edit,
      patch,
      { clearEvidence: 'opaque' },
      { prior_period: 'retain', prior_city: 'discard' },
      approved,
    ],
    flat,
  );
  const original = m.request.getMockImplementation();
  m.request.mockImplementationOnce(async (...args) => {
    const offer = await (await original(...args)).json();
    offer.input.removable = ['period'];
    return Response.json(offer);
  });
  expect((await m.run()).checked).toBe(false);
  expect(m.messages.find((x) => x.fields).fields).toEqual(['period']);
  expect(m.executions()).toEqual([]);
});
it('never executes a plan rejected by the final review', async () => {
  for (const verdict of ['unsupported', 'measure', 'context', 'evidence', 'event']) {
    const m = fixture([{ action: 'report' }, ...begin.slice(0, -1), { missing: 'none', verdict }], flat);
    expect((await m.run({ context: null })).checked).toBe(false);
    expect(m.executions()).toEqual([]);
  }
});
it('does not accept edited, cross-page, or cross-actor tokens', async () => {
  const m = fixture([]);
  const issued = token();
  for (const extra of [
    { context: issued.slice(2) },
    { page: '/different', context: issued },
    { identity: 'other', context: issued },
  ]) {
    expect((await m.run(extra)).checked).toBe(false);
  }
  expect(m.select).not.toHaveBeenCalled();
  expect(m.rpc).toEqual([]);
});
