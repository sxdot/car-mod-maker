'use strict';
const KEY = location.hash.slice(1), $ = id => document.getElementById(id);
const STEPS = [['parts', 'Wheels'], ['materials', 'Materials'], ['details', 'Details'], ['tuning', 'Parts, suspension'], ['lamps', 'Lamps, exhaust'], ['extras', 'Sound, smoke'], ['looks', 'Liveries, kits'], ['finish', 'Finish']];
const MOD_STEPS = [['details', 'Details'], ['tuning', 'Parts, suspension'], ['materials', 'Materials'], ['lamps', 'Lamps, exhaust'], ['liveries', 'Liveries'], ['modfinish', 'Finish']];
const PARTS = [['body', 'Body', '#9aa5b1'], ['tyre', 'Tyre', '#2b2f36'], ['rim', 'Rim', '#e0a526'], ['wheel', 'Brakes, hubs', '#8a5bd1'], ['delete', 'Remove', '#cf3f35']];
const ROLES = [['paint', 'Paint (dealer colours)', '#2f7fd6'], ['livery', 'Livery, decals', '#d667b5'], ['glass', 'Glass', '#62c3d9'], ['chrome', 'Chrome, metal', '#d0d5da'],
  ['head', 'Headlamp', '#ffe27a'], ['tail', 'Tail or brake lamp', '#e2382c'], ['drl', 'Running light', '#ffffff'], ['plain', 'Plain (trim, interior)', '#6b7480']];
const LAMPS = [['head', 'Headlamp', '#ffd84d'], ['rear', 'Tail and brake lamp', '#ff2a1a'], ['tail', 'Tail lamp only', '#ff6a5a'], ['brake', 'Brake lamp only', '#b80f00'], ['drl', 'Running light', '#ffffff']];
let S = null, P = null, M = null, step = 'parts', chosen = new Set(), chosenMaterial = null, onlyPart = false, hidden = new Set(), ownLook = false, drawn = '', bodyOpen = null;
let pipeAt = -1, pipeTool = null, lampAt = -1, lampTool = null, shown = '', timer = null, jobLines = [], jobNext = 0;

function el(tag, props = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (v === null || v === undefined) continue;
    if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else if (k === 'class') e.className = v;
    else if (k in e && k !== 'list') e[k] = v; else e.setAttribute(k, v);
  }
  e.append(...kids.flat().filter(k => k !== null && k !== undefined && k !== false));
  return e;
}
const fill = (node, kids) => node.replaceChildren(...kids.flat(3).filter(k => k !== null && k !== undefined && k !== false));
const button = (text, onclick, cls = '', more = {}) => el('button', {type: 'button', class: cls, onclick, ...more}, text);
const soft = (...t) => el('p', {class: 'soft'}, ...t);
let toastTimer;
function toast(text) { const t = $('toast'); t.textContent = text; t.hidden = false; clearTimeout(toastTimer); toastTimer = setTimeout(() => t.hidden = true, 9000); }

async function call(name, body = {}) {
  let r;
  try { r = await fetch('/api/' + name, {method: 'POST', headers: {'X-Key': KEY, 'Content-Type': 'application/json'}, body: JSON.stringify(body)}); }
  catch { throw new Error('Car Mod Maker is no longer running. Start it again.'); }
  const j = await r.json();
  if (!r.ok) throw new Error(j.error || 'That did not work.');
  return j;
}
const guard = f => async (...a) => { try { return await f(...a); } catch (e) { toast(e.message); } };
/* Opens a folder in the file manager. On a phone there is none to open: the app says where it is. */
const show = async body => { const r = await call('show', body); if (r.said) toast(r.said); };
let saving = Promise.resolve();
let liveryOpen = false;
function toggleLivery(open = !liveryOpen) {
  liveryOpen = open;
  const frame = $('livery-frame');
  if (open && !frame.getAttribute('src')) frame.src = '/livery.html#' + encodeURIComponent(KEY);
  $('livery-workspace').hidden = !open;
  document.body.classList.toggle('livery-open', open);
  $('b-livery').classList.toggle('on', open);
  $('b-livery').setAttribute('aria-pressed', String(open));
  $('b-livery').textContent = open ? 'Back to Mod Maker' : 'Livery Creator';
  if (!open) render();
}
$('b-livery').onclick = () => toggleLivery();

/* Changes are sent one after the other, so a slow one can never undo a later one. */
function change(body, redraw = true) {
  saving = saving.then(async () => { try { got(M ? await call('mod_change', {edit: body}) : await call('change', body)); steps(); if (redraw) render(); else restyle(); } catch (e) { toast(e.message); take(await call('state')); render(); } });
  return saving;
}
const file = what => `/file/${what}?key=${KEY}&t=${Date.now()}`;
const at = (o, path) => path.split('.').reduce((x, k) => x && x[k], o);
const mb = n => n > 1e6 ? (n / 1048576).toFixed(1) + ' MB' : Math.max(1, Math.round(n / 1024)) + ' KB';

// ------------------------------------------------------------------ start, home
const take = s => { S = s; M = S.mod; P = M ? M.edit : S.project; };
/* What a call gives back: the open project, or the open finished mod, whose current car takes a project's place on the pages. */
const got = r => { if (M) { M = r; P = M.edit; } else P = r; };
async function refresh() { take(await call('state')); render(); if (S.job && S.job.state === 'running') watch(); }

function steps() {
  $('title').textContent = M ? M.title : P ? P.doc.project.title : 'Car Mod Maker';
  $('b-home').hidden = !P && !M;
  const all = M ? MOD_STEPS : STEPS;
  $('steps').replaceChildren(...(P && P.imported ? all.map(([k, name], i) => {
    const must = (P.todo[k] || []).some(t => t[0]);
    return button('', () => go(k), step === k ? 'on' : '', {title: must ? name + ': something is still missing' : null, 'aria-current': step === k ? 'step' : null});
  }) : []));
  if (P && P.imported) [...$('steps').children].forEach((b, i) => { const [k, name] = all[i]; b.append(`${i + 1} ${name}`); if ((P.todo[k] || []).some(t => t[0])) b.append(el('span', {class: 'mark'}, ' •')); });
}
function go(k) { if (liveryOpen) toggleLivery(false); step = k; lampTool = pipeTool = null; ownLook = false; $('panel').scrollTop = 0; render(); }

function render() {
  steps();
  const home = M ? !['materials', 'lamps'].includes(step) || P.trouble || !P.converted : !P || !P.imported;
  document.body.classList.toggle('home', home);
  const top = $('panel').scrollTop, lists = () => [...$('panel').querySelectorAll('.list')], was = lists().map(x => x.scrollTop), same = drawn === step;
  drawn = step;
  fill($('panel'), M ? [modHead(), {details: modDetails, tuning: tuningStep, materials: modMaterials, lamps: modLamps, liveries: modPage, modfinish: modFinish}[step]()] : home ? (P ? reading() : start()) : {parts: partsStep, materials: materialsStep, details: detailsStep, tuning: tuningStep, lamps: lampsStep, extras: extrasStep, looks: looksStep, finish: finishStep}[step]());
  if (same) lists().forEach((x, i) => { x.scrollTop = was[i] || 0; });      // a click in a long list leaves it where it was
  $('panel').scrollTop = top;
  if (home) { shown = ''; Viewer.clear(); return; }
  stage();
}

function start() {
  const trouble = Object.keys(S.problems), title = el('input', {placeholder: 'Volkswagen Golf GTI 1992', maxLength: 60});
  const src = el('input', {placeholder: 'A .glb, .gltf, .fbx, .obj, .dae, .kn5 or .blend file, or a .zip'});
  const make = guard(async () => { take(await call('new', {title: title.value, source: src.value})); step = 'parts'; bodyOpen = null; chosen.clear(); hidden.clear(); render(); watch(); });
  return [
    el('h1', {}, 'Make a car mod from a 3D model'),
    el('p', {}, 'You point at the wheels, paint and lamps on the car, fill in its real figures, and get a mod for GT3 Revisited and one for GT4 Revisited.'),
    trouble.length ? el('p', {class: S.problems.blender ? 'bad' : 'warn'}, S.problems.blender && S.phone ? 'Blender is not installed on this phone, so new cars cannot be made here. Changing a finished mod below works without it.' : S.problems.blender || 'Some game tools or discs are not set yet. You need them to choose donor cars and to check the mods. ', ' ', button('Open Settings', settingsDialog)) : null,
    el('h2', {}, 'New car'),
    el('div', {class: 'fields'},
      el('label', {class: 'f full'}, 'Name, with the year', title),
      el('div', {class: 'full'}, el('label', {class: 'f'}, '3D model', src), el('div', {class: 'row'}, button('Browse…', () => browse({types: ['.glb', '.gltf', '.fbx', '.obj', '.dae', '.kn5', '.blend', '.zip'], start: src.value, title: 'Choose the 3D model', done: p => src.value = p})))),
    ),
    soft('Only share a car if its model\'s licence allows it. Models taken from other games may not be shared.'),
    el('div', {class: 'row'}, button('Start', make, 'main', {disabled: !!S.problems.blender})),
    el('h2', {}, 'Change a finished mod'),
    soft('For a car mod that is already made, with this app or without it. Change its figures, engine, parts, suspension, paint, materials and lamps, or add liveries. This needs no Blender, and a disc only to choose donor cars and engine sounds.'),
    el('div', {class: 'row'}, button('Import a mod (.zip)…', () => browse({types: ['.zip'], start: '', title: 'Choose the finished mod', done: importMod})), button('Import its folder…', () => browse({types: 'dir', start: '', title: 'Choose the mod\'s folder', done: importMod}), 'quiet')),
    el('h2', {}, 'Open a car'),
    S.recent.length ? el('div', {class: 'list'}, S.recent.map(r => el('button', {class: 'item', title: r.path, onclick: () => openCar(r.path)}, el('span', {class: 'name'}, r.name)))) : soft('Cars you make are listed here.'),
    el('div', {class: 'row'}, button('Open another folder…', () => browse({types: 'dir', start: S.settings.projects, title: 'Choose a car project', done: openCar}))),
    soft('Projects made with carkit (a folder with a car.toml) open too.')];
}
const openCar = guard(async path => { take(await call('open', {path})); step = M ? 'details' : 'parts'; bodyOpen = null; chosen.clear(); hidden.clear(); render(); if (P && !P.imported) run('read'); });
const importMod = guard(async source => { toast('Unpacking the mod…'); take(await call('import_mod', {source})); $('toast').hidden = true; step = 'details'; hidden.clear(); render(); watch(); });

function reading() {
  return [el('h1', {}, P.doc.project.title), el('p', {}, 'The model has to be read before you can work on it.'),
    el('div', {class: 'row'}, button('Read the model', () => run('read'), 'main'), button('Back', () => $('b-home').click()))];
}

// ------------------------------------------------------------------ long steps
const run = guard(async (kind, args) => { await saving; const j = await call('start', {kind, args}); jobLines = []; jobNext = 0; showJob(j); watch(); });
function watch() { clearTimeout(timer); timer = setTimeout(poll, 400); }
async function poll() {
  let j;
  try { j = await call('progress', {since: jobNext}); } catch (e) { toast(e.message); return; }
  if (j.next < jobNext) { jobLines = []; jobNext = 0; return watch(); }
  jobLines.push(...j.lines); jobNext = j.next; showJob(j);
  if (j.state === 'running') return watch();
  jobNext = 0; const log = jobLines; jobLines = [];
  if (j.state === 'done') { $('job').hidden = true; shown = ''; if (j.kind === 'convert' && step !== 'finish') step = 'lamps'; }
  else { jobLines = log; showJob(j); }
  try { await refresh(); } catch (e) { toast(e.message); }
}
function showJob(j) {
  const box = $('job'), open = box.querySelector('pre') !== null && !box.querySelector('pre').hidden;
  const log = el('pre', {hidden: !(open || j.state === 'failed')}, jobLines.slice(-400).join('\n'));
  box.replaceChildren(el('div', {class: 'row'},
    j.state === 'running' ? el('progress') : null,
    el('span', {class: 'wide ' + (j.state === 'failed' ? 'bad' : '')}, j.state === 'running' ? (j.step || 'Starting') + '…' : j.error || 'Stopped.'),
    button('Messages', () => { log.hidden = !log.hidden; log.scrollTop = 1e9; }),
    j.state === 'running' ? button('Stop', guard(() => call('stop'))) : button('Close', () => box.hidden = true)), log);
  box.hidden = false; log.scrollTop = 1e9;
}
const busy = () => !$('job').hidden && $('job').querySelector('progress');

