import actionCatalog from './domain/local-guide-actions.json';
import type { GuideDepth, ReceiptHelp } from './domain/receiving-guide';
import type { WorkspaceHelp } from './domain/workspace-guide';

type HelpSnapshot = ReceiptHelp | WorkspaceHelp;
export type HelpWorkflow = HelpSnapshot['workflow'];

export interface GuideReply {
  answer: string;
  steps: string[];
  sources: { id: string; title: string }[];
  workspace: { href: string; label: string } | null;
  checked: boolean;
  checkedLabel?: string;
  calculation?: boolean;
  generationMs: number | null;
  recordBound?: boolean;
  parcelContext?: string;
  expired?: boolean;
  verifiedRecords?: Record<string, string | number>;
  actionReview?: { ticket: string; label: string };
  helpWorkflow?: HelpWorkflow;
}

export interface GuideTurn { page: string; question: string; reply: GuideReply | null; }
export type RecordContext = 'allocation' | 'approval' | 'receipt' | 'saved' | 'shipping';
export interface RecordSelection {
  kind: RecordContext;
  receipt_id?: number;
  purchase_line_id?: number;
  purchase_order_id?: number;
  demand_line_id?: number;
  order_ref?: string;
  shipment_id?: number;
}
export interface RecordControls {
  choices: { kind: RecordContext; label: string }[];
  selection: (kind: RecordContext) => RecordSelection;
}
export interface FormHelpControl {
  workflow: HelpWorkflow;
  formIds?: readonly string[];
  label: string;
  prompt: string;
  snapshot: () => HelpSnapshot | undefined;
}
export interface FormHelpRequest {
  focus?: HelpWorkflow;
  active?: HelpWorkflow;
  activeForm?: string;
  unavailable?: boolean;
  depth: GuideDepth;
  forms: HelpSnapshot[];
  invalidField?: FormFieldIssue;
}
export interface FormFieldIssue {
  workflow: HelpWorkflow;
  form: string;
  field: string;
  problem: 'required' | 'outside-range' | 'format';
}
export const browserOnly = Boolean(document.querySelector('script[src="/hosting-session.js"]'));
const endpoint = '/internal/local-guide';
let memoryScope: string | undefined;
export let parcelDemo = false;
export let experimentalPlanner = false;
const historyKey = () => 'logisticsnerd.local-guide.v4' + (memoryScope ? '.' + memoryScope : '');
const orderKey = (page: string) => 'logisticsnerd.orders.v1.' + memoryScope + page;
export const persistentGuide = () => Boolean(memoryScope);

export function clearOrderMemory() {
  if (!memoryScope) return;
  for (const page of ['/business.html', '/purchasing.html', '/shipments.html']) {
    localStorage.removeItem(orderKey(page));
  }
}
const detailKey = 'logisticsnerd.local-guide.detail';
export const currentPage = () => ['/', '/index.html'].includes(location.pathname) ? '/business.html' : location.pathname;
export type GuideActionId = keyof typeof actionCatalog;
export function currentGuideActions() {
  return (Object.keys(actionCatalog) as GuideActionId[]).filter(id => actionCatalog[id].page === currentPage())
    .map(id => ({ id, ...actionCatalog[id], kind: actionCatalog[id].kind as RecordContext }));
}

export async function guideEnabled(signal: AbortSignal) {
  if (browserOnly) return true;
  for (let attempt = 0; attempt < 2 && !signal.aborted; attempt++) {
    try {
      const response = await fetch(endpoint, {
        signal: AbortSignal.any([signal, AbortSignal.timeout(3000)]),
        mode: 'same-origin', redirect: 'error', cache: 'no-store',
      });
      if (response.status < 500) {
        if (!response.ok) return false;
        const info = await response.json();
        if (signal.aborted) return false;
        parcelDemo = info.parcelDemo === true;
        experimentalPlanner = parcelDemo && info.experimentalPlanner === true;
        memoryScope = undefined;
        if (typeof info.memoryScope === 'string') {
          try {
            localStorage.getItem('logisticsnerd.orders.v1');
            memoryScope = info.memoryScope;
          } catch { /* Use the existing in-tab history if storage is blocked. */ }
        }
        return info.enabled === true;
      }
    } catch { /* Retry a transient network failure once. */ }
    if (!attempt && !signal.aborted) await new Promise(resolve => setTimeout(resolve, 250));
  }
  return false;
}

