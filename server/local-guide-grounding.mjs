import { parseMoney } from '../src/domain/validate.ts';
import actions from '../src/domain/local-guide-actions.json' with { type: 'json' };
import { recordRequirements } from './local-guide-records.mjs';

export const workspaces = {
  '/': { label: 'Order workflow', scope: 'prepared-demo' },
  '/business.html': { label: 'Business setup & records', scope: 'persistent-ui' },
  '/purchasing.html': { label: 'Purchasing', scope: 'persistent-ui' },
  '/shipments.html': { label: 'Shipping', scope: 'persistent-ui' },
  '/supplier-comparison.html': { label: 'Supplier comparison', scope: 'comparison-demo' },
  '/shipping-lab.html': { label: 'Shipping Lab', scope: 'provider-experiment' },
};

const tokens = text => text.toLowerCase().match(/[a-z]{3,}/g) ?? [];
export function selectGuides(articles, page, scope, question) {
  const terms = new Set(tokens(question));
  return articles.filter(guide => guide.scope === scope || guide.scope === 'orientation').map(guide => ({
    guide, score: (guide.routes.includes(page) ? 4 : 0)
      + tokens([guide.id, guide.title, ...guide.aliases].join(' ')).filter(word => terms.has(word)).length
      + guide.aliases.filter(alias => question.toLowerCase().includes(alias)).length * 4
      + (guide.id === 'workspace.choose-surface' ? 20 : 0),
  })).sort((a, b) => b.score - a.score).slice(0, 10).map(({ guide }) => guide);
}

export function formSnapshot(forms) {
  if (!Array.isArray(forms)) return [];
  return forms.slice(0, 8).filter(form => typeof form?.id === 'string' && /^[a-z][a-z0-9-]{0,63}$/.test(form.id)
    && typeof form.submit === 'string' && form.submit.trim() && Array.isArray(form.fields)).map(form => ({
    id: form.id, submit: form.submit.trim().slice(0, 70),
    fields: form.fields.filter(field => typeof field?.name === 'string' && field.name.trim()
      && typeof field.required === 'boolean').slice(0, 16).map(field => ({
      name: field.name.trim().slice(0, 70), required: field.required,
      ...(field.format === 'minor-money' ? { format: field.format } : {}),
      ...(field.required && field.unavailable === true ? { unavailable: true } : {}),
    })),
  })).filter(form => form.fields.length);
}

const wholeDollars = { a: '1', one: '1', two: '2', three: '3', four: '4', five: '5',
  six: '6', seven: '7', eight: '8', nine: '9', ten: '10' };
const usdAmount = /(?:\bUSD\s*|\$\s*)(\d+(?:\.\d{1,2})?)(?![\d,]|\.\d)|(\b\d+(?:\.\d{1,2})?|\b(?:a|one|two|three|four|five|six|seven|eight|nine|ten))\s+dollars?\b/gi;

