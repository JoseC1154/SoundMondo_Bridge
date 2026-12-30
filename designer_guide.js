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
  function show(result, next, key) {
    if (result?.schema !== 'sound-sketch/1' || result.sound_created !== false) throw Error();
    const body = document.createDocumentFragment();
    if (result.status === 'unsupported') {
      label.textContent = 'I can’t sketch that whole request. Could you describe one piano, EP or pad by its tone, touch or space? Try “glassy EP with a longer release”. No sound created.';
      return;
    }
    if (result.status === 'clarify') {
      if (typeof result.question !== 'string' || !Array.isArray(result.choices) ||
          result.choices.length < 2 || result.choices.length > 4) throw Error();
      for (const [id,title] of result.choices) {
        if (typeof id !== 'string' || typeof title !== 'string') throw Error();
        const option = node('button',title);
        option.type = 'button';
        option.onclick = event => {
          if (event.isTrusted && option.isConnected) next(id);
        };
        body.append(option);
      }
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
    if (locked) button.disabled = true;
    const original = brief.value;
    const text = canonical[key] || original;
    async function ask(answers) {
      if (view.hidden || original !== brief.value || locked) return;
      clear();
      const id = revision, job = pending = new AbortController();
      const timer = setTimeout(()=>job.abort(),8000);
      label.textContent = 'Planning locally…';
      button.disabled = true;
      try {
        const response = await fetch('/api/sound-sketch',{method:'POST',mode:'same-origin',
          redirect:'error',cache:'no-store',signal:job.signal,headers:{'Content-Type':'application/json'},
          body:JSON.stringify({brief:text,answers})});
        if (!response.ok) throw Error();
        const result = await response.json();
        if (id===revision && !view.hidden && brief.value===original) {
          show(result,answer=>ask([...answers,answer]),key);
          if (answers.length || result.status === 'clarify') (out.querySelector('button') || label).focus();
        }
      } catch {
        if (id===revision) label.textContent = 'Sketch unavailable. Use one short line (up to 180 characters) and check the local Bridge.';
      } finally {
        clearTimeout(timer);
        if (id===revision) { pending=null; button.disabled=false; }
      }
    }
    button.onclick = event => { if (event.isTrusted) ask([]); };
  }
  return {reset};
})();
