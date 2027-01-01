// FILE: test_conversion_plan.cjs
// Real map handlers and WAV analyzer in a simulated DOM. No browser or device.
const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const vm = require('node:vm');
const hash = b => require('node:crypto').createHash('sha256').update(b).digest('hex');

function note(root, v, bits, channels, rate) {
  const stride=bits/8*channels, n=rate*stride, b=Buffer.alloc(44+n);
  b.write('RIFF'); b.writeUInt32LE(n+36,4); b.write('WAVEfmt ',8);
  b.writeUInt32LE(16,16); b.writeUInt16LE(1,20); b.writeUInt16LE(channels,22);
  b.writeUInt32LE(rate,24); b.writeUInt32LE(rate*stride,28);
  b.writeUInt16LE(stride,32); b.writeUInt16LE(bits,34);
  b.write('data',36); b.writeUInt32LE(n,40);
  const freq=440*2**((root-69)/12);
  for (let i=0;i<rate;i++) for(let j=0;j<channels;j++)
    b.writeIntLE(Math.round(2**(bits-1)*v/240*Math.sin(2*Math.PI*freq*i/rate)),44+i*stride+j*bits/8,bits/8);
  return new File([b], 'take'+root+'-'+v+'.wav');
}

function lab() {
  const fields=new Map(), downloads=[];
  let pending;
  class Element {
    children=[]; files=[]; value=''; dataset={}; style={}; parentElement={};
    classList={remove(){},toggle(){}};
    append(...args){this.children.push(...args);}
    add(){} setAttribute(){} addEventListener(){} replaceChildren(){} focus(){}
    closest(){return null;} querySelectorAll(){return [];} querySelector(){return {};}
    getContext(){return {clearRect(){},fillRect(){}};}
    click(){ downloads.push(this.href); }
  }
  const get=id=>{
    if(!fields.has(id))fields.set(id,new Element());
    return fields.get(id);
  };
  const worker=new vm.Script(fs.readFileSync('reference_worker.js','utf8'));
  class Worker {
    terminate(){}
    postMessage(data){
      const self={postMessage:data=>this.onmessage({data})};
      worker.runInNewContext({self,File,DOMException});
      pending=self.onmessage({data});
    }
  }
  const document={getElementById:get,createElement:()=>new Element()};
  vm.runInNewContext(fs.readFileSync('designer_lab.js','utf8'),{
    document,Worker,window:{Worker,addEventListener(){}},Option:Element,isLocal:true,
    MutationObserver:class{observe(){}},confirm:()=>true,crypto,File,Blob,TextEncoder,TextDecoder,
    URL:{createObjectURL:v=>v,revokeObjectURL(){}},setTimeout,clearTimeout
  });
  return {el:n=>get('lab-'+n),downloads,wait:()=>pending};
}

for(const [bits,ch,rate,fit] of [[16,1,44100,true],[24,1,44100,false],[16,2,44100,false],[16,1,48000,false]]) {
  test('map review '+[bits,ch,rate],async()=>{
    const {el,downloads,wait}=lab(), event={isTrusted:true}, takes=[];
    for(const [i,tile] of el('grid').children.filter(e=>e.onclick).entries()){
      const root=[48,60,72][i%3], v=[120,80,40][Math.floor(i/3)];
      const take=note(root,v,bits,ch,rate);
      takes.push(take);
      el('rights').checked=true;
      el('file').files=[take]; el('root').value=String(root);
      el('run').onclick(); await wait(); tile.onclick();
      el('attest').checked=true; el('attest').onchange();
      assert.equal(el('assign').disabled,false,el('candidate').textContent);
      el('assign').onclick(event);
      if(!i){
        assert.match(el('fit').textContent,/partial JSON/);
        assert.equal(el('zip').disabled,true);
        await el('export').onclick(event);
        assert.equal(JSON.parse(await downloads.pop().text()).slots.length,1);
      }
    }
    assert.equal(downloads.length,0);
    assert.match(el('fit').textContent,fit?/Format fits/:/Portable SFZ export only/);
    await el('zip').onclick(event);
    const zip=Buffer.from(await downloads.pop().arrayBuffer());
    assert.ok(el('fingerprint').textContent.endsWith(hash(zip)));
    for(const file of takes) assert.ok(zip.includes(Buffer.from(await file.arrayBuffer())));
    await el('export').onclick(event);
    const doc=downloads.pop();
    el('empty').onclick(event);
    assert.equal(el('fingerprint').textContent,'');
    el('json').files=[new File([doc],'map.json')]; el('wavs').files=takes;
    el('consent').checked=true; el('consent').onchange();
    await el('resume').onclick(event);
    assert.match(el('progress').textContent,/Reopened 9/);
    await el('zip').onclick(event);
    assert.deepEqual(Buffer.from(await downloads.pop().arrayBuffer()),zip);
    // Cancel immediately after the link click while the archive digest is pending.
    const original=downloads.push.bind(downloads);
    downloads.push=blob=>{ original(blob); el('empty').onclick(event); };
    await el('zip').onclick(event);
    assert.equal(downloads.length,1);
    assert.equal(el('fingerprint').textContent,'');
    el('empty').onclick(event);
    assert.equal(el('fingerprint').textContent,'');
  });
}
