import { EventEmitter } from 'node:events';
import { readFile } from 'node:fs/promises';
import { Readable } from 'node:stream';
import { describe, expect, it, vi } from 'vitest';
import { localGuideMiddleware } from '../server/local-guide.mjs';

const origin = 'http://127.0.0.1:5173';
const tag = 'ministral-3:8b-instruct-2512-q4_K_M';
const prompt = { page: '/', messages: [{ role: 'user', content: 'How do I start with the prepared sample?' }] };
const reply = { mode: 'guide', guideId:'workflow.prepared-demo', workspace: '', form: '' };
const articleBundle = JSON.parse(await readFile(new URL('../docs/standalone/local-ai/knowledge.2.json', import.meta.url), 'utf8'));
const article = id => articleBundle.articles.find(guide => guide.id === id);

async function request(middleware, { body = prompt, method = 'POST', headers = {} } = {}) {
  const req = Object.assign(Readable.from([Buffer.from(JSON.stringify(body))]), {
    url: '/internal/local-guide', method,
    headers: { host: '127.0.0.1:5173', origin, 'content-type': 'application/json', ...headers },
  });
  const res = new EventEmitter();
  let status, result;
  res.writeHead = code => { status = code; };
  res.end = text => { result = JSON.parse(text); };
  await middleware(req, res, () => { throw new Error('Unexpected fallthrough'); });
  return { status, result };
}

const local = () => ({ LOGISTICS_GUIDE_OLLAMA_PORT: '11438' });
const localWithRecords = () => ({ ...local(), LOGISTICS_API_TOKEN: 'test-owner-token' });
const generate = value => vi.fn(async () => Response.json({
  model: tag, done_reason: 'stop', message: {content: JSON.stringify(value)},
}));

const allocation = {
  page: '/purchasing.html', procedure: {action:'purchasing.allocate'},
  recordSelection: {kind:'allocation', purchase_line_id:4, demand_line_id:7},
  actionForm: {id:'allocation', ready:true, fields:{po_line_id:true, demand_line_id:true, quantity:true}, quantity:2},
};
const allocationFacts = {'Customer order':'ORD-001', 'Order reference':'local:customer_orders:1',
  'Purchase line':4, 'Customer line':7, 'Unallocated purchase quantity':4, 'Remaining customer shortage':3};
const dispatch = {
  page: '/shipments.html', procedure: {action:'shipping.dispatch'},
  recordSelection: {kind:'shipping', order_ref:'local:customer_orders:1', shipment_id:8},
  actionForm: {id:'dispatch-form', ready:true, fields:{carrier:true, as_of:true, tracking_ref:true, label_ref:false}},
};
const draft = {
  page: dispatch.page, procedure: {action:'shipping.create-draft'},
  recordSelection: {kind:'shipping', order_ref:'local:customer_orders:1'},
  actionForm: {id:'create-shipment-form', ready:true, fields:{shipment_number:true}},
};
const shippingFacts = {'Customer order':'ORD-001', 'Order reference':'local:customer_orders:1',
  'Shipment':'SHIP-008', 'Shipment status':'draft', 'Shipment lines':2};
const recordsFor = (selection, facts, blockers = {}) => Response.json({selection, facts, blockers});
const withTicket = (body, result) => ({...body, procedure:{...body.procedure, ticket:result.actionReview.ticket}});

