import { expect, it, vi } from 'vitest';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { memoryStore } from '../server/guide-memory.mjs';
import { phase32Answer } from '../server/parcel-phase32.mjs';
import { align, partition } from '../server/parcel-coverage.mjs';
import { readQuantities, reconcileQuantities, checkResolved } from '../server/parcel-quantities.mjs';

const env = { LOGISTICS_API_TOKEN: 'isolated-test-key', LOGISTICS_GUIDE_BACKEND: 'mlx' };
const store = memoryStore(env, 'test-tenant', 'parcel-phase32:/');
const base = {
  metric: 'count',
  event: 'delivery',
  missing: '',
  filters: [],
  group: '',
  from_date: '2026-12-12',
  through: '2026-12-18',
};
const raw = {
  measure: 'count_deliveries',
  status: 'all',
  calendar: 'default',
  rank: 'none',
  group_by: 'none',
};
const approval = { missing: 'none', verdict: 'correct' };
const review = { coverage: 'available', status: 'all', rank: 'none' };
const opening = [
  { action: 'report' },
  { output: 'count' },
  { inspect: 'zeta' },
  review,
  { event: raw.measure },
];
const good = [...opening, raw, { c0: 'covered' }, { measure: 'zeta' }, approval];

function token(plan = base, n = 1, until = Date.now() + 60000) {
  const turns = Array.from({ length: n }, () => ({ question: 'omega', selection: raw }));
  return store.write({
    orders: [
      {
        plan,
        turns,
        proofs: turns.map(() => ({ links: [[0, 'covered']], evidence: { measure: 'omega' } })),
      },
    ],
    until,
  });
}

const field = (...values) => ({ type: 'string', enum: values });
function example(outputs, { previous = null, bindings = {}, resolved = base, reply } = {}) {
  const rpc = [],
    messages = [];
  const props = {
    measure: field(raw.measure, ...(previous ? ['refine'] : [])),
    status: field('all', 'late', 'on_time'),
    rank: field('none', 'highest', 'lowest'),
    group_by: field('none', 'city'),
    calendar: field('default', 'last week'),
  };
  if (Object.keys(bindings).length)
    props.bindings = {
      properties: Object.fromEntries(Object.entries(bindings).map(([k, v]) => [k, field(...v)])),
    };
  const select = vi.fn(async (schema, chat) => {
    messages.push(JSON.parse(chat[1].content));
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
          groups: ['none', 'city', 'customer'],
        },
        schema: { anyOf: [{ properties: props }] },
        outcomes: { count: [raw.measure], ...(previous ? { 'continue previous request': ['refine'] } : {}) },
      });
    if (data.validate_only) return Response.json({ resolved });
    return Response.json(reply ?? { verified: true, decision: 'model', route: 'aggregate', answer: 'OK' });
  });
  return {
    rpc,
    select,
    request,
    messages,
    execute: () => rpc.filter((d) => d.selection && !d.validate_only),
    run: (extra = {}) =>
      phase32Answer({
        env,
        identity: 'test-tenant',
        page: '/',
        question: 'zeta',
        context: previous ? token(previous) : null,
        signal: new AbortController().signal,
        request,
        select,
        ...extra,
      }),
  };
}