// ------------------------------------------------------------------ the 3D view of each step
const stage = guard(async () => {
  const c = P.converted, body = step === 'lamps' || step === 'extras' || step === 'looks' || step === 'finish';
  const want = body ? (c ? 'body' : '') : 'view', id = want && want + P.dir + (body ? JSON.stringify(c.materials) + c.scale : '');
  tools();
  if (id !== shown) {
    shown = id;
    if (want) { await Viewer.load(file(want)); if (id !== shown) return; } else Viewer.clear();
  }
  Viewer.up(body ? 'z' : (P.doc.source.up || 'z').replace('+', ''));
  restyle();
});
const colourOf = (list, k) => (list.find(x => x[0] === k) || list[0])[2];
function materialPick(name, part) { const o = P.app.only_part[part]; return o || P.materials.find(m => m.name === name) || {role: 'plain'}; }
function restyle() {
  if (!P || !P.imported) return;
  const roles = Object.fromEntries(P.parts.map(p => [p.name, p.role]));
  const replaced = n => P.app.axles ? ['tyre', 'rim', 'wheel'].includes(roles[n]) : !!P.app.wheel && ['rim', 'wheel'].includes(roles[n]);     // these make way for other wheels
  if (step === 'parts' || step === 'details') Viewer.paint(u => ({color: ownLook || step === 'details' ? null : colourOf(PARTS, roles[u.part] || 'body'), on: step === 'parts' && chosen.has(u.part), show: !isHidden(u.part, u.material) && !(step === 'details' && (roles[u.part] === 'delete' || replaced(u.part))), see: roles[u.part] === 'delete' ? 0.35 : replaced(u.part) ? 0.12 : 0}));
  else if (step === 'materials') Viewer.paint(u => { const r = materialPick(u.material, u.part).role;
    return {color: ownLook ? null : colourOf(ROLES, r), see: r === 'glass' ? 0.4 : 0, on: onlyPart ? chosen.has(u.part) : u.material === chosenMaterial, show: roles[u.part] !== 'delete' && !replaced(u.part) && !isHidden(u.part, u.material)}; });
  else Viewer.paint(() => ({color: null}));
  const marks = [];
  if (step === 'parts' && P.doc.source.front) {
    const b = Viewer.bounds(Viewer.parts().filter(m => roles[m.userData.part] !== 'delete')).applyMatrix4(Viewer.rootMatrix()), s = b.getSize(new THREE.Vector3()), m = b.getCenter(new THREE.Vector3());
    const d = {'-y': [0, 0, 1], '+y': [0, 0, -1], y: [0, 0, -1], '+x': [1, 0, 0], x: [1, 0, 0], '-x': [-1, 0, 0]}[P.doc.source.front], L = Math.abs(d[0]) * s.x + Math.abs(d[2]) * s.z;
    if (!b.isEmpty()) marks.push(Viewer.pointer([m.x + d[0] * L * 0.2, b.max.y + s.y * 0.12, m.z + d[2] * L * 0.2], d, L * 0.45, 0xff7a00));
  }
  if (step === 'lamps' || step === 'extras' || step === 'looks' || step === 'finish') {
    const c = P.converted;
    if (c) for (const w of wheelPlaces(roles)) marks.push(Viewer.tyre(w.at, w.r, w.w, w.out, !!P.app.wheel));
    if (step === 'lamps') P.lamps.forEach((l, i) => {
      if (!l.at) return;
      const f = l.faces || [0, 0, 1], sc = Array.isArray(l.scale) ? l.scale[0] : l.scale || 0.6;
      for (const p of l.at) for (const x of l.mirror !== false && Math.abs(p[0]) > 0.001 ? [1, -1] : [1]) {
        const q = [x * p[0], p[1], p[2]];
        marks.push(Viewer.ball(q, 0.02 + 0.045 * Math.min(sc, 1.5), colourOf(LAMPS, l.kind), i !== lampAt && lampAt >= 0));
        if (i === lampAt) marks.push(Viewer.arrow(q, [x * f[0], f[1], f[2]], 0.3, 0xff7a00));
      }
    });
  }
  if (step === 'lamps') (P.exhausts || []).forEach((x, i) => marks.push(Viewer.ball(x.at, 0.03, 0x35c8ff, i !== pipeAt && pipeAt >= 0), Viewer.arrow(x.at, x.dir, 0.3, i === pipeAt ? 0xff7a00 : 0x35c8ff)));
  const own = P.app.wheel, where = wheelPlaces(roles);
  if (P.app.axles && (step === 'parts' || step === 'materials' || step === 'details')) for (const w of where) marks.push(Viewer.tyre(w.at, w.r, w.w, w.out, !!own));
  Viewer.marks(marks);
  Viewer.rims(own ? file('wheel').replace(/&t=.*/, '&t=' + own.made) : '', where.map(w => ({r: w.r * 0.68, out: w.out, at: w.at.map((v, i) => v + w.out[i] * w.w * 0.5)})),
    n => (own && own.materials.find(m => m.name === n) || {}).color);
}
/* The four wheels as the 3D view has them: {at, r (radius), w (width), out (the way the wheel's face looks)}. */
function wheelPlaces(roles) {
  const c = P.converted, a = P.app.axles;
  if (step === 'lamps' || step === 'extras' || step === 'looks' || step === 'finish') return c ? ['fl', 'fr', 'rl', 'rr'].map(k => ({at: c.hubs_gltf[k], r: c.tyre_radius_m[k], w: c.tyre_width_m[k], out: [k[1] === 'l' ? 1 : -1, 0, 0]})) : [];
  const d = {'-y': [0, 0, 1], '+y': [0, 0, -1], y: [0, 0, -1], '+x': [1, 0, 0], x: [1, 0, 0], '-x': [-1, 0, 0]}[P.doc.source.front];
  if (!d) return [];
  const left = [d[2], 0, -d[0]], put = (x, y, z) => [left[0] * x + d[0] * z, y, left[2] * x + d[2] * z];
  if (a) return [[1, a.front], [-1, a.front], [1, a.rear], [-1, a.rear]].map(([s, z]) => ({at: put(a.mid + s * a.side, a.height, z), r: a.radius, w: a.width, out: left.map(v => v * s)}));
  const list = Viewer.parts().filter(m => roles[m.userData.part] === 'tyre');
  if (!list.length || !P.app.wheel) return [];
  const b = Viewer.bounds(list).applyMatrix4(Viewer.rootMatrix()), r = (b.max.y - b.min.y) / 2, z = [b.min, b.max].map(v => v.x * d[0] + v.z * d[2]).sort((p, q) => p - q), x = [b.min, b.max].map(v => v.x * left[0] + v.z * left[2]).sort((p, q) => p - q);
  return [[1, 1], [-1, 1], [1, 0], [-1, 0]].map(([s, f]) => ({at: put(s > 0 ? x[1] - r * 0.35 : x[0] + r * 0.35, b.min.y + r, f ? z[1] - r : z[0] + r), r, w: r * 0.7, out: left.map(v => v * s)}));
}
function tools() {
  const views = step === 'lamps' || step === 'extras' || step === 'looks' || step === 'finish' || !P.doc.source.front ? 0 : {'-y': 0, '+y': Math.PI, y: Math.PI, '+x': Math.PI / 2, x: Math.PI / 2, '-x': -Math.PI / 2}[P.doc.source.front];
  fill($('stage-tools'), [button('Front', () => Viewer.look(views, 0.12)), button('Side', () => Viewer.look(views + Math.PI / 2, 0.12)), button('Back', () => Viewer.look(views + Math.PI, 0.12)), button('Fit', Viewer.fit),
    step === 'parts' || step === 'materials' ? button('Model\'s own look', e => { ownLook = !ownLook; e.target.classList.toggle('on', ownLook); restyle(); }, ownLook ? 'on' : '') : null,
    (step === 'parts' || step === 'materials') ? [button('Hide selected', hideChosen, '', {disabled: !chosenUnits().length, title: 'H'}), button('Show only selected', onlyChosen, '', {disabled: !chosenUnits().length, title: 'Shift+H'})] : null,
    hidden.size ? button('Show hidden', showAll, 'on', {title: 'Alt+H'}) : null]);
  $('hint').textContent = {parts: 'Click a part to choose it. Ctrl+click adds more. H hides it, Alt+H shows everything. Drag to turn, right-drag to move, scroll to zoom.', materials: 'Click the car to choose a material. H hides it, Alt+H shows everything.', details: '', finish: '',
    lamps: pipeTool ? 'Click the end of the exhaust pipe.' : lampTool ? 'Click the lamp on the car.' : 'Drag to turn, right-drag to move, scroll to zoom.'}[step];
}
/* What is hidden in the 3D view, by part and material: one object can have many materials. It changes nothing in the mod. */
const unit = (part, material) => part + '\n' + material, isHidden = (part, material) => hidden.has(unit(part, material));
const unitsOf = p => (p.mats.length ? p.mats : ['']).map(m => unit(p.name, m)), unitsWith = name => P.parts.filter(p => p.mats.includes(name)).map(p => unit(p.name, name));
const chosenUnits = () => step === 'materials' && !onlyPart ? unitsWith(chosenMaterial) : P.parts.filter(p => chosen.has(p.name)).flatMap(unitsOf);
function hideChosen() { chosenUnits().forEach(u => hidden.add(u)); chosen.clear(); chosenMaterial = null; render(); }
function onlyChosen() { const keep = new Set(chosenUnits()); if (!keep.size) return; hidden = new Set(P.parts.flatMap(unitsOf).filter(u => !keep.has(u))); render(); }
function showAll() { hidden.clear(); render(); }
const EYE = '<svg viewBox="0 0 20 20" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><path d="M2 10s3-5 8-5 8 5 8 5-3 5-8 5-8-5-8-5z"/><circle cx="10" cy="10" r="2.4"/>';
/* The eye at the end of a row in a list. */
function eye(units, name) {
  const off = units.length > 0 && units.every(u => hidden.has(u)), say = (off ? 'Show ' : 'Hide ') + name;
  return el('button', {type: 'button', class: 'eye quiet' + (off ? ' off' : ''), title: say, 'aria-label': say, innerHTML: EYE + (off ? '<path d="M3 17L17 3"/>' : '') + '</svg>', onclick: e => { e.stopPropagation(); units.forEach(u => off ? hidden.delete(u) : hidden.add(u)); render(); }});
}
document.addEventListener('keydown', e => {
  if (e.code !== 'KeyH' || e.ctrlKey || e.metaKey || !P || !P.imported || (step !== 'parts' && step !== 'materials') || $('dialog').open || e.target.closest('input:not([type=checkbox]), select, textarea')) return;
  e.preventDefault();
  if (e.altKey) showAll(); else if (!chosenUnits().length) toast('Click a part of the car first.'); else if (e.shiftKey) onlyChosen(); else hideChosen();
});
Viewer.onpick = (hit, more) => {
  if (!P || !P.imported) return;
  if (step === 'parts' || (step === 'materials' && onlyPart)) {
    if (!more) chosen.clear();
    if (hit) { if (more && chosen.has(hit.part)) chosen.delete(hit.part); else chosen.add(hit.part); }
    render(); scrollTo();
  } else if (step === 'materials') { chosenMaterial = hit ? hit.material : null; render(); scrollTo(); }
  else if (step === 'lamps' && hit && pipeTool) placePipe(hit);
  else if (step === 'lamps' && hit && lampTool) placeLamp(hit);
};
const scrollTo = () => { const x = $('panel').querySelector('.item.on'); if (x) x.scrollIntoView({block: 'nearest'}); };
const legend = list => el('div', {class: 'key'}, list.map(([, name, c]) => el('span', {}, el('i', {class: 'dot', style: `background:${c}`}), name)));
const todo = k => (P.todo[k] || []).length ? el('ul', {class: 'todo'}, P.todo[k].map(([must, t]) => el('li', {class: must ? 'bad' : 'warn'}, t))) : null;
const next = k => el('div', {class: 'row', style: 'margin-top:20px'}, button('Next: ' + (M ? MOD_STEPS : STEPS).find(s => s[0] === k)[1], () => go(k), 'main'));

