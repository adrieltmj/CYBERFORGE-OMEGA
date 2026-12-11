// Standalone Playwright acceptance suite; run against an explicitly launched local OMEGA.
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
(async()=>{
 const base=process.env.OMEGA_TEST_URL;
 if(!/^http:\/\/127\.0\.0\.1:\d+$/.test(base||''))throw Error('Set OMEGA_TEST_URL to an isolated local test server');
 const browser=await chromium.launch();
 try{
  for(const viewport of [{width:1366,height:768},{width:800,height:1280},{width:390,height:844}]){
   const page=await browser.newPage({viewport,hasTouch:viewport.width<1000});
   const errors=[];page.on('pageerror',e=>errors.push(e.message));
   await page.goto(base+'/atelier');
   await page.getByRole('button',{name:'Charger les compétences'}).click();
   await page.waitForFunction(()=>document.querySelector('#skill').options.length===13);
   assert.equal(await page.locator('#execute').isDisabled(),true);
   await page.locator('#skill').selectOption({label:'Encadrer une racine carrée'});
   await page.getByRole('button',{name:'Préparer le plan'}).click();
   await page.waitForFunction(()=>!document.querySelector('#execute').disabled);
   await page.locator('#parameter-value').fill('"3"');
   assert.equal(await page.locator('#execute').isDisabled(),true);
   await page.getByRole('button',{name:'Ressources',exact:true}).click();
   await page.getByRole('button',{name:'Actualiser le diagnostic'}).click();
   await page.waitForFunction(()=>document.querySelector('#resourceMetrics').children.length>0);
   assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),true);
   await page.getByRole('button',{name:'Tâches',exact:true}).click();
   await page.getByRole('button',{name:'Actualiser la file'}).click();
   await page.waitForFunction(()=>document.querySelector('#queueMetrics').children.length>0);
   await page.getByRole('button',{name:'Échanges',exact:true}).click();
   await page.locator('#csvMode').selectOption('numeric');
   await page.locator('#csvPreview').click();
   await page.waitForFunction(()=>document.querySelector('#csvRows').children.length===2);
   assert.equal(await page.locator('#csvRows tr').first().textContent(),'12');
   assert.equal(await page.locator('#bundleImport').isDisabled(),true);
   assert.deepEqual(errors,[]);
   await page.close();
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
