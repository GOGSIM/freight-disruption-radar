// Read-only test through a local shell and its real routing backend.
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert = require('node:assert/strict');
const origin = new URL(process.env.FDR_TEST_ORIGIN || 'http://127.0.0.1:18868').origin;

(async () => {
  const browser = await chromium.launch({
    headless:true,
    ...(process.env.CHROMIUM_EXECUTABLE ? {executablePath:process.env.CHROMIUM_EXECUTABLE} : {}),
    args:['--use-angle=swiftshader','--enable-unsafe-swiftshader'],
  });
  try {
    const page = await browser.newPage({viewport:{width:1280,height:900}});
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.goto(origin+'/?pack=dev-mini&view=route');
    await page.locator('[data-legend="demoNodes"]').waitFor();
    await page.locator('#u-demo-example').click();
    const route = page.waitForResponse(r => r.url().endsWith('/routes/compare-diagnostics'));
    await page.locator('#u-calculate').click();
    assert.equal((await route).status(), 200);
    await page.locator('#u-route-results .route-card').first().waitFor();
    assert.match(await page.locator('#u-route-results').innerText(), /3\s?000|3 км/);
    const values = {
      'origin-lat':'29.769131994115043', 'origin-lon':'-95.38543786668535',
      'destination-lat':'29.755447257775813', 'destination-lon':'-95.36125785612407',
    };
    for (const [field, value] of Object.entries(values)) await page.locator('#u-'+field).fill(value);
    const refused = page.waitForResponse(r => r.url().endsWith('/route-endpoints/resolve'));
    await page.locator('#u-calculate').click();
    assert.equal((await refused).status(), 422);
    await page.locator('#u-origin-status').getByText(/Ближайший узел/).waitFor();
    await page.locator('#u-destination-status').getByText(/Ближайший узел/).waitFor();
    assert.match(await page.locator('#u-origin-status').innerText(), /533[,\.]67|534/);
    assert.match(await page.locator('#u-destination-status').innerText(), /617[,\.]76|618/);
    assert.equal(await page.locator('#u-route-results .route-card').count(), 0);
    assert.deepEqual(errors, []);
    if (process.env.ANALYTICS_SCREENSHOT_DIR) {
      await page.screenshot({path:process.env.ANALYTICS_SCREENSHOT_DIR+'/demo-rejected.jpg',quality:80});
    }
    console.log('PASS: Demo terminals route; both points beyond 500 m stay rejected, nearest nodes and distances visible');
  } finally {
    await browser.close();
  }
})().catch(error => {console.error(error);process.exitCode=1;});
