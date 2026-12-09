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
  generationMs: number | null;
  recordBound?: boolean;
  verifiedRecords?: Record<string, string | number>;
  actionReview?: { ticket: string; label: string };
  helpWorkflow?: HelpWorkflow;
}

export interface GuideTurn { question: string; reply: GuideReply | null; }
export type RecordContext = 'allocation' | 'approval' | 'receipt' | 'shipping';
export interface RecordSelection {
  kind: RecordContext;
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
export interface PreparedDemoView {
  order: 'none' | 'open' | 'ready' | 'fulfilled';
  ordered: number;
  reserved: number;
  remaining: number;
  actions: string[];
}
const endpoint = '/internal/local-guide';
const key = 'logisticsnerd.local-guide.v3';
const detailKey = 'logisticsnerd.local-guide.detail';
const currentPage = () => location.pathname === '/index.html' ? '/' : location.pathname;
export type GuideActionId = keyof typeof actionCatalog;
export function currentGuideActions() {
  return (Object.keys(actionCatalog) as GuideActionId[]).filter(id => actionCatalog[id].page === currentPage())
    .map(id => ({ id, ...actionCatalog[id], kind: actionCatalog[id].kind as RecordContext }));
}

export async function guideEnabled(signal: AbortSignal) {
  const response = await fetch(endpoint, { signal, mode: 'same-origin', redirect: 'error', cache: 'no-store' });
  return response.ok && (await response.json()).enabled === true;
}

export function guideHistory(): GuideTurn[] {
  try {
    const value = JSON.parse(sessionStorage.getItem(key) || '[]');
    return Array.isArray(value) ? value.slice(-8) : [];
  } catch { return []; }
}

export function keepGuideHistory(turns: GuideTurn[]) {
  try {
    const general = turns.filter(turn => !turn.reply?.recordBound);
    if (general.length) sessionStorage.setItem(key, JSON.stringify(general.slice(-8)));
    else sessionStorage.removeItem(key);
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

export function formFieldIssue(event: Event, controls: FormHelpControl[]): FormFieldIssue | undefined {
  const field = event.target;
  if (!(field instanceof HTMLInputElement || field instanceof HTMLSelectElement || field instanceof HTMLTextAreaElement)) return;
  const form = field.form?.id;
  const workflow = controls.find(control => form && control.formIds?.includes(form))?.workflow;
  const label = field.labels?.item(0);
  if (!form || !workflow || workflow === 'receiving' || !label) return;
  const { valueMissing, rangeOverflow, rangeUnderflow } = field.validity;
  const problem = valueMissing ? 'required' : rangeOverflow || rangeUnderflow ? 'outside-range' : 'format';
  return { workflow, form, field: fieldLabel(label), problem };
}

function visibleForms() {
  const forms = document.querySelectorAll<HTMLFormElement>('main.business-page form, main.purchasing-page form, main.shipping-page form');
  return [...forms].filter(form => form.id && form.getClientRects().length).slice(0, 8).map(form => ({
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
  demo?: PreparedDemoView, recordSelection?: RecordSelection, help?: FormHelpRequest): Promise<GuideReply> {
  const messages = turns.filter(turn => turn.reply && !turn.reply.recordBound).slice(-4).flatMap(turn => [
    { role: 'user', content: turn.question },
    { role: 'assistant', content: [turn.reply!.answer, ...turn.reply!.steps].join('\n').slice(0, 2000) },
  ]);
  messages.push({ role: 'user', content: question });
  return requestGuide({ page: currentPage(), messages, demo, forms: visibleForms(), recordSelection, help }, signal);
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

async function requestGuide(body: object, signal: AbortSignal): Promise<GuideReply> {
  const response = await fetch(endpoint, {
    method: 'POST', mode: 'same-origin', redirect: 'error', cache: 'no-store', signal,
    headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  });
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || 'Ministral is unavailable.');
  return result;
}
