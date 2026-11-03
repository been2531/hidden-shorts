// Reusable building blocks for shot templates: materials, keyframes, camera moves, props, worlds, FX.
// Z-up world (Blender convention). All procedural + own work; glTF props load via loadGLTF (CC0/QAL assets in /project/assets/3d).
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

// ---------- deterministic random ----------
export function rng(seed = 7) { let s = seed >>> 0 || 1; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); }
export const uni = (r, a, b) => a + (b - a) * r();

// ---------- colour / materials ----------
const C = (c) => Array.isArray(c) ? new THREE.Color().setRGB(c[0], c[1], c[2], THREE.LinearSRGBColorSpace) : new THREE.Color(c);
export const col = C;
export function toon(color, o = {}) {      // "stylized" = saturated albedo, soft roughness
  return new THREE.MeshStandardMaterial({ color: C(color), roughness: o.rough ?? 0.55, metalness: o.metal ?? 0,
    emissive: o.emit ? C(o.emit) : 0x000000, emissiveIntensity: o.emitStrength ?? 1, transparent: (o.alpha ?? 1) < 1, opacity: o.alpha ?? 1,
    flatShading: !!o.flat, side: o.side ?? THREE.FrontSide });
}
export const glow = (color, k = 2) => new THREE.MeshBasicMaterial({ color: C(color).multiplyScalar(k), toneMapped: true });

// moving emissive bands (data pulses) along a tube's length; returns {tex, set(offsetUnits)}
export function pulseMaterial(base, pulse, { period = 3.2, width = 0.35, length = 80, strength = 3, rough = 0.35, axis = 'u' } = {}) {
  // axis 'u' = along TubeGeometry; 'v' = along CylinderGeometry height
  const V = axis === 'v', cv = document.createElement('canvas'); cv.width = V ? 2 : 256; cv.height = V ? 256 : 2; const g = cv.getContext('2d');
  g.fillStyle = '#000'; g.fillRect(0, 0, cv.width, cv.height);
  const w = Math.max(2, Math.round(256 * width / period)); const gr = V ? g.createLinearGradient(0, 0, 0, w) : g.createLinearGradient(0, 0, w, 0);
  gr.addColorStop(0, '#000'); gr.addColorStop(0.2, '#fff'); gr.addColorStop(0.8, '#fff'); gr.addColorStop(1, '#000');
  g.fillStyle = gr; V ? g.fillRect(0, 0, 2, w) : g.fillRect(0, 0, w, 2);
  const tex = new THREE.CanvasTexture(cv); tex.wrapS = tex.wrapT = THREE.RepeatWrapping; V ? tex.repeat.set(1, length / period) : tex.repeat.set(length / period, 1);
  const m = new THREE.MeshStandardMaterial({ color: C(base), roughness: rough, emissive: C(pulse), emissiveMap: tex, emissiveIntensity: strength });
  return { mat: m, set: (off) => { if (V) tex.offset.y = off / period; else tex.offset.x = -off / period; }, setStrength: (s) => { m.emissiveIntensity = s; } };
}

// ---------- keyframes ----------
const ease = { linear: (x) => x, sine: (x) => 0.5 - 0.5 * Math.cos(Math.PI * x), out: (x) => 1 - (1 - x) * (1 - x), in: (x) => x * x };
// keys: [[u, value(number|array)], ...] sorted by u; holds outside range
export function at(keys, u, e = 'linear') {
  if (u <= keys[0][0]) return keys[0][1];
  for (let i = 0; i < keys.length - 1; i++) {
    const [u0, a] = keys[i], [u1, b] = keys[i + 1];
    if (u <= u1) { const k = ease[e]((u - u0) / Math.max(1e-6, u1 - u0)); return Array.isArray(a) ? a.map((v, j) => v + (b[j] - v) * k) : a + (b - a) * k; }
  }
  return keys[keys.length - 1][1];
}
export const step = (keys, u) => { let v = keys[0][1]; for (const [k, x] of keys) if (u >= k) v = x; return v; };
// camera move: {keys:[[u,[pos],[target]],...], ease, lens}
export function moveCamera(S, move, u) {
  const pk = move.keys.map(k => [k[0], k[1]]), tk = move.keys.map(k => [k[0], k[2]]);
  const p = at(pk, u, move.ease || 'linear'), t = at(tk, u, move.ease || 'linear');
  S.camera.position.set(...p); S.camera.lookAt(...t);
  if (move.lens) S.setLens(Array.isArray(move.lens) ? at(move.lens, u) : move.lens);
}

