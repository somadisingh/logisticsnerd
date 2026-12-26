import { expect, it, vi } from 'vitest';
import { evidenceAnswer, proposal, preservesScope } from '../server/parcel-evidence.mjs';
import { memoryStore } from '../server/guide-memory.mjs';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';

const env = { LOGISTICS_API_TOKEN: 'unique-secret-for-test', LOGISTICS_GUIDE_BACKEND: 'mlx' };
const defaults = { group_by: 'none', status: 'all', rank: 'none', calendar: 'default' };
const plan = { measure: 'count_deliveries', ...defaults };
const accept = { missing: 'none', verdict: 'correct' };
const ticket = memoryStore(env, 'scope', 'parcel-evidence-v2:/');
const context = (prior) => ticket.write({ orders: [prior], until: Date.now() + 60_000 });
const ready = { metric: 'count', filters: [], missing: '' };

function offer(previous = null, bindings = {}) {
  const field = (values) => ({ type: 'string', enum: values });
  const props = {
    measure: field(['count_deliveries', 'median_volume', ...(previous ? ['refine'] : [])]),
    group_by: field(['none', 'city']),
    status: field(['all', 'late']),
    rank: field(['none', 'highest']),
    calendar: field(['default', 'last week']),
  };
  if (Object.keys(bindings).length)
    props.bindings = {
      properties: Object.fromEntries(Object.entries(bindings).map(([k, v]) => [k, field(v)])),
    };
  return {
    outcomes: {
      count: ['count_deliveries'],
      volume: ['median_volume'],
      ...(previous ? { 'continue previous request': ['refine'] } : {}),
    },
    input: { previous, question: 'words', groups: ['none', 'city'], calendar: props.calendar.enum, bindings },
    schema: { anyOf: [{ properties: props }] },
  };
}
const constraints = { coverage: 'available', status: 'all', rank: 'none' };
function run(decisions, options = {}) {
  const requests = [];
  const select = vi.fn(async (schema, messages) => {
    const question = JSON.parse(messages[1].content).question;
    if (schema.properties?.reference)
      return {
        result: {
          reference:
            options.reference ??
            (options.output === 'continue previous request' ? 'dependent' : 'standalone'),
        },
      };
    if (schema.properties?.output) return { result: { output: options.output ?? 'count' } };
    if (schema.properties?.inspect) return { result: { inspect: options.inspect ?? question.split(' ')[0] } };
    if (
      schema.properties &&
      Object.values(schema.properties).every((field) => field.enum.includes('preserve'))
    )
      return { result: options.replacements };
    if (schema.properties?.coverage) return { result: options.constraints ?? constraints };
    if (
      schema.properties &&
      Object.values(schema.properties).every((field) => field.enum.includes('transit'))
    )
      return { result: options.periods };
    return { result: decisions.shift(), elapsed: 12 };
  });
  const request = vi.fn(async (url, opts) => {
    expect(url).toBe('http://127.0.0.1:8001/internal/parcel-plan');
    const payload = JSON.parse(opts.body);
    requests.push(payload);
    if (!payload.selection) {
      const catalog = options.offer ?? offer();
      return Response.json({ ...catalog, input: { ...catalog.input, question: payload.question } });
    }
    if (payload.validate_only) return Response.json(options.validation ?? { resolved: ready });
    return Response.json(
      options.result ?? { answer: 'OK', verified: true, decision: 'model', route: 'aggregate' },
    );
  });
  return {
    request,
    select,
    executions: () => requests.filter((r) => r.selection && !r.validate_only),
    requests,
    ask: (question = 'opaque', extra = {}) =>
      evidenceAnswer({
        env,
        identity: 'scope',
        page: '/',
        signal: new AbortController().signal,
        question,
        select,
        request,
        ...extra,
      }),
  };
}

it('pins the stock baseline, metric definitions, runtime and fixture', () => {
  const lines = readFileSync('docs/parcel-base.sha256', 'utf8').trim().split('\n');
  expect(lines.length).toBeGreaterThanOrEqual(10);
  for (const line of lines) {
    const [expected, path] = line.split('  ');
    expect(createHash('sha256').update(readFileSync(path)).digest('hex'), path).toBe(expected);
  }
});

