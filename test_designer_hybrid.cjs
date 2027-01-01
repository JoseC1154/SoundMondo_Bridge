// FILE: test_designer_hybrid.cjs
// Exercise the actual Designer switcher and hybrid handlers without a browser.
const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const vm = require('node:vm');
const {example,review} = require('./designer_hybrid.js');

function harness() {
  const fields = new Map(), buttons = [];
  class Element {
    children=[]; dataset={}; style={}; attributes={}; textContent=''; value='';
    classList={toggle(){}};
    constructor(tag){this.tag=tag;}
    append(...items){for (const i of items) {this.children.push(i);if (typeof i==='object') i.parent=this;}}
    replaceChildren(...items){this.children=[];this.append(...items);}
    remove(){this.parent.children.splice(this.parent.children.indexOf(this),1);}
    focus(){this.focused=true;}
    setAttribute(k,v){this.attributes[k]=v;}
    getAttribute(k){return this.attributes[k];}
    querySelectorAll(){return buttons;}
    get nodes(){return [this,...this.children.flatMap(c=>c.nodes||[])];}
    get text(){return this.nodes.map(n=>n.textContent).join(' ');}
    field(label){return this.nodes.find(n=>n.tag==='label' && n.textContent.startsWith(label)).children[0];}
    click(label){const b=this.nodes.find(n=>n.tag==='button' && n.textContent===label);assert.ok(!b.disabled); b.onclick();}
  }
  function get(id) {
    if (!fields.has(id)) fields.set(id,new Element(id));
    return fields.get(id);
  }
  for (const [,id] of fs.readFileSync('index.html','utf8').matchAll(/aria-controls="(lab-[a-z]+)" aria-expanded="false"/g)) {
    const button=get(id==='lab-hybrid'?'hybrid-open':id+'-open');
    button.setAttribute('aria-expanded','false');
    button.setAttribute('aria-controls',id);
    buttons.push(button);
  }
  assert.equal(buttons.length,3);
  const sandbox={isLocal:false,Option:Element,document:{getElementById:get,createElement:t=>new Element(t)}};
  for (const script of ['designer_lab.js','designer_hybrid.js'])
    vm.runInNewContext(fs.readFileSync(script,'utf8'),sandbox);
  const root=get('lab-hybrid');
  const edit=(label,value)=>{root.field(label).value=value;root.oninput();};
  get('hybrid-open').onclick();
  return {get,root,edit};
}

test('navigation preserves other labs and estimates',()=>{
  const {root,get}=harness();
  assert.equal(root.hidden,false);
  assert.match(root.text,/7,938,000/);
  assert.match(root.text,/Factory AWM2 · 44 \/ 128/);
  for (const name of ['lab-map','lab-route']){
    get(name+'-open').onclick();
    assert.equal(root.hidden,true);
    assert.equal(get(name).hidden,false);
  }
  get('hybrid-open').onclick();
  root.click('Start Ambient');
  assert.match(root.text,/Library identity/);
  root.click('Reserve muted bass');
  assert.match(root.text,/Muted · keyboard control off/);
  root.click('Add layer');
  assert.match(root.text,/5 active layers/);
  root.click('Remove layer');
  assert.match(root.text,/4 active layers/);
});

test('fresh permissions, unsupported pressure and overages',()=>{
  const {root,edit}=harness();
  root.field('I have').checked=true;
  root.onchange();
  assert.match(root.text,/Part 1 · Permission declared only/);
  edit('Source and engine','fm keys');
  assert.equal(root.field('I have').checked,false);
  assert.match(root.text,/Part 1 · Permission pending/);
  edit('Aftertouch','external_poly');
  assert.match(root.text,/Per note/);
  edit('Destination','volume');
  assert.match(root.text,/Pressure unavailable/);
  edit('Held','20');
  assert.match(root.text,/Voice budget exceeded/);
  root.click('Start Worship');
  assert.doesNotMatch(root.text,/Voice budget exceeded|Permission declared only/);
});

test('invalid edits clear prior numbers without markup injection',()=>{
  for (const [field,v] of [['Role name','<img src=x>'],['Low note','109'],['Softest','0'],['Hardest','128'],
      ['Held',''],['Part','2'],['Voices per note','1.5'],['Aftertouch','constructor'],
      ['Destination','<script>'],['Source and engine','__proto__']]) {
    const {root,edit}=harness();
    edit(field,v);
    assert.match(root.text,/No estimate/);
    assert.doesNotMatch(root.text,/7,938,000|<img|<script>/);
    assert.ok(!root.nodes.some(n=>['meter','img','script'].includes(n.tag)));
  }
});

test('reject stale permissions, unsupported controls, fake authority and bass edits',()=>{
  for (const mutate of [p=>p.parts[0].wave_id=1,p=>p.parts[0].permission_for='air pad',
      p=>p.parts[1].pressure.target='element_level',p=>p.parts[0].notes=[0,128],
      p=>p.parts.at(-1).keyboard_control=true,p=>p.parts.at(-1).muted=false,
      p=>p.parts[1].name='Grand Piano',p=>p.playable=true,p=>p.sounding.held=true]) {
    const p=example('Worship');
    mutate(p);
    assert.throws(()=>review(p));
  }
});
