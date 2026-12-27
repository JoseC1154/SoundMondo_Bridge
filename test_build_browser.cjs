// FILE: test_build_browser.cjs
// Offline browser API mocks for the isolated Settings build panel.
const test = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const html = require('node:fs').readFileSync('index.html','utf8');
const script = html.match(/<script id="build-script">([\s\S]*?)<\/script>/)[1];
const local = html.match(/const isLocal=.*?;/)[0];
const snapshot = {revision:'0123456789ab', state:'dirty', started:'2026-12-27T12:00:00Z', startupId:'ab12'.repeat(4)};
async function render({hostname='localhost',protocol='http:',reply=()=>Response.json(snapshot)}={}) {
  const nodes = {'build-copy':{disabled:true},'build-details':{focus(){this.focused=true}},'build-feedback':{},'build-note':{}};
  const calls = [], navigator = {};
  let selected;
  const window = {getSelection:()=>({selectAllChildren:node=>{selected=node}})};
  await vm.runInNewContext(local+'\n'+script, {
    location:{hostname,protocol}, $:id=>nodes[id], navigator, window, AbortController,
    setTimeout:fn=>setTimeout(fn,100), clearTimeout,
    fetch:(url,options)=>{calls.push({url,options});return reply(options)}
  });
  const copy=nodes['build-copy'], details=nodes['build-details'];
  assert.equal(copy.disabled,false);
  assert.match(details.textContent,/Page build unknown/);
  return {calls,copy,details,navigator,feedback:nodes['build-feedback'],selected:()=>selected};
}

test('static page never contacts a local server',async()=>{
  for(const location of [{hostname:'example.org'},{protocol:'https:'},{protocol:'file:',hostname:''}]) {
    const {calls,details}=await render(location);
    assert.equal(calls.length,0);
    assert.match(details.textContent,/Web-only preview/);
  }
});

test('local startup snapshot and copy',async()=>{
  const {calls,details,copy,navigator,feedback}=await render({hostname:'127.0.0.1'});
  assert.equal(calls.length,1);
  assert.equal(calls[0].url,'/api/build');
  assert.equal(calls[0].options.cache,'no-store');
  assert.equal(calls[0].options.redirect,'error');
  assert.equal(calls[0].options.mode,'same-origin');
  assert.equal(details.textContent,'Local Bridge at startup · 0123456789ab (dirty) · 2026-12-27T12:00:00Z · ID ab12ab12ab12ab12\nPage build unknown');
  let copied;
  navigator.clipboard={writeText:text=>{copied=text}};
  await copy.onclick();
  assert.equal(copied,details.textContent);
  assert.match(feedback.textContent,/copied/);
});

test('unknown revision and clipboard denial allow manual selection',async()=>{
  const result=await render({reply:()=>Response.json({...snapshot,revision:'unknown',state:'unknown'})});
  assert.match(result.details.textContent,/revision unknown/);
  result.navigator.clipboard={writeText:()=>Promise.reject(Error('denied'))};
  await result.copy.onclick();
  assert.equal(result.selected(),result.details);
  assert(result.details.focused);
  assert.match(result.feedback.textContent,/manually/);
});

test('reject malformed responses without reflecting server data',async()=>{
  const invalid=[null,{state:'unknown'},{state:'clean '},{revision:'<private>'},{revision:'unknown'},
    {started:'2026-02-30T00:00:00Z'},{startupId:['ab12'.repeat(4)]},{private:'user'}];
  for (const reply of [()=>new Response('private'),()=>new Response('{',{headers:{'Content-Type':'application/json'}}),
    ...invalid.map(v=>()=>Response.json(v===null?null:{...snapshot,...v}))]) {
    const {details}=await render({reply});
    assert.match(details.textContent,/Invalid build response/);
    assert.doesNotMatch(details.textContent,/private|0123456789ab/);
  }
});

test('missing, failed and stalled endpoints do not imply connection',async()=>{
  for(const reply of [()=>new Response('',{status:404}),()=>Promise.reject(Error('private')),
      ({signal})=>new Promise((_,reject)=>signal.addEventListener('abort',()=>reject(Error('timeout'))))]) {
    const {details}=await render({reply});
    assert.equal(details.textContent,'Local build details unavailable · Page build unknown');
  }
});
