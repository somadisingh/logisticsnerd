// Supervise only the inventory reply. Use actual offers built from each training catalog.
import { readFileSync } from 'node:fs';
import { inventory, valid } from '../server/parcel-decisions.mjs';

const rows = [];
for (const { id, offer, inspect, target, output, amend } of JSON.parse(readFileSync(0, 'utf8'))) {
  await inventory(async (schema, prompt, data) => {
    if (schema.properties.inspect) {
      if (!valid(schema, { inspect })) throw Error('Invalid quote ' + id);
      return { inspect };
    }
    if (!schema.properties.coverage) return {}; // Unsupervised later calls, e.g. duration roles.
    if (!valid(schema, target)) throw Error('Invalid target ' + id);
    rows.push({ id, split: 'train', prompt, schema, user: JSON.stringify(data), target });
    return target;
  }, offer, output, amend);
}
console.log(JSON.stringify(rows));
