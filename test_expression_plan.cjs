// FILE: test_expression_plan.cjs
// Simulated DOM, actual Designer handlers, synthetic native layouts only.
const test=require('node:test'), assert=require('node:assert/strict');
const fs=require('node:fs'), vm=require('node:vm');
const {execFileSync}=require('node:child_process');
const {createHash}=require('node:crypto');
const html=fs.readFileSync('index.html','utf8');
function page() {
  const nodes=new Map(), files=[];
  class Element {
    value=''; textContent=''; dataset={}; style={}; classList={toggle(){}}; events={}; children=[];
    constructor(value=''){this.value=value;}
    replaceChildren(...children){this.children=children;this.value=children[0]?.value||'';}
    append(...items){this.children.push(...items);}
    addEventListener(k,f){this.events[k]=f;}
    setAttribute(k,v){this[k]=v;}
    getAttribute(k){return this[k];}
    querySelectorAll(){return [button];}
    click(){files.push(this.href);}
  }
  const get=id=>{
    if(!nodes.has(id)) nodes.set(id,new Element());
    return nodes.get(id);
  };
  const button=new Element();
  button['aria-controls']='lab-route'; button['aria-expanded']='false';
  for(const [,id,body] of html.matchAll(/<select id="((?:lab|gesture)-[\w-]+)"[^>]*>(.*?)<\/select>/gs)) {
    const match=body.match(/<option(?: value="([^"]+)")?>([^<]+)/);
    if(match)get(id).value=match[1]||match[2];
  }
  get('gesture-alias').value='stage-1';
  const ctx={document:{getElementById:get,createElement:()=>new Element()},Option:Element,isLocal:false,
    Blob,TextEncoder,TextDecoder,crypto,setTimeout:f=>f(),URL:{createObjectURL:b=>b,revokeObjectURL(){}}};
  for(const name of ['designer_lab.js','expression_plan.js'])vm.runInNewContext(fs.readFileSync(name,'utf8'),ctx);
  button.onclick();
  assert.equal(get('lab-route').hidden,false);
  const g=k=>get('gesture-'+k);
  function edit(id,value){
    const e=get(id);
    e.value=value;
    e.oninput?.(); e.onchange?.(); e.events.change?.();
  }
  async function open(raw){
    g('file').files=raw===null?[]:[typeof raw==='string'?new Blob([raw]):raw];
    await g('file').onchange();
    return g('status').textContent;
  }
  async function save(){
    assert.equal(g('save').disabled,false);
    g('save').onclick({currentTarget:g('save')});
    return files.at(-1).text();
  }
  return {edit,open,g,save,get,files};
}
const {packets,matrix}=JSON.parse(execFileSync('python3',['-B','-c',
  "from experiments.expression_designer import handoff as h\n"+
  "from experiments.expression_designer.test_handoff import choice,sample\n"+
  "import json\npackets=[]\n"+
  "for part in (1,2):\n"+
  " args=(sample(mixed=True),'stage-1',part)\n"+
  " for source in h.dx.SOURCES:\n"+
  "  for target in h.dx.PART | h.dx.ENGINES[['AWM2','FM-X'][part-1]]:\n"+
  "   req=h.start(*args); r=choice(source,target); req['routes']=[r]; req['preserve']['targets']=[target]\n"+
  "   r['override']=dict(direction='decrease',curve='early',depth='strong')\n"+
  "   packets.append(h.report(*args,h.encode(req)).decode())\n"+
  "req=h.start(sample(),'stage-1',1); req['routes']=[choice(),choice('external_poly','element_level')]\n"+
  "packets.append(h.report(sample(),'stage-1',1,h.encode(req)).decode())\n"+
  "print(json.dumps(dict(packets=packets,matrix=h.dx.matrix()['destinations'])))"]));
