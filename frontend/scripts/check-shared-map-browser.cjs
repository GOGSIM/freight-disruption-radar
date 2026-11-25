// Optional browser check: install Playwright separately; run against a built preview.
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const fs=require('node:fs');
const path=require('node:path');
const output=process.env.MAP_SCREENSHOT_DIR || '/tmp/fdr-shared-map';
fs.mkdirSync(output,{recursive:true});
const assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({headless:true,...(process.env.CHROMIUM_EXECUTABLE ? {executablePath:process.env.CHROMIUM_EXECUTABLE} : {}),args:['--use-angle=swiftshader','--enable-unsafe-swiftshader']});
 try {
 const page=await browser.newPage({viewport:{width:1280,height:850}});const errors=[];page.on('pageerror',e=>errors.push(e.message));
 // Force real raster failure: verify rendered overlays remain on neutral fallback.
 await page.route('https://tile.openstreetmap.org/**',r=>r.abort());
 await page.goto(process.env.MAP_PREVIEW_URL || 'http://127.0.0.1:8765/shared-map-preview.html');
 await page.waitForFunction(()=>document.querySelector('#data-status').textContent.includes('Загружено'));
 await page.getByRole('button',{name:'Повторить',exact:true}).waitFor({state:'visible'});
 await page.waitForTimeout(1000);
 assert.equal(await page.locator('canvas.maplibregl-canvas').count(),1);
 assert.ok(await page.getByRole('link',{name:'OpenStreetMap contributors'}).count());
 await page.screenshot({path:path.join(output,'map-desktop.png'),fullPage:true});
 const canvas=page.locator('canvas.maplibregl-canvas');
 const box=await canvas.boundingBox();let opened=false;
 for(const y of [.6,.7,.8]){for(const x of [.35,.5,.65]){await canvas.click({position:{x:box.width*x,y:box.height*y},force:true});if(await page.locator('.fdr-popup').count()){opened=true;break;}}if(opened)break;}
 assert.ok(opened,'a rendered feature opens a popup');
 await page.keyboard.press('Escape');
 await page.getByRole('button',{name:/Кратчайший/}).click();
 assert.equal(await page.getByRole('button',{name:/Кратчайший/}).getAttribute('aria-pressed'),'true');
 await page.getByRole('button',{name:/С учётом риска/}).click();
 assert.equal(await page.getByLabel('Перекрытия',{exact:true}).count(),1);
 assert.equal(await page.getByLabel('Перекрытия',{exact:true}).isVisible(),false);
 await page.getByRole('button',{name:/О данных/}).click();
 await page.getByRole('dialog').waitFor({state:'visible'});await page.getByRole('button',{name:'Закрыть',exact:true}).click();
 const road=page.getByLabel('Дорожная сеть',{exact:true});await road.uncheck();await road.check();
 await page.getByRole('button',{name:/Показать весь маршрут/}).click();
 await page.getByRole('button',{name:'Повторить',exact:true}).click();
 await page.getByRole('button',{name:'Повторить',exact:true}).waitFor({state:'visible'});
 await page.route('**/api/v1/roads?*',r=>r.fulfill({status:503,body:'unavailable'}));
 await page.getByRole('button',{name:'Хьюстон',exact:true}).click();
 await page.waitForFunction(()=>document.querySelector('#data-status').textContent.includes('недоступны'));
 assert.equal(await page.locator('.route-card').count(),0);
 assert.equal(await page.getByLabel('Дорожная сеть',{exact:true}).isVisible(),false);
 assert.equal(await page.getByLabel('Основной маршрут',{exact:true}).isVisible(),false);
 await page.getByRole('button',{name:'Демо',exact:true}).click();
 await page.getByRole('button',{name:/С учётом риска/}).waitFor({state:'visible'});
 for(const width of [768,375]){await page.setViewportSize({width,height:900});await page.waitForTimeout(300);assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));await page.screenshot({path:path.join(output,`map-${width}.png`),fullPage:true});}
 assert.deepEqual(errors,[]);console.log('PASS: actual MapLibre canvas, tile fallback/retry, controls/popup/attribution, desktop/tablet/mobile overflow, no page exceptions');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exit(1)});
