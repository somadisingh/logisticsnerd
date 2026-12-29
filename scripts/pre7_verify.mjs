// Offline materialization through the same proposal decoder, evidence grammar and audit task.
import { readFileSync } from 'node:fs';
import { isDeepStrictEqual } from 'node:util';
import {
  ground, proposal, valid, verificationPrompt, verdictSchema,
} from '../server/parcel-decisions.mjs';

const rows = [];
for (const row of JSON.parse(readFileSync(0, 'utf8'))) {
  const { id, family, split, raw, offer, scope, expected, quotes, resolved, target } = row;
  const spec = proposal(offer, false, scope);
  if (!valid(spec.schema, raw)) throw Error('Invalid upstream proposal ' + id);
  const { selection, decisions, fixed } = spec.decode(raw);
  if (!isDeepStrictEqual(expected, selection)) throw Error('Changed resolved selection ' + id);
  const question = spec.input.question;
  const evidence = await ground(async (schema) => {
    const reply = Object.fromEntries(schema.required.map(key => [key, quotes[key]]));
    if (!valid(schema, reply)) throw Error('Ungrounded evidence for ' + id + ' ' + JSON.stringify(reply));
    return reply;
  }, question, decisions, fixed);
  if (!evidence || !valid(verdictSchema, target)) throw Error('Unverifiable row ' + id);
  const user = JSON.stringify({ question, previous: spec.input.previous, proposal: selection, evidence, resolved });
  rows.push({ id, family, split, task: 'verify', prompt: verificationPrompt, user, schema: verdictSchema, target });
}
console.log(JSON.stringify(rows));
