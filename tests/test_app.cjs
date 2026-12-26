const assert=require('node:assert/strict');
const {change,common,normalize,ratio,percentile}=require('../site/app.js');
assert.equal(change([['a',10],['b',20]],1),100);
assert.equal(change([['a',10]],5),null);
assert.deepEqual(common([{a:1,b:2},{b:3,c:4}]),['b']);
assert.deepEqual(normalize([{a:1,b:2},{a:2,b:3}],['a','b']),[[['a',100],['b',200]],[['a',100],['b',150]]]);
assert.deepEqual(ratio({a:10,b:20},{b:50,c:60}),{b:40});
assert.equal(percentile([5,10,15,20],15),75);
console.log('6 dashboard calculation checks passed');
