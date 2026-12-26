import { EventEmitter } from 'node:events';
import { readFile } from 'node:fs/promises';
import { Readable } from 'node:stream';
import { describe, expect, it, vi } from 'vitest';
import { localGuideMiddleware } from '../server/local-guide.mjs';

const origin = 'http://127.0.0.1:5173';
const tag = 'ministral-3:8b-instruct-2512-q4_K_M';
const prompt = { page: '/', messages: [{ role: 'user', content: 'How do I read purchase progress?' }] };
const reply = { mode: 'guide', guideId:'purchasing.progress', workspace: '', form: '' };
const articleBundle = JSON.parse(await readFile(new URL('../docs/standalone/local-ai/knowledge.3.json', import.meta.url), 'utf8'));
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
    expect(articleBundle.releaseId).toBe('logisticsnerd-0.1.0-knowledge.3');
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
    expect(result).toMatchObject({ status: 200, result: { checked: true, steps: article('purchasing.progress').steps } });
    expect(transport.mock.calls[0][0]).toBe('http://127.0.0.1:11438/api/chat');
    expect(transport.mock.calls[0][1].redirect).toBe('error');
    const payload = JSON.parse(transport.mock.calls[0][1].body);
    expect(payload.model).toBe(tag);
    expect(payload.messages[0].content).toContain('"screen":"Business setup & records"');
    expect(payload.messages[0].content).not.toContain('workflow.prepared-demo');
    expect(payload.messages[0].content).toContain('purchasing.progress');
    expect(payload.format.properties.answer).toBeUndefined();
    expect(payload.messages[1]).toEqual(prompt.messages[0]);
  });

  it.each([
    ['mlx', 'mlx-community/Ministral-3-8B-Instruct-2512-4bit'],
    ['ollama-lora', 'logisticsnerd-ministral:v1'],
  ])('keeps the selector contract and rejects mismatched responses for %s', async (backend, model) => {
    const config = () => ({...local(), LOGISTICS_GUIDE_BACKEND:backend});
    const transport = generate(reply);
    await request(localGuideMiddleware(local, transport));
    const baseline = JSON.parse(transport.mock.calls[0][1].body);
    const wrong = await request(localGuideMiddleware(config, transport));
    expect(wrong.result.checked).toBe(false);
    expect(JSON.parse(transport.mock.calls[1][1].body)).toEqual({...baseline, model});
    transport.mockResolvedValueOnce(Response.json({
      model, done_reason:'stop', message:{content:JSON.stringify(reply)},
    }));
    const {result} = await request(localGuideMiddleware(config, transport));
    expect(result.steps).toEqual(article('purchasing.progress').steps);
    const disabled = await request(localGuideMiddleware(() => ({...local(), LOGISTICS_GUIDE_BACKEND:'unknown'}), transport));
    expect(disabled.status).toBe(503);
    expect(transport).toHaveBeenCalledTimes(3);
  });

  it('keeps split instructions available when the selector chooses explanation mode', async () => {
    const model = generate({...reply, mode:'explain', guideId:'shipping.split-and-carriers'});
    const handler = localGuideMiddleware(local, model);
    const ask = content => request(handler, {body:{
      page:'/shipments.html', messages:[{role:'user',content}],
      help:{forms:[{workflow:'shipping',stage:'delivered'}]},
    }});
    const {result} = await ask('How can we mail part now and part next week?');
    expect(result.answer).toContain('Plan a split shipment');
    expect(result.answer).toContain('already delivered');
    expect((await ask('Tell me about multiple couriers')).result.answer).toBe(article('shipping.split-and-carriers').summary);
    expect(model).toHaveBeenCalledTimes(2);
  });

  it('keeps supplied amounts out of inference and rejects generated arithmetic', async () => {
    const model = generate({...reply, guideId:'calculate.freight', answer:'Freight totals USD 999.'});
    const handler = localGuideMiddleware(local, model);
    const ask = content => request(handler, {body:{page:'/', messages:[{role:'user',content}]}});
    const split = await ask('Split $10.01 freight across 3 shipments');
    expect(split.result).toMatchObject({checked:true, steps:[], generationMs:null, calculation:true});
    expect(split.result.answer).toContain('USD 3.34 to 2');
    expect(model).not.toHaveBeenCalled();
    const invalid = await ask('Calculate my freight allocation');
    expect(invalid.result.answer).not.toContain('999');
    expect(invalid.result.checked).toBe(false);
    const payload = JSON.parse(model.mock.calls[0][1].body);
    expect(payload.format.properties.guideId.enum).toContain('calculate.freight');
    expect(payload.format.properties.guideId.enum).not.toContain('shipping.dispatch');
    model.mockResolvedValueOnce(Response.json({
      model:tag, done_reason:'stop', message:{content:JSON.stringify({...reply, guideId:'calculate.freight'})},
    }));
    expect((await ask('Calculate my freight allocation')).result.answer).toContain('relative weights');
  });

  it('does not turn a batch total or a pending save into a unit price instruction', async () => {
    const model = vi.fn();
    const handler = localGuideMiddleware(local, model);
    const forms = [{id:'quote',submit:'Save',fields:[{name:'Unit price',format:'minor-money',required:true}]}];
    for (const [content, expected] of [
      ['5 mugs cost $12.50. Unit price?', '250 cents each'],
      ['I hit Save for 5 mugs at $12.50 and it is still pending', 'Don’t submit again'],
    ]) {
      const {result} = await request(handler, {body:{page:'/',forms,messages:[{role:'user',content}]}});
      expect(result).toMatchObject({steps:[],answer:expect.stringContaining(expected)});
    }
    expect(model).not.toHaveBeenCalled();
  });

  it('limits review capabilities to this page and reserves navigation for the app', async () => {
    for (const [page, expected] of [
      ['/', []], ['/purchasing.html', ['purchasing.allocate']],
      ['/shipments.html', ['shipping.create-draft', 'shipping.dispatch']],
    ]) {
      const model = generate(reply);
      await request(localGuideMiddleware(local, model), {body:{page, messages:[{role:'user',content:'Which topic should I read?'}]}});
      const payload = JSON.parse(model.mock.calls[0][1].body);
      const {capabilities} = JSON.parse(payload.messages[0].content.split('\n').at(-1));
      expect(capabilities.requiresConfirmation).toEqual(expected);
      expect(capabilities.unavailable).toContain('save results');
      expect(payload.format.properties.form.enum).toEqual(['']);
      expect(payload.format.properties.workspace.enum).toEqual(['']);
    }
  });

  it.each([
    {...reply, guideId:'workspace.choose-surface', workspace:'/shipments.html'},
    {...reply, guideId:'workspace.choose-surface', form:'refund'},
    {...reply, form:'invented'},
    {...reply, answer:'PO 987 for Ada saved. Shipment delivered. 47 in stock. Payment due today.'},
    {...reply, guideId:'shipping.dispatch'},
    {...reply, guideId:'shipping.create-draft'},
  ])('rejects invented claims and unrelated actions %#', async output => {
    const {result} = await request(localGuideMiddleware(local, generate(output)), {
      body:{...prompt, page:'/shipments.html'},
    });
    expect(result).toMatchObject({checked:false, steps:[], workspace:null, sources:[]});
    expect(result.answer).not.toMatch(/Ada|987|47|Payment|delivered|dispatch/i);
  });

  it.each([
    'I clicked Save and it is still pending.',
    'Did I already submit the order?',
    'I clicked Save but nothing happened.',
    'The dispatch request timed out. Can I send it again?',
    'I got no confirmation. What next?',
  ])('protects an uncertain operation and its follow-up before inference or record checks %#', async content => {
    const model = generate({...reply, guideId:'shipping.dispatch'});
    const records = vi.fn();
    const handler = localGuideMiddleware(localWithRecords, model, records);
    const messages = [{role:'user',content}];
    const body = {page:dispatch.page, recordSelection:dispatch.recordSelection, messages};
    const {result} = await request(handler, {body});
    expect(result).toMatchObject({checked:false, steps:[], answer:expect.stringContaining('Don’t submit again')});
    expect(result.orderSnapshot).toBeUndefined();
    messages.push({role:'assistant',content:result.answer},{role:'user',content:'What next?'});
    expect((await request(handler, {body})).result.answer).toContain('check the exact saved record');
    messages.at(-1).content = 'What is a backorder?';
    expect((await request(handler, {body})).result.answer).toContain('still owe');
    expect(model).not.toHaveBeenCalled();
    expect(records).not.toHaveBeenCalled();
  });

  it('cannot infer an empty order list from the selected guide', async () => {
    const model = generate({...reply, guideId:'business.submit-order'});
    const {result} = await request(localGuideMiddleware(local, model), {body:{
      page:'/shipments.html', messages:[{role:'user',content:'Which topic should I read?'}],
      help:{forms:[{workflow:'shipping', stage:'dispatch'}]},
    }});
    expect(model).toHaveBeenCalledOnce();
    expect(result.answer).not.toContain('No customer orders');
    expect(result.workspace?.href).toBe('/business.html');
  });

  it.each(['What are our payment terms?', 'Do I have permission to approve this PO?'])(
    'does not infer private policy or authority from a topic %#', async content => {
      const model = generate({...reply,guideId:'purchasing.approve'});
      const {result} = await request(localGuideMiddleware(local, model), {body:{
        page:'/purchasing.html', messages:[{role:'user',content}],
      }});
      expect(result.answer).toContain('can’t verify');
      expect(model).not.toHaveBeenCalled();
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

  it('uses current Business setup on the home route even with old demo metadata', async () => {
    const transport = vi.fn();
    const body = { page: '/', messages: [{role:'user', content:'What should I do next?'}],
      help:{forms:[{workflow:'business',stage:'setup'}]}, demo:{actions:['Receive 4 units']} };
    const {result} = await request(localGuideMiddleware(local, transport), {body});
    expect(result.answer).toContain('Create my workspace');
    expect(transport).not.toHaveBeenCalled();
  });

  it.each([
    'Can the dimensions of a parcel affect the price?',
    'A bulky parcel costs more because of its dimensions. Why?',
    'Does parcel size affect shipping cost?',
  ])('routes concept clues without sending note history for %s', async content => {
    const transport = generate({mode:'clarify', guideId:'', workspace:'', form:''});
    const messages = Array.from({length:5}, () => [
      {role:'user', content:'The poster travels flat.'}, {role:'assistant', content:'From your notes, flat.'},
    ]).flat();
    messages.push({role:'user', content});
    const {result} = await request(localGuideMiddleware(local, transport), {body:{page:'/', messages}});
    expect(result.sources[0]?.id).toBe('learn.dimensional-weight');
    const sent = JSON.parse(transport.mock.lastCall[1].body).messages;
    expect(sent).toHaveLength(2);
    expect(sent[0].content).toContain('Select the logistics concept');
    expect(JSON.stringify(sent)).not.toContain('poster');
  });

  it('grounds form help in exact labels and required flags without sending field values', async () => {
    const transport = generate({mode:'clarify', guideId:'', workspace:'', form:''});
    const body = {
      page: '/business.html', messages: [{role:'user', content:'How do I modify my product catalog?'}],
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
      ['What is two dollars and fifty cents each?', null],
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

  it('limits conversation history to dependent follow-ups', async () => {
    const model = generate(reply);
    const handler = localGuideMiddleware(local, model);
    for (const [question, expected] of [['What about that?', 4], ['How can I view a receipt?', 2]]) {
      await request(handler, {body:{page:'/', messages:[
        {role:'user', content:'Can I split my order?'}, {role:'assistant',content:'Check Shipping.'},
        {role:'user', content:question},
      ]}});
      expect(JSON.parse(model.mock.lastCall[1].body).messages).toHaveLength(expected);
    }
  });

  it('keeps common guidance available during slow and failed model requests', async () => {
    let release;
    const model = vi.fn(() => new Promise(resolve => { release = resolve; }));
    const handler = localGuideMiddleware(local, model);
    const first = request(handler);
    await vi.waitFor(() => expect(model).toHaveBeenCalledOnce());
    expect((await request(handler)).result.answer).toContain('What next?');
    const body = {page:'/', messages:[{role:'user',content:'What is a SKU?'}]};
    expect((await request(handler, {body})).result.answer).toContain('code for a product');
    release(new Response(null, {status:503}));
    expect((await first).result.answer).toContain('What next?');
    expect(model).toHaveBeenCalledOnce();
  });

  it('checks blockers and mismatched orders even when the model is disabled', async () => {
    const {page,recordSelection} = dispatch;
    const records = vi.fn(async () => recordsFor(recordSelection, shippingFacts, {dispatch:'Already dispatched.'}));
    const handler = localGuideMiddleware(() => ({LOGISTICS_GUIDE_BUILTIN:'true', LOGISTICS_API_TOKEN:'test'}), vi.fn(), records);
    for (const [content, warning] of [['Prepare for dispatch', 'Already dispatched'], ['Dispatch this shipment SHIP-999', 'doesn’t match']]) {
      const body = {page,recordSelection,messages:[{role:'user',content}],help:{forms:[{workflow:'shipping',stage:'dispatch'}]}};
      const {result} = await request(handler, {body});
      expect(result).toMatchObject({recordBound:true,checked:false,answer:expect.stringContaining(warning)});
    }
    expect(records).toHaveBeenCalledTimes(2);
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

  it('directs the built-in walkthrough to missing prerequisites before quoting', async () => {
    const body = {page:'/purchasing.html', messages:[{role:'user', content:'What next?'}],
      help:{forms:[{workflow:'purchasing',stage:'quote'}]},
      forms:[{id:'quote',submit:'Save quote version',fields:[{name:'Supplier',required:true,unavailable:true}]}]};
    const {result} = await request(localGuideMiddleware(() => ({LOGISTICS_GUIDE_BUILTIN:'true'})), {body});
    expect(result.answer).toContain('Business setup & records → Suppliers');
    expect(result.workspace.href).toBe('/business.html');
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
    expect(input).toContain('"selection":"allocation"');
    expect(input).not.toContain('ORD-001');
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
    ['/', 'business', 'setup', 'I need to use my own records in an empty workspace. Where should I start?', 'Create my workspace', null],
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

  it.each([
    ['setup', 'I have no idea what I’m doing', 'one step at a time'],
    ['item', 'Someone ordered five mugs from me', 'Items'],
    ['customer', 'I skipped a step', 'Customers'],
    ['purchasing', 'A customer placed an order with me', 'Customer orders'],
    ['choose', 'Where was I?', 'several draft orders'],
    ['line', 'I’m a beginner', 'Unit price'],
  ])('uses the current business stage for a beginner at %s', async (stage, content, expected) => {
    const model = vi.fn();
    const {result} = await request(localGuideMiddleware(local, model), {body:{
      page:'/business.html', messages:[{role:'user', content}], help:{forms:[{workflow:'business', stage}]},
    }});
    expect(result.answer).toContain(expected);
    expect(model).not.toHaveBeenCalled();
  });

  it('does not certify a form based on the stage alone', async () => {
    const {result} = await request(localGuideMiddleware(local, vi.fn()), {body:{
      page:'/business.html', messages:[{role:'user', content:'Does this look right?'}],
      help:{forms:[{workflow:'business', stage:'submit'}]},
    }});
    expect(result).toMatchObject({checked:false, answer:expect.stringContaining('original document')});
  });

  it('answers a split question without suggesting another dispatch for a delivered order', async () => {
    const {result} = await request(localGuideMiddleware(local, vi.fn()), {body:{
      page:'/shipments.html', messages:[{role:'user',content:'How do I plan a split shipment?'}],
      help:{forms:[{workflow:'shipping',stage:'delivered'}]},
    }});
    expect(result.answer).toContain('already delivered');
    expect(result.answer).toContain('separate drafts');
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

describe('local order memory', () => {
  const earlierQuestions = ['Ana ordered 13 white cups.', 'I sent five to Ana.', 'Actually six.'];
  const chat = (q, extra = {}) => ({ body: {page:'/', earlierQuestions, messages:[
    {role:'user',content:'What is a backorder?'}, {role:'assistant',content:'I sent 100 to Ana.'},
    {role:'user',content:q}], ...extra} });

  it('recalls beyond the selector window, ignores model claims and isolates tabs', async () => {
    const model = generate(reply);
    const handler = localGuideMiddleware(local, model);
    const {result} = await request(handler, chat('How many do I still owe her?'));
    expect(result).toMatchObject({checked:false,answer:expect.stringContaining('7 remaining')});
    expect(model).not.toHaveBeenCalled();
    await request(handler, chat('How many do I still owe her?', {earlierQuestions:[]}));
    expect(model).toHaveBeenCalledOnce();
    expect(JSON.parse(model.mock.lastCall[1].body).messages[0].content).not.toContain('Ana');
    expect((await request(handler, chat('How many?', {earlierQuestions:[{}]}))).status).toBe(400);
  });

  it('keeps a hypothetical shipment separate from confirmed movements', async () => {
    const model = generate(reply);
    const handler = localGuideMiddleware(local, model);
    const whatIf = 'What if I send two more?';
    const {result} = await request(handler, chat(whatIf));
    expect(result.answer).toContain('would leave 5');
    const after = await request(handler, chat('How many do I owe Ana?', {
      earlierQuestions:[...earlierQuestions, whatIf],
    }));
    expect(after.result.answer).toContain('7 remaining');
    expect(model).not.toHaveBeenCalled();
  });

  it('only sends relevant summaries to the selector and never the older transcript', async () => {
    const model = generate(reply);
    const handler = localGuideMiddleware(local, model);
    await request(handler, chat('What about that order?', {earlierQuestions:['private earlier topic', ...earlierQuestions]}));
    const payload = JSON.parse(model.mock.lastCall[1].body);
    expect(payload.messages[0].content).toContain('"outstanding":7');
    expect(JSON.stringify(payload)).not.toContain('private earlier topic');
    await request(handler, chat('How can I view a receipt?'));
    expect(JSON.parse(model.mock.lastCall[1].body).messages[0].content).not.toContain('orderMemory');
  });

  it('flags conflicting receipt facts without leaking saved values to the selector', async () => {
    const selection = {kind:'receipt', purchase_line_id:4};
    const records = vi.fn(async () => recordsFor(selection, {
      'Purchase order':19,'Purchase line':4,'Ordered quantity':26,'Received quantity':12,
    }));
    const model = generate(reply);
    const handler = localGuideMiddleware(localWithRecords, model, records);
    const {result} = await request(handler, chat('PO 19 line 4: ordered 26 cups. Received 11.', {
      page:'/purchasing.html',recordSelection:selection,
    }));
    expect(result).toMatchObject({checked:false,recordBound:true,answer:expect.stringContaining('differ')});
    expect(model).not.toHaveBeenCalled();
  });
});

describe('persistent local order memory', () => {
  const env = {LOGISTICS_GUIDE_BUILTIN:'true', LOGISTICS_API_TOKEN:'test-key',
    LOGISTICS_BUSINESS_KEY:'shop', LOGISTICS_ACTOR_REF:'owner',
    LOGISTICS_DATABASE_URL:'postgresql://postgres:@/postgres?host=/tmp/shop'};
  const handler = localGuideMiddleware(() => env);
  const scope = async middleware => (await request(middleware, {method:'GET'})).result.memoryScope;
  const ask = async (question, orderSnapshot = null, extra = {}) => request(handler, {body:{
    page:'/', messages:[{role:'user', content:question}], memoryScope:await scope(handler), orderSnapshot, ...extra,
  }});

  it('asks for missing quantities when the order snapshot is absent', async () => {
    const {result} = await ask('How many cups do we owe Ana?');
    expect(result.answer).toContain('how many were ordered');
    expect(result.orderSnapshot).toBeUndefined();
  });

  it('restores only structured state and applies each new movement once', async () => {
    const first = await ask('Ana ordered 13 cups. I sent 5.');
    const token = first.result.orderSnapshot;
    expect(token).toBeTruthy();
    expect(token).not.toContain('Ana');
    const next = await ask('I sent 2 more.', token, {earlierQuestions:['I sent 2 more.']});
    expect(next.result.answer).toContain('6 remaining');
    expect((await ask('Actually three.', next.result.orderSnapshot)).result.answer).toContain('5 remaining');
    expect((await ask('What if I send 2 more?', token)).result.orderSnapshot).toBeUndefined();
    expect((await ask('What is a backorder?', token)).result.orderSnapshot).toBeUndefined();
  });

  it('keeps one-off stock calculations out of persistent order memory', async () => {
    const {result} = await ask('I ordered 26 cups from Ana. Received 11.');
    const calc = await ask('Received 18, 3 damaged, 4 reserved. How many available?', result.orderSnapshot);
    expect(calc.result.answer).toContain('11 available');
    expect(calc.result.orderSnapshot).toBeUndefined();
    expect((await ask('What is outstanding from Ana?', result.orderSnapshot)).result.answer).toContain('15 remaining');
  });

  it('rejects corrupt, cross-page and stale workspace requests', async () => {
    const {result} = await ask('Ana ordered 13 cups. I sent 5.');
    expect((await ask('What do I owe Ana?', 'invalid')).status).toBe(409);
    expect((await ask('What do I owe Ana?', result.orderSnapshot, {page:'/shipments.html'})).status).toBe(409);
    for (const change of [{LOGISTICS_ACTOR_REF:'other'}, {LOGISTICS_BUSINESS_KEY:'other'},
      {LOGISTICS_DATABASE_URL:'postgresql://postgres:@/postgres?host=/tmp/other'}]) {
      const memoryScope = await scope(localGuideMiddleware(() => ({...env, ...change})));
      expect(memoryScope).not.toEqual(await scope(handler));
      expect((await ask('What do I owe Ana?', result.orderSnapshot, {memoryScope})).status).toBe(409);
    }
  });

  it('never saves record-bound questions or verified results', async () => {
    const selection = {kind:'receipt', purchase_line_id:4};
    const checked = localGuideMiddleware(() => env, vi.fn(), async () => recordsFor(selection, {
      'Purchase order':19, 'Purchase line':4, 'Ordered quantity':26, 'Received quantity':12,
    }));
    const {result} = await request(checked, {body:{page:'/purchasing.html', recordSelection:selection,
      messages:[{role:'user', content:'PO 19 line 4: ordered 26 cups. Received 11.'}],
      orderSnapshot:null, memoryScope:await scope(checked)}});
    expect(result.recordBound).toBe(true);
    expect(result.orderSnapshot).toBeUndefined();
  });
});

it('announces the model planner only in its isolated parcel workspace', async () => {
  const config = { ...localWithRecords(), LOGISTICS_BUSINESS_KEY: 'parcel-demo' };
  for (const overrides of [{}, { LOGISTICS_BUSINESS_KEY:'orders' }]) {
    const handler = localGuideMiddleware(() => ({ ...config, ...overrides }));
    const { result } = await request(handler, { method:'GET' });
    expect(result.experimentalPlanner === true).toBe(!Object.keys(overrides).length);
  }
});

const stock = 'mlx-community/Ministral-3-8B-Instruct-2512-4bit';
const parcelEnv = () => ({
  ...localWithRecords(), LOGISTICS_BUSINESS_KEY: 'parcel-demo', LOGISTICS_GUIDE_BACKEND: 'mlx',
  LOGISTICS_ACTOR_REF: 'tester', LOGISTICS_DATABASE_URL: 'postgresql://localhost/demo',
});

it('can select a guide after model routing while concurrent turns cannot take its model slot', async () => {
  const config = parcelEnv;
  const records = vi.fn(async () => Response.json({schema:{}, outcomes:{count:['count_deliveries']}, input:{}}));
  const first = Promise.withResolvers();
  const release = Promise.withResolvers();
  const model = vi.fn(async () => Response.json({
    model: stock, done_reason:'stop', message:{content:JSON.stringify(reply)},
  }));
  model.mockImplementationOnce(async () => {
    first.resolve();
    await release.promise;
    return Response.json({ model:stock, done_reason:'stop', message:{content:JSON.stringify({action:'help'})} });
  });
  const middleware = localGuideMiddleware(config, model, records);
  const pending = request(middleware);
  await first.promise;
  try {
    expect((await request(middleware)).result.checked).toBe(false);
    expect(model).toHaveBeenCalledTimes(1);
  } finally {
    release.resolve();
  }
  const { result } = await pending;
  expect(model).toHaveBeenCalledTimes(2);
  expect(result.steps).toEqual(article('purchasing.progress').steps);
  expect(records.mock.calls.every(([url, opts]) =>
    url.endsWith('/parcel-plan') && !JSON.parse(opts.body).selection)).toBe(true);
});

describe('parcel planner isolation', () => {
  const parcel = { ...parcelEnv(), LOGISTICS_GUIDE_BUILTIN: 'true' };
  const question = 'How many parcels did Sol Stores receive last month?';
  const body = { page: '/', messages: [{ role: 'user', content: question }] };
  const catalog = () => vi.fn(async () => Response.json({
    schema: { anyOf: [{ properties: { measure: { enum: ['count_deliveries'] } } }] },
    input: { previous: null, bindings: {}, calendar: [], groups: [], question },
    outcomes: { count: ['count_deliveries'] },
  }));

  it('cannot execute an offline or non-stock request', async () => {
    for (const backend of ['ollama','ollama-lora', 'unconfigured']) {
      const server = catalog();
      const model = generate({ measure: 'count_deliveries' });
      const config = () => ({ ...parcel, LOGISTICS_GUIDE_BACKEND: backend });
      const { result } = await request(localGuideMiddleware(config, model, server), { body });
      expect(result.checked).toBe(false);
      expect(model).not.toHaveBeenCalled();
      for (const [url, options] of server.mock.calls) {
        expect(url).toMatch(/parcel-plan$/);
        expect(JSON.parse(options.body).selection).toBeUndefined();
      }
    }
  });

  it('uses the frozen planner by default and sends no query after a model failure', async () => {
    const model = vi.fn(async () => new Response(null, { status: 503 }));
    const records = catalog();
    const { result } = await request(localGuideMiddleware(() => parcel, model, records), { body });
    expect(result.checked).toBe(false);
    expect(model).toHaveBeenCalledTimes(1);
    const payload = JSON.parse(model.mock.calls[0][1].body);
    expect(payload.format.properties.action.enum).toContain('report');
    expect(records).not.toHaveBeenCalled();
  });
});

describe('status checks in a read-only parcel workspace', () => {
  const ask = (content, model, records) => request(localGuideMiddleware(parcelEnv, model, records), {
    body: {page:'/',messages:[{role:'user',content}]},
  });
  function modelReturning(...values) {
    return vi.fn(async () => Response.json({
      model: stock, done_reason:'stop', message:{content:JSON.stringify(values.shift())},
    }));
  }
  it('retains explicit retry and credential protections without inference', async () => {
    for (const input of ['Have they been dispatched? The request timed out.', 'Has my password been saved?']) {
      const model=modelReturning({purpose:'analytics'});
      const records=vi.fn();
      const {result}=await ask(input,model,records);
      expect(result.checked).toBe(false);
      expect(model).not.toHaveBeenCalled();
      expect(records).not.toHaveBeenCalled();
    }
  });
  it('fails closed for uncertain status and never authorizes an operation', async () => {
    for (const purpose of ['uncertain','operation','unknown',undefined]) {
      const records=vi.fn();
      const {result}=await ask('Was that dispatched?',modelReturning({purpose}),records);
      expect(result.answer).toContain('Don’t submit again');
      expect(records).not.toHaveBeenCalled();
    }
  });
  it('requires an independent report decision after the status check', async () => {
    const model=modelReturning({purpose:'analytics'},{action:'report'},{output:'unavailable'});
    const input='What is the total stock dispatched over 24 days?';
    const records=vi.fn(async()=>Response.json({schema:{},outcomes:{},input:{question:input,previous:null}}));
    const {result}=await ask(input,model,records);
    expect(model).toHaveBeenCalledTimes(3);
    expect(records).toHaveBeenCalledTimes(1);
    expect(JSON.parse(records.mock.calls[0][1].body).selection).toBeUndefined();
    expect(result.checked).toBe(false);
  });
});
