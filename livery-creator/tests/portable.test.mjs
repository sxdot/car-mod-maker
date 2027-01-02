import {test} from 'node:test';import assert from 'node:assert/strict';import fs from 'node:fs';
import {clipProjection,uvDrawPlan,decodeProject,makeProject} from '../src/core/index.js';
const cases=JSON.parse(fs.readFileSync('tests/fixtures/projection-v02.json','utf8'));
function close(a,b){
 if(typeof a==='number'){assert.ok(Math.abs(a-b)<1e-6, `${a} != ${b}`);return;}
 if(a===null||b===null){assert.equal(a,b);return;}
 if(Array.isArray(a)){assert.equal(a.length,b.length);a.forEach((x,i)=>close(x,b[i]));return;}
 assert.deepEqual(Object.keys(a).sort(),Object.keys(b).sort());for(const key in a)close(a[key],b[key]);
}
test('portable projector matches untouched V0.2 for curved seam and rotated, translated decal',()=>{
 for(const c of cases)close(clipProjection(c.layer,c.triangles,c.radius),c.expected);
});
test('UV export plan maps artwork corners exactly to original UV triangle',()=>{
 for(const c of cases)for(const tri of c.expected){
  const plans=[...uvDrawPlan([tri],1024,512)];if(!plans.length)continue;
  const {destination,transform:[a,b,d,e,x,y]}=plans[0];
  tri.forEach((v,i)=>{const u=v.projected[0]*512,w=(1-v.projected[1])*512;close([a*u+d*w+x,b*u+e*w+y],destination[i]);});
 }
});
test('existing sample project round-trips unchanged; version 1 loads; mismatched source rejects',()=>{
 const doc=JSON.parse(fs.readFileSync('examples/demo-v02.rslivery','utf8'));
 const p=decodeProject(doc,doc.source.sha256,38,47);
 assert.deepEqual(makeProject(doc.source,p.colors,p.layers),doc);
 assert.deepEqual(decodeProject({...doc,version:1,layers:undefined},doc.source.sha256,38,47).layers,[]);
 assert.throws(()=>decodeProject(doc,'not-the-source',38,47));
 assert.throws(()=>decodeProject({...doc,layers:[{...doc.layers[0],mesh:100}]},doc.source.sha256,38,47));
});