it('keeps the entire original phase 3.1 implementation and only appends exports', () => {
  const data = readFileSync('server/parcel-phase31.mjs', 'utf8');
  const [original, suffix] = data.split('\n// Shared with the opt-in phase 3.2 planner.');
  expect(createHash('sha256').update(original).digest('hex')).toBe(
    JSON.parse(readFileSync('docs/parcel-phase31-results.json')).freeze.versions['server/parcel-phase31.mjs'],
  );
  expect(suffix).toMatch(/export \{[\w,\s]+\};\s*$/);
});
it('preserves every word and the complete question for each coverage decision', async () => {
  const text = Array.from({ length: 39 }, (_, i) => 'term' + i).join('   ');
  const parts = partition(text);
  expect(parts.flatMap((v) => v.text.split(/\s+/))).toEqual(text.split(/\s+/));
  expect(partition(Array(56).fill('w').join(' '))).toBeNull();
  const reader = vi.fn(async (schema) =>
    Object.fromEntries(Object.keys(schema.properties).map((k) => [k, 'covered'])),
  );
  const links = await align(reader, text, parts, raw, null);
  expect(links).toHaveLength(5);
  expect(reader.mock.calls[0][2].question).toBe(text);
  expect(reader.mock.calls[0][2].report).toEqual(raw);
});
it('blocks a missing or undecided section at any position', async () => {
  const text = Array(17).fill('opaque').join(' ');
  for (const index of [0, 1, 2]) {
    for (const id of [undefined, 'missing', 'malformed']) {
      const result = { c0: 'covered', c1: 'covered', c2: 'covered', ['c' + index]: id };
      expect(await align(async () => result, text, partition(text), raw, null)).toBeNull();
    }
  }
});
it('runs the same opaque text through independent model choices before a verified query', async () => {
  const m = example(good);
  const res = await m.run();
  expect(res.checked).toBe(true);
  expect(m.messages[6]).toEqual({ question: 'zeta', report: raw, slices: { c0: 'zeta' } });
  expect(m.messages[6]).not.toHaveProperty('parts');
  expect(m.rpc[1].selection).toEqual(m.execute()[0].selection);
  expect(m.request.mock.calls.every(([url]) => url === 'http://127.0.0.1:8001/internal/parcel-plan')).toBe(
    true,
  );
  expect(JSON.stringify(m.messages)).not.toContain(env.LOGISTICS_API_TOKEN);
  expect(store.read(res.parcelContext).orders[0].proofs[0].links).toEqual([[0, 'covered']]);
  expect(await example([{ action: 'help' }]).run()).toBeNull();
});
it.each([
  ['missing calculation', [...opening, {}]],
  ['fabricated role', [...opening, { ...raw, measure: 'delete' }]],
  ['unavailable property', [...good.slice(0, 6), { c0: 'missing' }]],
  ['unapproved claim', [...good.slice(0, 6), { c0: 'input0' }]],
  ['fabricated citation', [...good.slice(0, -2), { measure: 'bad' }, approval]],
  ['incomplete review', [...good.slice(0, -1), { ...approval, missing: 'ignored condition' }]],
  ['unsupported action', [{ action: 'write' }]],
  ['missing inference', []],
])('withholds execution for %s', async (_, outputs) => {
  const m = example(outputs);
  expect((await m.run()).checked).toBe(false);
  expect(m.execute()).toEqual([]);
});
it('checks the final operator, exact scaled units and full time window in the preview', () => {
  for (const [key, role, target, n] of [
    ['0.125 kg', 'weight_at_most', 'weight', '125.0'],
    ['125 grams', 'weight_at_most', 'weight', '125'],
    ['.00025 m³', 'volume_at_most', 'volume', '250'],
    ['0.25 L', 'volume_at_most', 'volume', '250.00'],
    ['12 cm^3', 'volume_at_most', 'volume', '12'],
    ['2 days', 'transit_at_most', 'transit', '172800'],
    ['0.3 hours', 'transit_at_most', 'transit', '1080'],
  ]) {
    const s = { ...raw, bindings: { [key]: role } };
    const test = (op, value) => checkResolved(s, { ...base, filters: [[target, op, value]] }, {});
    expect(test('<=', n), key).toBe(true);
    expect(test('<', n)).toBe(false);
    expect(test('<=', '12345')).toBe(false);
  }
  for (const [literal, want] of [
    ['7 days', true],
    ['1 week', true],
    ['8 days', false],
    ['2 hours', false],
  ])
    expect(checkResolved({ ...raw, bindings: { [literal]: 'lookback' } }, base, {})).toBe(want);
  expect(
    checkResolved(
      { ...raw, calendar: 'last month' },
      { ...base, from_date: '2024-02-01', through: '2024-02-29' },
      {},
    ),
  ).toBe(true);
  expect(
    checkResolved(
      { ...raw, calendar: 'last month' },
      { ...base, from_date: '2024-02-01', through: '2024-02-28' },
      {},
    ),
  ).toBe(false);
  expect(checkResolved({ ...raw, bindings: { '2026-12-12 to 2026-12-18': 'dates' } }, base, {})).toBe(true);
  expect(checkResolved({ ...raw, bindings: { '2026-12-12 to 2026-12-17': 'dates' } }, base, {})).toBe(false);
});
it('checks item dimensions and carrier deadlines independently', () => {
  const cost = { ...base, metric: 'cost', weight_grams: '1000', volume_cm3: '7000' };
  const selection = { ...raw, bindings: { '1 kg': 'weight_equal', '7 l': 'volume_equal' } };
  expect(checkResolved(selection, cost, {})).toBe(true);
  expect(checkResolved(selection, { ...cost, volume_cm3: '7' }, {})).toBe(false);
  for (const [deadline, ok] of [
    ['<=86400 seconds', true],
    ['<86400 seconds', false],
    ['<=24 seconds', false],
  ])
    expect(
      checkResolved(
        { ...raw, bindings: { '24 hours': 'transit_at_most' } },
        { ...base, metric: 'reliability', deadline },
        {},
      ),
    ).toBe(ok);
});
it('never requests an inequality on a reporting period, including a period outside the archive', async () => {
  const infer = vi.fn();
  for (const days of ['49 days', '600 days']) {
    const slots = { [days]: days === '49 days' ? ['lookback', 'transit_at_most'] : ['transit_at_most'] };
    const bounds = await readQuantities(
      infer,
      { question: 'opaque', slots, same_bound: {} },
      { [days]: 'lookback' },
    );
    expect(bounds).toEqual(days === '49 days' ? { [days]: 'reporting window' } : null);
  }
  expect(infer).not.toHaveBeenCalled();
});
it('reads journey comparisons independently of a simultaneous reporting window', async () => {
  const infer = vi.fn(async () => ({ '4 days': 'at_most' }));
  const input = {
    question: 'opaque',
    slots: { '4 days': ['lookback', 'transit_at_most'], '2 weeks': ['lookback'] },
    same_bound: {},
  };
  expect(await readQuantities(infer, input, { '4 days': 'transit' })).toEqual({
    '4 days': '<=',
    '2 weeks': 'reporting window',
  });
  expect(Object.keys(infer.mock.calls[0][0].properties)).toEqual(['4 days']);
  expect(infer.mock.calls[0][2]).toEqual({ question: 'opaque' });
  expect(
    await readQuantities(async () => ({ '4 days': 'ambiguous' }), input, { '4 days': 'transit' }),
  ).toBeNull();
});
it('allows only an independently chosen edge revision and rechecks the closed schema', async () => {
  const key = '5 kg',
    ops = ['weight_greater_than', 'weight_at_least'];
  const spec = {
    input: { question: 'zeta', same_bound: {}, slots: { [key]: ops } },
    schema: { properties: { [key]: field(...ops) } },
  };
  const decide = (edge, op) =>
    reconcileQuantities(async () => ({ boundary: edge }), spec, { [key]: ops[1] }, { [key]: op });
  expect((await decide('strict', '>')).raw[key]).toBe(ops[0]);
  expect((await decide('inclusive', '>')).raw[key]).toBe(ops[1]);
  expect(await decide('uncertain', '>')).toBeNull();
  expect(await decide('inclusive', '<')).toBeNull();
  expect(await decide('inclusive', 'reporting window')).toBeNull();
  spec.schema.properties[key] = field(ops[1]);
  expect(await decide('strict', '>')).toBeNull();
});
it('submits the boundary chosen after disagreement with its evidence', async () => {
  const literal = '5 kg';
  const m = example(
    [
      ...opening,
      { ...raw, [literal]: 'weight_at_least' },
      { [literal]: 'above' },
      { boundary: 'strict' },
      { c0: 'covered' },
      { measure: 'zeta', [literal]: literal },
      approval,
    ],
    {
      bindings: { [literal]: ['weight_at_least', 'weight_greater_than'] },
      resolved: { ...base, filters: [['weight', '>', '5000']] },
    },
  );
  const res = await m.run({ question: 'zeta 5 kg' });
  expect(res.checked).toBe(true);
  expect(m.execute()[0].selection.bindings[literal]).toBe('weight_greater_than');
});
it.each(['help', 'report', 'unclear', 'follow_up', 'write'])(
  'uses the missing slot when first reader suggests %s',
  async (action) => {
    const previous = { ...base, missing: 'customer' };
    const resolved = { ...base, filters: [['customer', '=', 'zeta']] };
    const m = example(
      [
        { action },
        ...(action === 'write' ? [{ effect: 'report' }] : []),
        { relation: 'supply' },
        { inspect: 'zeta' },
        review,

        { ...raw, measure: 'refine' },
        { c0: 'covered' },
        approval,
      ],
      { previous, resolved, bindings: { zeta: ['customer'] } },
    );
    const res = await m.run();
    expect(res.checked).toBe(true);
    expect(m.execute()[0].previous).toHaveLength(1);
    expect(m.messages.find((x) => x.activeReport).activeReport.waitingFor).toBe('customer');
    expect(store.read(res.parcelContext).orders[0].plan).toEqual(resolved);
  },
);
it('preserves the exact token on refused changes and never advances unresolved inputs', async () => {
  const previous = { ...base, missing: 'customer' };
  const context = token(previous);
  const m = example(
    [
      { action: 'follow_up' },
      { relation: 'supply' },
      { inspect: 'zeta' },
      review,

      { ...raw, measure: 'refine' },
    ],
    { previous, resolved: previous, bindings: { zeta: ['city'] } },
  );
  expect((await m.run({ context })).parcelContext).toBe(context);
  expect(m.execute()).toHaveLength(0);
});
it('resets unrelated state on a model-selected change of topic', async () => {
  const m = example([good[0], { relation: 'edit' }, { dependency: 'self contained' }, ...good.slice(1)], {
    previous: base,
  });
  const res = await m.run();
  expect(m.execute()[0].previous).toEqual([]);
  expect(store.read(res.parcelContext).orders[0].turns).toHaveLength(1);
});
it('stops a write in an active conversation before catalog access', async () => {
  const m = example([{ action: 'write' }, { effect: 'operational' }], { previous: base });
  expect((await m.run()).answer).toContain('read-only');
  expect(m.rpc).toHaveLength(0);
});
it('rejects foreign, expired or overlong state and non-stock backends', async () => {
  for (const args of [
    { identity: 'other' },
    { page: '/other' },
    { context: token(base, 1, Date.now() - 1) },
    { context: token(base, 6) },
    { context: 'bad' },
    { env: { ...env, LOGISTICS_GUIDE_BACKEND: 'ollama-lora' } },
  ]) {
    const m = example(good, { previous: base });
    expect((await m.run(args)).checked).toBe(false);
    expect(m.select).not.toHaveBeenCalled();
    expect(m.rpc).toHaveLength(0);
  }
});
it('never shows unverified historic inputs to the contextual reader', async () => {
  const m = example([{ action: 'help' }], { previous: { ...base, metric: 'flow' } });
  expect((await m.run({ context: token() })).checked).toBe(false);
  expect(m.messages).toEqual([{ question: 'zeta' }]);
  expect(m.execute()).toHaveLength(0);
});