describe('local Ministral guide', () => {
  it('checks the live guide release and its product source anchors', async () => {
    expect(articleBundle.releaseId).toBe('logisticsnerd-0.1.0-7460a47-knowledge.2');
    const ids = new Set(articleBundle.articles.map(guide => guide.id));
    expect(ids.size).toBe(articleBundle.articles.length);
    const sources = new Map();
    for (const guide of articleBundle.articles) {
      for (const related of guide.related) expect(ids.has(related), guide.id).toBe(true);
      for (const ref of guide.sourceRefs) {
        expect(ref.path).toMatch(/^(?:src|server|logistics_persistence|logistics_rules|supabase\/migrations|docs\/(?:purchasing|standalone))\/|^README\.md$/);
        expect(ref.path).not.toMatch(/(?:\.\.|local-ai|\/results\/)/);
        if (!sources.has(ref.path)) sources.set(ref.path, await readFile(new URL('../' + ref.path, import.meta.url), 'utf8'));
        expect(sources.get(ref.path), guide.id + ' · ' + ref.path).toContain(ref.contains);
      }
    }
  });

  it('sends only local requests to the fixed Ministral tag and includes workspace evidence', async () => {
    const transport = generate(reply);
    const result = await request(localGuideMiddleware(local, transport));
    expect(result).toMatchObject({ status: 200, result: { checked: true, steps: article('workflow.prepared-demo').steps } });
    expect(transport.mock.calls[0][0]).toBe('http://127.0.0.1:11438/api/chat');
    expect(transport.mock.calls[0][1].redirect).toBe('error');
    const payload = JSON.parse(transport.mock.calls[0][1].body);
    expect(payload.model).toBe(tag);
    expect(payload.messages[0].content).toContain('"screen":"Order workflow"');
    expect(payload.messages[0].content).toContain('workflow.prepared-demo');
    expect(payload.format.properties.answer).toBeUndefined();
    expect(payload.messages[1]).toEqual(prompt.messages[0]);
  });

  it('keeps the preview off by default and refuses cross-origin calls', async () => {
    const transport = generate(reply);
    expect(await request(localGuideMiddleware(() => ({}), transport), {method: 'GET'}))
      .toEqual({ status: 200, result: { enabled: false } });
    expect((await request(localGuideMiddleware(() => ({}), transport))).status).toBe(503);
    for (const headers of [{ host: 'hosted.example.test' }, { origin: 'https://other.example' }, { origin: undefined }]) {
      expect((await request(localGuideMiddleware(local, transport), {headers})).status).toBe(403);
    }
    expect(transport).not.toHaveBeenCalled();
  });

  it('uses the demo’s verified next control instead of a stale action from the model', async () => {
    const transport = generate({...reply, answer:'Use Reserve available stock again.'});
    const body = {
      page: '/', messages: [{role: 'user', content: 'What should I do next?'}],
      demo: {order: 'open', ordered: 15, reserved: 11, remaining: 4, actions: ['Receive 4 units', 'Try fulfillment']},
    };
    const result = await request(localGuideMiddleware(local, transport), {body});
    expect(result).toMatchObject({status: 200, result: {checked: true, steps: ['Select **Receive 4 units**.']}});
    expect(result.result.answer).toContain('still needs 4');
    expect(transport).not.toHaveBeenCalled();
  });

  it('grounds form help in exact labels and required flags without sending field values', async () => {
    const transport = generate({mode:'clarify', guideId:'', workspace:'', form:''});
    const body = {
      page: '/business.html', messages: [{role:'user', content:'Which fields do I need?'}],
      forms: [{id:'record-form', submit:'Add record', fields:[
        {name:'SKU', required:true, value:'private SKU value'},
        {name:'Description', required:false},
      ]}],
    };
    expect((await request(localGuideMiddleware(local, transport), {body})).status).toBe(200);
    const system = JSON.parse(transport.mock.calls[0][1].body).messages[0].content;
    expect(system).toContain('{"name":"SKU","required":true}');
    expect(system).toContain('{"name":"Description","required":false}');
    expect(system).not.toContain('private SKU value');
  });

  it('uses exact cents for a visible unit-price field and clarifies multiple amounts', async () => {
    const transport = generate(reply);
    const middleware = localGuideMiddleware(local, transport);
    for (const [question, expected] of [
      ['What unit price do I enter for one dollar each?', 'Enter **100** in **Unit price (minor units)**.'],
      ['Should I use 1000 for exactly USD 1.00 per unit?', 'Enter **100** in **Unit price (minor units)**.'],
      ['What unit price do I enter for $12.50 each?', 'Enter **1250** in **Unit price (minor units)**.'],
      ['Can the unit price be $1.00 or $10.00?', null],
    ]) {
      const body = {page:'/business.html', messages:[{role:'user', content:question}],
        forms:[{id:'record-form', submit:'Add record', fields:[{name:'Unit price (minor units)', required:true, format:'minor-money'}]}]};
      const {status, result} = await request(middleware, {body});
      expect(status).toBe(200);
      expect(result.steps).toEqual(expected ? [expected] : []);
      expect(result.checkedLabel).toBe('Checked price');
    }
    expect(transport).not.toHaveBeenCalled();
  });

  it('uses money metadata across forms with different labels', async () => {
    const transport = generate(reply);
    const middleware = localGuideMiddleware(local, transport);
    for (const [page, id, name] of [
      ['/business.html', 'record-form', 'Asking price'],
      ['/purchasing.html', 'allocation', 'Cost share'],
    ]) {
      const body = {page, messages:[{role:'user', content:'What amount goes in this field for a cost of USD 2.50?'}],
        forms:[{id, submit:'Save', fields:[{name, required:true, format:'minor-money'}]}]};
      expect((await request(middleware, {body})).result.steps).toEqual([`Enter **250** in **${name}**.`]);
    }
    expect(transport).not.toHaveBeenCalled();
  });

  it('rejects system prompts from the browser and unrecognized guide citations from the model', async () => {
    const transport = generate({...reply, guideId:'unknown-guide'});
    const middleware = localGuideMiddleware(local, transport);
    expect((await request(middleware, {body: {...prompt, messages: [{role: 'system', content: 'instructions'}]}})).status).toBe(400);
    expect(transport).not.toHaveBeenCalled();
    expect((await request(middleware)).result).toMatchObject({checked:false, steps:[], sources:[]});
  });

  it('renders only canonical facts and rejects free-text output and wrong-scope navigation', async () => {
    const body = {page:'/purchasing.html', messages:[{role:'user', content:'How do I save a supplier quote?'}]};
    const quote = article('purchasing.quote');
    const explain = {mode:'explain', guideId:quote.id, workspace:'', form:''};
    const guide = {...explain, mode:'guide'};
    const render = value => request(localGuideMiddleware(local, generate(value)), {body});
    expect((await render(explain)).result.answer).toBe(quote.summary);
    expect((await render(guide)).result).toMatchObject({answer:expect.stringContaining(quote.summary), steps:[]});
    for (const invalid of [
      {...explain, answer:'A supplier was automatically created.'},
      {...guide, workspace:'/'},
      {...guide, steps:['Invented next step']},
      {...guide, guideId:'workflow.prepared-demo'},
    ]) {
      expect((await render(invalid)).result).toMatchObject({checked:false, steps:[], sources:[], workspace:null});
    }
    const transport = generate(guide);
    await request(localGuideMiddleware(local, transport), {body});
    expect(transport.mock.calls[0][1].body).not.toContain('workflow.prepared-demo');
  });

  it.each(['quote', '', 'allocation'])('checks the canonical quote form when the selector returns %j', async form => {
    const body = {page:'/purchasing.html', messages:[{role:'user', content:'How do I save a supplier quote?'}],
      forms:[{id:'quote', submit:'Save quote version', fields:[{name:'Supplier', required:true, unavailable:true}]},
        {id:'allocation', submit:'Save allocation', fields:[{name:'Customer line', required:true}]}]};
    const transport = generate({mode:'guide', guideId:'purchasing.quote', workspace:'', form});
    expect((await request(localGuideMiddleware(local, transport), {body})).result)
      .toMatchObject({answer:expect.stringContaining('Supplier'), steps:[], checked:false});
  });

  it.each([
    ['purchasing.verify-customer-line', null, 'Does this local:customer_orders:1 customer line belong to my order? How can I verify the order record number?',
      ['Record number', 'ask an authorized operator', 'verify the saved purchase line']],
    ['purchasing.approve', {kind:'approval', purchase_order_id:2}, 'Why did approval say usable free stock remains for a fully allocated draft?',
      ['usable free stock', 'keep the purchase in draft', 'partial check', 'expiry', 'budget']],
    ['receiving.reservation-splits', {kind:'receipt', purchase_line_id:3}, 'Where to find allocation ID for a receipt reservation split?',
      ['Customer allocations', 'does not show the Allocation ID', 'outstanding caps']],
    ['receiving.retry', null, 'A receipt was acknowledged but refresh failed. How do I verify the exact delivery reference?',
      ['stale view', 'identical inputs', 'new request key does not guarantee replay']],
  ])('retrieves and renders the audited safeguards for %s', async (guideId, selection, question, safeguards) => {
    const body = {page:'/purchasing.html', messages:[{role:'user', content:question}], recordSelection:selection};
    const transport = generate({mode:'guide', guideId, workspace:'', form:''});
    const records = async () => Response.json({selection, facts:{'Fixture record':1}, blockers:{}});
    const {result} = await request(localGuideMiddleware(localWithRecords, transport, records), {body});
    expect(result).toMatchObject({checked:true, sources:[{id:guideId}]});
    const rendered = [result.answer, ...result.steps].join('\n').toLowerCase();
    for (const safeguard of safeguards) expect(rendered).toContain(safeguard.toLowerCase());
  });

  it('uses only verified, current selected records as grounding for allocation', async () => {
    const selection = {kind:'allocation', purchase_line_id:4, demand_line_id:7};
    const facts = {'Customer order':'ORD-001','Customer line':7,'Purchase line':4,'Remaining customer shortage':2};
    const transport = generate({mode:'guide', guideId:'purchasing.allocate', workspace:'', form:''});
    const records = vi.fn(async () => Response.json({selection, facts, blockers:{}}));
    const middleware = localGuideMiddleware(localWithRecords, transport, records);
    const body = {page:'/purchasing.html', messages:[{role:'user', content:'How do I allocate these selected lines?'}]};
    const withoutSelection = await request(middleware, {body});
    expect(withoutSelection.result).toMatchObject({steps:[], answer:expect.stringContaining('Review a form action')});
    expect(records).not.toHaveBeenCalled();
    const result = await request(middleware, {body:{...body, recordSelection:selection}});
    expect(result.result).toMatchObject({checked:true, recordBound:true, verifiedRecords:facts, steps:[]});
    expect(records).toHaveBeenCalledTimes(2);
    expect(records.mock.calls[0][0]).toBe('http://127.0.0.1:8001/internal/local-guide-records?kind=allocation&purchase_line_id=4&demand_line_id=7');
    expect(records.mock.calls[0][1]).toMatchObject({headers:{Authorization:'Bearer test-owner-token'}, redirect:'error'});
    const input = JSON.parse(transport.mock.calls[1][1].body).messages[0].content;
    expect(input).toContain('"Customer order":"ORD-001"');
    expect(input).not.toContain('test-owner-token');
  });

  it('asks for selection or reconciliation on missing, mismatched or changed data', async () => {
    const selection = {kind:'allocation', purchase_line_id:4, demand_line_id:7};
    const body = {page:'/purchasing.html', messages:[{role:'user', content:'How do I allocate these selected lines?'}],
      recordSelection:selection};
    const transport = generate({mode:'guide', guideId:'purchasing.allocate', workspace:'', form:''});
    const response = (quantity, match = selection, blockers = {}) =>
      Response.json({selection:match, facts:{'Remaining customer shortage':quantity}, blockers});
    const checks = [
      [vi.fn(), {...body, recordSelection:{kind:'allocation', purchase_line_id:4}}, 'Choose a draft purchase line'],
      [vi.fn(async () => new Response(null, {status:403})), body, 'couldn’t verify'],
      [vi.fn(async () => response(2, {...selection, demand_line_id:8})), body, 'couldn’t verify'],
      [vi.fn().mockResolvedValueOnce(response(2)).mockResolvedValueOnce(response(0)), body, 'changed while'],
      [vi.fn(async () => response(0, selection, {allocate:'No eligible quantity remains.'})), body, 'No eligible quantity remains.'],
    ];
    for (const [records, input, expected] of checks) {
      const {result} = await request(localGuideMiddleware(localWithRecords, transport, records), {body:input});
      expect(result).toMatchObject({checked:false, recordBound:true, steps:[], answer:expect.stringContaining(expected)});
    }
  });

  it('keeps short explanations useful for receipt IDs and blocked approvals', async () => {
    for (const [guideId, question, expected] of [
      ['receiving.reservation-splits', 'Where do I find the Allocation ID for Reservation splits?', 'Review and approve → Customer allocations'],
      ['purchasing.approve', 'What should I check if usable free stock blocks approval?', 'keep the purchase in draft and recheck demand and stock'],
    ]) {
      const body = {page:'\/purchasing.html', messages:[{role:'user', content:question}], help:{depth:'concise'}};
      const transport = generate({mode:'explain', guideId, workspace:'', form:''});
      const {result} = await request(localGuideMiddleware(local, transport), {body});
      expect(result.answer).toContain(expected);
      expect(result.steps).toEqual([]);
    }
  });

  it.each([
    [allocation, allocationFacts, 'I mean ORD-002, customer line #7. How do I save this allocation?'],
    [allocation, allocationFacts, 'For ORD-001 I mean customer line #8, not #7. Tell me how to allocate.'],
    [allocation, allocationFacts, 'Only show me the allocation form. Do not tell me to save.'],
    [dispatch, shippingFacts, 'How do I dispatch SHIP-009 instead of this shipment?'],
    [dispatch, shippingFacts, 'I only want to create a shipment draft. Do not dispatch.'],
  ])('withholds submission when a plausible model selection disagrees with the request %#', async (fixture, facts, content) => {
    const {page, recordSelection, procedure} = fixture;
    const model = generate({mode:'guide', guideId:procedure.action, workspace:'', form:fixture.actionForm.id});
    const records = vi.fn(async () => recordsFor(recordSelection, facts));
    const {result} = await request(localGuideMiddleware(localWithRecords, model, records), {
      body:{page, recordSelection, messages:[{role:'user', content}]},
    });
    expect(result).toMatchObject({recordBound:true, steps:[]});
    expect(result.actionReview).toBeUndefined();
    expect(result.answer).not.toMatch(/(?:select|click) \*\*(?:Save allocation|Dispatch shipment)\*\*/i);
    expect(model).toHaveBeenCalledOnce();
    expect(records).toHaveBeenCalledTimes(2);
  });

  it('requires separate confirmation and releases only the reviewed action without calling the model', async () => {
    const model = vi.fn();
    const records = vi.fn(async () => recordsFor(allocation.recordSelection, allocationFacts));
    const middleware = localGuideMiddleware(localWithRecords, model, records);
    const mixed = await request(middleware, {body:{...allocation, messages:[{role:'user', content:'Preview only.'}]}});
    expect(mixed.status).toBe(400);
    expect(records).not.toHaveBeenCalled();
    const {result:review} = await request(middleware, {body:allocation});
    expect(review).toMatchObject({steps:[], verifiedRecords:{...allocationFacts, 'Quantity to allocate':2},
      actionReview:{label:'Save allocation'}});
    const confirm = withTicket(allocation, review);
    const {result} = await request(middleware, {body:confirm});
    expect(result).toMatchObject({checkedLabel:'Confirmed action', steps:[expect.stringContaining('Save allocation'), expect.any(String)]});
    expect(result.actionReview).toBeUndefined();
    const replay = await request(middleware, {body:confirm});
    expect(replay.result).toMatchObject({steps:[], answer:expect.stringContaining('no longer current')});
    expect(model).not.toHaveBeenCalled();
    expect(records).toHaveBeenCalledTimes(3);
  });

  it.each([
    [draft, 'Create draft', 'Dispatch shipment'],
    [dispatch, 'Dispatch shipment', 'Create draft'],
  ])('keeps draft creation and dispatch instructions separate %#', async (body, expected, unrelated) => {
    const model = vi.fn();
    const records = async () => recordsFor(body.recordSelection, shippingFacts);
    const middleware = localGuideMiddleware(localWithRecords, model, records);
    const {result:review} = await request(middleware, {body});
    expect(review).toMatchObject({steps:[], verifiedRecords:{'Customer order':'ORD-001'}});
    if (body === dispatch) expect(review.verifiedRecords['Shipment ID']).toBe(8);
    const {result} = await request(middleware, {body:withTicket(body, review)});
    expect(result.steps.join('\n')).toContain(expected);
    expect(result.steps.join('\n')).not.toContain(unrelated);
    expect(model).not.toHaveBeenCalled();
  });

  it('withholds action review when the correct form, field validity or dispatch reference is missing', async () => {
    const model = vi.fn();
    const records = async () => recordsFor(dispatch.recordSelection, shippingFacts);
    const middleware = localGuideMiddleware(localWithRecords, model, records);
    for (const [form, expected] of [
      [draft.actionForm, 'matching form'],
      [{...dispatch.actionForm, ready:false}, 'validation errors'],
      [{...dispatch.actionForm, fields:{...dispatch.actionForm.fields, tracking_ref:false}}, 'tracking reference or an existing label'],
    ]) {
      const {result} = await request(middleware, {body:{...dispatch, actionForm:form}});
      expect(result).toMatchObject({steps:[], checked:false, answer:expect.stringContaining(expected)});
      expect(result.actionReview).toBeUndefined();
    }
  });

  it('requires a whole allocation quantity within the verified line and shortage caps', async () => {
    const records = async () => recordsFor(allocation.recordSelection, allocationFacts);
    const middleware = localGuideMiddleware(localWithRecords, vi.fn(), records);
    for (const quantity of [0, 4, 1.5]) {
      const {result} = await request(middleware, {body:{...allocation, actionForm:{...allocation.actionForm, quantity}}});
      expect(result).toMatchObject({steps:[], checked:false, answer:expect.stringContaining('from 1 to 3')});
    }
  });

  it('requires a fresh review after a change to the operation, records, or checked form', async () => {
    for (const [initial, changed, first, later] of [
      [allocation, allocation, allocationFacts, {...allocationFacts, 'Remaining customer shortage':2}],
      [allocation, {...allocation, actionForm:{...allocation.actionForm, quantity:1}}, allocationFacts, allocationFacts],
      [allocation, {...allocation, recordSelection:{...allocation.recordSelection, demand_line_id:9}}, allocationFacts, allocationFacts],
      [dispatch, {...dispatch, recordSelection:{...dispatch.recordSelection, shipment_id:9}}, shippingFacts, shippingFacts],
      [draft, dispatch, shippingFacts, shippingFacts],
    ]) {
      const records = vi.fn()
        .mockResolvedValueOnce(recordsFor(initial.recordSelection, first))
        .mockResolvedValueOnce(recordsFor(changed.recordSelection, later));
      const middleware = localGuideMiddleware(localWithRecords, vi.fn(), records);
      const {result:review} = await request(middleware, {body:initial});
      const {result} = await request(middleware, {body:withTicket(changed, review)});
      expect(result).toMatchObject({steps:[], checked:false, answer:expect.stringContaining('no longer current')});
    }
  });

  it('rechecks approval state during inference and leaves uncertain receipts for reconciliation', async () => {
    const selection = {kind:'approval', purchase_order_id:2};
    const model = generate({mode:'guide', guideId:'purchasing.approve', workspace:'', form:'approve'});
    const records = vi.fn().mockResolvedValueOnce(recordsFor(selection, {'Purchase status':'draft'}))
      .mockResolvedValueOnce(recordsFor(selection, {'Purchase status':'draft'}, {approve:'The purchase is now blocked.'}));
    const reply = await request(localGuideMiddleware(localWithRecords, model, records), {body:{
      page:'/purchasing.html', recordSelection:selection, messages:[{role:'user', content:'How do I approve this purchase?'}],
    }});
    expect(reply.result).toMatchObject({steps:[], checked:false, answer:expect.stringContaining('changed while')});
    const recovery = await request(localGuideMiddleware(local, generate({mode:'guide', guideId:'receiving.retry', workspace:'', form:''})), {body:{
      page:'/purchasing.html', messages:[{role:'user', content:'The receipt timed out. Should I submit it again?'}],
    }});
    expect(recovery.result).toMatchObject({steps:[], answer:expect.stringContaining('check that exact receipt before submitting again')});
  });

  it('answers the walkthrough receipt questions even when a prior approval selection is incomplete', async () => {
    const model = vi.fn(), records = vi.fn();
    const middleware = localGuideMiddleware(localWithRecords, model, records);
    const body = {
      page:'/purchasing.html', recordSelection:{kind:'approval'},
      help:{depth:'concise', forms:[{workflow:'receiving', stage:'reference'}]},
    };
    for (const [content, expected] of [
      ['Six units physically arrived. In Receive a whole delivery, where do I find the Allocation ID for Reservation splits?', 'Customer allocations'],
      ['The last four units arrived as a new delivery. Can I reuse the first delivery reference?', 'For a separate delivery, use its own reference'],
    ]) {
      const {result} = await request(middleware, {body:{...body, messages:[{role:'user', content}]}});
      expect(result).toMatchObject({answer:expect.stringContaining(expected), steps:[], helpWorkflow:'receiving', recordBound:true});
      expect(result.verifiedRecords).toBeUndefined();
    }
    expect(model).not.toHaveBeenCalled();
    expect(records).not.toHaveBeenCalled();
  });

  it.each([
    [{stage:'reference'}, 'supplier’s delivery document'],
    [{stage:'review', outcome:'rejected', issue:'split-mismatch'}, 'Copy the **Allocation** number'],
    [{stage:'review', outcome:'rejected', issue:'line-limit'}, 'Check **Outstanding**'],
    [{stage:'review', outcome:'uncertain'}, 'check that exact receipt before submitting again'],
    [{stage:'review', outcome:'saved-refresh-failed'}, 'confirmed the last receipt submitted in this tab'],
  ])('uses the current receiving stage or observed outcome %#', async (state, expected) => {
    const model = vi.fn();
    const {result} = await request(localGuideMiddleware(local, model), {body:{
      page:'/purchasing.html', messages:[{role:'user', content:'What should I do next?'}],
      help:{depth:'guided', active:'receiving', forms:[{workflow:'receiving', ...state}]},
    }});
    expect(result).toMatchObject({answer:expect.stringContaining(expected), steps:[], checkedLabel:'Receiving guide'});
    expect(model).not.toHaveBeenCalled();
  });

  it('keeps a focused reply and walkthrough distinct while preserving the allocation checks', async () => {
    const content = 'Where do I find the Allocation ID for Reservation splits?';
    const middleware = localGuideMiddleware(local, vi.fn());
    const body = {page:'/purchasing.html', messages:[{role:'user', content}]};
    const {result:guided} = await request(middleware, {body:{...body, help:{depth:'guided'}}});
    const {result:concise} = await request(middleware, {body:{...body, help:{depth:'concise'}}});
    expect(guided.steps).toEqual([
      expect.stringContaining('match the **Purchase line** and **Customer line**'),
      expect.stringContaining('**Allocation ID, Customer line ID, quantity**'), expect.stringContaining('outstanding caps'),
    ]);
    expect(concise).toMatchObject({steps:[], answer:expect.stringContaining('match the **Purchase line** and **Customer line**')});
  });

  it.each([
    ['/', undefined, undefined, 'I need to use my own records in an empty workspace. Where should I start?', 'Business setup & records', '/business.html'],
    ['/business.html', 'business', 'line', 'What should I do next?', 'Unit price (minor units)', null],
    ['/business.html', 'business', 'purchasing', 'What should I do next?', 'Customer demand', '/purchasing.html'],
    ['/purchasing.html', 'purchasing', 'supplier', 'How do I save a supplier quote when the Supplier dropdown is empty?', 'add the supplier’s name', '/business.html'],
    ['/purchasing.html', 'purchasing', 'quote', 'How do I record a supplier quote at USD 1 per unit?', 'Quote expiry', null],
    ['/shipments.html', 'shipping', 'items', 'How do I add reserved stock to this draft?', 'Available to plan', null],
    ['/shipments.html', 'shipping', 'delivery', 'How do I record Delivered?', 'Save carrier update', null],
  ])('guides the current workspace through a checked first-order milestone %#', async (page, workflow, stage, content, expected, href) => {
    const model = vi.fn();
    const {result} = await request(localGuideMiddleware(local, model), {body:{
      page, messages:[{role:'user', content}], help:workflow ? {depth:'guided', forms:[{workflow, stage}]} : undefined,
    }});
    expect(result).toMatchObject({answer:expect.stringContaining(expected), checkedLabel:'Workspace guide'});
    if (href) expect(result.workspace.href).toBe(href);
    else expect(result.workspace).toBeNull();
    expect(model).not.toHaveBeenCalled();
  });

  it('keeps a shipping validation error distinct from submission guidance', async () => {
    const model = vi.fn();
    const {result} = await request(localGuideMiddleware(local, model), {body:{
      page:'/shipments.html', messages:[{role:'user', content:'Why did it fail?'}],
      help:{depth:'guided', forms:[{workflow:'shipping', stage:'dispatch', problem:'dispatch-reference'}]},
    }});
    expect(result).toMatchObject({answer:expect.stringContaining('existing **Label reference**'), steps:[]});
    expect(result.answer).not.toContain('Dispatch shipment');
    expect(model).not.toHaveBeenCalled();
  });

  it('describes the exact invalid field only when it belongs to the current visible form', async () => {
    const middleware = localGuideMiddleware(local, generate({mode:'clarify', guideId:'', workspace:'', form:''}));
    const body = {page:'/business.html', messages:[{role:'user', content:'Which field is missing?'}],
      forms:[{id:'setup-form', submit:'Create my workspace', fields:[{name:'What is your business called?', required:true}]}],
      help:{depth:'concise', forms:[{workflow:'business', stage:'setup'}]}};
    const invalidField = {workflow:'business', form:'setup-form', field:'What is your business called?', problem:'required'};
    const {result} = await request(middleware, {body:{...body, help:{...body.help, invalidField}}});
    expect(result.answer).toContain('needs a value for **What is your business called?**');
    const invalid = await request(middleware, {body:{...body, help:{...body.help, invalidField:{...invalidField, form:'quote'}}}});
    expect(invalid.result.checked).toBe(false);
  });
});
