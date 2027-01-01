// FILE: test_sample_layout.cjs
// No browser or audio. Compare the JS planner with the existing Python estimators.
const assert=require('node:assert/strict');
const test=require('node:test');
const fs=require('node:fs');
const vm=require('node:vm');
const {execFileSync}=require('node:child_process');
const {guide,plan}=require('./sample_layout.js');

const config=(n,opts={})=>({...guide(n),rate:44100,bits:16,channels:1,ms:2000,batch:90,count:null,...opts});
const nearest=(centers,n)=>centers.reduce((best,x)=>Math.abs(x-n)<Math.abs(best-n)?x:best);
function cover(input) {
  const p=plan(input);
  assert.equal(p.takes,input.roots.length*input.strikes.length);
  assert.equal(new Set(p.slots.map(s=>s.id)).size,p.takes);
  const grid=new Map();
  for (const [i,s] of p.slots.entries()) {
    assert.equal(s.root,input.roots[Math.floor(i/input.strikes.length)]);
    assert.equal(s.velocity,input.strikes[i%input.strikes.length]);
    const [a,b]=s.notes,[c,d]=s.velocities;
    assert.ok(input.low<=a && a<=s.root && s.root<=b && b<=input.high);
    assert.ok(1<=c && c<=s.velocity && s.velocity<=d && d<=127);
    for(let k=a;k<=b;k++) for(let v=c;v<=d;v++) {
      assert.ok(!grid.has(k*128+v));
      grid.set(k*128+v,s);
    }
  }
  for(let k=input.low;k<=input.high;k++) for(let v=1;v<=127;v++) {
    const cell=grid.get(k*128+v);
    assert.equal(cell.root,nearest(input.roots,k));
    assert.equal(cell.velocity,nearest(input.strikes,v));
  }
  assert.equal(grid.size,(input.high-input.low+1)*127);
  assert.equal(p.target,'unverified');
  assert.equal(p.captureAuthorized,false);
  assert.equal(p.exportAuthorized,false);
}

