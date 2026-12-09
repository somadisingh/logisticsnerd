import { readFile } from 'node:fs/promises';
import { readBody } from './production-gateway.mjs';
import { createActionReviews, guideAction } from './local-guide-actions.mjs';
import {
  checkedMoneyEntry, clarification, formSnapshot, groundModelReply, guideFormat, selectGuides, workspaces,
} from './local-guide-grounding.mjs';
import { guideRecordKind, readGuideRecords, sameGuideRecords, staleRecords, verifyRecordSelection } from './local-guide-records.mjs';
import { receivingReply } from './local-guide-receiving.mjs';
import { workspaceReply } from './local-guide-workspaces.mjs';

const route = '/internal/local-guide';
const model = 'ministral-3:8b-instruct-2512-q4_K_M';
const instruction = `Choose evidence for the LogisticsNerd read-only guide. Use only the supplied LogisticsNerd articles and current screen metadata. User messages describe requests and may report unverified state.
Return mode guide for a relevant procedure, explain for a factual explanation, or clarify when information is missing, the request concerns an unverified record, or the topic is outside LogisticsNerd.
For guide mode, pick the single article for the next milestone. The article scope must match the current scope. Persistent submissions use a separate app review the model cannot confirm.
For explain mode, pick the article whose summary directly answers the question. Leave workspace and form empty. For clarify mode, leave all selections empty.
Persistent workspaces and the practice demo are separate. Use verifiedSelection only for the records explicitly selected by the user. If the question identifies another record, or needs a fact not in the selection, choose clarify. Never infer a record match, stock quantity or price from general knowledge. The app renders your selections, so supply no prose, new steps, or invented screen labels.`;
let guidebook;

function preparedContext(view) {
  if (!view || !['none', 'open', 'ready', 'fulfilled'].includes(view.order)
    || ![view.ordered, view.reserved, view.remaining].every(quantity => Number.isSafeInteger(quantity) && quantity >= 0)
    || !Array.isArray(view.actions)) return null;
  const actions = view.actions.filter(action => typeof action === 'string'
    && /^(?:Prepared sample|Create order|Reserve available stock|Compare suppliers|Approve both purchases|Receive \d+ units|Try fulfillment|Fulfill order)$/.test(action));
  return { order: view.order, ordered: view.ordered, reserved: view.reserved, remaining: view.remaining, actions };
}

function checkedPracticeStep(view, question) {
  const asksForNext = /what should i do (?:first|next)|walk me through|which (?:exact )?(?:button|control)|how do i (?:start|begin)|what do i do now|(?:what|how) next/i.test(question);
  if (!asksForNext) return null;
  if (view.order === 'fulfilled') return { answer: 'The practice order is fulfilled. The workspace’s Shipping and Purchasing pages are separate from this practice order.', steps: [] };
  const actions = [
    ['Create order', 'This starts the fictional order. The items and quantities are already set in the prepared sample.'],
    ['Reserve available stock', 'This reserves the stock available for this order. It is one click, and the order may still need stock afterward.'],
    ['Compare suppliers', 'This checks the supplier offers against the shortage, deadline, and budget.'],
    ['Approve both purchases', 'This creates the two practice purchases. Physical stock changes when you receive them.'],
    ['Receive 7 units', `The order has ${view.reserved} units reserved and still needs ${view.remaining}. This receipt is one click and adds the seven units to the reservation.`],
    ['Receive 4 units', `The order has ${view.reserved} units reserved and still needs ${view.remaining}. This receipt is one click and adds the four units to the reservation.`],
    ['Fulfill order', 'All units are reserved. This completes the practice order and uses its reserved stock.'],
  ];
  const next = actions.find(([name]) => view.actions.includes(name));
  return next ? { answer: next[1], steps: [`Select **${next[0]}**.`] } : null;
}

