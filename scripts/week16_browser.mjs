import assert from 'node:assert/strict';
import {readFile, mkdir, writeFile, rm} from 'node:fs/promises';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';

const report = JSON.parse(await readFile(process.argv[2], 'utf8'));
assert.equal(report.status, 'ok');
assert.equal(report.database_checked, true);
const frontend = process.env.W16_FRONTEND_URL || 'http://localhost:8080';
const api = process.env.W16_API_URL || 'http://localhost:8000';
const output = resolve(process.env.W16_BROWSER_OUTPUT || 'data/processed/week16-browser');
await mkdir(output, {recursive: true});
await rm(`${output}/report.json`, {force: true});
const {chromium} = await import(process.env.W16_PLAYWRIGHT_MODULE
  ? pathToFileURL(resolve(process.env.W16_PLAYWRIGHT_MODULE)).href : 'playwright');
const browser = await chromium.launch({headless: true, args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader']});
const errors = [];
const results = [];
try {
  const page = await browser.newPage();
  page.on('pageerror', error => errors.push(error.message));
  const response = await page.request.get(`${api}/api/v1/exposure/options`);
  assert.ok(response.ok());
  const options = await response.json();
  const q = report.mvp.query;
  const period = options.freight_periods.findIndex(p =>
    String(p.freight_release_id) === q.freight_release_id &&
    p.period_start === q.period_start && p.period_end === q.period_end);
  assert.ok(period >= 0);
  const number = async selector => Number((await page.locator(selector).innerText()).replace(/[^\d.,-]/g, '').replace(',', '.'));
  const assertNoOverflow = async name => {
    const {scrollWidth, viewportWidth} = await page.evaluate(() => ({
      scrollWidth: document.documentElement.scrollWidth,
      viewportWidth: window.innerWidth,
    }));
    assert.ok(scrollWidth <= viewportWidth,
      `${name}: page width ${scrollWidth}px exceeds viewport ${viewportWidth}px`);
  };
  for (const width of [320, 768, 1280]) {
    await page.setViewportSize({width, height: 900});
    await page.goto(`${frontend}/mvp.html`);
    await page.locator('#runs option').first().waitFor({state: 'attached'});
    await page.selectOption('#runs', q.run_id);
    await page.selectOption('#periods', String(period));
    await page.selectOption('#versions', q.assignment_version);
    await page.click('#show');
    await page.waitForFunction(() => document.querySelector('#status').textContent === 'Данные загружены из БД.');
    await page.waitForFunction(() => document.querySelector('#map-status').textContent === 'Карта готова.');
    assert.equal(await number('#total'), report.mvp.tonnage);
    assert.equal(await number('#exposed'), report.mvp.exposed);
    assert.equal(await number('#affected-count'), report.mvp.affected_edges);
    assert.match(await page.locator('#map-data-note').innerText(), /синтетич/);
    assert.equal(await page.locator('#map canvas').count(), 1);
    await assertNoOverflow('MVP');
    await page.screenshot({path: `${output}/mvp-${width}.png`, fullPage: true});
    await page.goto(`${frontend}/international.html`);
    await page.waitForFunction(() => document.querySelector('#eu-status').dataset.state === 'ready');
    await page.waitForFunction(() => document.querySelector('#eu-map-status').textContent === 'Границы NL/DE и центроиды GDACS.');
    assert.equal(await number('#eu-tonnage'), report.eu.tonnage);
    assert.equal(await page.locator('#eu-value').innerText(), 'Нет данных (NULL)');
    assert.equal(await page.locator('#eu-map canvas').count(), 1);
    for (const id of Object.values(report.eu.release_ids)) {
      assert.ok((await page.locator('#eu-releases').innerText()).includes(String(id)));
    }
    await assertNoOverflow('EU');
    await page.screenshot({path: `${output}/eu-${width}.png`, fullPage: true});
    results.push({width, mvp: 'ok', eu: 'ok'});
  }
  assert.deepEqual(errors, []);
  await writeFile(`${output}/report.json`, JSON.stringify({status: 'ok', checked_at: new Date().toISOString(), browser: browser.version(), freeze_sha256: report.freeze_sha256, results}, null, 2) + '\n', 'utf8');
} finally {
  await browser.close();
}
