// FILE: test_marked_crop.cjs
// Original GC signals only. Exercise the actual worker without hardware or audio files.
'use strict';
const assert=require('node:assert/strict'), test=require('node:test');
const {execFileSync}=require('node:child_process'),fs=require('node:fs');
const self={};
Function('self',fs.readFileSync('reference_worker.js','utf8'))(self);
const source=execFileSync('python3',['-B','-c',[
  'from experiments.zone_evidence import tags','import sys',
  'for layout in (1,2):',
  '    for key,pcm in sorted(tags.signals(layout)[1].items()): sys.stdout.buffer.write(pcm)'
].join('\n')],{maxBuffer:3000000});
function take(zone,layout=1,gain=.12,modify=(v)=>v) {
  const b=Buffer.alloc(44+55125*6), off=(layout===1?zone:9+2*zone)*88200;
  b.write('RIFF'); b.writeUInt32LE(b.length-8,4); b.write('WAVEfmt ',8);
  b.writeUInt32LE(16,16); b.writeUInt16LE(1,20); b.writeUInt16LE(2,22);
  b.writeUInt32LE(44100,24); b.writeUInt32LE(44100*6,28); b.writeUInt16LE(6,32);
  b.writeUInt16LE(24,34); b.write('data',36); b.writeUInt32LE(b.length-44,40);
  for(let i=0;i<55125;i++)for(let side=0;side<2;side++){
    const t=i-86;
    const v=t<0||t>=44100?0:source.readInt16LE(off+2*(t*layout+side%layout))/32768;
    const value=modify(v*gain*(side ? .92 : 1),i,side);
    b.writeIntLE(Math.round(value*8388608),44+6*i+3*side,3);
  }
  return b;
}
async function inspect(bytes,mapCheck=true) {
  let out;
  self.postMessage=x=>{out=x;};
  await self.onmessage({data:{sampleNote:true,mapCheck,file:new File([bytes],'untitled.wav')}});
  assert.deepEqual(Buffer.from(out.original),bytes);
  return out.sample;
}
test('independent raw vs marker evidence across 18 stereo PCM24 crops',async()=>{
  for (const layout of [1,2]) for(let i=0;i<9;i++){
    const bytes=take(i,layout), plain=await inspect(bytes,false), map=await inspect(bytes);
    assert.ok(Math.abs(1200*Math.log2(map.hz/440)-100*(48+12*Math.floor(i/3)-69))<3);
    if(plain.hz) assert.deepEqual(map,plain);
    else assert.deepEqual(map.markerHint,{root:48+12*Math.floor(i/3),strike:40+40*(i%3),layout:layout===1?'mono':'stereo'});
  }
});
test('quiet review is never an assignment, including clean high contrast',async()=>{
  for(const i of [0,3,6]) {
    const s=await inspect(take(i,1,.012));
    assert.ok(s.rms<.001 && s.quietMarker.contrastDb>=42);
    assert.equal(s.hz,null);
    const noisy=await inspect(take(i,1,.012,(v,j)=>j>47000 ? .00004 : v));
    assert.ok(!noisy.hz && !noisy.quietMarker);
  }
});
test('no rescue for clipping, silent, cancellation, different strikes, mixed pitch or masked dip',async()=>{
  const base=take(5),other=take(4),split=Buffer.from(base);
  for(let j=47;j<split.length;j+=6)other.copy(split,j,j,j+3);
  const damaged=[split,take(5,1,0),take(5,1,.12,(v,j,c)=>c?-v:v),
    take(5,1,.12,(v,j)=>j===20000?-1:v),
    take(5,1,.12,(v,j)=>j===45000 ? .0002 : v),
    take(5,1,.12,(v,j)=>j>28000&&j<29000?0:v)];
  for(const f of [130.8128,261.6256*1.01,392,523.251])
    damaged.push(take(5,1,.12,(v,j)=>v+(j>27600&&j<29900 ? .003*Math.sin(2*Math.PI*j*f/44100):0)));
  for(const bytes of damaged) {
    const s=await inspect(bytes);
    assert.ok(!s.markerHint && !s.quietMarker && !s.hz);
  }
});

test('real handlers, simulated DOM: wrong root, strike and missing attestation stay blocked',async()=>{
  const source=fs.readFileSync('test_conversion_plan.cjs','utf8');
  const lab=Function('require', source.slice(0,source.indexOf('for(const [bits,ch,rate,fit]'))+';return lab;')(require);
  const {el,downloads,wait}=lab();
  const tiles=el('grid').children.filter(t=>t.onclick);
  async function load(bytes){
    el('rights').checked=true;
    el('file').files=[new File([bytes],'irrelevant.wav')]; el('root').value='60';
    el('run').onclick(); await wait();
  }
  await load(take(5));
  assert.match(el('report').textContent,/Diagnostic pitch hint/);
  for(const i of [0,4,1]){
    tiles[i].onclick();
    assert.equal(el('assign').disabled,true);
    el('attest').checked=true;el('attest').onchange();
    assert.equal(el('assign').disabled,i!==1);
  }
  await load(take(3,1,.012));
  tiles[7].onclick();el('attest').checked=true;el('attest').onchange();
  assert.match(el('report').textContent,/Manual review only/);
  assert.equal(el('assign').disabled,true);
  assert.equal(downloads.length,0);
});

test('competing attacks and terminal bursts stay withheld separately and together in the map',async()=>{
  const src=fs.readFileSync('test_conversion_plan.cjs','utf8');
  const lab=Function('require',src.slice(0,src.indexOf('for(const [bits,ch,rate,fit]'))+';return lab;')(require);
  for(const zones of [[4],[5],[4,5]]) {
    const {el,downloads,wait}=lab();
    const tiles=el('grid').children.filter(t=>t.onclick);
    for(const zone of zones) {
      const bytes=take(zone,1,.12,(v,i,c)=>{
        const t=i-86-(zone===5?44100:0);
        return t>=0 && t<(zone===5?397:5292)
          ? v+Math.sin(2*Math.PI*392*t/44100)*(zone===5?.28:.019)*(c?.10:.12) : v;
      });
      assert.equal((await inspect(bytes,false)).hz,null);
      assert.equal((await inspect(bytes)).hz,null);
      el('rights').checked=true;
      el('file').files=[new File([bytes],'sample.wav')]; el('root').value='60';
      el('run').onclick(); await wait();
      tiles[zone===5?1:4].onclick();
      el('attest').checked=true; el('attest').onchange();
      assert.equal(el('assign').disabled,true);
      assert.equal(el('zip').disabled,true);
    }
    assert.equal(downloads.length,0);
  }
});
