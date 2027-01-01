// FILE: sample_layout.js
// Browser subset of sample_kitchen.resources and auto_sampler. No map or audio access.
(() => {
  'use strict';
  function check(ok, message) { if (!ok) throw Error(message); }
  function integer(n, lo, hi, name) {
    check(Number.isInteger(n) && n >= lo && n <= hi, name+' must be a whole number from '+lo+' to '+hi+'.');
    return n;
  }

  // resources.template profiles. None of the evenly spaced guides have half ties.
  function guide(size) {
    const dimensions = {45:[15,3],180:[30,6],1056:[88,12]};
    const spread = (n,a,b) => Array.from({length:n}, (_,i)=>a+Math.round(i*(b-a)/(n-1)));
    if (size === 1) return {low:60,high:60,roots:[60],strikes:[80]};
    if (size === 9) return {low:48,high:72,roots:[48,60,72],strikes:[40,80,120]};
    check(Number.isInteger(size) && Object.hasOwn(dimensions,size),'Choose a listed size.');
    const [r,v] = dimensions[size];
    return {low:21,high:108,roots:spread(r,21,108),strikes:spread(v,16,120)};
  }

  function bands(values, lo, hi, cap, label) {
    check(Array.isArray(values) && values.length >= 1 && values.length <= cap,
      'Enter 1–'+cap+' '+label+'.');
    for (let i=0;i<values.length;i++) {
      integer(values[i],lo,hi,label);
      check(!i || values[i]>values[i-1],label+' must increase without duplicates.');
    }
    // Same inclusive midpoints as resources.bands. Compute each cut once.
    let start=lo;
    return values.map((center,i)=>{
      const end=i+1===values.length ? hi : Math.floor((center+values[i+1])/2);
      const row=[center,start,end];
      start=end+1;
      return row;
    });
  }

  function plan(input) {
    const fields=['low','high','roots','strikes','bits','channels','rate','ms','batch','count'];
    check(input && Object.keys(input).length===fields.length && fields.every(k=>Object.hasOwn(input,k)),
      'Incomplete or unexpected layout fields.');
    const {low,high,roots,strikes,bits,channels,rate,ms,batch,count}=input;
    integer(low,1,127,'Lowest note');
    integer(high,low,127,'Highest note');
    const keys=bands(roots,low,high,88,'Roots'), velocities=bands(strikes,1,127,12,'Strikes');
    check([44100,48000].includes(rate) && [16,24].includes(bits) && [1,2].includes(channels),
      'Choose a listed PCM format, rate and channel count.');
    integer(ms,200,30000,'Take length');
    integer(batch,1,1056,'Batch size');
    const takes=keys.length*velocities.length;
    if (count!==null) integer(count,0,takes,'Collected count');
    const frames=Math.ceil(ms*rate/1000), pcm=frames*channels*(bits/8);
    const slots=[], groups=[];
    let stretch=0;
    for (const [root,left,right] of keys) {
      stretch=Math.max(stretch,root-left,right-root);
      for (const [velocity,soft,loud] of velocities) {
        const index=slots.length;
        if (index%batch===0) groups.push({first:index+1,last:Math.min(index+batch,takes)});
        slots.push({id:'n'+String(root).padStart(3,'0')+'-v'+String(velocity).padStart(3,'0'),
          root,velocity,notes:[left,right],velocities:[soft,loud],group:groups.length});
      }
    }
    return {schema:'sk-layout/1',keys,velocities,slots,groups,stretch,frames,takes,
      bits,channels,rate,ms,batch,count,pcmBytes:pcm*takes,wavBytes:(pcm+44+pcm%2)*takes,
      sessionMs:(ms+500)*takes,remaining:count===null?null:takes-count,
      status:count===null?'unknown':count<takes?'incomplete':'count_only',
      captureAuthorized:false,exportAuthorized:false,target:'unverified'};
  }

  if (typeof module!=='undefined' && module.exports) {
    module.exports={guide,plan};
    return;
  }
  const el=k=>document.getElementById('layout-'+k);
  const box=document.getElementById('lab-layout');
  if (!box) return;
  function decimal(text) {
    check(typeof text==='string' && text.length<=5 && /^(0|[1-9][0-9]*)$/.test(text),
      'Use whole decimal numbers without leading zeros.');
    return Number(text);
  }
  function list(key,limit) {
    const text=el(key).value;
    check(text.length<=limit,'The list is too long.');
    return text.split(',').map(part=>decimal(part.trim()));
  }
  function clear(message) {
    el('status').textContent='No estimate. '+message;
    for (const k of ['keys','bands','groups']) el(k).textContent='';
  }
  function update() {
    try {
      const value=k=>decimal(el(k).value);
      const p=plan({low:value('low'),high:value('high'),roots:list('roots',440),
        strikes:list('strikes',60),bits:value('bits'),channels:value('channels'),
        rate:value('rate'),ms:value('ms'),batch:value('batch'),
        count:el('count').value===''?null:value('count')});
      const fmt=n=>n.toLocaleString('en-US');
      const progress=p.remaining===null?'Collection status unknown.':
        p.remaining?'Incomplete · '+p.remaining+(p.remaining===1?' take':' takes')+' left by count.':'Count reached. Individual takes remain unverified.';
      const units=(n,label)=>n+' '+label+(n===1?'':label==='batch'?'es':'s');
      el('status').textContent=[
        units(p.keys.length,'root')+' × '+units(p.velocities.length,'strike')+' · '+units(p.takes,'take')+' · '+units(p.groups.length,'batch'),
        'Maximum pitch shift · '+p.stretch+' semitones · '+fmt(p.frames)+' frames per take',
        fmt(p.pcmBytes)+' raw PCM bytes · '+fmt(p.wavBytes)+' bytes as plain WAVs · '+fmt(p.sessionMs/1000)+' s estimated',
        progress+' Planning only.'
      ].join('\n');
      const rows=axis=>axis.map(([center,a,b])=>center+' → '+a+'–'+b).join(' · ');
      el('keys').textContent='Root → notes · '+rows(p.keys);
      el('bands').textContent='Strike → velocities · '+rows(p.velocities);
      const range=g=>g.first+'–'+g.last;
      el('groups').textContent='Take numbers by batch · '+(p.groups.length<=16 ?
        p.groups.map(range).join(' · ') : range(p.groups[0])+' … '+range(p.groups.at(-1))+
        ' (groups of '+p.batch+' until the last)');
    } catch (error) { clear(error.message); }
  }
  function load() {
    try {
      const preset=guide(decimal(document.getElementById('lab-size').value));
      for (const [key,value] of Object.entries(preset)) el(key).value=String(value);
      el('count').value='';
      update();
    } catch (error) { clear(error.message); }
  }
  el('load').onclick=load;
  box.oninput=event=>{
    if (event.target!==el('count') && event.target!==el('batch')) el('count').value='';
    update();
  };
  box.onchange=box.oninput;
  load();
})();