// ---------- geometry props ----------
export function box(parent, size, loc, m, { bevel = 0.06, rot = [0, 0, 0] } = {}) {
  const g = bevel > 0 ? new RoundedBoxGeometry(size[0], size[1], size[2], 2, Math.min(bevel, Math.min(...size) / 2 - 1e-3)) : new THREE.BoxGeometry(...size);
  const o = new THREE.Mesh(g, m); o.position.set(...loc); o.rotation.set(rot[0], rot[1], rot[2], 'ZYX'); o.castShadow = o.receiveShadow = true; parent.add(o); return o;   // ZYX == Blender 'XYZ' euler
}
export function cylX(parent, r, len, endX, m, y = 0, z = 0, seg = 48) {   // cylinder along +X ending at endX
  const g = new THREE.CylinderGeometry(r, r, len, seg, 1); g.rotateZ(-Math.PI / 2);
  const o = new THREE.Mesh(g, m); o.position.set(endX - len / 2, y, z); o.castShadow = true; parent.add(o); return o;
}
export function cylinder(parent, r, depth, loc, m, rot = [0, 0, 0], seg = 24) {  // Blender-style: axis = local Z
  const g = new THREE.CylinderGeometry(r, r, depth, seg); g.rotateX(Math.PI / 2);
  const o = new THREE.Mesh(g, m); o.position.set(...loc); o.rotation.set(rot[0], rot[1], rot[2], 'ZYX'); o.castShadow = true; parent.add(o); return o;
}
// tube through points; .grow(frac) reveals it from the start (drawRange)
export function tube(parent, pts, r, m, { seg = null, radial = 12, closed = false, curve = 'catmullrom' } = {}) {
  const cv = new THREE.CatmullRomCurve3(pts.map(p => new THREE.Vector3(...p)), closed, curve, 0.5);
  const n = seg ?? Math.max(16, pts.length * 4);
  const g = new THREE.TubeGeometry(cv, n, r, radial, closed);
  const o = new THREE.Mesh(g, m); o.castShadow = true; o.receiveShadow = true; parent.add(o);
  o.curve = cv; const per = radial * 6;
  o.grow = (a = 0, b = 1) => { const s = Math.floor(n * Math.max(0, Math.min(1, a))), e = Math.floor(n * Math.max(0, Math.min(1, b))); g.setDrawRange(s * per, Math.max(0, e - s) * per); };
  return o;
}
export async function loadGLTF(url) { return new Promise((res, rej) => new GLTFLoader().load(url.startsWith('/') ? url : '/project/' + url, g => res(g.scene), undefined, rej)); }

// ---------- lighting / environment ----------
export function sun(S, dir, intensity = 3, color = [1, 0.96, 0.85], { shadow = 1024, extent = 18, target = [0, 0, 0] } = {}) {
  const L = new THREE.DirectionalLight(C(color), intensity); L.position.set(target[0] + dir[0] * 30, target[1] + dir[1] * 30, target[2] + dir[2] * 30);
  L.target.position.set(...target); S.scene.add(L.target);
  if (shadow) { L.castShadow = true; L.shadow.mapSize.set(shadow, shadow); const c = L.shadow.camera; c.left = c.bottom = -extent; c.right = c.top = extent; c.near = 1; c.far = 80; L.shadow.bias = -0.0005; L.shadow.normalBias = 0.02; }
  S.scene.add(L); return L;
}
export function studioEnv(S, intensity = 1) {
  const pm = new THREE.PMREMGenerator(S.renderer); S.scene.environment = pm.fromScene(new RoomEnvironment(), 0.04).texture; S.scene.environmentIntensity = intensity;
}