// ------------------------------------------------------------------ 1 wheels and direction
function partsStep() {
  const turn = by => () => { const ring = ['-y', '+x', '+y', '-x']; change({set: {'source.front': ring[(ring.indexOf(P.doc.source.front) + by + 4) % 4]}}); };
  const set = r => () => { if (!chosen.size) return toast('Click a part of the car first.'); change({parts: Object.fromEntries([...chosen].map(n => [n, r]))}); };
  const wheels = P.parts.filter(p => p.role !== 'body'), none = !P.parts.some(p => p.role === 'tyre');
  return [
    el('h1', {}, 'Which way, and which wheels'),
    el('p', {}, 'The games add their own tyres and spin the rims, so the wheels must come off the body.'),
    P.app.front_sure === false ? el('p', {class: 'warn'}, 'The model does not say which end is the front. Please check the arrow.') : null,
    el('div', {class: 'row'}, el('span', {class: 'wide'}, 'The orange arrow must point ahead of the nose.'), button('Turn round', turn(2)), button('Quarter turn', turn(1))),
    el('label', {class: 'f'}, 'If the car lies on its side or roof, change its up direction', pick([['z', 'Standing on its wheels'], ['y', 'Turn 1'], ['-y', 'Turn 2'], ['-z', 'Upside down'], ['x', 'Turn 3'], ['-x', 'Turn 4']], (P.doc.source.up || 'z').replace('+', ''), v => change({set: {'source.up': v}}))),
    P.app.axles || none ? placePart() : null,
    el('h2', {}, 'Chosen parts are'),
    el('div', {class: 'row'}, PARTS.map(([k, name, c]) => el('button', {type: 'button', onclick: set(k)}, el('i', {class: 'dot', style: `background:${c};display:inline-block;margin-right:6px`}), name))),
    el('div', {class: 'row'}, button('Also choose the same part on the other wheels', alike, '', {disabled: !chosen.size})),
    splitPart(),
    soft('Rim is the part that turns, spokes included. The front left one is used for all four. Use Remove for shadows, ground plates and stands.'),
    todo('parts'),
    ownWheel(),
    !P.app.axles && !none ? el('details', {}, el('summary', {}, 'The wheels of this model are no good?'), soft('Plain stand-in wheels can take their place. The marked wheel parts then come off.'), button('Use stand-in wheels', () => change({axles: 'guess'}))) : null,
    el('h2', {}, `Wheel parts and removed parts (${wheels.length})`),
    partList(wheels, 'None yet.'),
    el('details', {open: bodyOpen ?? P.parts.length < 30, ontoggle: e => { if (e.target.isConnected) bodyOpen = e.target.open; }}, el('summary', {}, `Body parts (${P.parts.length - wheels.length})`), partList(P.parts.filter(p => p.role === 'body'), 'None.')),
    next('materials')];
}
/* A model without wheels: plain stand-ins show the app where the axles are. */
function placePart() {
  const a = P.app.axles;
  if (!a) return el('div', {class: 'box'}, el('h2', {}, 'No wheels on this model?'), el('p', {}, 'Then the app puts plain stand-in wheels into the wheel arches. In the game the car gets real tyres, with the donor car\'s rims or a wheel model of your own.'),
    el('div', {class: 'row'}, button('This model has no wheels', () => change({axles: 'guess'}), 'main', {disabled: !P.doc.source.front})));
  const L = Math.abs(a.front - a.rear) || 1, mm = P.doc.source.wheelbase_m ? P.doc.source.wheelbase_m * 1000 / L : 0, base = {...a};
  const slide = (label, key, lo, hi) => {
    const say = el('span', {class: 'soft'}, ''), tell = () => say.textContent = key === 'radius' && mm ? `: ${Math.round(2 * P.app.axles.radius * mm)} mm across` : '';
    const input = el('input', {type: 'range', min: 0, max: 1000, step: 1, value: Math.round((a[key] - lo) / (hi - lo) * 1000),
      oninput: () => { const x = P.app.axles; x[key] = lo + input.value / 1000 * (hi - lo); if (key === 'radius') x.width = 0.7 * x.radius; tell(); restyle(); }, onchange: () => change({axles: {...P.app.axles}}, false)});
    tell();
    return el('label', {class: 'f full'}, el('span', {}, label, say), input);
  };
  return el('div', {class: 'box'}, el('h2', {}, 'Where the wheels go'),
    el('p', {}, 'Look from the side and move them into the wheel arches. The distance between the axles sets the car\'s size, so take care with it.'),
    el('div', {class: 'row'}, button('Look from the side', () => $('stage-tools').children[1].click()), button('Guess again', () => change({axles: 'guess'})), button(P.parts.some(p => p.role === 'tyre') ? 'Use the model\'s own wheels' : 'Take them away', () => change({axles: null}), 'quiet')),
    el('div', {class: 'fields'}, slide('Front wheels: back or ahead', 'front', base.front - 0.2 * L, base.front + 0.2 * L), slide('Rear wheels: back or ahead', 'rear', base.rear - 0.2 * L, base.rear + 0.2 * L),
      slide('Lower or higher', 'height', base.height - 0.12 * L, base.height + 0.12 * L), slide('Smaller or larger', 'radius', 0.07 * L, 0.19 * L), slide('Further in or out', 'side', base.side - 0.12 * L, base.side + 0.12 * L)));
}
/* A wheel model of the person's own, for any car and at any time. */
function ownWheel() {
  const w = P.app.wheel, off = {disabled: busy()};
  const choose = () => browse({types: ['.glb', '.gltf', '.fbx', '.obj', '.dae', '.kn5', '.blend', '.zip'], start: '', title: 'Choose a wheel model', done: p => run('wheel', {file: p})});
  if (!w) return [el('h2', {}, 'Your own wheels'), soft('Optional. Any 3D model of one wheel, with or without its tyre. You can add it now, or come back for it later.'), el('div', {class: 'row'}, button('Add a wheel model…', choose, '', off))];
  const cut = typeof w.tyre === 'number', about = {name: 'Its tyre was found and taken off.', piece: 'Its tyre was found and taken off.', cut: 'The tyre is cut off where you said.', none: w.tyre === 'none' ? 'Nothing is taken off.' : 'No tyre was found on it, so all of it is used as the rim. If it does have one, say so below.'}[w.tyre_found];
  return [el('h2', {}, 'Your own wheels'), el('p', {}, w.file.split('/').pop(), el('span', {class: 'soft'}, `  ${w.tris.toLocaleString()} triangles. ${about}`)),
    w.tris > 40000 ? el('p', {class: 'warn'}, 'That is a lot of detail for a wheel that is drawn four times. The games may run slower with many of these cars.') : null,
    el('div', {class: 'row'}, button('Turn its face round', () => run('wheel', {flip: !w.flip}), '', off), button('Choose another…', choose, '', off), button('Remove it', () => change({wheel: null}), 'quiet', off)),
    el('div', {class: 'fields'},
      el('label', {class: 'f full'}, 'The tyre on this model', pick([['', 'Find it by itself'], ['none', 'It has none: keep everything'], ['cut', 'Tyre and rim are one piece: cut it off']], cut ? 'cut' : w.tyre || '', v => run('wheel', {tyre: v === 'cut' ? 'best' : v || null}), off)),
      cut ? el('label', {class: 'f full'}, `The tyre begins at ${Math.round(w.tyre * 100)} % of the wheel`, el('input', {type: 'range', min: 40, max: 95, step: 1, value: Math.round(w.tyre * 100), ...off, onchange: e => run('wheel', {tyre: +e.target.value / 100})})) : null,
      w.materials.map(m => el('div', {class: 'full row'}, el('span', {class: 'name wide', title: m.was}, m.was), pick([['chrome', 'Metal'], ['plain', 'Plain']], m.role, v => change({wheel: {materials: {[m.name]: {role: v}}}}), {'aria-label': 'What ' + m.was + ' is', style: 'width:auto'}),
        el('input', {type: 'color', 'aria-label': 'Colour of ' + m.was, value: m.color || '#808080', onchange: e => change({wheel: {materials: {[m.name]: {color: e.target.value}}}})}), m.color ? button('As in the model', () => change({wheel: {materials: {[m.name]: {color: null}}}}), 'quiet') : null)),
      el('label', {class: 'f full'}, 'Wheel model made by, and its licence', el('input', {value: w.credit || '', placeholder: 'Goes into the mod\'s credits', onchange: e => change({wheel: {credit: e.target.value}}, false)})))];
}
/* A wheel that is one piece: cut it into tyre and rim, and let the cut be moved or taken back. */
function splitPart() {
  const cuts = P.app.splits || {}, whole = n => Object.keys(cuts).find(k => cuts[k].tyre.includes(n) || cuts[k].rim.includes(n));
  const names = [...chosen], cut = [...new Set(names.map(whole).filter(Boolean))], fresh = names.filter(n => !whole(n));
  if (!names.length) return soft('Is a wheel one piece, tyre and rim together? Click it to cut it in two.');
  if (cut.length) {
    const now = Math.round(100 * (cuts[cut[0]].cut || 0.69));
    return el('div', {}, el('label', {class: 'f'}, cuts[cut[0]].cut ? `The tyre begins at ${now} % of the wheel` : 'Tyre and rim were loose pieces. Move this to cut at a place of your own',
      el('input', {type: 'range', min: 45, max: 95, step: 1, value: now, disabled: busy(), onchange: e => run('split', {cuts: Object.fromEntries(cut.map(k => [k, +e.target.value / 100]))})})),
      el('div', {class: 'row'}, button('Put them back together', () => { chosen.clear(); run('split', {undo: cut}); }, 'quiet', {disabled: busy()})));
  }
  return el('div', {class: 'row'}, button('Split tyre from rim', () => run('split', {cuts: Object.fromEntries(fresh.map(k => [k, null]))}), '', {disabled: busy()}), soft('For wheels that are one piece.'));
}
/* Long names often all begin alike: show only what tells them apart. */
function shorten(names) {
  if (names.length < 3) return n => n;
  let p = names[0]; for (const n of names) while (!n.startsWith(p)) p = p.slice(0, -1);
  p = p.slice(0, Math.max(...['_', ' ', ':', '.', '|', '/'].map(c => p.lastIndexOf(c))) + 1);
  return p.length > 6 ? n => '…' + n.slice(p.length) : n => n;
}
const partList = (rows, none) => rows.length ? el('div', {class: 'list'}, rows.slice(0, 600).map(p => el('div', {class: 'item two' + (chosen.has(p.name) ? ' on' : '')}, el('button', {type: 'button', class: 'pickrow', title: p.name, onclick: e => { if (!(e.ctrlKey || e.metaKey || e.shiftKey)) chosen.clear(); chosen.has(p.name) ? chosen.delete(p.name) : chosen.add(p.name); render(); }},
  el('i', {class: 'dot', style: `background:${colourOf(PARTS, p.role)}`}), el('span', {class: 'name'}, shorten(P.parts.map(x => x.name))(p.name))), eye(unitsOf(p), p.name)))) : soft(none);
function alike() {
  const box = {};
  for (const m of Viewer.parts()) (box[m.userData.part] ||= new THREE.Box3()).union(m.geometry.boundingBox);
  const s = n => box[n].getSize(new THREE.Vector3()), low = n => box[n].min.y;
  for (const n of [...chosen]) {
    if (!box[n]) continue;
    const a = s(n), big = Math.max(a.x, a.y, a.z);
    for (const m in box) { const b = s(m); if (Math.abs(b.y - a.y) < big * 0.05 && Math.abs(low(m) - low(n)) < big * 0.08 && (Math.abs(b.x - a.x) < big * 0.06 && Math.abs(b.z - a.z) < big * 0.06)) chosen.add(m); }
  }
  render();
}

// ------------------------------------------------------------------ 2 materials
function pick(options, value, onchange, more = {}) { const s = el('select', {...more, onchange: e => onchange(e.target.value)}, options.map(([v, t]) => el('option', {value: v}, t))); s.value = value ?? ''; return s; }
function materialsStep() {
  const m = P.materials.find(x => x.name === chosenMaterial), part = onlyPart && chosen.size === 1 ? [...chosen][0] : null, own = part ? P.app.only_part[part] : null;
  const now = part ? own || {role: 'plain'} : m;
  const put = patch => { const v = {role: now.role, alpha: now.alpha, color: now.color, flat: now.flat, ...patch}; change(part ? {only_part: {[part]: v}} : {materials: {[m.name]: v}}); };
  const textured = part ? true : m && m.textured, anew = P.new_layouts.find(x => x.kept && (part ? x.part === part : m && !x.part && x.material === m.name));
  return [
    el('h1', {}, 'What everything is made of'),
    el('p', {}, 'The first guesses come from the names in the model. Click the car and correct what is wrong.'),
    legend(ROLES), todo('materials'),
    M ? null : el('label', {class: 'row'}, el('input', {type: 'checkbox', checked: onlyPart, onchange: e => { onlyPart = e.target.checked; chosen.clear(); chosenMaterial = null; render(); }}), 'Change one part only, not everything of the same material'),
    now && (part || m) ? el('div', {},
      el('h2', {}, part || m.name),
      part && !own ? soft('This part follows its material. Choose something here to give it its own.') : null,
      el('div', {class: 'fields'},
        el('label', {class: 'f full'}, 'It is', pick([...(part && !own ? [['', 'The same as its material']] : []), ...ROLES], part && !own ? '' : now.role, v => v && put({role: v}))),
        (!part || own) && now.role !== 'paint' && now.role !== 'livery' ? el('label', {class: 'f'}, 'Seen through', pick([['', now.role === 'glass' ? 'Automatic' : 'As in the model'], ['opaque', 'Not at all'], ['0.15', 'Almost clear'], ['0.3', 'Clear, a little tint'], ['0.55', 'Tinted'], ['0.8', 'Dark'], ...(textured ? [['texture', 'By its picture (soft)'], ['mask', 'By its picture (holes, grilles)']] : []),
          ...(typeof now.alpha === 'number' && ![0.15, 0.3, 0.55, 0.8].includes(now.alpha) ? [[String(now.alpha), Math.round(now.alpha * 100) + '% solid']] : [])], String(now.alpha ?? ''), v => put({alpha: v === '' ? null : isNaN(v) ? v : +v}))) : null,
        (!part || own) && now.role !== 'paint' && now.role !== 'livery' ? el('div', {}, el('label', {class: 'f'}, 'Colour'), el('div', {class: 'row', style: 'margin-top:3px'}, el('input', {type: 'color', 'aria-label': 'Colour', value: now.color || '#808080', onchange: e => put({color: e.target.value})}), now.color ? button('As in the model', () => put({color: null})) : el('span', {class: 'soft'}, 'As in the model'))) : null),
      !M && now.role === 'paint' && textured && (!part || own) ? el('label', {class: 'row'}, el('input', {type: 'checkbox', checked: !!now.flat, onchange: e => put({flat: e.target.checked})}), 'Leave out its picture, for clean paint') : null,
      anew ? el('div', {}, el('p', {class: 'warn'}, now.role === 'paint' ? 'This paint gets a new texture layout, because its picture is left out. Skins made for the original model, such as Assetto Corsa\'s, will not fit it.' : 'Its picture is left out, because it has a colour of its own. Skins will not show on it.'),
        P.app.made_here || part || P.app.materials[m.name] ? el('div', {class: 'row'}, button('Keep its picture', () => put({flat: null, color: null}))) : null) : null,
      now.role === 'paint' && textured && !now.flat && !anew ? soft('Its picture is tinted with the dealer colour, so the picture should be white or grey. If the car has its colours in the picture, choose Livery.') : null,
      part && own ? button('Follow its material again', () => change({only_part: {[part]: null}})) : null) : soft(onlyPart ? 'Click one part of the car.' : 'Nothing is chosen.'),
    el('h2', {}, `Materials (${P.materials.length})`),
    el('div', {class: 'list'}, P.materials.map(x => el('div', {class: 'item' + (x.name === chosenMaterial && !onlyPart ? ' on' : ''), onclick: e => { if (e.target.tagName === 'SELECT') return; onlyPart = false; chosen.clear(); chosenMaterial = x.name; render(); }},
      el('i', {class: 'dot', style: `background:${colourOf(ROLES, x.role)}`}), el('span', {class: 'name', title: x.name}, shorten(P.materials.map(m => m.name))(x.name)),
      pick(ROLES, x.role, v => { onlyPart = false; chosenMaterial = x.name; change({materials: {[x.name]: {role: v, alpha: x.alpha, color: x.color, flat: x.flat}}}); }, {'aria-label': 'What ' + x.name + ' is'}), eye(unitsWith(x.name), x.name)))),
    next(M ? 'lamps' : 'details')];
}

