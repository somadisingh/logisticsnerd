// Run against the temporary demo. A fresh browser context keeps each exchange independent.
import assert from 'node:assert/strict';
import { mkdir } from 'node:fs/promises';
import { join } from 'node:path';
import { chromium } from 'playwright';

const output = process.argv[2] ?? '.local/parcel-screenshots';
const cases = [
  ['01-customer-delay', 'For customer Sol Stores, how many hours late were shipments last month? What fraction of total transit time was delay?', /Sol Stores.*late deliveries[\s\S]*fraction.*%/],
  ['02-shipper-delay', 'Show the total delay for shipper Atlas Supply over the last 30 days, in hours and as a fraction of total transit time.', /Atlas Supply.*late deliveries[\s\S]*fraction.*%/],
  ['03-warehouse-flow', 'How many units entered warehouse SP01 over the last 30 days? How many left?', /SP01 received \d+ units and shipped \d+ units/],
  ['04-freight-estimate', 'How much does it cost to ship a 1 kg item with a volume of 10 liters to Rio de Janeiro?', /Rio de Janeiro.*BRL.*similar parcels/],
  ['05-carrier-reliability', 'Over the last 90 days, which carriers reliably delivered from warehouse IB01 to Belo Horizonte within 14 days?', /IB01 to Belo Horizonte[\s\S]*\d+\/\d+.*%/],
];
await mkdir(output, {recursive:true});
const browser = await chromium.launch();
try {
  for (const [file, question, expected] of cases) {
    const page = await browser.newPage({ viewport:{width:1320, height:692}, deviceScaleFactor:3 });
    await page.goto('http://127.0.0.1:5187/');
    await page.getByRole('button', { name:'Ask LogisticsNerd' }).click();
    await page.getByLabel('Parcel demo questions').waitFor();
    const input = page.getByLabel('Your question');
    const pending = page.waitForResponse(r => r.request().method() === 'POST' && r.url().endsWith('/internal/local-guide'), {timeout:45000});
    await input.fill(question);
    await input.press('Enter');
    const reply = await (await pending).json();
    assert.ok(reply.generationMs && reply.checkedLabel === 'Parcel demo');
    const panel = page.getByRole('dialog');
    await panel.locator('.shipping-chat-wait').waitFor({state:'detached'});
    assert.equal(await panel.locator('.shipping-chat-message.user p').innerText(), question);
    const answer = await panel.locator('.shipping-chat-message.assistant p').innerText();
    console.log(file, reply.generationMs, answer);
    assert.match(answer, expected);
    await page.evaluate(() => document.fonts.ready);
    const history = panel.locator('.shipping-chat-history');
    assert.ok(await history.evaluate(el => el.scrollHeight <= el.clientHeight), 'Conversation overflow');
    assert.ok(await panel.locator('.shipping-chat-controls').evaluate(el => el.scrollHeight <= el.clientHeight));
    await panel.screenshot({path:join(output,file+'.png'), animations:'disabled',caret:'hide'});
    await page.close();
  }
} finally { await browser.close(); }
