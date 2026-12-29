// Use the same ordered options and serialization as the frozen parcel planner.
import { readFileSync } from 'node:fs';
import { outputPrompt, choices, object, constrained, continuation } from '../server/parcel-decisions.mjs';

const { outcomes, questions } = JSON.parse(readFileSync(0, 'utf8'));
const options = ['guide', 'unavailable', ...outcomes.filter((k) => k !== continuation)];
const schema = constrained(object({ output: choices(options) }));
const users = questions.map(question => JSON.stringify({ options, previous: null, question }));
console.log(JSON.stringify({ prompt: outputPrompt, schema, options, users }));
