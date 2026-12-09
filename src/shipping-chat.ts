import './shipping-chat.css';
import { escapeHtml } from './escape-html';
import { brandMark, icon } from './icons';
import { askGuide, currentGuideActions, formFieldIssue, guideDetail, guideEnabled, guideHistory, keepGuideDetail, keepGuideHistory, reviewGuideAction,
  type FormFieldIssue, type FormHelpControl, type FormHelpRequest, type GuideTurn, type PreparedDemoView, type RecordControls } from './local-guide-chat';
import { confirmSplit, prepareSplit, readShippingSnapshot, splitGuides, splitInstructions,
  type Reservation, type ShippingSnapshot, type SplitReview } from './shipping-guidance';

const escape = escapeHtml;
const reservationLabel = (row: Reservation) => `#${row.id} · ${row.item} · ${row.location}`;
const portionLabel = (row: Reservation, quantity: number) =>
  `${quantity} units from ${reservationLabel(row)} · ${row.available} available · ${row.on_drafts} on drafts`;

function appendText(element: HTMLElement, value: string) {
  for (const part of value.split(/(\*\*[^*\n]+\*\*|`[^`\n]+`)/)) {
    const bold = part.startsWith('**') && part.endsWith('**');
    const code = part.startsWith('`') && part.endsWith('`');
    if (!bold && !code) element.append(part);
    else {
      const inline = document.createElement(bold ? 'strong' : 'code');
      inline.textContent = part.slice(bold ? 2 : 1, bold ? -2 : -1);
      element.append(inline);
    }
  }
}

export function mountShippingChat(host: HTMLElement, getOrderRef?: () => string, demoView?: () => PreparedDemoView | undefined,
  records?: RecordControls, helpControls: FormHelpControl[] = []) {
  // The hosted app keeps its normal workspace. The on-device chat has a
  // separate read route whose database destination is also checked server-side.
  if (!['127.0.0.1', 'localhost', '[::1]'].includes(location.hostname)) return () => {};
  const actions = records ? currentGuideActions() : [];
  if (!getOrderRef) host.hidden = true;
  host.innerHTML = `
    <button class="shipping-chat-launch" type="button" aria-controls="shipping-chat-panel" aria-expanded="false" aria-haspopup="dialog">
      ${icon('spark')} Ask LogisticsNerd
    </button>
    <section class="shipping-chat-panel" id="shipping-chat-panel" role="dialog" aria-labelledby="shipping-chat-title" aria-describedby="shipping-chat-status" hidden>
      <header class="shipping-chat-header">
        <span class="shipping-chat-mark">${brandMark}</span>
        <div>
          <h2 id="shipping-chat-title" tabindex="-1">Ask LogisticsNerd</h2>
          <p id="shipping-chat-status">Shipping guide</p>
        </div>
        <button class="shipping-chat-icon" type="button" data-clear aria-label="Clear conversation" title="Clear conversation" hidden>${icon('reset')}</button>
        <button class="shipping-chat-close" type="button" aria-label="Close chat">${icon('x')}</button>
      </header>
      <div class="shipping-chat-history" aria-label="Conversation and workflow" tabindex="0">
        <div class="shipping-chat-start">
          <h3>How can I help?</h3>
          <p data-welcome-copy>Plan two shipments from one customer order.</p>
          <div class="shipping-chat-start-actions">
            <button type="button" data-prompt="I’m new to LogisticsNerd. Walk me through my first order." hidden>${icon('box')}<span>Walk me through my first order</span>${icon('arrow')}</button>
            ${demoView ? `<button type="button" data-prompt="I want to use my own records. Where should I start?" hidden>${icon('box')}<span>Guide me through my own order</span>${icon('arrow')}</button>` : ''}
            <button type="button" data-prompt="What can I do on this screen?" hidden>${icon('info')}<span>Explain this screen</span>${icon('arrow')}</button>
            ${getOrderRef ? `<button type="button" data-split>${icon('list')}<span>Plan a split shipment</span>${icon('arrow')}</button>` : ''}
          </div>
        </div>
        <div class="shipping-chat-messages" role="log" aria-label="Conversation"></div>
        <div class="shipping-chat-workflow"></div>
      </div>
      <div class="shipping-chat-controls">
        <button class="shipping-chat-tool" type="button" data-return hidden>${icon('back')} Back to chat</button>
        ${getOrderRef ? '<button class="shipping-chat-tool" type="button" data-split-shortcut hidden>Plan a split shipment</button>' : ''}
        ${records ? `<label class="shipping-chat-context" hidden>Record context
          <select><option value="">General help</option>
            ${records.choices.map(choice => `<option value="${choice.kind}">${escape(choice.label)}</option>`).join('')}
          </select>
        </label>` : ''}
        ${actions.length ? `<details class="shipping-chat-action" hidden>
          <summary>Review a form action</summary>
          <label class="shipping-chat-context">Action
            <select>${actions.map(action => `<option value="${action.id}">${escape(action.label)}</option>`).join('')}</select>
          </label>
          <button class="shipping-chat-tool" type="button" data-review-action>Check selected records and form</button>
        </details>` : ''}
        ${helpControls.length ? `<div class="shipping-chat-context shipping-chat-form-help" hidden>
          <div>${helpControls.map(help => `<button class="shipping-chat-tool" type="button" data-form-help="${help.workflow}">${escape(help.label)}</button>`).join('')}</div>
          <select aria-label="Guide detail"><option value="guided">Guided</option><option value="concise">Concise</option></select>
        </div>` : ''}
        <form class="shipping-chat-form" hidden>
          <textarea id="shipping-chat-question" aria-label="Your question" placeholder="Ask a question…" rows="1" maxlength="1000"></textarea>
          <button class="shipping-chat-send shipping-chat-submit" type="submit" aria-label="Send" title="Send" disabled>${icon('arrow')}</button>
        </form>
        <p class="shipping-chat-note" hidden>Ministral preview · Read-only · Runs on this device</p>
      </div>
    </section>`;

  const launcher = host.querySelector<HTMLButtonElement>('.shipping-chat-launch')!;
  const panel = host.querySelector<HTMLElement>('.shipping-chat-panel')!;
  const title = host.querySelector<HTMLElement>('#shipping-chat-title')!;
  const close = host.querySelector<HTMLButtonElement>('.shipping-chat-close')!;
  const history = host.querySelector<HTMLElement>('.shipping-chat-history')!;
  const welcome = host.querySelector<HTMLElement>('.shipping-chat-start')!;
  const messages = host.querySelector<HTMLElement>('.shipping-chat-messages')!;
  const workflow = host.querySelector<HTMLElement>('.shipping-chat-workflow')!;
  const form = host.querySelector<HTMLFormElement>('.shipping-chat-form')!;
  const question = host.querySelector<HTMLTextAreaElement>('#shipping-chat-question')!;
  const send = host.querySelector<HTMLButtonElement>('.shipping-chat-send')!;
  const clear = host.querySelector<HTMLButtonElement>('[data-clear]')!;
  const splitShortcut = host.querySelector<HTMLButtonElement>('[data-split-shortcut]');
  const backToChat = host.querySelector<HTMLButtonElement>('[data-return]')!;
  const recordContext = host.querySelector<HTMLSelectElement>('.shipping-chat-context select');
  const actionPanel = host.querySelector<HTMLDetailsElement>('.shipping-chat-action');
  const actionSelect = actionPanel?.querySelector('select');
  const reviewButton = actionPanel?.querySelector<HTMLButtonElement>('[data-review-action]');
  const formHelp = host.querySelector<HTMLElement>('.shipping-chat-form-help');
  const detail = formHelp?.querySelector('select');
  const selection = () => {
    const choice = records?.choices.find(item => item.kind === recordContext?.value);
    return choice ? records?.selection(choice.kind) : undefined;
  };
  const guideState = new AbortController();
  let turns: GuideTurn[] = [];
  let read: AbortController | undefined;
  let generation: AbortController | undefined;
  let verifyingRecords = false;
  let activeHelp: FormHelpRequest['active'];
  let invalidField: FormFieldIssue | undefined;

  function invalidateRecords() {
    const wasVerifying = verifyingRecords;
    if (wasVerifying) {
      generation?.abort();
      generation = undefined;
      verifyingRecords = false;
      send.disabled = !question.value.trim();
    }
    const general = turns.filter(turn => !turn.reply?.recordBound);
    if (general.length !== turns.length || wasVerifying) {
      turns = general;
      renderTurns();
    }
  }

  function updateView() {
    welcome.hidden = workflow.hasChildNodes() || messages.hasChildNodes();
    if (splitShortcut) splitShortcut.hidden = !welcome.hidden || workflow.hasChildNodes();
    backToChat.hidden = !workflow.hasChildNodes();
    if (!form.hidden) clear.hidden = !welcome.hidden;
  }

  function clearWorkflow() {
    read?.abort();
    read = undefined;
    workflow.replaceChildren();
    updateView();
  }

  function addMessage(author: 'assistant' | 'user', content: string) {
    const message = document.createElement('div');
    message.className = `shipping-chat-message ${author}`;
    const name = document.createElement('span');
    name.textContent = author === 'user' ? 'You' : 'Ministral';
    const body = document.createElement('p');
    if (author === 'assistant') appendText(body, content);
    else body.textContent = content;
    message.append(name, body);
    messages.append(message);
    updateView();
    return message;
  }

  function renderTurns() {
    messages.replaceChildren();
    for (const { question: input, reply } of turns) {
      addMessage('user', input);
      if (!reply) continue;
      const message = addMessage('assistant', reply.answer);
      if (reply.checked) message.querySelector('span')!.textContent = reply.checkedLabel ?? 'Checked practice step';
      if (reply.verifiedRecords) {
        const block = document.createElement('details');
        block.open = true;
        const title = document.createElement('summary');
        title.textContent = 'Verified selection in this workspace';
        const values = document.createElement('dl');
        for (const [label, value] of Object.entries(reply.verifiedRecords)) {
          const name = document.createElement('dt');
          name.textContent = label;
          const fact = document.createElement('dd');
          fact.textContent = String(value);
          values.append(name, fact);
        }
        block.append(title, values);
        message.append(block);
      }
      if (reply.actionReview) {
        const { ticket, label } = reply.actionReview;
        const confirm = document.createElement('button');
        confirm.className = 'shipping-chat-tool shipping-chat-confirm';
        confirm.type = 'button';
        confirm.textContent = `Confirm ${label.toLowerCase()} and show steps`;
        confirm.addEventListener('click', () => { void checkAction(ticket); });
        message.append(confirm);
      }
      if (reply.steps.length) {
        const steps = document.createElement('ol');
        for (const step of reply.steps) {
          const item = document.createElement('li');
          appendText(item, step.replace(/^\s*\d+\.\s+/, ''));
          steps.append(item);
        }
        message.append(steps);
      }
      if (reply.workspace && /^\/(?:business\.html|purchasing\.html|shipments\.html|supplier-comparison\.html|shipping-lab\.html)?$/.test(reply.workspace.href)) {
        const link = document.createElement('a');
        link.className = 'shipping-chat-workspace';
        link.href = reply.workspace.href;
        link.textContent = `Open ${reply.workspace.label}`;
        message.append(link);
      }
      if (reply.sources.length) {
        const sources = document.createElement('details');
        const summary = document.createElement('summary');
        summary.textContent = 'Guides used';
        const list = document.createElement('p');
        list.textContent = reply.sources.map(source => source.title).join(' · ');
        sources.append(summary, list);
        message.append(sources);
      }
    }
    updateView();
  }

  function show(open: boolean) {
    launcher.setAttribute('aria-expanded', String(open));
    launcher.hidden = open;
    panel.hidden = !open;
    (open ? title : launcher).focus({ preventScroll: true });
    try { sessionStorage.setItem('logisticsnerd.local-guide.open', String(open)); } catch { /* Optional. */ }
  }

  async function checkAction(ticket?: string) {
    const action = actions.find(item => item.id === actionSelect?.value);
    if (!action || !records || !reviewButton || generation) return;
    clearWorkflow();
    invalidateRecords();
    const selected = records.selection(action.kind);
    const controller = new AbortController();
    generation = controller;
    verifyingRecords = true;
    reviewButton.disabled = true;
    reviewButton.textContent = 'Checking…';
    send.disabled = true;
    try {
      const reply = await reviewGuideAction(action.id, selected, controller.signal, ticket);
      if (generation !== controller) return;
      if (JSON.stringify(selected) !== JSON.stringify(records.selection(action.kind))) {
        invalidateRecords();
        return;
      }
      turns = [...turns, { question: action.label, reply }].slice(-8);
      renderTurns();
      const latest = messages.lastElementChild;
      latest?.scrollIntoView({ block: 'nearest' });
      latest?.querySelector<HTMLButtonElement>('.shipping-chat-confirm')?.focus();
    } catch (error) {
      if (!controller.signal.aborted) addMessage('assistant', error instanceof Error ? error.message : 'Could not check this action.');
    } finally {
      if (generation === controller) {
        generation = undefined;
        verifyingRecords = false;
      }
      reviewButton.disabled = false;
      reviewButton.textContent = 'Check selected records and form';
      send.disabled = Boolean(generation) || !question.value.trim();
    }
  }

  async function answer(input: string, focus?: FormHelpRequest['focus']) {
    if (generation || form.hidden) return;
    clearWorkflow();
    if (turns.some(turn => turn.reply?.checkedLabel === 'Confirmed action' || turn.reply?.actionReview)) invalidateRecords();
    const controller = new AbortController();
    const selected = selection();
    const forms = helpControls.flatMap(control => control.snapshot() ?? []);
    const help: FormHelpRequest | undefined = helpControls.length ? {
      focus, active: activeHelp, depth: detail?.value === 'concise' ? 'concise' : 'guided', forms, invalidField,
    } : undefined;
    generation = controller;
    verifyingRecords = Boolean(selected || forms.length);
    send.disabled = true;
    const inputMessage = addMessage('user', input);
    const wait = document.createElement('p');
    wait.className = 'shipping-chat-wait';
    wait.setAttribute('role', 'status');
    wait.textContent = focus ? 'Checking the form…' : 'Ministral is working…';
    messages.append(wait);
    history.scrollTop = history.scrollHeight;
    try {
      const reply = await askGuide(turns, input, controller.signal, demoView?.(), selected, help);
      if (generation !== controller) return;
      if (selected && JSON.stringify(selected) !== JSON.stringify(selection())) {
        invalidateRecords();
        return;
      }
      activeHelp = reply.helpWorkflow;
      turns = [...turns, { question: input, reply }].slice(-8);
      keepGuideHistory(turns);
      renderTurns();
      const latest = messages.lastElementChild;
      if (latest instanceof HTMLElement) history.scrollTop = latest.offsetTop - 12;
    } catch (error) {
      if (!controller.signal.aborted) {
        inputMessage.remove();
        addMessage('assistant', error instanceof Error ? error.message : 'Ministral could not answer.');
        if (!question.value) question.value = input;
      }
    } finally {
      wait.remove();
      if (generation === controller) {
        generation = undefined;
        verifyingRecords = false;
      }
      send.disabled = Boolean(generation) || !question.value.trim();
    }
  }

  function notice(message: string) {
    const status = document.createElement('p');
    status.setAttribute('role', 'status');
    status.className = 'shipping-chat-notice';
    status.textContent = message;
    workflow.replaceChildren(status);
    updateView();
  }

  async function load(orderRef: string, ready: (snapshot: ShippingSnapshot) => void) {
    clearWorkflow();
    const controller = new AbortController();
    read = controller;
    notice('Checking current reservations…');
    try {
      const snapshot = await readShippingSnapshot(orderRef, controller.signal);
      if (read === controller && getOrderRef?.() === orderRef) ready(snapshot);
    } catch (error) {
      if (read === controller) notice(error instanceof Error ? error.message : 'The local workspace could not be checked.');
    } finally {
      if (read === controller) read = undefined;
    }
  }

  function showSplitForm(snapshot: ShippingSnapshot, review?: SplitReview) {
    if (!snapshot.reservations.length) {
      notice(`Order ${snapshot.order_number} has no active reservations. Receive and reserve stock for this order before planning the first shipment.`);
      return;
    }
    const options = snapshot.reservations.map(row =>
      `<option value="${row.id}">${escape(reservationLabel(row))} · ${row.available} available</option>`).join('');
    workflow.innerHTML = `
      <form class="shipping-chat-review">
        <h3 tabindex="-1">Plan a split shipment</h3>
        <p class="shipping-chat-order">Customer order <strong>${escape(snapshot.order_number)}</strong></p>
        <fieldset><legend>First shipment</legend><div class="shipping-chat-fields">
          <label>First reservation<select name="first" required><option value="">Choose reservation</option>${options}</select></label>
          <label>First quantity<input name="firstQuantity" type="number" min="1" step="1" required></label>
        </div></fieldset>
        <fieldset><legend>Second shipment</legend><div class="shipping-chat-fields">
          <label>Second reservation<select name="second"><option value="">Check availability later</option>${options}</select></label>
          <label>Second quantity<input name="secondQuantity" type="number" min="1" step="1" required></label>
        </div></fieldset>
        <button type="submit" class="shipping-chat-send">Review split</button>
      </form>`;
    workflow.querySelector('h3')?.focus();
    const splitForm = workflow.querySelector('form')!;
    if (review) {
      splitForm.querySelector<HTMLSelectElement>('[name=first]')!.value = String(review.first.reservation.id);
      splitForm.querySelector<HTMLInputElement>('[name=firstQuantity]')!.value = String(review.first.quantity);
      splitForm.querySelector<HTMLSelectElement>('[name=second]')!.value = String(review.second.reservation?.id ?? '');
      splitForm.querySelector<HTMLInputElement>('[name=secondQuantity]')!.value = String(review.second.quantity);
    }
    splitForm.addEventListener('submit', event => {
      event.preventDefault();
      const fields = new FormData(event.currentTarget as HTMLFormElement);
      try {
        const review = prepareSplit(snapshot, Number(fields.get('first')), Number(fields.get('firstQuantity')),
          fields.get('second') ? Number(fields.get('second')) : null, Number(fields.get('secondQuantity')));
        showReview(review, snapshot);
      } catch (error) {
        notice(error instanceof Error ? error.message : 'Check the quantities and reservations.');
      }
    });
  }

  function showReview(review: SplitReview, snapshot: ShippingSnapshot) {
    workflow.innerHTML = `
      <div class="shipping-chat-review">
        <h3 tabindex="-1">Confirm split planning</h3>
        <p class="shipping-chat-order">Customer order <strong>${escape(review.order)}</strong></p>
        <dl>
          <dt>First shipment</dt><dd>${escape(portionLabel(review.first.reservation, review.first.quantity))}</dd>
          <dt>Second shipment</dt><dd>${escape(review.second.reservation
            ? portionLabel(review.second.reservation, review.second.quantity)
            : `${review.second.quantity} units · check availability later`)}</dd>
        </dl>
        <div class="shipping-chat-suggestions">
          <button type="button" data-back>Change split</button>
          <button type="button" class="shipping-chat-send" data-confirm>Confirm and show steps</button>
        </div>
      </div>`;
    workflow.querySelector('h3')?.focus();
    workflow.querySelector('[data-back]')!.addEventListener('click', () => showSplitForm(snapshot, review));
    workflow.querySelector('[data-confirm]')!.addEventListener('click', event => {
      if (!(event as MouseEvent).isTrusted) return;
      if (getOrderRef?.() !== review.orderRef) {
        clearWorkflow();
        notice('The selected order changed. Choose Plan a split shipment to start again.');
        return;
      }
      void load(review.orderRef, fresh => showInstructions(confirmSplit(review, fresh)));
    });
  }

  function showInstructions(review: SplitReview) {
    const result = splitInstructions(review);
    workflow.innerHTML = `
      <div class="shipping-chat-review">
        <h3 tabindex="-1">Split guidance · ${escape(review.order)}</h3>
        <p>${escape(result.summary)}</p>
        ${result.steps.length ? `<ol>${result.steps.map(step => `<li>${escape(step)}</li>`).join('')}</ol>` : ''}
        ${result.code ? `<details><summary>Python dry run</summary><pre>${escape(result.code)}</pre></details>` : ''}
        <details><summary>Local guides used</summary><ul>${splitGuides.filter((_, index) => result.steps.length || index === 1)
          .map(guide => `<li><strong>${escape(guide.title)}</strong> · ${escape(guide.summary)}</li>`).join('')}</ul></details>
      </div>`;
    workflow.querySelector('h3')?.focus();
  }

  function startSplit() {
    generation?.abort();
    generation = undefined;
    verifyingRecords = false;
    messages.replaceChildren();
    const orderRef = getOrderRef?.();
    if (!orderRef) {
      clearWorkflow();
      notice('Choose a customer order in Shipping first.');
      return;
    }
    void load(orderRef, showSplitForm);
  }
  host.querySelector('[data-split]')?.addEventListener('click', startSplit);
  splitShortcut?.addEventListener('click', startSplit);
  backToChat.addEventListener('click', () => {
    clearWorkflow();
    renderTurns();
    title.focus({ preventScroll: true });
  });
  clear.addEventListener('click', () => {
    generation?.abort();
    generation = undefined;
    verifyingRecords = false;
    activeHelp = undefined;
    turns = [];
    keepGuideHistory(turns);
    clearWorkflow();
    renderTurns();
    question.value = '';
    send.disabled = true;
  });
  host.querySelectorAll<HTMLButtonElement>('[data-prompt]').forEach(button =>
    button.addEventListener('click', () => { void answer(button.dataset.prompt!); }));
  recordContext?.addEventListener('change', () => {
    activeHelp = undefined;
    invalidateRecords();
  });
  actionSelect?.addEventListener('change', invalidateRecords);
  detail?.addEventListener('change', () => {
    keepGuideDetail(detail.value);
    invalidateRecords();
  });
  helpControls.forEach(help => formHelp?.querySelector(`[data-form-help="${help.workflow}"]`)?.addEventListener('click', () => {
    void answer(help.prompt, help.workflow);
  }));
  reviewButton?.addEventListener('click', () => { void checkAction(); });
  if (records || helpControls.length) {
    const app = document.querySelector('#app');
    const invalidateFormReview = (event: Event) => {
      if (!(event.target instanceof Element)) return;
      const form = event.target.closest('form');
      if (form) activeHelp = helpControls.find(help => help.formIds?.includes(form.id))?.workflow;
      if (form) invalidField = undefined;
      if (form || event.target instanceof HTMLSelectElement) invalidateRecords();
    };
    app?.addEventListener('input', invalidateFormReview);
    app?.addEventListener('change', invalidateFormReview);
    app?.addEventListener('invalid', event => {
      const problem = formFieldIssue(event, helpControls);
      if (problem) {
        const form = document.getElementById(problem.form);
        const firstInvalid = form?.querySelector('input:invalid,select:invalid,textarea:invalid');
        if (event.target === firstInvalid) invalidField = problem;
        activeHelp = problem.workflow;
        invalidateRecords();
      }
    }, true);
  }
  void guideEnabled(guideState.signal).then(enabled => {
    if (!enabled) return;
    host.hidden = false;
    form.hidden = false;
    if (recordContext) recordContext.closest('label')!.hidden = false;
    if (actionPanel) actionPanel.hidden = false;
    if (formHelp) formHelp.hidden = false;
    if (detail) detail.value = guideDetail();
    host.querySelector<HTMLElement>('.shipping-chat-note')!.hidden = false;
    host.querySelector<HTMLElement>('#shipping-chat-status')!.textContent = 'Local app guide';
    host.querySelector<HTMLElement>('[data-welcome-copy]')!.textContent = 'Get your next step, find the right screen, or ask about a workflow.';
    host.querySelectorAll<HTMLButtonElement>('[data-prompt]').forEach(button => { button.hidden = false; });
    turns = guideHistory();
    if (!workflow.hasChildNodes()) renderTurns();
    try { if (sessionStorage.getItem('logisticsnerd.local-guide.open') === 'true') show(true); } catch { /* Optional. */ }
  }).catch(() => {});
  launcher.addEventListener('click', () => show(true));
  close.addEventListener('click', () => show(false));
  panel.addEventListener('keydown', event => {
    if (event.key === 'Escape' && !event.isComposing) {
      event.stopPropagation();
      show(false);
    }
  });
  question.addEventListener('input', () => { send.disabled = Boolean(generation) || !question.value.trim(); });
  question.addEventListener('keydown', event => {
    if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      form.requestSubmit();
    }
  });
  form.addEventListener('submit', event => {
    event.preventDefault();
    const input = question.value.trim();
    if (!input || generation) return;
    form.reset();
    void answer(input);
    question.focus({ preventScroll: true });
    send.disabled = true;
  });

  window.addEventListener('pagehide', () => {
    clearWorkflow();
    invalidateRecords();
    generation?.abort();
    guideState.abort();
  });
  return () => {
    invalidField = undefined;
    invalidateRecords();
    if (!workflow.hasChildNodes()) return;
    clearWorkflow();
    notice('Shipping changed. Check any draft you already saved in Shipping before planning another split.');
  };
}
