import { expect, it, vi } from 'vitest';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { phase31Answer } from '../server/parcel-phase31.mjs';
import { memoryStore } from '../server/guide-memory.mjs';

const env = { LOGISTICS_API_TOKEN: 'isolated-test-key', LOGISTICS_GUIDE_BACKEND: 'mlx' };
const identity = 'tenant';
const store = memoryStore(env, identity, 'parcel-phase31:/');
const plan = { metric: 'count', event: 'delivery', filters: [], missing: '', group: '' };
const raw = {
  measure: 'count_deliveries',
  status: 'all',
  rank: 'none',
  calendar: 'default',
  group_by: 'none',
};
const approved = { missing: 'none', verdict: 'correct' };
const review = { coverage: 'available', status: 'all', rank: 'none' };
const begin = [{ action: 'report' }, { output: 'count' }, { inspect: 'zeta' }];
const simple = [...begin, review, { event: raw.measure }, raw, { measure: 'zeta' }, approved];
const edit = [
  { action: 'follow_up' },
  { intent: 'report edit' },
  { inspect: 'zeta' },
  { ...review, status: 'late' },
];
const delta = { ...raw, measure: 'refine', status: 'late' };
const changed = { ...plan, filters: [['status', '=', '0']] };

function prior(n = 1, until = Date.now() + 60_000) {
  const turns = Array.from({ length: n }, () => ({ question: 'omega', selection: raw }));
  return store.write({
    orders: [{ plan, turns, proofs: turns.map(() => ({ evidence: { measure: 'omega' } })) }],
    until,
  });
}

// No textual dispatch in the test double. Deliberately submit the same
// opaque string with different model decisions, including conflicting ones.
function mock(outputs, { previous = null, bindings = {}, resolved = plan, reply } = {}) {
  const rpc = [];
  const messages = [];
  const field = (...values) => ({ type: 'string', enum: values });
  const ops = ['count_deliveries', 'count_dispatches'];
  const props = {
    measure: field(...ops, ...(previous ? ['refine'] : [])),
    status: field('all', 'late', 'on_time'),
    rank: field('none', 'highest', 'lowest'),
    group_by: field('none', 'city'),
    calendar: field('default', 'last week'),
  };
  if (Object.keys(bindings).length)
    props.bindings = {
      properties: Object.fromEntries(Object.entries(bindings).map(([k, v]) => [k, field(...v)])),
    };
  const select = vi.fn(async (schema, input) => {
    messages.push(JSON.parse(input[1].content));
    return { result: outputs[messages.length - 1], elapsed: 1 };
  });
  const request = vi.fn(async (url, opts) => {
    const data = JSON.parse(opts.body);
    rpc.push(data);
    if (!data.selection)
      return Response.json({
        input: {
          question: data.question,
          previous,
          bindings,
          calendar: props.calendar.enum,
          groups: props.group_by.enum,
        },
        schema: { anyOf: [{ properties: props }] },
        outcomes: { count: ops, ...(previous ? { 'continue previous request': ['refine'] } : {}) },
      });
    if (data.validate_only) return Response.json({ resolved });
    return Response.json(reply ?? { verified: true, decision: 'model', route: 'aggregate', answer: 'OK' });
  });
  return {
    messages,
    select,
    request,
    rpc,
    run: (extra = {}) =>
      phase31Answer({
        identity,
        env,
        question: 'zeta',
        page: '/',
        context: previous ? prior() : undefined,
        select,
        request,
        signal: new AbortController().signal,
        ...extra,
      }),
    executions: () => rpc.filter((x) => x.selection && !x.validate_only),
  };
}

