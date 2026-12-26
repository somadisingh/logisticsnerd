import assert from 'node:assert/strict';
import { chromium } from 'playwright';

assert.equal(process.env.LOGISTICS_BUSINESS_KEY, 'parcel-demo');
const cases = [
  [
    'Show the delay for customer Sol Stores over the last month in aggregate hours and as a fraction of total shipment hours.',
    /Sol Stores.*hours.*fraction.*%/,
  ],
  [
    'Show the delay for shipper Atlas Supply over the last 30 days in aggregate hours and in fractional number of hours.',
    /Atlas Supply.*hours.*fraction.*%/,
  ],
  [
    'How many goods entered warehouse SP01 in the past 30 days? How many left?',
    /SP01 received \d+ units and shipped \d+ units/,
  ],
  [
    'How much does it cost to ship an item weighing 1 kg with a volume of 10 L to Rio de Janeiro?',
    /Rio de Janeiro.*BRL \d+\.\d{2}.*similar parcels/,
  ],
  [
    'Which carriers have been reliable in delivering goods within 7 days from warehouse SP01 to Rio de Janeiro?',
    /SP01 to Rio de Janeiro.*168 hours[\s\S]*\d+\/\d+.*%/,
  ],
];
const browser = await chromium.launch();
try {
  const page = await browser.newPage();
  await page.goto('http://127.0.0.1:5187/');
  await page.getByRole('button', { name: 'Ask LogisticsNerd' }).click();
  const input = page.getByLabel('Your question');
  const examples = page.getByLabel('Parcel demo questions');
  assert.equal(await examples.locator('option').count(), 6);
  await examples.selectOption({ label: 'Shipper delay' });
  assert.match(await input.inputValue(), /Atlas Supply/);
  assert.equal(
    (await page.locator('#shipping-chat-status').innerText()).includes('Experimental planner'),
    true,
  );
  assert.match(await page.locator('[data-welcome-copy]').innerText(), /Check the measure, dates and filters/);
  const failed = [];
  let checked = 0;
  async function check(question, expected, source = 'Parcel demo', verified = true) {
    checked += 1;
    const pending = page.waitForResponse(
      (r) => r.request().method() === 'POST' && r.url().endsWith('/internal/local-guide'),
      { timeout: 45000 },
    );
    await input.fill(question);
    await input.press('Enter');
    const response = await pending;
    const reply = await response.json();
    await page.locator('.shipping-chat-wait').waitFor({ state: 'detached' });
    const text = await page.locator('.shipping-chat-message.assistant').last().innerText();
    console.log(question, '\n', text, '\nModel ms', reply.generationMs);
    if (
      !response.ok() ||
      reply.checked !== verified ||
      reply.checkedLabel !== source ||
      !expected.test(text.replace(/\s+/g, ' ')) ||
      (process.env.LOGISTICS_GUIDE_OLLAMA_PORT && !reply.generationMs)
    ) {
      failed.push(question);
    }
  }
  for (const [question, expected] of cases) await check(question, expected);
  for (let i = 0; i < cases.length; i++) {
    await examples.selectOption({ index: i + 1 });
    await check(await input.inputValue(), cases[i][1]);
  }
  await check(
    'Which carriers delivered from IB01 to Belo Horizonte within 14 days over the last 90 days?',
    /IB01 to Belo Horizonte.*336 hours[\s\S]*\d+\/\d+.*%/,
  );
  await check(
    'How many units came into IB01 and how many went out last week?',
    /IB01 received \d+ units and shipped \d+ units/,
  );
  await check(
    'How many distinct carriers are there?',
    /Distinct carriers\s+3\s+Deliveries/,
    'Parcel demo · SQL',
  );
  await check('Count shipments by warehouse.', /Deliveries by warehouse.*IB01.*SP01/, 'Parcel demo · SQL');
  const aggregate = 'Parcel demo · SQL';
  await check('What was the customer delay last month?', /Which customer/, 'Parcel demo', false);
  await check('Sol Stores', /Sol Stores.*hours late.*fraction/);
  await check('Only those above 5 kg', /Sol Stores.*hours late.*weight > 5 kg/);
  await check('Actually, over 2 kg instead.', /Sol Stores.*weight > 2 kg/);
  await check(
    'How many parcels were dispatched by warehouse last week?',
    /Parcels shipped by warehouse.*Dispatches/,
    aggregate,
  );
  await check(
    'Count distinct customers by shipper.',
    /Distinct customers by shipper.*Atlas Supply/,
    aggregate,
  );
  await check('Count distinct shippers by customer.', /Distinct shippers by customer.*Sol Stores/, aggregate);
  await check('Median freight by customer.', /Median freight by customer.*BRL.*Sol Stores/, aggregate);
  await check('Count dispatched parcels above 2 kg.', /weight filter/, 'Parcel demo', false);
  await check('How many lost shipments to Rio de Janeiro?', /verify all/, 'Parcel demo', false);
  console.log(JSON.stringify({ checked, passed: checked - failed.length, failed }));
  assert.deepEqual(failed, []);
} finally {
  await browser.close();
}
