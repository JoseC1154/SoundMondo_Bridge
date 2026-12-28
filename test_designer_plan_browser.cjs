// SoundMondo Bridge | local planning UI tests | source signature: smbridge-plan-browser-v1
// Optional Playwright smoke test. Run against a local Bridge with pinned Forge.
const assert = require('node:assert/strict');
const {chromium} = require('playwright');
const base = new URL(process.env.BRIDGE_URL || 'http://127.0.0.1:8765');
assert(['localhost','127.0.0.1'].includes(base.hostname) && base.protocol === 'http:');

async function run() {
  const browser = await chromium.launch({executablePath:process.env.CHROMIUM_PATH});
  try {
    const page = await browser.newPage();
    page.setDefaultTimeout(5000);
    const errors = [], posts = [];
    page.on('pageerror', e => errors.push(e.message));
    page.on('request', req => {
      if (req.method() === 'POST') posts.push(new URL(req.url()).pathname);
    });
    await page.addInitScript(() => {
      window.midiCalls = 0;
      Object.defineProperty(navigator,'requestMIDIAccess',{value:()=>{ window.midiCalls++; throw Error('No MIDI'); }});
    });
    await page.route('**/*', r => new URL(r.request().url()).origin === base.origin ? r.continue() : r.abort());
    await page.goto(base.origin);
    await page.click('.nav-btn[data-view="designer"]');
    const brief = page.locator('#plan-brief'), model = page.locator('#plan-model');
    const submit = page.locator('#plan-form button'), result = page.locator('#plan-result');
    const status = page.locator('#plan-status'), api = '**/api/designer-plan';
    const wait = text => status.filter({hasText:text}).waitFor();
    assert.equal(await model.locator('option').count(),2);
    assert.equal(await result.locator('button,a,input').count(),0);
    let example;
    for (const target of ['MODX','MONTAGE M']) {
      await model.selectOption(target);
      for (const tone of ['warm','bright']) for (const pad of ['slow','soft']) {
        await brief.fill(tone+' keys with '+pad+' pad');
        const response = page.waitForResponse(api);
        await submit.click();
        example = await (await response).json();
        await wait('Server-validated plan');
        const text = await result.innerText();
        for (const value of [target,tone+' keys',pad+' pad','Target headroom 6 dB',
            'Super Knob','Proposed scenes','Availability and authorization unverified',
            'Loudness, feel and hardware recall unverified',pad==='slow'?'480 ms':'180 ms'])
          assert(text.includes(value),value);
      }
    }
    assert.equal(await result.locator('button,a,input').count(),0);
    for (const width of [1440,768,390,320]) {
      await page.setViewportSize({width,height:720});
      assert(await page.locator('#workspace').evaluate(el=>el.scrollWidth<=el.clientWidth+1));
      assert(await page.locator('#planning-preview').evaluate(el=>el.scrollWidth<=el.clientWidth+1));
    }
    const scope = page.locator('#plan-scope');
    await scope.selectOption('part');
    await brief.fill('<img src=x> soft piano');
    await submit.click();await wait('Request checked');
    assert((await result.innerText()).includes('Single playable Part'));
    assert.equal(await result.locator('img').count(),0);
    await scope.selectOption('modify');
    assert.equal(await result.innerText(),'');
    await brief.fill('Slower attack');
    await page.fill('#plan-target','16');
    assert.equal(await page.locator('#plan-form').evaluate(f=>f.checkValidity()),false);
    await page.fill('#plan-reference','Stage v2');
    for (const op of ['add','replace','refine']) {
      await page.selectOption('#plan-operation',op);
      await submit.click();await wait('Request checked');
      const text = await result.innerText();
      assert(text.includes(op+' Part 16 in Stage v2') && text.includes('Keyboard Control'));
      assert(await page.locator('#planning-preview').evaluate(el=>el.scrollWidth<=el.clientWidth+1));
    }
    await page.route(api,r=>r.fulfill({json:{schema:'designer-request/1',status:'requested',
      request:{...r.request().postDataJSON(),target:1}}}),{times:1});
    await submit.click();await wait('does not match');
    assert.equal(await result.innerText(),'');
    await scope.selectOption('performance');
    assert.equal(await brief.inputValue(),example.common.brief);
    await brief.fill('warm keys with slow pad plus bass');
    assert.equal(await result.innerText(),'');
    await submit.click();await wait('Try');
    await brief.fill(example.common.brief);
    const html = '<img src=x onerror=alert(1)>';
    example.parts[0].role = html;
    await page.route(api, r=>r.fulfill({json:example}),{times:1});
    await submit.click();await wait('Server-validated plan');
    assert((await result.innerText()).includes(html));
    assert.equal(await result.locator('img').count(),0);
    for (const mutate of [
      p=>p.model='MODX M', p=>p.schema='performance/2', p=>p.common.brief='other',
      p=>p.reference='MODX-RM-C0', p=>p.parts[0].volume=999, p=>p.parts[1].volume='46',
      p=>p.parts[1].calibration.velocities=[80,32,120], p=>p.parts[0].notes=[100,120],
      p=>p.parts[1].envelope.attack_ms=-1, p=>p.parts[0].engine=null, p=>p.parts={length:2},
      p=>p.common.headroom_db=0, p=>p.common.name={}, p=>p.controls.mod_wheel.status='verified',
      p=>p.controls.super_knob.high=null, p=>p.controls.foot_1.part=3, p=>p.scenes[1].status='programmed',
      p=>p.scenes[1].super_percent=101, p=>p.dependencies[0].id='other', p=>p.extra=true
    ]) {
      const invalid = structuredClone(example);
      mutate(invalid);
      await page.route(api,r=>r.fulfill({json:invalid}),{times:1});
      await submit.click();await wait('does not match');
      assert.equal(await result.innerText(),'');
    }
    await page.route(api, r=>r.abort(),{times:1});
    await submit.click();await wait('No plan available');
    let release;
    const stalled = new Promise(resolve=>release=resolve);
    await page.route(api,async r=>{await stalled;await r.fulfill({json:example})},{times:1});
    await submit.click();await wait('Building local plan');
    assert(await submit.isDisabled());
    await model.selectOption('MODX');
    release();
    await submit.click();await wait('Server-validated plan');
    assert((await result.innerText()).includes('MODX'));
    assert.equal(await page.evaluate(()=>window.midiCalls),0);
    assert(posts.every(path=>path==='/api/designer-plan'));
    const markup = await (await page.request.get(base.origin)).text();
    await page.route('https://preview.invalid/**',r=>{
      const path = new URL(r.request().url()).pathname;
      if (path === '/') return r.fulfill({contentType:'text/html',body:markup});
      if (['/builder.js','/midi_preview.js'].includes(path)) return r.fulfill({path:path.slice(1)});
      return r.abort();
    });
    await page.goto('https://preview.invalid/#designer');
    assert(await page.locator('#planning-preview').isHidden());
    assert.deepEqual(errors,[]);
    console.log('Planner UI passed: eight plans, four widths, inert text, errors, cancellation, local-only scope');
  } finally { await browser.close(); }
}
run().catch(error=>{console.error(error);process.exitCode=1});