// ------------------------------------------------------------------ 3 details
function field(label, path, o = {}) {
  const v = at(P.doc, path), num = o.num, shown_ = v === undefined ? '' : num ? +(v * (o.times || 1)).toFixed(4) : v;
  const send = value => change({set: {[path]: value === '' ? null : num ? value / (o.times || 1) : value}}, false);
  const input = o.options ? pick([...(o.none === false ? [] : [['', o.none || 'Not filled in']]), ...o.options], shown_, send)
    : el('input', {value: shown_, type: num ? 'number' : 'text', step: 'any', min: num && !o.abs ? 0 : null, placeholder: o.hint || '', onchange: e => { if (o.abs && +e.target.value < 0) e.target.value = -e.target.value; if (num && e.target.value !== '' && !(+e.target.value >= 0)) return toast('That is not a number.'); send(num && e.target.value !== '' ? +e.target.value : e.target.value.trim()); }});
  return el('label', {class: 'f' + (o.full ? ' full' : '')}, label, input);
}
function detailsStep() {
  const mine = P.app.made_here, c = P.app.credits;
  const paints = Object.entries(P.doc.paints || {}).map(([name, color]) => ({name, color}));
  const sendPaints = () => change({paints});
  const donor = (game, name) => el('div', {class: 'full'}, field(`Donor car in ${name}`, `${game}.car.donor`, {hint: 'its label'}), el('div', {class: 'row'}, button(`Choose from the ${name} disc…`, () => donorDialog(game, name))));
  return [
    el('h1', {}, 'The real car'),
    el('p', {}, 'Look these up for the real car. What you leave empty comes from the donor car, and sizes from the model. The wheelbase is always needed.'),
    todo('details'),
    el('h2', {}, 'Name'),
    el('div', {class: 'fields'}, field('Mod name', 'project.title', {full: true}), field('Name in the game', 'car.name', {hint: 'Golf GTI'}), field('Maker', 'maker.name', {hint: 'Volkswagen'}),
      field('Year', 'car.year', {num: true}), field('Price in the game', 'car.price', {num: true, hint: 'as the donor'}),
      mine ? field('Maker\'s country', 'maker.country_name', {options: S.countries.map(x => [x, x])}) : null,
      mine ? el('label', {class: 'f'}, 'Kind of car', pick([['production', 'Road car'], ['race', 'Race car'], ['rally', 'Rally car']], P.app.kind, v => change({kind: v}))) : null,
      mine ? el('label', {class: 'f full'}, 'Dealer', pick([['auto', 'Automatic: add a dealer only if the game has none for this maker'], ['bring', 'Always add this maker\'s dealer'], ['no', 'Never add a dealer']], P.app.dealer, v => change({dealer: v}))) : null),
    el('h2', {}, 'Size and weight'),
    el('div', {class: 'fields'}, field('Wheelbase, mm (needed)', 'source.wheelbase_m', {num: true, times: 1000}), field('Weight, kg', 'body.weight_kg', {num: true}), field('Weight on the front, %', 'body.front_weight_pct', {num: true}),
      field('Length, mm', 'body.length_mm', {num: true}), field('Width, mm', 'body.width_mm', {num: true}), field('Height, mm', 'body.height_mm', {num: true}), field('Front track, mm', 'body.front_track_mm', {num: true}), field('Rear track, mm', 'body.rear_track_mm', {num: true})),
    el('h2', {}, 'Engine'), soft('Fill in all five peak figures and a torque curve is made from them. The end of the curve is an estimate.'),
    el('div', {class: 'fields'}, field('Power, PS', 'engine.power_ps', {num: true}), field('at rpm', 'engine.power_rpm', {num: true}), field('Torque, Nm', 'engine.torque_nm', {num: true}), field('at rpm', 'engine.torque_rpm', {num: true}),
      field('Highest rpm', 'engine.redline_rpm', {num: true}), field('Idle rpm', 'engine.idle_rpm', {num: true, hint: 'as the donor'}), field('Breathing', 'engine.shape', {options: [['na', 'No turbo'], ['turbo', 'Turbo'], ['supercharged', 'Supercharger']], none: 'Not filled in'}),
      field('Top speed, km/h', 'reference.top_speed_kmh', {num: true})),
    el('div', {class: 'row'}, button('Torque curve calculator…', () => curveDialog()), P.doc.engine && P.doc.engine.curve ? el('span', {class: 'good'}, 'Your own curve is used.') : null),
    engineTexts(),
    el('h2', {}, 'Gears and tyres'),
    el('div', {class: 'fields'}, field('Driven wheels', 'drivetrain.drive', {options: DRIVES}), field('Final drive', 'drivetrain.final_drive', {num: true}),
      field('Gear ratios, first to last', 'drivetrain.gears', {hint: '3.46 2.12 1.44 1.13 0.91', full: true}), field('Reverse gear ratio', 'drivetrain.reverse', {num: true, abs: true, hint: '3.17', full: true}), field('Front tyres', 'tires.front', {hint: '185/55R15'}), field('Rear tyres', 'tires.rear', {hint: '185/55R15'})),
    el('h2', {}, 'Donor cars'), soft('The donor lends its engine sound, suspension and everything left empty. The best matches for the figures above come first.'),
    el('div', {class: 'fields'}, donor('gt3r', 'GT3'), donor('gt4r', 'GT4')),
    el('h2', {}, 'Paint colours'),
    paints.map((p, i) => el('div', {class: 'row'}, el('input', {type: 'color', 'aria-label': 'Colour', value: p.color, onchange: e => { p.color = e.target.value; sendPaints(); }}), el('input', {class: 'wide', 'aria-label': 'Colour name', style: 'width:auto', value: p.name, onchange: e => { p.name = e.target.value; sendPaints(); }}), button('Remove', () => { paints.splice(i, 1); sendPaints(); }, '', {disabled: paints.length < 2}))),
    el('div', {class: 'row'}, button('Add a colour', () => { let n = paints.length + 1; while (paints.some(p => p.name === 'Colour ' + n)) n++; paints.push({name: 'Colour ' + n, color: '#ffffff'}); sendPaints(); })),
    c ? [el('h2', {}, 'Credits'), soft('These go into the mod. Check the model\'s page for its licence.'),
      el('div', {class: 'fields'}, [['Model made by', 'author'], ['Its licence', 'licence'], ['Its web page', 'url'], ['Converted by (you)', 'converter']].map(([t, k]) => el('label', {class: 'f' + (k === 'url' ? ' full' : '')}, t, el('input', {value: c[k] || '', onchange: e => change({credits: {[k]: e.target.value}}, false)}))),
        field('Mod version', 'credits.version'), field('Wheel maker', 'wheel.brand'))] : soft('The credits in this project\'s car.toml are kept as they are.'),
    next('tuning')].flat();
}
async function donorDialog(game, name, then) {
  await saving;
  let cars;
  try { cars = (await call('donors', {game})).cars; } catch (e) { return toast(e.message); }
  const body = el('tbody'), search = el('input', {placeholder: 'Search by name, maker or year', oninput: () => list()});
  const list = () => { const w = search.value.toLowerCase().split(/\s+/).filter(Boolean);
    body.replaceChildren(...cars.filter(c => w.every(x => `${c.maker} ${c.name} ${c.year} ${c.label} ${c.drive}`.toLowerCase().includes(x))).slice(0, 80).map(c => el('tr', {class: 'pick', tabIndex: 0, onclick: () => use(c), onkeydown: e => e.key === 'Enter' && use(c)},
      el('td', {}, `${c.maker} ${c.name.replace(new RegExp('^' + c.maker.replace(/[^\w ]/g, '\\$&') + ' ', 'i'), '')}`), el('td', {}, c.year || ''), el('td', {}, c.drive), el('td', {class: 'n'}, c.hp ? c.hp + ' PS' : ''), el('td', {class: 'n'}, c.kg ? c.kg + ' kg' : '')))); };
  const use = c => { $('dialog').close(); if (then) return then(c); change({set: {[`${game}.car.donor`]: c.label}}); };
  list();
  dialog(`Donor car from ${name}`, [search, el('div', {class: 'list', style: 'margin-top:10px;max-height:58vh'}, el('table', {}, body))]);
  search.focus();
}

// ------------------------------------------------------------------ 4 lamps
function convertBox(why) {
  return [el('p', {}, why), todo('parts'), !P.doc.source.wheelbase_m ? el('p', {class: 'bad'}, 'The wheelbase is not filled in (step 3).') : null,
    el('div', {class: 'row'}, button('Convert the body', () => run('convert'), 'main', {disabled: busy()})), soft('This takes a few minutes. Shading is baked into the paint.')];
}
function sizes() {
  const c = P.converted, b = P.doc.body, off = [];
  for (const [k, got, name] of [['length_mm', c.length_m, 'length'], ['width_mm', c.width_m, 'width'], ['height_mm', c.height_m, 'height']]) if (b[k] && Math.abs(got * 1000 - b[k]) / b[k] > 0.04) off.push(`${name} ${Math.round(got * 1000)} mm, not ${b[k]}`);
  return [el('p', {class: 'soft'}, `Converted: ${Math.round(c.length_m * 1000)} × ${Math.round(c.width_m * 1000)} × ${Math.round(c.height_m * 1000)} mm, ${c.tris.toLocaleString()} triangles.`),
    off.length ? el('p', {class: 'warn'}, `The size differs from the real car's: ${off.join('; ')}. Mirrors and aerials count here. If the length is off, check the wheelbase, or remove what does not belong to the body.`) : null,
    c.problems.length ? el('ul', {class: 'todo'}, c.problems.map(p => el('li', {class: 'warn'}, p))) : null];
}
function lampsStep() {
  const c = P.converted;
  if (!c) return [el('h1', {}, 'Lamps'), ...convertBox('The body has to be converted to its real size before lamps can be placed on it.')];
  const l = P.lamps[lampAt], save = list => change({lamps: list}), edit = patch => save(P.lamps.map((x, i) => i === lampAt ? {...x, ...patch} : x));
  const scale = l ? Array.isArray(l.scale) ? l.scale[0] : l.scale || 0.6 : 0;
  return [
    el('h1', {}, 'Lamps'),
    c.fresh ? null : [el('p', {class: 'warn'}, 'You changed the wheels or materials after this conversion.'), el('div', {class: 'row'}, button('Convert again', () => run('convert'), 'main'))],
    el('p', {}, M ? 'The lamps glow at night. Move them, change them, or add missing ones.' : 'The lamps glow at night. Those found on the model are placed already: check them, and add the missing ones.'),
    ...(M ? [] : sizes()), todo('lamps'),
    el('h2', {}, 'Add a lamp'),
    el('div', {class: 'row'}, LAMPS.filter(x => ['head', 'rear', 'drl'].includes(x[0])).map(([k, name]) => button(name, () => { lampTool = lampTool === k ? null : k; lampAt = pipeAt = -1; pipeTool = null; render(); }, lampTool === k ? 'on' : ''))),
    M ? null : el('div', {class: 'row'}, button('Find the lamps again', () => { if (!P.lamps.length || confirm('This replaces the lamps in the list. Go on?')) { lampAt = -1; run('lamps'); } }, 'quiet')),
    lampTool ? el('p', {class: 'good'}, lampTool === 'move' ? 'Click the lamp\'s new place on the car.' : 'Click it on the car. The other side is added by itself.') : null,
    el('h2', {}, `Lamps (${P.lamps.length})`),
    P.lamps.length ? el('div', {class: 'list'}, P.lamps.map((x, i) => el('button', {type: 'button', class: 'item' + (i === lampAt ? ' on' : ''), onclick: () => { lampAt = lampAt === i ? -1 : i; lampTool = pipeTool = null; pipeAt = -1; render(); }},
      el('i', {class: 'dot', style: `background:${colourOf(LAMPS, x.kind)}`}), el('span', {class: 'name'}, LAMPS.find(k => k[0] === x.kind)[1] + (x.ring ? ', ring' : x.strip ? ', strip' : '')), el('span', {class: 'soft'}, x.at ? (Math.abs(x.at[0][0]) < 0.001 || x.mirror === false ? 'one' : 'both sides') : 'written by hand')))) : null,
    l && l.at ? el('div', {}, el('h2', {}, 'Chosen lamp'), el('div', {class: 'fields'},
      el('label', {class: 'f'}, 'Kind', pick(LAMPS, l.kind, v => { const {color, power, brake, ...rest} = l; save(P.lamps.map((x, i) => i === lampAt ? {...rest, kind: v} : x)); })),
      el('label', {class: 'f'}, `Size: ${scale}`, el('input', {type: 'range', min: 0.1, max: 2, step: 0.05, value: scale, onchange: e => { const {brake, ...rest} = l, k = +e.target.value; save(P.lamps.map((x, i) => i === lampAt ? {...rest, scale: Array.isArray(l.scale) ? [k, +(l.scale[1] * k / l.scale[0]).toFixed(3)] : k} : x)); }}))),
      el('div', {class: 'row'}, button('Move', () => { lampTool = 'move'; render(); }), button('Face straight', () => edit({faces: l.at[0][2] >= 0 ? [0, 0, 1] : [0, 0, -1]})), button('Delete', () => { const i = lampAt; lampAt = -1; save(P.lamps.filter((_, k) => k !== i)); }))) : null,
    ...(M && M.game !== 'gt4r' ? [] : pipesPart()), ...(M ? [M.game === 'gt4r' ? smokePart() : null, next('liveries')] : [next('extras')])].flat(4);
}
const PIPE_WAYS = [['Straight back', [0, 0, -1]], ['Back and up', [0, 0.25, -0.97]], ['Out and back', [0.8, 0, -0.6]], ['Straight out', [1, 0, 0]]];
const pipeTwin = i => { const a = P.exhausts[i]; return a && Math.abs(a.at[0]) > 0.001 ? P.exhausts.findIndex((b, k) => k !== i && Math.abs(a.at[0] + b.at[0]) < 0.002 && Math.abs(a.at[1] - b.at[1]) < 0.002 && Math.abs(a.at[2] - b.at[2]) < 0.002) : -1; };
function pipesPart() {
  const head = [el('h2', {}, `Exhaust pipes (${(P.exhausts || []).length})`), soft('GT4 Revisited 0.3.0 or newer and R-Spec show flames here on hard upshifts. GT3 has no setting for it.')];
  if (!P.exhausts) return [...head, el('p', {class: 'warn'}, 'They are written by hand in car.toml in a way this app cannot show. They are kept as they are.')];
  const x = P.exhausts[pipeAt], twin = x ? pipeTwin(pipeAt) : -1, tool = k => () => { pipeTool = pipeTool === k ? null : k; if (k !== 'move') pipeAt = -1; lampTool = null; lampAt = -1; render(); };
  const aim = d => change({exhausts: P.exhausts.map((e, i) => i === pipeAt || i === twin ? {...e, dir: [d[0] * (Math.sign(e.at[0]) || 1), d[1], d[2]]} : e)});
  return [...head,
    el('div', {class: 'row'}, button('Add one pipe', tool('one'), pipeTool === 'one' ? 'on' : ''), button('Add a pair', tool('pair'), pipeTool === 'pair' ? 'on' : '')),
    pipeTool ? el('p', {class: 'good'}, pipeTool === 'pair' ? 'Click the end of one pipe. The one on the other side is added by itself.' : 'Click the end of the pipe on the car.') : null,
    P.exhausts.length ? el('div', {class: 'list'}, P.exhausts.map((e, i) => el('button', {type: 'button', class: 'item' + (i === pipeAt ? ' on' : ''), onclick: () => { pipeAt = pipeAt === i ? -1 : i; pipeTool = lampTool = null; lampAt = -1; render(); }},
      el('i', {class: 'dot', style: 'background:#35c8ff'}), el('span', {class: 'name'}, `Pipe ${i + 1}`), el('span', {class: 'soft'}, Math.abs(e.at[0]) < 0.001 ? 'middle' : e.at[0] > 0 ? 'left' : 'right')))) : null,
    x ? el('div', {}, el('h2', {}, twin >= 0 ? 'Chosen pipe and its pair' : 'Chosen pipe'), el('div', {class: 'row'}, PIPE_WAYS.map(([name, d]) => button(name, () => aim(d)))),
      el('div', {class: 'row'}, button('Move', tool('move')), button('Delete', () => { const gone = [pipeAt, twin]; pipeAt = -1; change({exhausts: P.exhausts.filter((_, i) => !gone.includes(i))}); }))) : null];
}
function placePipe(hit) {
  const hub = P.converted.hubs_gltf, rear = Math.min(hub.rl[2], hub.fl[2]), p = hit.at, mid = Math.abs(p[0]) < 0.02, side = Math.sign(p[0]) || 1;
  const at = [mid ? 0 : p[0], p[1], p[2]], dir = p[2] > rear - 0.2 && !mid ? [0.8 * side, 0, -0.6] : [0, 0, -1];   // ahead of the rear axle it is a side pipe
  const flip = e => ({at: [-e.at[0], e.at[1], e.at[2]], dir: [-e.dir[0], e.dir[1], e.dir[2]]}), list = P.exhausts.slice();
  if (pipeTool === 'move') { const twin = pipeTwin(pipeAt), e = {at, dir: list[pipeAt].dir}; if (Math.sign(at[0]) * Math.sign(list[pipeAt].at[0]) < 0) e.dir = flip(e).dir; list[pipeAt] = e; if (twin >= 0) list[twin] = flip(e); }
  else { if (list.length + (pipeTool === 'pair' && !mid ? 2 : 1) > 16) { pipeTool = null; render(); return; } list.push({at, dir}); pipeAt = list.length - 1; if (pipeTool === 'pair' && !mid) list.push(flip({at, dir})); }
  pipeTool = null; change({exhausts: list});
}
function placeLamp(hit) {
  const p = hit.at, side = Math.abs(p[0]) < 0.04 ? 0 : Math.sign(p[0]), kind = lampTool === 'move' ? P.lamps[lampAt].kind : lampTool, ahead = kind === 'head' || (kind === 'drl' && p[2] > 0) ? 1 : -1;
  const n = hit.normal, faces = n[2] * ahead > 0.3 ? [(side || 1) * n[0], n[1], n[2]].map(v => Math.round(v * 10) / 10 + 0) : [0, 0, ahead];
  const lamp = {at: [[side ? Math.abs(p[0]) : 0, p[1], p[2] + ahead * 0.005]], faces: side ? faces : [0, faces[1], faces[2]]};
  const list = P.lamps.slice();
  if (lampTool === 'move') { const {brake, ring, strip, across, ...rest} = list[lampAt]; list[lampAt] = {...rest, ...(ring ? {ring} : {}), ...lamp}; } else { list.push({kind, ...lamp}); lampAt = list.length - 1; }
  lampTool = null; change({lamps: list});
}