export const historyLimit = 40;

// Keep ordinary walkthroughs across navigation. Never persist a verification ticket,
// selected record data, or a receipt outcome that is valid only in the current view.
export function pastTurn(turn: GuideTurn): GuideTurn {
  if (!turn.reply?.recordBound && !turn.reply?.actionReview && !turn.reply?.verifiedRecords) return turn;
  const label = turn.reply?.actionReview?.label ?? (turn.reply?.checkedLabel === 'Confirmed action' ? turn.question : 'Selection');
  return { page: turn.page, question: 'Check my selection', reply: {
    answer: label + ' check expired. Select the records again for a fresh check.',
    checked: false, expired: true, sources: [], steps: [], workspace: null, generationMs: null,
  } };
}

export function guideHistory(): GuideTurn[] {
  try {
    const value = JSON.parse(sessionStorage.getItem(historyKey()) || '[]');
    if (!Array.isArray(value)) return [];
    return value.slice(-historyLimit).filter(turn => typeof turn?.question === 'string'
      && typeof turn.page === 'string' && typeof turn.reply?.answer === 'string'
      && Array.isArray(turn.reply.steps) && turn.reply.steps.every((step: unknown) => typeof step === 'string')
      && Array.isArray(turn.reply.sources) && turn.reply.sources.every((source: GuideReply['sources'][number]) =>
        typeof source?.title === 'string')).map(pastTurn);
  } catch { return []; }
}

export function keepGuideHistory(turns: GuideTurn[]) {
  try {
    if (turns.length) sessionStorage.setItem(historyKey(), JSON.stringify(turns.slice(-historyLimit).map(pastTurn)));
    else sessionStorage.removeItem(historyKey());
  } catch { /* Chat still works without browser storage. */ }
}

export function guideDetail(): GuideDepth {
  try { if (sessionStorage.getItem(detailKey) === 'concise') return 'concise'; } catch { /* Optional. */ }
  return 'guided';
}

export function keepGuideDetail(depth: string) {
  try { sessionStorage.setItem(detailKey, depth === 'concise' ? 'concise' : 'guided'); } catch { /* Optional. */ }
}

function fieldLabel(label: HTMLLabelElement) {
  return [...label.childNodes].filter(node => node.nodeType === Node.TEXT_NODE)
    .map(node => node.textContent ?? '').join('').trim().replace(/\s*\*$/, '').slice(0, 70);
}

export function formFieldIssue(field: EventTarget | null, controls: FormHelpControl[]): FormFieldIssue | undefined {
  if (!(field instanceof HTMLInputElement || field instanceof HTMLSelectElement || field instanceof HTMLTextAreaElement)) return;
  const form = field.form?.id;
  const workflow = controls.find(control => form && control.formIds?.includes(form))?.workflow;
  const label = field.labels?.item(0);
  if (!form || !workflow || !label) return;
  const { valueMissing, rangeOverflow, rangeUnderflow } = field.validity;
  const problem = valueMissing ? 'required' : rangeOverflow || rangeUnderflow ? 'outside-range' : 'format';
  return { workflow, form, field: fieldLabel(label), problem };
}

function visibleForms() {
  const forms = document.querySelectorAll<HTMLFormElement>('main.business-page form, main.purchasing-page form, main.shipping-page form');
  return [...forms].filter(form => form.id && !form.closest('details:not([open])') && form.getClientRects().length).slice(0, 8).map(form => ({
    id: form.id,
    submit: form.querySelector('button[type=submit], button:not([type])')?.textContent?.trim().slice(0, 70) ?? '',
    fields: [...form.querySelectorAll('label')].filter(label => label.getClientRects().length).slice(0, 16)
      .map(label => {
        const control = label.querySelector<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>('input,select,textarea');
        const name = fieldLabel(label);
        return {
          name, required: control?.required === true,
          format: control?.dataset.guideFormat,
          unavailable: control instanceof HTMLSelectElement && control.required
            && ![...control.options].some(option => option.value && !option.matches(':disabled')),
        };
      }).filter(field => field.name),
  })).filter(form => form.submit && form.fields.length);
}