// ---------- worlds ----------
// caustic-like worley-edge texture (tileable), computed once
function causticTexture(seed = 3, n = 20, size = 256) {
  const r = rng(seed), P = []; for (let i = 0; i < n; i++) P.push([r() * size, r() * size]);
  const cv = document.createElement('canvas'); cv.width = cv.height = size; const g = cv.getContext('2d'); const im = g.createImageData(size, size);
  for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
    let d1 = 1e9, d2 = 1e9;
    for (const [px, py] of P) for (let ox = -1; ox <= 1; ox++) for (let oy = -1; oy <= 1; oy++) {
      const dx = x - px - ox * size, dy = y - py - oy * size, d = dx * dx + dy * dy;
      if (d < d1) { d2 = d1; d1 = d; } else if (d < d2) d2 = d;
    }
    const e = Math.sqrt(d2) - Math.sqrt(d1); const v = Math.max(0, 1 - e / 5) ** 2 * 255; const k = (y * size + x) * 4;
    im.data[k] = v * 0.8; im.data[k + 1] = v; im.data[k + 2] = v * 0.95; im.data[k + 3] = 255;
  }
  g.putImageData(im, 0, 0); const t = new THREE.CanvasTexture(cv); t.wrapS = t.wrapT = THREE.RepeatWrapping; return t;
}

// sunny stylized seabed: sand + rocks + coral + weed, fog, sun; returns {update(u)} for drifting caustics
export function seabedWorld(S, o = {}) {
  const shallow = !!o.shallow, r = rng(o.seed ?? 7);
  const FOG = o.fog ?? (shallow ? [0.02, 0.36, 0.46] : [0.0, 0.2, 0.33]);
  S.scene.background = C(FOG); S.scene.fog = new THREE.FogExp2(C(FOG), o.fogDensity ?? (shallow ? 0.035 : 0.045));
  const dome = o.ink ? skyDome(S, { horizon: FOG, zenith: o.zenith ?? FOG.map((v, i) => Math.min(1, v * 1.9 + [0.05, 0.1, 0.1][i])), nadir: FOG.map(v => v * 0.7), rays: o.rays ?? 0.22, power: 0.8 }) : null;
  S.scene.add(new THREE.HemisphereLight(C([0.55, 0.85, 1.0]), C([0.45, 0.35, 0.25]), o.hemi ?? 0.7));
  sun(S, [0.35, -0.25, 0.9], o.sun ?? 2.4, [1.0, 0.96, 0.85], { extent: 22, target: o.focus ?? [0, 0, 0] });
  const g = new THREE.PlaneGeometry(160, 160, 160, 160); const pa = g.attributes.position;
  for (let i = 0; i < pa.count; i++) { const x = pa.getX(i), y = pa.getY(i); pa.setZ(i, 0.06 * Math.sin(x * 1.3 + Math.cos(y * 0.7)) + 0.05 * Math.cos(y * 1.7 + x * 0.3)); }
  g.computeVertexNormals();
  const ct = causticTexture(o.seed ?? 3); ct.repeat.set(160 / 3.5, 160 / 3.5);
  const sandM = toon(o.sand ?? (shallow ? [1.0, 0.72, 0.36] : [0.95, 0.62, 0.30]), { rough: 0.9 });
  if (o.caustics !== false) { sandM.emissive = C([0.75, 1.0, 0.95]); sandM.emissiveMap = ct; sandM.emissiveIntensity = o.causticStrength ?? 0.08; }
  const sand = new THREE.Mesh(g, sandM); sand.receiveShadow = true; S.scene.add(sand);
  const rockM = toon([0.38, 0.28, 0.55], { rough: 0.8, flat: true });
  const coralM = [[1.0, 0.35, 0.45], [1.0, 0.55, 0.1], [0.75, 0.3, 0.95]].map(c => toon(c, { rough: 0.6 }));
  const weedM = toon([0.15, 0.75, 0.3], { rough: 0.6 });
  const rockG = new THREE.IcosahedronGeometry(1, 1), sph = new THREE.SphereGeometry(1, 12, 8), cone = new THREE.ConeGeometry(0.09, 1, 8); cone.rotateX(Math.PI / 2); cone.translate(0, 0, 0.5);
  const keep = o.clear ?? 1.6;
  for (let i = 0; i < (o.props ?? 70); i++) {
    const x = uni(r, -25, 25), y = uni(r, -14, 30); const k = r();
    if (Math.abs(y) < keep) continue;
    if (k < 0.45) { const m = new THREE.Mesh(rockG, rockM); const s = uni(r, 0.3, 1.3); m.scale.set(s, s, s * uni(r, 0.35, 0.7)); m.position.set(x, y, 0); m.rotation.z = uni(r, 0, 6); m.castShadow = true; S.scene.add(m); }
    else if (k < 0.75) for (let j = 0; j < 3; j++) { const m = new THREE.Mesh(sph, coralM[i % 3]); m.scale.setScalar(uni(r, 0.15, 0.4)); m.position.set(x + uni(r, -.4, .4), y + uni(r, -.4, .4), uni(r, 0.1, 0.5)); m.castShadow = true; S.scene.add(m); }
    else for (let j = 0; j < 4; j++) { const m = new THREE.Mesh(cone, weedM); m.scale.z = uni(r, 0.8, 2.2); m.position.set(x + uni(r, -.5, .5), y + uni(r, -.5, .5), 0); m.rotation.set(uni(r, -.25, .25), uni(r, -.25, .25), 0); m.castShadow = true; S.scene.add(m); }
  }
  return { update(u, t = 0) { ct.offset.set(u * (o.causticDrift ?? 0.25), u * 0.08); if (dome) dome.update(t + (o.rayT0 ?? 0)); } };   // rayT0: loop-match a shot's end to another's start
}


