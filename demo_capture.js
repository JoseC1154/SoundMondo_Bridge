// FILE: demo_capture.js
// One bounded mono input, no audio outputs. Stop accepting samples even if
// the UI thread is late. The owning page closes the context and all tracks.
class DemoCapture extends AudioWorkletProcessor {
  constructor() {
    super();
    this.left=12*sampleRate;
    this.next=null;
    this.warmup=true;
  }
  process(inputs) {
    const samples=inputs[0]?.[0];
    // Chromium can report frame zero on the initialization callback.
    // Start the capture on the next quantum, before assigning offset zero.
    if (this.warmup) { this.warmup=false; return true; }
    // A silent quantum still has samples. A missing quantum is a capture error.
    if (!samples?.length || (this.next!==null && this.next!==currentFrame)) {
      this.port.postMessage({gap:true});
      return false;
    }
    this.next=currentFrame+samples.length;
    const block=samples.slice(0,this.left);
    const offset=12*sampleRate-this.left;
    this.left-=block.length; // Transfer detaches the buffer.
    this.port.postMessage({frame:currentFrame,offset,block},[block.buffer]);
    return this.left>0;
  }
}
registerProcessor('demo-capture',DemoCapture);