it('uses only model-selected meanings for identical unfamiliar text', async () => {
  for (const measure of ['count_deliveries', 'median_volume']) {
    const h = run([{ ...plan, measure }, { measure: 'fünf' }, accept], {
      output: measure === 'median_volume' ? 'volume' : 'count',
    });
    const result = await h.ask('fünf');
    expect(result.checked).toBe(true);
    expect(h.executions()).toEqual([{ question: 'fünf', previous: [], selection: { ...plan, measure } }]);
    expect(h.requests[1].selection).toEqual(h.executions()[0].selection);
    expect(JSON.stringify(h.select.mock.calls)).not.toContain(env.LOGISTICS_API_TOKEN);
    expect(ticket.read(result.parcelContext).orders[0].proofs[0].evidence.measure).toBe('fünf');
  }
});

it('validates closed proposals, exact evidence for every field and full coverage before execution', async () => {
  for (const decisions of [
    [],
    [{ ...plan, sql: 'unsafe' }],
    [{ ...plan, status: 'unknown' }],
    [{ measure: 'unsupported' }],
    [plan, {}],
    [plan, { measure: '' }],
    [plan, { measure: 'another phrase' }, accept],
    [{ ...plan, group_by: 'city' }, { measure: 'opaque' }, accept],
    [plan, { measure: 'opaque' }, { ...accept, missing: 'ignored condition' }],
    [plan, { measure: 'opaque' }, { ...accept, missing: 'unknown name' }],
    [plan, { measure: 'opaque' }, { ...accept, verdict: 'unsupported' }],
    [plan, { measure: 'opaque' }, { ...accept, verdict: 'context' }],
    [plan, { measure: 'opaque' }, { ...accept, verdict: 'measure' }],
    [plan, { measure: 'opaque' }, { ...accept, extra: 'bad' }],
  ]) {
    const h = run(decisions);
    const reply = await h.ask();
    expect(reply.checked).toBe(false);
    expect(reply.parcelContext).toBeUndefined();
    expect(h.executions()).toEqual([]);
  }
});
it('does not bypass a catalog refusal or rely on a stale stored plan', async () => {
  const h = run([plan, { measure: 'opaque' }, accept], {
    validation: { answer: 'access denied', verified: false },
  });
  expect((await h.ask()).answer).toBe('access denied');
  expect(h.select).toHaveBeenCalledTimes(4);
  expect(h.executions()).toEqual([]);
  const x = run([], { offer: offer({ ...ready, filters: [['city', '=', 'Oslo']] }) });
  const token = context({
    plan: ready,
    proofs: [{ evidence: { measure: 'x' } }],
    turns: [{ question: 'x', selection: plan }],
  });
  expect((await x.ask('opaque', { context: token })).checked).toBe(false);
  expect(x.request).toHaveBeenCalledTimes(1);
  expect(x.select).not.toHaveBeenCalled();
});

it('revalidates a single limited repair, rejecting a second disagreement or another change', async () => {
  const bad = { ...plan, group_by: 'city' };
  const issue = { ...accept, verdict: 'grouping' };
  const attempt = [bad, { measure: 'opaque', group_by: 'opaque' }, issue];
  const ok = run([...attempt, plan, { measure: 'opaque' }, accept]);
  expect((await ok.ask()).checked).toBe(true);
  expect(ok.requests.filter((x) => x.validate_only)).toHaveLength(2);
  expect(ok.executions().map((x) => x.selection)).toEqual([plan]);
  for (const wrong of [bad, { ...plan, measure: 'median_volume' }, { ...plan, status: 'late' }, plan]) {
    const h = run([...attempt, wrong, { measure: 'opaque' }, issue, plan, { measure: 'opaque' }, accept]);
    expect((await h.ask()).checked).toBe(false);
    expect(h.executions()).toEqual([]);
    expect(h.select.mock.calls.length).toBeLessThanOrEqual(9);
  }
});

it('offers one reporting window and allows a distinct transit deadline', () => {
  const roles = ['transit_at_most', 'lookback'];
  const p = proposal(offer(null, { '6 days': roles, '61 days': roles }));
  const branches = p.schema.anyOf.slice(1).map((x) => x.properties);
  expect(branches).toHaveLength(3);
  for (const fields of branches) {
    const count = Object.values(fields).filter((f) => f.enum.includes('lookback')).length;
    expect(count).toBeLessThanOrEqual(1);
    if (count) expect(fields.calendar.enum).toEqual(['default']);
  }
});