// ---------- ink-illustration water (opt-in: world.ink = true; used by the pen look) ----------
// gradient sky / underwater dome (follows the camera like a real sky, unlike a screen-fixed background) with optional
// soft light rays from above (underwater). Horizon colour == fog colour so geometry fades into it without a seam.
export function skyDome(S, { zenith, horizon, nadir = null, rays = 0, rayColor = [0.8, 1.0, 0.95], power = 0.6 } = {}) {
  const m = new THREE.ShaderMaterial({ side: THREE.BackSide, depthWrite: false, fog: false,
    uniforms: { zen: { value: C(zenith) }, hor: { value: C(horizon) }, nad: { value: C(nadir ?? horizon) }, rays: { value: rays }, rc: { value: C(rayColor) }, t: { value: 0 }, pw: { value: power } },
    vertexShader: 'varying vec3 vd; void main(){ vd = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }',
    fragmentShader: `uniform vec3 zen, hor, nad, rc; uniform float rays, t, pw; varying vec3 vd;
      void main(){ float e = vd.z; vec3 c = e > 0.0 ? mix(hor, zen, pow(clamp(e,0.0,1.0), pw)) : mix(hor, nad, clamp(-e*3.0,0.0,1.0));
        if (rays > 0.0) { float az = atan(vd.y, vd.x);
          float r = 0.5 + 0.5*sin(az*23.0 + t*0.35) * sin(az*9.0 - t*0.22 + 1.3); r = smoothstep(0.55, 0.95, r);
          c += rc * rays * r * smoothstep(-0.05, 0.5, e) * (1.0 - smoothstep(0.75, 1.0, e)); }
        gl_FragColor = vec4(c, 1.0);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }` });
  const d = new THREE.Mesh(new THREE.SphereGeometry(900, 48, 24), m); d.frustumCulled = false; d.renderOrder = -1; d.onBeforeRender = (r, sc, cam) => d.position.copy(cam.position);
  S.scene.add(d); S.scene.background = null;
  return { update(t) { m.uniforms.t.value = t; } };
}
// tileable hand-drawn wave strokes: dark engraving dashes (map, multiplies the sea colour) + white crest/foam ticks (emissiveMap)
function waveStrokeTextures(seed = 5, size = 512, o = {}) {
  const r = rng(seed), mk = () => { const cv = document.createElement('canvas'); cv.width = cv.height = size; return cv; };
  const cm = mk(), gm = cm.getContext('2d'), ce = mk(), ge = ce.getContext('2d');
  gm.fillStyle = '#fff'; gm.fillRect(0, 0, size, size); ge.fillStyle = '#000'; ge.fillRect(0, 0, size, size);
  gm.lineCap = ge.lineCap = 'round';
  const wrap = (g, fn) => { for (const ox of [-size, 0, size]) for (const oy of [-size, 0, size]) { g.save(); g.translate(ox, oy); fn(g); g.restore(); } };
  const rows = o.rows ?? 22;
  for (let k = 0; k < rows; k++) {            // rows of crest strokes (engraving), jittered, varying length
    const y0 = (k + 0.5) * size / rows; let x = r() * size * 0.3;
    while (x < size * 1.05) {
      const L = uni(r, 26, 90), y = y0 + uni(r, -5, 5), a = uni(r, 3, 7), w = uni(r, 1.4, 2.6), dk = Math.round(uni(r, 55, 105));
      const seg = (g) => { g.beginPath(); g.moveTo(x, y); g.bezierCurveTo(x + L * 0.3, y - a, x + L * 0.6, y - a, x + L, y + uni(r, -1, 1) * 0); g.stroke(); };
      gm.strokeStyle = `rgb(${dk},${dk + 25},${dk + 55})`; gm.lineWidth = w; wrap(gm, seg);
      if (r() < (o.foam ?? 0.22)) {          // a white crest tick sitting on top of the dark stroke
        const fx = x + L * uni(r, 0.2, 0.5), fl = L * uni(r, 0.25, 0.45), fy = y - a * 0.75 - 2.5;
        ge.strokeStyle = '#fff'; ge.lineWidth = uni(r, 1.6, 2.6);
        wrap(ge, (g) => { g.beginPath(); g.moveTo(fx, fy); g.quadraticCurveTo(fx + fl * 0.5, fy - 2.5, fx + fl, fy); g.stroke(); });
      }
      x += L + uni(r, 18, 70);
    }
  }
  const T = (cv, srgb) => { const t = new THREE.CanvasTexture(cv); t.wrapS = t.wrapT = THREE.RepeatWrapping; if (srgb) t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; return t; };
  return { map: T(cm, true), emi: T(ce, true) };
}