// ------------------------------------------------------------------ 5 sound and smoke
const AUDIO = ['.wav', '.flac', '.ogg', '.mp3'];
const EFFECTS = [['turbo', 'Turbo whistle', 'a loop'], ['blow_off', 'Blow-off valve', 'played once'], ['gear_whine', 'Gear whine', 'a loop'], ['backfire', 'Backfire', 'played once']];
const setSound = guard(async body => { await saving; P = await call('sounds', body); render(); });
let soundFrom = '';
function extrasStep() {
  const s = P.app.sounds || {}, made = P.sounds_made, base = f => f.split('/').pop();
  const add = kind => browse({types: AUDIO, start: soundFrom, title: 'Choose loops', done: f => { soundFrom = f; setSound({kind, add: [f]}); }, many: fs => { soundFrom = fs[0]; setSound({kind, add: fs}); }});
  const loops = (kind, name) => { const rows = s[kind] || [];
    return [el('h3', {}, `${name} (${rows.length} loops)`),
      rows.length ? el('div', {class: 'list'}, rows.map((r, i) => el('div', {class: 'item'}, el('span', {class: 'name', title: base(r.file)}, base(r.file)),
        el('input', {type: 'number', class: 'revs', 'aria-label': 'Revs of ' + base(r.file), min: 200, max: 32000, value: r.rpm || '', placeholder: 'rpm', onchange: e => setSound({kind, rows: rows.map((x, k) => k === i ? {...x, rpm: +e.target.value || null} : x)})}),
        button('Remove', () => setSound({kind, rows: rows.filter((_, k) => k !== i)}), 'quiet')))) : null,
      el('div', {class: 'row'}, button('Add loops…', () => add(kind)), rows.length ? button('Remove all', () => setSound({kind, rows: []}), 'quiet') : null),
      Array.isArray(made) && made.includes(kind) ? el('audio', {controls: true, preload: 'none', src: file('sound-' + kind)}) : null]; };
  return [el('h1', {}, 'Sound and smoke'), el('p', {}, 'Both are optional. Without sounds of your own the car has its donor\'s.'), todo('extras'),
    el('h2', {}, 'Engine sound of another car'), soft('Any car on your discs can lend its engine sound. Listen to it first.', s.engine || s.exhaust ? ' Your own loops below are used instead, as long as they are there.' : ''),
    [['gt3r', 'GT3'], ['gt4r', 'GT4']].map(([g, name]) => { const x = P.app.sound_like[g]; return [el('div', {class: 'row'}, el('span', {class: 'wide'}, `${name}: ${x ? x.name : 'as the donor car'}`), button(x ? 'Change…' : 'Choose…', () => soundDialog(g, name)), x ? button('As the donor', guard(async () => { await saving; P = await call('sound_like', {game: g}); render(); }), 'quiet') : null), x && x.warn ? el('p', {class: 'warn'}, x.warn) : null]; }),
    el('h2', {}, 'Your own engine sound'), soft('Short recordings, each held at steady revs. The game blends them as the revs rise. Put the revs at the end of the file\'s name (exhaust_03000.wav), or type them in. Five or more loops from idle to the highest revs sound best. Both games play these.'),
    loops('engine', 'Engine'), loops('exhaust', 'Exhaust'),
    s.engine || s.exhaust ? [el('label', {class: 'f'}, `Blend each loop's end into its start: ${s.fade ?? 40} ms (0 for loops that already repeat cleanly)`, el('input', {type: 'range', min: 0, max: 200, step: 5, value: s.fade ?? 40, onchange: e => setSound({fade: +e.target.value})})),
      el('div', {class: 'row'}, button(made ? 'Made. Listen above' : 'Make them and listen', () => run('sounds'), made ? '' : 'main', {disabled: busy() || made !== false}))] : null,
    el('h2', {}, 'Other sounds'), soft('Only GT4 R-Spec 1.2.0 or newer plays these. The whistle and the valve need a donor with a turbo. At most 20 seconds each.'),
    el('div', {class: 'list'}, EFFECTS.map(([k, name, how]) => el('div', {class: 'item'}, el('span', {class: 'name'}, name, s[k] ? ': ' + base(s[k]) : ''), s[k] ? null : el('span', {class: 'soft'}, how),
      s[k] ? button('Remove', () => setSound({kind: k}), 'quiet') : button('Choose…', () => browse({types: AUDIO, start: soundFrom, title: name, done: f => { soundFrom = f; setSound({kind: k, file: f}); }}))))),
    soft('Only use recordings you may share.'),
    smokePart(), next('looks')].flat(4);
}
function smokePart() {
  const smoke = (P.doc.gt4r || {}).exhaust_smoke;
  const haze = {color: 'black', amount: 1, idle: 0.08, size: 1, rpm: '', ...smoke}, puff = patch => change({smoke: {...haze, ...patch}});
  const slide = (label, k, min, max, step) => el('label', {class: 'f'}, `${label}: ${haze[k]}`, el('input', {type: 'range', min, max, step, value: haze[k], onchange: e => puff({[k]: +e.target.value})}));
  const named = {black: '#000000', gray: '#808080', white: '#ffffff'};
  return [el('h2', {}, 'Exhaust smoke'), soft('GT4 R-Spec only, in versions that know it. It comes out of the exhaust pipes you placed. It is only for show and does not change how the car drives.'),
    el('label', {class: 'tick'}, el('input', {type: 'checkbox', checked: !!smoke, onchange: e => change({smoke: e.target.checked ? haze : null})}), ' This car smokes'),
    smoke ? [el('div', {class: 'fields'}, el('label', {class: 'f'}, 'Colour', pick([['black', 'Black, like a diesel'], ['gray', 'Grey'], ['white', 'White'], ['own', 'Another colour']], named[haze.color] ? haze.color : 'own', v => puff({color: v === 'own' ? '#6b7f9e' : v}))),
        named[haze.color] ? null : el('label', {class: 'f'}, 'Its colour', el('input', {type: 'color', value: haze.color, onchange: e => puff({color: e.target.value})})),
        slide('How thick', 'amount', 0, 4, 0.1), slide('Off the throttle', 'idle', 0, 1, 0.02), slide('Size of the puffs', 'size', 0.25, 3, 0.05)),
      el('label', {class: 'f'}, 'Percent of smoke at which revs, if you want your own rule', el('input', {value: haze.rpm, placeholder: '1400:0 1500:25 3000:80 3400:100', onchange: e => puff({rpm: e.target.value})}))] : null].flat(4);
}
async function soundDialog(game, name) {
  await saving;
  let cars;
  try { cars = (await call('donors', {game})).cars; } catch (e) { return toast(e.message); }
  const body = el('tbody'), search = el('input', {placeholder: 'Search by name, maker or year', oninput: () => list()}), player = el('audio', {controls: true}), playing = soft('Press Listen beside a car.');
  const list = () => { const w = search.value.toLowerCase().split(/\s+/).filter(Boolean);
    body.replaceChildren(...cars.filter(c => w.every(x => `${c.maker} ${c.name} ${c.year} ${c.label}`.toLowerCase().includes(x))).slice(0, 80).map(c => el('tr', {}, el('td', {}, c.name), el('td', {}, c.year || ''), el('td', {class: 'n'}, c.hp ? c.hp + ' PS' : ''),
      el('td', {}, button('Listen', guard(async () => { await call('sound_like', {game, label: c.label}); player.src = file('listen'); playing.textContent = c.name; player.play(); }))),
      el('td', {}, button('Use', guard(async () => { got(await call('sound_like', {game, label: c.label, name: c.name, use: true})); $('dialog').close(); render(); })))))); };
  list();
  dialog(`Engine sound from ${name}`, [search, el('div', {class: 'list', style: 'margin-top:10px;max-height:46vh'}, el('table', {}, body)), playing, player]);
  $('dialog').addEventListener('close', () => player.pause(), {once: true});
  search.focus();
}

// ------------------------------------------------------------------ 6 liveries and body kits
const setLooks = guard(async (body, redraw = true) => { await saving; P = await call('looks', body); if (redraw) render(); });
const PICTURES = ['.png', '.dds', '.jpg', '.jpeg', '.tga', '.webp', '.bmp'];
let pictureFrom = '', allTextures = false;
/* Every texture with the picture that covers it. used(t): [texture, file] or nothing. src(t, used): the picture to show. */
const textureGrid = (list, used, set, src, more = () => null) => el('div', {class: 'textures'}, list.map(t => { const u = used(t); return el('div', {}, el('img', {src: file(src(t, u)), alt: t.name, loading: 'lazy'}), el('span', {class: 'name', title: t.name}, t.name), u ? el('span', {class: 'good name', title: u[1]}, u[1].split('/').pop()) : null, more(t),
  el('div', {class: 'row'}, button(u ? 'Change…' : 'Painted picture…', () => browse({types: PICTURES, start: pictureFrom, title: 'Choose the painted picture', done: f => { pictureFrom = f; set({pictures: {[t.file]: f}}); }})), u ? button('Remove', () => set({pictures: {[t.file]: null}}), 'quiet') : null)); }));
function looksStep() {
  const rows = P.app.liveries, T = P.textures, paints = Object.keys(P.doc.paints || {}).map((n, i) => [i, n]), title = el('input', {placeholder: 'Works 75', maxlength: 40}), kit = el('input', {placeholder: 'Kit B', maxlength: 24});
  const tail = n => n.replace(/^(body|part)-/, '').replace(/-[0-9a-f]{16}\.png$/, ''), same = (a, b) => a === b || tail(a) === tail(b);
  const livery = x => { const set = more => setLooks({livery: x.key, ...more}), used = t => Object.entries(x.pictures).find(([k]) => same(k, t.file));
    const shown = T.filter(t => t.paint || allTextures || used(t));
    return el('div', {class: 'box'}, el('div', {class: 'fields'}, el('label', {class: 'f'}, 'Name in the dealer', el('input', {value: x.name, maxlength: 40, onchange: e => set({name: e.target.value})})), el('label', {class: 'f'}, 'Made by', el('input', {value: x.author || '', onchange: e => set({author: e.target.value})})),
        el('label', {class: 'f'}, 'Paint under it', pick(paints, x.paint || 0, v => set({paint: +v}))), el('label', {class: 'f'}, 'Colours of its button', el('input', {value: x.chip || '', placeholder: 'found by the game', onchange: e => set({chip: e.target.value})}))),
      T.length ? textureGrid(shown, used, set, t => 'texture/' + encodeURIComponent(t.file)) : null,
      el('div', {class: 'row'}, button('Remove this livery', () => set({remove: true}), 'quiet'))); };
  return [el('h1', {}, 'Liveries and body kits'), el('p', {}, 'Both are optional. GT4 R-Spec shows them in the dealer as one car: liveries beside the paints, and a choice of body kits.'), todo('looks'),
    el('h2', {}, 'Liveries'), button('Open Livery Creator', () => toggleLivery(true)), soft('A livery is painted on the pictures of the car\'s textures. GT3 Revisited and GT4 Revisited know liveries too, but do not sell them in their dealers.'),
    el('div', {class: 'row'}, button(T.length ? 'Read the textures again' : 'Get the textures', () => run('textures'), T.length || !P.zips.length ? '' : 'main', {disabled: busy() || !P.zips.length}), T.length ? button('Open their folder', guard(() => show({what: 'textures'}))) : null),
    !P.zips.length ? soft('Make the mods once first (Finish), then come back here.') : T.length ? soft('Copy a picture out of the folder, paint on the copy in any paint program, and choose it below. The "guides" folder shows which part of the car lies where. Keep the shape of the picture. It may be two or four times as large. Assetto Corsa skins (.dds) can be chosen as they are: go by the picture, not the file name.') : null,
    layoutNote(),
    rows.map(livery),
    T.length ? [el('label', {class: 'tick'}, el('input', {type: 'checkbox', checked: allTextures, onchange: e => { allTextures = e.target.checked; render(); }}), ' Show all textures, not only those with paint'),
      el('div', {class: 'row'}, el('div', {class: 'wide'}, title), button('Add a livery', () => setLooks({add: title.value})))] : null,
    el('h2', {}, 'Body kits'),
    P.app.kit_of ? [el('p', {}, `This car is a body kit of ${P.app.kit_of.title}.`), el('div', {class: 'row'}, button('Open the main car', () => openCar(P.app.kit_of.dir), '', {disabled: busy()}))] : [
      soft('The same car with other body parts, wheels or figures. Each kit is a car project of its own, and goes into this car\'s mod. In GT3 Revisited and GT4 Revisited every kit is a car of its own in the dealer.'),
      P.kits.length ? [el('div', {class: 'list'}, P.kits.map((k, i) => el('div', {class: 'item kit'}, el('input', {value: k.name, maxlength: 24, 'aria-label': 'Name of the kit', onchange: e => setLooks({kits: P.app.kits.map((x, n) => n === i ? {...x, name: e.target.value} : x)})}), el('span', {class: k.state === 'ready' ? 'good' : 'soft'}, k.state), button('Open', () => openCar(k.dir), '', {disabled: busy()}), button('Take out', () => setLooks({kits: P.app.kits.filter((_, n) => n !== i)}), 'quiet')))),
        el('label', {class: 'f'}, 'What the car without a kit is called', el('input', {value: P.app.stock_name || '', maxlength: 24, placeholder: 'Stock', onchange: e => setLooks({stock_name: e.target.value})}))] : null,
      el('div', {class: 'row'}, el('div', {class: 'wide'}, kit), button('Start a new kit', () => setLooks({start_kit: kit.value}))),
      soft('A new kit starts as a copy of this car. Open it, mark the parts it does not have as Remove, or change its wheels and figures. "Make the mods" here also makes the kits that need it.'),
      el('div', {class: 'row'}, button('Add a finished car as a kit…', () => browse({types: 'dir', start: P.dir + '/..', title: 'Choose the car project', done: d => setLooks({kits: [...P.app.kits, {dir: d, name: ''}]})})))],
    next('finish')].flat(4);
}

/* Said where liveries are made: which paint has a texture layout of the app's own. */
function layoutNote() {
  const names = x => [...new Set(x.map(a => a.part || a.material))], list = n => n.slice(0, 4).join(', ') + (n.length > 4 ? ` and ${n.length - 4} more` : '');
  const lost = names(P.new_layouts.filter(x => x.kept)), none = names(P.new_layouts.filter(x => !x.kept));
  return [lost.length ? [el('p', {class: 'warn'}, `Skins made for the original model will not fit on ${list(lost)}: its picture is left out in Materials. To use such skins, keep the picture there, make the mods again, and then read the textures again.`), el('div', {class: 'row'}, button('Go to Materials', () => { const x = P.new_layouts.find(a => a.kept); onlyPart = !!x.part; chosen.clear(); if (x.part) chosen.add(x.part); chosenMaterial = x.part ? null : x.material; go('materials'); }))] : null,
    none.length ? soft(`${list(none)} has no picture in the model, so the app made a texture layout for it. Paint on the pictures from the folder: skins made for the original model will not fit there.`) : null];
}