it('distinguishes required exact inputs from independently selectable row limits', async () => {
  const input = {
    question: 'opaque',
    slots: { a: ['weight_equal', 'weight_at_least'], b: ['volume_equal', 'volume_less_than'] },
    same_bound: {},
  };
  const reader = vi.fn(async () => ({ a: 'equal', b: 'below' }));
  expect(await readQuantities(reader, input, {}, new Set(['a']))).toEqual({ a: '=', b: '<' });
  const [schema, , visible] = reader.mock.calls[0];
  expect(visible).toEqual({ question: 'opaque' });
  expect(schema.properties.a.enum).toEqual(['equal', 'ambiguous']);
  expect(schema.properties.b.enum).toContain('below');
  expect(
    await readQuantities(async () => ({ a: 'ambiguous', b: 'below' }), input, {}, new Set(['a'])),
  ).toBeNull();
});
it('checks equality separately even when two direction readings match and preserves inherited limits', async () => {
  const spec = {
    input: {
      question: 'opaque',
      same_bound: { a: 'volume_at_most' },
      slots: { a: ['volume_at_most', 'volume_less_than'] },
    },
    schema: { properties: { a: field('volume_less_than', 'volume_at_most', 'same_bound') } },
  };
  const infer = vi.fn(async () => ({ boundary: 'strict' }));
  expect((await reconcileQuantities(infer, spec, { a: 'volume_at_most' }, { a: '<=' })).raw.a).toBe(
    'volume_less_than',
  );
  expect((await reconcileQuantities(infer, spec, { a: 'same_bound' }, { a: 'unchanged' })).raw.a).toBe(
    'same_bound',
  );
  expect(infer).toHaveBeenCalledTimes(1);
  expect(
    await reconcileQuantities(async () => ({ boundary: 'exact' }), spec, { a: 'volume_at_most' }, { a: '<' }),
  ).toBeNull();
});
it('exposes only the selected bundled outputs during a coverage review', async () => {
  const prior = { plan: base, turns: [{ selection: { measure: 'shipper_delay' } }] };
  const reader = vi.fn(async () => ({ c0: 'covered' }));
  await align(reader, 'opaque', partition('opaque'), { measure: 'refine' }, prior, { missing: 'shipper' });
  const input = reader.mock.calls[0][2];
  expect(input.outputs).toContain('fraction');
  expect(input.outputs).not.toContain('freight');
  expect(input.clarificationRequired).toBe('shipper');
});

it('balances coverage without losing or repeating tokens at a window boundary', () => {
  for (let n = 1; n <= 54; n++) {
    const tokens = Array.from({ length: n }, (_, i) => 't' + i);
    const parts = partition(tokens.join(' '));
    const lengths = parts.map((p) => p.text.split(' ').length);
    expect(Math.max(...lengths)).toBeLessThanOrEqual(8);
    expect(Math.max(...lengths) - Math.min(...lengths)).toBeLessThanOrEqual(1);
    expect(parts.flatMap((p) => p.text.split(' '))).toEqual(tokens);
  }
});
