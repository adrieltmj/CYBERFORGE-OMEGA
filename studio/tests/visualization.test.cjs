const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const html = fs.readFileSync(process.argv[2] || require('node:path').join(__dirname,'../workbench.html'),'utf8').replace(/\r\n/g, '\n');
const code = html.split('// SCIENTIFIC_VIEW_CORE_BEGIN\n')[1].split('// SCIENTIFIC_VIEW_CORE_END')[0];
const {scientificViews,scientificSeries,scientificColor} = vm.runInNewContext(code+'\n;({scientificViews,scientificSeries,scientificColor})');
const envelope = (operation,result,status='ok') => ({report:{plan:[{id:'x',operation}],results:[{id:'x',status,result}]}});
const dataset = rows => envelope('dataset_import',{columns:['a','b'],rows});
const plain = x => JSON.parse(JSON.stringify(x));
test('dataset series with real value ranges',()=>{
    const [v] = scientificViews(dataset([[1,10],[3,30],[1,10]]));
    assert.equal(v.kind,'series');
    const r=scientificSeries(v,1);
    assert.equal(r.min,10); assert.equal(r.max,30);
    assert.deepEqual(plain(r.points),[[48,178],[253,18],[458,178]]);
});
test('constant and single point',()=>{
    const [v]=scientificViews(dataset([[1,10]]));
    assert.deepEqual(plain(scientificSeries(v,0).points),[[253,98]]);
    assert.throws(()=>scientificSeries(v,2));
});
test('correlation null is not zero',()=>{
    const [v]=scientificViews(envelope('multivariate_stats',{correlation:[[1,null],[null,null]]}));
    assert.equal(v.rows[0][1],null);
    assert.notEqual(scientificColor(null),scientificColor(0));
    assert.notEqual(scientificColor(-1),scientificColor(1));
});
test('reject bad shapes and nonfinite data',()=>{
    for (const v of [dataset([[1]]),dataset([[1,Infinity]]),dataset([[1,2e6]]),dataset([]),envelope('multivariate_stats',{correlation:[[2]]}),envelope('multivariate_stats',{correlation:[[1,0]]}),envelope('dataset_import',{columns:['a'],rows:[[1]]},'error')]) assert.equal(scientificViews(v).length,0);
});
test('history cap and identity alignment',()=>{
    const report=dataset([[1,2]]); report.report.results[0].id='wrong';
    assert.equal(scientificViews(report).length,0);
    assert.equal(scientificViews(Array.from({length:65},()=>dataset([[1,2]]))).length,64);
});
