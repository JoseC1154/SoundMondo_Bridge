// FILE: demo_capture.js
// One bounded mono input, no audio outputs. Stop accepting samples even if
// the UI thread is late. The owning page closes the context and all tracks.
class DemoCapture extends AudioWorkletProcessor {
  constructor() {
    super();
    this.left=12*sampleRate;
  }
  process(inputs) {
    const samples=inputs[0]?.[0];
    if (!samples?.length) return true;
    const block=samples.slice(0,this.left);
    this.left-=block.length;
    this.port.postMessage(block,[block.buffer]);
    return this.left>0;
  }
}
registerProcessor('demo-capture',DemoCapture);
