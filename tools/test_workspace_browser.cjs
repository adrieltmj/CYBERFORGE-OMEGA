const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const { spawn } = require('node:child_process');
const { mkdtempSync, rmSync } = require('node:fs');
const { tmpdir } = require('node:os');
const path = require('node:path');

async function main() {
  const dir = mkdtempSync(path.join(tmpdir(),'omega-ui-'));
  const server = spawn('python',['-u','-c',
    'from omega_control import create_server; import sys; from pathlib import Path; s=create_server(0,Path(sys.argv[1])); print(s.server_port,flush=True); s.serve_forever()',
    path.join(dir,'db')],{cwd:path.resolve('python'),stdio:['ignore','pipe','inherit']});
  let browser;
  try {
    const port=await new Promise((resolve,reject)=>{
      let buffer=''; const timer=setTimeout(()=>reject(Error('server startup timed out')),15000);
      server.once('error',e=>{clearTimeout(timer);reject(e)});
      server.once('exit',c=>{clearTimeout(timer);reject(Error('server exited '+c))});
      server.stdout.on('data',chunk=>{buffer+=chunk;const m=buffer.match(/^([0-9]+)\r?\n/);if(m){clearTimeout(timer);resolve(Number(m[1]))}});
    });
    browser=await chromium.launch({headless:true});
    const page=await browser.newPage({viewport:{width:1440,height:1000}});
    const errors=[];page.on('pageerror',e=>errors.push(e.message));
    const url='http://127.0.0.1:'+port;
    await page.goto(url+'/workbench#experiences');
    const plan=page.locator('#plan').locator('xpath=ancestor::section[1]');
    const menu=page.locator('.ow-toolbar select');
    await menu.waitFor();
    await page.locator('#plan').fill('[{"id":"keep","operation":"describe","parameters":{"values":[1,2]}}]');
    await plan.getByRole('button',{name:'Réduire',exact:true}).click();
    assert.equal(await page.locator('#plan').isVisible(),false);
    await plan.getByRole('button',{name:'Développer',exact:true}).click();
    assert.equal(await page.locator('#plan').isVisible(),true);
    await plan.getByRole('button',{name:'Agrandir',exact:true}).click();
    assert.equal(await plan.evaluate(e=>e.classList.contains('ow-maximized')),true);
    await page.keyboard.press('Escape');
    assert.equal(await plan.evaluate(e=>e.classList.contains('ow-maximized')),false);
    const grip=plan.locator('.ow-grip');
    await grip.focus();await page.keyboard.press('ArrowDown');
    assert.match(await plan.evaluate(e=>e.style.height),/^\d+px$/);
    await plan.getByRole('button',{name:'Fermer',exact:true}).click();
    assert.equal(await plan.isVisible(),false);
    await menu.selectOption('0');
    assert.equal(await plan.isVisible(),true);
    assert.match(await page.locator('#plan').inputValue(),/keep/);
    await menu.selectOption('3');
    assert.equal(await page.locator('#shutdown').isVisible(),true);
    await page.locator('.ow-toolbar').getByRole('button',{name:'← Retour',exact:true}).click();
    assert.equal(await plan.isVisible(),true);
    await page.reload();await page.locator('.ow-toolbar').waitFor();
    assert.match(await plan.evaluate(e=>e.style.height),/^\d+px$/);
    await page.locator('.ow-toolbar').getByRole('button',{name:'Réinitialiser la disposition'}).click();
    assert.equal(await plan.evaluate(e=>e.style.height),'');
    await menu.selectOption('0');
    const planInput=await page.locator('#plan').inputValue();
    await plan.getByRole('button',{name:'Détacher',exact:true}).click();
    assert.equal(await plan.evaluate(e=>e.classList.contains('ow-floating')),true);
    const beforeMove=await plan.evaluate(e=>e.getBoundingClientRect().x);
    await plan.locator('.ow-move').focus();
    await page.keyboard.press(beforeMove>50?'ArrowLeft':'ArrowRight');
    assert.notEqual(await plan.evaluate(e=>e.getBoundingClientRect().x),beforeMove);
    assert.ok(await page.locator('.ow-tabs .ow-tab').count()>0);
    await plan.getByRole('button',{name:'Ancrer',exact:true}).click();
    assert.equal(await plan.evaluate(e=>e.classList.contains('ow-floating')),false);
    assert.equal(await page.locator('#plan').inputValue(),planInput);
    await plan.getByRole('button',{name:'Panneau suivant dans la zone'}).click();
    assert.notEqual(await plan.evaluate(e=>Array.from(e.parentNode.children).indexOf(e)),0);
    await page.locator('.ow-toolbar').getByRole('button',{name:'Réinitialiser la disposition'}).click();
    assert.equal(await plan.evaluate(e=>Array.from(e.parentNode.children).indexOf(e)),0);
    await page.setViewportSize({width:800,height:1100});
    await page.goto(url+'/');
    await page.locator('.ow-toolbar').waitFor();
    await page.locator('button[data-module="0"]:visible').first().click();
    assert.equal(await page.locator('#dialog').isVisible(),true);
    await page.locator('#dialog').getByRole('button',{name:'Plus haut',exact:true}).click();
    assert.match(await page.locator('#dialog').evaluate(e=>e.style.height),/^\d+(?:\.\d+)?px$/);
    await page.locator('#dialog').getByRole('button',{name:'← Modules'}).click();
    assert.match(await page.locator('#dialogtitle').textContent(),/13 MOTEURS/);
    await page.locator('#close').click();
    assert.equal(await page.locator('#dialog').isVisible(),false);
    await page.setViewportSize({width:390,height:844});
    await page.goto(url+'/workbench#experiences');
    await page.locator('.ow-toolbar').waitFor();
    assert.equal(await page.locator('.ow-toolbar select').isVisible(),true);
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+2),'mobile horizontal overflow');
    assert.deepEqual(errors,[]);
    console.log('Workspace browser checks passed');
  } finally {
    if(browser)await browser.close();
    server.kill();await new Promise(r=>{if(server.exitCode!==null||server.signalCode!==null)r();else server.once('exit',r)});
    rmSync(dir,{recursive:true,force:true});
  }
}
main().catch(e=>{console.error(e);process.exitCode=1});
