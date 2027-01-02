// FILE: experiments/sample_kitchen/print_map.cjs
// Fixed, bounded analyzer for print_map.py. No filenames from the print.
'use strict';
globalThis.self = {};
require('../../reference_worker.js');
async function hints() {
  const parts=[];
  let length=0;
  for await (const bytes of process.stdin) {
    length+=bytes.length;
    if(length>9*(44+6*55125)) throw Error('oversize');
    parts.push(bytes);
  }
  const all=Buffer.concat(parts), size=length/9;
  if(![44+4*55125,44+6*55125].includes(size)) throw Error('bad size');
  const result=[];
  for(let i=0;i<9;i++) {
    const file=new File([all.subarray(i*size,(i+1)*size)], 'take.wav');
    let reply;
    self.postMessage=data=>{reply=data;};
    await self.onmessage({data:{sampleNote:true,mapCheck:true,file}});
    const s=reply?.sample;
    if(s?.markerHint && (s.markerHint.root!==48+12*(i%3) ||
        s.markerHint.strike!==120-40*Math.floor(i/3))) throw Error('marker position');
    if(s?.quietMarker) {
      result.push({quietMarker:s.quietMarker});
      continue;
    }
    if(!reply?.original || !s?.hz || s.rails || s.rms<.001) result.push(null);
    else result.push(Number(s.hz.toFixed(2)));
  }
  process.stdout.write(JSON.stringify(result));
}
hints().catch(()=>{process.exitCode=1;});
