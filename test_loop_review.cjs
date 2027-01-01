// FILE: test_loop_review.cjs
// Synthetic PCM only. Actual worker and Designer in a simulated DOM.
const assert=require('node:assert/strict'), test=require('node:test');
const {execFileSync}=require('node:child_process'), fs=require('node:fs'), vm=require('node:vm');
const worker=new vm.Script(fs.readFileSync('reference_worker.js','utf8'));
const action={isTrusted:true};
function wav(bits=16,ch=1,rate=44100,kind='',n=2*rate) {
  const width=bits/8,stride=width*ch,size=n*stride,b=Buffer.alloc(44+size+(size&1));
  b.write('RIFF');b.writeUInt32LE(b.length-8,4);b.write('WAVEfmt ',8);b.writeUInt32LE(16,16);
  b.writeUInt16LE(1,20);b.writeUInt16LE(ch,22);b.writeUInt32LE(rate,24);
  b.writeUInt32LE(rate*stride,28);b.writeUInt16LE(stride,32);b.writeUInt16LE(bits,34);
  b.write('data',36);b.writeUInt32LE(size,40);
  for(let i=0;i<n;i++) for(let c=0;c<ch;c++) {
    const t=i/rate, phase=2*Math.PI*(kind==='low'?32.703:261.63)*t+.3+c*.25;
    let v=(c?.22:.36)*(Math.sin(phase)+.17*Math.sin(2*phase));
    if(kind==='decay') v*=Math.exp(-2*t);
    if(kind==='anti' && c) v*=-1;
    if(kind==='quiet') v=0;
    if(kind==='noise') v=.22*Math.sin(13*i*i);
    if(kind==='drift') v=.26*Math.sin(phase+70*t*t);
    if(kind==='clip' && i===100) v=-1;
    b.writeIntLE(Math.round(v*2**(bits-1)),44+i*stride+c*width,width);
  }
  return b;
}
function execute(data,send) {
  const self={postMessage:send};
  worker.runInNewContext({self,File,ArrayBuffer,DOMException,crypto});
  return self.onmessage({data});
}
async function inspect(raw,start=8820,stop=52920) {
  let reply;
  await execute({loopReview:true,original:Uint8Array.from(raw).buffer,start,stop},r=>reply=r);
  return reply;
}
function compare(actual,expected) {
  if(typeof expected==='number')assert.ok(Math.abs(actual-expected)<1e-8,[actual,expected].join(' vs '));
  else if(expected && typeof expected==='object') {
    if(Array.isArray(expected))assert.equal(actual.length,expected.length);
    for(const k of Object.keys(expected)) compare(actual[k],expected[k]);
  } else assert.equal(actual,expected);
}
for(const rate of [44100,48000]) for(const bits of [16,24]) for(const ch of [1,2])
  test('GH parity '+[rate,bits,ch],async()=>{
    const b=wav(bits,ch,rate,'',2*rate+1), copy=Buffer.from(b);
    const {loop}=await inspect(b,rate/5,rate*1.2);
    const oracle=JSON.parse(execFileSync('python3',['-B','-c',
      'import sys,json; from experiments.sample_kitchen.loop_advisory import analyze; '+
      'r=analyze(sys.stdin.buffer.read(),'+rate/5+','+rate*1.2+',authorized=True); '+
      'del r["levels"],r["schema"];print(json.dumps(r))'],{input:b}));
    assert.equal(loop.status,'review_only');
    assert.ok(loop.candidates.length>=2);
    compare(loop,oracle);
    assert.deepEqual(b,copy);
  });
test('region, source and format bounds',async()=>{
  const b=wav(24,1,44100,'',88201);
  for(const [a,z] of [[-1,35000],[0,26459],[0,88202],[3,2],[2.5,50000],['0',44100],[0,Infinity]])
    assert.ok((await inspect(b,a,z)).error);
  assert.equal((await inspect(b,0,26460)).loop.status,'review_only');
  b[b.length-1]=1;
  for(const bad of [b,b.subarray(0,-1),Buffer.alloc(44),wav(16,1,44100,'',30*44100+1)])
    assert.ok((await inspect(bad)).error);
  const long=wav(16,1,44100,'low',5*44100);
  assert.ok((await inspect(long,0,176401)).error);
  assert.equal((await inspect(long,0,176400)).loop.status,'review_only');
});
test('withhold silence, noise, release, instability, clipped lead and phase disagreement',async()=>{
  for(const kind of ['quiet','noise','decay','drift','clip','anti']) {
    const {loop}=await inspect(wav(16,2,44100,kind));
    assert.equal(loop.status,'withheld',kind);
    assert.ok(loop.reasons.length);
    assert.equal(loop.candidates.length,0);
  }
});

