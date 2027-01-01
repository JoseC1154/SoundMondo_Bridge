// FILE: designer_hybrid.js
// Browser-only subset of experiments/hybrid_builder/plan.py. No asset or device access.
(() => {
  'use strict';
  // Display name, pool, cost assumption, suggested destination, H0 ordinary page, dependency.
  const roles = {
    'grand piano':['Grand Piano','preset_awm2',4,'element_cutoff',200,'Check the factory piano and its Elements.'],
    'fm keys':['Fm Keys','fm_x',1,'operator_output',200,'Check the factory keys and operator roles.'],
    'velvet relay':['Velvet Relay','fm_x',1,'operator_output',200,'Reviewed whole Performance only. Part reuse is unverified.'],
    'my sample':['My Sample','user_awm2',1,'element_level',199,'Original takes and a verified Waveform map required.'],
    'air pad':['Air Pad','an_x',1,'filter_cutoff',201,'Design only. Choose and verify a pad.'],
    'library strings':['Library Strings','user_awm2',2,'element_level',199,'Library identity, waveform family and memory unknown.'],
    'soft strings':['Soft Strings','preset_awm2',2,'element_level',199,'Check the factory strings and their Elements.'],
    bass:['Bass','preset_awm2',1,null,null,'Reserved independently. Muted with keyboard control off.']
  };
  const labels = {preset_awm2:'Factory AWM2',user_awm2:'User AWM2',fm_x:'FM-X',an_x:'AN-X',awm2:'Combined AWM2'};
  const pressure = {none:'None',m6_channel:'M6 channel',external_channel:'External channel',
    external_poly:'External poly',m6_poly:'M6 keybed poly'};
  const profiles = {
    Worship:[['grand piano'],['velvet relay',80,127],['my sample'],['air pad'],['bass']],
    Ambient:[['my sample',1,79],['fm keys',80,127],['air pad'],['library strings']]
  };
  function check(ok, message) { if (!ok) throw Error(message); }
  function fields(obj, keys) {
    check(obj && Object.getPrototypeOf(obj) === Object.prototype &&
      Object.keys(obj).sort().join(' ') === keys.split(' ').sort().join(' ') &&
      keys.split(' ').every(k => Object.hasOwn(obj,k)), 'Unexpected plan fields.');
  }
  const valid = (n,min,max) => Number.isInteger(n) && n >= min && n <= max;
  function layer(slot,source,low=1,high=127) {
    const [name,,cost,target] = roles[source];
    const muted = source === 'bass';
    return {slot:muted?8:slot,name,source,cost,notes:[21,108],velocities:[low,high],
      permission_for:null,muted,keyboard_control:!muted,pressure:target?{source:'m6_channel',target}:null};
  }
  function example(key) {
    check(Object.hasOwn(profiles,key),'Choose a listed sketch.');
    return {schema:'hybrid-sketch/1',sounding:{held:6,sustained:3,releasing:2},
      parts:profiles[key].map((args,i)=>layer(i+1,...args))};
  }
  function expression(p) {
    if (p.pressure === null) return {status:'none'};
    fields(p.pressure,'source target');
    const {source,target} = p.pressure, role = roles[p.source];
    check(typeof source === 'string' && Object.hasOwn(pressure,source) && source !== 'none' &&
      (target === role[3] || target === 'volume'), 'Choose a listed pressure suggestion.');
    const poly = source === 'external_poly';
    if (source === 'm6_poly' || (poly && target === 'volume')) return {status:'unavailable'};
    return {status:'documented_only',assignment:'unverified',table:poly?'key_specific':'ordinary',
      page:poly?207:target === 'volume'?199:role[4]};
  }
  function estimate(active,count) {
    // Evaluate shared ESP cost before taking maxima, including crossing key/strike splits.
    const hw = {preset_awm2:0,user_awm2:0,fm_x:0,an_x:0};
    let combined = 0;
    for (const a of active) for (const b of active) {
      const note = a.notes[0], strike = b.velocities[0];
      const use = {preset_awm2:0,user_awm2:0,fm_x:0,an_x:0};
      for (const p of active) if (p.notes[0]<=note && note<=p.notes[1] &&
        p.velocities[0]<=strike && strike<=p.velocities[1]) use[roles[p.source][1]] += count*p.cost;
      for (const k of Object.keys(hw)) hw[k] = Math.max(hw[k],use[k]);
      combined = Math.max(combined,use.preset_awm2+use.user_awm2);
    }
    function pools(costs) {
      return Object.fromEntries(Object.entries(costs).map(([k,demand])=>{
        const ceiling = k === 'an_x'?16:128;
        return [k,{demand,ceiling,exceeded:demand>ceiling}];
      }));
    }
    return {montage_m_3_00:pools(hw),esp_3_0_1:pools({awm2:combined,fm_x:hw.fm_x,an_x:hw.an_x})};
  }
  function review(plan) {
    fields(plan,'schema sounding parts');
    fields(plan.sounding,'held sustained releasing');
    const {parts,sounding} = plan;
    check(plan.schema === 'hybrid-sketch/1' && Array.isArray(parts) && valid(parts.length,2,8),'Use two to seven active layers.');
    const count = sounding.held+sounding.sustained+sounding.releasing;
    check(Object.values(sounding).every(n=>valid(n,0,512)) && count>0,'Enter 0–512 in each note count and include at least one sounding note.');
    const names = new Set(), slots = new Set(), warnings = [], expressions = [], shared = [];
    let bytes = 0;
    for (const p of parts) {
      fields(p,'slot name source cost notes velocities muted keyboard_control permission_for pressure');
      const {slot,name,source} = p, bass = slot === 8;
      check(valid(slot,1,8) && !slots.has(slot),'Give each layer a different Part number.');
      slots.add(slot);
      check(typeof name === 'string' && /^[a-z0-9][a-z0-9 -]{0,23}$/i.test(name) &&
        name.trim()===name && !name.includes('  ') && !names.has(name.toLowerCase()),
        'Use distinct names of 1–24 letters, numbers, single spaces or hyphens.');
      names.add(name.toLowerCase());
      check(typeof source==='string' && Object.hasOwn(roles,source) && (source==='bass')===bass &&
        p.muted===bass && p.keyboard_control===!bass && (!bass || p.pressure===null),'Check source and reserved bass.');
      check(p.permission_for===null || p.permission_for===source,'Recheck source permission.');
      check(valid(p.cost,1,128),'Enter 1–128 voices per note.');
      for (const [zone,min] of [[p.notes,0],[p.velocities,1]]) {
        check(Array.isArray(zone) && zone.length===2 && valid(zone[0],min,127) && valid(zone[1],zone[0],127),
          'Part '+slot+' needs ordered notes (0–127) and velocities (1–127).');
      }
      if (source==='my sample') {
        check(p.notes[0]>=21 && p.notes[1]<=108,'Keep My Sample inside the assumed 21–108 map.');
        bytes += 45*2*44100*2;
      }
      const e = expression(p);
      expressions.push(e);
      if (e.table==='ordinary') shared.push(slot);
      warnings.push('Part '+slot+' · '+(p.permission_for?'Permission declared only. ':'Permission pending. ')+roles[source][5]);
      if (e.status==='unavailable') warnings.push('Part '+slot+' · Pressure unavailable for this combination.');
    }
    const active = parts.filter(p=>!p.muted), pairs = [];
    check(active.length>=2,'Include at least two active Parts.');
    active.forEach((a,i)=>active.slice(i+1).forEach(b=>{
      if (['notes','velocities'].every(k=>a[k][0]<=b[k][1] && b[k][0]<=a[k][1])) pairs.push([a.slot,b.slot]);
    }));
    if (shared.length>1) warnings.push('Channel pressure could move Parts '+shared.join(', ')+' together.');
    return {voices:estimate(active,count),expressions,warnings,overlapping_slots:pairs,original_pcm_bytes_scenario:bytes};
  }
  if (typeof document==='undefined') {
    if (typeof module!=='undefined') module.exports={example,review,mount};
    return;
  }
  mount(document);

  function mount(doc) {
    const root = doc.getElementById('lab-hybrid');
    function add(parent,tag,text='') {
      const node = doc.createElement(tag);
      node.textContent = text;
      parent.append(node);
      return node;
    }
    function grid(parent,cls='hy-fields') {
      const div = add(parent,'div');
      div.className = cls;
      return div;
    }
    function button(parent,label,action) {
      const b = add(parent,'button',label);
      b.type = 'button';
      b.onclick = action;
      return b;
    }
    function input(parent,label,value,min,max) {
      const el = add(add(parent,'label',label),'input');
      el.autocomplete = 'off';
      if (min!==undefined) {
        el.type='number';
        el.min=min;
        el.max=max;
      } else if (typeof value==='boolean') {
        el.type='checkbox';
        el.checked=value;
        return el;
      } else {
        el.type='text';
        el.maxLength=24;
      }
      el.value=String(value);
      return el;
    }
    function select(parent,label,items,value) {
      const el = add(add(parent,'label',label),'select');
      el.autocomplete='off';
      for (const [key,text] of Object.entries(items)) add(el,'option',text).value=key;
      el.value=String(value);
      return el;
    }
    const num = el => /^\d{1,3}$/.test(el.value)?Number(el.value):NaN;
    const editor=add(root,'section'), aside=add(root,'aside');
    add(editor,'h3','Hybrid Instrument Builder');
    add(editor,'p','Plan only · No sounds loaded, routed or exported. Start Worship or Start Ambient replaces all layer edits, counts and permissions.');
    const starts=grid(editor,'lab-bar');
    for (const key of Object.keys(profiles)) button(starts,'Start '+key,()=>load(key));
    const story=add(editor,'p');
    const status=add(editor,'div');
    status.setAttribute('role','status');
    status.setAttribute('aria-atomic','true');
    const parts=add(editor,'div'), bar=grid(editor,'lab-bar');
    const rows=[];
    const plus=button(bar,'Add layer',()=>{
      const taken=rows.map(row=>row.read().slot);
      const slot=[1,2,3,4,5,6,7].find(n=>!taken.includes(n));
      if (!slot) return;
      const p=layer(slot,'soft strings');
      p.name='Layer '+slot;
      insert(p);
      refresh();
      rows.at(-1).focus();
    });
    const bass=button(bar,'Reserve muted bass',()=>{
      if (rows.some(row=>row.bass)) return;
      insert(layer(8,'bass'));
      refresh();
      rows.at(-1).focus();
    });
    const heading=add(aside,'h3','Try a sustained chord');
    heading.tabIndex=-1;
    aside.setAttribute('aria-label','Voice estimates and dependencies');
    button(starts,'Review estimates',()=>heading.focus());
    add(aside,'p','Count each sounding note once. Costs are assumptions per note. Separate peaks may occur on different strikes.');
    const counters=grid(aside);
    const counts=Object.fromEntries(['held','sustained','releasing'].map((k,i)=>
      [k,input(counters,['Held','Pedal only','Release tails'][i],0,0,512)]));
    const report=add(aside,'div');
    add(aside,'p','Check Scenes, existing assignments and headroom separately. Actual voice use, available memory and ESP response are unknown. Permission is a declaration for this plan only.');
    button(aside,'Back to layers',()=>rows[0].focus());
    function insert(p) {
      const box=add(parts,'fieldset'), title=add(box,'legend'), top=grid(box);
      const reserved=p.muted;
      const slot=input(top,'Part',p.slot,1,reserved?8:7);
      slot.disabled=reserved;
      const name=input(top,'Role name',p.name);
      const choices=Object.fromEntries(Object.entries(roles).filter(([s])=>(s==='bass')===reserved)
        .map(([s,[title,pool]])=>[s,(s==='fm keys'?'FM Keys':title)+' · '+labels[pool]]));
      const role=select(box,'Source and engine (resets name, cost, pressure and permission)',choices,p.source);
      role.disabled=reserved;
      const engine=add(box,'p');
      const bands=grid(box);
      const notes=[input(bands,'Low note',p.notes[0],0,127),input(bands,'High note',p.notes[1],0,127)];
      const velocities=[input(bands,'Softest',p.velocities[0],1,127),input(bands,'Hardest',p.velocities[1],1,127)];
      const cost=input(bands,'Voices per note',p.cost,1,128);
      const gesture=grid(box);
      const control=select(gesture,'Aftertouch',pressure,p.pressure?.source||'none');
      const target=select(gesture,'Destination',{suggested:'Suggested',volume:'Part volume'},'suggested');
      gesture.hidden=reserved;
      const advice=add(box,'p');
      const consent=input(box,'I have permission for this source ',false);
      const remove=button(box,'Remove layer',()=>{
        rows.splice(rows.indexOf(row),1);
        box.remove();
        refresh();
        (reserved?bass:plus).focus();
      });
      let bound=p.source;
      function sync() {
        if (role.value!==bound) {
          bound=role.value;
          consent.checked=false;
          control.value='m6_channel';
          target.value='suggested';
          if (Object.hasOwn(choices,bound)) {
            cost.value=String(roles[bound][2]);
            name.value=roles[bound][0];
          }
        }
      }
      role.onchange=sync;
      const row={bass:reserved,remove,focus:()=>name.focus(),read(){
        sync();
        const s=role.value;
        check(Object.hasOwn(choices,s),'Choose a listed layer.');
        check(['suggested','volume'].includes(target.value),'Choose a listed destination.');
        target.disabled=control.value==='none';
        return {slot:num(slot),name:name.value,source:s,notes:notes.map(num),velocities:velocities.map(num),
          cost:num(cost),muted:reserved,keyboard_control:!reserved,permission_for:consent.checked?s:null,
          pressure:control.value==='none'?null:{source:control.value,target:target.value==='volume'?'volume':roles[s][3]}};
      },paint(part,e){
        title.textContent='Part '+part.slot+' · '+part.name;
        engine.textContent=labels[roles[part.source][1]]+(reserved?' · Muted · keyboard control off':'');
        advice.textContent=part.pressure?part.pressure.target.replaceAll('_',' ')+
          (e.status==='unavailable'?' · Unavailable':' · H0 p. '+e.page+' · Documented, routing unverified'):'No pressure suggestion';
        if (e.status==='documented_only') {
          advice.textContent+=' · '+(e.table==='key_specific'?'Per note':'Shared across the channel');
          if (part.pressure.target==='operator_output') advice.textContent+='. The algorithm determines how tone or level may change.';
        }
      },clear(){
        title.textContent=reserved?'Part 8 · Muted bass':'Layer '+(rows.indexOf(row)+1);
        engine.textContent=advice.textContent='';
      }};
      rows.push(row);
    }
    function refresh() {
      const active=rows.filter(r=>!r.bass).length;
      plus.disabled=active>=7;
      bass.disabled=rows.length!==active;
      report.replaceChildren();
      for (const row of rows) {
        row.clear();
        row.remove.disabled=!row.bass && active<=2;
      }
      try {
        const plan={schema:'hybrid-sketch/1',parts:rows.map(row=>row.read()),
          sounding:Object.fromEntries(Object.entries(counts).map(([k,v])=>[k,num(v)]))};
        const result=review(plan);
        rows.forEach((row,i)=>row.paint(plan.parts[i],result.expressions[i]));
        const pairs=result.overlapping_slots.map(pair=>pair.join(' + '));
        const over=Object.values(result.voices).some(model=>Object.values(model).some(pool=>pool.exceeded));
        status.textContent=active+' active layers · Plan only'+(over?' · Voice budget exceeded':'')+
          '\nOverlapping Parts · '+(pairs.join(', ')||'none');
        for (const [key,title] of [['montage_m_3_00','MONTAGE M 3.00'],['esp_3_0_1','ESP 3.0.1']]) {
          add(report,'h4',title+' · estimated voices');
          for (const [pool,{demand,ceiling,exceeded}] of Object.entries(result.voices[key])) {
            const line=add(report,'p',labels[pool]+' · '+demand+' / '+ceiling+(exceeded?' · over budget':''));
            const meter=add(line,'meter');
            meter.max=ceiling;
            meter.value=Math.min(demand,ceiling);
            meter.setAttribute('aria-hidden','true');
          }
        }
        const bytes=result.original_pcm_bytes_scenario;
        if (bytes) add(report,'p','My Sample · '+bytes.toLocaleString('en-US')+' original PCM bytes assuming 15 roots × 3 velocities, 2 s mono PCM16 at 44.1 kHz per take. Library size unknown.');
        add(report,'h4','Before building');
        const list=add(report,'ul');
        for (const warning of result.warnings) add(list,'li',warning);
      } catch (err) {
        report.replaceChildren();
        status.textContent='No estimate · '+err.message;
      }
    }
    function load(key) {
      const p=example(key);
      story.textContent=key==='Worship'?'Starting idea · Keep piano, sample and pad under the electric keys that join on firm strikes.':
        'Starting idea · Hand the attack from your sample to FM keys as you play harder. Keep pad and strings underneath.';
      rows.length=0;
      parts.replaceChildren();
      for (const item of p.parts) insert(item);
      for (const k of Object.keys(counts)) counts[k].value=String(p.sounding[k]);
      refresh();
    }
    root.oninput=root.onchange=refresh;
    load('Worship');
    doc.getElementById('hybrid-open').hidden=false;
  }
})();
