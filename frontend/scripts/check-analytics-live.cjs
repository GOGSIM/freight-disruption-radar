const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const output = process.env.ANALYTICS_SCREENSHOT_DIR || '/tmp/fdr-live';
const origin = new URL(process.env.FDR_TEST_ORIGIN || 'http://127.0.0.1:18868').origin;
fs.mkdirSync(output,{recursive:true});
(async()=>{
  const browser=await chromium.launch({headless:true,...(process.env.CHROMIUM_EXECUTABLE?{executablePath:process.env.CHROMIUM_EXECUTABLE}:{}),args:['--use-angle=swiftshader','--enable-unsafe-swiftshader']});
  try {
    const page=await browser.newPage({viewport:{width:1280,height:900}});
    const posts=[],errors=[],tileStatuses=[];
    page.on('pageerror',e=>errors.push(e.message));
    page.on('request',r=>{if(r.method()==='POST')posts.push(r.url());});
    page.on('response',r=>{if(r.url().startsWith('https://tile.openstreetmap.org/'))tileStatuses.push(r.status());});
    const panel=page.locator('#u-analytics-slot');
    if(process.argv.includes('--before-import')){
      await page.goto(origin+'/?pack=eu-nl-de-be-2024&view=analytics');
      await panel.getByText(/требуется полный bootstrap/).waitFor();
      assert.equal(await page.locator('#u-map-metrics .map-metric').count(),0);
      await panel.getByRole('link',{name:'Инструкция подготовки EU'}).waitFor();
      await page.screenshot({path:output+'/live-eu-409.jpg',quality:80});
      console.log(JSON.stringify({status:'ok',phase:'pre-import',tileStatuses,errors,posts}));
      return;
    }
    await page.goto(origin+'/?pack=dev-mini&view=analytics');
    const period=panel.getByLabel('Период грузов',{exact:true});
    await period.selectOption(await period.locator('option').filter({hasText:'2026-01-01 — 2027-01-01'}).getAttribute('value'));
    await panel.getByRole('button',{name:'Показать снимок'}).click();
    await panel.getByText('Данные загружены.',{exact:true}).waitFor();
    assert.match(await page.locator('#u-map-metrics').innerText(),/150\s000 т/);
    await panel.getByRole('button',{name:'Открыть подробные таблицы'}).click();
    assert.ok((await panel.locator('tbody tr').count())>=1);
    await page.keyboard.press('Escape');
    await page.screenshot({path:output+'/live-demo-db.jpg',quality:80});
    await page.locator('[data-pack="eu-nl-de-be-2024"]').click();
    await panel.getByText('Данные загружены.',{exact:true}).waitFor();
    assert.match(await page.locator('#u-map-metrics').innerText(),/44\s000 т/);
    await panel.getByLabel('Товар',{exact:true}).selectOption('food');
    assert.match(await page.locator('#u-map-metrics').innerText(),/13\s000 т/);
    assert.match(await page.locator('#u-map-metrics').innerText(),/Нет данных/);
    await panel.getByRole('button',{name:'Открыть подробные таблицы'}).click();
    const foodTable=await panel.locator('tbody').innerText();
    assert.match(foodTable,/13\s000/);
    await panel.getByLabel('Таблица',{exact:true}).selectOption('events');
    assert.equal(await panel.locator('tbody tr').count(),3);
    await page.keyboard.press('Escape');
    await page.waitForFunction(()=>document.querySelector('#u-map').dataset.roadsState==='ready',{},{timeout:60000});
    await page.screenshot({path:output+'/live-eu-analytics.jpg',quality:80});
    await page.setViewportSize({width:390,height:900});
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    await page.screenshot({path:output+'/live-eu-390.jpg',quality:80});
    assert.equal(await page.locator('canvas.maplibregl-canvas').count(),1);
    assert.deepEqual(errors,[]);
    assert.deepEqual(posts,[]);
    console.log(JSON.stringify({status:'ok',phase:'post-import',demoTonnes:150000,euTonnes:44000,euFoodTonnes:13000,euEvents:3,tilesOk:tileStatuses.filter(n=>n===200).length,tileStatuses:[...new Set(tileStatuses)],errors,posts}));
  } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
