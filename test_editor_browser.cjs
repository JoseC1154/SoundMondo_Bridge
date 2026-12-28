// FILE: test_editor_browser.cjs
// Trusted local Bridge only. Private player edit is optional.
const {chromium}=require('playwright');
const fs=require('node:fs'), assert=require('node:assert/strict');
const {createHash}=require('node:crypto');
const base=new URL(process.env.BRIDGE_URL||'http://127.0.0.1:8765');
assert(base.protocol==='http:' && ['127.0.0.1','localhost'].includes(base.hostname));

async function main(){
  const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH});
  try {
    const page=await browser.newPage();
    page.setDefaultTimeout(5000);
    const errors=[],posts=[];
    page.on('pageerror',e=>errors.push(e.message));
    page.on('request',r=>{if(r.method()==='POST')posts.push(new URL(r.url()).pathname);});
    await page.addInitScript(()=>{
      window.midiCalls=0;
      Object.defineProperty(navigator,'requestMIDIAccess',{value:()=>{window.midiCalls++;throw Error();}});
    });
    await page.route('**/*',r=>new URL(r.request().url()).origin===base.origin?r.continue():r.abort());
    await page.goto(base.origin);
    const nav=view=>page.click('.nav-btn[data-view="'+view+'"]');
    await nav('library');
    const digest=b=>createHash('sha256').update(b).digest('hex');
    const samples=[Buffer.alloc(100),Buffer.alloc(17522)];
    const privateFile=process.env.SMBRIDGE_INSPECT_FIXTURE;
    if(privateFile){
      const bytes=fs.readFileSync(privateFile);
      assert.equal(digest(bytes),'f7f3d856ec996b44a055fee084dce97044faa2953ce1fc0d2efe1d5e90a915aa');
      samples.push(bytes);
    }
    await page.locator('#local-syx').setInputFiles(samples.map(buffer=>({name:'<img>.syx',buffer,mimeType:'application/octet-stream'})));
    await page.waitForFunction(n=>document.querySelectorAll('#collection li').length===n,samples.length);
    await nav('editor');
    const run=page.locator('#inspect-run'), source=page.locator('#inspect-source');
    const result=page.locator('#inspect-result'), api='**/api/editor-inspect';
    const wait=text=>page.locator('#inspect-status').filter({hasText:text}).waitFor();
    assert(await run.isDisabled());
    await source.selectOption({index:1});assert(await run.isDisabled());
    await source.selectOption({index:2});await run.click();await wait('malformed');
    if(privateFile){
      await source.selectOption({index:3});await run.click();await wait('Stored settings');
      assert.equal(await result.locator('article').count(),9);
      assert.match(await result.locator('article').nth(7).innerText(),/Volume 78/);
      assert.match(await result.locator('article').nth(5).innerText(),/Control on · Mute on/);
      for(const width of [1440,390,320]){
        await page.setViewportSize({width,height:800});
        assert(await page.locator('#workspace').evaluate(e=>e.scrollWidth<=e.clientWidth+1));
      }
      await source.selectOption({index:2});
      assert.equal(await result.innerText(),'');
    }
    const common={name:'<img>',volume:100,pan_raw:64,enabled_controller_rows:[]};
    const demo={sha256:digest(samples[1]),report:{schema:'performance-inspection/1',model:'MONTAGE M',
      evidence:{bulk_version:'1.2.0',kind:'stored-fields'},sync_authorized:false,common,
      parts:[{...common,part:1,keyboard_control:true,mute:false,engine_family:'AWM2',reverb_send:10,variation_send:2,dry_level:127}]}};
    for(const changed of [{...demo,sha256:'wrong'}, {...demo,report:{...demo.report,common:{...common,volume:999}}}]){
      await page.route(api,r=>r.fulfill({json:changed}),{times:1});
      await run.click();await wait('mismatch');assert.equal(await result.innerText(),'');
    }
    let release;
    const delay=new Promise(resolve=>release=resolve);
    await page.route(api,async r=>{await delay;await r.fulfill({json:demo});},{times:1});
    await run.click();await wait('Inspecting local');
    await source.selectOption({index:1});release();await wait('Unsupported size');
    assert.equal(await result.innerText(),'');
    await source.selectOption({index:2});
    await page.route(api,r=>r.fulfill({json:demo}),{times:1});
    await run.click();await wait('Stored settings');
    assert((await result.innerText()).includes('<img>'));assert.equal(await result.locator('img').count(),0);
    await nav('library');await page.locator('#collection li').nth(1).getByText('Remove',{exact:true}).click();
    await nav('editor');assert.equal(await result.innerText(),'');assert(await run.isDisabled());
    assert(posts.every(p=>p==='/api/editor-inspect'));
    assert.equal(await page.evaluate(()=>window.midiCalls),0);
    assert.deepEqual(errors,[]);
    console.log('Editor browser checks passed. Private fixture:',privateFile?'passed':'skipped');
  }finally{await browser.close();}
}
main().catch(e=>{console.error(e);process.exitCode=1;});