it('keeps structured plans and evidence across corrections and isolates new topics', async () => {
  const prior = {
    ...ready,
    filters: [
      ['weight', '>', '3000'],
      ['city', '=', 'Paris'],
    ],
  };
  const a = run([plan, { measure: 'opaque' }, accept], { validation: { resolved: prior } });
  const first = await a.ask();
  const amended = {
    ...ready,
    filters: [
      ['city', '=', 'Paris'],
      ['weight', '>', '7000'],
    ],
  };
  const b = run([{ ...defaults, measure: 'refine', '7 kg': 'same_bound' }, { '7 kg': '7 kg' }, accept], {
    output: 'continue previous request',
    replacements: { '7 kg': 'preserve' },
    offer: offer(prior, { '7 kg': ['weight_greater_than', 'weight_at_most'] }),
    validation: { resolved: amended },
  });
  const second = await b.ask('7 kg', { context: first.parcelContext });
  const state = ticket.read(second.parcelContext).orders[0];
  expect(state.plan).toEqual(amended);
  expect(state.proofs).toHaveLength(2);
  expect(state.proofs[1].measureFromTurn).toBe(0);
  expect(state.proofs[1].evidence).toEqual({ '7 kg': '7 kg' });
  expect(state.turns[1].selection.bindings).toEqual({ '7 kg': 'weight_greater_than' });
  expect(b.executions()[0].previous).toEqual(state.turns.slice(0, 1));
  const c = run([plan, { measure: 'opaque' }, accept], { offer: offer(amended) });
  const third = await c.ask('opaque', { context: second.parcelContext });
  expect(c.executions()[0].previous).toEqual([]);
  expect(ticket.read(third.parcelContext).orders[0].proofs).toHaveLength(1);
});

it('rejects changed actors, pages, expired or tampered snapshots before planning', async () => {
  const h = run([plan, { measure: 'opaque' }, accept]);
  const { parcelContext } = await h.ask();
  for (const change of [
    { identity: 'other' },
    { page: '/elsewhere' },
    { context: parcelContext + 'mutated' },
    { context: ticket.write({ orders: [{}], until: Date.now() - 1 }) },
  ]) {
    const other = run([]);
    expect((await other.ask('hello', { context: parcelContext, ...change })).checked).toBe(false);
    expect(other.request).not.toHaveBeenCalled();
    expect(other.select).not.toHaveBeenCalled();
  }
});

it('retains verified missing details without claiming a calculation and refuses non-stock inference', async () => {
  const h = run([plan, { measure: 'opaque' }, accept], {
    validation: { resolved: { ...ready, missing: 'warehouse' } },
    result: { pending: true, verified: false, answer: 'Which warehouse?' },
  });
  const pending = await h.ask();
  expect(pending.checked).toBe(false);
  expect(ticket.read(pending.parcelContext).orders[0].plan.missing).toBe('warehouse');
  const denied = run([]);
  expect(
    (await denied.ask('anything', { env: { ...env, LOGISTICS_GUIDE_BACKEND: 'ollama-lora' } })).checked,
  ).toBe(false);
  expect(denied.request).not.toHaveBeenCalled();
});

it('requires the exact value for a single permitted role, including original case and spacing', async () => {
  const single = offer(null, { '4 kg': ['weight_equal'] });
  const question = '14 kg and 4KG';
  const raw = { ...plan, '4 kg': 'weight_equal' };
  for (const citation of ['14 kg', '4KG']) {
    const h = run([raw, { measure: 'and', '4 kg': citation }, accept], { offer: single });
    const response = await h.ask(question);
    expect(response.checked).toBe(citation === '4KG');
    expect(h.select.mock.calls[4][0].properties['4 kg'].enum).toEqual(['4KG']);
  }
});

it('does not ask for details for an unavailable output', async () => {
  const h = run([plan], {
    output: 'unavailable',
    validation: { resolved: { ...ready, missing: 'warehouse' } },
  });
  const result = await h.ask();
  expect(result.checked).toBe(false);
  expect(result.parcelContext).toBeUndefined();
  expect(h.executions()).toEqual([]);
});

it('rejects an approval when the model supplied no supporting phrase', async () => {
  const h = run([plan, { measure: 'NO_SUPPORT' }, accept]);
  expect((await h.ask()).checked).toBe(false);
  expect(h.executions()).toEqual([]);
  expect(h.select).toHaveBeenCalledTimes(5);
});