export async function askGuide(turns: GuideTurn[], question: string, signal: AbortSignal,
  recordSelection?: RecordSelection, help?: FormHelpRequest): Promise<GuideReply> {
  const eligible = turns.filter(turn => turn.page === currentPage() && turn.reply && !turn.reply.recordBound
    && !turn.reply.calculation && !turn.reply.expired && !turn.reply.actionReview && !turn.reply.verifiedRecords).slice(-historyLimit);
  const messages = eligible.slice(-5).flatMap(turn => [
    { role: 'user', content: turn.question },
    { role: 'assistant', content: [turn.reply!.answer, ...turn.reply!.steps].join('\n').slice(0, 480) },
  ]);
  messages.push({ role: 'user', content: question });
  if (browserOnly) {
    const { browserAnswer } = await import('./browser-guide.mjs');
    return browserAnswer(currentPage(), messages, help, visibleForms());
  }
  if (memoryScope) {
    const page = currentPage();
    const key = orderKey(page);
    const orderSnapshot = localStorage.getItem(key);
    const { orderSnapshot: next, ...reply } = await requestGuide({
      page, messages, forms: visibleForms(), recordSelection, help, memoryScope, orderSnapshot,
      parcelContext: parcelDemo && turns.at(-1)?.page === page ? turns.at(-1)?.reply?.parcelContext : undefined,
    }, signal);
    if (next && !signal.aborted && !recordSelection && !reply.recordBound) {
      if (localStorage.getItem(key) !== orderSnapshot) {
        throw new Error('Order memory changed in another tab. Check the balance before continuing.');
      }
      try { localStorage.setItem(key, next); }
      catch { throw new Error('Could not save order memory. Check browser storage before continuing.'); }
    }
    return reply;
  }
  // Keep the model history short. Only the local reducer needs older user statements.
  const earlierQuestions = eligible.slice(0, -5).map(turn => turn.question);
  const encoder = new TextEncoder();
  while (encoder.encode(JSON.stringify(earlierQuestions)).length > 16_384) earlierQuestions.shift();
  return requestGuide({ page: currentPage(), messages, earlierQuestions, forms: visibleForms(), recordSelection, help }, signal);
}

export function reviewGuideAction(action: GuideActionId, recordSelection: RecordSelection, signal: AbortSignal, ticket?: string) {
  const definition = actionCatalog[action];
  const form = document.getElementById(definition.form);
  let actionForm;
  if (form instanceof HTMLFormElement && form.getClientRects().length) {
    const submit = form.querySelector('button[type=submit], button:not([type])');
    const controls = [...form.elements].filter(control =>
      control instanceof HTMLInputElement || control instanceof HTMLSelectElement || control instanceof HTMLTextAreaElement);
    const valid = (control: typeof controls[number]) => !control.matches(':disabled') && control.validity.valid
      && (control.value.trim().length > 0 || (!control.required && control.value === ''));
    const fields = Object.fromEntries(definition.fields.map(name => {
      const control = controls.find(field => field.name === name);
      return [name, Boolean(control && valid(control) && control.value.trim())];
    }));
    const quantity = action === 'purchasing.allocate'
      ? Number(controls.find(control => control.name === 'quantity')?.value)
      : undefined;
    actionForm = {
      id: form.id, fields, quantity,
      ready: Boolean(submit && !submit.matches(':disabled'))
        && controls.every(control => control.matches(':disabled') ? !control.required : valid(control)),
    };
  }
  return requestGuide({
    page: currentPage(), procedure: { action, ticket }, actionForm,
    recordSelection: action === 'shipping.create-draft' ? { kind: 'shipping', order_ref: recordSelection.order_ref } : recordSelection,
  }, signal);
}

async function requestGuide(body: object, signal: AbortSignal): Promise<GuideReply & { orderSnapshot?: string }> {
  const response = await fetch(endpoint, {
    method: 'POST', mode: 'same-origin', redirect: 'error', cache: 'no-store',
    signal: AbortSignal.any([signal, AbortSignal.timeout(45000)]),
    headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  });
  const result = await response.json().catch(() => null);
  if (!response.ok || typeof result?.answer !== 'string') {
    throw new Error(typeof result?.error === 'string' ? result.error : 'The local guide is unavailable. Please try again.');
  }
  return result;
}