// ------------------------------------------------------------------ a finished mod
const setMod = guard(async body => { await saving; try { got(await call('mod_change', body)); } finally { render(); } });
function modHead() {
  const off = {disabled: busy()};
  return [el('h1', {}, M.cars.length > 1 ? 'Car to change' : P.doc.project.title),
    M.cars.length > 1 ? el('div', {style: 'margin-bottom:14px'}, pick(M.cars.map(c => [c.label, c.name]), M.current, v => { chosen.clear(); chosenMaterial = null; hidden.clear(); lampAt = pipeAt = -1; setMod({show: v}); }, {'aria-label': 'Car to change', ...off})) : null,
    P.trouble ? el('p', {class: 'bad'}, P.trouble) : null];
}
const gearHelp = 'Look these up for the real car. What you leave empty comes from the donor car.';
function modDetails() {
  const four = M.game === 'gt4r', game = four ? 'GT4' : 'GT3', own = !!M.cars.find(c => c.label === M.current && !c.problem), paints = Object.entries(P.doc.paints || {}).map(([name, color]) => ({name, color}));
  const sendPaints = () => change({paints}), pt = P.doc.powertrain, curve = P.doc.engine.curve, yes = [['yes', 'Yes'], ['no', 'No']];
  const image = (k, name) => el('div', {}, P.pictures[k] ? el('img', {src: file(k), alt: name}) : soft('None of its own'), el('span', {class: 'name'}, name), el('div', {class: 'row'}, button('Change…', () => browse({types: PICTURES, start: pictureFrom, title: name, done: f => { pictureFrom = f; change({picture: {kind: k, file: f}}); }}))));
  return [
    el('label', {class: 'f'}, 'This mod is for', pick([['gt4r', 'GT4 (R-Spec, GT4 Revisited)'], ['gt3r', 'GT3 Revisited']], M.game, v => setMod({game: v}))),
    soft(gearHelp + ' Everything that is not shown here stays in the mod as it is.'),
    el('h2', {}, 'Name'),
    el('div', {class: 'fields'}, field('Name in the game', 'car.name', {full: true}), field('Maker', 'car.maker', {hint: 'as the donor'}), field('Year', 'car.year', {num: true}), field('Price', 'car.price', {num: true, hint: 'as the donor'}),
      field('Kind of car', 'car.category', {options: four ? [['normal', 'Road car'], ['racing', 'Race car'], ['tuning', 'Tuned car'], ['concept', 'Concept car'], ...(['production', 'race', 'rally'].includes(P.doc.car.category) ? [[P.doc.car.category, P.doc.car.category]] : [])] : [['production', 'Road car'], ['race', 'Race car'], ['rally', 'Rally car'], ...(['normal', 'racing', 'tuning', 'concept'].includes(P.doc.car.category) ? [[P.doc.car.category, P.doc.car.category]] : [])], none: 'As the donor'})),
    el('h2', {}, 'Dealer'),
    el('div', {class: 'fields'}, field('For sale', 'dealer.for_sale', {options: yes, none: 'Yes, as usual'}), four ? field('Listed with the', 'dealer.list', {options: [['new', 'New cars'], ['legendary', 'Legendary (classic) cars'], ['both', 'Both']], none: 'New cars, as usual'}) : null, four ? field('Text on its page', 'dealer.description', {full: true}) : null),
    el('div', {class: 'textures'}, image('picture', 'Dealer picture'), image('thumb', 'Small picture'), image('logo', 'Name as a picture')),
    el('h2', {}, 'Size and weight'),
    el('div', {class: 'fields'}, [['Weight, kg', 'weight_kg'], ['Weight on the front, %', 'front_weight_pct'], ['Wheelbase, mm', 'wheelbase_mm'], ['Length, mm', 'length_mm'], ['Width, mm', 'width_mm'], ['Height, mm', 'height_mm'], ['Front track, mm', 'front_track_mm'], ['Rear track, mm', 'rear_track_mm'], ['Ride height, mm', 'ride_height_mm'], ['Drag (cd)', 'cd'], ['Frontal area, m²', 'frontal_area_m2']].map(([t, k]) => field(t, 'body.' + k, {num: true, hint: 'as the donor'}))),
    el('h2', {}, 'Engine'),
    curve ? [el('p', {class: 'good'}, 'This car has its own torque curve. It decides the power.'), el('div', {class: 'row'}, button('Change the curve…', () => curveDialog()), button('Use peak figures instead', () => change({set: {'engine.curve': null}}), 'quiet'))]
      : [soft('The donor\'s curve is scaled to the peak you give. Power goes before torque. For full control, make a curve.'), el('div', {class: 'fields'}, field('Power, PS', 'powertrain.power_ps', {num: true}), field('Torque, Nm', 'powertrain.torque_nm', {num: true})), el('div', {class: 'row'}, button('Make a torque curve…', () => curveDialog()))],
    el('div', {class: 'fields'}, field('Highest rpm', 'powertrain.max_rpm', {num: true, hint: 'as the donor'}), field('Idle rpm', 'powertrain.idle_rpm', {num: true, hint: 'as the donor'}), field('Output factor, %', 'powertrain.output_pct', {num: true, hint: 'as the donor'})),
    engineTexts(),
    el('div', {class: 'row'}, el('span', {class: 'wide'}, `Engine sound: ${pt.sound_id ? 'number ' + pt.sound_id : 'as the donor car'}`), button('Choose from the disc…', () => soundDialog(M.game, game)), pt.sound_id ? button('As the donor', () => change({set: {'powertrain.sound_id': null}}), 'quiet') : null),
    el('h2', {}, 'Gears and tyres'),
    el('div', {class: 'fields'}, field('Driven wheels', 'drivetrain.drive', {options: DRIVES, none: 'As the donor'}), P.doc.drivetrain.drive === 'AWD' ? field('Torque to the front, %', 'drivetrain.front_torque_pct', {num: true}) : null, field('Gear ratios, first to last', 'drivetrain.gears', {hint: '3.46 2.12 1.44 1.13 0.91', full: true}), field('Final drive', 'drivetrain.final_drive', {num: true}), field('Reverse gear ratio', 'drivetrain.reverse', {num: true, abs: true}),
      field('Front tyre size', 'tires.front', {hint: '225/40R18'}), field('Rear tyre size', 'tires.rear', {hint: '225/40R18'}), field('Grip of its tyres, %', 'tires.grip_pct', {num: true, hint: '100'}), field('Rim', 'model.wheel', {hint: 'as the donor'})),
    el('h2', {}, 'Donor car'), soft('It lends everything that is left empty: suspension, sound, and the parts the shop sells.'),
    el('div', {class: 'fields'}, field('Donor car', 'car.donor', {full: true})), el('div', {class: 'row'}, button(`Choose from the ${game} disc…`, () => donorDialog(M.game, game))),
    own ? [el('h2', {}, 'Paint colours'), soft('New colours go last: a car in a saved game keeps the place of its colour in this list.'),
      paints.map((p, i) => el('div', {class: 'row'}, el('input', {type: 'color', 'aria-label': 'Colour', value: p.color, onchange: e => { p.color = e.target.value; sendPaints(); }}), el('input', {class: 'wide', 'aria-label': 'Colour name', style: 'width:auto', value: p.name, onchange: e => { p.name = e.target.value; sendPaints(); }}), button('Remove', () => { paints.splice(i, 1); sendPaints(); }, '', {disabled: paints.length < 2}))),
      el('div', {class: 'row'}, button('Add a colour', () => { let n = paints.length + 1; while (paints.some(p => p.name === 'Colour ' + n)) n++; paints.push({name: 'Colour ' + n, color: '#ffffff'}); sendPaints(); }))] : soft('This car borrows the body of a car on the disc, and with it that car\'s paints and materials.'),
    next('tuning')].flat(4);
}
function modMaterials() {
  if (!P.converted) return [el('p', {}, P.trouble || 'This car borrows the body of a car on the disc, so it has no materials of its own.'), next('lamps')];
  return [P.unread ? el('div', {class: 'box'}, el('h2', {}, 'Textures the games cannot show'), el('p', {class: 'warn'}, `${P.unread} ${P.unread > 1 ? 'pictures are JPEGs or lie' : 'picture is a JPEG or lies'} outside the model, so the games show white there.`), el('div', {class: 'row'}, button('Convert them to PNG', () => run('mod_png'), 'main', {disabled: busy()})), soft('This is done for every car in the mod.')) : null, ...materialsStep()];
}
const modLamps = () => P.converted ? lampsStep() : [el('p', {}, P.trouble || 'This car borrows the body of a car on the disc, and with it its lamps.'), M.game === 'gt4r' ? smokePart() : null, next('liveries')].flat(4);
function modPage() {
  const car = M.cars.find(c => c.label === M.current), T = car.textures, off = {disabled: busy()};
  const title = el('input', {placeholder: 'Works 75', maxLength: 40, 'aria-label': 'Name of the new livery'}), mine = M.liveries.filter(x => x.car === car.label);
  const livery = x => { const set = more => setMod({livery: x.key, ...more}), used = t => Object.entries(x.pictures).find(([k]) => k === t.file);
    return el('div', {class: 'box'},
      el('div', {class: 'fields'}, el('label', {class: 'f'}, 'Name in the dealer', el('input', {value: x.name, maxLength: 40, onchange: e => set({name: e.target.value})})), el('label', {class: 'f'}, 'Made by', el('input', {value: x.author, onchange: e => set({author: e.target.value})})),
        M.game === 'gt4r' ? el('label', {class: 'f full'}, 'Colours of its button', el('input', {value: x.chip, placeholder: 'found by the game, or such as #1E3A8A, #FFFFFF', onchange: e => set({chip: e.target.value})})) : null),
      x.note ? el('p', {class: 'warn'}, x.note) : null,
      textureGrid(T.filter(t => t.paint || allTextures || used(t)), used, set, (t, u) => u && !/\.tga$/i.test(u[1]) ? `mod-livery/${x.key}/${encodeURIComponent(t.file)}` : `mod-texture/${car.label}/${encodeURIComponent(t.file)}`,
        t => x.doubt.includes(t.file) ? el('span', {class: 'warn name'}, 'May not fit: check it') : null),
      el('div', {class: 'row'}, button('Remove this livery', () => set({remove: true}), 'quiet'))); };
  return [el('p', {}, 'Liveries go into this mod as paint jobs of one car. GT4 R-Spec 1.2.0 or newer lists them after the car\'s paints when it is bought new.'),
    !M.read || M.stale ? [el('p', {class: M.stale ? 'warn' : 'soft'}, M.stale ? 'You changed paint or materials. Read the textures again before you go on with liveries.' : 'The textures have not been read yet.'), el('div', {class: 'row'}, button(M.read ? 'Read the textures again' : 'Read the textures', () => run('mod_read'), 'main', off))] : null,
    !M.read ? null : car.problem ? el('p', {class: 'bad'}, car.problem) : [
      car.note ? el('p', {class: 'warn'}, car.note) : null,
      car.own.length ? soft('Already in the mod, and kept: ' + car.own.join(', ') + '.') : null,
      el('h2', {}, 'Take liveries from other cars'),
      soft('For the same car made again and again as separate cars, one for each livery. The app takes their pictures and lays them on this car.'),
      el('div', {class: 'row'}, M.cars.length > 1 ? button('From this mod…', () => takeDialog(car), '', off) : null, button('From another mod (.zip)…', () => browse({types: ['.zip'], start: pictureFrom, title: 'Choose the mod with the livery', done: f => { pictureFrom = f; takeDialog(car, f); }}), '', off),
        button('From a mod\'s folder…', () => browse({types: 'dir', start: pictureFrom, title: 'Choose the mod\'s folder', done: f => { pictureFrom = f; takeDialog(car, f); }}), 'quiet', off)),
      el('h2', {}, 'Or paint one yourself'), button('Open Livery Creator', () => toggleLivery(true)), soft('Copy a picture out of the folder, paint on the copy, and choose it below. It may be two or four times as large. Skins in .dds files can be chosen as they are.'),
      el('div', {class: 'row'}, el('div', {class: 'wide'}, title), button('Add a livery', () => setMod({car: car.label, add: title.value})), button('Open the pictures\' folder', guard(() => show({what: 'textures', car: car.label})), 'quiet')),
      el('h2', {}, `Liveries (${mine.length})`), mine.map(livery),
      mine.length ? el('label', {class: 'tick'}, el('input', {type: 'checkbox', checked: allTextures, onchange: e => { allTextures = e.target.checked; render(); }}), ' Show all textures, not only those of the body') : soft('None yet.')],
    next('modfinish')].flat(4);
}
function modFinish() {
  const stay = c => !M.left_out.includes(c.label), about = (label, k, full) => el('label', {class: 'f' + (full ? ' full' : '')}, label, el('input', {value: M.mod[k] || '', maxLength: 200, onchange: e => change({set: {['mod.' + k]: e.target.value}}, false)}));
  const ini = `/${M.current}.ini`, mine = M.changed.length;
  return [
    el('h2', {}, 'About the mod'), el('div', {class: 'fields'}, about('Name', 'name'), about('Version', 'version'), about('Made by', 'author', true), about('Description', 'description', true)),
    M.cars.length > 1 ? el('details', {open: M.left_out.length > 0}, el('summary', {}, 'Cars in the new mod'), soft('A car that is a livery now can be left out. Anyone who has it in a saved game loses it there until the old mod is back.'),
      M.cars.map(c => el('label', {class: 'tick'}, el('input', {type: 'checkbox', checked: stay(c), onchange: e => setMod({left_out: e.target.checked ? M.left_out.filter(l => l !== c.label) : [...M.left_out, c.label]})}), ' ' + c.name))) : null,
    el('h2', {}, 'Your changes'), mine ? el('ul', {}, M.changed.map(f => el('li', {}, f))) : soft('No file of the mod is changed yet.'),
    mine ? el('div', {class: 'row'}, button(`Bring ${P.doc.project.title} back to how it came`, () => { if (confirm('All changes to this car are lost, but its liveries stay. Go on?')) change({undo: true}); }, 'quiet', {disabled: busy()})) : null,
    el('h2', {}, 'Make the mod'), M.todo.length ? el('ul', {class: 'todo'}, M.todo.map(t => el('li', {class: 'bad'}, t))) : null,
    el('div', {class: 'row'}, button(M.zip ? 'Make it again' : 'Make the mod', () => run('mod_build'), 'main', {disabled: busy() || M.todo.length > 0})),
    M.zip ? [el('div', {class: 'list'}, el('div', {class: 'item'}, el('span', {class: 'name'}, M.zip.name), el('span', {class: 'soft'}, mb(M.zip.size)))), M.zip.fresh ? null : el('p', {class: 'warn'}, 'You changed something after this was made. Make it again.'),
      el('div', {class: 'row'}, button('Open its folder', guard(() => show({what: 'dist'})))), soft('It has the name of the mod you imported and takes its place when you install it. The file you imported is not changed. Look at the car in the game before you share it.')] : null,
    soft('Only share it if the car\'s maker allows it.')].flat(4);
}