it('keeps the verified original operation when a follow-up only supplies an authorized entity', async () => {
  const initial = run([plan, { measure: 'opaque' }, accept]);
  const { parcelContext } = await initial.ask();
  const later = run([{ ...defaults, measure: 'refine' }, accept], {
    output: 'continue previous request',
    offer: offer(ready, { Athens: ['city'] }),
    validation: { resolved: { ...ready, filters: [['city', '=', 'Athens']] } },
  });
  const result = await later.ask('Athens', { context: parcelContext });
  expect(result.checked).toBe(true);
  const state = ticket.read(result.parcelContext).orders[0];
  expect(state.proofs[1]).toMatchObject({ entities: { Athens: 'city' }, evidence: {}, measureFromTurn: 0 });
  expect(later.executions()[0].selection.bindings).toEqual({ Athens: 'city' });
  expect(later.select.mock.calls[3][0].anyOf.flatMap((b) => b.properties.measure.enum)).toEqual(['refine']);
  expect(later.select.mock.calls[4][0].properties).toHaveProperty('verdict');
});

it('does not run the update when the catalog cannot represent the amendment', async () => {
  const initial = run([plan, { measure: 'opaque' }, accept]);
  const { parcelContext } = await initial.ask();
  const denied = offer(ready);
  denied.schema.anyOf[0].properties.measure.enum = ['unsupported'];
  const later = run([], { output: 'continue previous request', offer: denied });
  const result = await later.ask('more', { context: parcelContext });
  expect(result.checked).toBe(false);
  expect(later.executions()).toEqual([]);
  expect(later.select).toHaveBeenCalledTimes(3);
});

it('checks the new wording before exposing the previous metric or any proposed SQL plan', async () => {
  const first = run([plan, { measure: 'initial' }, accept]);
  const prior = await first.ask('initial');
  const other = run([{ ...plan, measure: 'median_volume' }, { measure: 'fresh' }, accept], {
    offer: offer(ready),
    output: 'volume',
    constraints: { ...constraints, coverage: 'available' },
  });
  const result = await other.ask('fresh', { context: prior.parcelContext });
  expect(result.checked).toBe(true);
  for (const [, messages] of other.select.mock.calls.slice(0, 4)) {
    expect(messages[1].content).not.toContain('initial');
    expect(messages[1].content).not.toContain('"metric"');
    expect(messages[1].content).not.toContain('count_deliveries');
    expect(messages[1].content).not.toContain('"proposal"');
  }
  expect(other.executions()[0].previous).toEqual([]);
  expect(ticket.read(result.parcelContext).orders[0].turns).toHaveLength(1);
});

it('does not let later planning override a missing concept, ungrounded quote or incompatible condition', async () => {
  for (const options of [
    { constraints: { ...constraints, coverage: 'unknown name' } },
    { constraints: { ...constraints, coverage: 'missing data' } },
    { constraints: { ...constraints, coverage: 'invented' } },
    { inspect: 'outside' },
    { constraints: { ...constraints, status: 'late' } },
    { constraints: { ...constraints, rank: 'highest' } },
    { output: 'volume' },
  ]) {
    const h = run([plan, { measure: 'opaque' }, accept], options);
    expect((await h.ask()).checked).toBe(false);
    expect(h.executions()).toEqual([]);
    expect(h.requests.some((x) => x.validate_only)).toBe(false);
  }
});

it('rejects the reinterpretation of an unavailable reporting window as a transit comparison', async () => {
  const h = run(
    [{ ...plan, '400 days': 'transit_at_most' }, { measure: 'opaque', '400 days': '400 days' }, accept],
    {
      offer: offer(null, { '400 days': ['transit_at_most'] }),
      periods: { '400 days': 'lookback' },
    },
  );
  expect((await h.ask('opaque 400 days')).checked).toBe(false);
  expect(h.executions()).toHaveLength(0);
});

it('allows only the changed dimensions to vary after a patch, even with multi-sided bounds', () => {
  const prior = {
    ...ready,
    target: '',
    event: 'delivery',
    group: 'customer',
    order: 'desc',
    from_date: 'day1',
    through: 'day5',
    filters: [
      ['volume', '>', '100'],
      ['volume', '<', '900'],
      ['city', '=', 'Rome'],
    ],
  };
  const next = { ...prior, filters: [...prior.filters.slice(0, 2), ['city', '=', 'Oslo']] };
  const selection = { ...defaults, measure: 'refine', bindings: { Oslo: 'city' } };
  expect(preservesScope(prior, next, selection)).toBe(true);
  for (const change of [
    { metric: 'sum' },
    { target: 'volume' },
    { event: 'shipment' },
    { order: '' },
    { group: '' },
    { from_date: 'day2' },
    { through: 'day4' },
    { filters: next.filters.slice(1) },
    { filters: next.filters.slice(0, 2) },
    { filters: [...next.filters, ['status', '=', '1']] },
  ]) {
    expect(preservesScope(prior, { ...next, ...change }, selection)).toBe(false);
  }
});