export function checkedMoneyEntry(forms, question) {
  if (!/\b(price|cost|minor units?|per (?:item|unit)|each)\b/i.test(question)) return null;
  if (/\b(discount|tax|total|markup|shipping fee)\b/i.test(question)) return null;
  const fields = [...new Set(forms.flatMap(form => form.fields)
    .filter(field => field.format === 'minor-money').map(field => field.name))];
  if (!fields.length) return null;
  const amounts = new Set();
  for (const match of question.matchAll(usdAmount)) {
    if (/[-\d.,]/.test(question[match.index - 1] ?? '')) continue;
    const amount = (match[1] ?? match[2]).toLowerCase();
    try { amounts.add(parseMoney(wholeDollars[amount] ?? amount)); }
    catch { return null; }
  }
  if (!amounts.size) return null;
  const normalized = question.toLowerCase();
  const named = fields.filter(name => normalized.includes(name.toLowerCase().split(/\s+\(|\s+in minor units/i)[0]));
  const candidates = named.length ? named : fields;
  if (amounts.size > 1 || candidates.length > 1) {
    return { answer: amounts.size > 1 ? 'Which USD amount should I convert?' : `Which field should use this amount: ${candidates.join(' or ')}?`, steps: [] };
  }
  const [cents] = amounts;
  const formatted = `${Math.floor(cents / 100)}.${String(cents % 100).padStart(2, '0')}`;
  return {
    answer: `USD ${formatted} equals ${cents} cents. Check that the record uses USD.`,
    steps: [`Enter **${cents}** in **${candidates[0]}**.`],
  };
}

export function guideFormat(guides, scope, forms) {
  return {
    type: 'object', required: ['mode', 'guideId', 'workspace', 'form'], additionalProperties: false,
    properties: {
      mode: { type: 'string', enum: ['guide', 'explain', 'clarify'] },
      guideId: { type: 'string', enum: ['', ...guides.map(guide => guide.id)] },
      workspace: { type: 'string', enum: ['', ...Object.keys(workspaces).filter(path => workspaces[path].scope === scope)] },
      form: { type: 'string', enum: ['', ...forms.map(form => form.id)] },
    },
  };
}

export const clarification = {
  answer: 'I couldn’t find verified LogisticsNerd guidance for that. Which screen or task are you working on?',
  steps: [], sources: [], workspace: null, checked: false,
};

// Only reviewed, non-submitting procedures can expose their full article steps in chat.
const readOnlyGuides = new Set([
  'purchasing.read-demand', 'purchasing.verify-customer-line', 'purchasing.progress',
  'receiving.reservation-splits', 'stock.by-location', 'shipping.plan-quantity',
]);
const preparation = {
  'purchasing.allocate': 'In **Allocate to a customer**, choose the intended **Draft purchase line** and **Customer line**. Enter the quantity and any required cost share.',
  'purchasing.approve': 'This is a partial check. An authorized approver must verify the live quote terms and expiry, dates, remaining shortage, usable stock, full allocation and budget before approving.',
  'receiving.record-delivery': 'Verify the exact physical delivery reference and approved purchase line. Match each received portion to its item, stock location and quantity, and verify each reservation split against the outstanding allocation. A line balance does not identify a posted delivery.',
  'receiving.retry': 'Keep the original receipt reference and identical inputs. An acknowledged command with a failed refresh leaves a stale view. If the result is uncertain, have an authorized operator reconcile the exact receipt. A new request key does not guarantee replay.',
  'shipping.create-draft': 'In **Choose a customer order**, select the intended order. In **Prepare a shipment**, enter a unique shipment number.',
  'shipping.dispatch': 'Verify the intended draft and its saved lines. Enter the carrier, dispatch date and an existing tracking or label reference once the goods are ready.',
  'shipping.refresh-retry': 'Keep the exact inputs and original reference. Refresh Shipping and verify the existing order and shipment. If the result remains unclear, reconcile the record before any new command.',
};

function persistentReply(guide, mode, forms, page, records, base) {
  const action = actions[guide.id];
  const requiredForm = action?.form ?? (guide.id === 'purchasing.quote' ? 'quote' : null);
  const form = forms.find(candidate => candidate.id === requiredForm);
  const blocked = form?.fields.filter(field => field.unavailable).map(field => field.name) ?? [];
  if (blocked.length) return { ...base, checked: false,
    answer: `No options are available for ${blocked.join(' and ')}. Resolve this prerequisite before continuing.` };
  if (mode === 'guide' && readOnlyGuides.has(guide.id)) return { ...base, steps: guide.steps };
  if (mode === 'explain' && !['purchasing.approve', 'receiving.retry', 'shipping.refresh-retry'].includes(guide.id)) return base;
  const recordBlocker = records ? recordRequirements(guide.id, records) : undefined;
  const review = action && page === action.page
    ? 'For submission steps, use **Review a form action** to choose your intended action and confirm the exact records.'
    : '';
  const details = preparation[guide.id] ?? guide.prerequisites.join('\n');
  return { ...base, checked: !recordBlocker, answer: [base.answer, recordBlocker, details, review].filter(Boolean).join('\n\n') };
}

export function groundModelReply(result, guides, forms, page, scope, records) {
  if (!result || typeof result !== 'object' || Object.keys(result).length !== 4
    || !['mode', 'guideId', 'workspace', 'form'].every(key => typeof result[key] === 'string')) return clarification;
  const guide = guides.find(item => item.id === result.guideId);
  if (!guide) return clarification;
  const sources = [{ id: guide.id, title: guide.title }];
  const summary = { answer: guide.summary, steps: [], sources, workspace: null, checked: true, checkedLabel: 'App guide' };
  if (result.mode === 'explain') {
    if (result.workspace || result.form) return clarification;
    return guide.scope === 'persistent-ui' ? persistentReply(guide, result.mode, forms, page, records, summary) : summary;
  }
  if (result.mode !== 'guide' || guide.scope !== scope || !guide.steps.length) return clarification;
  const eligible = guide.routes.filter(path => workspaces[path]?.scope === scope);
  const path = result.workspace || (eligible.includes(page) ? page : eligible.length === 1 ? eligible[0] : '');
  if (!eligible.includes(path)) return clarification;
  if (scope === 'persistent-ui') return persistentReply(guide, result.mode, forms, page, records, {
    ...summary, workspace: path === page ? null : { href: path, label: workspaces[path].label },
  });
  const form = forms.find(candidate => candidate.id === result.form);
  if (result.form && (!form || path !== page)) return clarification;
  const blocked = form?.fields.filter(field => field.unavailable).map(field => field.name) ?? [];
  if (blocked.length) return { ...clarification,
    answer: `No options are available for ${blocked.join(' and ')}. Add or select the prerequisite record before continuing.`,
    sources,
  };
  return {
    answer: guide.prerequisites.length
      ? `Check these prerequisites before following the steps.\n\n${guide.prerequisites.join('\n')}`
      : guide.summary,
    steps: guide.steps,
    sources, workspace: path === page ? null : { href: path, label: workspaces[path].label },
    checked: true, checkedLabel: 'App guide',
  };
}