// ------------------------------------------------------------------ engine, parts and suspension, for cars and finished mods
const DRIVES = [['FF', 'Front (FF)'], ['FR', 'Rear, engine in front (FR)'], ['MR', 'Rear, engine in the middle (MR)'], ['RR', 'Rear, engine behind (RR)'], ['AWD', 'All four (AWD)']];
const LAYOUTS = ['1 cylinder', 'I2', 'I3', 'I4', 'I5', 'I6', 'I8', 'V2', 'V4', 'V6', 'V8', 'V10', 'V12', 'V16', 'VR6', 'W8', 'W12', 'W16', 'Flat-2', 'Flat-4', 'Flat-6', 'Flat-8', 'Flat-12', '1 rotor', '2 rotor', '3 rotor', '4 rotor'];
const VALVES = ['OHV', 'SOHC', 'DOHC'];
function engineTexts() {
  const pt = P.doc.powertrain || {}, now = String(pt.layout || ''), m = now.match(/^(.*?)(?:[ :]+(OHV|SOHC|DOHC))?$/i), type = m[1], valve = (m[2] || '').toUpperCase(), rotary = t => /rotor/i.test(t), known = LAYOUTS.find(x => x.toLowerCase() === type.toLowerCase());
  const set = (k, v) => change({set: {['powertrain.' + k]: v || null}}), put = (t, v) => set('layout', t ? t + (v && !rotary(t) ? ' ' + v : '') : '');
  const cc = String(pt.displacement || '').match(/^(\d+) ?cc$/i), air = String(pt.aspiration || ''), airs = ['NA', 'Turbo', 'Twin turbo', 'Supercharger', 'Turbo + supercharger'];
  const other = (label, k, v, hint) => el('label', {class: 'f'}, label, el('input', {value: v, maxLength: 40, placeholder: hint, onchange: e => set(k, e.target.value.trim())}));
  return [el('h3', {}, 'Engine type'),
    el('div', {class: 'fields'},
      el('label', {class: 'f'}, 'Layout', pick([['', 'As the donor'], ...LAYOUTS.map(x => [x, x]), ...(type && !known ? [[type, type]] : [])], known || type, v => put(v, valve || (rotary(v) ? '' : 'DOHC')))),
      type && !rotary(type) ? el('label', {class: 'f'}, 'Valves', pick([['', 'Not shown'], ...VALVES.map(x => [x, x])], valve, v => put(known || type, v))) : null,
      el('label', {class: 'f'}, 'Breathing, as shown', pick([['', 'As the donor'], ...airs.map(x => [x, x]), ...(air && !airs.includes(air) ? [[air, air]] : [])], air, v => set('aspiration', v))),
      cc || !pt.displacement ? el('label', {class: 'f'}, 'Displacement, cc', el('input', {type: 'text', value: cc ? cc[1] : '', placeholder: rotary(type) ? '654x2cc' : '2998', maxLength: 40, onchange: e => { const v = e.target.value.trim(); set('displacement', /^\d+$/.test(v) ? v + 'cc' : v); }})) : other('Displacement', 'displacement', String(pt.displacement), '2998cc'),
      other('Or write the layout yourself', 'layout', now, 'as the donor')),
    soft('These are the words the menus show. How the engine pulls comes from the power, torque and rpm figures, how it sounds from the engine sound. A real turbo or supercharger is fitted in Parts, suspension.')];
}
let partsOpen = new Set(), suspAll = null;
const setTuning = body => change({tuning: body});
function tuningStep() {
  if (M && M.game !== 'gt4r') return [el('p', {}, 'GT3 Revisited has no settings for parts and suspension: the car has those of its donor. Choose another donor in Details.'), next('materials')];
  const t = P.tuning, q = t.parts, L = t.list, all = L.flatMap(g => g.items), send = more => setTuning({parts: {...q, ...more}});
  const stockOf = g => q.stock.find(n => n.startsWith(g.key + '_')) || '', putStock = (g, v) => send({stock: [...q.stock.filter(n => !n.startsWith(g.key + '_')), ...(v ? [v] : [])]});
  const flip = (list, k, on) => on ? [...new Set([...list, k])] : list.filter(x => x !== k), air = ['nat', 'tbk', 'spc'], ticks = q.shop !== 'donor';
  const row = g => el('div', {class: 'partrow'},
    el('label', {class: 'f'}, g.name + ', when new', pick([['', 'As the donor'], ...(g.key === 'tir' ? [] : [[g.key + '_stock', 'Standard, or none']]), ...g.items.map(i => [i.key, i.name])], stockOf(g), v => putStock(g, v))),
    ticks ? el('div', {class: 'sold'}, g.items.map(i => el('div', {class: 'row'}, el('label', {class: 'tick wide'}, el('input', {type: 'checkbox', checked: q.sold.includes(i.key), onchange: e => send({sold: flip(q.sold, i.key, e.target.checked)})}), ' ' + i.name),
      i.key === 'rig_on' ? null : el('input', {type: 'number', class: 'revs', min: 0, placeholder: 'price', 'aria-label': 'Price of ' + g.name + ' ' + i.name, value: q.prices[i.key] ?? '', onchange: e => send({prices: {...q.prices, [i.key]: e.target.value}})})))) : null);
  const groups = [['How it breathes', air.concat('icl', 'nos')], ['Engine', ['ptp', 'egb', 'dsp', 'cpu', 'muf']], ['Gearbox and drive', ['tms', 'clt', 'fly', 'prp', 'lsd', 'vcd']], ['Suspension and brakes', ['sus', 'bkt', 'bbl']], ['Tyres', ['tir']], ['Body and aids', ['wtr', 'rig', 'sms', 'tcs']]];
  return [el('h1', {}, 'Parts and suspension'), el('p', {}, 'Optional, and only for GT4 R-Spec. Parts need version 1.2.0 or newer. What you leave alone is as on the donor car.'),
    el('h2', {}, 'Parts'), soft('NA tuning, a turbo kit and a supercharger can be on the car together in any mix, and sold in any mix. Their gains multiply.'),
    el('div', {class: 'fields'}, el('label', {class: 'f full'}, 'The tune shop sells', pick([['donor', 'What it sells for the donor car'], ['plus', 'That, and the parts ticked below'], ['only', 'Only the parts ticked below']], q.shop, v => send({shop: v}))),
      el('label', {class: 'f full'}, 'Car that lends parts the donor lacks (its label)', el('input', {value: q.donor, placeholder: 'supra_rz_97', onchange: e => send({donor: e.target.value.trim()})}))),
    el('div', {class: 'row'}, button('Choose that car from the disc…', () => donorDialog('gt4r', 'GT4', c => send({donor: c.label})))),
    q.stock.some(n => air.includes(n.split('_')[0]) && !n.endsWith('_stock')) || q.sold.some(n => air.includes(n.split('_')[0])) ? (q.donor ? null : el('p', {class: 'warn'}, 'If the donor car cannot have one of these kits in the game, name a car above that can. Otherwise the game leaves the kit out.')) : null,
    ticks ? el('div', {class: 'row'}, button('Tick all', () => send({sold: all.map(i => i.key)})), button('Tick none', () => send({sold: []}))) : null,
    groups.map(([name, keys]) => el('details', {open: partsOpen.has(name) || name === 'How it breathes', ontoggle: e => { if (e.target.isConnected) partsOpen[e.target.open ? 'add' : 'delete'](name); }}, el('summary', {}, name), keys.map(k => row(L.find(g => g.key === k))))),
    q.never.length ? el('div', {}, soft('Never sold: ' + q.never.join(', ')), button('Sell them as usual', () => send({never: []}), 'quiet')) : null,
    suspensionPart(t.suspension), next(M ? 'materials' : 'lamps')].flat(4);
}
const SPRINGS = [['spring', 'Spring rate, kgf/mm'], ['ride', 'Ride height, mm'], ['camber', 'Camber, degrees'], ['toe', 'Toe, steps (0 is straight)']], LEVELS = [['bar', 'Anti-roll bar'], ['bound', 'Damper, bound'], ['rebound', 'Damper, rebound']];
function suspensionPart(x) {
  const every = suspAll ?? x.all, inputs = {};
  const num = (k, n, hint) => { const e = el('input', {type: 'number', step: 'any', value: (x[k] || {})[n] ?? '', placeholder: hint, 'aria-label': `${k} ${n}`}); (inputs[k] ||= {})[n] = e; return e; };
  const line = (k, name, cols) => ['f', 'r'].map(s => el('tr', {}, el('td', {}, `${name}, ${s === 'f' ? 'front' : 'rear'}`), cols.map(([n, hint]) => el('td', {}, num(`${k}_${s}`, n, hint)))));
  const save = () => { const out = {all: every}; for (const k in inputs) { const v = Object.fromEntries(Object.entries(inputs[k]).map(([n, e]) => [n, e.value])); if (Object.values(v).some(t => t !== '')) out[k] = v; } suspAll = null; setTuning({suspension: out}); };
  const head = t => el('tr', {}, t.map(c => el('th', {}, c)));
  return [el('h2', {}, 'Suspension settings'), soft('The settings of the suspension itself. Fill in only what should differ from the donor, then press Use these settings.'),
    el('label', {class: 'f'}, 'They are for', pick([['stock', 'The suspension it is sold with'], ['all', 'Every suspension it can have, shop upgrades too']], every ? 'all' : 'stock', v => { suspAll = v === 'all'; render(); })),
    el('table', {class: 'susp'}, head(['', 'As sold', 'Least', 'Most']), SPRINGS.flatMap(([k, name]) => line(k, name, [['value', 'donor'], ['least', every ? 'needed' : 'fixed'], ['most', every ? 'needed' : 'fixed']]))),
    soft('Without a least and a most the setting cannot be changed on the settings page.'),
    el('details', {open: LEVELS.some(([k]) => x[k + '_f'] || x[k + '_r'])}, el('summary', {}, 'Anti-roll bars and dampers'), soft('The level is what the player sees. Softest and stiffest are the strengths of the first and last level, from 0 to 255. Fill in all four, or none.'),
      el('table', {class: 'susp'}, head(['', 'Level as sold', 'Levels', 'Softest', 'Stiffest']), LEVELS.flatMap(([k, name]) => line(k, name, [['value', '5'], ['steps', '10'], ['least', '20'], ['most', '80']])))),
    el('div', {class: 'row'}, button('Use these settings', save, 'main'), Object.keys(x).length > 1 ? button('All as the donor', () => { suspAll = null; setTuning({suspension: {all: false}}); }, 'quiet') : null)];
}
const takeDialog = guard(async (car, path) => {
  await saving;
  if (path) dialog('Take liveries', soft('Unpacking the mod…'));
  let cars;
  try { cars = (await call('mod_others', {path})).cars.filter(c => path || c.label !== car.label); } catch (e) { $('dialog').close(); throw e; }
  const rows = cars.map(c => [c, el('input', {type: 'checkbox', checked: !c.problem && cars.length < 2, disabled: !!c.problem})]);
  dialog('Take liveries', [el('p', {}, `Each car you choose becomes a livery of ${car.name}. Choose only cars with the same body.`),
    rows.length > 1 ? el('div', {class: 'row'}, button('Choose all', () => rows.forEach(([c, b]) => b.checked = !c.problem))) : null,
    rows.map(([c, box]) => el('label', {class: 'tick'}, box, ' ' + c.name, c.problem ? el('span', {class: 'soft'}, ' ' + c.problem) : '')),
    el('div', {class: 'row'}, button('Take them', () => { const want = rows.filter(r => r[1].checked).map(r => r[0].label); if (!want.length) return toast('Choose at least one car.'); $('dialog').close(); run('mod_take', {car: car.label, cars: want, other: !!path}); }, 'main'))].filter(Boolean).flat(2));
});