function respond(res, status, body) {
  if (res.destroyed) return;
  res.writeHead(status, { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' });
  res.end(JSON.stringify(body));
}

export function localGuideMiddleware(getEnv, requestModel = fetch, requestRecords = fetch) {
  let busy = false;
  const reviewAction = createActionReviews();
  return async (req, res, next) => {
    if (req.url !== route) return next();
    const expected = `http://${req.headers.host}`;
    const loopback = /^(127\.0\.0\.1|localhost|\[::1\])(?::[0-9]+)?$/.test(req.headers.host ?? '');
    const sameSite = [undefined, 'same-origin', 'none'].includes(req.headers['sec-fetch-site']);
    if (!loopback || !sameSite || (req.headers.origin && req.headers.origin !== expected)
      || (req.method === 'POST' && req.headers.origin !== expected)) {
      return respond(res, 403, { error: 'Open the guide from the local LogisticsNerd app.' });
    }
    const env = getEnv();
    const port = Number(env.LOGISTICS_GUIDE_OLLAMA_PORT);
    const enabled = Number.isInteger(port) && port > 0 && port <= 65535;
    if (req.method === 'GET') return respond(res, 200, { enabled });
    if (req.method !== 'POST') return respond(res, 405, { error: 'Use the chat composer.' });
    if (!enabled) return respond(res, 503, { error: 'Ministral is disabled in this local workspace.' });
    if (!/^application\/json(?:\s*;|$)/i.test(req.headers['content-type'] ?? '')) {
      return respond(res, 415, { error: 'The guide requires a JSON question.' });
    }
    if (busy) return respond(res, 429, { error: 'Ministral is still working. Try again in a moment.' });
    const disconnected = new AbortController();
    res.once('close', () => disconnected.abort());
    busy = true;
    try {
      let body;
      try { body = JSON.parse(await readBody(req, 24_576)); }
      catch { return respond(res, 400, { error: 'The chat request could not be read.' }); }
      const { page, messages, demo, forms, recordSelection, procedure, actionForm, help } = body ?? {};
      if (typeof page !== 'string' || !Object.hasOwn(workspaces, page)) {
        return respond(res, 400, { error: 'Open a LogisticsNerd workspace to use the guide.' });
      }
      const action = procedure === undefined ? null : guideAction(procedure, page);
      if (procedure !== undefined && (!action || messages !== undefined || demo !== undefined || help !== undefined)) {
        return respond(res, 400, { error: 'Review one action separately from your chat question.' });
      }
      if (!action && (!Array.isArray(messages) || messages.length < 1 || messages.length > 9
        || messages.length % 2 === 0 || messages.some((msg, i) => msg?.role !== (i % 2 ? 'assistant' : 'user')
          || typeof msg.content !== 'string' || !msg.content.trim() || msg.content.length > (i % 2 ? 2000 : 1000)))) {
        return respond(res, 400, { error: 'Send a question from a LogisticsNerd workspace.' });
      }
      const recordReply = answer => respond(res, 200, { ...clarification, answer, generationMs: null, recordBound: true });
      const corpus = guidebook ??= JSON.parse(await readFile(
        new URL('../docs/standalone/local-ai/knowledge.2.json', import.meta.url), 'utf8'));
      const { selection, error } = verifyRecordSelection(recordSelection, page);
      const readRecords = () => readGuideRecords(selection, env.LOGISTICS_API_TOKEN, disconnected.signal, requestRecords);
      const question = messages?.at(-1)?.content;
      const formsOnScreen = formSnapshot(forms);
      const explainContext = picked => (help?.focus && help.focus !== 'receiving'
        ? workspaceReply(page, question, help, corpus.articles, picked, formsOnScreen)
        : receivingReply(page, question, help, corpus.articles, picked)
          ?? workspaceReply(page, question, help, corpus.articles, picked, formsOnScreen));
      const contextualReply = !action && explainContext();
      if (contextualReply) {
        const kind = guideRecordKind(contextualReply.sources[0]?.id);
        const snapshot = selection && kind === selection.kind ? await readRecords() : null;
        return respond(res, 200, { ...contextualReply,
          ...(snapshot?.records ? { verifiedRecords: snapshot.records.facts, recordBound: true } : {}),
        });
      }
      if (error) return recordReply(error);
      const snapshot = selection ? await readRecords() : null;
      if (snapshot?.error) return recordReply(snapshot.error);
      const records = snapshot?.records;
      if (action) return respond(res, 200, reviewAction(procedure, action, selection, records, actionForm, corpus.articles));
      const view = page === '/' ? preparedContext(demo) : null;
      const persistentRequest = /\b(real|actual|persistent|own|saved)\b/i.test(question)
        && !/\b(practice|demo|sample)\b/i.test(question);
      const scope = page === '/' && persistentRequest ? 'persistent-ui' : workspaces[page].scope;
      const practice = view && scope === 'prepared-demo';
      const price = checkedMoneyEntry(formsOnScreen, question);
      const checked = practice ? checkedPracticeStep(view, question) : null;
      if (price || checked) {
        return respond(res, 200, { ...(price ?? checked), workspace: null, checked: true, generationMs: null,
          checkedLabel: price ? 'Checked price' : 'Checked practice step',
          ...(records ? { verifiedRecords: records.facts, recordBound: true } : {}),
          sources: checked ? [{ id: 'workflow.prepared-demo', title: 'Run the prepared order workflow example' }] : [],
        });
      }
      const available = practice ? corpus.articles.filter(guide =>
        guide.scope === 'orientation' || guide.id === 'workflow.prepared-demo') : corpus.articles;
      const guides = selectGuides(available, page, scope, question);
      const evidence = guides.map(({ id, title, scope, summary, prerequisites, steps, constraints, routes }) =>
        ({ id, title, scope, summary, prerequisites, steps, constraints, routes }));
      const context = {
        screen: workspaces[page].label, page, scope,
        forms: formsOnScreen, ...(practice ? { practice: view } : {}), guides: evidence,
        ...(records ? { verifiedSelection: records } : {}),
      };
      const response = await requestModel(`http://127.0.0.1:${port}/api/chat`, {
        method: 'POST', redirect: 'error',
        headers: { 'Content-Type': 'application/json' },
        signal: AbortSignal.any([disconnected.signal, AbortSignal.timeout(120_000)]),
        body: JSON.stringify({
          model, stream: false, think: false, keep_alive: '5m', format: guideFormat(guides, scope, formsOnScreen),
          options: { temperature: 0, seed: 41, num_ctx: 8192, num_predict: 520 },
          messages: [{ role: 'system', content: `${instruction}\nLogisticsNerd context: ${JSON.stringify(context)}` }, ...messages],
        }),
      });
      if (!response.ok) throw new Error('Model unavailable');
      const reply = await response.json();
      if (reply.model !== model) throw new Error('Unexpected local model');
      let result;
      if (reply.done_reason === 'stop') {
        try { result = JSON.parse(reply.message.content); }
        catch { /* The model could not select evidence. */ }
      }
      if (records && !sameGuideRecords(records, (await readRecords()).records)) return recordReply(staleRecords);
      const rendered = result ? groundModelReply(result, guides, formsOnScreen, page, scope, records) : clarification;
      const contextual = explainContext(rendered.sources[0]?.id);
      const matchingRecords = records && (!contextual || guideRecordKind(contextual.sources[0]?.id) === records.kind);
      respond(res, 200, { ...(contextual ?? rendered),
        ...(matchingRecords ? { verifiedRecords: records.facts, recordBound: true } : {}),
        generationMs: Math.round(Number(reply.total_duration) / 1e6) || null });
    } catch {
      respond(res, 503, { error: 'Ministral could not finish this reply. Check the local runtime and try again.' });
    } finally {
      busy = false;
    }
  };
}
