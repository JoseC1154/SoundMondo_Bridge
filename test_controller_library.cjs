// FILE: test_controller_library.cjs
// Optional Playwright integration. Use a trusted local checkout and Bridge only.
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {createHash} = require('node:crypto');
const base = new URL(process.env.BRIDGE_URL || 'http://127.0.0.1:8765');
assert(base.protocol === 'http:' && ['127.0.0.1','localhost'].includes(base.hostname));

async function run() {
  const browser = await chromium.launch({executablePath:process.env.CHROMIUM_PATH});
  try {
    const page = await browser.newPage();
    page.setDefaultTimeout(5000);
    const errors = [], requests = [];
    page.on('pageerror',e=>errors.push(e.message));
    await page.addInitScript(()=>{
      window.midiCalls=0;
      Object.defineProperty(navigator,'requestMIDIAccess',{value:()=>{window.midiCalls++; throw Error('Unexpected MIDI');}});
    });
    let inspecting=false;
    await page.route('**/*',r=>{
      if (inspecting) {requests.push(r.request().method());return r.abort();}
      return new URL(r.request().url()).origin === base.origin ? r.continue() : r.abort();
    });
    await page.goto(base.origin);
    await page.click('.nav-btn[data-view="library"]');
    await page.waitForLoadState('networkidle');
    inspecting=true;
    const input=page.locator('#local-syx'), rows=page.locator('#collection li');
    const file=buffer=>({name:'<img>.syx',mimeType:'application/octet-stream',buffer});
    const upload=async files=>{
      await input.setInputFiles(files.map(file));
      await page.waitForFunction(()=>!document.querySelector('#local-syx').disabled);
    };
    await upload([Buffer.alloc(5000001),Buffer.alloc(2),Buffer.alloc(10),Buffer.alloc(82025)]);
    assert.equal(await rows.count(),2);
    assert.match(await page.locator('#library-status').innerText(),/Skipped 2/);
    assert.equal(await rows.locator('img').count(),0);
    for (const row of await rows.all()) {
      await row.locator('summary').click();
      assert.match(await row.innerText(),/No exact match/);
    }
    page.on('dialog',dialog=>dialog.accept());
    await page.click('#clear-library');
    assert.equal(await rows.count(),0);
    const dir=process.env.SMBRIDGE_CONTROLLER_FIXTURES;
    if (dir) {
      const files=fs.readdirSync(dir).filter(f=>f.endsWith('.syx')).map(f=>fs.readFileSync(path.join(dir,f)));
      const digest=b=>createHash('sha256').update(b).digest('hex');
      const captures=['067a60915d','f7f3d856ec','c4113ae89e'].map(prefix=>files.find(b=>digest(b).startsWith(prefix)));
      assert(captures.every(Boolean));
      await upload(captures);
      assert.equal(await rows.count(),3);
      for(const [i,expected] of [/3 warnings/,/2 warnings/,/No listed warnings · review required/].entries()) {
        const row=rows.nth(i);
        await row.locator('summary').click();
        const text=await row.innerText();
        assert.match(text,expected);
        assert.match(text,/Check & Sync/);
        assert.match(text,/Ribbon → Filter Cutoff remains enabled/);
        assert.equal(text.includes('1023/1023'),i===0);
        assert.equal(text.includes('Level risk'),i===0);
        assert.equal(text.includes('Insert A Parameter 16'),i<2);
        assert.equal(text.includes('Organ label'),i<2);
        assert.match(text,/audibility are unverified/);
      }
      for(const width of [1440,390,320]){
        await page.setViewportSize({width,height:740});
        assert(await page.locator('#collection').evaluate(el=>el.scrollWidth<=el.clientWidth+1));
      }
      await rows.first().locator('button').nth(1).click();
      assert.match(await rows.first().innerText(),/2 warnings/);
      await rows.nth(1).getByText('Remove',{exact:true}).click();
      const changed=Buffer.from(captures[0]);changed[500]^=1;
      await upload([changed]);
      assert.match(await rows.last().innerText(),/Unverified/);
      assert.equal(await rows.getByText(/3 warnings/).count(),0);
    }
    assert.deepEqual(requests,[]);
    assert.equal(await page.evaluate(()=>window.midiCalls),0);
    assert(await page.locator('#library-builder').isVisible());
    inspecting=false;
    await page.route('https://preview.invalid/**',r=>{
      const pathname=new URL(r.request().url()).pathname;
      if (pathname==='/') return r.fulfill({path:'index.html',contentType:'text/html'});
      if (['/builder.js','/midi_preview.js'].includes(pathname)) return r.fulfill({path:pathname.slice(1)});
      return r.abort();
    });
    await page.goto('https://preview.invalid/');
    await page.click('.nav-btn[data-view="library"]');
    assert(await page.locator('#library-builder').isHidden());
    assert.equal(await page.locator('.controller-report').count(),0);
    assert.deepEqual(errors,[]);
    console.log('Library controller checks passed. Private cases:',dir?'3':'skipped');
  } finally {await browser.close();}
}
run().catch(e=>{console.error(e);process.exitCode=1;});