function lab() {
  const nodes=new Map(),downloads=[],markers=[],jobs=[];
  const ctx={clearRect(){markers.length=0;},fillRect(x){if(this.fillStyle==='#60ffd1') markers.push(x);}};
  class Element {
    children=[];files=[];dataset={};style={};value='';events={};parentElement={};
    classList={remove(){},toggle(){}};
    append(...xs){this.children.push(...xs);}
    replaceChildren(...xs){this.children=xs;}
    add(x){this.append(x);}
    addEventListener(k,f){this.events[k]=f;}
    focus(){this.focused=true;}
    setAttribute(){} closest(){return null;} querySelector(){return {};} querySelectorAll(){return [];}
    getContext(){return ctx;}
    click(){downloads.push(this.href);}
  }
  const get=id=>{if(!nodes.has(id))nodes.set(id,new Element());return nodes.get(id);};
  class Worker {
    terminate(){this.ended=true;}
    postMessage(data,transfer) {
      assert.equal(transfer,undefined);
      jobs.push(this);
      this.data=data;
      this.deliver=()=>execute(data,r=>this.onmessage({data:r}));
    }
  }
  const doc={getElementById:get,createElement:()=>new Element()};
  vm.runInNewContext(fs.readFileSync('designer_lab.js','utf8'),{
    document:doc,Worker,window:{Worker,addEventListener(){}},Option:Element,isLocal:true,
    MutationObserver:class{observe(){}},crypto,File,Blob,TextEncoder,TextDecoder,
    URL:{createObjectURL:v=>v,revokeObjectURL(){}},setTimeout:(f,n)=>setTimeout(f,n).unref(),clearTimeout
  });
  const el=k=>get('lab-'+k);
  async function load(b) {
    el('rights').checked=true;el('rights').onchange();
    el('file').files=[new File([b],'test.wav')];el('file').onchange();
    el('run').onclick();
    await jobs.at(-1).deliver();
    el('start').value='8820';el('end').value='52920';el('start').oninput();
    assert.equal(el('loop-run').disabled,false);
  }
  return {el,jobs,markers,downloads,load,doc};
}
test('explicit selection, mint markers, advisory only, original trim preserved',async()=>{
  const {el,jobs,markers,downloads,load}=lab(), b=wav(24,2);
  await load(b);
  const before=el('total').textContent;
  el('loop-run').onclick(action);
  const op=jobs.at(-1);
  await op.deliver();
  assert.deepEqual(Buffer.from(op.data.original),b);
  assert.equal(el('loop-save').disabled,true);
  assert.equal(downloads.length,0);
  el('loop-choice').value='0';el('loop-choice').onchange();
  assert.equal(markers.length,2);
  assert.match(el('loop-status').textContent,/Left.*jump.*\nRight.*jump/);
  el('loop-save').onclick({isTrusted:false});
  assert.equal(downloads.length,0);
  el('loop-save').onclick(action);
  assert.equal(downloads[0].type,'application/json');
  const report=JSON.parse(await downloads[0].text());
  assert.equal(report.selected_index,0);
  assert.equal(report.normalization,false);
  assert.equal(report.loop_inserted,false);
  assert.equal(report.source_authenticated,false);
  assert.equal(el('total').textContent,before);
  el('save').onclick(action);
  assert.deepEqual(Buffer.from(await downloads[1].arrayBuffer()).subarray(44),b.subarray(44+8820*6,44+52920*6));
  el('end').value='50000';el('end').oninput();
  assert.equal(markers.length,0);
  el('loop-save').onclick(action); assert.equal(downloads.length,2);
});
test('pending result cannot survive cancellation, changed source, rights or range',async()=>{
  const {el,jobs,downloads,load}=lab();
  for(const cancel of [()=>el('file').events.cancel(),()=>el('clear').onclick(),
    ()=>el('loop-clear').onclick(),()=>el('full').onclick(),
    ()=>{el('file').files=[];el('file').onchange();},
    ()=>{el('rights').checked=false;el('rights').onchange();},
    ()=>{el('start').value='-2';el('start').oninput();}]){
    await load(wav());
    el('loop-run').onclick(action);
    const op=jobs.at(-1);
    cancel();assert.ok(op.ended);await op.deliver();
    assert.equal(el('loop-choice').disabled,true);
    el('loop-save').onclick(action);assert.equal(downloads.length,0);
  }
});
test('withheld and worker failure do not offer review download',async()=>{
  const {el,jobs,load}=lab();
  await load(wav(16,1,44100,'quiet'));
  el('loop-run').onclick(action);await jobs.at(-1).deliver();
  assert.match(el('loop-status').textContent,/quiet/);
  el('loop-run').onclick(action);jobs.at(-1).onerror();
  assert.match(el('loop-status').textContent,/unavailable/);
  assert.equal(el('loop-save').disabled,true);
});
test('keyboard focus, trusted click and invalidated download',async()=>{
  const {doc,el,jobs,load,downloads}=lab();
  await load(wav());
  const count=jobs.length;
  const run=el('loop-run');
  run.onclick({isTrusted:false});
  assert.equal(jobs.length,count);
  doc.activeElement=run;
  run.onclick(action);
  assert.ok(el('loop-clear').focused);
  await jobs.at(-1).deliver();
  el('loop-choice').value='1';el('loop-choice').onchange();
  assert.equal(el('loop-save').disabled,false);
  el('rights').checked=false;
  el('loop-save').onclick(action);
  el('rights').checked=true;
  el('file').files=[new File([wav()],'replace.wav')];
  el('loop-save').onclick(action);
  assert.equal(downloads.length,0);
  el('file').onchange();
  assert.equal(el('loop-save').disabled,true);
});
