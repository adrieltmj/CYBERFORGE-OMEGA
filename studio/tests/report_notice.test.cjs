const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const html = fs.readFileSync(process.argv[2] || require('node:path').join(__dirname,'../workbench.html'),'utf8').replace(/\r\n/g, '\n');
const code = html.split('// REPORT_NOTICE_CORE_BEGIN\n')[1].split('// REPORT_NOTICE_CORE_END')[0];
const notice = vm.runInNewContext(code+'\n;scientificReportNotice');
test('initial state',()=>assert.equal(notice('none',null,''),'Aucun rapport chargé.'));
test('history never claims current plan',()=>assert.match(notice('history',null,'[]'),/ne correspondent pas nécessairement/));
test('same submitted text',()=>assert.match(notice('run','[]','[]'),/dernier plan soumis/));
test('edited during or after request',()=>assert.match(notice('run','[]','[1]'),/résultats antérieurs/));
test('reverted editor restores matching notice',()=>{
    assert.match(notice('run','[]',' [] '),/non recalculés/);
    assert.match(notice('run','[]','[]'),/dernier plan soumis/);
});
test('invalid state rejected',()=>{
    assert.throws(()=>notice('unknown',null,''));
    assert.throws(()=>notice('run',null,''));
});
