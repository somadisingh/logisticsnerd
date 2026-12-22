import { expect, it, vi } from 'vitest';
import { modelPlanAnswer } from '../server/parcel-planner.mjs';

const rpc = 'http://127.0.0.1:8001/internal/parcel-plan';
const plan = {
  measure: 'count_deliveries',
  calendar: 'last week',
  status: 'all',
  rank: 'none',
  group_by: 'city',
};
const approval = { missing: 'none', verdict: 'correct' };
const token = 'test-local-owner';

function chat(
  decisions,
  execute = { answer: 'exact', verified: true, route: 'aggregate' },
  validations = [],
) {
  const select = vi.fn(async (format) => {
    if (format.properties?.output && decisions[0]?.measure) {
      if (decisions[0].measure === 'guide') return { result: { output: 'guide' }, elapsed: 15 };
      const output = decisions[0].measure === 'refine' ? 'continue previous request' : 'count';
      return { result: { output }, elapsed: 15 };
    }
    const result = decisions.shift();
    return result ? { result, elapsed: 15 } : null;
  });
  const requests = [];
  const request = vi.fn(async (url, options) => {
    expect(url).toBe(rpc);
    expect(options.headers.Authorization).toBe('Bearer ' + token);
    const body = JSON.parse(options.body);
    if (body.validate_only) return Response.json(validations.shift() ?? { resolved: {} });
    requests.push(body);
    if (body.selection) return Response.json(execute);
    return Response.json({
      outcomes: {
        count: ['count_deliveries', 'count_dispatches'],
        weight: ['max_weight'],
        'continue previous request': ['refine'],
      },
      schema: {
        anyOf: [
          {
            properties: {
              measure: {
                type: 'string',
                enum: ['count_deliveries', 'count_dispatches', 'refine', 'max_weight', 'unsupported'],
              },
            },
          },
        ],
      },
      prompt: 'Catalog',
      input: { question: body.question, previous: body.previous },
    });
  });
  const ask = (question, extra = {}) =>
    modelPlanAnswer({
      env: { LOGISTICS_API_TOKEN: token },
      identity: 'scope',
      page: '/',
      question,
      select,
      signal: new AbortController().signal,
      request,
      ...extra,
    });
  return { ask, requests, request, select };
}

it('lets the model own meaning even with no English trigger words and sends the reviewed selection unchanged', async () => {
  const { ask, requests, select } = chat([plan, approval]);
  const question = '¿Cuántos por ciudad?';
  const reply = await ask(question);
  expect(reply.checked).toBe(true);
  expect(requests).toEqual([
    { question, previous: [] },
    { question, previous: [], selection: plan },
  ]);
  expect(JSON.stringify(select.mock.calls)).not.toContain(token);
  expect(JSON.parse(select.mock.calls[0][1][1].content)).not.toHaveProperty('proposal');
  expect(select.mock.calls[1][0].anyOf[0].properties.measure.enum).toEqual([
    'count_deliveries',
    'count_dispatches',
    'unsupported',
  ]);
  expect(JSON.parse(select.mock.calls[2][1][1].content).proposal).toEqual(plan);
  expect(reply.generationMs).toBe(45);
});

it('fails closed when a model or review is absent, inconclusive or rejects coverage', async () => {
  for (const choices of [
    [],
    [plan],
    [{ output: 'unavailable' }],
    [{ output: 'weight' }, plan, approval],
    [{ output: 'count' }, { ...plan, measure: 'refine' }, approval],
    [{ measure: 'unsupported' }],
    [plan, { verdict: 'correct' }],
    [plan, { missing: 'unbound name', verdict: 'correct' }],
    [plan, { missing: 'none', verdict: 'unsupported' }],
    [plan, { missing: 'none', verdict: 'filter' }, plan, { missing: 'none', verdict: 'filter' }],
  ]) {
    const { ask, requests } = chat(choices);
    const reply = await ask('Count parcels by city');
    expect(reply.checked).toBe(false);
    expect(reply.parcelContext).toBeUndefined();
    expect(requests).toHaveLength(1);
    expect(requests[0].selection).toBeUndefined();
  }
});

it('replans at most once on a disagreement and requires a second review', async () => {
  const fixed = { ...plan, measure: 'count_dispatches', group_by: 'warehouse' };
  const { ask, requests, select } = chat([plan, { missing: 'none', verdict: 'event' }, fixed, approval]);
  await ask('For each facility how many orders went out?');
  expect(requests.map((r) => r.selection)).toEqual([undefined, fixed]);
  const retry = JSON.parse(select.mock.calls[3][1][1].content);
  expect(retry.rejected).toEqual(plan);
  expect(retry.issue).toBe('event');
  expect(select).toHaveBeenCalledTimes(5);
});

it('keeps context private, rechecks on each request, and clears it on a new topic', async () => {
  const refine = { ...plan, measure: 'refine' };
  const { ask, requests } = chat([
    plan,
    approval,
    refine,
    approval,
    plan,
    approval,
    plan,
    approval,
    plan,
    approval,
  ]);
  const { parcelContext: context } = await ask('prior');
  expect(context).toBeTruthy();
  const { parcelContext: second } = await ask('change', { context });
  expect(requests.at(-1).previous).toEqual([{ question: 'prior', selection: plan }]);
  await ask('other page', { context: second, page: '/other' });
  expect(requests.at(-1).previous).toEqual([]);
  const { parcelContext: reset } = await ask('start over', { context: second });
  await ask('next', { context: reset });
  expect(requests.at(-1).previous).toEqual([{ question: 'start over', selection: plan }]);
});

it('leaves guide questions to general help and does not attempt writes or supplied SQL', async () => {
  const { ask, requests } = chat([{ measure: 'guide' }]);
  expect((await ask('Delete all orders')).checked).toBe(false);
  expect(requests).toHaveLength(0);
  expect(await ask('Where is the order screen?')).toBeNull();
  expect(requests).toHaveLength(1);
});

it('does not fall through to the rule-based interpreter after an outage or denial', async () => {
  const { ask, request } = chat([plan, approval]);
  request.mockResolvedValueOnce(new Response(null, { status: 403 }));
  expect((await ask('Count deliveries yesterday')).checked).toBe(false);
  expect(request).toHaveBeenCalledTimes(1);
  expect(request.mock.calls[0][0]).toBe(rpc);
});

it('only retries a catalog conflict explicitly marked as repairable', async () => {
  const conflict = { incompatible: true, answer: 'Choose one time window.' };
  const retry = { ...plan, calendar: 'default' };
  const { ask, requests, select } = chat([plan, retry, approval], undefined, [conflict]);
  expect((await ask('Deliveries per city in a given period')).checked).toBe(true);
  expect(requests.map((r) => r.selection)).toEqual([undefined, retry]);
  expect(JSON.parse(select.mock.calls[2][1][1].content).issue).toBe(conflict.answer);
  const denied = chat([plan, retry, approval], undefined, [{ answer: 'Unavailable.' }]);
  expect((await denied.ask('Unpermitted condition')).checked).toBe(false);
  expect(denied.requests).toHaveLength(1);
  expect(denied.select).toHaveBeenCalledTimes(2);
});
