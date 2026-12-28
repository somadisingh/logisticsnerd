// Offline only. Reuse both prompts verbatim from the hashed Phase 3.3 module.
import { readFileSync } from 'node:fs';
import { choices, constrained, object, phrases, valid } from '../server/parcel-decisions.mjs';
const source = readFileSync(new URL('../server/parcel-phase33.mjs', import.meta.url), 'utf8');
function frozen(name) {
  const match = source.match(new RegExp("const " + name + "\\s*=\\s*'([^'\\\\]+)';"));
  if (!match) throw Error('Missing literal prompt ' + name);
  return match[1];
}
const focusPrompt = frozen('focusPrompt');
const relationPrompt = frozen('relationReview');
const relationSchema = constrained(object({ relation: choices(['continuation', 'independent', 'ambiguous']) }));
const examples = JSON.parse(readFileSync(0, 'utf8'));
console.log(JSON.stringify(examples.map(({ id, previousRequest, question, target, focus }) => {
  const schema = constrained(object({ focus: choices(phrases(question)) }));
  if (focus === undefined)
    return { id, schema, system: focusPrompt, user: JSON.stringify({ previousRequest, question }) };
  if (!valid(schema, { focus }) || !valid(relationSchema, target)) throw Error('Invalid supervision ' + id);
  return { id, split: 'train', prompt: relationPrompt, schema: relationSchema,
    user: JSON.stringify({ previousRequest, question, focus }), target };
})));
