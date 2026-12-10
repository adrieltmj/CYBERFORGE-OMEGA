const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const html=fs.readFileSync(process.argv[2] || require('node:path').join(__dirname,'../workbench.html'),'utf8').replace(/\r\n/g, '\n');
const code=html.split('// CSV_PLAN_CORE_BEGIN\n')[1].split('// CSV_PLAN_CORE_END')[0];
const csvPlan=vm.runInNewContext(code+'\n;csvPlan',{TextEncoder});
const step=id=>({id,operation:'describe',parameters:{values:[1]}});
test('replace preserves text and delimiter',()=>{
    assert.deepEqual(JSON.parse(csvPlan('x;y\n1;2',';','invalid','replace')),[{id:'dataset1',operation:'dataset_import',parameters:{csv_text:'x;y\n1;2',delimiter:';'}}]);
});
test('append preserves steps and chooses unique id',()=>{
    const existing=[step('dataset1'),step('other')];
    const p=JSON.parse(csvPlan('x\n1',',',JSON.stringify(existing),'append'));
    assert.deepEqual(p.slice(0,2),existing);assert.equal(p[2].id,'dataset2');
});
test('reject invalid input and options',()=>{
    for(const [text,delimiter,mode] of [['',',','append'],['x\0',',','append'],['x','|','append'],['x',',','run'],['é'.repeat(6145),',','append']]) assert.throws(()=>csvPlan(text,delimiter,'[]',mode));
});
test('reject invalid existing plan',()=>{
    for(const p of ['bad','{}','[null]',JSON.stringify([step('a'),step('a')]),JSON.stringify(Array.from({length:16},(_,i)=>step(String(i))))]) assert.throws(()=>csvPlan('x\n1',',',p,'append'));
});
test('combined plan budget',()=>{
    const old=JSON.stringify([{id:'a',operation:'describe',parameters:{text:'x'.repeat(60000)}}]);
    assert.throws(()=>csvPlan('x'.repeat(10000),',',old,'append'));
});
