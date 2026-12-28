// Collect only the stock inspection prompt. Neither the target nor any test key is used.
import { readFileSync } from 'node:fs';
import { inventory } from '../server/parcel-decisions.mjs';

const requests = [];
const done = Symbol('first-stage-only');
for (const { id, offer, output } of JSON.parse(readFileSync(0, 'utf8'))) {
  try {
    await inventory(async (schema, system, data) => {
      if (!schema.properties.inspect) throw Error('Expected span request');
      requests.push({ id, schema, system, user: JSON.stringify(data) });
      throw done;
    }, offer, output, true);
  } catch (error) {
    if (error !== done) throw error;
  }
}
console.log(JSON.stringify(requests));