// open sea from above: sky colour, gently moving sea surface, sun
export function seaSurfaceWorld(S, o = {}) {
  const SKY = o.sky ?? [0.25, 0.55, 1.0];
  S.scene.background = C(SKY); S.scene.fog = new THREE.Fog(C([0.45, 0.72, 1.0]), 30, 140);
  S.scene.add(new THREE.HemisphereLight(C([0.7, 0.85, 1.0]), C([0.1, 0.3, 0.6]), 1.0));
  sun(S, [0.5, -0.4, 0.75], o.sun ?? 3.4, [1, 0.95, 0.85], { extent: 14, target: o.focus ?? [0, 0, 0] });
  const n = 120, g = new THREE.PlaneGeometry(220, 220, n, n), pa = g.attributes.position, base = Float32Array.from(pa.array);
  const seaM = toon(o.sea ?? [0.0, 0.25, 0.75], { rough: 0.18 });
  let wt = null, dome = null;
  if (o.ink) {   // ink-illustration sea: gradient sky dome, drawn wave strokes + crest ticks that ride on (and drift with) the water
    const HOR = o.horizon ?? [0.22, 0.47, 0.9];
    S.scene.fog = new THREE.Fog(C(HOR), 35, 160);
    dome = skyDome(S, { zenith: o.zenith ?? [0.12, 0.36, 0.85], horizon: HOR, power: 0.45 });
    wt = waveStrokeTextures(o.seed ?? 5, 512, o.strokes || {}); const rep = 220 / (o.tile ?? 7);
    for (const t of [wt.map, wt.emi]) { t.repeat.set(rep, rep); t.center.set(0.5, 0.5); t.rotation = (o.waveAngle ?? 0) * Math.PI / 180; }
    seaM.map = wt.map; seaM.emissive = C([1, 1, 1]); seaM.emissiveMap = wt.emi; seaM.emissiveIntensity = o.foamStrength ?? 0.55; seaM.roughness = o.rough ?? 0.35;
    seaM.color = C(o.sea ?? [0.0, 0.3, 0.8]);
  }
  const sea = new THREE.Mesh(g, seaM); sea.receiveShadow = true; S.scene.add(sea);
  return { update(u, t) { if (wt) { const d = (o.drift ?? 0.06) * t; for (const x of [wt.map, wt.emi]) x.offset.set(d * 0.3, d); } if (dome) dome.update(t); for (let i = 0; i < pa.count; i++) { const x = base[i * 3], y = base[i * 3 + 1]; pa.setZ(i, 0.12 * Math.sin(x * 0.45 + t * 1.6) + 0.08 * Math.cos(y * 0.6 + t * 1.1)); } pa.needsUpdate = true; g.computeVertexNormals(); } };
}

// floating motes / plankton / sparkle dust
export function dust(S, n, box_, color = [0.6, 0.9, 1.0], size = 0.03, seed = 5) {
  const r = rng(seed), p = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) { p[i * 3] = uni(r, box_[0], box_[1]); p[i * 3 + 1] = uni(r, box_[2], box_[3]); p[i * 3 + 2] = uni(r, box_[4], box_[5]); }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(p, 3));
  const pts = new THREE.Points(g, new THREE.PointsMaterial({ color: C(color).multiplyScalar(2), size, sizeAttenuation: true, transparent: true, opacity: 0.8, depthWrite: false }));
  S.scene.add(pts); return pts;
}
