// FILE: test_editor_snapshot.cjs
// Run via python3 -B -m unittest test_editor_snapshot. No MIDI or browser.
const fs=require('node:fs'), vm=require('node:vm'), assert=require('node:assert/strict');
const {webcrypto}=require('node:crypto');
class Element {
  children=[]; textContent=''; value=''; dataset={}; options=[];
  constructor(text,value){this.value=value||'';this.textContent=text||'';}
  append(...nodes){this.children.push(...nodes);}
  replaceChildren(...nodes){this.children=nodes;}
  setAttribute(){}
  get text(){return [this.textContent,...this.children.map(n=>n.text)].join(' ');}
}
async function check({original,response,data}) {
  const nodes=new Map();
  function get(id){if(!nodes.has(id))nodes.set(id,new Element());return nodes.get(id);}
  const raw=Uint8Array.from(Buffer.from(data,'base64')).buffer;
  const elements={createElement:()=>new Element(),createDocumentFragment:()=>new Element()};
  let reply=response, posts=0;
  const context=vm.createContext({document:elements,isLocal:true,$:get,Option:Element,ArrayBuffer,
    crypto:webcrypto,AbortController,setTimeout,clearTimeout,setInterval:()=>1,clearInterval(){},
    location:{origin:'http://127.0.0.1'},fetch:async(url,opts)=>{
      posts++;
      assert.equal(url,'http://127.0.0.1/api/editor-inspect');
      assert.deepEqual(opts.body,raw);
      return {ok:true,status:200,json:async()=>reply};
    }});
  context.window=context;
  // Substitute only the test identity in memory. Hash the actual synthetic bytes.
  const code=fs.readFileSync('builder.js','utf8').replace(original,response.sha256);
  vm.runInContext(code,context);
  const file=bytes=>({name:'synthetic.syx',size:bytes.byteLength,arrayBuffer:async()=>bytes});
  await get('local-syx').onchange({target:{files:[file(raw),file(new ArrayBuffer(raw.byteLength))]}});
  const select=get('inspect-source'),run=get('inspect-run'),result=get('inspect-result'),slots=get('home-slots');
  function choose(n){select.value=select.children[n].value;select.onchange();}
  choose(2);
  assert.equal(run.disabled,true);
  assert.equal(posts,0);
  choose(1);
  assert.equal(run.disabled,false);
  await run.onclick();
  const kind=response.report.evidence.profile;
  const expected={dusk:'Algorithm 67 · OP1 level 64',factory:'Algorithm 13 · OP7 level 80',relay:'Algorithm 13 · OP7 level 72'};
  assert.ok(result.text.includes(expected[kind]),result.text);
  assert.equal(slots.children.length,16);
  assert.ok(slots.text.includes(expected[kind]));
  assert.match(slots.text,/Part 16 · Unknown/);
  assert.match(slots.text,/Part 1 · <img>/);
  assert.match(get('inspect-status').text,/No Sync approval/);
  if (kind==='dusk') assert.match(slots.text,/AWM2.*Volume 36.*Reverb 54.*FM-X/);
  choose(2);
  assert.equal(result.text,'');
  assert.equal(slots.text,'');
  choose(1);
  for (const change of [r=>r.parts.pop(), r=>r.parts.at(-1).fm.level++, r=>r.parts.at(-1).part=8,
    r=>r.evidence.source_sha256='stale', r=>r.evidence.packets--, r=>r.parts.at(-1).engine_family='AWM2',
    r=>r.sync_authorized=true,r=>r.parts[0].reverb_send++,r=>r.evidence.profile='other']) {
    reply=structuredClone(response);
    change(reply.report);
    await run.onclick();
    assert.equal(result.text,'');
    assert.equal(slots.text,'');
    assert.match(get('inspect-status').text,/mismatch/);
  }
  reply=response;
  await context.bridgeInspectHome(new Blob([raw]),'Synthetic',Date.now(),()=>true);
  assert.ok(slots.text.includes(expected[kind]));
  context.bridgeForgetHomeCapture();
  assert.equal(slots.text,'');
  const pending=run.onclick();
  choose(2);
  await pending;
  assert.equal(result.text,'');
  assert.equal(slots.text,'');
}
if(process.argv.includes('--synthetic')) {
  const trials=JSON.parse(fs.readFileSync(0,'utf8'));
  assert.equal(trials.length,3);
  Promise.all(trials.map(check)).catch(err=>{console.error(err);process.exitCode=1;});
}
