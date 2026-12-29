// Offline materializer only. Training and inference share the original decision contracts.
import { readFileSync } from 'node:fs';
import { inventory, planningPrompt, proposal, valid } from '../server/parcel-decisions.mjs';

const cases = JSON.parse(readFileSync(0, 'utf8'));
const rows = [];
for (const { id, family, split, offer, output, inspect, labels } of cases) {
  const sample = (task, prompt, input, schema, target) => {
    if (!valid(schema, target)) throw new Error(`Illegal ${task} target ${id}`);
    // Preserve property order all the way through serialization of assistant responses.
    rows.push({ id: task + '/' + id, family, split, task, prompt,
      user: JSON.stringify(input), schema, target });
  };
  const scope = await inventory(async (schema, prompt, input) => {
    let answer;
    if (schema.properties.inspect) answer = { inspect };
    else if (schema.properties.coverage) {
      answer = { coverage: 'available', status: labels.status, rank: labels.rank };
    } else {
      const keys = Object.keys(schema.properties);
      if (!keys.length || keys.some(k => !Object.hasOwn(labels.slots, k)))
        throw new Error(`Unexpected duration field ${id}`);
      answer = Object.fromEntries(keys.map(k => [k, labels.slots[k] === 'lookback' ? 'lookback' : 'transit']));
      sample('duration', prompt, input, schema, answer);
    }
    if (!valid(schema, answer)) throw new Error(`Invalid inventory response ${id}`);
    return answer;
  }, offer, output, false);
  const spec = proposal(offer, false, scope);
  const { measure, calendar, status, group_by, rank, slots } = labels;
  const values = { measure, ...slots, calendar, status, group_by, rank };
  const candidates = spec.schema.anyOf.filter(({ properties }) =>
    Object.entries(properties).every(([k, rule]) => rule.enum.includes(values[k])));
  if (candidates.length !== 1 || spec.schema.anyOf.length < 2)
    throw new Error(`Nonunique or forced plan ${id} ${JSON.stringify(values)} ${JSON.stringify(spec.schema)}`);
  const target = Object.fromEntries(Object.keys(candidates[0].properties).map(k => [k, values[k]]));
  sample('plan', planningPrompt, { ...spec.input, requirements: scope }, spec.schema, target);
  if (measure !== 'unsupported') rows.at(-1).decoded = spec.decode(target).selection;
}
console.log(JSON.stringify(rows));
