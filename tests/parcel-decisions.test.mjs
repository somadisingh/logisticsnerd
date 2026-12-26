import { expect, it } from 'vitest';
import { proposal, preservesScope } from '../server/parcel-decisions.mjs';

const defaults = { group_by: 'none', status: 'all', rank: 'none', calendar: 'default' };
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