test('static entry, associated labels, live status and script order',()=>{
  assert.ok(html.indexOf('src="expression_plan.js"')>html.indexOf('src="designer_lab.js"'));
  assert.match(fs.readFileSync('bridge.py','utf8'),/"\/expression_plan.js"/);
  for(const id of ['file','hash','direction','depth','curve','part','alias'])
    assert.match(html,new RegExp('<label>[^<]+<(input|select) id="gesture-'+id+'"'));
  for(const id of ['save','reset','clear','print','copy'])assert.match(html,new RegExp('<button type="button"[^>]*id="gesture-'+id+'"'));
  assert.match(html,/id="gesture-status" role="status"/);
});
test('108 guided choices agree with DX, read back without replacing controls',async()=>{
  const {edit,save,open,g,get}=page();
  for(const engine of ['AWM2','FM-X','AN-X']){
    edit('lab-engine',engine);
    for(const t of get('lab-target').children) for(const source of ['m6_channel','external_channel','external_poly'])
      for(const slot of ['1','2','3','4']){
        edit('lab-source',source); edit('lab-target',t.value); edit('lab-slot',slot);
        const raw=await save(), obj=JSON.parse(raw);
        const row=matrix.find(x=>x.engine===engine && x.table===obj.table && x.target===obj.route.target);
        assert.equal(row.id,obj.id);
        assert.equal(obj.status,row.id===null?'unavailable':slot==='1' && source!=='external_poly'?'blocked_conflict':'blocked_incomplete');
        assert.match(await open(raw),/Opened/);
        assert.match(g('view').textContent,/Untrusted/);
      }
  }
});
test('43 real GF packets including multi-route CAT/PAT and unavailable paths',async()=>{
  assert.equal(packets.length,43);
  const {edit,open,g}=page();
  for(const raw of packets){
    const {request,review}=JSON.parse(raw).body;
    edit('lab-engine',request.inventory.engine);
    edit('gesture-part',String(request.inventory.part));
    edit('gesture-hash',request.inventory.sha256);
    assert.match(await open(raw+'\n'),/Opened/);
    for(const r of review) assert.ok(g('view').textContent.includes(r.summary));
    assert.match(g('view').textContent,/unverified/);
  }
});
test('manual sketch persists across cancel, failures and separate file view',async()=>{
  const {edit,save,open,g}=page();
  edit('gesture-depth','strong'); edit('gesture-direction','decrease');
  const raw=await save();
  g('reset').onclick();
  assert.equal(JSON.parse(await save()).route.override,null);
  await open(raw);
  const before=g('view').textContent;
  assert.match(before,/manual.*original idea/);
  for(const bad of [null,'{',' '.repeat(32769),new Blob([new Uint8Array([255])]),
    {size:1,arrayBuffer:async()=>{throw Error();}},raw.replace('{','{"schema":"fake",'),
    raw.replace('m6_channel','external_poly'),raw.replace('ordinary','key_specific'),
    raw.replace('"slot":1','"slot":5'),raw.replace('stage-1','<img>'),raw.replace('stage-1','stage-2'),
    raw.replace('element_cutoff','operator_output'),raw.replace('{','{"approved":true,')]){
    if(bad===null)await open(bad);else assert.match(await open(bad),/Previous review retained/);
    assert.equal(g('view').textContent,before);
    assert.equal(g('direction').value,'increase');
  }
});
test('rehashed GF authority, occupancy and duplicate mutations refused',async()=>{
  const {edit,g,open}=page();
  const raw=packets.at(-1);
  const canonical=x=>Array.isArray(x)?'['+x.map(canonical).join(',')+']':x&&typeof x==='object'?
    '{'+Object.keys(x).sort().map(k=>JSON.stringify(k)+':'+canonical(x[k])).join(',')+'}':
    JSON.stringify(x).replaceAll('·','\\u00b7');
  assert.equal(canonical(JSON.parse(raw)),raw);
  edit('gesture-hash',JSON.parse(raw).body.request.inventory.sha256);
  for(const mutate of [b=>b.applied=true,b=>b.approved=true,b=>b.assignment_proven=true,
    b=>b.midi_authorized=true,b=>b.receipt={},b=>b.review[0].summary='<script>',
    b=>b.request.inventory.part_enabled=[],b=>b.request.routes.push(b.request.routes[0]),
    b=>b.request.routes[1].source='m6_channel',b=>b.request.preserve.key_slots=[5]]){
    const o=JSON.parse(raw);
    mutate(o.body);
    o.sha256=createHash('sha256').update(canonical(o.body)).digest('hex');
    assert.match(await open(canonical(o)),/Could not/);
    assert.equal(g('view').textContent,'');
  }
});
test('profile changes invalidate current and pending imports, late reads cannot replace newer views',async()=>{
  const {edit,g,open,save}=page();
  const raw=packets.at(-1), hash=JSON.parse(raw).body.request.inventory.sha256;
  assert.match(await open(raw),/Could not/);
  for(const [id,value,prior] of [['gesture-alias','different','stage-1'],['gesture-part','2','1'],
    ['lab-engine','FM-X','AWM2'],['gesture-hash','0'.repeat(64),hash]]){
    edit('gesture-hash',hash);
    assert.match(await open(raw),/Opened/);
    edit(id,value);
    assert.equal(g('view').textContent,'');
    assert.match(await open(raw),/Could not/);
    edit(id,prior);
  }
  let finish;
  const late={size:raw.length,arrayBuffer:()=>new Promise(resolve=>{finish=()=>resolve(Buffer.from(raw));})};
  const first=open(late);
  await open(await save());finish();await first;
  assert.match(g('view').textContent,/Research example/);
  const second=open(late);
  g('clear').onclick();finish();await second;
  assert.equal(g('view').textContent,'');
});
test('printable reviews distinguish saved choices from current gesture',async()=>{
  const {g,files,save,open,edit}=page();
  edit('gesture-depth','strong');
  await open(await save());
  edit('gesture-depth','moderate');
  g('print').onclick({currentTarget:g('print')});
  const text=await files.at(-1).text();
  assert.match(text,/moderate/); assert.match(text,/No assignment/);
  g('copy').onclick();
  const review=await files.at(-1).text();
  assert.match(review,/Untrusted/);assert.match(review,/strong/);assert.doesNotMatch(review,/moderate/);
  g('clear').onclick();
  assert.equal(g('copy').disabled,true);
});
