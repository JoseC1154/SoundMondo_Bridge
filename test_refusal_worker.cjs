// FILE: test_refusal_worker.cjs
// Mathematical isolated tones only. Optional argv[2] is the trusted base worker.
'use strict';
const fs=require('node:fs'), assert=require('node:assert/strict');
function load(path) {
  const self={calls:0};
  // Count spectral work, including in cases where a later file is unsafe.
  Function('self',fs.readFileSync(path,'utf8')+
    ';const original=spectrum;spectrum=(...args)=>{self.calls++;return original(...args)}')(self);
  return async data=>{
    let result;
    self.calls=0;
    self.postMessage=x=>{result=x;};
    await self.onmessage({data});
    return {...result,calls:self.calls};
  };
}
const current=load(__dirname+'/reference_worker.js');
const previous=process.argv[2] && load(process.argv[2]);
let cases=0;
async function test(rate,channels) {
  function note(h,shift=0,f=440) {
    const size=rate*channels*4, b=Buffer.alloc(44+size);
    b.write('RIFF'); b.writeUInt32LE(size+36,4); b.write('WAVEfmt ',8);
    b.writeUInt32LE(16,16); b.writeUInt16LE(3,20); b.writeUInt16LE(channels,22);
    b.writeUInt32LE(rate,24); b.writeUInt32LE(size,28);
    b.writeUInt16LE(channels*4,32); b.writeUInt16LE(32,34);
    b.write('data',36); b.writeUInt32LE(size,40);
    for(let i=0;i<rate;i++) for(let c=0;c<channels;c++){
      const t=i/rate, phase=2*Math.PI*f*t+c*.1;
      const env=Math.max(0,Math.min(1,(t-.1)/.15,(.903+shift/1000-t)/.25));
      b.writeFloatLE(.25*env*(Math.sin(phase)+h*Math.sin(2*phase)),44+4*(i*channels+c));
    }
    return new File([b],'test.wav');
  }
  const ref=note(.1), a=note(.2), b=note(.3);
  async function run(takes,ok,why){
    const data={takes,range:[0,rate],note:69};
    const result=await current(data);
    if(previous) assert.deepEqual(result.exercise,(await previous(data)).exercise);
    assert.equal(!!result.exercise,ok,result.error);
    if (!ok) assert.match(result.error,why);
    cases++;
    return result;
  }
  await run([ref,a,b],true);
  await run([ref,a,note(.3,20)],true);
  const late=await run([ref,a,note(.3,30)],false,/Note edges/);
  assert.doesNotMatch(late.error,/Pitch|minus reference/);
  await run([ref,note(.2,-20),note(.3,20)],false,/40 ms later/);
  const both=await run([ref,note(.2,50),note(.3,0,466)],false,/Note edges/);
  assert.match(both.error,/B · Pitch falls outside/);
  const off=await run([ref,a,note(.3,0,466)],false,/Unranked/);
  assert.equal(off.error.includes('B minus reference'),channels===2);
  for(const bad of [ref,note(5),new File(['bad'],'bad.wav')]){
    const failure=await run([ref,note(.2,50,466),bad],false,/Duplicate|clipping|Invalid/);
    assert.equal(failure.calls,0);
    assert.doesNotMatch(failure.error,/later|minus reference|Hz/);
  }
}
(async()=>{
  for(const rate of [44100,48000]) for(const channels of [1,2]) await test(rate,channels);
  console.log(cases+' decisions passed, compared to base: '+!!previous);
})().catch(e=>{ console.error(e); process.exitCode=1; });
