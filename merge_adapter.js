// SoundMondo Bridge | merge adapter | source signature: smbridge-merge-v1
// Inserted at runtime into the pinned, sandboxed upstream Library Builder.
let bridgeOutput;
const originalDownload = triggerBinaryDownload;
triggerBinaryDownload = (bytes, name) => {
  if (!bridgeOutput) return originalDownload(bytes, name);
  bridgeOutput.bytes = new Uint8Array(bytes).slice().buffer;
};
window.addEventListener('message', async e => {
  if (e.source !== parent || e.data?.type !== 'merge' || bridgeOutput) return;
  const {id, inputs} = e.data;
  bridgeOutput = {};
  try {
    if (!Array.isArray(inputs) || !inputs.length || inputs.length > 32) throw Error('Select 1–32 performances.');
    files.length = selection.length = 0;
    for (const {bytes} of inputs) {
      if (!(bytes instanceof ArrayBuffer) || bytes.byteLength > 8_000_000) throw Error('Invalid converted performance.');
      await loadFiles([new File([bytes], 'Performance.Y2L')]);
      const f = files[files.length - 1];
      const entries = f?.epfm?.entries.filter(row => row.dataLen > 0) || [];
      if (!f?.ok || entries.length !== 1) throw Error('Expected one playable performance per source.');
      const perfIdx = f.epfm.entries.indexOf(entries[0]);
      selection.push({fileIdx:f.idx, perfIdx, origSlot:perfIdx, name:entries[0].name});
    }
    $('modeSelect').value = 'compact';
    $('exportFormat').value = 'Y2L';
    $('baseFileSelect').value = '';
    if (hasPartialClassicTranscodeWarnings()) throw Error('Forge flagged a dependency or compatibility warning.');
    exportMergeToY2L();
    const bytes = bridgeOutput.bytes;
    if (!bytes) throw Error('Forge did not produce a combined library.');
    const result = parseEPFM(parseYSFC(bytes));
    const names = result?.entries.filter(row => row.dataLen > 0).map(row => row.name);
    if (JSON.stringify(names) !== JSON.stringify(selection.map(row => row.name))) {
      throw Error('Output performance names, count, or order did not match.');
    }
    parent.postMessage({type:'merged',id,bytes,names}, '*', [bytes]);
  } catch (err) {
    parent.postMessage({type:'merged',id,error:String(err.message||err)}, '*');
  } finally {
    bridgeOutput = null;
  }
});
