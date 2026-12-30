'use strict';
/* The 3D view: a small GLB reader (only what Blender writes for this app), an orbit camera and picking. */
const Viewer = (() => {
  const T = THREE;
  const canvas = document.getElementById('canvas');
  const renderer = new T.WebGLRenderer({canvas, antialias: true, alpha: true});
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  const scene = new T.Scene(), camera = new T.PerspectiveCamera(35, 1, 0.01, 1000);
  scene.add(new T.HemisphereLight(0xffffff, 0x777f88, 2.2));
  const sun = new T.DirectionalLight(0xffffff, 2); sun.position.set(3, 6, 4); scene.add(sun);
  const root = new T.Group(), extras = new T.Group(); scene.add(root, extras);
  let parts = [], size = 1, centre = new T.Vector3(), queued = false;
  const orbit = {yaw: 0.7, pitch: 0.35, dist: 4, at: new T.Vector3()};
  const api = {onpick: null, parts: () => parts, extras, T};

  function draw() {
    if (queued) return;
    queued = true;
    requestAnimationFrame(() => {
      queued = false;
      const w = canvas.clientWidth, h = canvas.clientHeight;
      if (!w || !h) return;
      const have = renderer.getSize(new T.Vector2());
      if (have.x !== w || have.y !== h) { renderer.setSize(w, h, false); camera.aspect = w / h; }
      camera.near = orbit.dist / 200; camera.far = orbit.dist * 50; camera.updateProjectionMatrix();
      const c = Math.cos(orbit.pitch);
      camera.position.set(orbit.at.x + orbit.dist * c * Math.sin(orbit.yaw), orbit.at.y + orbit.dist * Math.sin(orbit.pitch), orbit.at.z + orbit.dist * c * Math.cos(orbit.yaw));
      camera.lookAt(orbit.at);
      sun.position.copy(camera.position).add(new T.Vector3(0, size, 0));
      sun.target.position.copy(orbit.at); sun.target.updateMatrixWorld();
      renderer.render(scene, camera);
    });
  }
  api.draw = draw;

  // ---------------------------------------------------------------- GLB
  const WIDTH = {SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4}, KIND = {5120: Int8Array, 5121: Uint8Array, 5122: Int16Array, 5123: Uint16Array, 5125: Uint32Array, 5126: Float32Array};
  async function read(url) {
    const r = await fetch(url);
    if (!r.ok) throw new Error('The 3D view could not be loaded.');
    const buf = await r.arrayBuffer(), dv = new DataView(buf), n = dv.getUint32(12, true);
    const doc = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 20, n))), bin = 20 + n + 8;
    const accessor = i => {
      const a = doc.accessors[i], v = doc.bufferViews[a.bufferView], w = WIDTH[a.type], K = KIND[a.componentType];
      const at = bin + (v.byteOffset || 0) + (a.byteOffset || 0), step = v.byteStride || w * K.BYTES_PER_ELEMENT;
      if (step === w * K.BYTES_PER_ELEMENT) return new T.BufferAttribute(new K(buf.slice(at, at + a.count * step)), w, !!a.normalized);
      const out = new K(a.count * w);
      for (let k = 0; k < a.count; k++) out.set(new K(buf.slice(at + k * step, at + k * step + w * K.BYTES_PER_ELEMENT)), k * w);
      return new T.BufferAttribute(out, w, !!a.normalized);
    };
    const images = (doc.images || []).map(im => {
      if (im.bufferView === undefined) return null;
      const v = doc.bufferViews[im.bufferView], tex = new T.Texture(), pic = new Image();
      const link = URL.createObjectURL(new Blob([new Uint8Array(buf, bin + (v.byteOffset || 0), v.byteLength)], {type: im.mimeType}));
      tex.flipY = false; tex.wrapS = tex.wrapT = T.RepeatWrapping; tex.colorSpace = T.SRGBColorSpace; tex.image = pic;
      pic.onload = () => { tex.needsUpdate = true; URL.revokeObjectURL(link); draw(); };
      pic.src = link;
      return tex;
    });
    const materials = (doc.materials || []).map(m => {
      const p = m.pbrMetallicRoughness || {}, f = p.baseColorFactor || [1, 1, 1, 1], t = p.baseColorTexture;
      const mat = new T.MeshStandardMaterial({side: T.DoubleSide, metalness: 0.1, roughness: 0.6});
      mat.color.setRGB(f[0], f[1], f[2]);
      if (t && images[doc.textures[t.index].source]) {
        mat.map = images[doc.textures[t.index].source];
        const x = t.extensions && t.extensions.KHR_texture_transform;
        if (x) { mat.map = mat.map.clone(); if (x.offset) mat.map.offset.fromArray(x.offset); if (x.scale) mat.map.repeat.fromArray(x.scale); }
      }
      if (m.alphaMode === 'BLEND') { mat.transparent = true; mat.opacity = Math.max(f[3], 0.15); mat.depthWrite = false; }
      if (m.alphaMode === 'MASK') mat.alphaTest = m.alphaCutoff || 0.5;
      mat.name = m.name || '';
      return mat;
    });
    const plain = new T.MeshStandardMaterial({color: 0x999999, side: T.DoubleSide}), out = [];
    const walk = (i, up) => {
      const node = doc.nodes[i], m = new T.Matrix4();
      if (node.matrix) m.fromArray(node.matrix);
      else m.compose(new T.Vector3(...(node.translation || [0, 0, 0])), new T.Quaternion(...(node.rotation || [0, 0, 0, 1])), new T.Vector3(...(node.scale || [1, 1, 1])));
      m.premultiply(up);
      if (node.mesh !== undefined) for (const p of doc.meshes[node.mesh].primitives) {
        if (p.mode !== undefined && p.mode !== 4) continue;
        const g = new T.BufferGeometry();
        g.setAttribute('position', accessor(p.attributes.POSITION));
        if (p.attributes.NORMAL !== undefined) g.setAttribute('normal', accessor(p.attributes.NORMAL));
        if (p.attributes.TEXCOORD_0 !== undefined) g.setAttribute('uv', accessor(p.attributes.TEXCOORD_0));
        if (p.indices !== undefined) g.setIndex(accessor(p.indices));
        if (!g.attributes.normal) g.computeVertexNormals();
        g.applyMatrix4(m); g.computeBoundingBox();
        const own = p.material === undefined ? plain : materials[p.material], mesh = new T.Mesh(g, own);
        mesh.userData = {part: node.name || '', material: own.name, own, flat: null};
        out.push(mesh);
      }
      for (const c of node.children || []) walk(c, m);
    };
    for (const i of doc.scenes[doc.scene || 0].nodes) walk(i, new T.Matrix4());
    return out;
  }

  api.load = async (url, keep) => {
    const found = await read(url);
    api.clear();
    parts = found; parts.forEach(m => root.add(m));
    api.up('z');
    if (!keep) api.fit();
    draw();
  };
  api.clear = () => {
    for (const m of parts) { root.remove(m); m.geometry.dispose(); if (m.userData.flat) m.userData.flat.dispose(); if (m.userData.own.map) m.userData.own.map.dispose(); m.userData.own.dispose(); }
    parts = []; api.marks([]); api.rims(''); draw();
  };
  api.bounds = list => { const b = new T.Box3(); (list || parts).forEach(m => b.union(m.geometry.boundingBox)); return b; };
  api.fit = () => {
    if (!parts.length) return;
    const b = api.bounds(parts.filter(m => m.visible)).applyMatrix4(root.matrixWorld);
    if (b.isEmpty()) return;
    b.getCenter(centre); size = b.getSize(new T.Vector3()).length() || 1;
    orbit.at.copy(centre); orbit.dist = size * 1.35; draw();
  };
  api.look = (yaw, pitch) => { orbit.yaw = yaw; orbit.pitch = pitch; draw(); };
  /* The model's up axis, in Blender's frame as carkit names it, turned to the view's up. */
  api.up = axis => {
    const h = Math.PI / 2, blender = {z: [0, 0, 0], y: [h, 0, 0], '-y': [-h, 0, 0], '-z': [2 * h, 0, 0], x: [0, -h, 0], '-x': [0, h, 0]}[axis] || [0, 0, 0];
    const to = new T.Matrix4().makeRotationX(-h), fix = new T.Matrix4().makeRotationFromEuler(new T.Euler(...blender));
    root.matrixAutoUpdate = false;
    root.matrix.copy(to).multiply(fix).multiply(new T.Matrix4().makeRotationX(h));
    root.updateMatrixWorld(true); draw();
  };
  api.rootMatrix = () => root.matrixWorld;

  /* paint(mesh) gives {color, on, show, see}: a flat colour or null for the model's own look */
  api.paint = how => {
    for (const m of parts) {
      const h = how(m.userData), u = m.userData;
      m.visible = h.show !== false;
      if (h.color === null && !h.on) { m.material = u.own; continue; }
      if (!u.flat) u.flat = new T.MeshStandardMaterial({side: T.DoubleSide, metalness: 0.1, roughness: 0.65});
      const f = u.flat, own = h.color === null;
      f.color.set(own ? 0xffffff : h.color); if (own) f.color.copy(u.own.color);
      f.map = own ? u.own.map : null; f.emissive.set(h.on ? 0xff7a00 : 0); f.emissiveIntensity = h.on ? 0.35 : 0; if (h.on) { f.color.set(0xff7a00); f.map = null; }
      f.transparent = !!h.see && !h.on; f.opacity = f.transparent ? h.see : 1; f.depthWrite = !f.transparent; f.needsUpdate = true;
      m.material = f;
    }
    draw();
  };
  api.marks = list => {
    for (const o of [...extras.children]) { extras.remove(o); o.traverse(x => { if (x.geometry) x.geometry.dispose(); if (x.material) x.material.dispose(); }); }
    list.forEach(o => extras.add(o)); draw();
  };
  api.ball = (at, r, color, dim) => { const m = new T.Mesh(new T.SphereGeometry(r, 16, 10), new T.MeshBasicMaterial({color, transparent: true, opacity: dim ? 0.35 : 0.95, depthTest: false})); m.position.set(...at); m.renderOrder = 5; return m; };
  api.arrow = (from, dir, length, color) => { const a = new T.ArrowHelper(new T.Vector3(...dir).normalize(), new T.Vector3(...from), length, color, length * 0.28, length * 0.16); a.traverse(x => { if (x.material) { x.material.depthTest = false; x.renderOrder = 6; } }); return a; };
  api.pointer = (at, dir, length, color) => {
    const g = new T.Group(), mat = new T.MeshBasicMaterial({color}), r = length * 0.035;
    const rod = new T.Mesh(new T.CylinderGeometry(r, r, length * 0.7, 16), mat), tip = new T.Mesh(new T.ConeGeometry(r * 3, length * 0.3, 20), mat);
    rod.position.y = length * 0.35; tip.position.y = length * 0.85; g.add(rod, tip);
    g.quaternion.setFromUnitVectors(new T.Vector3(0, 1, 0), new T.Vector3(...dir).normalize()); g.position.set(...at);
    return g;
  };
  /* A plain tyre; out: the way its axle points. open: a ring, for a rim to show in. */
  api.tyre = (at, r, w, out = [1, 0, 0], open = false) => {
    const mat = new T.MeshStandardMaterial({color: 0x222426, roughness: 0.9, side: T.DoubleSide}), k = 0.68 * r, h = w / 2;
    const g = open ? new T.LatheGeometry([[k, -h], [r * 0.96, -h], [r, -h * 0.8], [r, h * 0.8], [r * 0.96, h], [k, h], [k, -h]].map(p => new T.Vector2(...p)), 48) : new T.CylinderGeometry(r, r, w, 36);
    const m = new T.Mesh(g, mat); m.quaternion.setFromUnitVectors(new T.Vector3(0, 1, 0), new T.Vector3(...out).normalize()); m.position.set(...at); return m;
  };
  /* The person's own rim at each of these places: {at, r, out}. The file is read once. */
  const rims = new T.Group(); scene.add(rims); let rimUrl = '', rimParts = [], rimWant = null;
  api.rims = async (url, places, look) => {
    rims.clear(); rimWant = url ? [places, look] : null;
    if (!url) return draw();
    if (url !== rimUrl) { rimUrl = url; rimParts = []; const got = await read(url); if (rimUrl !== url) return; rimParts = got; }
    if (!rimWant || !rimParts.length) return;
    [places, look] = rimWant; rims.clear();
    for (const p of places) {
      const x = new T.Vector3(...p.out).normalize(), y = new T.Vector3(0, 1, 0), g = new T.Group();
      g.matrixAutoUpdate = false;
      g.matrix.makeBasis(x, y, x.clone().cross(y)).scale(new T.Vector3(p.r, p.r, p.r)).setPosition(...p.at);
      for (const m of rimParts) { const c = look(m.userData.material); if (!m.userData.first) m.userData.first = {color: m.material.color.clone(), map: m.material.map};
        m.material.color.copy(m.userData.first.color); m.material.map = c ? null : m.userData.first.map; if (c) m.material.color.set(c); m.material.needsUpdate = true; g.add(new T.Mesh(m.geometry, m.material)); }
      rims.add(g);
    }
    draw();
  };

  // ---------------------------------------------------------------- mouse and touch
  const fingers = new Map(); let moved = 0, pinch = 0;
  canvas.addEventListener('pointerdown', e => { canvas.setPointerCapture(e.pointerId); fingers.set(e.pointerId, [e.clientX, e.clientY]); if (fingers.size === 1) moved = 0; pinch = 0; });
  canvas.addEventListener('pointermove', e => {
    const was = fingers.get(e.pointerId);
    if (!was) return;
    const dx = e.clientX - was[0], dy = e.clientY - was[1];
    fingers.set(e.pointerId, [e.clientX, e.clientY]); moved += Math.abs(dx) + Math.abs(dy);
    if (fingers.size === 2) {
      const [a, b] = [...fingers.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]);
      if (pinch) orbit.dist *= pinch / d;
      pinch = d; draw(); return;
    }
    if (moved < 4) return;
    if (e.buttons & 6 || e.shiftKey) {
      const k = orbit.dist * 0.0009, right = new T.Vector3().setFromMatrixColumn(camera.matrix, 0), up = new T.Vector3().setFromMatrixColumn(camera.matrix, 1);
      orbit.at.addScaledVector(right, -dx * k).addScaledVector(up, dy * k);
    } else { orbit.yaw -= dx * 0.008; orbit.pitch = Math.min(1.55, Math.max(-1.2, orbit.pitch + dy * 0.008)); }
    draw();
  });
  const lift = e => {
    const alone = fingers.size === 1; fingers.delete(e.pointerId); pinch = 0;
    if (e.type !== 'pointerup' || !alone || moved > 5 || e.button || !api.onpick) return;
    const b = canvas.getBoundingClientRect(), ray = new T.Raycaster();
    ray.setFromCamera(new T.Vector2((e.clientX - b.left) / b.width * 2 - 1, 1 - (e.clientY - b.top) / b.height * 2), camera);
    const hit = ray.intersectObjects(parts.filter(m => m.visible), false)[0];
    let found = null;
    if (hit) {
      const p = root.worldToLocal(hit.point.clone()), n = hit.face.normal.clone();
      if (n.clone().transformDirection(root.matrixWorld).dot(ray.ray.direction) > 0) n.negate();
      found = {part: hit.object.userData.part, material: hit.object.userData.material, at: p.toArray(), normal: n.toArray()};
    }
    api.onpick(found, e.ctrlKey || e.metaKey || e.shiftKey);
  };
  canvas.addEventListener('pointerup', lift); canvas.addEventListener('pointercancel', lift);
  canvas.addEventListener('wheel', e => { e.preventDefault(); orbit.dist *= Math.exp(Math.sign(e.deltaY) * Math.min(Math.abs(e.deltaY), 100) * 0.0015); orbit.dist = Math.max(size * 0.03, Math.min(size * 6, orbit.dist)); draw(); }, {passive: false});
  canvas.addEventListener('contextmenu', e => e.preventDefault());
  new ResizeObserver(draw).observe(canvas);
  return api;
})();
