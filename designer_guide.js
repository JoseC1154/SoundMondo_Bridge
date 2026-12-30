// FILE: designer_guide.js
// Text-only projection. No access to the source collection or approval tickets.
const soundGuide = (() => {
  if (!isLocal) return;
  const button = $('sketch-start'), out = $('sketch-output'), brief = $('sources-brief');
  const label = $('sketch-message'), view = $('view-designer');
  const ingredients = {
    'softer attack':'Soften the first touch without making quiet notes feel late.',
    'sharper attack':'Give repeated notes a clean, crisp start.',
    'longer release':'Let notes linger after you lift your fingers. Listen for chords blurring together.',
    'shorter release':'Damp each note promptly without cutting it off abruptly.',
    vibrato:'Give held notes a gentle pitch sway. Check tuning at rest.',
    chorus:'Add a wider shimmer. Check the sound in mono too.',
    reverb:'Let the sound bloom in a larger space. Check the tail between chords.',
    super_knob_brightness:'Open up the tone as you turn the Super Knob. Check what else moves.',
    wheel_vibrato:'Bring in the sway with the wheel and return to steady pitch at rest.'
  };
  const canonical = {W:'warm EP',B:'bright EP',pad:'warm EP with a pad',
                     hall:'mellow EP with softer tine attack and a spacious hall'};
  const node = (tag,text) => {
    const el = document.createElement(tag);
    el.textContent = text;
    return el;
  };
  let pending, revision=0;
  function clear() {
    revision++;
    pending?.abort();
    pending = null;
    out.replaceChildren();
    label.textContent = '';
    button.disabled = !brief.value.trim();
  }
  // Keep the question and its original options available while editing.
  function other(target, prefix, prompt, submit, cancel=()=>{}) {
    const open = node('button','Other — describe what you mean');
    open.type = 'button';
    const form = node('form',''), input = node('input',''), hint = node('p','');
    form.className = 'clarify-other';
    form.id = prefix+'-answer';
    form.hidden = true;
    open.setAttribute('aria-controls',form.id);
    open.setAttribute('aria-expanded','false');
    const title = node('label','Your meaning · up to 80 characters');
    title.htmlFor = input.id = prefix+'-meaning';
    input.type = 'text';
    input.autocomplete = 'off';
    input.spellcheck = false;
    input.setAttribute('aria-describedby',prompt+' '+prefix+'-hint');
    hint.id = prefix+'-hint';
    hint.setAttribute('role','status');
    const send = node('button','Check my meaning'), back = node('button','Cancel');
    send.type = 'submit';
    back.type = 'button';
    function close() {
      cancel();
      form.hidden = true;
      hint.replaceChildren();
      input.value = '';
      open.setAttribute('aria-expanded','false');
      open.focus();
    }
    open.onclick = () => {
      if (!form.hidden) return close();
      form.hidden = false;
      open.setAttribute('aria-expanded','true');
      input.focus();
    };
    back.onclick = close;
    form.onkeydown = event => {
      if (event.key === 'Escape') { event.preventDefault(); close(); }
    };
    input.oninput = () => {
      cancel();
      hint.textContent = input.value.length > 80 ? 'Shorten your answer to 80 characters.' : '';
    };
    form.onsubmit = event => {
      event.preventDefault();
      if (form.hidden || !form.isConnected || view.hidden) return;
      if (!input.value.trim() || input.value.length > 80) {
        hint.textContent = 'Use 1–80 characters to describe your meaning.';
        input.focus();
        return;
      }
      submit(input.value,hint);
    };
    form.append(title,input,send,back,hint);
    target.append(open,form);
  }
  // Correlate the exact UTF-8 POST body, including ordered answers and the
  // unnormalized Other reply. This detects mix-ups, not a malicious server.
  // Static copy from test_guided_sound.browser_contract(). Keep vocabulary
  // separate from replies so a substituted plan cannot define its own scope.
  const vocabulary = {
    "terms": {
      "ep": "electric piano|ep|electric keys",
      "piano": "piano|keys|acoustic piano|grand piano",
      "pad": "pad|synth pad",
      "layer": "ep and pad|ep and a pad|layered ep with a pad|layered ep and a pad|ep pad|layered ep and pad|ep with a pad|ep with pad|ep with an atmospheric pad|ep with a dreamy pad|ep with a soft pad|ep with an airy pad|ep with a pad underneath|ep over a pad|ep layered with a pad|ep with a pad behind it|ep with a pad under it|ep with a lush pad|ep with an atmospheric pad underneath",
      "warm": "warm|warmer|round|rounder|mellow|smooth|less bright|little warmer",
      "bright": "bright|brighter|glassy|sparkling|clear|shimmering|more bite",
      "softer": "soft attack|softer attack|gentle attack|soft onset|softer touch|starts softly|comes in gently|gentle onset|softer tine attack|softer start|soft start|soften the attack|fade in gently|fades in gently",
      "sharper": "sharp attack|sharper attack|crisp attack|snappy attack",
      "longer": "long release|longer release|long tail|longer tail|linger|lingers|ring|rings out longer|ring out a little longer|fades slowly|ring out longer|rings longer|ring longer|linger after i lift the keys",
      "shorter": "short release|shorter release|short tail|shorter tail",
      "space": "space|more space|little more space|room|more room|spacious|airy|big hall|spacious hall|hall|reverb|more reverb",
      "movement": "gentle movement|some movement|little movement|bit of movement|subtle movement|movement",
      "pitch": "gentle vibrato|vibrato|subtle vibrato",
      "width": "chorus|gentle shimmer|soft shimmer",
      "expression": "expressive controller|expressive control|expressive|more expression|more expressive|expressive controls",
      "wheel": "wheel vibrato|vibrato on the wheel|vibrato on the mod wheel",
      "color": "control brightness|brightness on the super knob|open up as i turn the knob"
    },
    "other": {
      "ep": ["electric piano", "electric keys", "ep"],
      "piano": ["piano", "acoustic piano", "grand", "grand piano", "piano alone"],
      "pad": ["pad", "synth pad", "pad alone"],
      "layer": ["ep over a pad", "electric piano and pad", "electric piano with a pad", "ep and pad", "layered ep"],
      "warm": ["warmer", "rounder", "less bright", "more mellow", "darker", "softer tone"],
      "bright": ["more sparkle", "more bite", "more edge", "brighter", "glassier", "more clarity"],
      "softer": ["gentle", "ease in", "fade in", "softer", "gentler", "soft", "smooth start"],
      "sharper": ["crisp", "sharp", "snappier", "punchier", "quick start", "more bite"],
      "longer": ["ring out", "let it ring", "longer", "long", "hang in the air", "fade slowly"],
      "shorter": ["shorter", "short", "stop quickly", "cut it short", "damp quickly"],
      "pitch": ["pitch", "pitch sway", "gentle wobble", "subtle pitch wobble", "pitch movement", "slight vibrato", "wobble", "wavering pitch", "gentle pitch sway", "make it wobble", "let the pitch sway"],
      "width": ["shimmer", "wider", "more width", "stereo width", "wider shimmer", "make it wider", "spread it out", "wider stereo sound", "wider shimmer", "wide stereo shimmer", "stereo spread"],
      "wheel": ["wheel", "mod wheel", "vibrato", "pitch sway", "pitch", "bring in vibrato"],
      "color": ["brightness", "tone", "super knob", "open up the tone", "make it brighter"]
    },
    "labels": {
      "ep": "Electric piano",
      "piano": "Piano",
      "pad": "Pad",
      "layer": "EP over a pad",
      "warm": "Round and warm",
      "bright": "Clear and glassy",
      "softer": "Gentle start",
      "sharper": "Crisp start",
      "shorter": "Damp quickly",
      "longer": "Let it linger",
      "pitch": "Gentle pitch sway",
      "width": "A wider shimmer",
      "both": "Both · pitch sway and shimmer",
      "wheel": "Bring in vibrato",
      "color": "Open up the tone"
    },
    "questions": {
      "instrument": ["Which sound should lead?", ["ep", "piano", "pad", "layer"]],
      "tone": ["Should the main sound feel rounded or have a glassy edge?", ["warm", "bright"]],
      "attack": ["How should each note start?", ["softer", "sharper"]],
      "release": ["How quickly should the note fade after key-up?", ["shorter", "longer"]],
      "motion": ["What kind of movement do you hear?", ["pitch", "width", "both"]],
      "control": ["What would you like to shape while playing?", ["wheel", "color"]]
    },
    "summary": {
      "ep": "EP",
      "piano": "Acoustic keys",
      "pad": "Pad sound",
      "layer": "EP and pad",
      "warm": "Warm tone",
      "bright": "Bright tone",
      "softer": "Soft attack",
      "sharper": "Sharp attack",
      "shorter": "Short release",
      "longer": "Long release",
      "pitch": "Vibrato",
      "width": "Chorus",
      "wheel": "Wheel vibrato",
      "color": "Brightness control",
      "movement": "Movement",
      "expression": "Expression",
      "space": "More space"
    },
    "checks": {
      "warm electric piano": "Aim for less glare without losing the initial strike. Trace carriers, modulators, ratios, feedback and velocity first. Operator level can change both tone and gain. Compare at matched loudness. Check filter type and bypass before assuming cutoff direction.",
      "softer attack": "Round the leading edge without delaying soft notes. Check envelope levels and key scaling.",
      "longer release": "Check for overlap masking the next chord. Compare pedal up and down before adding effects.",
      "vibrato": "Check pitch sensitivity, rate, delay and depth across the active voices. Verify pitch stability at rest.",
      "reverb": "Effect type unknown. Confirm the selected algorithm and output routing. A send cannot select an effect. Changing a shared return can affect other Parts.",
      "chorus": "Effect type unknown. Confirm the selected algorithm and output routing. A send cannot select an effect. Changing a shared return can affect other Parts. Variation may already serve another effect. Check mono compatibility.",
      "wheel_vibrato": "Trace wheel to pitch modulation. Check receive switches and existing wheel destinations. Depth routing is unverified. Review labels, polarity, curve, signed depth, initial state and both endpoints. Never reuse an inherited route implicitly.",
      "sharper attack": "Separate repeated strikes without clicks. Check envelope levels and key scaling.",
      "shorter release": "Listen for abrupt cuts. Compare pedal up and down before adding effects.",
      "super_knob_brightness": "Trace Super Knob link through Common Assign to Part Assign and cutoff. Check Scenes and other linked Parts. Review labels, polarity, curve, signed depth, initial state and both endpoints. Never reuse an inherited route implicitly.",
      "bright electric piano": "Aim for clear upper harmonics without a louder transient. Trace carriers, modulators, ratios, feedback and velocity first. Operator level can change both tone and gain. Compare at matched loudness. Check filter type and bypass before assuming cutoff direction.",
      "warm piano": "Aim for less glare without losing the initial strike. Check active Normal Elements, waveform, XA, velocity and key zones. Exclude Drum Parts. Compare at matched loudness. Check filter type and bypass before assuming cutoff direction.",
      "bright piano": "Aim for clear upper harmonics without a louder transient. Check active Normal Elements, waveform, XA, velocity and key zones. Exclude Drum Parts. Compare at matched loudness. Check filter type and bypass before assuming cutoff direction.",
      "warm pad": "Aim for less glare without losing the initial strike. Check active Normal Elements, waveform, XA, velocity and key zones. Exclude Drum Parts. Compare at matched loudness. Check filter type and bypass before assuming cutoff direction.",
      "bright pad": "Aim for clear upper harmonics without a louder transient. Check active Normal Elements, waveform, XA, velocity and key zones. Exclude Drum Parts. Compare at matched loudness. Check filter type and bypass before assuming cutoff direction."
    }
  };
  const {terms, questions, labels, summary, checks} = vocabulary;
  const words = new Map(Object.entries(terms).flatMap(([id,aliases]) =>
    aliases.split('|').map(word=>[word,id])));
  const phrases = [...words.keys()].sort((a,b)=>b.length-a.length);
  function normalize(text,limit) {
    if (typeof text!=='string' || !text.length || text.length>limit || /[^ -~’]/.test(text)) throw Error();
    return text.replaceAll('’',"'").trim().toLowerCase().replace(/ +/g,' ');
  }
  // Mirror guided_sound._parse, consuming whole phrases and all joiners.
  function parseBrief(text) {
    text = normalize(text,180).replace(/[.?!]+$/,'')
      .replace(/^(please|could you|can you) /,'')
      .replace(/^(make me|make it|make|create|give me|give it|i want|i'd like|i would like|i'd love|let it|add) /,'')
      .replace(/,? please$/,'').replace(/\belectric piano\b/g,'ep')
      .replaceAll('ep/pad','ep and pad').replaceAll('ep + pad','ep and pad')
      .replace(/^(an?|the) /,'').replace(/^something /,'');
    const tokens = [];
    while (text) {
      const phrase = phrases.find(p=>text.startsWith(p) && !/\w/.test(text.charAt(p.length)));
      if (!phrase) return [];
      tokens.push(words.get(phrase));
      text = text.slice(phrase.length);
      if (!text) break;
      const join = /^(, *| +)((and|with|that|plus) )?((a|an|some) )?/.exec(text);
      if (!join || join[0].length===text.length) return [];
      text = text.slice(join[0].length);
    }
    return tokens;
  }
  function meaning(reply,options) {
    const text = normalize(reply,80).replace(/[.!]+$/,'')
      .replace(/^(i mean|i'd like|i want|give me|please) /,'').replace(/,? please$/,'');
    function single(part) {
      const word = part.replace(/^(a little|a bit of|a|an|the) /,'');
      return options.find(k=>k!=='both' && (vocabulary.other[k].includes(word) ||
        labels[k].toLowerCase()===word || words.get(word)===k));
    }
    if (options.includes('both')) {
      if (['both','both of them','both together','both please'].includes(text)) return 'both';
      const pair = text.replace(/^both /,'').split(/ (?:and|plus|\+) /).map(single);
      if (pair.length===2 && pair.includes('width') && pair.includes('pitch')) return 'both';
    }
    return single(text);
  }
  function layout(goals) {
    const has = id=>goals.has(id);
    const layer = has('layer'), ep = has('ep') || layer;
    const name = ep ? 'electric piano' : has('pad') ? 'pad' : 'piano';
    const step = goal=>({goal,check:checks[goal]});
    const steps = [step((has('warm') ? 'warm ' : 'bright ')+name)];
    for (const id of ['softer','sharper']) if (has(id)) steps.push(step(id+' attack'));
    for (const id of ['shorter','longer']) if (has(id)) steps.push(step(id+' release'));
    if (has('pitch') || has('wheel')) steps.push(step('vibrato'));
    if (has('space')) steps.push(step('reverb'));
    if (has('width')) steps.push(step('chorus'));
    if (has('wheel')) steps.push(step('wheel_vibrato'));
    if (has('color')) steps.push(step('super_knob_brightness'));
    const parts = [{part:layer || (ep && !has('space')) ? 2 : 1,
                    engine:ep ? 'FM-X' : 'AWM2',backing:false,steps}];
    if (layer) parts.push({part:1,engine:'AWM2',backing:true,steps:[step('warm pad')]});
    return parts;
  }
  function expectedReply(text,answers) {
    const base = {schema:'sound-sketch/1',sound_created:false};
    const tokens = parseBrief(text);
    if (!tokens.length || tokens.filter(id=>questions.instrument[1].includes(id)).length>1) {
      if (answers.length) throw Error();
      return {...base,status:'unsupported'};
    }
    const goals = new Set(tokens), accepted = [];
    for (const [topic,[prompt,options]] of Object.entries(questions)) {
      const count = options.filter(id=>goals.has(id)).length;
      if (count===1 || (topic==='motion' && count===2)) continue;
      if (!count && topic!=='instrument' && topic!=='tone' &&
          !(topic==='motion' && goals.has('movement')) &&
          !(topic==='control' && goals.has('expression'))) continue;
      if (accepted.length===answers.length) {
        const heard = new Set(goals);
        if (heard.has('pitch') || heard.has('width')) heard.delete('movement');
        if (heard.has('wheel') || heard.has('color')) heard.delete('expression');
        return {...base,status:'clarify',topic,accepted,
          question:(count>1 ? 'These directions conflict. ' : '')+prompt,
          understood:Object.keys(summary).filter(k=>heard.has(k)).map(k=>summary[k]).join(' · '),
          choices:options.map(id=>[id,labels[id]])};
      }
      let answer = answers[accepted.length];
      if (typeof answer!=='string') {
        if (answer.topic!==topic || accepted.length+1!==answers.length || !answer.other.trim()) throw Error();
        answer = meaning(answer.other,options);
        if (!answer) return {...base,status:'unresolved',topic,accepted};
      }
      if (!options.includes(answer)) throw Error();
      options.forEach(id=>goals.delete(id));
      if (answer==='both') goals.add('width').add('pitch');
      else goals.add(answer);
      accepted.push(answer);
    }
    if (accepted.length!==answers.length) throw Error();
    return {...base,status:'proposed',accepted,parts:layout(goals)};
  }
  function exact(actual,expected) {
    if (actual===expected) return true;
    if (!actual || !expected || typeof actual!=='object' || typeof expected!=='object' ||
        Array.isArray(actual)!==Array.isArray(expected)) return false;
    const keys = Object.keys(expected);
    return keys.length===Object.keys(actual).length &&
      keys.every(k=>Object.hasOwn(actual,k) && exact(actual[k],expected[k]));
  }
  function checkReply(result,digest,text,answers) {
    if (!exact(result,{...expectedReply(text,answers),request_sha256:digest})) throw Error();
  }
  function show(result, next, key, cancel) {
    if (result?.schema !== 'sound-sketch/1' || result.sound_created !== false) throw Error();
    const body = document.createDocumentFragment();
    if (result.status === 'unsupported') {
      label.textContent = 'I can’t sketch that whole request. I can plan a piano, EP or pad by its tone, touch or space. Try “glassy EP with a longer release”. No sound created.';
      return;
    }
    if (result.status === 'clarify') {
      if (typeof result.question !== 'string' || !Array.isArray(result.choices) ||
          result.choices.length < 2 || result.choices.length > 4) throw Error();
      if (typeof result.understood !== 'string' || typeof result.topic !== 'string') throw Error();
      const summary = node('p','I heard · '+result.understood);
      summary.className='understood';
      body.append(summary);
      for (const [id,title] of result.choices) {
        if (typeof id !== 'string' || typeof title !== 'string') throw Error();
        const option = node('button',title);
        option.type = 'button';
        option.onclick = event => {
          if (event.isTrusted && option.isConnected) next(id);
        };
        body.append(option);
      }
      other(body,'sketch','sketch-message',(text,hint)=>next({topic:result.topic,other:text},hint),cancel);
      label.textContent = result.question;
    } else {
      if (result.status !== 'proposed' || !Array.isArray(result.parts) ||
          ![1,2].includes(result.parts.length)) throw Error();
      const notes = node('details','');
      notes.append(node('summary','What to check at the keyboard'));
      let shared = false;
      for (const [i,part] of result.parts.entries()) {
        const first = part.steps[0].goal;
        if (!/^(warm|bright) (electric piano|piano|pad)$/.test(first) ||
            part.engine !== (first.endsWith('electric piano') ? 'FM-X' : 'AWM2') ||
            ![1,2].includes(part.part) || part.backing !== Boolean(i)) throw Error();
        body.append(node('strong',(i ? 'Suggested backing · ' : 'Lead · ') + first +
          ' · Part ' + part.part + ' · ' + part.engine));
        const list = node('ul','');
        list.append(node('li',i ? 'Keep the pad behind the keys so the first strike stays clear.' :
          first.startsWith('warm') ? 'Round off the top while keeping the note distinct.' :
          'Bring out a glassy edge without relying on extra loudness.'));
        for (const [j,step] of part.steps.entries()) {
          if (typeof step.check !== 'string') throw Error();
          if (j) {
            if (!Object.hasOwn(ingredients,step.goal)) throw Error();
            list.append(node('li',ingredients[step.goal]));
            if (['reverb','chorus'].includes(step.goal)) shared = true;
          }
          notes.append(node('p','Part '+part.part+' · '+step.check));
        }
        body.append(list);
      }
      if (shared) body.append(node('p','Other Parts can share these effects. Check the whole blend.'));
      body.append(node('p','Proposed MONTAGE M layout only. No preset inspected, effects confirmed or controls assigned. Audition required.'),notes);
      const lead = result.parts[0].steps;
      if (key) {
        body.append(node('p','The separate recipe below needs its exact source files and a fresh review. The sketch cannot change that recipe.'));
      } else if (lead[0].goal.endsWith('electric piano') && lead.length===1 &&
                 (result.parts.length===1 || lead[0].goal.startsWith('warm'))) {
        const phrase = result.parts.length===2 ? 'Warm EP with an atmospheric pad' :
          lead[0].goal.startsWith('warm') ? 'Warmer EP' : 'Brighter EP';
        const tryRecipe = node('button','Replace description with “'+phrase+'”');
        tryRecipe.type = 'button';
        tryRecipe.onclick = event => {
          if (!event.isTrusted || !tryRecipe.isConnected || view.hidden) return;
          $('sources-restart').click();
          brief.value = phrase;
          brief.dispatchEvent(new Event('input',{bubbles:true}));
          brief.focus();
        };
        body.append(node('p','Try a separate recipe with similar tone. This replaces your words and checks source eligibility only.'),tryRecipe);
      }
      label.textContent = 'Listening sketch · No sound generated';
    }
    out.replaceChildren(body);
  }
  function reset(key,locked) {
    clear();
    button.hidden = false;
    const limit = $('sources-limit'), n = brief.value.length;
    limit.classList.toggle('over',n>180);
    limit.textContent = n+' / 180 characters for a sketch'+(n>180?' · Shorten the description to continue.':'');
    if (locked || n>180) button.disabled = true;
    const original = brief.value;
    const text = canonical[key] || original;
    function cancel() {
      revision++;
      pending?.abort();
      pending=null;
      button.disabled=locked || !original.trim() || original.length>180;
    }
    async function ask(answers,feedback) {
      if (view.hidden || original !== brief.value || locked || original.length>180) return;
      cancel();
      const id = revision, job = pending = new AbortController();
      const timer = setTimeout(()=>job.abort(),8000);
      if (feedback) feedback.textContent = 'Checking locally…';
      else { out.replaceChildren(); label.textContent = 'Planning locally…'; }
      button.disabled = true;
      try {
        const body = JSON.stringify({brief:text,answers});
        const bytes = await crypto.subtle.digest('SHA-256',new TextEncoder().encode(body));
        const digest = Array.from(new Uint8Array(bytes),b=>b.toString(16).padStart(2,'0')).join('');
        if (id!==revision || view.hidden || brief.value!==original) return;
        const response = await fetch('/api/sound-sketch',{method:'POST',mode:'same-origin',
          redirect:'error',cache:'no-store',signal:job.signal,headers:{'Content-Type':'application/json'},
          body});
        if (!response.ok) throw Error();
        const result = await response.json();
        if (id!==revision || view.hidden || brief.value!==original) return;
        checkReply(result,digest,text,answers);
        if (feedback && result.status==='unresolved') {
          feedback.textContent = 'That meaning isn’t supported for this choice. Your earlier answers are kept. Revise the wording or choose an option above.';
          return;
        }
        const history = result.accepted;
        show(result,(answer,hint)=>ask([...history,answer],hint),key,cancel);
        if (history?.length) {
          const revise=node('button','Revise last answer');
          revise.type='button';
          revise.onclick=e=>{ if(e.isTrusted && revise.isConnected) ask(history.slice(0,-1)); };
          out.append(revise);
        }
        if (answers.length || result.status === 'clarify') (out.querySelector('button') || label).focus();
      } catch {
        if (id===revision) (feedback || label).textContent = 'Sketch unavailable. Use one short line (up to 180 characters) and check the local Bridge.';
      } finally {
        clearTimeout(timer);
        if (id===revision) { pending=null; button.disabled=false; }
      }
    }
    button.onclick = event => { if (event.isTrusted) ask([]); };
  }
  return {reset,other};
})();