// ------------------------------------------------------------------ the torque curve calculator
const curveDialog = guard(async (ask = {}) => {
  await saving;
  const e = P.doc.engine || {}, text = el('textarea', {rows: 3, placeholder: '1000:121 2000:136 3000:149 ...'}), unit = pick([['nm', 'Torque in Nm'], ['ps', 'Power in PS'], ['hp', 'Power in HP'], ['kw', 'Power in kW']], 'nm', () => {});
  let c = null, wrong = '';
  try { c = await call('curve', ask); text.value = c.text; } catch (x) { wrong = x.message; text.value = ask.text || ''; }
  const peak = el('input', {type: 'number', min: 1, step: 'any', value: c ? c.torque[0] : ''});
  const use = async t => { await change({set: {'engine.curve': t, ...(c && t && !e.redline_rpm ? {'engine.redline_rpm': c.points.at(-1)[0]} : {})}}); $('dialog').close(); };
  dialog('Torque curve calculator', [
    soft('Made from the engine figures in Details, or from a curve you type in, such as a dyno sheet. Drag the orange points to change it.'),
    wrong ? el('p', {class: 'bad'}, wrong) : null,
    c ? [curveChart(c), el('p', {}, `${c.power[0]} PS (${c.power[1]} HP) at ${c.power[2]} rpm, ${c.torque[0]} Nm at ${c.torque[1]} rpm`), c.notes.map(n => el('p', {class: 'warn'}, n)), c.problems.map(n => el('p', {class: 'bad'}, n))] : null,
    el('div', {class: 'fields'}, el('label', {class: 'f full'}, 'The curve, as revs:value', text), el('label', {class: 'f'}, 'The values are', unit), el('label', {class: 'f'}, 'Bring the peak torque to, Nm', peak)),
    el('div', {class: 'row'}, button('Work it out', () => curveDialog({text: text.value, unit: unit.value})), button('Scale to that peak', () => curveDialog({text: text.value, unit: unit.value, scale_nm: +peak.value}), '', {disabled: !c}), button('Make it from the figures', () => curveDialog({fresh: true}))),
    c && c.gears.length ? el('table', {class: 'gears'}, el('tr', {}, ['Gear', 'Ratio', 'km/h at the highest rpm', c.speed ? `At ${c.speed} km/h` : ''].map(t => el('th', {}, t))),
      c.gears.map((g, i) => el('tr', {}, [i + 1, g.ratio, g.top, g.rpm ? `${g.rpm} rpm, ${g.ps} PS` : c.speed ? 'past the highest rpm' : ''].map(t => el('td', {}, String(t)))))) : null,
    el('div', {class: 'row'}, button('Use this curve', () => use(c.text), 'main', {disabled: !c || c.problems.length > 0}), e.curve ? button('Stop using my curve', () => use(null)) : null),
    soft('Without a curve of your own the app makes this one from the figures. When the mods are made, the drag is set so that the car reaches its real top speed in GT3.')].flat(3));
});
function curveChart(c) {
  const NS = 'http://www.w3.org/2000/svg', W = 640, H = 260, pad = 36, last = c.points.at(-1)[0], first = c.points[0][0];
  const top = 1.12 * Math.max(...c.points.map(p => p[1])), high = 1.12 * Math.max(...c.points.map(p => p[2]));
  const x = r => pad + (r - first) / (last - first) * (W - 2 * pad), y = v => H - 24 - v / top * (H - 40), yp = v => H - 24 - v / high * (H - 40);
  const mk = (t, a, ...kids) => { const n = document.createElementNS(NS, t); for (const k in a) n.setAttribute(k, a[k]); n.append(...kids); return n; };
  const svg = mk('svg', {viewBox: `0 0 ${W} ${H}`, class: 'curve', role: 'img', 'aria-label': 'Torque and power against revs'});
  for (let r = Math.ceil(first / 1000) * 1000; r <= last; r += 1000) svg.append(mk('line', {x1: x(r), x2: x(r), y1: 10, y2: H - 24, class: 'grid'}), mk('text', {x: x(r), y: H - 8, 'text-anchor': 'middle'}, String(r)));
  if (c.redline) svg.append(mk('line', {x1: x(c.redline), x2: x(c.redline), y1: 10, y2: H - 24, class: 'red'}));
  const line = (f, i, cls) => mk('polyline', {points: c.points.map(p => `${x(p[0])},${f(p[i])}`).join(' '), class: cls});
  const torque = line(y, 1, 'torque'); svg.append(line(yp, 2, 'power'), torque);
  c.points.forEach((p, i) => {
    const dot = mk('circle', {cx: x(p[0]), cy: y(p[1]), r: 6, class: 'point'}, mk('title', {}, `${p[0]} rpm: ${p[1]} Nm, ${p[2]} PS`));
    let held = false;
    dot.onpointerdown = e => { held = true; dot.setPointerCapture(e.pointerId); };
    dot.onpointermove = e => { if (!held) return; const b = svg.getBoundingClientRect(); p[1] = Math.max(0, Math.round((H - 24 - (e.clientY - b.top) / b.height * H) / (H - 40) * top * 10) / 10); dot.setAttribute('cy', y(p[1])); torque.setAttribute('points', c.points.map(q => `${x(q[0])},${y(q[1])}`).join(' ')); };
    dot.onpointerup = () => { if (held) { held = false; curveDialog({text: c.points.map(q => `${q[0]}:${q[1]}`).join(' ')}); } };
    svg.append(dot);
  });
  return el('div', {}, svg, el('div', {class: 'key'}, el('span', {}, el('i', {class: 'dot', style: 'background:#ff9a3d'}), 'Torque'), el('span', {}, el('i', {class: 'dot', style: 'background:#5aa9f0'}), 'Power'), c.redline ? el('span', {}, el('i', {class: 'dot', style: 'background:#ff5c4d'}), 'Highest rpm') : null));
}

// ------------------------------------------------------------------ 6 finish
function finishStep() {
  const all = STEPS.flatMap(([k]) => (P.todo[k] || []).map(t => [...t, k])), stop = all.filter(t => t[0]), r = P.result;
  return [
    el('h1', {}, 'Make the mods'),
    all.length ? el('ul', {class: 'todo'}, all.map(([must, t, k]) => el('li', {class: must ? 'bad' : 'warn'}, t, ' ', button('Go there', () => go(k), 'quiet')))) : el('p', {class: 'good'}, 'Everything needed is filled in.'),
    P.converted && !P.converted.fresh ? soft('The body is converted again first, because wheels or materials changed.') : null,
    el('div', {class: 'row'}, button(P.zips.length ? 'Make them again' : 'Make the mods', () => run('build'), 'main', {disabled: !!stop.length || busy()})),
    soft('It takes the dealer pictures, packs both mods and checks them with the game tools. Allow about ten minutes on a slower computer.'),
    P.zips.length ? [el('h2', {}, 'Your mods'), el('div', {class: 'list'}, P.zips.map(z => el('div', {class: 'item'}, el('span', {class: 'name'}, z.name), el('span', {class: 'soft'}, mb(z.size))))),
      el('div', {class: 'row'}, button('Open their folder', guard(() => show({what: 'dist'})))), soft('Add a ZIP in the game under Settings, Mods, or with GT Mod Manager. Then look at the car in the game, by day and at night, before you share it.')] : null,
    P.zips.length ? [el('h2', {}, 'Pictures from the games'), soft('Starts each game for a moment, with only this car as a mod, by day and at night. Your own game folders are left alone.'),
      el('div', {class: 'row'}, button(P.shots.length ? 'Take them again' : 'Take screenshots', () => run('shots'), '', {disabled: busy()}), button('Upload to gtmods.site…', uploadDialog, '', {disabled: busy()})),
      P.shots.length ? el('div', {class: 'shots'}, P.shots.map(x => el('a', {href: file(x.name), target: '_blank'}, el('img', {src: file(x.name), alt: x.name})))) : null,
      Object.values(P.uploads).map(u => el('p', {class: 'good'}, 'Uploaded: ', el('a', {href: u.address, target: '_blank', rel: 'noopener'}, u.address), u.state === 'approved' ? ' (published)' : ' (waiting for approval)'))] : null,
    r ? [el('h2', {}, 'Check'), r.ok ? el('p', {class: 'good'}, 'Both game tools accept the mods.') : r.skipped.length ? el('p', {class: 'warn'}, 'Not every mod could be checked: ' + r.skipped.join('; ') + '. Set the missing tool or disc in Settings.') : el('p', {class: 'bad'}, 'The game tools found something. Read it below.'),
      r.notes.length ? el('ul', {class: 'todo'}, r.notes.map(n => el('li', {class: 'warn'}, n))) : null, r.warnings.length && !r.ok ? el('ul', {class: 'todo'}, r.warnings.map(n => el('li', {class: 'warn'}, n))) : null,
      el('details', {}, el('summary', {}, 'The tools\' full answer'), el('pre', {}, r.check.join('\n')))] : null,
    P.sheet ? [el('h2', {}, 'Dealer pictures'), el('img', {class: 'sheet', src: file('sheet'), alt: 'All dealer pictures of the car for both games'})] : null].flat();
}

// ------------------------------------------------------------------ dialogs
function dialog(title, kids) { fill($('dialog'), [el('div', {class: 'row', style: 'margin-top:0'}, el('h1', {class: 'wide'}, title), button('Close', () => $('dialog').close())), kids]); if (!$('dialog').open) $('dialog').showModal(); }
const uploadDialog = guard(async () => {
  await saving; dialog('Upload to gtmods.site', soft('Asking the site who is signed in…'));
  const {user} = await call('account');
  if (!user) {
    const name = el('input', {autocomplete: 'username'}), word = el('input', {type: 'password', autocomplete: 'current-password'});
    const sign = guard(async () => { const password = word.value; word.value = ''; await call('account', {name: name.value, password}); uploadDialog(); });
    word.onkeydown = e => { if (e.key === 'Enter') sign(); };
    return dialog('Sign in to gtmods.site', [el('p', {}, 'Mods are uploaded with your own account on the site.'), el('label', {class: 'f'}, 'User name or email', name), el('label', {class: 'f'}, 'Password', word),
      el('div', {class: 'row'}, button('Sign in', sign, 'main')), soft('The password goes to the site only and is not kept. This computer keeps you signed in until you sign out.')]);
  }
  const c = P.app.credits || {}, game = z => z.name.slice(-8, -4).toLowerCase(), field = (value, more = {}) => el('input', {value, ...more});
  const name = field(P.doc.project.title), slug = field(P.doc.project.title.toLowerCase().normalize('NFD').replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '')), version = field(P.doc.credits.version || '1.0'), licence = field(c.licence || '', {maxlength: 160});
  const about = el('textarea', {rows: 6}), changes = el('textarea', {rows: 2}), allowed = el('input', {type: 'checkbox'});
  about.value = [P.doc.project.title + '.', c.author ? `3D model by ${c.author}${c.url ? ' (' + c.url + ')' : ''}${c.licence ? ', ' + c.licence : ''}.` : '', c.converter ? `Converted by ${c.converter}.` : ''].filter(Boolean).join('\n');
  const games = P.zips.map(z => [game(z), el('input', {type: 'checkbox', checked: true}), z]);
  const pics = [...P.shots.map(x => x.name), ...games.map(([g]) => `dealer-${g}.png`)].map((n, i) => [n, el('input', {type: 'checkbox', checked: n.startsWith('dealer') || !n.includes('rear')})]);
  const send = guard(async () => {
    const chosenGames = games.filter(g => g[1].checked).map(g => g[0]);
    if (!chosenGames.length) return toast('Choose at least one mod.');
    if (!allowed.checked) return toast("Confirm first that you may share this car's model.");
    if (chosenGames.some(g => pics.filter(([n, b]) => b.checked && n.includes(g)).length > 5)) return toast('The site takes at most five pictures for each mod.');
    $('dialog').close();
    run('upload', {games: chosenGames, name: name.value, slug: slug.value, version: version.value, licence: licence.value, description: about.value, changes: changes.value, allowed: true, pictures: pics.filter(p => p[1].checked).map(p => p[0])});
  });
  dialog('Upload to gtmods.site', [el('div', {class: 'row'}, el('span', {class: 'wide'}, 'Signed in as ', el('b', {}, user)), button('Sign out', guard(async () => { await call('account', {leave: true}); uploadDialog(); }), 'quiet')),
    P.result && !P.result.ok ? el('p', {class: 'warn'}, 'The game tools did not accept both mods. Look at the check first.') : null,
    games.map(([, box, z]) => el('label', {class: 'tick'}, box, ` ${z.name} (${mb(z.size)})`)),
    el('div', {class: 'fields'}, el('label', {class: 'f full'}, 'Name', name), el('label', {class: 'f'}, 'Page address', slug), el('label', {class: 'f'}, 'Version', version), el('label', {class: 'f full'}, 'Licence', licence),
      el('label', {class: 'f full'}, 'Description', about), el('label', {class: 'f full'}, 'What changed, for a new version', changes)),
    soft('If you already have this car on the site, it gets a new version. Its name and description there stay as they are.'),
    el('div', {class: 'shots'}, pics.map(([n, box]) => el('label', {}, el('img', {src: file(n), alt: n}), box, ' ' + n.replace('.png', '')))),
    el('label', {class: 'tick'}, allowed, " I may share this car's model: I made it, its licence allows it, or its maker agreed."),
    el('div', {class: 'row'}, button('Upload', send, 'main')), soft('The mod becomes public on gtmods.site, at once or after a moderator has looked at it.')]);
});
async function browse({types, start: from, title, done, back, many}) {
  const leave = () => back ? back() : $('dialog').close();
  const load = guard(async path => {
    const d = await call('browse', {path, types}), full = n => d.path.endsWith(d.sep) ? d.path + n : d.path + d.sep + n, take = p => { leave(); done(p); };
    const where = el('input', {value: d.path, 'aria-label': 'Folder', onchange: e => load(e.target.value)});
    dialog(title, [el('div', {class: 'row'}, button('Up', () => load(d.parent), '', {disabled: !d.parent}), button(d.termux ? 'Downloads' : 'Home', () => load(d.home)), d.termux ? button('Termux', () => load(d.termux)) : null, d.drives.map(x => button(x, () => load(x))), el('div', {class: 'wide'}, where)),
      el('div', {class: 'list', style: 'max-height:56vh'}, d.rows.length ? d.rows.map(r => el('button', {type: 'button', class: 'item', onclick: () => r.dir ? (types === 'dir' && r.project ? take(full(r.name)) : load(full(r.name))) : take(full(r.name))},
        el('span', {class: 'name'}, r.name + (r.dir ? d.sep : '')), el('span', {class: 'soft'}, r.dir ? (r.project ? 'car project' : '') : mb(r.size)))) : el('div', {class: 'item'}, 'Nothing to choose here.')),
      types === 'dir' ? el('div', {class: 'row'}, button('Use this folder', () => take(d.path), 'main')) : null,
      many && d.rows.some(r => !r.dir) ? el('div', {class: 'row'}, button(`Add all ${d.rows.filter(r => !r.dir).length} sounds in this folder`, () => { leave(); many(d.rows.filter(r => !r.dir).map(r => full(r.name))); }, 'main')) : null].filter(Boolean));
  });
  load(from || '');
}
const settingsDialog = guard(async () => {
  S = {...S, ...(await call('settings'))};
  const rows = [['blender', 'Blender\'s program file', null], ['gt3tool', 'gt3tool, from GT3 Revisited\'s bin folder', null], ['gt4tool', 'gt4tool, from GT4 Revisited\'s bin folder', null],
    ['gt3r', 'GT3 Revisited itself, for screenshots', null], ['gt4r', 'GT4 Revisited itself, for screenshots', null], ['iso3', 'Gran Turismo 3 disc image', ['.iso', '.chd', '.bin']], ['iso4', 'Gran Turismo 4 disc image', ['.iso', '.chd', '.bin']], ['projects', 'Folder for new cars', 'dir']];
  const save = async (k, v) => { try { S = {...S, ...(await call('settings', {[k]: v}))}; settingsDialog(); if (!P && !M) render(); } catch (e) { toast(e.message); } };
  dialog('Settings', [...rows.map(([k, name, types]) => el('div', {style: 'margin:12px 0'}, el('label', {class: 'f'}, name, el('input', {value: S.settings[k], onchange: e => save(k, e.target.value.trim())})),
    el('div', {class: 'row', style: 'margin:4px 0'}, button('Browse…', () => browse({types, start: S.settings[k], title: name, back: settingsDialog, done: v => save(k, v)})), S.problems[k] ? el('span', {class: k === 'blender' ? 'bad' : 'warn'}, S.problems[k]) : k === 'projects' ? null : el('span', {class: 'good'}, 'Found')))),
    el('label', {class: 'f'}, 'Your name, for the credits of new cars', el('input', {value: S.settings.author, onchange: e => save('author', e.target.value.trim())})),
    soft('These stay on this computer and are never written into a mod, apart from your name.')]);
});
$('b-settings').onclick = settingsDialog;
$('b-home').onclick = guard(async () => { if (liveryOpen) toggleLivery(false); await saving; take(await call('close')); $('job').hidden = true; render(); });
$('b-quit').onclick = guard(async () => { await saving; await call('quit'); document.body.replaceChildren(el('p', {style: 'margin:40px;font-size:18px'}, 'Car Mod Maker is closed. Your work is saved. You can close this window.')); });
refresh().catch(e => { document.body.classList.add('home'); $('panel').replaceChildren(el('h1', {}, 'Car Mod Maker'), el('p', {class: 'bad'}, KEY ? e.message : 'Open the app from its own icon: this address is missing its key.')); });
