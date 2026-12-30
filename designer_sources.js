// FILE: designer_sources.js
// Selection only. The existing panels retain sole control of review and export.
const designerFit = (() => {
  if (!isLocal) return;
  const roles = [
    ['original',25448,'vstpreset','c634f4aff43915ca71df817a43c9b732fe47333d1537af0c3292f3bee5c04cf2','Original EP · tone or layer'],
    ['song',48663,'song','b41dbf386dd5249ec4cfb7e299107c8341599e0b5ef54cd8e336dc86233f5e0b','AX baseline song · tone only'],
    ['warm',25448,'vstpreset','53153a4e7f3364ca8e37e2fa9892bd51e00defc95260c1388158b5d65d30ef05','Warm EP · layer only'],
    ['pad',15408,'vstpreset','f31fe7f75bfe57de1c0362a160c4eb07a128125314039feb243d3bd35da65249','Dark Atmo Pad · layer only']
  ];
  const velvet = typeof velvetRecipe === 'undefined' ? null : velvetRecipe;
  if (velvet) roles.push(['classic',velvet.size,'vstpreset',velvet.source,'Classic 80s DX7 EP · Velvet Relay']);
  const ui = id => $('sources-' + id);
  const files = ui('files'), brief = ui('brief'), list = ui('list'), status = ui('status');
  const use = ui('use'), host = ui('host'), choice = ui('choice');
  const scope = $('plan-scope'), model = $('plan-model'), view = $('view-designer');
  let generation = 0, busy = false, available = new Map(), active = null, setting = false;
  const ideas = {
    W:['op1','Warmer EP','CFX + FM EP · rounder attack on firm notes'],
    B:['op1','Brighter EP','CFX + FM EP · more bite on firm notes'],
    pad:['dusk','Warm EP with an atmospheric pad','Dusk Glass · warm EP with a pad that swells under the Super Knob'],
    hall:['velvet','Mellow EP with softer tine attack and a spacious hall','Velvet Relay · a single mellow EP with a gentler attack and more hall']
  };
  let context = null;
  function interpret(value) {
    const ask = (question,choices=[]) => ({question,choices});
    const choose = (key,wording=ideas[key][1]) => ({key,kind:ideas[key][0],wording});
    const unsupported = ask('No complete recipe for that request. Keep your wording here or try a different EP tone, pad layer or hall sound. No draft prepared.');
    const raw = value.replaceAll('’',"'");
    if (!/^[ -~]{1,96}$/.test(raw)) return unsupported;
    const tone = epToneIntent(value,false);
    if (tone) return choose(tone,value);
    if (velvet?.matches(value)) return choose('hall',value);
    const t = raw.trim().toLowerCase().replace(/ +/g,' ').replace(/[.?]$/,'')
      .replace(/^(?:please |can you |could you )/,'').replace(/,? please$/,'')
      .replace(/^(?:create|make|give me|i want|i'd like|i'd love) /,'')
      .replace(/^an? (?!little )/,'').replace(/\belectric piano\b/g,'ep');
    if (/^warm,? soft ep(?: with (?:a spacious tone|more space|a spacious hall))?$/.test(t)) return choose('hall');
    if (/^warm ep with (?:an? )?(?:swelling (?:atmospheric )?pad(?: (?:on|with) (?:the )?super knob)?|atmospheric pad that swells(?: with (?:the )?super knob)?)$/.test(t))
      return choose('pad');
    if (/^(?:warm|round|mellow) ep (?:with|and|over) (?:an? )?(?:(?:atmospheric|dreamy|soft|airy|lush) )?pad(?: underneath)?$/.test(t))
      return choose('pad');
    if (/^(?:mellow|soft|warm) ep with (?:a )?(?:(?:softer|gentler) (?:tine )?attack and (?:a )?)?(?:(?:big|spacious|wide|lush) hall(?: reverb)?|more space)$/.test(t))
      return choose('hall');
    if (/^(?:warm|round|warmer|rounder|less bright|smoother) ep$/.test(t)) return choose('W');
    if (/^(?:bright|brighter|crisper) ep$|^ep with (?:a little )?more (?:edge|bite)$/.test(t)) return choose('B');
    if (/^(?:mellow|soft|gentle|spacious) ep$/.test(t))
      return ask('Do you want a rounder attack, a soft pad underneath or a single EP in a spacious hall?', ['W','pad','hall']);
    if (/^ep(?: with (?:a )?pad)?$/.test(t))
      return ask(t==='ep' ? 'Which EP sound do you have in mind?' : 'The pad recipe includes a warm EP. Is that the layer you want?',
        t==='ep' ? ['W','B','pad','hall'] : ['pad']);
    if (/\b(?:warm|warmer|rounder|mellow)\b/.test(t) && /\b(?:bright|brighter|bite)\b/.test(t))
      return ask('Those tones conflict. Which single direction should replace this request?', ['W','B']);
    const follow = epToneIntent(value,true) ||
      (/^(?:it )?(?:a little )?(?:rounder|warmer|smoother)$/.test(t) ? 'W' :
       /^(?:(?:give )?it )?(?:a little )?(?:brighter|more edge|more bite)$/.test(t) ? 'B' :
       /^(?:add|with|layer it with) (?:an? )?(?:(?:atmospheric|dreamy|soft|airy) )?pad$/.test(t) ? 'pad' :
       /^(?:(?:give it )?more space|it more spacious|add (?:a )?(?:big |spacious )?hall)$/.test(t) ? 'hall' : null);
    if (!follow) return unsupported;
    if (!context) return ask('Which electric piano? Start with an EP description or choose a sound below.', ['W','B','pad','hall']);
    if (context.key === follow) return ask('That sound is already selected. There is no stronger setting. Reopen the same idea?', [follow]);
    if (context.key === 'W' || context.key === 'B') {
      if (follow === 'W' || follow === 'B' || (context.key === 'W' && follow==='pad')) return choose(follow);
    }
    return ask('I cannot stack that change on this sound. Switch to a separate recipe and its own sources?', [follow]);
  }
  function resetIdea() {
    if (context) brief.value = '';
    context = null;
    ui('context').textContent = '';
  }
  function explain(idea) {
    tasting(idea);
    destinations(idea);
    if (typeof soundGuide !== 'undefined') soundGuide?.reset(idea?.key,busy);
    ui('options').replaceChildren();
    ui('other').replaceChildren();
    ui('refine').disabled = !idea?.key;
    ui('intent').textContent = idea?.question || (idea ? ideas[idea.key][2] + '. Check the sources below before review.' : '');
    if (idea?.choices?.length && typeof soundGuide !== 'undefined' && soundGuide) {
      const meaning = idea.choices.length===1 ? ideas[idea.choices[0]][1] :
        idea.choices.length===2 ? 'Contrasting EP tones' :
        idea.choices.length===3 ? 'A gentle electric piano' : 'An electric piano';
      ui('intent').textContent = 'Possible direction · '+meaning+'. '+idea.question;
      // A clarification may point to an offered alternative. Only a separate,
      // trusted click on the existing choice can replace the description.
      soundGuide.other(ui('other'),'recipe','sources-intent',(reply,hint)=>{
        const text=reply.toLowerCase().trim().replace(/ +/g,' ').replace(/[.!]$/,'')
          .replace(/^(?:i mean |i want |give me )/,'').replace(/^(?:an? |the )/,'');
        const meanings = {
          W:/^(?:rounder|warmer|warm|more mellow|rounder attack|less bright|softer edge)(?: ep)?$/,
          B:/^(?:glassy|bright|brighter|more bite|more sparkle|more edge)(?: ep)?$/,
          pad:/^(?:(?:soft|atmospheric|dreamy|airy) )?pad(?: underneath)?$|^ep with a pad$/,
          hall:/^(?:more space|(?:big |spacious )?hall|roomier|more room)$/
        };
        const key = idea.choices.find(k=>meanings[k].test(text));
        hint.textContent = key ? 'Closest offered recipe · '+ideas[key][2]+'. Choose it above to replace your wording.' :
          'No offered recipe covers that answer. Your description is unchanged. Revise it or choose an option above.';
      });
    }
    for (const key of idea?.choices || []) {
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = ideas[key][2];
      button.onclick = event => {
        if (!event.isTrusted || !button.isConnected || busy) return;
        invalidate();
        resetIdea();
        brief.value = ideas[key][1];
        suggest();
        brief.focus();
      };
      ui('options').append(button);
    }
  }
  function invalidate() {
    closeNative();
    const previous = active;
    active = null;
    if (previous) {
      const focused = document.activeElement;
      $(previous+'-reset').click();
      if (ui('panel').contains(focused)) focused.focus({preventScroll:true});
    }
  }
  // One source resolution for the menu, ordinary description and measured
  // handoff. Only the ordinary review controls may resolve two possible hosts.
  function requirements(key) {
    const layer = key === 'pad', single = key === 'hall';
    const has = role => available.has(role) && Array.from(files.files).includes(available.get(role).file);
    const matches = (single ? ['classic'] : layer ? ['original','warm'] : ['original','song']).filter(has);
    const missing = [];
    if (!matches.length) missing.push(single ? 'original Classic 80s DX7 EP preset' :
      layer ? 'original or warm EP preset' : 'original EP preset or AX baseline song');
    if (layer && !has('pad')) missing.push('untouched Dark Atmo Pad preset');
    return {matches,missing};
  }
  const menu = ui('menu'), cards = ui('cards');
  const directions = {
    W:['Round attack','Ease the edge on firm notes while keeping the acoustic piano layer.'],
    B:['Bright attack','Bring out the EP’s bite on firm strikes over the acoustic piano.'],
    hall:['Velvet Relay','A single EP with softer tines and a lingering hall. Try overlapping chords.'],
    pad:['Dusk Glass','Replace the acoustic layer with an atmospheric pad. Swell it under the warm EP.']
  };
  // A direction offers destinations. Only a separate click opens one.
  function destinations(idea) {
    const layer = idea?.key==='pad', single = idea?.key==='hall';
    ui('needed').textContent = layer ? 'CFX + FM EP (original or Warmer) and untouched Dark Atmo Pad · .vstpreset' :
      single ? 'Original Classic 80s DX7 EP · .vstpreset' : 'Classic 80s DX7 EP, CFX + FM EP, its Warmer preset or Dark Atmo Pad';
    ui('destinations').hidden = busy || !(layer || single);
    if (ui('destinations').hidden) return;
    ui('route-title').textContent = directions[idea.key][0]+' · Where will you play it?';
    ui('route-help').textContent = layer ?
      'Turn the Super Knob to swell the pad while the EP stays audible. On M6 you need the existing Dusk Glass EP draft. Only ESP can build this layer here.' :
      'Softer tines and more space. Start with the original Classic 80s DX7 EP in the format for your destination.';
    ui('native').textContent = layer ? 'M6 · Use verified native draft' : 'M6 · Create from verified factory capture';
    ui('esp').textContent = layer ? 'ESP · Assemble from two presets' : 'ESP · Create from one preset';
  }
  const capture=ui('capture'), permission=ui('permission'), queue=ui('queue'), reuse=ui('reuse');
  let revision=0;
  function clearCapture() {
    revision++;
    permission.checked=false;
    queue.disabled=true;
    ui('message').textContent='';
  }
  function cancelReuse() {
    clearCapture();
    reuse.hidden=true;
    capture.value='';
  }
  function closeNative() {
    cancelReuse();
    const auth=$('native-relay-auth');
    if (auth.checked) {
      auth.checked=false;
      auth.dispatchEvent(new Event('change'));
    }
  }
  function show(field) {
    field.focus();
    field.scrollIntoView({block:'center'});
  }
  function openNative(key) {
    closeNative();
    // Revoke pending or reviewed ESP tickets without discarding selected inputs.
    $('op1-brief').dispatchEvent(new Event('change'));
    for (const name of ['velvet-auth','dusk-auth']) {
      const field=$(name);
      field.checked=false;
      field.dispatchEvent(new Event('change'));
    }
    if (key==='hall') show($('native-relay-file'));
    else {
      reuse.hidden=false;
      show(capture);
    }
  }
  for (const destination of ['native','esp']) ui(destination).onclick = event => {
    if (!event.isTrusted || view.hidden || busy || ui('destinations').hidden) return;
    const {key}=interpret(brief.value);
    if (!['pad','hall'].includes(key)) return;
    if (destination==='native') return openNative(key);
    invalidate();
    show(requirements(key).missing.length ? files : choice.hidden ? use : host);
  };
  $('native-relay-back').onclick=()=>show(brief);
  for (const name of ['native-relay-file','native-relay-auth','dusk-auth','velvet-auth','op1-ack'])
    $(name).addEventListener('change',()=>{ if (!reuse.hidden) cancelReuse(); });
  ui('cancel').onclick=()=>{ cancelReuse(); show(brief); };
  capture.onchange=clearCapture;
  permission.onchange=()=>{
    revision++;
    queue.disabled=!permission.checked || !capture.files.length;
    ui('message').textContent='';
  };
  queue.onclick=async event=>{
    const file=capture.files[0], wording=brief.value;
    if (!event.isTrusted || queue.disabled || !file) return;
    const id=++revision;
    const current=()=>!view.hidden && !reuse.hidden && !busy && revision===id &&
      file===capture.files[0] && permission.checked && wording===brief.value;
    if (!current()) return;
    queue.disabled=true;
    ui('message').textContent='Checking the exact Dusk draft…';
    try {
      if (file.size!==25541 || !/\.syx$/i.test(file.name)) throw Error();
      const bytes=await file.arrayBuffer();
      await window.bridgeCheckDuskDraft(bytes);
      if (!current()) return;
      const input=$('local-syx');
      if (input.disabled || !input.onchange || window.bridgeMidiBusy()) {
        ui('message').textContent='Library or MIDI is busy. Check again when ready.';
        queue.disabled=false;
        return;
      }
      // Queue exactly the checked snapshot. Library still owns Check & Sync.
      assign(input,new File([bytes],'Dusk Glass EP - verified native draft.syx'));
      cancelReuse();
      document.querySelector('.nav-btn[data-view="library"]').click();
      $('collection').scrollIntoView({block:'center'});
    } catch {
      if (current()) {
        clearCapture();
        ui('message').textContent='Could not add this file. Select the exact verified Dusk Glass EP .syx draft and authorize it again.';
      }
    }
  };
  // Musical contrasts, never ordered by similarity to a recording.
  const contrasts = {
    W:['W','hall','pad','B'], B:['B','W','hall','pad'],
    hall:['hall','W','pad','B'], pad:['pad','hall','W','B']
  };
  // The musician chooses a direction. Neither the estimated motion nor a
  // comparison label selects a recipe, a source, an edit or a review.
  const priorities = {
    warm:['Rounder tone',['W','hall','pad'],'Compare the rounded strike with softer tines or a warm layer.'],
    bright:['More bite',['B','W'],'Try a clearer strike, then compare with the rounder version of the same blend.'],
    touch:['Gentler attack',['hall','W'],'Compare softer tines with less edge on firm notes. Neither sets an attack time.'],
    space:['More depth',['hall','pad'],'Compare a longer sense of space with a layer that swells underneath.'],
    layer:['A pad underneath',['pad','hall'],'Only Dusk Glass adds a pad. Velvet Relay offers space with a single EP instead.']
  };
  const movementNames = {level:'Volume',pitch:'Pitch',tone:'Brightness'};
  const shapes = {steady:'fairly steady',periodic:'repeating',up:'rising',down:'falling',
    arch:'rising then falling',dip:'falling then rising',variable:'varying'};
  let focus = null;
  function offer(origin,observed) {
    if (!['ref','demo'].includes(origin)) return;
    const holder = $(origin+'-intent');
    holder.replaceChildren();
    const entries = Object.keys(movementNames).filter(k=>Object.hasOwn(shapes,observed[k]));
    if (!entries.length || $('view-sound-match').hidden) return;
    const summary = (origin==='demo' ? 'Demo' : 'Reference')+' estimate · '+
      entries.map(k=>movementNames[k]+' '+shapes[observed[k]]).join(' · ')+'.';
    const moving = entries.filter(k=>observed[k]!=='steady');
    const select = document.createElement('select');
    select.add(new Option('Choose a direction…',''));
    for (const k of moving) select.add(new Option('Follow '+movementNames[k].toLowerCase()+' movement',k));
    if (moving.length>1) select.add(new Option(moving.length===2 ? 'Follow both changes' : 'Follow all three changes','together'));
    for (const [id,[title]] of Object.entries(priorities)) select.add(new Option(title,id));
    select.add(new Option('Other · describe it','other'));
    const note = document.createElement('input');
    note.type='text';
    note.maxLength=80;
    note.placeholder='For example, softer attack';
    note.spellcheck=false;
    note.autocomplete='off';
    function add(tag,text) {
      const item=document.createElement(tag);
      item.textContent=text;
      holder.append(item);
      return item;
    }
    add('strong','What would you like to explore?');
    add('p',summary+' Choose your own goal. Movement alone cannot identify the instrument, effect or warmth. This is separate from any candidate comparison.');
    add('label','Listening priority').append(select);
    const extra=add('label','Other direction · up to 80 characters, stays here');
    extra.append(note);
    const hint=add('p','');
    hint.setAttribute('role','status');
    const go=add('button','');
    go.type='button';
    const aliases=new Map([['warmer','warm'],['rounder','warm'],['brighter','bright'],
      ['more bite','bright'],['soft attack','touch'],['softer attack','touch'],
      ['more space','space'],['more depth','space'],['add a pad','layer'],['pad layer','layer']]);
    function read() {
      if (select.value!=='other') return select.value;
      const text=note.value.trim().toLowerCase();
      return text && note.value.length<=80 ? aliases.get(text) || 'other' : '';
    }
    let displayed;
    function update() {
      extra.hidden=select.value!=='other';
      const key=read(), options=Object.hasOwn(priorities,key) && priorities[key];
      displayed=key;
      go.disabled=!key;
      go.textContent=options ? 'Explore EP ideas in Designer' : 'Open listening plan in Designer';
      hint.textContent=!key ? 'Choose one priority. Only the categories and goal carry over. This replaces your Designer description and review.' :
        (options ? options[0]+' · Curated alternatives, without copying movement.' :
          'Listening plan only. No verified preset recipe for '+(key==='other'?'that wording.':'this movement.'))+
        ' Replaces the Designer description and review. No audio, files or typed notes carry over.';
    }
    select.onchange=update;
    note.oninput=update;
    update();
    go.onclick=event=>{
      if (!event.isTrusted || !go.isConnected || go.disabled || $('view-sound-match').hidden ||
          !$(origin+'-panel').open || !holder.contains(go)) return;
      if (busy) { hint.textContent='Wait for source checks to finish, then try again.'; return; }
      const key=read();
      if (!key || key!==displayed || !(Object.hasOwn(priorities,key) || moving.includes(key) ||
          (key==='together' && moving.length>1) || (key==='other' && select.value==='other'))) return;
      const follow = key==='together' ? moving : [key];
      const plan = Object.hasOwn(priorities,key) ? '' : key==='other' ? 'Keep your other direction as a listening goal. The wording has no verified recipe.' :
        follow.map(k=>({level:'Listen for the way the sound swells and fades.',
          pitch:'Follow the pitch contour on a held note. Check that the resting pitch stays stable.',
          tone:'Listen for the edge opening and closing. Compare at the same pitch and touch.'})[k]).join(' ');
      // Copy only fixed phrases and identifiers. Do not retain this callback,
      // its controls, a measurement object, a filename or arbitrary user text.
      invalidate();
      resetIdea();
      brief.value='';
      focus={summary,key,plan};
      browse(event);
      suggest();
    };
  }
  ui('unfocus').onclick=event=>{
    if (!event.isTrusted || view.hidden) return;
    focus=null;
    suggest();
    menu.querySelector('summary').focus();
  };
  function tasting(idea) {
    cards.replaceChildren();
    const priority = focus && priorities[focus.key];
    const planOnly = !!focus && !priority;
    ui('title').textContent=planOnly ? 'Listening plan only' :
      focus ? 'Tasting Menu · '+priority[0] : 'Tasting Menu · Explore four electric pianos';
    ui('priority').hidden=!focus;
    ui('focus').textContent=!focus ? '' : focus.summary+' '+(priority ?
      'Your choice · '+priority[0]+'. '+priority[2]+' Ordered by your preference only. No movement copied or comparison score.' :
      focus.plan+' No verified draft for this request. No preset, tempo sync or effect inferred.');
    ui('menu-intro').hidden=ui('menu-next').hidden=planOnly;
    if (planOnly) {
      ui('menu-note').textContent='No sound created. Clear this focus to browse unrelated options.';
      return;
    }
    ui('menu-note').textContent = busy ? 'Checking the selected files…' :
      idea?.key ? 'Current direction · '+directions[idea.key][0]+'. Try another as a separate draft.' :
      brief.value.trim() ? 'Browse independently of your wording. No complete direction selected.' :
      'Choose a contrast to try. Choose M6 directly or select ESP files below.';
    if (busy) return;
    const id = generation, wording = brief.value;
    const order = priority ? priority[1] : idea?.key ? contrasts[idea.key] : Object.keys(directions);
    for (const key of order) {
      const [title,detail] = directions[key];
      const {matches,missing} = requirements(key);
      const card = document.createElement('article');
      cards.append(card);
      card.dataset.candidate = key;
      card.toggleAttribute('data-current',idea?.key===key);
      function line(tag,text) {
        const item = document.createElement(tag);
        item.textContent = text;
        card.append(item);
        return item;
      }
      line('h4',title+(idea?.key===key ? ' · Current direction' : ''));
      if (priority) line('p',key===order[0] ? 'Start here' : 'Listen for contrast').className='panel-note';
      line('p',detail);
      line('p',key==='hall' ? 'Manual ESP or guided comparison' :
        key==='pad' ? 'Manual ESP · Sweep the Super Knob' : 'Manual ESP · Turn the Super Knob fully clockwise').className='panel-note';
      const sourceName = role => available.get(role).file.name+' ('+available.get(role).fingerprint.slice(0,10)+'…)';
      const source = missing.length ? 'Unavailable · Needs '+missing.join(' and ') :
        (matches.length===1 ? 'Source ready · ' : 'Choose the host next · ')+
        matches.map(sourceName).join(' or ')+
        (key==='pad' ? ' + '+sourceName('pad') : '');
      const info = line('p','ESP · '+source);
      info.id = 'taste-source-'+key;
      if (key==='pad' || key==='hall') {
        const link=line('a',key==='pad' ? 'M6 · Use verified Dusk draft' : 'M6 · Create Velvet Relay from factory capture');
        link.href=key==='pad' ? '#sources-reuse' : '#native-relay-panel';
        link.onclick=event=>{
          event.preventDefault();
          if (event.isTrusted && !busy && !view.hidden && menu.open && link.isConnected &&
              generation===id && brief.value===wording) openNative(key);
        };
      }
      const pick = line('button','Choose '+title+' for ESP');
      pick.type='button';
      pick.setAttribute('aria-describedby',info.id);
      pick.disabled=!!missing.length;
      pick.onclick = event => {
        if (!event.isTrusted || busy || view.hidden || !menu.open || !pick.isConnected ||
            generation!==id || brief.value!==wording || requirements(key).missing.length) return;
        closeNative();
        // Also clear an independently opened manual review, even when the
        // collector did not open it. Do not carry its authorization forward.
        for (const kind of ['op1','dusk','velvet']) {
          if (!$(kind+'-panel').hidden) $(kind+'-reset').click();
        }
        active=null;
        resetIdea();
        brief.value=ideas[key][1];
        suggest();
        const next = choice.hidden ? use : host;
        next.focus();
        next.scrollIntoView({block:'center'});
      };
    }
  }
  function browse(event) {
    if (!event.isTrusted) return;
    if (view.hidden) document.querySelector('.nav-btn[data-view="designer"]').click();
    menu.open=true;
    menu.querySelector('summary').focus();
    menu.querySelector('summary').scrollIntoView({block:'start'});
  }
  for (const back of document.querySelectorAll('[data-taste-back],#taste-browse button')) {
    back.hidden=false;
    back.onclick=browse;
  }
  $('taste-browse').hidden=false;

  function suggest(rebuild=true) {
    use.disabled = true;
    choice.hidden = true;
    if (busy) return;
    const idea = brief.value.trim() ? interpret(brief.value) : null;
    explain(idea);
    status.textContent = '';
    if (!idea?.key) return;
    const {kind,wording} = idea;
    const {matches,missing} = requirements(idea.key);
    if (kind === 'velvet') {
      const entry = available.get(matches[0]);
      status.textContent = entry ? 'Velvet Relay EP · ' + entry.label :
        'Select the exact original Classic 80s DX7 EP preset.';
      if (!entry) return;
      use.disabled = false;
      return {kind,wording,ep:entry.file};
    }
    const layer = kind === 'dusk';
    if (rebuild) {
      host.replaceChildren(new Option('Select one…',''));
      for (const key of matches) host.add(new Option(available.get(key).label,key));
      if (matches.length === 1) host.value = matches[0];
    }
    choice.hidden = matches.length < 2;
    if (missing.length) status.textContent = 'Still needed: ' + missing.join(' and ') + '. Choose all files together.';
    else if (!matches.includes(host.value)) status.textContent = 'Two EP sources match. Choose which one to review.';
    else {
      status.textContent = (layer ? 'Dusk Glass EP · ' : 'CFX + FM EP tone · ') +
        available.get(host.value).label + (layer ? ' + ' + available.get('pad').label : '');
      use.disabled = false;
      return {kind,wording, ep:available.get(host.value).file, pad:layer && available.get('pad').file};
    }
  }
  async function identify(file) {
    const possible = roles.filter(([,size,ext]) => file.size === size && file.name.toLowerCase().endsWith('.'+ext));
    if (!possible.length) return null;
    const bytes = await file.arrayBuffer();
    const hash = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),
      x => x.toString(16).padStart(2,'0')).join('');
    return possible.find(row => row[3] === hash);
  }
  async function collect() {
    const id = ++generation;
    files.dispatchEvent(new Event("collectionreset"));
    invalidate();
    // Preserve resolved layer requests such as “add an airy pad” across
    // ESP file selection. No approval or host selection follows the text.
    if (!context || interpret(brief.value).key!=='pad') resetIdea();
    available.clear();
    list.replaceChildren();
    host.replaceChildren();
    choice.hidden = true;
    use.disabled = true;
    busy = false;
    explain(null);
    if (files.files.length > 8) {
      files.value = '';
      status.textContent = 'Choose up to eight files together.';
      return;
    }
    const batch = Array.from(files.files);
    busy = true;
    explain(null);
    status.textContent = 'Checking exact revisions in this tab…';
    try {
      const rows = await Promise.all(batch.map(identify));
      if (id !== generation) return;
      rows.forEach((row,i) => {
        const file = batch[i], item = document.createElement('li');
        const duplicate = row && rows.filter(other => other === row).length > 1;
        item.textContent = file.name + ' · ';
        if (!row) item.append('Unrecognized revision or format. Unavailable.');
        else if (duplicate) item.append('Duplicate revision. Choose a single copy.');
        else {
          const label = file.name + ' · ' + row[4];
          available.set(row[0],{file,label,fingerprint:row[3]});
          const details = document.createElement('details');
          const summary = document.createElement('summary');
          summary.textContent = 'SHA-256';
          details.append(summary,row[3]);
          item.append(row[4],details);
        }
        list.append(item);
      });
      busy = false;
      suggest();
    } catch {
      if (id !== generation) return;
      busy = false;
      available.clear();
      list.replaceChildren();
      explain(null);
      status.textContent = 'Could not check the files. Select them again.';
    }
  }
  function forget() {
    focus=null;
    generation++;
    files.dispatchEvent(new Event("collectionreset"));
    busy = false;
    invalidate();
    resetIdea();
    $('native-relay-clear').click();
    files.value = brief.value = '';
    available.clear();
    list.replaceChildren();
    host.replaceChildren();
    suggest();
  }
  function change(input,value) {
    input.value = value;
    input.dispatchEvent(new Event('change',{bubbles:true}));
  }
  function assign(input,file) {
    const transfer = new DataTransfer();
    transfer.items.add(file);
    input.files = transfer.files;
    input.dispatchEvent(new Event('input',{bubbles:true}));
    input.dispatchEvent(new Event('change',{bubbles:true}));
  }
  use.onclick = event => {
    if (!event.isTrusted || use.disabled || view.hidden) return;
    const match = suggest(false);
    if (!match) return;
    invalidate();
    const {kind,ep,pad} = match;
    setting = true;
    try {
      if (model.value !== 'MONTAGE M') change(model,'MONTAGE M');
      change(scope,kind === 'velvet' ? 'part' : pad ? 'performance' : 'modify');
      active = kind;
      if (kind === 'velvet') {
        assign($('velvet-source'),ep);
      } else if (pad) {
        assign($('dusk-host'),ep);
        assign($('dusk-pad'),pad);
      } else {
        change($('op1-mode'),'tone');
        assign($('op1-source'),ep);
      }
      const target = $(kind+'-brief');
      change(target,match.wording);
      target.focus();
      target.scrollIntoView({block:'center'});
    } catch {
      invalidate();
      status.textContent = 'Use the manual controls below to select your sources.';
    } finally { setting = false; }
  };
  ui('refine').onclick = () => {
    const idea = interpret(brief.value);
    if (busy || !idea.key) return;
    invalidate();
    focus=null;
    context = {key:idea.key};
    ui('context').textContent = 'Previous idea · ' + ideas[idea.key][2] +
      '. Try “more bite”, “make it warmer”, “add an airy pad” or “more space”.';
    brief.value = '';
    suggest();
    brief.focus();
  };
  ui('restart').onclick = () => {
    focus=null;
    invalidate();
    resetIdea();
    brief.value = '';
    suggest();
    brief.focus();
  };
  files.onchange = collect;
  brief.oninput = () => { focus=null; invalidate(); suggest(); };
  host.onchange = () => { invalidate(); suggest(false); };
  ui('clear').onclick = forget;
  for (const field of [scope,model]) field.addEventListener('change', () => {
    if (!setting) { closeNative(); active = null; resetIdea(); suggest(); }
  });
  for (const name of ['op1-source','dusk-host','dusk-pad','velvet-source','op1-reset','dusk-reset','velvet-reset']) {
    $(name).addEventListener(name.endsWith('reset') ? 'click' : 'change', event => {
      if (event.isTrusted && !setting) { closeNative(); resetIdea(); suggest(); }
    });
  }
  new MutationObserver(() => { if (view.hidden) { cancelReuse(); focus=null; active = null; resetIdea(); suggest(); } }).observe(view,{attributes:true,attributeFilter:['hidden']});
  window.addEventListener('pagehide',forget);
  forget();
  ui('panel').hidden = false;

  // No WAVs, filenames or measurements cross into Designer. A declared label
  // can populate a brief only with a unique, still-selected qualified source.
  function eligible(key) {
    if (busy || !Object.hasOwn(ideas,key)) return false;
    const {matches,missing} = requirements(key);
    return !missing.length && matches.length===1;
  }
  return Object.freeze({eligible,offer,open(key,event) {
    if (!event.isTrusted || !eligible(key)) return;
    focus=null;
    invalidate();
    resetIdea();
    document.querySelector('.nav-btn[data-view="designer"]').click();
    brief.value = ideas[key][1];
    suggest();
    brief.focus();
  }});
})();
