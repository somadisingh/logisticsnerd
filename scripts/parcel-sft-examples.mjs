// Materialize training messages through the frozen inventory function. No benchmark inputs.
import { readFileSync } from 'node:fs';
import { inventory, valid } from '../server/parcel-decisions.mjs';

const source = JSON.parse(readFileSync(new URL('../docs/parcel-sft/inventory.json', import.meta.url)));
const seen = new Set();
const rows = [];
for (const [split, groups] of Object.entries(source)) {
  for (const [family, members] of Object.entries(groups)) {
    if (seen.has(family)) throw Error('Split family ' + family);
    seen.add(family);
    for (const [i, [question, inspect, coverage, status = 'all', rank = 'none', names = {}]] of members.entries()) {
      const bindings = Object.fromEntries(Object.entries(names).map(([key, role]) => [key, [role]]));
      const input = { question, bindings, groups: Object.values(names) };
      const properties = { status: {}, measure: { enum: ['count'] } };
      const offer = { input, schema: { anyOf: [{ properties }] }, outcomes: { report: ['count'] } };
      // Only the second call is supervised. The highlighted span is supplied as
      // context at training time, and is model-generated at application time.
      await inventory(async (schema, prompt, data) => {
        if (schema.properties.inspect) {
          if (!valid(schema, { inspect })) throw Error('Invalid quotation ' + inspect);
          return { inspect };
        }
        const target = { coverage, status, rank };
        if (!valid(schema, target)) throw Error('Invalid label ' + family);
        rows.push({ id: family + '-' + i, split, prompt, schema, user: JSON.stringify(data), target });
        return target;
      }, offer, 'report', false);
    }
  }
}
console.log(JSON.stringify(rows));