it('pins the three versions and both previously evaluated planners', () => {
  const old = JSON.parse(readFileSync('docs/parcel-condition-results.json')).freeze.versions;
  for (const group of ['base', 'candidate', 'phase31']) {
    for (const row of readFileSync('docs/parcel-' + group + '.sha256', 'utf8')
      .trim()
      .split('\n')) {
      const [value, path] = row.split('  ');
      expect(createHash('sha256').update(readFileSync(path)).digest('hex'), path).toBe(value);
      if (old[path] && !['server/local-guide.mjs', 'scripts/evaluate-semantics.mjs'].includes(path)) {
        const source = readFileSync(path, 'utf8');
        const archived =
          path === 'server/parcel-evidence.mjs'
            ? source.split('\n// Phase 3.3 imports')[0]
            : path === 'logistics_persistence/semantics/planner.py'
              ? source.replace(/    # Optional phase 3\.3 extension\n.*?    # End extension\n/gs, '')
              : source;
        expect(createHash('sha256').update(archived).digest('hex'), path).toBe(old[path]);
      }
    }
  }
});

it('reviews independent findings without revealing them to the planner', async () => {
  const m = mock([
    ...begin,
    { ...review, status: 'on_time', rank: 'highest' },
    { event: 'count_dispatches' },
    { ...raw, group_by: 'city' },
    { status: 'all' },
    { rank: 'highest' },
    { measure: 'count_dispatches' },
    { measure: 'zeta', rank: 'zeta', group_by: 'zeta' },
    approved,
  ]);
  const res = await m.run();
  expect(res.checked).toBe(true);
  expect(m.messages[5]).not.toHaveProperty('status');
  expect(m.messages[5]).not.toHaveProperty('rank');
  expect(m.messages[5]).not.toHaveProperty('event');
  expect(m.messages[4]).toEqual({ question: 'zeta' });
  expect(m.rpc[1].selection).toEqual({
    ...raw,
    measure: 'count_dispatches',
    group_by: 'city',
    rank: 'highest',
  });
  expect(m.executions()).toEqual([{ previous: [], selection: m.rpc[1].selection, question: 'zeta' }]);
  expect(JSON.stringify(m.messages)).not.toContain(env.LOGISTICS_API_TOKEN);
  expect(m.request.mock.calls.every(([url]) => url === 'http://127.0.0.1:8001/internal/parcel-plan')).toBe(
    true,
  );
});
it.each([
  ['no inference', []],
  ['unrecognized action', [{ action: 'approve' }]],
  ['untrusted additional output', [{ action: 'report', sql: 'SELECT 1' }]],
  ['unknown name', [...begin, { ...review, coverage: 'unknown name' }]],
  ['missing data', [...begin, { ...review, coverage: 'missing data' }]],
  ['ungrounded evidence', [...simple.slice(0, -2), { measure: 'invented' }, approved]],
  ['explicit missing evidence', [...simple.slice(0, -2), { measure: 'NO_SUPPORT' }, approved]],
  [
    'unresolved disagreement',
    [...begin, { ...review, status: 'late' }, { event: raw.measure }, raw, { status: 'ambiguous' }],
  ],
  [
    'unrequested repair',
    [...begin, { ...review, status: 'late' }, { event: raw.measure }, raw, { status: 'all', rank: 'none' }],
  ],
  [
    'unavailable third option',
    [...begin, { ...review, status: 'late' }, { event: raw.measure }, raw, { status: 'on_time' }],
  ],
  [
    'rank without groups',
    [...begin, { ...review, rank: 'highest' }, { event: raw.measure }, { ...raw, rank: 'highest' }],
  ],
  ['failed final review', [...simple.slice(0, -1), { missing: 'ignored condition', verdict: 'correct' }]],
  ['failed event review', [...simple.slice(0, -1), { missing: 'none', verdict: 'event' }]],
])('blocks execution for %s', async (_, outputs) => {
  const m = mock(outputs);
  expect((await m.run()).checked).toBe(false);
  expect(m.executions()).toHaveLength(0);
});
it('does not turn an unsupported reporting window into an allowed transit filter', async () => {
  const m = mock([...begin, review, { '999 days': 'lookback' }], {
    bindings: { '999 days': ['transit_less_than'] },
  });
  expect((await m.run({ question: 'zeta 999 days' })).checked).toBe(false);
  expect(m.messages.at(-1)).toEqual({ question: 'zeta 999 days' });
  expect(m.rpc).toHaveLength(1);
});
it('requires evidence for the exact number being bound', async () => {
  const m = mock(
    [
      ...begin,
      review,
      { event: raw.measure },
      { ...raw, '2 kg': 'weight_less_than' },
      { measure: 'zeta', '2 kg': '12 kg' },
      approved,
    ],
    { bindings: { '2 kg': ['weight_less_than'] } },
  );
  expect((await m.run({ question: 'zeta 12 kg 2 kg' })).checked).toBe(false);
  expect(m.executions()).toHaveLength(0);
});
it('dispatches the same input as help, a blocked action, or a report based on the model', async () => {
  const help = mock([{ action: 'help' }]);
  expect(await help.run()).toBeNull();
  const write = mock([{ action: 'write' }]);
  expect((await write.run()).answer).toContain('read-only');
  expect(write.rpc).toHaveLength(0);
  expect(help.rpc).toHaveLength(0);
  expect((await mock(simple).run()).checked).toBe(true);
});
it('cannot execute an operational action against a prior report', async () => {
  const m = mock([{ action: 'report' }, { intent: 'modify database' }], { previous: plan });
  expect((await m.run()).answer).toContain('read-only');
  expect(m.request).not.toHaveBeenCalled();
});
it('requires an independently confirmed amendment before accepting a disputed action', async () => {
  const m = mock([{ action: 'write' }, { intent: 'report edit' }, { relation: 'uncertain' }], {
    previous: plan,
  });
  expect((await m.run()).checked).toBe(false);
  expect(m.rpc).toEqual([]);
});
it('retains exactly the last approved state for a retry, even after multiple rejections', async () => {
  const ctx = prior();
  for (let i = 0; i < 2; i++) {
    const refused = mock([...edit.slice(0, 3), { ...review, coverage: 'missing data' }], { previous: plan });
    expect((await refused.run({ context: ctx })).parcelContext).toBe(ctx);
    expect(refused.executions()).toHaveLength(0);
  }
  const m = mock(
    [
      { action: 'write' },
      { intent: 'report edit' },
      { relation: 'amendment' },
      ...edit.slice(2),
      delta,
      { status: 'zeta' },
      approved,
    ],
    { previous: plan, resolved: changed },
  );
  const res = await m.run({ context: ctx });
  expect(res.checked).toBe(true);
  const state = store.read(res.parcelContext).orders[0];
  expect(state.turns).toHaveLength(2);
  expect(state.plan).toEqual(changed);
  expect(m.executions()[0].previous).toEqual(state.turns.slice(0, 1));
  expect(m.select.mock.calls[5][0].anyOf[0].properties.measure.enum).toEqual(['refine']);
});
it('starts a complete report from empty state even when context alone suggests an edit', async () => {
  const m = mock([simple[0], { intent: 'report edit' }, ...simple.slice(1)], { previous: plan });
  const res = await m.run();
  expect(m.messages[0]).toEqual({ question: 'zeta' });
  expect(JSON.stringify(m.messages)).not.toContain('omega');
  expect(m.executions()[0].previous).toEqual([]);
  expect(store.read(res.parcelContext).orders[0].turns).toHaveLength(1);
});
it('checks current authorization and unrelated fields before accepting a changed plan', async () => {
  for (const settings of [
    { previous: { ...plan, group: 'city' } },
    { previous: plan, resolved: { ...changed, event: 'receipt' } },
  ]) {
    const m = mock([...edit, delta, { status: 'zeta' }, approved], settings);
    expect((await m.run({ context: prior() })).checked).toBe(false);
    expect(m.executions()).toHaveLength(0);
  }
});
it('isolates snapshots and rejects stale state before model access', async () => {
  for (const extra of [
    { identity: 'someone-else' },
    { identity: undefined },
    { page: '/elsewhere' },
    { context: prior(1, Date.now() - 1) },
    { context: 'not a snapshot' },
    { env: { ...env, LOGISTICS_GUIDE_BACKEND: 'ollama-lora' } },
  ]) {
    const m = mock(simple, { previous: plan });
    expect((await m.run(extra)).checked).toBe(false);
    expect(m.select).not.toHaveBeenCalled();
    expect(m.request).not.toHaveBeenCalled();
  }
});
it('rejects a sixth accepted amendment', async () => {
  const m = mock([...edit, delta, { status: 'zeta' }, approved], { previous: plan, resolved: changed });
  expect((await m.run({ context: prior(5) })).checked).toBe(false);
  expect(m.rpc).toHaveLength(0);
});
it('requires consistent pending and verified server states', async () => {
  for (const fields of [{ decision: 'other' }, { pending: true }, { verified: false }, { answer: '' }]) {
    const m = mock(simple, { reply: { verified: true, decision: 'model', answer: 'OK', ...fields } });
    expect((await m.run()).checked).toBe(false);
  }
});