it('preserves the exact authenticated state on a refused edit without committing the failed change', async () => {
  const initial = run([plan, { measure: 'opaque' }, accept]);
  const first = await initial.ask();
  const rejected = run([], {
    offer: offer(ready),
    output: 'continue previous request',
    constraints: { ...constraints, coverage: 'missing data' },
  });
  const fail = await rejected.ask('unavailable', { context: first.parcelContext });
  expect(fail.checked).toBe(false);
  expect(fail.answer).toContain('unchanged');
  expect(fail.parcelContext).toBe(first.parcelContext);
  expect(rejected.executions()).toHaveLength(0);
  const retry = run([{ ...defaults, measure: 'refine' }, accept], {
    offer: offer(ready, { X: ['city'] }),
    output: 'continue previous request',
    validation: { resolved: { ...ready, filters: [['city', '=', 'X']] } },
  });
  const result = await retry.ask('X', { context: fail.parcelContext });
  expect(result.checked).toBe(true);
  expect(ticket.read(result.parcelContext).orders[0].turns.map((t) => t.question)).toEqual(['opaque', 'X']);
});

it('requires the model to choose the meaning of durations independently of the plan', async () => {
  for (const [role, allowed] of [
    ['lookback', 'lookback'],
    ['transit', 'transit_at_most'],
  ]) {
    const h = run([{ ...plan, '8 days': allowed }, { measure: 'opaque', '8 days': '8 days' }, accept], {
      offer: offer(null, { '8 days': ['lookback', 'transit_at_most'] }),
      periods: { '8 days': role },
    });
    expect((await h.ask('opaque 8 days')).checked).toBe(true);
    expect(h.executions()[0].selection.bindings['8 days']).toBe(allowed);
    expect(JSON.parse(h.select.mock.calls[3][1][1].content)).toEqual({ question: 'opaque 8 days' });
  }
});

it('requires an explicit model decision to edit and prevents history from exceeding the snapshot limit', async () => {
  const turns = Array.from({ length: 5 }, () => ({ question: 'x', selection: plan }));
  const token = context({ plan: ready, proofs: turns.map(() => ({ evidence: { measure: 'x' } })), turns });
  for (const reference of ['unclear', 'dependent', 'malformed']) {
    const h = run([], { offer: offer(ready), reference });
    const result = await h.ask('y', { context: token });
    expect(result.checked).toBe(false);
    expect(h.select).toHaveBeenCalledTimes(1);
    expect(h.executions()).toHaveLength(0);
    expect(result.parcelContext).toBeUndefined();
  }
  const h = run([plan, { measure: 'y' }, accept], { offer: offer(ready), reference: 'standalone' });
  const result = await h.ask('y', { context: token });
  expect(result.checked).toBe(true);
  expect(h.executions()[0].previous).toEqual([]);
  expect(ticket.read(result.parcelContext).orders[0].turns).toHaveLength(1);
});

it('does not accept a preview that drops an unrelated dimension on a later correction', async () => {
  const prior = {
    ...ready,
    filters: [
      ['city', '=', 'C'],
      ['weight', '<', '2000'],
    ],
  };
  const token = context({
    plan: prior,
    proofs: [{ evidence: { measure: 'x' } }],
    turns: [{ question: 'x', selection: plan }],
  });
  const h = run([{ ...defaults, measure: 'refine', '1 kg': 'same_bound' }, { '1 kg': '1 kg' }, accept], {
    reference: 'dependent',
    replacements: { '1 kg': 'preserve' },
    offer: offer(prior, { '1 kg': ['weight_less_than', 'weight_equal'] }),
    validation: { resolved: { ...ready, filters: [['weight', '<', '1000']] } },
  });
  const result = await h.ask('1 kg', { context: token });
  expect(result.checked).toBe(false);
  expect(result.parcelContext).toBe(token);
  expect(h.requests.some((x) => x.validate_only)).toBe(true);
  expect(h.executions()).toHaveLength(0);
});
