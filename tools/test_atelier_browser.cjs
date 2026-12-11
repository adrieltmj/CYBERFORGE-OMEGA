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
   const response=await page.goto(base+'/atelier');
   assert.ok(response.ok());
   await page.locator('#productVersion').filter({hasText:'1.0.0-rc.1'}).waitFor({state:'visible'});
   const csp=response.headers()['content-security-policy'];
   assert.ok(csp.includes("script-src 'unsafe-inline'"));
   assert.ok(!csp.includes("'unsafe-eval'"),'Do not weaken production CSP to make tests pass');
   await page.getByRole('button',{name:'Charger les compétences'}).click();
   await page.locator('#skill:enabled').waitFor({state:'visible'});
   assert.equal(await page.locator('#skill option').count(),13);
   assert.equal(await page.locator('#execute').isDisabled(),true);
   await page.locator('#skill').selectOption({label:'Encadrer une racine carrée'});
   await page.getByRole('button',{name:'Préparer le plan'}).click();
   await page.locator('#execute:enabled').waitFor({state:'visible'});
   await page.locator('#parameter-value').fill('"3"');
   assert.equal(await page.locator('#execute').isDisabled(),true);
   await page.getByRole('button',{name:'Ressources',exact:true}).click();
   await page.getByRole('button',{name:'Actualiser le diagnostic'}).click();
   await page.locator('#resourceMetrics .metric').first().waitFor({state:'visible'});
   assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),true);
   await page.getByRole('button',{name:'Tâches',exact:true}).click();
   await page.getByRole('button',{name:'Actualiser la file'}).click();
   await page.locator('#queueMetrics .metric').first().waitFor({state:'visible'});
   await page.getByRole('button',{name:'Échanges',exact:true}).click();
   await page.locator('#csvMode').selectOption('numeric');
   await page.locator('#csvPreview').click();
   await page.locator('#csvRows tr').nth(1).waitFor({state:'visible'});
   assert.equal(await page.locator('#csvRows tr').count(),2);
   assert.equal(await page.locator('#csvRows tr').first().textContent(),'12');
   assert.equal(await page.locator('#bundleImport').isDisabled(),true);
   assert.deepEqual(errors,[]);
   await page.close();
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
