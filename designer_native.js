// FILE: designer_native.js
// One fixed local recipe. No transport, staging, or persistent state.
(() => {
  'use strict';
  const source='4fed25b9643a690a49b51a1e22e57a2f6a35a6a8d22c209f8cb60f23089d6a9a';
  const target='c3b4a81dc1d275df2e27409762a496b6fc9ee1f3e977519abcae5dc9ecebff12';
  const size=15942;
  const wrong="Choose the exact factory Classic 80's DX7 EP M6 capture (15,942 bytes).";
  const digest=async data=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',data)),
    n=>n.toString(16).padStart(2,'0')).join('');
  function check(ok,message='Native verification failed. No draft available.') {
    if (!ok) throw Error(message);
  }
  function inspect(data,level,send) {
    const rows=new Map();
    let first,last;
    for (let i=0;i<data.length;) {
      const end=data.indexOf(247,i);
      check(end>=i+13 && data[i]===240 && data[i+1]===67 && data[i+2]===0 &&
        data[i+3]===127 && data[i+4]===28 && data[i+7]===13 && data[i+11]===0 &&
        data[i+5]*128+data[i+6]===end-i-8 && data.subarray(i+1,end).every(v=>v<128) &&
        data.subarray(i+7,end).reduce((sum,v)=>sum+v,0)%128===0);
      const key=data.subarray(i+8,i+12).join(',');
      check(!rows.has(key));
      first ??= key;
      last=key;
      rows.set(key,{start:i+12,sum:end-1});
      i=end+1;
    }
    check(rows.size===241 && first==='4,4,0,0' && last==='5,4,0,0');
    const common=rows.get('6,0,0,0');
    check(common && common.start+20<=common.sum);
    const title=String.fromCharCode(...data.subarray(common.start,common.start+20));
    check(["Classic 80's DX7 EP ","Classic 80's DX7 EP\0"].includes(title));
    // Same Part 1 FM-X words as experiments/native_part/readbacks.py.
    function word(key,offset,expected) {
      const row=rows.get(key);
      check(row && row.start+offset+1<row.sum);
      const low=row.start+offset+1;
      check(data[low-1]*128+data[low]===expected);
      return {low,sum:row.sum};
    }
    word('48,0,0,0',0x3c,12); // algorithm 13
    return [word('48,2,6,0',0x30,level),word('16,0,2,0',0x14,send)];
  }
  async function build(input) {
    check(input instanceof Uint8Array && input.length===size,wrong);
    const original=new Uint8Array(input);
    check(await digest(original)===source,wrong);
    const changes=inspect(original,80,12);
    const draft=original.slice();
    for (const [i,{low,sum}] of changes.entries()) {
      draft[low]=[72,21][i];
      draft[sum]=(original[sum]+original[low]-draft[low])&127;
    }
    inspect(draft,72,21);
    const allowed=new Set(changes.flatMap(({low,sum})=>[low,sum]));
    check(allowed.size===4 && draft.every((v,i)=>(v!==original[i])===allowed.has(i)));
    check(await digest(draft)===target);
    return draft;
  }
  if (typeof module!=='undefined') { module.exports={build}; return; }
  if (!isLocal) return;
  const el=id=>document.getElementById('native-relay-'+id);
  const view=document.getElementById('view-designer'), panel=el('panel');
  const file=el('file'), auth=el('auth'), ack=el('ack'), review=el('review'), save=el('save');
  let epoch=0, approved=null;
  function reset(message='') {
    epoch++;
    approved=null;
    ack.checked=false;
    save.disabled=true;
    el('ready').hidden=true;
    review.disabled=!auth.checked || !file.files.length;
    el('status').textContent=message;
  }
  function clear() {
    file.value='';
    auth.checked=false;
    reset();
  }
  file.onchange=()=>{ auth.checked=false; reset(); };
  auth.onchange=()=>reset();
  ack.onchange=()=>{ save.disabled=!(approved && ack.checked); };
  el('clear').onclick=clear;
  async function run(event,download) {
    const selected=file.files[0];
    if (!event.isTrusted || view.hidden || !auth.checked || !selected) return;
    if (download && (approved!==selected || !ack.checked)) return reset('Review this file again.');
    reset('Checking the factory capture and separate draft…');
    const id=epoch;
    review.disabled=true;
    try {
      check(selected.size===size && /\.syx$/i.test(selected.name),wrong);
      const draft=await build(new Uint8Array(await selected.arrayBuffer()));
      if (epoch!==id || view.hidden) return;
      check(file.files[0]===selected && auth.checked,'Selection changed. Review again.');
      if (download) {
        exportFile(draft,'Velvet Relay EP - native draft','.syx');
        reset('Download requested. To audition separately, import the draft in Library and choose Check & Sync. Nothing sent.');
      } else {
        approved=selected;
        el('hashes').textContent='Factory SHA-256 '+source+' · Draft SHA-256 '+target;
        el('ready').hidden=false;
        el('status').textContent='Draft verified. No file downloaded or sent.';
        review.disabled=false;
      }
    } catch (err) {
      if (epoch===id) reset(err.message===wrong ? wrong : 'Verification failed. Select the factory capture and review again.');
    }
  }
  review.onclick=e=>run(e,false);
  save.onclick=e=>run(e,true);
  new MutationObserver(()=>{ if (view.hidden) clear(); }).observe(view,{attributes:true,attributeFilter:['hidden']});
  window.addEventListener('pagehide',clear);
  clear();
  panel.hidden=false;
})();