for (const n of [1,9,45,180,1056]) test('every note × velocity '+n,()=>cover(config(n)));
test('uneven centers, outer stretches and lower ties',()=>{
  const input=config(9,{low:1,high:127,roots:[9,11,40,76,119],strikes:[1,3,65,90,127]});
  cover(input);
  assert.deepEqual(plan(input).keys[0],[9,1,10]);
  assert.equal(plan(input).stretch,21);
});
test('all 1056 batch sizes, including partial final batch',()=>{
  for(let batch=1;batch<=1056;batch++) {
    const p=plan(config(1056,{batch}));
    assert.equal(p.groups.length,Math.ceil(1056/batch));
    for (const [i,g] of p.groups.entries()) {
      assert.equal(g.first,i*batch+1);
      assert.equal(g.last,Math.min((i+1)*batch,1056));
      for(let n=g.first;n<=g.last;n++) assert.equal(p.slots[n-1].group,i+1);
    }
  }
});
test('exact Python profile, custom estimator and FH timing parity',()=>{
  const cases=[1,9,45,180,1056].map(n=>config(n));
  cases.push(config(9,{ms:201,bits:24}),config(1056,{channels:2,rate:48000,ms:30000,bits:24}),
    config(45,{low:1,high:127,roots:[8,32,64,99],strikes:[3,67,112],batch:7}));
  const expected=JSON.parse(execFileSync('python3',['-B','-c',`
import json,sys
from experiments.sample_kitchen import resources as r, auto_sampler as a
results=[]
for i,d in enumerate(json.load(sys.stdin)):
 p=r.template(list(r.PROFILES)[i] if i<5 else 'one')
 if i>=5:
  p['key_span']=[d['low'],d['high']]
  p['keys']=r.bands(d['roots'],*p['key_span'])
  p['velocities']=r.bands(d['strikes'],1,127)
 p.update(rate=d['rate'],bits=d['bits'],channels=d['channels'],
          timing_ms=dict(pre=0,hold=d['ms'],release=0,post=0,overhead=500),
          banks_per_group=min(d['batch'],len(p['keys'])*len(p['velocities'])))
 results.append(r.estimate(p))
print(json.dumps([results,a.plan(a.defaults())]))
`],{input:JSON.stringify(cases)}));
  cases.forEach((input,i)=>{
    const p=plan(input), ref=expected[0][i];
    assert.deepEqual(p.keys,ref.plan.keys);
    assert.deepEqual(p.velocities,ref.plan.velocities);
    assert.equal(p.frames,ref.frames_each);
    assert.equal(p.pcmBytes,ref.original_pcm_bytes);
    assert.equal(p.sessionMs,ref.requirements.session_ms);
    assert.equal(p.groups.length,ref.partition.groups_per_variant);
    assert.equal(p.takes-p.groups.at(-1).first+1,ref.partition.last_group_banks);
  });
  assert.equal(plan(config(9)).wavBytes,expected[1].plain_wav_bytes);
  assert.equal(plan(cases[5]).wavBytes,9*(8865*3+45)); // RIFF odd payload padding
  assert.equal(plan(cases[6]).pcmBytes,9123840000);
});
test('partial and exact counts cannot establish collection',()=>{
  for(const [count,status] of [[null,'unknown'],[0,'incomplete'],[8,'incomplete'],[9,'count_only']]) {
    const p=plan(config(9,{count}));
    assert.equal(p.status,status);
    assert.equal(p.remaining,count===null?null:9-count);
    assert.equal(p.exportAuthorized,false);
  }
});
test('malformed and oversized fields',()=>{
  for(const bad of [0,'45',true,{},null,NaN,Infinity,42]) assert.throws(()=>guide(bad));
  for(const bad of [{extra:1},{low:0},{low:73},{high:128},{high:71},{ms:199},{ms:30001},
    {bits:32},{rate:44101},{channels:true},{count:-1},{count:10},{batch:1057},{batch:0},
    {ms:Infinity},{count:'4'},{low:1,high:127,roots:Array.from({length:89},(_,i)=>i+1)},
    {strikes:Array.from({length:13},(_,i)=>i+1)}]) assert.throws(()=>plan(config(9,bad)));
  for(const key of ['roots','strikes']) for(const x of [null,'60',[],[60,60],[61,60],[60.5],[0],
    [128],[true],[NaN],['60'],new Array(3)]) assert.throws(()=>plan(config(9,{[key]:x})));
});
test('real preview handlers in simulated DOM, no map access or stale result',()=>{
  const html=fs.readFileSync('index.html','utf8');
  assert.ok(html.includes('src="sample_layout.js"'));
  assert.ok(fs.readFileSync('bridge.py','utf8').includes('"/sample_layout.js"'));
  const nodes={'lab-size':{value:'9'},'lab-layout':{}};
  for(const [,id] of html.matchAll(/id="(layout-[a-z]+)"/g)){
    assert.ok(!nodes[id]);nodes[id]={value:''};
  }
  const field=k=>nodes['layout-'+k];
  const text=()=>field('status').textContent;
  const edit=(k,v)=>{field(k).value=v;nodes['lab-layout'].oninput({target:field(k)});};
  for(const [k,v] of Object.entries({ms:2000,batch:90,channels:2,bits:24,rate:44100})) field(k).value=String(v);
  vm.runInNewContext(fs.readFileSync('sample_layout.js','utf8'),{
    document:{getElementById:id=>{assert.ok(nodes[id],id);return nodes[id];}}
  });
  assert.match(text(),/4,762,800 raw PCM/);
  nodes['lab-size'].value='1056';
  field('load').onclick();
  assert.match(text(),/1056 takes · 12 batches/);
  edit('count','1055');assert.match(text(),/1 take left/);
  edit('count','1056');assert.match(text(),/remain unverified/);
  edit('roots','21, 41, 108');assert.match(text(),/36 takes/);
  assert.equal(field('count').value,'');
  for(const s of ['21,21','21,,50','21,22,','021','1e2','<script>',' '.repeat(441)+'21']){
    edit('roots',s);
    assert.match(text(),/^No estimate/);
    for(const key of ['groups','keys','bands'])assert.equal(field(key).textContent,'');
  }
  edit('roots','21,108');assert.match(text(),/24 takes/);
  edit('rate','');assert.match(text(),/^No estimate/);
});
