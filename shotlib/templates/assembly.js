// TEMPLATE assembly — "disassembled -> assembles -> works": exploded parts float, fly in one by one and snap into place
// (ease-out-back overshoot + tiny scale pulse + optional camera shake = the visual "click"), then optional actions
// (press a plunger, rotate a cam, fade a barrel to x-ray, compress a spring) and an optional outro that flies the parts
// back out to the exploded pose so the last frame == the first frame (Shorts loop). New objects = JSON only.
//
// params:
//   parts[{name, geo, color, metal?, rough?, alpha?, emit?, emitStrength?, side?, pos[x,y,z], rot[deg], scale?,
//          explode[dx,dy,dz], explode_rot[deg], at (u when seated), fly (u, default timeline.fly), sub[{geo,pos,rot,color?,...}]}]
//     geo: {type:'cyl', r, r2?, h, seg?}        (base at z=0, axis +Z; r2 = top radius -> cone)
//          {type:'lathe', pts:[[r,z],...], seg?} (closed outline -> hollow shells/tips/buttons; axis +Z)
//          {type:'box', size:[x,y,z], bevel?}  {type:'sphere', r}  {type:'torus', r, tube}  (torus in XY plane)
//          {type:'helix', r, wire, h, turns}   (spring, base at z=0)
//          {type:'extrude', shape:[[x,y],...], depth, bevel?, holes?:[[[x,y],...],...]} (XY outline extruded along +Z; optional polygonal holes)
//          {type:'ribbon', h, thick?, keys:[[u,[x0,z0,x1,z1,...]]]} (continuous bendable strip along Y; keyed cross-section)
//          {type:'loft', secs:[[x,hw,zb,zt,pTop?,pBot?,zbSide?]], ring?, belt?, tub?} (smooth car-like body along X)
//          {type:'gear', r, teeth, tooth, h}   (spur gear, base at z=0)
//          {type:'poly', verts, faces, flat?}  (explicit faceted mesh; flat -> per-face normals)
//          {type:'array', count, radius, geo:{...}, rot?}  (copies of geo around Z at radius; each faces outward)
//          {type:'cell'|'18650'|'21700', r, h, seg?}  (li-ion cylinder: PVC wrap, printed band, button cap, vent, insulator, nickel-ready ends)
//          {type:'cell_holder', size?}  (black plastic socket plates + nickel strips; cell layout inferred from sibling cell* parts)
//          {type:'pcb', size:[x,y,z]}  {type:'lens', r, h}  {type:'usbc'|'usb_c', w, h, d}  {type:'logo_plate', size:[x,y,z]}
//     A cyl named cellN is upgraded to type 'cell'. A part named tray beside cell* parts becomes a cell_holder.
//   timeline{fly=0.03, overshoot=1.6, float=0.12 (bob amplitude), float_cycles=2 (integer -> loop-safe), pulse=0.04,
//            shake=0 (house: always off), ghost=true, ghost_scale=0.35 (shell fades, parts stay near home),
//            ghost_smoked=false (opt-in: dark transmissive acetate instead of dest-over milk)}
//   force_assembled (opt-in: keep every part seated regardless of intro/window — camera macros)
//   actions[{parts:[names], move?:[[u,[dx,dy,dz],[rx,ry,rz deg]?],...], alpha?:[[u,a],...], emit?:[[u,k],...], scale?:[[u,[sx,sy,sz]],...], ease?}]
//   intro{start,end,stagger?} (object starts assembled and bursts apart: hook)  outro{start,end,stagger?} (flies back out)
//    root{pos,rot_deg | rot[[u,[rx,ry,rz]]] (keyed),spin_deg[a,b]}  camera{keys:[[u,[pos],[target]]], ease, lens}  lens
//   root.move[[u,[x,y,z]]], contact_shadow{pos,size,opacity,color}, view_offset (frac, >0 lifts object for captions; ignored when auto_frame is on),
//   extras[{type:'sheet'| 'stroke'| 'coin'| 'hand'| 'pen', ...}]  sheet.omr: CSAT-like OMR canvas
//   part/sub emit_map (image url -> emissiveMap, e.g. lit wallpaper), env_k (envMapIntensity)
//   near (camera near plane; raise for thin layered parts), bg (default cream), env,
//   floor{z,color}|false (house: omit — a lit disk makes a horizon / blown-out band), lights[[[x,y,z],k,[r,g,b]],...]
//   auto_frame (default true): ONE camera per angle block, computed once from the union
//     bounding box of every object state in that block (assembled, exploded translations,
//     authored slide offsets). Caption-safe (bottom <= 1282-24px) with side margins.
//     Every shot in the block shares that base camera; only a constant push-in is added
//     (capped so the end frame still fits). Opt out with auto_frame:false.
//   focus_parts: ["pcm"] or time-keyed [[u, ["cell7"]|null], ...] — isolate visibility only;
//     they do not reframe the camera. Cell-module context under a PCM/BMS focus
//     is washed toward cream (desat / lift / fade) so it stays below the hero
//     in local contrast, or hidden for the whole block if the 1.2× ratio cannot
//     be met. Other non-focus parts fade to 0.
//   timeline.alive_skip_cell_emit: opt-in so heat-runaway actions own cell glow (no 0.55 wash).
//   push_in_start_s=1, push_in_end_s=2.2, push_in_amount=0.16 (slow dolly after ~1s in-use; last frame stays first)
//   frame_dolly (1.22 house default: pull back so the focus sits above the caption band)
import * as THREE from 'three';
import * as K from '../core/kit.js';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { buildNamedPart, buildPackHousing, buildLatchLock, buildMountRail } from '../lib/parts.js';
import { preloadLibrary, instanceCell, instanceBoard, instanceBms, libraryHas, categoryForCaption } from '../core/model_library.js';

const CREAM = [0.957, 0.937, 0.894];          // #F4EFE4 sRGB (benchmark §7.3)
const SHADOW_TINT = [196 / 255, 187 / 255, 174 / 255];  // #C4BBAE
const SHELL_RE = /(barrel|caseback|case|housing|body|paint|wood|crystal|tape|cap|shell|cover|bezel)/i;
const isShell = (ps) => ps.ghost === true || (ps.ghost !== false && SHELL_RE.test(ps.name || ''));
const D = Math.PI / 180;
function geometry(g) {
  const t = g.type;
  if (t === 'cyl') { const x = new THREE.CylinderGeometry(g.r2 ?? g.r, g.r, g.h, g.seg ?? 40); x.rotateX(Math.PI / 2); x.translate(0, 0, g.h / 2); return x; }
  if (t === 'lathe') { const x = new THREE.LatheGeometry(g.pts.map(([r, z]) => new THREE.Vector2(r, z)), g.seg ?? 48); x.rotateX(Math.PI / 2); return x; }
  if (t === 'box') { const bev = g.bevel !== undefined ? g.bevel : Math.min(...g.size) * 0.04; return bev > 0 ? new RoundedBoxGeometry(g.size[0], g.size[1], g.size[2], 2, Math.min(bev, Math.min(...g.size) / 2 - 1e-3)) : new THREE.BoxGeometry(...g.size); }
  if (t === 'sphere') return new THREE.SphereGeometry(g.r, 32, 20);
  if (t === 'torus') return new THREE.TorusGeometry(g.r, g.tube, 12, 48);
  if (t === 'helix') {
    const pts = [], n = Math.max(24, Math.round(g.turns * 24));
    for (let i = 0; i <= n; i++) { const a = i / n; pts.push(new THREE.Vector3(g.r * Math.cos(a * g.turns * 2 * Math.PI), g.r * Math.sin(a * g.turns * 2 * Math.PI), a * g.h)); }
    return new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), n * 2, g.wire, 8, false);
  }
  if (t === 'extrude') {
    const s = new THREE.Shape(g.shape.map(([x, y]) => new THREE.Vector2(x, y)));
    const holeList = g.holes || (g.hole_shape ? [g.hole_shape] : []);
    for (const hp of holeList) {
      if (hp && hp.length) s.holes.push(new THREE.Path(hp.map(([x, y]) => new THREE.Vector2(x, y))));
    }
    const ex = new THREE.ExtrudeGeometry(s, {
      depth: g.depth,
      bevelEnabled: !!g.bevel,
      bevelSize: (g.bevel_size != null) ? g.bevel_size : (g.bevel || 0),
      bevelThickness: (g.bevel_thickness != null) ? g.bevel_thickness : (g.bevel || 0),
      bevelSegments: Math.max(4, g.bevel_segments ?? 8),
      curveSegments: g.curve_segments ?? 16,
      steps: g.steps ?? 1,
    });
    ex.computeVertexNormals();
    return ex;
  }
  if (t === 'gear') {
    const s = new THREE.Shape(), n = g.teeth, ro = g.r, ri = g.r - (g.tooth ?? 0.1 * g.r);
    for (let i = 0; i < n * 4; i++) { const a = i / (n * 4) * 2 * Math.PI, r = (i % 4 === 1 || i % 4 === 2) ? ro : ri; i ? s.lineTo(r * Math.cos(a), r * Math.sin(a)) : s.moveTo(r * Math.cos(a), r * Math.sin(a)); }
    s.closePath(); if (g.hole) { const h = new THREE.Path(); h.absarc(0, 0, g.hole, 0, 2 * Math.PI, true); s.holes.push(h); }
    return new THREE.ExtrudeGeometry(s, { depth: g.h, bevelEnabled: false, curveSegments: 4 });
  }
  if (t === 'ribbon') return ribbon(g);
  if (t === 'loft') return loft(g);
  if (t === 'poly') {   // {type:'poly', verts:[[x,y,z],...], faces:[[a,b,c],...], colors?:[[r,g,b],...], flat?}
    const x = new THREE.BufferGeometry(); x.setAttribute('position', new THREE.Float32BufferAttribute(g.verts.flat(), 3)); x.setIndex(g.faces.flat());
    if (g.colors && g.colors.length) x.setAttribute('color', new THREE.Float32BufferAttribute(g.colors.flat(), 3));
    if (g.flat) { const y = x.toNonIndexed(); y.computeVertexNormals(); return y; }
    x.computeVertexNormals(); return x; }
  throw new Error('assembly: unknown geo type ' + t);
}
// {type:'ribbon', h, thick, keys:[[u,[x0,z0,x1,z1,...]],...]}: ONE continuous bendable strip (e.g. a folding screen) along Y,
// cross-section = keyed polyline (its top surface, in the XZ plane) linearly interpolated per frame; thickness goes to the back.
function ribbon(g) {
  const N = g.keys[0][1].length / 2, hy = g.h / 2, th = g.thick ?? 0.03, x = new THREE.BufferGeometry();
  const pos = new Float32Array(N * 8 * 3), idx = [];
  for (let i = 0; i < N - 1; i++) for (const [s, flip] of [[0, 0], [1, 1], [2, 1], [3, 0]]) {   // top, bottom, end y-, end y+
    const a = s * 2 * N + i * 2, b = a + 1, c = a + 2, d = a + 3;    // pairs: (y-,y+) for top/bottom, (top,bottom) for ends
    flip ? idx.push(a, c, b, b, c, d) : idx.push(a, b, c, b, d, c); }
  x.setIndex(idx); x.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  const cur = new Float32Array(N * 2);
  x.userData.ribbon = (u) => {
    const K = g.keys; let k = 0; while (k < K.length - 2 && u > K[k + 1][0]) k++;
    const [ua, pa] = K[k], [ub, pb] = K[Math.min(k + 1, K.length - 1)], f = ub > ua ? Math.max(0, Math.min(1, (u - ua) / (ub - ua))) : 0;
    for (let j = 0; j < N * 2; j++) cur[j] = pa[j] + (pb[j] - pa[j]) * f;
    for (let i = 0; i < N; i++) {
      const i0 = Math.max(0, i - 1), i1 = Math.min(N - 1, i + 1); let tx = cur[i1 * 2] - cur[i0 * 2], tz = cur[i1 * 2 + 1] - cur[i0 * 2 + 1]; const l = Math.hypot(tx, tz) || 1; tx /= l; tz /= l;
      const px = cur[i * 2], pz = cur[i * 2 + 1], bx = px + tz * th, bz = pz - tx * th;      // back side = -normal, normal = (-tz, tx)
      const put = (v, X, Y, Z) => { pos[v * 3] = X; pos[v * 3 + 1] = Y; pos[v * 3 + 2] = Z; };
      put(0 * 2 * N + i * 2, px, -hy, pz); put(0 * 2 * N + i * 2 + 1, px, hy, pz);
      put(1 * 2 * N + i * 2, bx, -hy, bz); put(1 * 2 * N + i * 2 + 1, bx, hy, bz);
      put(2 * 2 * N + i * 2, px, -hy, pz); put(2 * 2 * N + i * 2 + 1, bx, -hy, bz);
      put(3 * 2 * N + i * 2, px, hy, pz); put(3 * 2 * N + i * 2 + 1, bx, hy, bz);
    }
    x.attributes.position.needsUpdate = true; x.computeVertexNormals(); x.computeBoundingSphere();
  };
  x.userData.ribbon(0); return x;
}
// {type:'loft', secs:[[x, hw, zb, zt, pTop?, pBot?, zbSide?],...], ring?, belt?, tub?}: smooth body skinned along X through
// superellipse cross-sections (half-width hw, bottom zb, top zt; belt line = zb + belt*(zt-zb)); zbSide (optional) raises the
// bottom of the OUTER part of the section (|y| > tub*hw) -> wheel arches without CSG. Ends capped. (hs_006 car body)
function loft(g) {
  const n = g.ring ?? 64, S = g.secs, belt = g.belt ?? 0.45, tub = g.tub ?? 0.62, P = [], idx = [];
  for (const [x, hw, zb, zt, pt0, pb0, zs] of S) {
    const pt = pt0 ?? 2.5, pb = pb0 ?? 4, zm = zb + belt * (zt - zb);
    for (let k = 0; k < n; k++) { const a = 2 * Math.PI * k / n, c = Math.cos(a), s = Math.sin(a);
      const y = hw * Math.sign(c) * Math.pow(Math.abs(c), 2 / (s >= 0 ? pt : pb));
      let z = s >= 0 ? zm + (zt - zm) * Math.pow(Math.abs(s), 2 / pt) : zm - (zm - zb) * Math.pow(Math.abs(s), 2 / pb);
      if (zs !== undefined && zs !== null && s < 0 && Math.abs(y) > tub * hw) z = Math.max(z, Math.min(zs, zm));
      P.push(x, y, z); } }
  const m = S.length;
  for (let i = 0; i < m - 1; i++) for (let k = 0; k < n; k++) { const a = i * n + k, b = i * n + (k + 1) % n, c = a + n, d = b + n; idx.push(a, c, b, b, c, d); }
  for (const [i, flip] of [[0, 1], [m - 1, 0]]) { let cx = 0, cz = 0; for (let k = 0; k < n; k++) { cz += P[(i * n + k) * 3 + 2] / n; } cx = S[i][0];
    const ci = P.length / 3; P.push(cx, 0, cz); for (let k = 0; k < n; k++) { const a = i * n + k, b = i * n + (k + 1) % n; flip ? idx.push(ci, a, b) : idx.push(ci, b, a); } }
  const x = new THREE.BufferGeometry(); x.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); x.setIndex(idx); x.computeVertexNormals(); return x;
}
const PENDING = [];
let _roughNoise = null;
function roughNoise() {
  if (_roughNoise) return _roughNoise;
  const cv = document.createElement('canvas'); cv.width = cv.height = 64;
  const g = cv.getContext('2d'), id = g.createImageData(64, 64);
  for (let i = 0; i < id.data.length; i += 4) { const v = 188 + Math.floor(Math.random() * 48); id.data[i] = id.data[i + 1] = id.data[i + 2] = v; id.data[i + 3] = 255; }
  g.putImageData(id, 0, 0);
  _roughNoise = new THREE.CanvasTexture(cv); _roughNoise.wrapS = _roughNoise.wrapT = THREE.RepeatWrapping; return _roughNoise;
}
function material(p, fallback) {
  let c = p.color ?? fallback.color ?? [0.7, 0.7, 0.7]; let a = p.alpha ?? fallback.alpha ?? 1;
  const metal = p.metal ?? fallback.metal ?? 0;
  // Darken silvery (low-chroma) metals so they sit below cream. Do not
  // per-channel-clamp brass/gold — that washed the tip into the backdrop.
  if (metal >= 0.55) {
    const chroma = Math.max(...c) - Math.min(...c);
    if (chroma < 0.22) {
      const luma = 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
      if (luma > 0.52) { const k = 0.52 / luma; c = c.map(v => v * k); }
    }
  }
  const gloss = !!(p.gloss ?? fallback.gloss);
  let rough = p.rough ?? fallback.rough ?? 0.4;
  if (!gloss && metal < 0.35 && rough < 0.32) rough = 0.36;   // plastic, not chrome
  // Translucent near-cream parts (clear barrels) vanish on #F4EFE4 — darken them.
  if (a < 0.95 && metal < 0.35) {
    const luma = 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
    if (luma > 0.55) {
      c = [0.16, 0.36, 0.44];   // smoked aqua that still reads on #F4EFE4
      a = Math.max(a, 0.90);
      if (rough < 0.38) rough = 0.42;
    }
  }
  const side = (p.side ?? fallback.side) === 'double' ? THREE.DoubleSide : THREE.FrontSide;
  const emit = p.emit ?? fallback.emit;
  const emitStrength = p.emitStrength ?? fallback.emitStrength ?? 0;
  let m;
  if (gloss) {
    // Glossy acetate / clearcoat path: skip the plastic roughness clamp and the
    // stylized roughness noise so env reflections can read as a polished finish.
    m = new THREE.MeshPhysicalMaterial({
      color: K.col(c), metalness: metal, roughness: rough,
      clearcoat: p.clearcoat ?? fallback.clearcoat ?? 0.82,
      clearcoatRoughness: p.clearcoat_rough ?? fallback.clearcoat_rough ?? 0.16,
      emissive: emit ? K.col(emit) : K.col(c), emissiveIntensity: emitStrength,
      side, envMapIntensity: p.env_k ?? fallback.env_k ?? 1.35,
      vertexColors: !!p.vertex_colors,
      transmission: p.transmission ?? fallback.transmission ?? 0,
      thickness: p.thickness ?? fallback.thickness ?? 0.2,
      ior: p.ior ?? fallback.ior ?? 1.5,
      attenuationColor: K.col(p.attenuation_color ?? fallback.attenuation_color ?? c),
      attenuationDistance: p.attenuation_distance ?? fallback.attenuation_distance ?? 2.0,
    });
  } else {
    m = K.toon(c, { metal, rough, emit, emitStrength, side });
    if (!p.roughnessMap) { m.roughnessMap = roughNoise(); m.roughness = rough; }
  }
  m.transparent = true; m.opacity = a;
  m.depthWrite = (p.depth_write ?? fallback.depth_write) != null
    ? !!(p.depth_write ?? fallback.depth_write)
    : (a > 0.98 || (p.transmission ?? fallback.transmission ?? 0) > 0.05);
  if (!m.emissive || (p.emit ?? fallback.emit) === undefined) m.emissive = K.col(c);   // lets actions "highlight" any part
  if (p.emit_map) {   // emit_map: image (e.g. a lit phone wallpaper) used as emissiveMap; brightness = the part's emit keys
    PENDING.push(new THREE.TextureLoader().loadAsync(p.emit_map).then(t => { t.colorSpace = THREE.SRGBColorSpace; m.emissiveMap = t; m.emissive = new THREE.Color(1, 1, 1); m.needsUpdate = true; })); }
  if (p.env_k !== undefined) m.envMapIntensity = p.env_k;
  return m;
}
function isLiIonCell(ps) {
  if (!ps || !ps.geo) return false;
  const t = ps.geo.type;
  if (t === 'cell' || t === '18650' || t === '21700') return true;
  return t === 'cyl' && /^cell\d+$/i.test(ps.name || '');
}
function isPcbPart(ps) {
  if (!ps) return false;
  const t = (ps.geo && ps.geo.type) || '';
  if (t === 'pcb' || t === 'fr4' || t === 'board' || t === 'bms' || t === 'pcm') return true;
  return /^(pcm|bms)$/i.test(ps.name || '');
}
function partModelCategory(ps) {
  if (!ps) return 'part';
  if (ps.category) return ps.category;
  const t = (ps.geo && ps.geo.type) || '';
  if (t === 'bms' || t === 'pcm' || /^(pcm|bms)$/i.test(ps.name || '')) return 'bms';
  if (isPcbPart(ps)) return 'pcb';
  if (isLiIonCell(ps)) return 'cell';
  if (/^strip/i.test(ps.name || '')) return 'busbar';
  if (t === 'cell_holder' || ps.name === 'tray') return 'holder';
  return t || 'part';
}
function assertFocusCategoryMatchesCaption(p, parts) {
  const caption = p && (p.caption || p.shot_caption || '');
  const need = categoryForCaption(caption);
  if (!need) return;
  const beats = (p._cam_plan && p._cam_plan.beats) || [];
  const w = p.window;
  const issues = [];
  for (const b of beats) {
    if (w && (b.u1 <= w[0] + 1e-9 || b.u0 >= w[1] - 1e-9)) continue;
    const names = Array.isArray(b.focus) ? b.focus : [];
    if (!names.length) continue;
    const cats = names.map((n) => {
      const q = (parts || []).find(x => x && x.ps && x.ps.name === n);
      return partModelCategory(q && q.ps);
    });
    if (!cats.includes(need)) {
      issues.push(
        `caption '${caption}' needs category ${need} but focus [${names.join(',')}] ` +
        `has [${cats.join(',')}]`
      );
    }
  }
  if (issues.length) {
    const err = new Error('plan category mismatch: ' + issues.join('; '));
    err.code = 'PLAN_CATEGORY';
    throw err;
  }
}
function wrapLooksGenericGray(c) {
  if (!c || c.length < 3) return true;
  const chroma = Math.max(c[0], c[1], c[2]) - Math.min(c[0], c[1], c[2]);
  const luma = 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
  return chroma < 0.08 && luma < 0.38;
}
function cellWrapColor(ps) {
  return wrapLooksGenericGray(ps.color) ? [0.07, 0.22, 0.42] : ps.color;
}
function cellWrapTexture(color) {
  const cv = document.createElement('canvas');
  cv.width = 512; cv.height = 256;
  const g = cv.getContext('2d');
  const hex = (rgb) => '#' + rgb.map(v => ('0' + Math.round(Math.max(0, Math.min(1, v)) * 255).toString(16)).slice(-2)).join('');
  g.fillStyle = hex(color);
  g.fillRect(0, 0, 512, 256);
  const grd = g.createLinearGradient(0, 0, 0, 256);
  grd.addColorStop(0, 'rgba(255,255,255,0.10)');
  grd.addColorStop(0.45, 'rgba(0,0,0,0)');
  grd.addColorStop(1, 'rgba(0,0,0,0.18)');
  g.fillStyle = grd;
  g.fillRect(0, 0, 512, 256);
  g.fillStyle = 'rgba(236,238,240,0.94)';
  g.fillRect(0, 96, 512, 40);
  g.fillStyle = 'rgba(10,14,20,0.90)';
  g.fillRect(0, 92, 512, 5);
  g.fillRect(0, 134, 512, 5);
  g.fillStyle = 'rgba(24,28,34,0.55)';
  for (let i = 0; i < 16; i++) {
    const x = 18 + i * 31;
    g.fillRect(x, 104, 16, 5);
    g.fillRect(x, 114, 9, 12);
  }
  g.fillStyle = 'rgba(8, 48, 32, 0.50)';
  g.fillRect(0, 146, 512, 9);
  const tex = new THREE.CanvasTexture(cv);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.ClampToEdgeWrapping;
  tex.needsUpdate = true;
  return tex;
}
function cellCapAlbedo() {
  // Brushed metal cap: radial falloff and concentric crimp rings. No
  // random roughness noise — that read as TV-static on a top-down cap.
  const cv = document.createElement('canvas');
  cv.width = cv.height = 512;
  const g = cv.getContext('2d');
  const grd = g.createRadialGradient(256, 256, 8, 256, 256, 248);
  grd.addColorStop(0.0, '#d5d7db');
  grd.addColorStop(0.40, '#c2c4c8');
  grd.addColorStop(0.78, '#b0b2b6');
  grd.addColorStop(1.0, '#9a9ca1');
  g.fillStyle = grd;
  g.fillRect(0, 0, 512, 512);
  g.strokeStyle = 'rgba(48, 50, 54, 0.22)';
  [118, 152, 186, 222].forEach((rad, i) => {
    g.lineWidth = i === 1 ? 7 : 5;
    g.beginPath();
    g.arc(256, 256, rad, 0, Math.PI * 2);
    g.stroke();
  });
  const tex = new THREE.CanvasTexture(cv);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.needsUpdate = true;
  return tex;
}
function cellButtonAlbedo() {
  const cv = document.createElement('canvas');
  cv.width = cv.height = 256;
  const g = cv.getContext('2d');
  const grd = g.createRadialGradient(128, 128, 6, 128, 128, 124);
  grd.addColorStop(0.0, '#eceef1');
  grd.addColorStop(0.55, '#cfd2d6');
  grd.addColorStop(1.0, '#b4b6ba');
  g.fillStyle = grd;
  g.fillRect(0, 0, 256, 256);
  g.strokeStyle = 'rgba(40, 42, 46, 0.35)';
  g.lineWidth = 10;
  g.beginPath();
  g.arc(128, 128, 104, 0, Math.PI * 2);
  g.stroke();
  // Stamped + terminal.
  g.fillStyle = 'rgba(36, 38, 42, 0.82)';
  g.fillRect(128 - 54, 128 - 10, 108, 20);
  g.fillRect(128 - 10, 128 - 54, 20, 108);
  const tex = new THREE.CanvasTexture(cv);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.needsUpdate = true;
  return tex;
}
function buildLiIonCell(ps, wrapMat, extraMats) {
  const g = ps.geo || {};
  const r = g.r ?? 0.9, h = g.h ?? 6.5, seg = Math.max(40, g.seg ?? 48);
  const grp = new THREE.Group();
  const wrapCol = cellWrapColor(ps);
  if (wrapLooksGenericGray(ps.color)) {
    wrapMat.color.copy(K.col(wrapCol));
    if (wrapMat.emissive && ps.emit === undefined) wrapMat.emissive.copy(K.col(wrapCol));
  }
  wrapMat.map = cellWrapTexture(wrapCol);
  wrapMat.roughness = Math.max(wrapMat.roughness || 0.4, 0.44);
  wrapMat.metalness = Math.min(wrapMat.metalness || 0, 0.10);
  wrapMat.needsUpdate = true;
  const steelM = material({
    color: [0.72, 0.73, 0.76], metal: 0.88, rough: 0.22,
    gloss: true, clearcoat: 0.28, clearcoat_rough: 0.32,
  }, {});
  const buttonM = material({
    color: [0.84, 0.85, 0.87], metal: 0.92, rough: 0.16,
    gloss: true, clearcoat: 0.42, clearcoat_rough: 0.20,
  }, {});
  const insM = material({
    color: [0.90, 0.90, 0.88], metal: 0.03, rough: 0.58,
    gloss: true, clearcoat: 0.08, clearcoat_rough: 0.55,
  }, {});
  const negM = material({
    color: [0.58, 0.60, 0.63], metal: 0.82, rough: 0.28,
    gloss: true, clearcoat: 0.18, clearcoat_rough: 0.40,
  }, {});
  steelM.map = cellCapAlbedo();
  buttonM.map = cellButtonAlbedo();
  steelM.needsUpdate = buttonM.needsUpdate = true;
  extraMats.push(steelM, buttonM, insM, negM);
  const baseH = Math.max(0.10, h * 0.028);
  const insH = Math.max(0.045, h * 0.010);
  const capH = Math.max(0.10, h * 0.026);
  // Wrap runs almost to the cap so a navy rim stays visible around the
  // white insulator from a top view (a full-radius white cylinder read as
  // a white cell).
  const wrapH = Math.max(h * 0.82, h - baseH - capH - insH * 0.35);
  function addCyl(mat, ra, rb, hh, zMid) {
    const m = new THREE.Mesh(new THREE.CylinderGeometry(ra, rb, hh, seg), mat);
    m.rotation.x = Math.PI / 2;
    m.position.z = zMid;
    m.castShadow = m.receiveShadow = true;
    grp.add(m);
    return m;
  }
  steelM.userData.cellCap = true;
  buttonM.userData.cellCap = true;
  addCyl(negM, r * 0.90, r * 0.84, baseH, baseH / 2);
  addCyl(wrapMat, r, r, wrapH, baseH + wrapH / 2);
  addCyl(wrapMat, r, r * 0.96, Math.max(0.06, h * 0.012), baseH + 0.03);
  addCyl(wrapMat, r * 0.97, r, Math.max(0.06, h * 0.012), baseH + wrapH - 0.03);
  const capZ = baseH + wrapH;
  // Thin white washer: outer < wrap radius so the navy wrap edge shows.
  const washer = new THREE.Mesh(new THREE.CylinderGeometry(r * 0.86, r * 0.72, insH, seg), insM);
  washer.rotation.x = Math.PI / 2;
  washer.position.z = capZ + insH / 2;
  washer.castShadow = washer.receiveShadow = true;
  grp.add(washer);
  // Crimp bead where the PVC shrink-wrap meets the metal can.
  addCyl(wrapMat, r * 1.015, r * 0.97, Math.max(0.07, h * 0.016), capZ - Math.max(0.04, h * 0.008));
  const crimp = new THREE.Mesh(new THREE.TorusGeometry(r * 0.97, r * 0.032, 8, Math.max(24, seg)), steelM);
  crimp.position.z = capZ + insH * 0.15;
  crimp.castShadow = true;
  grp.add(crimp);
  addCyl(steelM, r * 0.70, r * 0.70, capH, capZ + insH + capH / 2);
  // + terminal ring around the positive button.
  const vent = new THREE.Mesh(new THREE.TorusGeometry(r * 0.46, r * 0.055, 10, 32), steelM);
  vent.position.z = capZ + insH + capH + r * 0.02;
  vent.castShadow = true;
  grp.add(vent);
  addCyl(buttonM, r * 0.32, r * 0.28, r * 0.18, capZ + insH + capH + r * 0.09);
  if (!heatGlowTexture._tex) {
    const cv = document.createElement('canvas'); cv.width = cv.height = 256;
    const cg = cv.getContext('2d');
    const gr = cg.createRadialGradient(128, 128, 8, 128, 128, 128);
    gr.addColorStop(0.0, 'rgba(255, 248, 210, 1)');
    gr.addColorStop(0.16, 'rgba(255, 210, 90, 0.95)');
    gr.addColorStop(0.38, 'rgba(255, 110, 24, 0.75)');
    gr.addColorStop(0.68, 'rgba(255, 48, 8, 0.28)');
    gr.addColorStop(1.0, 'rgba(255, 16, 0, 0)');
    cg.fillStyle = gr; cg.fillRect(0, 0, 256, 256);
    const tex = new THREE.CanvasTexture(cv);
    tex.colorSpace = THREE.SRGBColorSpace;
    heatGlowTexture._tex = tex;
  }
  function makeHaloMat(gain) {
    const m = new THREE.MeshBasicMaterial({
      map: heatGlowTexture._tex, color: new THREE.Color(1.0, 0.45, 0.10),
      transparent: true, opacity: 0, depthWrite: false, depthTest: false,
      blending: THREE.AdditiveBlending, toneMapped: false,
    });
    m.userData.heatHalo = true;
    m.userData.haloGain = gain;
    extraMats.push(m);
    return m;
  }
  const haloZ = capZ + insH + capH + r * 0.20;
  const halo = new THREE.Mesh(new THREE.CircleGeometry(r * 1.55, 32), makeHaloMat(1.0));
  halo.position.z = haloZ; grp.add(halo);
  const haloOuter = new THREE.Mesh(new THREE.CircleGeometry(r * 2.55, 32), makeHaloMat(0.50));
  haloOuter.position.z = haloZ + r * 0.04; grp.add(haloOuter);
  const haloBloom = new THREE.Mesh(new THREE.CircleGeometry(r * 3.40, 32), makeHaloMat(0.26));
  haloBloom.position.z = haloZ + r * 0.08; grp.add(haloBloom);
  return grp;
}
function heatGlowTexture() { return heatGlowTexture._tex; }
function addCellHeatHalos(grp, extraMats, r, h) {
  if (!heatGlowTexture._tex) {
    const cv = document.createElement('canvas'); cv.width = cv.height = 256;
    const cg = cv.getContext('2d');
    const gr = cg.createRadialGradient(128, 128, 8, 128, 128, 128);
    gr.addColorStop(0.0, 'rgba(255, 248, 210, 1)');
    gr.addColorStop(0.16, 'rgba(255, 210, 90, 0.95)');
    gr.addColorStop(0.38, 'rgba(255, 110, 24, 0.75)');
    gr.addColorStop(0.68, 'rgba(255, 48, 8, 0.28)');
    gr.addColorStop(1.0, 'rgba(255, 16, 0, 0)');
    cg.fillStyle = gr; cg.fillRect(0, 0, 256, 256);
    const tex = new THREE.CanvasTexture(cv);
    tex.colorSpace = THREE.SRGBColorSpace;
    heatGlowTexture._tex = tex;
  }
  function makeHaloMat(gain) {
    const m = new THREE.MeshBasicMaterial({
      map: heatGlowTexture._tex, color: new THREE.Color(1.0, 0.45, 0.10),
      transparent: true, opacity: 0, depthWrite: false, depthTest: false,
      blending: THREE.AdditiveBlending, toneMapped: false,
    });
    m.userData.heatHalo = true;
    m.userData.haloGain = gain;
    extraMats.push(m);
    return m;
  }
  const haloZ = h + r * 0.12;
  const halo = new THREE.Mesh(new THREE.CircleGeometry(r * 1.55, 32), makeHaloMat(1.0));
  halo.position.z = haloZ; grp.add(halo);
  const haloOuter = new THREE.Mesh(new THREE.CircleGeometry(r * 2.55, 32), makeHaloMat(0.50));
  haloOuter.position.z = haloZ + r * 0.04; grp.add(haloOuter);
  const haloBloom = new THREE.Mesh(new THREE.CircleGeometry(r * 3.40, 32), makeHaloMat(0.26));
  haloBloom.position.z = haloZ + r * 0.08; grp.add(haloBloom);
}
function buildCellHolder(ps, _mat, extraMats, layout) {
  const grp = new THREE.Group();
  const plas = material({ color: [0.035, 0.036, 0.038], metal: 0.03, rough: 0.82, alpha: 1 }, {});
  const nick = material({ color: [0.72, 0.73, 0.75], metal: 0.88, rough: 0.28 }, {});
  plas.transparent = nick.transparent = false;
  plas.opacity = nick.opacity = 1;
  plas.depthWrite = nick.depthWrite = true;
  extraMats.push(plas, nick);
  const origin = ps.pos || [0, 0, 0];
  const cells = (layout || []).map(c => ({
    lx: c.pos[0] - origin[0],
    ly: c.pos[1] - origin[1],
    lz: c.pos[2] - origin[2],
    r: c.r || 0.9,
    h: c.h || 6.5,
  }));
  if (!cells.length) {
    const sz = (ps.geo && ps.geo.size) || [7.5, 6.3, 4];
    const frame = new THREE.Mesh(new THREE.BoxGeometry(sz[0], sz[1], 0.24), plas);
    frame.castShadow = frame.receiveShadow = true;
    grp.add(frame);
    return grp;
  }
  const plateH = 0.18;
  const pad = (cells[0].r || 0.9) + 0.38;
  function addPlate(z, layerCells) {
    const xs = layerCells.map(c => c.lx), ys = layerCells.map(c => c.ly);
    const minX = Math.min(...xs) - pad, maxX = Math.max(...xs) + pad;
    const minY = Math.min(...ys) - pad, maxY = Math.max(...ys) + pad;
    const shape = new THREE.Shape();
    shape.moveTo(minX, minY); shape.lineTo(maxX, minY); shape.lineTo(maxX, maxY); shape.lineTo(minX, maxY); shape.closePath();
    for (const c of layerCells) {
      const hole = new THREE.Path();
      hole.absarc(c.lx, c.ly, c.r + 0.03, 0, Math.PI * 2, true);
      shape.holes.push(hole);
    }
    const geo = new THREE.ExtrudeGeometry(shape, {
      depth: plateH, bevelEnabled: true, bevelSize: 0.04, bevelThickness: 0.03,
      bevelSegments: 2, curveSegments: 22,
    });
    const m = new THREE.Mesh(geo, plas);
    m.position.z = z - plateH * 0.5;
    m.castShadow = m.receiveShadow = true;
    grp.add(m);
  }
  const slots = new Map();
  const slotKey = (z) => Math.round(z * 40) / 40;
  function addSlot(z, c) {
    const k = slotKey(z);
    if (!slots.has(k)) slots.set(k, []);
    slots.get(k).push(c);
  }
  for (const c of cells) {
    addSlot(c.lz, c);
    addSlot(c.lz + c.h, c);
  }
  for (const [k, layerCells] of slots) addPlate(Number(k), layerCells);
  const allX = cells.map(c => c.lx), allY = cells.map(c => c.ly);
  const allZ0 = Math.min(...cells.map(c => c.lz));
  const allZ1 = Math.max(...cells.map(c => c.lz + c.h));
  const cx0 = Math.min(...allX) - pad + 0.12, cx1 = Math.max(...allX) + pad - 0.12;
  const cy0 = Math.min(...allY) - pad + 0.12, cy1 = Math.max(...allY) + pad - 0.12;
  const postH = allZ1 - allZ0 + plateH;
  const postZ = (allZ0 + allZ1) / 2;
  for (const [px, py] of [[cx0, cy0], [cx0, cy1], [cx1, cy0], [cx1, cy1]]) {
    const post = new THREE.Mesh(new THREE.BoxGeometry(0.22, 0.22, postH), plas);
    post.position.set(px, py, postZ);
    post.castShadow = post.receiveShadow = true;
    grp.add(post);
  }
  const layers = new Map();
  for (const c of cells) {
    const k = slotKey(c.lz);
    if (!layers.has(k)) layers.set(k, []);
    layers.get(k).push(c);
  }
  for (const layerCells of layers.values()) {
    // Contact: sit the busbar on the cell-body top (0.3 mm = 0.03 units).
    const barH = 0.045;
    const topZ = Math.max(...layerCells.map(c => c.lz + c.h));
    const rows = new Map();
    for (const c of layerCells) {
      const yk = Math.round(c.ly * 40) / 40;
      if (!rows.has(yk)) rows.set(yk, []);
      rows.get(yk).push(c);
    }
    for (const row of rows.values()) {
      const xs = row.map(c => c.lx);
      const minX = Math.min(...xs) - 0.12, maxX = Math.max(...xs) + 0.12;
      const bar = new THREE.Mesh(new THREE.BoxGeometry(Math.max(0.4, maxX - minX), 0.30, barH), nick);
      bar.position.set((minX + maxX) / 2, row[0].ly, topZ + barH / 2);
      bar.castShadow = true;
      bar.userData.attached = 'cell_tops';
      grp.add(bar);
      for (const c of row) {
        const spotH = 0.04;
        const spot = new THREE.Mesh(new THREE.CylinderGeometry(0.13, 0.13, spotH, 12), nick);
        spot.rotation.x = Math.PI / 2;
        spot.position.set(c.lx - bar.position.x, c.ly - bar.position.y, barH / 2 + spotH / 2);
        bar.add(spot);
      }
    }
  }
  return grp;
}
function mesh(spec, mat, extraMats) {
  extraMats = extraMats || [];
  if (isLiIonCell(spec)) return buildLiIonCell(spec, mat, extraMats);
  if (spec.geo && spec.geo.type === 'cell_holder') return buildCellHolder(spec, mat, extraMats, spec.geo.cells || []);
  if (isPcbPart(spec)) {
    const g = spec.geo || {};
    return buildNamedPart({ ...spec, geo: { ...g, type: 'pcb' }, color: spec.color && (0.2126 * spec.color[0] + 0.7152 * spec.color[1] + 0.0722 * spec.color[2]) < 0.28 ? spec.color : [0.045, 0.16, 0.07] }, mat, extraMats);
  }
  const named = spec.geo ? buildNamedPart(spec, mat, extraMats) : null;
  if (named) return named;
  if (spec.geo.type === 'array') {
    const grp = new THREE.Group(), g = spec.geo, sub = geometry(g.geo);
    for (let k = 0; k < g.count; k++) { const a = 2 * Math.PI * k / g.count + (g.phase ?? 0) * D, o = new THREE.Mesh(sub, mat);
      o.position.set(g.radius * Math.cos(a), g.radius * Math.sin(a), g.z ?? 0); o.rotation.z = a; o.castShadow = o.receiveShadow = true; grp.add(o); }
    return grp;
  }
  const o = new THREE.Mesh(geometry(spec.geo), mat); o.castShadow = o.receiveShadow = true; return o;
}
const clamp01 = (x) => Math.max(0, Math.min(1, x));
const backOut = (x, s) => { const c = s + 1; return 1 + c * Math.pow(x - 1, 3) + s * Math.pow(x - 1, 2); };
const smooth = (x) => x * x * (3 - 2 * x);
const burst = (x) => 1 - Math.pow(1 - x, 3);   // fast start, soft stop


function facingCellLayer(recs, view) {
  const cells = recs.filter(r => /^cell\d+$/i.test(r.name || '') && r.center);
  if (cells.length < 4) return recs;
  const ax = (Math.abs(view.z) >= Math.abs(view.x) && Math.abs(view.z) >= Math.abs(view.y)) ? 'z'
    : (Math.abs(view.y) >= Math.abs(view.x) ? 'y' : 'x');
  const sign = view[ax] < 0 ? 1 : -1;
  let best = -Infinity;
  const scored = cells.map(r => {
    const s = sign * r.center[ax];
    if (s > best) best = s;
    return { r, s };
  });
  const layer = new Set(scored.filter(x => best - x.s < 1.2).map(x => x.r.name));
  if (layer.size < 2) return recs;
  return recs.filter(r => !/^cell\d+$/i.test(r.name || '') || layer.has(r.name));
}

function remapBuriedCellHeat(p, parts) {
  const cells = parts.filter(q => /^cell\d+$/i.test((q.ps && q.ps.name) || '') && q.pos);
  if (cells.length < 4) return;
  const toTop = {};
  for (const q of cells) {
    const col = cells.filter(o => Math.abs(o.pos[0] - q.pos[0]) < 0.4 && Math.abs(o.pos[1] - q.pos[1]) < 0.4);
    const top = col.slice().sort((a, b) => b.pos[2] - a.pos[2])[0] || q;
    toTop[q.ps.name] = top.ps.name;
  }
  const rewrite = (names) => {
    if (!Array.isArray(names)) return names;
    const out = [];
    for (const n of names) {
      const nn = toTop[n] || n;
      if (!out.includes(nn)) out.push(nn);
    }
    return out;
  };
  const heatSrc = new Set();
  for (const a of (p.actions || [])) {
    if (!a.emit) continue;
    for (const n of (a.parts || [])) if (toTop[n]) heatSrc.add(n);
  }
  for (const a of (p.actions || [])) {
    if (!a.emit || !Array.isArray(a.parts) || !a.parts.some(n => toTop[n])) continue;
    a.parts = rewrite(a.parts);
  }
  const fp = p.focus_parts;
  if (Array.isArray(fp)) {
    p.focus_parts = fp.map(k => {
      let u, list;
      if (Array.isArray(k)) { u = k[0]; list = k[1]; }
      else if (k && typeof k === 'object') { list = k.parts; u = k.u; }
      else return k;
      if (!Array.isArray(list) || list.length > 3) return k;
      if (!list.some(n => heatSrc.has(n))) return k;
      const next = rewrite(list);
      if (Array.isArray(k)) return [u, next];
      return { ...k, parts: next };
    });
  }
}

// AUTO-FRAMING — kept as a fallback for camera_rules===false / scale_view.
// The house path uses ensureBlockFrames / applyBlockFrame: one pose per
// angle block from the union of assembled + exploded + slid states.
const SAFE_X0 = 0.08, SAFE_X1 = 0.92, SAFE_Y0 = 0.08, SAFE_Y1 = 0.64;
const FILL_LO = 1.14, FILL_HI = 1.32, FILL_AIM = 1.20;
const ENGINE_REV = 'hook-loop-heat-v5-push-scale';
const CAPTION_TOP = 1282 / 1920;          // caption band starts at y 1282 of 1920
const CAPTION_MARGIN = 24 / 1920;         // keep product this far above the band
const CAPTION_FIT = CAPTION_TOP - CAPTION_MARGIN;
const FILL_START_MIN = 0.68;              // encoded floor 0.65 + margin
const FILL_START_AIM = 0.72;              // framed pose is the push-in START
const FILL_END_MAX = 0.98;
const VISIBLE_OPACITY = 0.05;             // parts above this must fit or hide
const PACK_HEIGHT_FILL = 0.725;           // of the area above the caption band
const CUT_SCALE_CLAMP = 1.45;             // autoframe cap; encoded QA is 1.50
const TARGET_NDC_Y = 1 - (SAFE_Y0 + SAFE_Y1);   // safe-box centre → NDC y = +0.28

// Optional self-fix params (tools/episode_fix_rules.py). Absent -> house
// defaults, so existing shots keep their pixels. Each is clamped here too so
// a bad storyboard value cannot push the framer outside the safe band.
const clampNum = (v, lo, hi, dflt) => {
  const x = Number(v);
  return Number.isFinite(x) ? Math.max(lo, Math.min(hi, x)) : dflt;
};
function fillAimOf(p) { return clampNum(p && p.fill_aim, 0.62, 0.82, FILL_START_AIM); }
function framerDistScaleOf(p) { return clampNum(p && p.framer_dist_scale, 0.82, 1.28, 1); }
function targetLiftOf(p) { return clampNum(p && p.target_lift, 0, 0.12, 0); }
function heatEmitScaleOf(p) { return clampNum(p && p.heat_emit_scale, 0.7, 1.8, 1); }
// Self-fix: per-shot push-in distance scale (start pose stays framed: t=0 is
// unchanged; a smaller push only moves the end pose outward, so the safe-area
// solve at the push end still holds). Never zero: still a one-way push.
function pushScaleOf(p) { return clampNum(p && p.push_scale, 0.15, 1.0, 1.0); }

function heatLightScaleOf(p) { return clampNum(p && p.heat_light_scale, 0.2, 1.0, 1); }

function resolveFocusNames(spec, u) {
  if (spec == null) return null;
  if (!Array.isArray(spec) || !spec.length) return null;
  if (typeof spec[0] === 'string') return spec;
  let names = null, best = -Infinity;
  for (const k of spec) {
    let tu, list;
    if (Array.isArray(k)) { tu = k[0]; list = k[1]; }
    else if (k && typeof k === 'object') {
      tu = (k.u != null) ? k.u : k.u0;
      list = k.parts;
      if (k.u1 != null && u >= k.u1 - 1e-9) continue;
    } else continue;
    if (!(tu >= 0 || tu < 0) && tu !== 0) continue;
    if (u + 1e-9 >= tu && tu >= best) { best = tu; names = list; }
  }
  return names;
}

function collectWorldPoints(recs) {
  const pts = [];
  const tmp = new THREE.Vector3();
  for (const r of recs) {
    const before = pts.length;
    const holder = r.q && r.q.holder;
    if (holder) {
      holder.updateWorldMatrix(true, true);
      holder.traverse(o => {
        const mats = [].concat(o.material || []);
        if (mats.some(m => m && m.userData && m.userData.heatHalo)) return;
        if (o.userData && (o.userData.annotation || o.userData.decoration)) return;
        const pos = o.geometry && o.geometry.attributes && o.geometry.attributes.position;
        if (!pos || !o.matrixWorld) return;
        const step = Math.max(1, Math.floor(pos.count / 80));
        for (let i = 0; i < pos.count; i += step) {
          pts.push(tmp.fromBufferAttribute(pos, i).applyMatrix4(o.matrixWorld).clone());
        }
      });
    }
    // AABB corners overestimate rotated packs and a close camera; only use
    // them when the mesh had no sampleable vertices.
    if (before === pts.length && r.min && r.max && !(r.min.x === r.max.x && r.min.y === r.max.y && r.min.z === r.max.z)) {
      const mn = r.min, mx = r.max;
      for (let i = 0; i < 8; i++) {
        pts.push(new THREE.Vector3(i & 1 ? mx.x : mn.x, i & 2 ? mx.y : mn.y, i & 4 ? mx.z : mn.z));
      }
    }
  }
  return pts;
}

function alignedUpForTop(view, pts, p) {
  // Image-up on a top shot is the product's front/back axis so a
  // rectangular module reads as a rectangle, not a diamond. World-XY
  // covariance would snap to *world* 0/90 and ignore root yaw.
  return camUpForAngle('top', view, planFrame(p), p).toArray();
}

function applyAutoFrame(S, parts, p, u, extras) {
  if (!S || !S.camera || p.auto_frame === false || p.mask_pass || p.scale_view) return;
  const W = S.W || 1080, H = S.H || 1920;
  const cam = S.camera;
  const aspect = W / H;
  if (!(cam.aspect > 0) || Math.abs(cam.aspect - aspect) > 1e-4) {
    cam.aspect = aspect;
  }
  if (typeof cam.clearViewOffset === 'function') cam.clearViewOffset();
  cam.updateProjectionMatrix();

  const vis = [];
  const opaque = [];
  const _box = new THREE.Box3();
  for (const q of parts) {
    if (!q.holder || q.holder.visible === false) continue;
    let op = 0;
    (q.mats || []).forEach(m => { if (m && m.opacity > op) op = m.opacity; });
    if (op <= VISIBLE_OPACITY) continue;
    q.holder.updateWorldMatrix(true, true);
    _box.setFromObject(q.holder, true);
    if (_box.isEmpty()) continue;
    const rec = { q, op, name: q.ps && q.ps.name, min: _box.min.clone(), max: _box.max.clone(),
      center: _box.getCenter(new THREE.Vector3()) };
    vis.push(rec);
    if (op >= 0.50) opaque.push(rec);
  }
  for (const e of (extras || [])) {
    if (!e || !e.o || e.o.visible === false) continue;
    let op = 0;
    (e.mats || (e.m ? [e.m] : [])).forEach(m => { if (m && m.opacity > op) op = m.opacity; });
    if (op <= VISIBLE_OPACITY) continue;
    e.o.updateWorldMatrix(true, true);
    _box.setFromObject(e.o, true);
    if (_box.isEmpty()) continue;
    vis.push({ q: { holder: e.o }, op, name: (e.x && e.x.type) || 'extra',
      min: _box.min.clone(), max: _box.max.clone(),
      center: _box.getCenter(new THREE.Vector3()) });
  }
  if (!vis.length) return;

  // Named focus_parts isolate: the focus part fills the frame (BMS board,
  // not the whole ghosted pack). Ghosted siblings may clip; they stay in
  // view only when doing so would not shrink the focus below ~60%.
  const beat = p._cam_beat;
  const beatFocus = beat && beat.focus;
  const closeup = !!(beat && beat.closeup);
  // Non-close-up shots in an angle block share block_frame so consecutive
  // cuts keep the same cluster in view (all focus cells, not a subset).
  const want = (closeup && Array.isArray(beatFocus) && beatFocus.length) ? beatFocus
    : (beat && Array.isArray(beat.block_frame) && beat.block_frame.length) ? beat.block_frame
    : (Array.isArray(beatFocus) && beatFocus.length) ? beatFocus
    : resolveFocusNames(p.focus_parts, u == null ? 0 : u);
  let foc = vis;
  let isolating = false;
  if (Array.isArray(want) && want.length) {
    const allow = new Set(want);
    const named = vis.filter(r => allow.has(r.name));
    if (named.length) { foc = named; isolating = true; }
  }
  const viewDir = new THREE.Vector3();
  if (beat && Array.isArray(beat.view) && beat.view.length >= 3) viewDir.set(...beat.view);
  else cam.getWorldDirection(viewDir);
  if (viewDir.lengthSq() < 1e-8) viewDir.set(0, -1, 0);
  viewDir.normalize();
  foc = facingCellLayer(foc, viewDir);
  // Seated module shots: the tray is part of the visible subject.
  // Framing cells alone lets the holder overshoot the safe box
  // (encoded fill > 1.0) and inflates the cut into a cell close-up.
  if (!closeup) {
    for (const r of vis) {
      const n = String(r.name || '');
      const typ = (r.q && r.q.ps && ((r.q.ps.geo && r.q.ps.geo.type) || r.q.ps.type)) || '';
      if (/^(tray|holder|rack)$/i.test(n) || /cell_holder|holder|tray/i.test(String(typ))) {
        if (!foc.includes(r)) foc.push(r);
      }
    }
  }
  // PCM close-up: keep the board seated on the cell stack (do not frame
  // the board alone in a cream void).
  const pcbFocus = Array.isArray(beatFocus) && beatFocus.some(n => /^(pcm|bms|pcb)$/i.test(n || ''));
  if (closeup && pcbFocus) {
    for (const r of vis) {
      const n = String(r.name || '');
      if (/^cell\d+$/i.test(n) || n === 'tray') {
        if (!foc.includes(r)) foc.push(r);
      }
    }
    foc = facingCellLayer(foc, viewDir);
  }

  const focPts = collectWorldPoints(foc);
  const visPts = collectWorldPoints(vis);
  const shellPts = collectWorldPoints(vis.filter(r =>
    /^(housing|foot|handle|latch|shell|top_deck)$/i.test(r.name || '')
    || /^(handle)/i.test(r.name || '')));
  const pts = focPts.length ? focPts : visPts;
  if (!pts.length) return;

  // BBox of every focus rec. Look-at is biased toward the camera-facing
  // face so cap-dominated mass does not walk during the 12% push-in.
  const center = new THREE.Vector3();
  const focBox = new THREE.Box3();
  let haveBox = false;
  for (const r of foc) {
    if (r.min && r.max) {
      if (!haveBox) { focBox.min.copy(r.min); focBox.max.copy(r.max); haveBox = true; }
      else { focBox.union(new THREE.Box3(r.min, r.max)); }
    }
  }

  let fillLo = FILL_START_MIN, fillAim = fillAimOf(p), fillHi = fillAimOf(p);
  // The framed pose is the START of the push-in. Aim just above the
  // 0.65 floor so the opening frame passes, then only move closer.
  // Front assembled pack: center in the area above captions and fill
  // 70-75% of that height so the hook and shot 2 share one framing rule.
  const angleName = (beat && beat.angle) || 'front';
  const cellFocus = Array.isArray(beatFocus) && beatFocus.some(n => /^cell/i.test(n || ''));
  const frontPack = (angleName === 'front') && !closeup && !pcbFocus && !cellFocus;
  const topCell = !!(angleName === 'top' && cellFocus && !pcbFocus);
  const endZoom = topCell ? (1 + CAM_PUSH * 1.45) : 1;
  if (topCell) {
    // Normalized, axis-aligned module: aim the same 0.72 start fill as
    // other isolate beats so the encoded floor (0.65) has margin.
    fillLo = FILL_START_MIN;
    fillAim = fillAimOf(p);
    fillHi = fillAimOf(p);
  }
  if (frontPack) {
    const packFill = (PACK_HEIGHT_FILL * CAPTION_TOP) / Math.max(SAFE_Y1 - SAFE_Y0, 1e-6);
    fillLo = packFill - 0.05;
    fillAim = packFill;
    fillHi = packFill + 0.05;
  }

  const view = viewDir;

  if (haveBox && !focBox.isEmpty()) {
    focBox.getCenter(center);
    const size = new THREE.Vector3();
    focBox.getSize(size);
    const halfAlong = 0.5 * (Math.abs(view.x) * size.x + Math.abs(view.y) * size.y + Math.abs(view.z) * size.z);
    center.addScaledVector(view, -halfAlong * 0.45);
  } else { pts.forEach(pt => center.add(pt)); center.multiplyScalar(1 / pts.length); }

  // One look-at per angle block. Re-aiming at the PCM (or a cell subset)
  // pitched the top-down camera and read as a second, angled excursion.
  if (p && beat) {
    if (p._block_angle !== angleName) {
      p._block_look = null;
      p._block_angle = angleName;
    }
    if (p._block_look && p._block_look.length >= 3) {
      center.fromArray(p._block_look);
    } else {
      p._block_look = center.toArray();
    }
    if (isLookingDown(view, planFrame(p))) {
      if (!p._block_up || p._block_angle !== angleName) {
        const upPts = (shellPts && shellPts.length >= 8) ? shellPts
          : ((visPts && visPts.length >= 8) ? visPts : pts);
        p._block_up = alignedUpForTop(view, upPts, p);
      }
    } else {
      p._block_up = null;
    }
  }

  const worldUp = new THREE.Vector3(0, 0, 1);
  if (Math.abs(view.dot(worldUp)) > 0.72) {
    worldUp.set(0, 1, 0);
    if (Math.abs(view.dot(worldUp)) > 0.72) worldUp.set(1, 0, 0);
  }
  const right0 = new THREE.Vector3().crossVectors(view, worldUp);
  if (right0.lengthSq() < 1e-10) right0.set(1, 0, 0);
  right0.normalize();
  const camUp0 = new THREE.Vector3().crossVectors(right0, view).normalize();

  // Distance so every focus point sits in front of the near plane.
  const near = Math.max(0.02, cam.near || 0.05);
  let minDist = near * 8;
  let maxAbsX = 0, maxAbsY = 0;
  for (const pt of pts) {
    const rel = pt.clone().sub(center);
    const along = rel.dot(view);             // + in front of the look-at
    minDist = Math.max(minDist, near * 6 - along);
    maxAbsX = Math.max(maxAbsX, Math.abs(rel.dot(right0)));
    maxAbsY = Math.max(maxAbsY, Math.abs(rel.dot(camUp0)));
  }
  const fov0 = ((cam.fov > 1 ? cam.fov : 40) * Math.PI) / 180;
  const tanV = Math.tan(fov0 / 2);
  const tanH = tanV * aspect;
  // Size-based start: fill the safe box on the dominant axis at ~FILL_AIM.
  const safeNdcW = (SAFE_X1 - SAFE_X0) * 2;          // 1.68
  const safeNdcH = (SAFE_Y1 - SAFE_Y0) * 2;          // 1.12
  const need = Math.max(
    maxAbsX / Math.max(1e-6, tanH * fillAim * (safeNdcW / 2)),
    maxAbsY / Math.max(1e-6, tanV * fillAim * (safeNdcH / 2)),
    minDist);
  let dist = Math.max(minDist, need);
  // Do not honor a farther authored camera: that left modules at ~35% of
  // frame width. Fill of the safe box (0.70-0.80) always wins.

  const viewP = new THREE.Vector3();
  const safe = { x0: SAFE_X0 * W, x1: SAFE_X1 * W, y0: SAFE_Y0 * H, y1: SAFE_Y1 * H };
  const safeCx = (safe.x0 + safe.x1) * 0.5;
  const safeCy = (safe.y0 + safe.y1) * 0.5;
  const safeW = safe.x1 - safe.x0;
  const safeH = safe.y1 - safe.y0;

  function place(d, tgt) {
    const lookingDown = isLookingDown(view, planFrame(p));
    const topUp = (p && Array.isArray(p._block_up) && p._block_up.length >= 3)
      ? new THREE.Vector3().fromArray(p._block_up)
      : new THREE.Vector3(0, 1, 0);
    cam.up.copy(lookingDown ? topUp : worldUp);
    cam.position.copy(tgt).addScaledVector(view, -d);
    cam.lookAt(tgt);
    const fov = ((cam.fov > 1 ? cam.fov : 40) * Math.PI) / 180;
    // A post-lookAt pitch on a top-down camera turns the pack into a
    // parallelogram and reads as an orbit. Shift in-plane instead.
    if (!lookingDown) cam.rotateX(-Math.atan(TARGET_NDC_Y * Math.tan(fov / 2)));
    cam.zoom = endZoom;
    cam.updateProjectionMatrix();
    cam.updateMatrixWorld(true);
  }

  function projectPts(list) {
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity, visN = 0, behind = 0;
    const inv = cam.matrixWorldInverse;
    const nearZ = near;
    for (const pt of list) {
      viewP.copy(pt).applyMatrix4(inv);
      const depth = -viewP.z;
      if (!(depth > nearZ) || !isFinite(depth)) { behind += 1; continue; }
      viewP.copy(pt).project(cam);
      if (!isFinite(viewP.x) || !isFinite(viewP.y)) { behind += 1; continue; }
      const x = (viewP.x * 0.5 + 0.5) * W;
      const y = (-viewP.y * 0.5 + 0.5) * H;
      if (x < x0) x0 = x; if (y < y0) y0 = y;
      if (x > x1) x1 = x; if (y > y1) y1 = y;
      visN += 1;
    }
    return { x0, y0, x1, y1, w: x1 - x0, h: y1 - y0, visN, behind };
  }

  for (let iter = 0; iter < 12; iter++) {
    place(dist, center);
    const pr = projectPts(pts);
    if (pr.behind > 0 && pr.behind >= (pr.visN || 0)) {
      dist = Math.min(400, Math.max(minDist, dist) * 1.22);
      continue;
    }
    if (pr.behind > 0) {
      dist = Math.min(400, dist * (1 + 0.12 * pr.behind / Math.max(1, pr.behind + pr.visN)));
    }
    if (!(pr.w > 0.5 && pr.h > 0.5) || !pr.visN) {
      dist = Math.min(400, dist * 1.18);
      continue;
    }

    // Recenter: shift the look-at in the camera plane so the 2D bbox sits
    // on the safe-box centre (not just the 3D centroid, which is off-axis
    // for exploded / isolated parts).
    const camRight = new THREE.Vector3().setFromMatrixColumn(cam.matrixWorld, 0).normalize();
    const camUp = new THREE.Vector3().setFromMatrixColumn(cam.matrixWorld, 1).normalize();
    const fov = ((cam.fov > 1 ? cam.fov : 40) * Math.PI) / 180;
    const halfH = dist * Math.tan(fov / 2);
    const halfW = halfH * aspect;
    const bx = (pr.x0 + pr.x1) * 0.5, by = (pr.y0 + pr.y1) * 0.5;
    // Extra height belongs in the caption band, not off the top of the frame.
    // Front pack shots center in the area above the caption band instead.
    const packCy = CAPTION_TOP * 0.5 * H;
    const targetCy = frontPack ? packCy : ((pr.h > safeH) ? (safe.y0 + pr.h * 0.5) : safeCy);
    center.addScaledVector(camRight, ((bx - safeCx) / W) * 2 * halfW);
    center.addScaledVector(camUp, -((by - targetCy) / H) * 2 * halfH);

    const fill = Math.max(pr.w / safeW, pr.h / safeH);
    let scale = 1;
    if (fill > fillHi) scale = fill / fillAim;
    else if (fill < fillLo) scale = fill / fillAim;
    const overflowW = Math.max(0, safe.x0 - pr.x0, pr.x1 - safe.x1);
    const overflowH = Math.max(0, safe.y0 - pr.y0, pr.y1 - CAPTION_FIT * H);
    if (overflowW > 0 || overflowH > 0) {
      const extraW = pr.w + 2 * overflowW;
      const extraH = pr.h + 2 * overflowH;
      scale = Math.max(scale, extraW / Math.max(pr.w, 1), extraH / Math.max(pr.h, 1));
    }
    // Keep the rendered silhouette off the frame edges (rack_hold was
    // touching x=0 even when the safe-box fill target was legal).
    const edgePad = 0.10 * W;
    const edgeHit = Math.max(0, edgePad - pr.x0, pr.x1 - (W - edgePad));
    if (edgeHit > 0) {
      scale = Math.max(scale, (pr.w + 2 * edgeHit) / Math.max(pr.w, 1));
    }
    // Ghosted housing is not in the tray focus box but still renders.
    // Keep those visible shells off the frame sides (rack_hold).
    // Do not use every vis part — exploded fly-aways may leave the frame.
    if (shellPts.length) {
      const vr = projectPts(shellPts);
      const visEdge = Math.max(0, edgePad - vr.x0, vr.x1 - (W - edgePad));
      if (visEdge > 0 && vr.w > 0.5) {
        scale = Math.max(scale, (vr.w + 2 * visEdge) / Math.max(vr.w, 1));
      }
    }
    // Keep other visible parts from leaving the frame (hard crop), but never
    // shrink the focus below ~60% to do so — faint ghost context can clip.
    // Isolate zoom frames only the focus part; hidden/context siblings must
    // not pull the camera back.
    if (!isolating && visPts.length && visPts !== pts) {
      const vr = projectPts(visPts);
      if (vr.visN && (vr.x0 < 0 || vr.y0 < 0 || vr.x1 > W || vr.y1 > H)) {
        const extraW = vr.w + 2 * Math.max(0, -vr.x0, vr.x1 - W);
        const extraH = vr.h + 2 * Math.max(0, -vr.y0, vr.y1 - H);
        const visScale = Math.max(extraW / Math.max(vr.w, 1), extraH / Math.max(vr.h, 1));
        // Never shrink the hero fill just to keep exploded ghosts on-frame.
        const floor = (fill / visScale) >= fillLo ? visScale : 1;
        scale = Math.max(scale, floor);
      }
    }
    if (pr.behind > 0) scale = Math.max(scale, 1.08);
    if (Math.abs(scale - 1) < 0.012 && overflowW <= 0.5 && overflowH <= 0.5) break;
    dist = Math.max(minDist, Math.min(400, dist * scale));
  }
  // Final containment: never leave the focus outside the safe box, even if
  // a late recentre would have changed overflow after the last scale step.
  for (let guard = 0; guard < 8; guard++) {
    place(dist, center);
    const pr = projectPts(pts);
    if (!(pr.w > 0.5 && pr.h > 0.5) || !pr.visN) {
      dist = Math.min(400, Math.max(minDist, dist) * 1.15);
      continue;
    }
    const overflowW = Math.max(0, safe.x0 - pr.x0, pr.x1 - safe.x1);
    const overflowH = Math.max(0, safe.y0 - pr.y0, pr.y1 - CAPTION_FIT * H);
    const edgePad = 0.10 * W;
    const edgeHit = Math.max(0, edgePad - pr.x0, pr.x1 - (W - edgePad));
    let visEdge = 0;
    if (shellPts.length) {
      const vr = projectPts(shellPts);
      visEdge = Math.max(0, edgePad - vr.x0, vr.x1 - (W - edgePad));
    }
    if (overflowW <= 0.5 && overflowH <= 0.5 && edgeHit <= 0.5 && visEdge <= 0.5 && pr.behind === 0) break;
    const extraW = pr.w + 2 * overflowW;
    const extraH = pr.h + 2 * overflowH;
    const scale = Math.max(1.06, extraW / Math.max(pr.w, 1), extraH / Math.max(pr.h, 1),
      (pr.w + 2 * edgeHit) / Math.max(pr.w, 1),
      visEdge > 0 ? (pr.w + 2 * visEdge) / Math.max(pr.w, 1) : 1);
    dist = Math.max(minDist, Math.min(400, dist * scale));
  }
  // Full visible silhouette (ghosts included) must stay above y=1282
  // and inside the side gutters. Focus-only fitting left faded cells
  // sitting in the caption band.
  if (visPts.length) {
    for (let guard = 0; guard < 6; guard++) {
      place(dist, center);
      const vr = projectPts(visPts);
      if (!(vr.w > 0.5 && vr.h > 0.5) || !vr.visN) break;
      const capY = CAPTION_FIT * H;
      const camUp = new THREE.Vector3().setFromMatrixColumn(cam.matrixWorld, 1).normalize();
      const fov = ((cam.fov > 1 ? cam.fov : 40) * Math.PI) / 180;
      const halfH = dist * Math.tan(fov / 2);
      if (vr.y1 > capY + 0.5) {
        center.addScaledVector(camUp, ((vr.y1 - capY) / H) * 2 * halfH);
      }
      const side = Math.max(0, safe.x0 - vr.x0, vr.x1 - safe.x1);
      const capHit = Math.max(0, vr.y1 - capY);
      const topHit = Math.max(0, safe.y0 - vr.y0);
      if (side <= 0.5 && capHit <= 0.5 && topHit <= 0.5) break;
      const extraW = vr.w + 2 * side;
      const extraH = vr.h + 2 * capHit + 2 * topHit;
      const scale = Math.max(1.04, extraW / Math.max(vr.w, 1), extraH / Math.max(vr.h, 1));
      dist = Math.max(minDist, Math.min(400, dist * scale));
    }
  }
  place(dist, center);
  if (p) {
    const beat = p._cam_beat;
    const focusN = (beat && Array.isArray(beat.focus)) ? beat.focus : [];
    const pcbFocus = focusN.some(n => /^(pcm|bms|pcb)$/i.test(n || ''));
    // A tight autoframe fills the content box with dest-over cell/tray
    // ghosts (pcm_hold haze 26%+). Pull back so the module occupies less
    // of the safe box; layout then stays a connected ghost throughout.
    if (pcbFocus) {
      dist *= 1.11;
      place(dist, center);
    }
    // Clamp this shot's start/end silhouette against the previous and next
    // same-angle beats so an encoded cut cannot jump more than ~1.45x
    // (QA threshold is 1.50). Neighbors are re-framed with the clamp
    // skipped so we compare unclamped poses and meet in the middle.
    if (!p._skipCutClamp && p._cam_plan && beat && Array.isArray(p._cam_plan.beats)) {
      const beats = p._cam_plan.beats;
      const prevB = beats[beat.idx - 1];
      const nextB = beats[beat.idx + 1];
      function screenScale(list) {
        const pr = projectPts(list && list.length ? list : pts);
        if (!(pr.w > 0.5 && pr.h > 0.5) || !pr.visN) return null;
        return Math.max(pr.w / W, pr.h / H);
      }
      function scaleNow() {
        const a = screenScale(pts);
        const b = visPts.length ? screenScale(visPts) : null;
        const vals = [a, b].filter(v => v != null && v > 0);
        return vals.length ? Math.max(...vals) : null;
      }
      function scalesAt(b, framedDist, framedCenter) {
        const focusN = (b && Array.isArray(b.focus)) ? b.focus : [];
        const pcb = focusN.some(n => /^(pcm|bms|pcb)$/i.test(n || ''));
        const cellish = focusN.some(n => /^cell/i.test(n || ''));
        const topCell = !!(b && b.angle === 'top' && cellish && !pcb);
        const dollyK = topCell ? 0.28 : 1;
        const resets = beatResetsPush(beats, b);
        function atT(tShot) {
          const t = resets ? tShot : 1;
          const d = framedDist * (1 - CAM_PUSH * t * dollyK);
          place(d, framedCenter);
          const prevZoom = cam.zoom || 1;
          if (topCell) {
            cam.zoom = 1 + CAM_PUSH * 1.45 * Math.pow(tShot, 0.4);
            cam.updateProjectionMatrix();
          }
          const sc = scaleNow();
          cam.zoom = prevZoom;
          cam.updateProjectionMatrix();
          return sc;
        }
        const start = atT(0);
        const end = atT(1);
        place(framedDist, framedCenter);
        return { start, end };
      }
      function frameNeighbor(nb) {
        if (!nb || (nb.angle || 'front') !== (beat.angle || 'front')) return null;
        const savedLook = p._cam_look;
        const savedBox = p._cam_focus_box;
        const savedBeat = p._cam_beat;
        p._skipCutClamp = true;
        p._cam_beat = nb;
        const viewN = (nb.view && nb.view.length >= 3)
          ? new THREE.Vector3(...nb.view) : view.clone();
        const c0 = new THREE.Vector3(...((p._cam_plan && p._cam_plan.center) || [0, 0, 0]));
        cam.up.set(0, 0, 1);
        cam.position.copy(c0).addScaledVector(viewN, -8);
        cam.lookAt(c0);
        cam.updateMatrixWorld(true);
        applyAutoFrame(S, parts, p, (nb.u0 + nb.u1) * 0.5, extras);
        const lookN = new THREE.Vector3(...(p._cam_look || c0.toArray()));
        const dN = cam.position.distanceTo(lookN);
        const sc = (dN > 1e-4) ? scalesAt(nb, dN, lookN) : null;
        p._cam_beat = savedBeat;
        p._cam_look = savedLook;
        p._cam_focus_box = savedBox;
        p._skipCutClamp = false;
        return sc;
      }
      const self = scalesAt(beat, dist, center);
      let lo = 0, hi = Infinity;
      if (self && self.start > 0 && self.end > 0) {
        const prevS = frameNeighbor(prevB);
        if (prevS && prevS.end > 0) {
          lo = Math.max(lo, prevS.end / CUT_SCALE_CLAMP);
          hi = Math.min(hi, prevS.end * CUT_SCALE_CLAMP);
        }
        const nextS = frameNeighbor(nextB);
        if (nextS && nextS.start > 0) {
          const pf = self.end / self.start;
          lo = Math.max(lo, (nextS.start / CUT_SCALE_CLAMP) / Math.max(pf, 1e-6));
          hi = Math.min(hi, (nextS.start * CUT_SCALE_CLAMP) / Math.max(pf, 1e-6));
        }
        let want = self.start;
        if (want < lo) want = lo;
        else if (want > hi) want = hi;
        if (want > 0 && Math.abs(want / self.start - 1) > 0.012) {
          dist = Math.max(minDist, Math.min(400, dist * (self.start / want)));
        }
      }
      place(dist, center);
    }
    p._cam_look = center.toArray();
    const fb = new THREE.Box3();
    pts.forEach(pt => fb.expandByPoint(pt));
    p._cam_focus_box = fb.isEmpty() ? null : [fb.min.toArray(), fb.max.toArray()];
  }
}


function savePartXforms(parts) {
  return parts.map(q => q.holder ? {
    p: q.holder.position.clone(),
    r: q.holder.rotation.clone(),
    s: q.holder.scale.clone(),
  } : null);
}

function restorePartXforms(parts, saves) {
  parts.forEach((q, i) => {
    if (!q.holder || !saves[i]) return;
    q.holder.position.copy(saves[i].p);
    q.holder.rotation.copy(saves[i].r);
    q.holder.scale.copy(saves[i].s);
    q.holder.updateWorldMatrix(true, true);
  });
}

function maxSlideOf(q, p) {
  const name = q.ps && q.ps.name;
  let best = [0, 0, 0], bestL = 0;
  for (const a of (p.actions || [])) {
    if (!a.move || !(a.parts || []).includes(name)) continue;
    for (const key of a.move) {
      const mv = key[1];
      if (!Array.isArray(mv)) continue;
      const L = Math.hypot(mv[0] || 0, mv[1] || 0, mv[2] || 0);
      if (L > bestL) { bestL = L; best = [mv[0] || 0, mv[1] || 0, mv[2] || 0]; }
    }
  }
  return bestL > 1e-6 ? best : [0, 0, 0];
}

function isCellModuleName(nm) {
  return /^(tray|rail)$/i.test(nm || '') || /^(cell|strip)\d*$/i.test(nm || '');
}

function visibleAllowForBeat(beat, parts) {
  const names = (beat && (beat.focus || beat.names)) || null;
  const all = [];
  parts.forEach(q => {
    if (q.holder && !q._absorbed && q.ps && q.ps.name) all.push(q.ps.name);
  });
  if (!Array.isArray(names) || !names.length) return new Set(all);
  const allow = new Set(names);
  const cellFocus = names.some(n => /^cell/i.test(n));
  const pcbFocus = names.some(n => /^(pcm|bms|pcb)$/i.test(n));
  if (cellFocus || pcbFocus) {
    all.forEach(nm => {
      if (isCellModuleName(nm) || (pcbFocus && /^(pcm|bms|pcb)$/i.test(nm))) allow.add(nm);
    });
  }
  return allow;
}

function pickDominantBeat(group) {
  let best = null, score = -1;
  for (const b of group) {
    const names = (b && (b.focus || b.names)) || null;
    let s = 0;
    if (Array.isArray(names) && names.length) {
      if (names.some(n => /^cell/i.test(n))) s = 3;
      else if (names.some(n => /^(pcm|bms|pcb)$/i.test(n))) s = 1;
      else s = 2;
    }
    if (s > score) { score = s; best = b; }
  }
  return score > 0 ? best : null;
}

function isPcbFocusBeat(beat) {
  const names = (beat && (beat.focus || beat.names)) || null;
  return Array.isArray(names) && names.some(n => /^(pcm|bms|pcb)$/i.test(n || ''));
}

function heroAllowForBeat(beat) {
  const names = (beat && (beat.focus || beat.names)) || null;
  if (!Array.isArray(names) || !names.length) return null;
  return new Set(names);
}

function viewVec(view) {
  if (view && view.isVector3) return view.clone();
  if (Array.isArray(view) && view.length >= 3) return new THREE.Vector3(view[0], view[1], view[2]);
  return new THREE.Vector3(0, -1, 0.22);
}

function applyPcbPresent(q, view) {
  // Slide the board toward the camera and a bit down, then face it so
  // traces / MOSFETs / the balance connector are readable. Held pose,
  // not an in-shot spin. View is world-space; the holder lives in the
  // (possibly yawed) root, so convert before writing local xforms —
  // applying a world yaw as a local quaternion is what tilted the board.
  if (!q || !q.holder || !isPcbPart(q.ps)) return;
  const vWorld = viewVec(view);
  if (vWorld.lengthSq() < 1e-8) vWorld.set(0, -1, 0.22);
  vWorld.normalize();
  const v = vWorld.clone();
  const parent = q.holder.parent;
  if (parent) {
    parent.updateWorldMatrix(true, true);
    const inv = new THREE.Matrix4().copy(parent.matrixWorld).invert();
    v.transformDirection(inv);
    if (v.lengthSq() < 1e-8) v.copy(vWorld);
    else v.normalize();
  }
  const toward = v.clone().multiplyScalar(-7);
  toward.z -= 3;
  q.holder.position.x += toward.x;
  q.holder.position.y += toward.y;
  q.holder.position.z += toward.z;
  const face = v.clone().multiplyScalar(-1);
  if (face.lengthSq() > 1e-8) {
    face.normalize();
    const extra = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 0, 1), face);
    q.holder.quaternion.premultiply(extra);
  }
  q.holder.updateWorldMatrix(true, true);
}

function applyPcbPresentForBeat(parts, beat) {
  if (!isPcbFocusBeat(beat)) return;
  const view = viewVec(beat && beat.view);
  (parts || []).forEach(q => applyPcbPresent(q, view));
}

function collectStatePoints(parts, p, explodeK, useSlide, allow, extras) {
  const gK = ((p.timeline && p.timeline.ghost_scale) != null) ? p.timeline.ghost_scale : 0.35;
  const kk = explodeK * gK;
  const saves = savePartXforms(parts);
  const recs = [];
  parts.forEach(q => {
    if (!q.holder || q._absorbed) return;
    const nm = q.ps && q.ps.name;
    if (allow && !allow.has(nm)) return;
    const slide = useSlide ? maxSlideOf(q, p) : [0, 0, 0];
    q.holder.position.set(
      q.pos[0] + q.ex[0] * kk + slide[0],
      q.pos[1] + q.ex[1] * kk + slide[1],
      q.pos[2] + q.ex[2] * kk + slide[2],
    );
    // Explode translations only — no explode_rot, no action spin.
    q.holder.rotation.set(q.rot[0], q.rot[1], q.rot[2], 'ZYX');
    if (extras && extras.presentPcb && extras.presentView && isPcbPart(q.ps)) {
      applyPcbPresent(q, extras.presentView);
    }
    q.holder.updateWorldMatrix(true, true);
    recs.push({ q, name: q.ps && q.ps.name });
  });
  const pts = collectWorldPoints(recs);
  restorePartXforms(parts, saves);
  return pts;
}

function framePointsToSafeBox(S, p, pts, viewArr, angle) {
  if (!pts.length) return null;
  const W = S.W || 1080, H = S.H || 1920;
  const cam = S.camera;
  const aspect = W / H;
  if (!(cam.aspect > 0) || Math.abs(cam.aspect - aspect) > 1e-4) cam.aspect = aspect;
  if (typeof cam.clearViewOffset === 'function') cam.clearViewOffset();
  cam.updateProjectionMatrix();

  const view = new THREE.Vector3(...viewArr);
  if (view.lengthSq() < 1e-8) view.set(0, -1, 0.22);
  view.normalize();

  const box = new THREE.Box3();
  pts.forEach(pt => box.expandByPoint(pt));
  const center = new THREE.Vector3();
  box.getCenter(center);
  const size = new THREE.Vector3();
  box.getSize(size);
  const halfAlong = 0.5 * (Math.abs(view.x) * size.x + Math.abs(view.y) * size.y + Math.abs(view.z) * size.z);
  center.addScaledVector(view, -halfAlong * 0.25);

  const frame = planFrame(p);
  const lookingDown = (angle === 'top') || isLookingDown(view, frame);
  const worldUp = camUpForAngle(angle || (lookingDown ? 'top' : 'front'), view, frame, p);

  const near = Math.max(0.02, cam.near || 0.05);
  let minDist = near * 8;
  const right0 = new THREE.Vector3().crossVectors(view, worldUp);
  if (right0.lengthSq() < 1e-10) right0.set(1, 0, 0);
  right0.normalize();
  const camUp0 = new THREE.Vector3().crossVectors(right0, view).normalize();
  let maxAbsX = 0, maxAbsY = 0;
  for (const pt of pts) {
    const rel = pt.clone().sub(center);
    minDist = Math.max(minDist, near * 6 - rel.dot(view));
    maxAbsX = Math.max(maxAbsX, Math.abs(rel.dot(right0)));
    maxAbsY = Math.max(maxAbsY, Math.abs(rel.dot(camUp0)));
  }
  const fov0 = ((cam.fov > 1 ? cam.fov : 40) * Math.PI) / 180;
  const tanV = Math.tan(fov0 / 2);
  const tanH = tanV * aspect;
  const safe = { x0: SAFE_X0 * W, x1: SAFE_X1 * W, y0: SAFE_Y0 * H, y1: CAPTION_FIT * H };
  const safeW = safe.x1 - safe.x0;
  const safeH = safe.y1 - safe.y0;
  const fillAim = fillAimOf(p);
  const fillStartMax = FILL_END_MAX * (1 - CAM_PUSH);
  let dist = Math.max(
    minDist,
    maxAbsX / Math.max(1e-6, tanH * fillAim * (safeW / W)),
    maxAbsY / Math.max(1e-6, tanV * fillAim * (safeH / H)),
  );

  const viewP = new THREE.Vector3();
  function place(d, tgt) {
    cam.up.copy(worldUp);
    cam.position.copy(tgt).addScaledVector(view, -d);
    cam.lookAt(tgt);
    if (!lookingDown) cam.rotateX(-Math.atan(TARGET_NDC_Y * Math.tan(fov0 / 2)));
    cam.zoom = 1;
    cam.updateProjectionMatrix();
    cam.updateMatrixWorld(true);
  }
  function projectPts(list) {
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity, visN = 0, behind = 0;
    const inv = cam.matrixWorldInverse;
    for (const pt of list) {
      viewP.copy(pt).applyMatrix4(inv);
      const depth = -viewP.z;
      if (!(depth > near) || !isFinite(depth)) { behind += 1; continue; }
      viewP.copy(pt).project(cam);
      if (!isFinite(viewP.x) || !isFinite(viewP.y)) { behind += 1; continue; }
      const x = (viewP.x * 0.5 + 0.5) * W;
      const y = (-viewP.y * 0.5 + 0.5) * H;
      if (x < x0) x0 = x; if (y < y0) y0 = y;
      if (x > x1) x1 = x; if (y > y1) y1 = y;
      visN += 1;
    }
    return { x0, y0, x1, y1, w: x1 - x0, h: y1 - y0, visN, behind };
  }

  const safeCx = (safe.x0 + safe.x1) * 0.5;
  // target_lift raises the subject inside the safe box (away from captions).
  const safeCy = (safe.y0 + safe.y1) * 0.5 - targetLiftOf(p) * safeH;
  for (let iter = 0; iter < 14; iter++) {
    place(dist, center);
    const pr = projectPts(pts);
    if (pr.behind > 0 && pr.behind >= (pr.visN || 0)) {
      dist = Math.min(400, Math.max(minDist, dist) * 1.22);
      continue;
    }
    if (!(pr.w > 0.5 && pr.h > 0.5) || !pr.visN) {
      dist = Math.min(400, dist * 1.18);
      continue;
    }
    const camRight = new THREE.Vector3().setFromMatrixColumn(cam.matrixWorld, 0).normalize();
    const camUp = new THREE.Vector3().setFromMatrixColumn(cam.matrixWorld, 1).normalize();
    const halfH = dist * Math.tan(fov0 / 2);
    const halfW = halfH * aspect;
    const bx = (pr.x0 + pr.x1) * 0.5, by = (pr.y0 + pr.y1) * 0.5;
    center.addScaledVector(camRight, ((bx - safeCx) / W) * 2 * halfW);
    center.addScaledVector(camUp, -((by - safeCy) / H) * 2 * halfH);

    const overflowW = Math.max(0, safe.x0 - pr.x0, pr.x1 - safe.x1);
    const overflowH = Math.max(0, safe.y0 - pr.y0, pr.y1 - safe.y1);
    const fill = Math.max(pr.w / safeW, pr.h / safeH);
    let scale = 1;
    if (overflowW > 0 || overflowH > 0) {
      scale = Math.max(scale, (pr.w + 2 * overflowW) / Math.max(pr.w, 1), (pr.h + 2 * overflowH) / Math.max(pr.h, 1));
    } else if (fill > fillAim) {
      scale = fill / fillAim;
    } else if (fill < FILL_START_MIN) {
      scale = fill / fillAim;
    }
    if (pr.behind > 0) scale = Math.max(scale, 1.08);
    if (Math.abs(scale - 1) < 0.012 && overflowW <= 0.5 && overflowH <= 0.5) break;
    dist = Math.max(minDist, Math.min(400, dist * scale));
  }
  // framer_dist_scale: >1 pulls back, <1 moves closer. The overflow guard
  // below still pulls back if a closer camera leaves the safe area.
  dist = Math.max(minDist, Math.min(400, dist * framerDistScaleOf(p)));
  for (let guard = 0; guard < 8; guard++) {
    place(dist, center);
    const pr = projectPts(pts);
    if (!(pr.w > 0.5 && pr.h > 0.5) || !pr.visN) {
      dist = Math.min(400, Math.max(minDist, dist) * 1.15);
      continue;
    }
    const overflowW = Math.max(0, safe.x0 - pr.x0, pr.x1 - safe.x1);
    const overflowH = Math.max(0, safe.y0 - pr.y0, pr.y1 - safe.y1);
    if (overflowW <= 0.5 && overflowH <= 0.5 && pr.behind === 0) break;
    const scale = Math.max(1.05,
      (pr.w + 2 * overflowW) / Math.max(pr.w, 1),
      (pr.h + 2 * overflowH) / Math.max(pr.h, 1));
    dist = Math.max(minDist, Math.min(400, dist * scale));
  }
  place(dist, center);
  const fb = new THREE.Box3();
  pts.forEach(pt => fb.expandByPoint(pt));
  return {
    look: center.toArray(),
    dist,
    up: worldUp.toArray(),
    view: view.toArray(),
    angle,
    looking_down: lookingDown,
    fov: cam.fov > 1 ? cam.fov : 40,
    focus_box: fb.isEmpty() ? null : [fb.min.toArray(), fb.max.toArray()],
  };
}

function assignAngleBlocks(beats) {
  let bid = 0;
  for (let i = 0; i < beats.length; i++) {
    if (i > 0 && (beats[i].angle || 'front') !== (beats[i - 1].angle || 'front')) bid += 1;
    beats[i].block_id = bid;
    beats[i].closeup = false;
  }
  return bid + 1;
}


const CONTACT_MM = 0.3;
const CONTACT_MAX = CONTACT_MM * 0.1; // 1 scene unit = 10 mm

function aabbGap(a, b) {
  const axis = (amin, amax, bmin, bmax) => {
    if (amax < bmin) return bmin - amax;
    if (bmax < amin) return amin - bmax;
    return -Math.min(amax - bmin, bmax - amin);
  };
  const gx = axis(a.min.x, a.max.x, b.min.x, b.max.x);
  const gy = axis(a.min.y, a.max.y, b.min.y, b.max.y);
  const gz = axis(a.min.z, a.max.z, b.min.z, b.max.z);
  if (gx > 0 || gy > 0 || gz > 0) {
    return Math.hypot(Math.max(gx, 0), Math.max(gy, 0), Math.max(gz, 0));
  }
  return Math.max(gx, gy, gz);
}

function snapNickelOntoCells(parts) {
  const cells = (parts || []).filter(q => q && q.holder && /^cell\d+$/i.test((q.ps && q.ps.name) || ''));
  const tray = (parts || []).find(q => q && q.holder && q.ps && q.ps.name === 'tray');
  if (!tray || cells.length < 2) return;
  cells.forEach(c => c.holder.updateWorldMatrix(true, true));
  tray.holder.updateWorldMatrix(true, true);
  const cellBoxes = cells.map(c => new THREE.Box3().setFromObject(c.holder));
  const nickels = [];
  tray.holder.traverse((o) => {
    if (o.isMesh && o.userData && o.userData.attached === 'cell_tops') nickels.push(o);
  });
  for (const n of nickels) {
    n.updateWorldMatrix(true, true);
    const nb = new THREE.Box3().setFromObject(n);
    let top = -Infinity;
    for (const cb of cellBoxes) {
      const overlapX = !(nb.max.x < cb.min.x || nb.min.x > cb.max.x);
      const overlapY = !(nb.max.y < cb.min.y || nb.min.y > cb.max.y);
      if (overlapX && overlapY) top = Math.max(top, cb.max.z);
    }
    if (!Number.isFinite(top)) continue;
    const gapZ = nb.min.z - top;
    if (Math.abs(gapZ) > 1e-5) n.position.z -= gapZ;
  }
}

function assertAttachedContact(parts) {
  const cells = (parts || []).filter(q => q && q.holder && /^cell\d+$/i.test((q.ps && q.ps.name) || ''));
  const tray = (parts || []).find(q => q && q.holder && q.ps && q.ps.name === 'tray');
  if (!tray || cells.length < 2) return;
  const saves = (parts || []).map(q => q && q.holder && [q.holder, q.holder.position.clone(), q.holder.quaternion.clone()]).filter(Boolean);
  (parts || []).forEach(q => {
    if (!q || !q.holder) return;
    q.holder.position.set(q.pos[0], q.pos[1], q.pos[2]);
    q.holder.rotation.set(q.rot[0], q.rot[1], q.rot[2], 'ZYX');
  });
  cells.forEach(c => c.holder.updateWorldMatrix(true, true));
  tray.holder.updateWorldMatrix(true, true);
  const cellBoxes = cells.map(c => new THREE.Box3().setFromObject(c.holder));
  const nickels = [];
  tray.holder.traverse((o) => {
    if (o.isMesh && o.userData && o.userData.attached === 'cell_tops') nickels.push(o);
  });
  const issues = [];
  for (const n of nickels) {
    const nb = new THREE.Box3().setFromObject(n);
    let best = Infinity;
    for (const cb of cellBoxes) {
      const g = aabbGap(nb, cb);
      if (g < best) best = g;
    }
    if (best > CONTACT_MAX + 1e-6) {
      issues.push(`attached nickel is ${ (best * 10).toFixed(2) } mm from the nearest cell (max ${CONTACT_MM} mm)`);
    }
  }
  if (issues.length) {
    saves.forEach(s => { s[0].position.copy(s[1]); s[0].quaternion.copy(s[2]); });
    const err = new Error('plan contact failed: ' + issues.slice(0, 4).join('; '));
    err.code = 'PLAN_CONTACT';
    throw err;
  }
  saves.forEach(s => { s[0].position.copy(s[1]); s[0].quaternion.copy(s[2]); });
}

function ensureBlockFrames(S, parts, p) {
  if (!p._cam_plan || p._cam_plan.blocks) return;
  const beats = p._cam_plan.beats || [];
  assignAngleBlocks(beats);
  const blocks = {};
  const byBlock = {};
  for (const b of beats) {
    (byBlock[b.block_id] || (byBlock[b.block_id] = [])).push(b);
  }
  const lastIdx = beats.length - 1;
  for (const bid of Object.keys(byBlock)) {
    const group = byBlock[bid];
    const dominant = pickDominantBeat(group);
    let unionPts = [];
    let domPts = [];
    const view = (dominant || group[0]).view || [0, -1, 0.22];
    const angle = (dominant || group[0]).angle || 'front';
    for (const b of group) {
      const allow = visibleAllowForBeat(b, parts);
      const assembled = b.idx === 0 || b.idx === lastIdx;
      const extras = (!assembled && isPcbFocusBeat(b))
        ? { presentPcb: true, presentView: view }
        : null;
      const pts = assembled
        ? collectStatePoints(parts, p, 0, false, allow, extras)
        : [].concat(
            collectStatePoints(parts, p, 1, false, allow, extras),
            collectStatePoints(parts, p, 1, true, allow, extras),
          );
      unionPts = unionPts.concat(pts);
      if (dominant && b === dominant) {
        const hero = heroAllowForBeat(b) || allow;
        domPts = assembled
          ? collectStatePoints(parts, p, 0, false, hero, extras)
          : [].concat(
              collectStatePoints(parts, p, 1, false, hero, extras),
              collectStatePoints(parts, p, 1, true, hero, extras),
            );
      }
    }
    const uniFr = framePointsToSafeBox(S, p, unionPts, view, angle);
    const domFr = (domPts.length && dominant)
      ? framePointsToSafeBox(S, p, domPts, view, angle)
      : null;
    let fr = uniFr || domFr;
    // Focus-dominant shot sets the scale: do not pull back farther than
    // the ratio that would drop that shot's start fill below FILL_START_MIN.
    // A PCB isolate frames on the presented board itself so the board is
    // the large hero; the assembled loop in the same home block must not
    // pull the look back to the whole pack (loop frames are replaced).
    if (domFr && dominant && isPcbFocusBeat(dominant)) {
      // Prefer a frame that keeps the dimmed pack fully in the safe box
      // while the board stays at fill >= FILL_START_MIN. Solve the
      // end-of-push fit by shrinking the push if needed. If both
      // constraints cannot be met, hide context for the whole block.
      const solved = fitUnionPush(S, uniFr, unionPts, domPts);
      const heroAtStart = solved.fr ? measurePointsInFrame(S, domPts, solved.fr) : null;
      if (solved.fits && heroAtStart && heroAtStart.fill >= FILL_START_MIN && heroAtStart.fits) {
        fr = solved.fr;
        fr.push = solved.push;
        applyBlockHideList(group, []);
      } else {
        fr = domFr;
        fr.push = CAM_PUSH;
        const heroNames = heroAllowForBeat(dominant) || new Set();
        const hide = [];
        visibleAllowForBeat(dominant, parts).forEach(nm => {
          if (!heroNames.has(nm)) hide.push(nm);
        });
        applyBlockHideList(group, hide);
      }
    } else if (fr && uniFr) {
      const solved = fitUnionPush(S, uniFr, unionPts, domPts);
      fr = solved.fr || fr;
      fr.push = solved.push;
      if (!solved.fits && domFr) {
        fr = domFr;
        fr.push = MIN_PUSH;
        const heroNames = (dominant && heroAllowForBeat(dominant)) || new Set();
        const hide = [];
        const allow = new Set();
        for (const b of group) visibleAllowForBeat(b, parts).forEach(nm => allow.add(nm));
        allow.forEach(nm => { if (!heroNames.has(nm)) hide.push(nm); });
        applyBlockHideList(group, hide);
      } else {
        applyBlockHideList(group, []);
      }
    }
    if (fr) {
      if (fr.push == null) fr.push = CAM_PUSH;
      for (const b of group) b.push = fr.push;
      blocks[bid] = fr;
      annotateSafeVisibility(S, parts, p, group, lastIdx, fr);
    }
  }
  p._cam_plan.blocks = blocks;
  exportHookCamera(S, parts, p);
  assertLoopMatchesHookCamera(S, parts, p);
  assertAnnotationBeatScope(S, parts, p);
  assertPlanAxesAligned(S, parts, p);
  assertFocusCategoryMatchesCaption(p, parts);
  assertAttachedContact(parts);
  tuneFocusGhostContrast(S, parts, p);
}

function safePixelBox(W, H) {
  return { x0: SAFE_X0 * W, x1: SAFE_X1 * W, y0: SAFE_Y0 * H, y1: CAPTION_FIT * H };
}

function boxFitsSafe(pr, W, H) {
  if (!pr || !(pr.visN || pr.n)) return true;
  const s = safePixelBox(W, H);
  return pr.x0 >= s.x0 - 0.5 && pr.x1 <= s.x1 + 0.5 && pr.y0 >= s.y0 - 0.5 && pr.y1 <= s.y1 + 0.5;
}

function placeFrameCamera(S, fr) {
  const cam = S.camera;
  const look = new THREE.Vector3(...fr.look);
  const view = new THREE.Vector3(...fr.view);
  const lookingDown = (fr.looking_down != null) ? !!fr.looking_down : Math.abs(view.z) > 0.72;
  cam.up.fromArray(fr.up);
  cam.position.copy(look).addScaledVector(view, -fr.dist);
  cam.lookAt(look);
  if (!lookingDown) {
    const fov = ((fr.fov || (cam.fov > 1 ? cam.fov : 40)) * Math.PI) / 180;
    cam.rotateX(-Math.atan(TARGET_NDC_Y * Math.tan(fov / 2)));
  }
  cam.zoom = 1;
  if (fr.fov) cam.fov = fr.fov;
  cam.updateProjectionMatrix();
  cam.updateMatrixWorld(true);
}

function measurePointsInFrame(S, pts, fr) {
  const W = S.W || 1080, H = S.H || 1920;
  const cam = S.camera;
  const saved = { pos: cam.position.clone(), quat: cam.quaternion.clone(), up: cam.up.clone(), fov: cam.fov };
  placeFrameCamera(S, fr);
  const near = Math.max(0.02, cam.near || 0.05);
  const viewP = new THREE.Vector3();
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity, visN = 0;
  const inv = cam.matrixWorldInverse;
  for (const pt of (pts || [])) {
    viewP.copy(pt).applyMatrix4(inv);
    if (!( -viewP.z > near)) continue;
    viewP.copy(pt).project(cam);
    if (!isFinite(viewP.x) || !isFinite(viewP.y)) continue;
    const x = (viewP.x * 0.5 + 0.5) * W;
    const y = (-viewP.y * 0.5 + 0.5) * H;
    if (x < x0) x0 = x; if (y < y0) y0 = y;
    if (x > x1) x1 = x; if (y > y1) y1 = y;
    visN += 1;
  }
  cam.position.copy(saved.pos); cam.quaternion.copy(saved.quat); cam.up.copy(saved.up);
  cam.fov = saved.fov; cam.updateProjectionMatrix(); cam.updateMatrixWorld(true);
  const pr = { x0, y0, x1, y1, w: x1 - x0, h: y1 - y0, visN };
  const safe = safePixelBox(W, H);
  const fill = (pr.w > 0 && pr.h > 0)
    ? Math.max(pr.w / Math.max(1e-6, safe.x1 - safe.x0), pr.h / Math.max(1e-6, safe.y1 - safe.y0))
    : 0;
  return { fill, pr, fits: visN === 0 || boxFitsSafe(pr, W, H) };
}

function applyBlockHideList(group, hide) {
  const list = [...new Set(hide || [])];
  for (const b of group) b.hide_overflow_parts = list.slice();
}

function fitUnionPush(S, fr, unionPts, heroPts) {
  // Solve the safe-area constraint at the push END pose for the union.
  // Prefer a smaller push over hiding context; never drop below MIN_PUSH
  // or a start fill of FILL_START_MIN.
  if (!fr || !unionPts || !unionPts.length) {
    return { fr, push: CAM_PUSH, fits: true };
  }
  let cur = Object.assign({}, fr);
  let push = CAM_PUSH;
  function endFits(frame, psh) {
    const m = measurePointsInFrame(S, unionPts, Object.assign({}, frame, {
      dist: frame.dist * (1 - psh),
    }));
    return !!(m && m.fits);
  }
  function startFill(frame) {
    const pts = (heroPts && heroPts.length) ? heroPts : unionPts;
    const m = measurePointsInFrame(S, pts, frame);
    return m ? m.fill : 0;
  }
  for (let i = 0; i < 10 && !endFits(cur, push); i++) {
    if (push > MIN_PUSH + 1e-6) push = Math.max(MIN_PUSH, push * 0.65);
    else break;
  }
  if (endFits(cur, push)) return { fr: cur, push, fits: true };
  for (let i = 0; i < 10 && !endFits(cur, MIN_PUSH); i++) {
    const next = Object.assign({}, cur, { dist: Math.min(400, cur.dist * 1.06) });
    if (startFill(next) + 1e-6 < FILL_START_MIN) break;
    cur = next;
    push = MIN_PUSH;
  }
  return { fr: cur, push, fits: endFits(cur, push) };
}

function annotateSafeVisibility(S, parts, p, group, lastIdx, fr) {
  // Context visibility is constant across the angle block. Measure every
  // non-hero part at the start and the push-END pose; if it clips, hide
  // it on every beat, never on a subset.
  const hide = new Set();
  for (const b of group) (b.hide_overflow_parts || []).forEach(nm => hide.add(nm));
  const heroes = new Set();
  const context = new Set();
  for (const b of group) {
    ((b.focus || b.names) || []).forEach(nm => heroes.add(nm));
    visibleAllowForBeat(b, parts).forEach(nm => context.add(nm));
  }
  const push = (fr && fr.push != null) ? fr.push : CAM_PUSH;
  const endFr = Object.assign({}, fr, { dist: fr.dist * (1 - push) });
  const overflow = [];
  context.forEach(nm => {
    if (hide.has(nm)) return;
    let clips = false;
    for (const b of group) {
      const assembled = b.idx === 0 || b.idx === lastIdx;
      const extras = (!assembled && isPcbFocusBeat(b))
        ? { presentPcb: true, presentView: b.view || fr.view }
        : null;
      const pts = collectStatePoints(parts, p, assembled ? 0 : 1, false, new Set([nm]), extras);
      const m0 = measurePointsInFrame(S, pts, fr);
      const m1 = measurePointsInFrame(S, pts, endFr);
      if ((m0 && !m0.fits && m0.pr && m0.pr.visN) || (m1 && !m1.fits && m1.pr && m1.pr.visN)) {
        clips = true;
        break;
      }
    }
    if (!clips) return;
    if (heroes.has(nm)) overflow.push(nm);
    else hide.add(nm);
  });
  applyBlockHideList(group, [...hide]);
  for (const b of group) {
    b.overflow_parts = overflow.slice();
    b.safe_visible_ok = overflow.length === 0;
    b.push = push;
  }
}


function fovToLensMm(fovDeg) {
  const fov = (((fovDeg > 1 ? fovDeg : 40) * Math.PI) / 180);
  return 18 / Math.tan(fov / 2);
}

function beatMatchesAnnotation(beat, beatsSpec) {
  const keys = (beatsSpec || []).map(v => String(v));
  if (!keys.length) return false;
  const label = String((beat && (beat.label || beat.name)) || '');
  const idx = (beat && beat.idx != null) ? String(beat.idx) : '';
  return keys.some(k => {
    const kk = String(k);
    if (kk === label || kk === idx) return true;
    if (label && label.toLowerCase() === kk.toLowerCase()) return true;
    return !!(label && kk && label.toLowerCase().includes(kk.toLowerCase()));
  });
}

function collectAnnotationObjects(parts, p) {
  const out = [];
  const seen = new Set();
  const consider = (o) => {
    if (!o || seen.has(o)) return;
    seen.add(o);
    const ud = o.userData || {};
    if (ud.annotation || ud.decoration) out.push(o);
  };
  (p && p._explodeGuides ? p._explodeGuides : []).forEach(g => g && g.mesh && consider(g.mesh));
  (parts || []).forEach(q => { if (q && q.holder) q.holder.traverse(consider); });
  return out;
}

function exportHookCamera(S, parts, p) {
  if (!p._cam_plan) return null;
  const beats = p._cam_plan.beats || [];
  const hook = beats[0];
  if (!hook) return null;
  const view = hook.view || [0, -1, 0.22];
  const angle = hook.angle || 'front';
  const allow = visibleAllowForBeat(hook, parts);
  const pts = collectStatePoints(parts, p, 0, false, allow, null);
  const fr = framePointsToSafeBox(S, p, pts, view, angle);
  if (!fr) return null;
  const cam = S.camera;
  const saved = {
    pos: cam.position.clone(), quat: cam.quaternion.clone(),
    up: cam.up.clone(), fov: cam.fov,
  };
  placeFrameCamera(S, fr);
  const fov = cam.fov > 1 ? cam.fov : 40;
  const hookCam = {
    pos: cam.position.toArray().map(v => Math.round(v * 10000) / 10000),
    target: fr.look.slice(),
    look: fr.look.slice(),
    up: cam.up.toArray().map(v => Math.round(v * 10000) / 10000),
    quat: cam.quaternion.toArray().map(v => Math.round(v * 10000) / 10000),
    fov,
    lens_mm: +fovToLensMm(fov).toFixed(4),
    sensor_fit: 'VERTICAL',
    sensor_height: 36,
    aspect: (S.W || 1080) / (S.H || 1920),
    fill_aim: fillAimOf(p),
    dist: fr.dist,
    view: (fr.view || view).slice ? (fr.view || view).slice() : fr.view,
    looking_down: !!fr.looking_down,
    tilt: false,
  };
  cam.position.copy(saved.pos);
  cam.quaternion.copy(saved.quat);
  cam.up.copy(saved.up);
  cam.fov = saved.fov;
  cam.updateProjectionMatrix();
  cam.updateMatrixWorld(true);
  p._cam_plan.hook_camera = hookCam;
  hook.hook_framed = true;
  return hookCam;
}

function applyHookFramedCamera(S, p) {
  const hc = p._cam_plan && p._cam_plan.hook_camera;
  if (!hc || !hc.pos) return false;
  const cam = S.camera;
  cam.position.fromArray(hc.pos);
  if (hc.quat && hc.quat.length >= 4) cam.quaternion.fromArray(hc.quat);
  if (hc.up && hc.up.length >= 3) cam.up.fromArray(hc.up);
  if (hc.fov) cam.fov = hc.fov;
  cam.zoom = 1;
  cam.updateProjectionMatrix();
  cam.updateMatrixWorld(true);
  p._cam_look = ((hc.target || hc.look) || []).slice();
  return true;
}

function beatUsesHookCamera(beat, p) {
  const hc = p && p._cam_plan && p._cam_plan.hook_camera;
  if (!hc || !beat) return false;
  const beats = p._cam_plan.beats || [];
  const lastIdx = beats.length - 1;
  return beat.idx === 0 || beat.idx === lastIdx;
}

function measurePlacedCameraFill(S, pts) {
  const W = (S && S.W) || 1080, H = (S && S.H) || 1920;
  const cam = S.camera;
  const near = Math.max(0.02, cam.near || 0.05);
  const viewP = new THREE.Vector3();
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity, visN = 0;
  const inv = cam.matrixWorldInverse;
  for (const pt of (pts || [])) {
    viewP.copy(pt).applyMatrix4(inv);
    if (!(-viewP.z > near)) continue;
    viewP.copy(pt).project(cam);
    if (!isFinite(viewP.x) || !isFinite(viewP.y)) continue;
    const x = (viewP.x * 0.5 + 0.5) * W;
    const y = (-viewP.y * 0.5 + 0.5) * H;
    if (x < x0) x0 = x; if (y < y0) y0 = y;
    if (x > x1) x1 = x; if (y > y1) y1 = y;
    visN += 1;
  }
  const pr = { x0, y0, x1, y1, w: x1 - x0, h: y1 - y0, visN };
  const safe = safePixelBox(W, H);
  const fill = (pr.w > 0 && pr.h > 0)
    ? Math.max(pr.w / Math.max(1e-6, safe.x1 - safe.x0), pr.h / Math.max(1e-6, safe.y1 - safe.y0))
    : 0;
  return { fill, pr, fits: visN === 0 || boxFitsSafe(pr, W, H) };
}

function assertLoopMatchesHookCamera(S, parts, p) {
  // Loop end pose is always the framer hook_camera (hook frame 0),
  // independent of which renderer produced the hook still.
  const hc = p._cam_plan && p._cam_plan.hook_camera;
  const beats = (p._cam_plan && p._cam_plan.beats) || [];
  const lastIdx = beats.length - 1;
  if (!hc || !hc.pos || lastIdx < 1) return;
  const loop = beats[lastIdx];
  p._cam_plan.loop_camera = Object.assign({}, hc, {
    equals_hook_camera: true,
    note: 'loop end pose is the framer hook_camera, independent of the hook renderer',
  });
  if (loop) {
    loop.hook_framed = true;
    loop.loop_end_equals_hook = true;
  }
  const cam = S.camera;
  const saved = {
    pos: cam.position.clone(), quat: cam.quaternion.clone(),
    up: cam.up.clone(), fov: cam.fov,
  };
  applyHookFramedCamera(S, p);
  const pos = cam.position.toArray();
  let d2 = 0;
  for (let i = 0; i < 3; i++) d2 += (pos[i] - hc.pos[i]) ** 2;
  const issues = [];
  if (d2 > 0.02 * 0.02) {
    issues.push('loop end pose != hook_camera');
  }
  const hookBeat = beats[0];
  const allow = visibleAllowForBeat(hookBeat, parts);
  const pts = collectStatePoints(parts, p, 0, false, allow, null);
  const m = measurePlacedCameraFill(S, pts);
  cam.position.copy(saved.pos);
  cam.quaternion.copy(saved.quat);
  cam.up.copy(saved.up);
  cam.fov = saved.fov;
  cam.updateProjectionMatrix();
  cam.updateMatrixWorld(true);
  if (m.fill < FILL_START_MIN - 1e-6) {
    issues.push(`loop end fill ${m.fill.toFixed(3)} < ${FILL_START_MIN} (hook_camera must stay in the safe fill band)`);
  }
  if (!m.fits) {
    issues.push('loop end pose leaves the assembled pack outside the safe area');
  }
  if (issues.length) {
    const err = new Error('plan loop camera failed: ' + issues.join('; '));
    err.code = 'PLAN_LOOP_CAMERA';
    throw err;
  }
}

function projectObjectScreenBox(cam, obj, W, H) {
  if (!obj) return null;
  const box = new THREE.Box3().setFromObject(obj, true);
  if (box.isEmpty()) return null;
  const v = new THREE.Vector3();
  const mn = box.min, mx = box.max;
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity, n = 0;
  for (let i = 0; i < 8; i++) {
    v.set(i & 1 ? mx.x : mn.x, i & 2 ? mx.y : mn.y, i & 4 ? mx.z : mn.z).project(cam);
    if (!isFinite(v.x) || !isFinite(v.y)) continue;
    const x = (v.x * 0.5 + 0.5) * W;
    const y = (-v.y * 0.5 + 0.5) * H;
    if (x < x0) x0 = x; if (y < y0) y0 = y;
    if (x > x1) x1 = x; if (y > y1) y1 = y;
    n += 1;
  }
  if (!n) return null;
  return { x0, y0, x1, y1 };
}

function assertAnnotationBeatScope(S, parts, p) {
  const anns = collectAnnotationObjects(parts, p);
  if (!anns.length) return;
  const beats = (p._cam_plan && p._cam_plan.beats) || [];
  if (!beats.length) return;
  const lastIdx = beats.length - 1;
  const saves = savePartXforms(parts);
  const visSaves = anns.map(o => o.visible);
  const issues = [];
  const W = (S && S.W) || 1080, H = (S && S.H) || 1920;
  const capY = CAPTION_TOP * H;
  const gK = ((p.timeline && p.timeline.ghost_scale) != null) ? p.timeline.ghost_scale : 0.35;
  for (const b of beats) {
    const assembled = b.idx === 0 || b.idx === lastIdx;
    // Check the live exploded rest pose (full travel), not the ghost-scale union.
    const kk = assembled ? 0 : 1;
    (parts || []).forEach(q => {
      if (!q || !q.holder) return;
      q.holder.position.set(
        q.pos[0] + q.ex[0] * kk,
        q.pos[1] + q.ex[1] * kk,
        q.pos[2] + q.ex[2] * kk,
      );
      q.holder.rotation.set(q.rot[0], q.rot[1], q.rot[2], 'ZYX');
      q.holder.updateWorldMatrix(true, true);
    });
    for (const g of (p._explodeGuides || [])) {
      const q = g.q;
      if (!q || !q.holder || !g.mesh) { if (g.mesh) g.mesh.visible = false; continue; }
      const rest = new THREE.Vector3(q.pos[0], q.pos[1], q.pos[2]);
      const cur = q.holder.position;
      const d = cur.clone().sub(rest);
      const len = d.length();
      const owns = beatMatchesAnnotation(b, g.mesh.userData && g.mesh.userData.annotationBeats);
      if (owns && len >= 0.45) {
        g.mesh.visible = true;
        g.mesh.position.copy(rest).addScaledVector(d, 0.5);
        g.mesh.scale.set(1, len, 1);
        g.mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), d.clone().normalize());
        g.mesh.updateWorldMatrix(true, true);
      } else {
        g.mesh.visible = false;
      }
    }
    for (const o of anns) {
      const owns = beatMatchesAnnotation(b, o.userData && o.userData.annotationBeats);
      if (o.visible && !owns) {
        issues.push(`${o.name || 'annotation'} visible in beat ${b.label || b.idx} outside declared [${(o.userData.annotationBeats || []).join(',')}]`);
      }
    }
    const visAnns = anns.filter(o => o.visible);
    if (visAnns.length && S && S.camera) {
      const hc = (b.idx === 0 && p._cam_plan.hook_camera) ? p._cam_plan.hook_camera : null;
      const fr = hc || (p._cam_plan.blocks && p._cam_plan.blocks[b.block_id]);
      if (fr) {
        if (hc) applyHookFramedCamera(S, p);
        else placeFrameCamera(S, fr);
        for (const o of visAnns) {
          const pr = projectObjectScreenBox(S.camera, o, W, H);
          if (pr && pr.y1 > capY + 1) {
            issues.push(`${o.name || 'annotation'} crosses caption band in beat ${b.label || b.idx} (y1=${(pr.y1 / H).toFixed(3)})`);
          }
        }
      }
    }
  }
  anns.forEach((o, i) => { o.visible = visSaves[i]; });
  restorePartXforms(parts, saves);
  if (issues.length) {
    const err = new Error('plan annotation failed: ' + issues.slice(0, 4).join('; '));
    err.code = 'PLAN_ANNOTATION';
    throw err;
  }
}

function applyBlockFrame(S, p) {
  const beat = p._cam_beat;
  if (beatUsesHookCamera(beat, p)) {
    return applyHookFramedCamera(S, p);
  }
  const fr = beat && p._cam_plan && p._cam_plan.blocks && p._cam_plan.blocks[beat.block_id];
  if (!fr) return false;
  const cam = S.camera;
  const look = new THREE.Vector3(...fr.look);
  const view = new THREE.Vector3(...fr.view);
  const lookingDown = (fr.looking_down != null) ? !!fr.looking_down : Math.abs(view.z) > 0.72;
  cam.up.fromArray(fr.up);
  cam.position.copy(look).addScaledVector(view, -fr.dist);
  cam.lookAt(look);
  if (!lookingDown) {
    const fov = ((fr.fov || (cam.fov > 1 ? cam.fov : 40)) * Math.PI) / 180;
    cam.rotateX(-Math.atan(TARGET_NDC_Y * Math.tan(fov / 2)));
  }
  cam.zoom = 1;
  if (fr.fov) cam.fov = fr.fov;
  cam.updateProjectionMatrix();
  cam.updateMatrixWorld(true);
  p._cam_look = fr.look.slice();
  p._cam_focus_box = fr.focus_box;
  p._block_up = fr.up.slice();
  return true;
}


const CAM_ANGLES = ['front', 'three_quarter', 'side', 'back', 'top'];
// Yaw is measured in the product frame from the front axis. three_quarter
// is the named 45° preset. Pitch is elevation only — it must not add yaw.
const CAM_YAW = { front: 0, three_quarter: 45 * Math.PI / 180, side: Math.PI / 2, back: Math.PI, top: 0 };
const CAM_PITCH = { front: 0.18, three_quarter: 0.20, side: 0.16, back: 0.18, top: 0 };
const CAM_CLEAR = 1.25;   // new angle must be this much more visible
const CAM_PUSH = 0.12;    // default one-way push-in: framed pose is START
const MIN_PUSH = 0.04;    // still a slow one-direction push, can shrink to fit the union
const PLAN_AXIS_ALIGN_MAX = 3.0;

function resolveBeats(p) {
  const spec = p.focus_parts;
  const beats = [];
  if (Array.isArray(spec) && spec.length && typeof spec[0] !== 'string') {
    const keys = [];
    for (const k of spec) {
      let tu, names, label;
      if (Array.isArray(k)) {
        tu = k[0]; names = k[1];
        label = (typeof k[2] === 'string') ? k[2] : null;
      } else if (k && typeof k === 'object') {
        tu = (k.u != null) ? k.u : k.u0; names = k.parts;
        label = k.label || k.name || null;
      } else continue;
      if (tu >= 0 || tu === 0) keys.push({ u: tu, names, label });
    }
    keys.sort((a, b) => a.u - b.u);
    for (let i = 0; i < keys.length; i++) {
      beats.push({ idx: i, u0: keys[i].u, u1: (i + 1 < keys.length) ? keys[i + 1].u : 1, names: keys[i].names, label: keys[i].label || null });
    }
  }
  if (!beats.length) beats.push({ idx: 0, u0: 0, u1: 1, names: null });
  return beats;
}

function hookViewFromAuthored(p) {
  const keys = p.camera && p.camera.keys;
  if (keys && keys.length) {
    const k = keys[0];
    const pos = k[1], tgt = k[2];
    if (pos && tgt) {
      const v = new THREE.Vector3(tgt[0] - pos[0], tgt[1] - pos[1], tgt[2] - pos[2]);
      if (v.lengthSq() > 1e-8) return v.normalize();
    }
  }
  return new THREE.Vector3(0, -1, 0.22).normalize();
}

function allowsInplane(p) {
  return !!(p && (p.allow_inplane_rotation || p.inplane_rotation
    || (p.camera && p.camera.inplane_deg != null)));
}

function rootQuatOf(p) {
  const rr = (p && p.root && (p.root.rot_deg || p.root.rot)) || [0, 0, 0];
  const x = Number(Array.isArray(rr) ? rr[0] : 0) || 0;
  const y = Number(Array.isArray(rr) ? rr[1] : 0) || 0;
  const z = Number(Array.isArray(rr) ? rr[2] : 0) || 0;
  return new THREE.Quaternion().setFromEuler(new THREE.Euler(x * D, y * D, z * D, 'ZYX'));
}

function asFrame(frame) {
  if (frame && frame.up && frame.up.isVector3) return frame;
  if (frame && (Array.isArray(frame.up) || (frame.up && frame.up.length >= 3))) {
    return {
      up: new THREE.Vector3().fromArray(frame.up),
      front: new THREE.Vector3().fromArray(frame.front || [0, -1, 0]),
      right: new THREE.Vector3().fromArray(frame.right || [1, 0, 0]),
    };
  }
  return {
    up: new THREE.Vector3(0, 0, 1),
    front: new THREE.Vector3(0, -1, 0),
    right: new THREE.Vector3(1, 0, 0),
  };
}

function productFrame(p) {
  // Assembly convention: +Z up, −Y front (latch / hook face). Root.rot_deg
  // poses that frame in world space. Snap the authored hook look onto the
  // nearest horizontal principal axis so "front" is exactly azimuth 0.
  const q = rootQuatOf(p);
  const up = new THREE.Vector3(0, 0, 1).applyQuaternion(q).normalize();
  const axisX = new THREE.Vector3(1, 0, 0).applyQuaternion(q).normalize();
  const axisY = new THREE.Vector3(0, 1, 0).applyQuaternion(q).normalize();
  const hook = hookViewFromAuthored(p);
  let h = hook.clone().addScaledVector(up, -hook.dot(up));
  if (h.lengthSq() < 1e-8) h.copy(axisY);
  h.normalize();
  const cands = [axisX, axisX.clone().negate(), axisY, axisY.clone().negate()];
  let best = cands[0], bestDot = -2;
  for (const c of cands) {
    const d = h.dot(c);
    if (d > bestDot) { bestDot = d; best = c; }
  }
  const front = best.clone().negate().normalize();
  const right = new THREE.Vector3().crossVectors(up, front);
  if (right.lengthSq() < 1e-8) right.copy(axisX);
  right.normalize();
  front.copy(new THREE.Vector3().crossVectors(right, up).normalize());
  return { up, front, right };
}

function planFrame(p) {
  if (p && p._cam_plan && p._cam_plan.frame) return asFrame(p._cam_plan.frame);
  if (p && p._product_frame) return asFrame(p._product_frame);
  return productFrame(p);
}

function isLookingDown(view, frame) {
  const v = viewVec(view);
  if (v.lengthSq() < 1e-8) return false;
  const f = asFrame(frame);
  return v.dot(f.up) < -0.72 * v.length();
}

function camUpForAngle(angle, view, frame, p) {
  const v = viewVec(view);
  if (v.lengthSq() < 1e-8) v.set(0, 0, -1);
  v.normalize();
  const f = asFrame(frame);
  const top = (angle === 'top') || isLookingDown(v, f);
  // Top: image-up = product front/back axis, front at the bottom of the frame.
  let up = top ? f.front.clone().negate() : f.up.clone();
  if (Math.abs(up.dot(v)) > 0.94) up = f.right.clone();
  const explicit = p && p.camera && p.camera.inplane_deg;
  if (explicit != null && isFinite(Number(explicit))) {
    up.applyQuaternion(new THREE.Quaternion().setFromAxisAngle(v, Number(explicit) * Math.PI / 180));
  }
  up.addScaledVector(v, -up.dot(v));
  if (up.lengthSq() < 1e-8) up.copy(f.right).addScaledVector(v, -f.right.dot(v));
  return up.normalize();
}

function viewFromAngle(angle, frame) {
  const f = asFrame(frame);
  if (angle === 'top') return f.up.clone().negate();
  const named45 = (angle === '45' || angle === '45°');
  const yaw = named45 ? CAM_YAW.three_quarter : (CAM_YAW[angle] || 0);
  const h = f.front.clone().multiplyScalar(-Math.cos(yaw)).addScaledVector(f.right, -Math.sin(yaw));
  const pitch = named45 ? CAM_PITCH.three_quarter : (CAM_PITCH[angle] != null ? CAM_PITCH[angle] : 0.18);
  return h.multiplyScalar(Math.cos(pitch)).addScaledVector(f.up, -Math.sin(pitch)).normalize();
}

function classifyView(view, frame) {
  const f = asFrame(frame);
  const v = viewVec(view);
  if (isLookingDown(v, f)) return 'top';
  const horiz = v.clone().addScaledVector(f.up, -v.dot(f.up));
  if (horiz.lengthSq() < 1e-8) return 'top';
  horiz.normalize();
  // viewHoriz = -front * cos(yaw) - right * sin(yaw)
  const yaw = Math.atan2(-horiz.dot(f.right), -horiz.dot(f.front));
  const opts = [
    [0, 'front'], [45 * D, 'three_quarter'], [-45 * D, 'three_quarter'],
    [Math.PI / 2, 'side'], [-Math.PI / 2, 'side'],
    [Math.PI, 'back'], [-Math.PI, 'back'],
  ];
  let best = 'front', bestD = Infinity;
  for (const [a, name] of opts) {
    let d = Math.abs(yaw - a);
    while (d > Math.PI) d = Math.abs(d - 2 * Math.PI);
    if (d < bestD) { bestD = d; best = name; }
  }
  return best;
}

function scoreView(cam, view, center, pts, frame, p) {
  const saved = { pos: cam.position.clone(), quat: cam.quaternion.clone(), up: cam.up.clone() };
  const dist = Math.max(4, cam.position.distanceTo(center) || 8);
  cam.up.copy(camUpForAngle(isLookingDown(view, frame) ? 'top' : 'front', view, frame, p));
  cam.position.copy(center).addScaledVector(view, -dist);
  cam.lookAt(center);
  cam.updateMatrixWorld(true);
  const inv = cam.matrixWorldInverse;
  const v = new THREE.Vector3();
  let n = 0, x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const pt of pts) {
    v.copy(pt).applyMatrix4(inv);
    if (!(-v.z > (cam.near || 0.05))) continue;
    v.copy(pt).project(cam);
    if (!isFinite(v.x) || !isFinite(v.y)) continue;
    if (v.x < -1.3 || v.x > 1.3 || v.y < -1.3 || v.y > 1.3) continue;
    n += 1;
    if (v.x < x0) x0 = v.x; if (v.y < y0) y0 = v.y;
    if (v.x > x1) x1 = v.x; if (v.y > y1) y1 = v.y;
  }
  cam.position.copy(saved.pos); cam.quaternion.copy(saved.quat); cam.up.copy(saved.up);
  cam.updateMatrixWorld(true);
  if (n < 2) return 0;
  return Math.max(0, x1 - x0) * Math.max(0, y1 - y0) * (n / Math.max(1, pts.length));
}

function pointsForBeat(parts, beat, lastIdx, p) {
  const assembled = beat.idx === 0 || beat.idx === lastIdx;
  const gK = assembled ? 0 : ((p.timeline && p.timeline.ghost_scale) || 0.35);
  const saves = parts.map(q => ({
    p: q.holder.position.clone(),
    r: q.holder.rotation.clone(),
    s: q.holder.scale.clone(),
  }));
  const recs = [];
  parts.forEach(q => {
    if (!q.holder) return;
    q.holder.position.set(
      q.pos[0] + q.ex[0] * gK,
      q.pos[1] + q.ex[1] * gK,
      q.pos[2] + q.ex[2] * gK,
    );
    // Explode may translate but must not pick up yaw unless authored
    // (runtime update() also ignores explode_rot).
    q.holder.rotation.set(q.rot[0], q.rot[1], q.rot[2], 'ZYX');
    q.holder.updateWorldMatrix(true, true);
    recs.push({ q, name: q.ps && q.ps.name });
  });
  let foc = recs;
  if (Array.isArray(beat.names) && beat.names.length) {
    const allow = new Set(beat.names);
    const named = recs.filter(r => allow.has(r.name));
    if (named.length) foc = named;
  }
  const pts = collectWorldPoints(foc);
  parts.forEach((q, i) => {
    q.holder.position.copy(saves[i].p);
    q.holder.rotation.copy(saves[i].r);
    q.holder.scale.copy(saves[i].s);
    q.holder.updateWorldMatrix(true, true);
  });
  return pts;
}


function covAxes3(pts) {
  const c = new THREE.Vector3();
  let n = 0;
  for (const pt of pts) { if (!pt) continue; c.add(pt); n += 1; }
  if (n < 3) return { center: c, axes: [] };
  c.multiplyScalar(1 / n);
  let xx = 0, xy = 0, xz = 0, yy = 0, yz = 0, zz = 0;
  for (const pt of pts) {
    if (!pt) continue;
    const x = pt.x - c.x, y = pt.y - c.y, z = pt.z - c.z;
    xx += x * x; xy += x * y; xz += x * z; yy += y * y; yz += y * z; zz += z * z;
  }
  const A = [[xx, xy, xz], [xy, yy, yz], [xz, yz, zz]];
  const V = [[1, 0, 0], [0, 1, 0], [0, 0, 1]];
  for (let iter = 0; iter < 16; iter++) {
    let i = 0, j = 1, max = Math.abs(A[0][1]);
    if (Math.abs(A[0][2]) > max) { max = Math.abs(A[0][2]); i = 0; j = 2; }
    if (Math.abs(A[1][2]) > max) { max = Math.abs(A[1][2]); i = 1; j = 2; }
    if (max < 1e-14) break;
    const app = A[i][i], aqq = A[j][j], apq = A[i][j];
    const phi = 0.5 * Math.atan2(2 * apq, (aqq - app) || 1e-20);
    const cs = Math.cos(phi), sn = Math.sin(phi);
    const Rp = [A[i][0], A[i][1], A[i][2]];
    const Rq = [A[j][0], A[j][1], A[j][2]];
    for (let k = 0; k < 3; k++) {
      if (k === i || k === j) continue;
      const aik = Rp[k], aiq = Rq[k];
      A[i][k] = A[k][i] = cs * aik - sn * aiq;
      A[j][k] = A[k][j] = sn * aik + cs * aiq;
    }
    A[i][i] = cs * cs * app - 2 * sn * cs * apq + sn * sn * aqq;
    A[j][j] = sn * sn * app + 2 * sn * cs * apq + cs * cs * aqq;
    A[i][j] = A[j][i] = 0;
    for (let k = 0; k < 3; k++) {
      const vip = V[k][i], viq = V[k][j];
      V[k][i] = cs * vip - sn * viq;
      V[k][j] = sn * vip + cs * viq;
    }
  }
  const axes = [0, 1, 2].map(i => ({
    val: A[i][i],
    axis: new THREE.Vector3(V[0][i], V[1][i], V[2][i]).normalize(),
  }));
  axes.sort((a, b) => b.val - a.val);
  return { center: c, axes: axes.map(a => a.axis) };
}

function projectedAxisAlignDeg(cam, pts, axesIn, originIn) {
  // Prefer authored/product/holder axes. PCA of a near-square board is
  // degenerate and reports a phantom 20–40° even when the hull is square.
  let center, axes;
  if (axesIn && axesIn.length) {
    center = originIn ? originIn.clone() : new THREE.Vector3();
    axes = axesIn;
  } else if (pts && pts.length >= 6) {
    const ev = covAxes3(pts);
    const valsOk = ev.axes && ev.axes.length >= 2;
    center = ev.center;
    axes = valsOk ? ev.axes : [];
  } else {
    return 0;
  }
  if (!axes.length) return 0;
  const view = new THREE.Vector3();
  cam.getWorldDirection(view);
  const a = new THREE.Vector3();
  const b = new THREE.Vector3();
  const hits = [];
  for (const axis of axes) {
    if (!axis || axis.lengthSq() < 1e-8) continue;
    const n = axis.clone().normalize();
    if (Math.abs(n.dot(view)) > 0.50) continue;
    a.copy(center);
    b.copy(center).add(n);
    a.project(cam);
    b.project(cam);
    if (!isFinite(a.x) || !isFinite(a.y) || !isFinite(b.x) || !isFinite(b.y)) continue;
    const dx = b.x - a.x, dy = b.y - a.y;
    const len = Math.hypot(dx, dy);
    if (len < 1e-6) continue;
    const ang = Math.atan2(dy, dx) * 180 / Math.PI;
    const wrapped = ((ang % 90) + 90) % 90;
    const off = Math.min(wrapped, 90 - wrapped);
    hits.push({ off, len });
  }
  if (!hits.length) return 0;
  const maxLen = Math.max(...hits.map(h => h.len));
  const kept = hits.filter(h => h.len >= maxLen * 0.30);
  if (!kept.length) return 0;
  return Math.max(...kept.map(h => h.off));
}

function focusWorldAxes(parts, p, beat, extras, assembled, frame) {
  const f = asFrame(frame || planFrame(p));
  const names = (beat && (beat.focus || beat.names)) || null;
  const single = (Array.isArray(names) && names.length === 1)
    ? (parts || []).find(q => q && q.ps && q.ps.name === names[0])
    : null;
  if (single && single.holder) {
    const saves = savePartXforms([single]);
    const gK = assembled ? 0 : 1;
    const slide = [0, 0, 0];
    single.holder.position.set(
      single.pos[0] + single.ex[0] * gK * (((p.timeline && p.timeline.ghost_scale) != null) ? p.timeline.ghost_scale : 0.35) + slide[0],
      single.pos[1] + single.ex[1] * gK * (((p.timeline && p.timeline.ghost_scale) != null) ? p.timeline.ghost_scale : 0.35) + slide[1],
      single.pos[2] + single.ex[2] * gK * (((p.timeline && p.timeline.ghost_scale) != null) ? p.timeline.ghost_scale : 0.35) + slide[2],
    );
    single.holder.rotation.set(single.rot[0], single.rot[1], single.rot[2], 'ZYX');
    if (extras && extras.presentPcb && extras.presentView && isPcbPart(single.ps)) {
      applyPcbPresent(single, extras.presentView);
    }
    single.holder.updateWorldMatrix(true, true);
    const origin = new THREE.Vector3().setFromMatrixPosition(single.holder.matrixWorld);
    const axes = [0, 1, 2].map(i => new THREE.Vector3().setFromMatrixColumn(single.holder.matrixWorld, i).normalize());
    restorePartXforms([single], saves);
    return { center: origin, axes };
  }
  const hero = heroAllowForBeat(beat);
  const pts = collectStatePoints(parts, p, assembled ? 0 : 1, false, hero, extras);
  let center = new THREE.Vector3();
  if (pts && pts.length) {
    pts.forEach(pt => center.add(pt));
    center.multiplyScalar(1 / pts.length);
  }
  return { center, axes: [f.right.clone(), f.front.clone(), f.up.clone()], pts };
}

function projectedHullAlignDeg(cam, pts) {
  if (!pts || pts.length < 8) return 0;
  const v = new THREE.Vector3();
  const proj = [];
  for (const pt of pts) {
    v.copy(pt).project(cam);
    if (!isFinite(v.x) || !isFinite(v.y)) continue;
    if (Math.abs(v.x) > 1.45 || Math.abs(v.y) > 1.45) continue;
    proj.push({ x: v.x, z: v.y });
  }
  if (proj.length < 8) return 0;
  const uniq = [];
  const seen = new Set();
  for (const pt of proj) {
    const k = pt.x.toFixed(4) + ',' + pt.z.toFixed(4);
    if (seen.has(k)) continue;
    seen.add(k);
    uniq.push(pt);
  }
  uniq.sort((a, b) => (a.x === b.x ? a.z - b.z : a.x - b.x));
  if (uniq.length < 4) return 0;
  const cross = (o, a, b) => (a.x - o.x) * (b.z - o.z) - (a.z - o.z) * (b.x - o.x);
  const lower = [];
  for (const pt of uniq) {
    while (lower.length >= 2 && cross(lower[lower.length - 2], lower[lower.length - 1], pt) <= 0) lower.pop();
    lower.push(pt);
  }
  const upper = [];
  for (let i = uniq.length - 1; i >= 0; i--) {
    const pt = uniq[i];
    while (upper.length >= 2 && cross(upper[upper.length - 2], upper[upper.length - 1], pt) <= 0) upper.pop();
    upper.push(pt);
  }
  upper.pop(); lower.pop();
  const hull = lower.concat(upper);
  if (hull.length < 4) return 0;
  let bestArea = Infinity, bestAng = 0;
  for (let i = 0; i < hull.length; i++) {
    const a = hull[i], b = hull[(i + 1) % hull.length];
    const edgeAng = Math.atan2(b.z - a.z, b.x - a.x);
    const c = Math.cos(-edgeAng), sn = Math.sin(-edgeAng);
    let minX = Infinity, maxX = -Infinity, minZ = Infinity, maxZ = -Infinity;
    for (const pt of hull) {
      const x = pt.x * c - pt.z * sn;
      const z = pt.x * sn + pt.z * c;
      if (x < minX) minX = x; if (x > maxX) maxX = x;
      if (z < minZ) minZ = z; if (z > maxZ) maxZ = z;
    }
    const area = (maxX - minX) * (maxZ - minZ);
    if (area < bestArea - 1e-12) {
      bestArea = area;
      let ang = edgeAng;
      while (ang > Math.PI / 2) ang -= Math.PI;
      while (ang < -Math.PI / 2) ang += Math.PI;
      if (ang > Math.PI / 4) ang -= Math.PI / 2;
      if (ang < -Math.PI / 4) ang += Math.PI / 2;
      bestAng = ang;
    }
  }
  return Math.abs(bestAng) * 180 / Math.PI;
}

function assertPlanAxesAligned(S, parts, p) {
  if (allowsInplane(p)) return;
  const plan = p && p._cam_plan;
  if (!plan || !plan.blocks || !plan.beats) return;
  const beats = plan.beats;
  const lastIdx = beats.length - 1;
  const issues = [];
  const cam = S.camera;
  const saved = {
    pos: cam.position.clone(), quat: cam.quaternion.clone(),
    up: cam.up.clone(), fov: cam.fov,
  };
  for (const b of beats) {
    const fr = plan.blocks[b.block_id];
    if (!fr) continue;
    const assembled = b.idx === 0 || b.idx === lastIdx;
    const extras = (!assembled && isPcbFocusBeat(b))
      ? { presentPcb: true, presentView: b.view || fr.view }
      : null;
    const axesInfo = focusWorldAxes(parts, p, b, extras, assembled, planFrame(p));
    const pts = axesInfo.pts || [];
    placeFrameCamera(S, fr);
    const axisDeg = projectedAxisAlignDeg(cam, pts, axesInfo.axes, axesInfo.center);
    const hullPts = (pts && pts.length >= 8) ? pts : collectStatePoints(
      parts, p, assembled ? 0 : 1, false, heroAllowForBeat(b), extras,
    );
    const hullDeg = projectedHullAlignDeg(cam, hullPts);
    const deg = Math.max(axisDeg, hullDeg);
    b.projected_axis_deg = Math.round(axisDeg * 10) / 10;
    b.projected_hull_deg = Math.round(hullDeg * 10) / 10;
    if (deg > PLAN_AXIS_ALIGN_MAX + 1e-6) {
      const who = Array.isArray(b.focus) && b.focus.length ? b.focus.join('+') : (b.angle || 'shot');
      issues.push(`${who} (${b.angle}): projected axis ${axisDeg.toFixed(1)}° / hull ${hullDeg.toFixed(1)}° (max ${PLAN_AXIS_ALIGN_MAX}°)`);
    }
  }
  cam.position.copy(saved.pos);
  cam.quaternion.copy(saved.quat);
  cam.up.copy(saved.up);
  cam.fov = saved.fov;
  cam.updateProjectionMatrix();
  cam.updateMatrixWorld(true);
  if (issues.length) {
    throw new Error('assembly: plan axis alignment failed: ' + issues.join('; '));
  }
}

function buildCamPlan(S, parts, p) {
  const beats = resolveBeats(p);
  const lastIdx = beats.length - 1;
  const hookView = hookViewFromAuthored(p);
  const frame = productFrame(p);
  p._product_frame = {
    up: frame.up.toArray(),
    front: frame.front.toArray(),
    right: frame.right.toArray(),
  };
  const views = {};
  CAM_ANGLES.forEach(a => { views[a] = viewFromAngle(a, frame); });
  const hookAngle = classifyView(hookView, frame);
  // Presets live in the product frame. Do not overwrite 'front' (or any
  // preset) with the raw authored hook vector — that leaked the hook's
  // leftover yaw into every front shot and turned 'top' into a 3/4 tilt.
  const center = new THREE.Vector3();
  let nC = 0;
  parts.forEach(q => {
    if (!q.pos) return;
    center.x += q.pos[0]; center.y += q.pos[1]; center.z += q.pos[2]; nC += 1;
  });
  if (nC) center.multiplyScalar(1 / nC);

  const home = 'front';
  const out = [];
  for (const beat of beats) {
    const pts = pointsForBeat(parts, beat, lastIdx, p);
    const scores = {};
    CAM_ANGLES.forEach(a => { scores[a] = scoreView(S.camera, views[a], center, pts, frame, p); });
    let angle = home, justified = true, reason;
    if (beat.idx === 0) {
      angle = hookAngle;
      reason = `hook opening (${angle})`;
    } else if (beat.idx === lastIdx) {
      angle = out[0].angle;
      reason = 'loop matches hook';
    } else {
      // Front is home. Switch away only when this beat has named focus parts
      // AND another view shows them clearly more (>= CAM_CLEAR x vs front).
      // Wide / explode beats with no isolate stay front; the next beat
      // returns to front unless it has its own justification.
      const isolateFocus = Array.isArray(beat.names) && beat.names.length;
      const homeScore = scores[home] || 0;
      if (!isolateFocus) {
        angle = home;
        reason = `home ${home}; no isolate focus to justify a new angle`;
      } else {
        let best = home, bestScore = homeScore;
        for (const a of CAM_ANGLES) {
          if (a === home) continue;
          const s = scores[a] || 0;
          if (s > bestScore) { best = a; bestScore = s; }
        }
        if (best !== home && ((homeScore <= 1e-8 && bestScore > 0) || bestScore >= homeScore * CAM_CLEAR)) {
          angle = best;
          const ratio = homeScore > 1e-8 ? (bestScore / homeScore) : Infinity;
          reason = `${best} shows focus ${ratio === Infinity ? 'new' : ratio.toFixed(2) + 'x'} vs ${home}`;
        } else {
          angle = home;
          if (best !== home) reason = `home ${home}; ${best} only ${(bestScore / Math.max(homeScore, 1e-8)).toFixed(2)}x (need ${CAM_CLEAR}x)`;
          else reason = `home ${home}; no other angle is ${CAM_CLEAR}x more visible`;
        }
      }
    }
    // Every shot: one constant-speed, very slow push-in. A new angle only
    // arrives by a hard cut at the beat boundary (fresh view + path here).
    // Reveal motion is the object's job; the camera never hunts for a part.
    const move = 'push-in';
    const view = views[angle];
    const dist = 8;
    function posAt(k) {
      const scale = (move === 'push-in') ? (1 - CAM_PUSH * k) : 1;
      return center.clone().addScaledVector(view, -dist * scale).toArray().map(v => Math.round(v * 1000) / 1000);
    }
    const path = [
      { u: +beat.u0.toFixed(5), pos: posAt(0) },
      { u: +((beat.u0 + beat.u1) / 2).toFixed(5), pos: posAt(0.5) },
      { u: +beat.u1.toFixed(5), pos: posAt(1) },
    ];
    out.push({
      idx: beat.idx, u0: +beat.u0.toFixed(5), u1: +beat.u1.toFixed(5),
      focus: beat.names == null ? null : beat.names,
      label: beat.label || null,
      angle, reason, move, justified,
      view: view.toArray().map(v => Math.round(v * 1000) / 1000),
      scores: Object.fromEntries(CAM_ANGLES.map(a => [a, Math.round((scores[a] || 0) * 1000) / 1000])),
      path,
    });
  }
  // At most one excursion away from home (front) per episode: optionally one
  // contiguous block on a single justified angle, then front until the end.
  // Pick the block that covers the most justified beats; everything outside
  // it stays front (isolate zoom still frames the focus part from front).
  function restamp(b, angle, reason) {
    const view = views[angle];
    const move = b.move || 'push-in';
    b.angle = angle;
    b.reason = reason;
    b.justified = true;
    b.view = view.toArray().map(v => Math.round(v * 1000) / 1000);
    function posAt(k) {
      const scale = (move === 'push-in') ? (1 - CAM_PUSH * k) : 1;
      return center.clone().addScaledVector(view, -8 * scale).toArray().map(v => Math.round(v * 1000) / 1000);
    }
    b.path = [
      { u: +b.u0.toFixed(5), pos: posAt(0) },
      { u: +((b.u0 + b.u1) / 2).toFixed(5), pos: posAt(0.5) },
      { u: +b.u1.toFixed(5), pos: posAt(1) },
    ];
  }
  let best = null;
  for (const ang of CAM_ANGLES) {
    if (ang === home) continue;
    const idxs = [];
    out.forEach((b, i) => { if (b.angle === ang && b.justified) idxs.push(i); });
    if (!idxs.length) continue;
    const lo = idxs[0], hi = idxs[idxs.length - 1];
    const cand = { angle: ang, lo, hi, count: idxs.length, span: hi - lo };
    if (!best
        || cand.count > best.count
        || (cand.count === best.count && cand.span > best.span)
        || (cand.count === best.count && cand.span === best.span && cand.lo < best.lo)) {
      best = cand;
    }
  }
  if (best) {
    const cover = [];
    for (let i = best.lo; i <= best.hi; i++) {
      const f = out[i].focus;
      if (!Array.isArray(f) || f.length <= 1) continue;
      f.forEach(n => { if (n && !cover.includes(n)) cover.push(n); });
    }
    const cells = cover.filter(n => /^cell/i.test(n));
    const blockFrame = cells.length ? cells : (cover.length ? cover : null);
    for (let i = 0; i < out.length; i++) {
      if (i >= best.lo && i <= best.hi) {
        const pcbOnly = Array.isArray(out[i].focus) && out[i].focus.some(n => /^(pcm|bms|pcb)$/i.test(n || ''))
          && !out[i].focus.some(n => /^cell/i.test(n || ''));
        if (pcbOnly) {
          // A board under the stack is invisible from top. Return this
          // isolate to front (still one top excursion on cells/heat).
          if (out[i].angle !== home) {
            restamp(out[i], home, `home ${home}; pcb isolate returns to front so the board is visible`);
          }
        } else if (out[i].angle !== best.angle) {
          restamp(out[i], best.angle, `same ${best.angle} excursion (${best.count} justified beats)`);
        }
        out[i].closeup = Array.isArray(out[i].focus) && out[i].focus.length === 1 && !pcbOnly;
        out[i].block_frame = pcbOnly ? null : blockFrame;
      } else if (out[i].angle !== home) {
        restamp(out[i], home, `home ${home}; outside the one ${best.angle} excursion`);
      }
    }
    function nearestCellCluster(target, count) {
      const cells = parts.filter(q => /^cell\d+$/i.test((q.ps && q.ps.name) || '') && q.pos);
      const tgt = cells.find(q => q.ps.name === target);
      if (!tgt) return [target];
      const others = cells.filter(q => q.ps.name !== target);
      const layer = others.filter(q => Math.abs(q.pos[2] - tgt.pos[2]) < 0.8);
      const pool = layer.length >= Math.max(1, count - 1) ? layer : others;
      const byDist = pool.slice().sort((a, b) => {
        const da = (a.pos[0] - tgt.pos[0]) ** 2 + (a.pos[1] - tgt.pos[1]) ** 2;
        const db = (b.pos[0] - tgt.pos[0]) ** 2 + (b.pos[1] - tgt.pos[1]) ** 2;
        return da - db;
      });
      if (!byDist.length) return [target];
      // Compact L/cluster (not a long row) so the step-in from a 2x3
      // module stays near the 1.5x scale budget.
      const first = byDist[0];
      const otherRow = byDist.find(q => Math.abs(q.pos[1] - tgt.pos[1]) > 0.4 && q !== first) || byDist[1];
      const names = [target, first.ps.name];
      if (otherRow && count >= 3) names.push(otherRow.ps.name);
      return names;
    }
    // Step a single-cell close-up in from a module: show 2-3 nearest
    // cells, not one giant cell after a whole rack.
    for (let i = 0; i < out.length; i++) {
      if (!out[i].closeup) continue;
      const f = out[i].focus;
      if (!Array.isArray(f) || f.length !== 1 || !/^cell/i.test(f[0])) continue;
      const prev = (i > 0 && out[i - 1].angle === out[i].angle) ? out[i - 1] : null;
      const prevNames = prev
        ? (Array.isArray(prev.focus) && prev.focus.length ? prev.focus : (prev.block_frame || []))
        : [];
      const prevCells = prevNames.filter(n => /^cell/i.test(n));
      if (prev && prev.closeup && prevCells.length > 0 && prevCells.length <= 3) continue;
      out[i].focus = nearestCellCluster(f[0], 3);
    }
  }
  // Plan-time check: a focus beat must be shot from the angle where its
  // focus part is the largest unoccluded part. If not, try home (front)
  // — returning a buried board to front is still one excursion.
  const savedCam = {
    pos: S.camera.position.clone(),
    quat: S.camera.quaternion.clone(),
    up: S.camera.up.clone(),
  };
  function evaluateFocusVisibility(beat) {
    const names = beat.focus;
    if (!Array.isArray(names) || !names.length) {
      beat.focus_visible_ok = true;
      return;
    }
    const assembled = beat.idx === 0 || beat.idx === lastIdx;
    const gK = assembled ? 0 : ((p.timeline && p.timeline.ghost_scale) || 0.35);
    const view = viewVec(beat.view);
    const saves = savePartXforms(parts);
    const visible = [];
    const allow = visibleAllowForBeat(beat, parts);
    parts.forEach(q => {
      if (!q.holder || q._absorbed) return;
      q.holder.position.set(
        q.pos[0] + q.ex[0] * gK,
        q.pos[1] + q.ex[1] * gK,
        q.pos[2] + q.ex[2] * gK,
      );
      q.holder.rotation.set(q.rot[0], q.rot[1], q.rot[2], 'ZYX');
      if (!assembled && isPcbFocusBeat(beat) && isPcbPart(q.ps)) applyPcbPresent(q, view);
      q.holder.updateWorldMatrix(true, true);
      if (allow.has(q.ps && q.ps.name)) visible.push(q);
    });
    const pts = collectWorldPoints(visible.map(q => ({ q, name: q.ps && q.ps.name })));
    const hero = visible.filter(q => names.includes(q.ps && q.ps.name));
    const heroPts = collectWorldPoints(hero.map(q => ({ q, name: q.ps && q.ps.name })));
    const fr = framePointsToSafeBox(S, p, (heroPts.length ? heroPts : pts), beat.view || view.toArray(), beat.angle || home);
    if (fr) {
      const look = new THREE.Vector3(...fr.look);
      const v = new THREE.Vector3(...fr.view);
      S.camera.up.fromArray(fr.up);
      S.camera.position.copy(look).addScaledVector(v, -fr.dist);
      S.camera.lookAt(look);
      if (fr.fov) S.camera.fov = fr.fov;
      S.camera.updateProjectionMatrix();
      S.camera.updateMatrixWorld(true);
    } else {
      const lookingDown = isLookingDown(view, planFrame(p));
      const up = camUpForAngle(beat.angle || (lookingDown ? 'top' : 'front'), view, planFrame(p), p);
      S.camera.up.copy(up);
      S.camera.position.copy(center).addScaledVector(view, -8);
      S.camera.lookAt(center);
      S.camera.updateMatrixWorld(true);
    }
    const areas = splatUnoccludedAreas(S.camera, visible);
    restorePartXforms(parts, saves);
    const vis = focusVisibilityFromAreas(areas, names);
    beat.focus_visible_ok = vis.focus_visible_ok;
    beat.focus_area = vis.focus_area;
    beat.largest_part = vis.largest_part;
    beat.largest_area = vis.largest_area;
  }
  for (const beat of out) {
    evaluateFocusVisibility(beat);
    if (beat.focus_visible_ok !== false) continue;
    if ((beat.angle || home) === home) continue;
    restamp(beat, home, `home ${home}; focus not the largest unoccluded part from ${beat.angle}`);
    evaluateFocusVisibility(beat);
  }
  S.camera.position.copy(savedCam.pos);
  S.camera.quaternion.copy(savedCam.quat);
  S.camera.up.copy(savedCam.up);
  S.camera.updateMatrixWorld(true);
  return {
    hook_angle: hookAngle,
    home_angle: home,
    center: center.toArray().map(v => Math.round(v * 1000) / 1000),
    frame: {
      up: frame.up.toArray().map(v => Math.round(v * 1000) / 1000),
      front: frame.front.toArray().map(v => Math.round(v * 1000) / 1000),
      right: frame.right.toArray().map(v => Math.round(v * 1000) / 1000),
    },
    beats: out,
  };
}

function splatUnoccludedAreas(cam, parts) {
  const GW = 96, GH = 170;
  const depth = new Float32Array(GW * GH);
  depth.fill(1e9);
  const owner = new Int32Array(GW * GH);
  owner.fill(-1);
  const v = new THREE.Vector3();
  const inv = cam.matrixWorldInverse;
  const near = cam.near || 0.05;
  (parts || []).forEach((q, i) => {
    if (!q || !q.holder || q._absorbed) return;
    const pts = collectWorldPoints([{ q, name: q.ps && q.ps.name }]);
    for (const pt of pts) {
      v.copy(pt).applyMatrix4(inv);
      const d = -v.z;
      if (!(d > near)) continue;
      v.copy(pt).project(cam);
      if (!isFinite(v.x) || !isFinite(v.y)) continue;
      if (v.x < -1 || v.x > 1 || v.y < -1 || v.y > 1) continue;
      const x = Math.min(GW - 1, Math.max(0, Math.floor((v.x * 0.5 + 0.5) * GW)));
      const y = Math.min(GH - 1, Math.max(0, Math.floor((-v.y * 0.5 + 0.5) * GH)));
      const k = y * GW + x;
      if (d < depth[k]) { depth[k] = d; owner[k] = i; }
    }
  });
  const areas = {};
  (parts || []).forEach((q, i) => {
    const nm = q && q.ps && q.ps.name;
    if (!nm) return;
    let n = 0;
    for (let k = 0; k < owner.length; k++) if (owner[k] === i) n++;
    areas[nm] = n;
  });
  return areas;
}

function focusFamilyHas(nm, names) {
  if (!nm) return false;
  if (names.includes(nm)) return true;
  const pcb = names.some(n => /^(pcm|bms|pcb)$/i.test(n || ''));
  const cell = names.some(n => /^cell/i.test(n || ''));
  if (pcb) return /^(pcm|bms|pcb)$/i.test(nm);
  if (cell) return isCellModuleName(nm);
  return false;
}

function focusVisibilityFromAreas(areas, names) {
  let largestName = null, largestArea = -1;
  let namedFocusArea = 0;
  for (const [nm, a] of Object.entries(areas || {})) {
    const area = a || 0;
    if (area > largestArea) { largestArea = area; largestName = nm; }
    if (names.includes(nm)) namedFocusArea += area;
  }
  const ok = !!largestName && focusFamilyHas(largestName, names) && namedFocusArea > 0;
  return {
    focus_visible_ok: ok,
    focus_area: namedFocusArea,
    largest_part: largestName,
    largest_area: largestArea,
  };
}

function isHeatBeat(p) {
  const beat = p && p._cam_beat;
  const labels = [p && p.shot_label, p && p.label, beat && beat.label];
  return labels.some(x => /glow|heat|runaway|thermal/i.test(String(x || '')));
}

function applyHeatAppearance(parts, heatLight, p) {
  const emitK = heatEmitScaleOf(p);
  const lightK = heatLightScaleOf(p);
  // Emission lives on the visible cell body (wrapper + cap meshes), not
  // a blown-out point light. A dim light only tints neighbors; tone
  // mapping stays on so nothing clips to white.
  const cells = (parts || []).filter(q => q && q.holder && /^cell\d+$/i.test(((q.ps && q.ps.name) || '')));
  let hottest = null, hotAmt = 0;
  for (const q of cells) {
    const heatAmt = q._heatAmt || 0;
    if (heatAmt > hotAmt) { hotAmt = heatAmt; hottest = q; }
    const t = Math.max(0, Math.min(1, heatAmt / 2.4));
    const s = t * t * (3 - 2 * t);
    const mats = [];
    (q.mats || []).forEach((m) => { if (m && mats.indexOf(m) < 0) mats.push(m); });
    if (q.holder) {
      q.holder.traverse((o) => {
        const list = [].concat(o.material || []);
        list.forEach((m) => { if (m && mats.indexOf(m) < 0) mats.push(m); });
      });
    }
    mats.forEach((m) => {
      if (!m) return;
      if (m.userData && m.userData.heatHalo) {
        m.opacity = 0;
        m.visible = false;
        return;
      }
      if (s <= 1e-4) return;
      const isCap = !!(m.userData && m.userData.cellCap);
      m.emissive.setRGB(0.96, 0.34, 0.06);
      // Body/wrap is what the camera sees on the cylinder; caps stay
      // readable metal with a weaker glow.
      m.emissiveIntensity = isCap
        ? Math.min(0.48 * emitK, s * 0.55 * emitK)
        : Math.min(0.92 * emitK, (0.22 + s * 0.70) * emitK);
      if (m.color && q.col0) {
        const idx = q.mats.indexOf(m);
        const base = (idx >= 0 && q.col0[idx]) ? q.col0[idx] : m.color;
        const hot = new THREE.Color(0.62, 0.20, 0.06);
        // Body albedo must give way to the ember colour: emission added over a
        // mostly-blue wrap reads lavender, not hot (hs_021 heat mid p90 rgb
        // ~200/184/240), so the body lerps nearly all the way at full heat.
        m.color.copy(base).lerp(hot, Math.min(isCap ? 0.85 : 0.94, s * (isCap ? 0.18 : 0.92) * emitK));
      }
    });
  }
  if (heatLight) {
    if (hottest && hotAmt > 0.05) {
      hottest.holder.updateWorldMatrix(true, true);
      const wp = new THREE.Vector3();
      hottest.holder.getWorldPosition(wp);
      wp.z += 1.1;
      heatLight.position.copy(wp);
      heatLight.intensity = Math.min(0.28, 0.04 + hotAmt * 0.08) * lightK;
      heatLight.visible = true;
    } else {
      heatLight.intensity = 0;
      heatLight.visible = false;
    }
  }
}

function applyBeatCamera(S, parts, p, u) {
  if (!p._cam_plan) {
    p._cam_plan = buildCamPlan(S, parts, p);
    if (typeof window !== 'undefined') window.__camPlan = p._cam_plan;
  }
  const beats = p._cam_plan.beats;
  let beat = beats[0];
  for (const b of beats) if (u + 1e-9 >= b.u0) beat = b;
  p._cam_beat = beat;
  const view = new THREE.Vector3(...beat.view);
  const center = new THREE.Vector3(...(p._cam_plan.center || [0, 0, 0]));
  // Compose from a canonical distance so a leftover close-up cannot put
  // the camera inside other geometry before isolate / auto-frame run.
  const dist = 8;
  S.camera.up.copy(camUpForAngle(beat.angle || 'front', view, planFrame(p), p));
  S.camera.position.copy(center).addScaledVector(view, -dist);
  S.camera.lookAt(center);
  S.camera.updateMatrixWorld(true);
}

function ndcTiltX(cam) {
  const fov = ((cam.fov > 1 ? cam.fov : 40) * Math.PI) / 180;
  return -Math.atan(TARGET_NDC_Y * Math.tan(fov / 2));
}

function lookAtFocus(cam, look, upArr, lookingDownFlag) {
  const viewGuess = cam.position.clone().sub(look);
  const lookingDown = lookingDownFlag != null
    ? !!lookingDownFlag
    : Math.abs(viewGuess.z) > 0.72 * Math.max(viewGuess.length(), 1e-6);
  if (upArr && upArr.length >= 3) cam.up.fromArray(upArr);
  else if (lookingDown) cam.up.set(0, 1, 0);
  else cam.up.set(0, 0, 1);
  cam.lookAt(look);
  // Keep a true top-down axis: pitching here is what made the pack
  // look diagonally tilted / orbiting.
  if (!lookingDown) cam.rotateX(ndcTiltX(cam));
  cam.updateMatrixWorld(true);
}

function beatResetsPush(beats, beat) {
  if (!beat || !beats || !beats.length) return true;
  const prev = beats[beat.idx - 1];
  if (!prev) return true;
  if ((prev.angle || 'front') !== (beat.angle || 'front')) return true;
  if (!!prev.closeup !== !!beat.closeup) return true;
  const prevFocus = Array.isArray(prev.focus) ? prev.focus : [];
  const curFocus = Array.isArray(beat.focus) ? beat.focus : [];
  // Same-angle module holds share a block; restarting the 12% pull-back
  // at every cut reads as a push-in that then reverses.
  if (!beat.closeup && !prev.closeup) return false;
  const a = prevFocus.slice().sort().join(',');
  const b = curFocus.slice().sort().join(',');
  return a !== b;
}

function liveFocusScale(cam, parts, p, W, H) {
  if (!cam || !parts || !parts.length) return null;
  const beat = p && p._cam_beat;
  const want = (beat && Array.isArray(beat.focus) && beat.focus.length) ? beat.focus
    : resolveFocusNames(p && p.focus_parts, 0);
  const allow = (Array.isArray(want) && want.length) ? new Set(want) : null;
  const v = new THREE.Vector3();
  const box = new THREE.Box3();
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity, n = 0;
  for (const q of parts) {
    if (!q || !q.holder || q.holder.visible === false) continue;
    const nm = q.ps && q.ps.name;
    if (allow && nm && !allow.has(nm) && !/^tray|holder|rack$/i.test(nm || '')) continue;
    let op = 0;
    (q.mats || []).forEach(m => { if (m && m.opacity > op) op = m.opacity; });
    if (op < 0.12) continue;
    q.holder.updateWorldMatrix(true, true);
    box.setFromObject(q.holder, true);
    if (box.isEmpty()) continue;
    const mn = box.min, mx = box.max;
    for (let i = 0; i < 8; i++) {
      v.set(i & 1 ? mx.x : mn.x, i & 2 ? mx.y : mn.y, i & 4 ? mx.z : mn.z).project(cam);
      if (!isFinite(v.x) || !isFinite(v.y)) continue;
      const x = v.x * 0.5 + 0.5, y = -v.y * 0.5 + 0.5;
      if (x < x0) x0 = x; if (y < y0) y0 = y;
      if (x > x1) x1 = x; if (y > y1) y1 = y;
      n += 1;
    }
  }
  if (!n) return null;
  return Math.max(x1 - x0, y1 - y0);
}

function applyBeatPush(S, p, u, parts) {
  const beat = p._cam_beat;
  if (!beat || p.camera_rules === false) return;
  const framed = p._cam_framed;
  const lookArr = (framed && framed.look) || p._cam_look || ((p._cam_plan && p._cam_plan.center) || null);
  if (!lookArr) return;
  const look = new THREE.Vector3(...lookArr);
  const framedPos = (framed && framed.pos)
    ? new THREE.Vector3(...framed.pos)
    : S.camera.position.clone();
  // Push along the camera-to-focus-centroid axis (not the tilted look
  // direction after rotateX). The subject stays centered and only grows.
  const axis = framedPos.clone().sub(look);
  const base = axis.length();
  if (!(base > 1e-4)) return;
  axis.multiplyScalar(1 / base);
  // One constant push-in across the whole angle block so cuts inside
  // the block keep scale ~1.0. The framed pose is the START; the camera
  // only moves closer (end = 1 - CAM_PUSH of the framed distance).
  const beats = (p._cam_plan && p._cam_plan.beats) || [];
  const block = beats.filter(b => b.block_id === beat.block_id);
  const useHookStart = beat.idx === 0 && framed && p._cam_plan && p._cam_plan.hook_camera;
  const useLoopEnd = beatUsesHookCamera(beat, p) && beat.idx !== 0 && framed;
  const u0 = (useHookStart || useLoopEnd) ? beat.u0 : (block.length ? block[0].u0 : beat.u0);
  const u1 = (useHookStart || useLoopEnd) ? beat.u1 : (block.length ? block[block.length - 1].u1 : beat.u1);
  const tRaw = clamp01((u - u0) / Math.max(1e-6, u1 - u0));
  // Hook: start at hook_camera and push in. Loop: reverse that so the
  // last frame is exactly hook_camera (same pose as hook frame 0).
  const t = useLoopEnd ? (1 - tRaw) : tRaw;
  const blk = p._cam_plan && p._cam_plan.blocks && p._cam_plan.blocks[beat.block_id];
  const push = (framed && framed.push != null) ? framed.push
    : (beat && beat.push != null) ? beat.push
    : (blk && blk.push != null) ? blk.push
    : CAM_PUSH;
  const dist = base * (1 - push * pushScaleOf(p) * t);
  S.camera.position.copy(look).addScaledVector(axis, dist);
  if ((useHookStart || useLoopEnd) && framed.quat) {
    S.camera.quaternion.fromArray(framed.quat);
    if (framed.up) S.camera.up.fromArray(framed.up);
  } else {
    lookAtFocus(S.camera, look, framed && framed.up, framed && framed.looking_down);
  }
  S.camera.fov = (framed && framed.fov) || (S.camera.fov > 1 ? S.camera.fov : 40);
  S.camera.zoom = (framed && framed.zoom) || 1;
  S.camera.updateProjectionMatrix();
}

function rememberFramedPose(S, p) {
  const cam = S.camera;
  const beat = p._cam_beat;
  const look = p._cam_look || ((p._cam_plan && p._cam_plan.center) || cam.position.toArray());
  p._push_scale0 = null;
  cam.zoom = 1;
  cam.updateProjectionMatrix();
  p._cam_framed = {
    idx: beat ? beat.idx : -1,
    block_id: beat && beat.block_id != null ? beat.block_id : -1,
    pos: cam.position.toArray(),
    quat: cam.quaternion.toArray(),
    up: cam.up.toArray(),
    look: look.slice ? look.slice() : look,
    dist: cam.position.distanceTo(new THREE.Vector3(...look)),
    fov: cam.fov,
    zoom: cam.zoom || 1,
    push: (beat && beat.push != null) ? beat.push
      : (p._cam_plan && p._cam_plan.blocks && beat && p._cam_plan.blocks[beat.block_id]
         && p._cam_plan.blocks[beat.block_id].push),
    looking_down: (beatUsesHookCamera(beat, p) && p._cam_plan.hook_camera.looking_down != null)
      ? !!p._cam_plan.hook_camera.looking_down
      : !!(p._cam_plan && p._cam_plan.blocks && beat
        && p._cam_plan.blocks[beat.block_id]
        && p._cam_plan.blocks[beat.block_id].looking_down),
  };
}

function restoreFramedPose(S, p) {
  const f = p._cam_framed;
  if (!f) return false;
  const cam = S.camera;
  cam.position.fromArray(f.pos);
  cam.quaternion.fromArray(f.quat);
  cam.up.fromArray(f.up);
  if (f.fov) cam.fov = f.fov;
  cam.zoom = (f.zoom != null) ? f.zoom : 1;
  cam.updateProjectionMatrix();
  cam.updateMatrixWorld(true);
  return true;
}


const ISOLATE_SIBLING_FILL = 0.15;
const ISOLATE_CONTEXT_ALPHA = 0.08;

function projectPartScreen(cam, q, W, H) {
  if (!q || !q.holder) return null;
  const recs = [{ q, name: q.ps && q.ps.name }];
  const pts = collectWorldPoints(recs);
  if (!pts.length) return null;
  const inv = cam.matrixWorldInverse;
  const v = new THREE.Vector3();
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  let minD = Infinity, maxD = -Infinity, n = 0;
  const nearZ = Math.max(0.02, cam.near || 0.05);
  for (const pt of pts) {
    v.copy(pt).applyMatrix4(inv);
    const depth = -v.z;
    if (!(depth > nearZ) || !isFinite(depth)) continue;
    v.copy(pt).project(cam);
    if (!isFinite(v.x) || !isFinite(v.y)) continue;
    const x = (v.x * 0.5 + 0.5) * W;
    const y = (-v.y * 0.5 + 0.5) * H;
    if (x < x0) x0 = x; if (y < y0) y0 = y;
    if (x > x1) x1 = x; if (y > y1) y1 = y;
    if (depth < minD) minD = depth;
    if (depth > maxD) maxD = depth;
    n += 1;
  }
  if (!n) return null;
  return { x0, y0, x1, y1, w: x1 - x0, h: y1 - y0, area: Math.max(0, x1 - x0) * Math.max(0, y1 - y0), minD, maxD, n };
}

function hidePart(q) {
  if (!q || !q.holder) return;
  q.holder.visible = false;
  (q.mats || []).forEach(m => {
    if (!m) return;
    m.opacity = 0;
    m.depthWrite = false;
    m.transparent = true;
  });
}

function fadePart(q, a) {
  if (!q || !q.holder) return;
  q.holder.visible = true;
  (q.mats || []).forEach(m => {
    if (!m) return;
    m.opacity = Math.min(m.opacity == null ? 1 : m.opacity, a);
    m.transparent = true;
    m.depthWrite = false;
  });
}

function dimPart(q, shade) {
  // Opaque context: fully written, no alpha stacking, just darker.
  if (!q || !q.holder) return;
  const k = (shade == null) ? 0.48 : shade;
  q.holder.visible = true;
  q._smokeAmt = 0;
  (q.mats || []).forEach((m, j) => {
    if (!m) return;
    if (m.userData && m.userData.heatHalo) return;
    m.opacity = 1;
    m.transparent = false;
    m.depthWrite = true;
    if (q.col0 && q.col0[j]) m.color.copy(q.col0[j]).multiplyScalar(k);
    m.needsUpdate = true;
  });
}

const CREAM_RGB = [244 / 255, 239 / 255, 228 / 255];
const CREAM_U8 = [244, 239, 228];
const SOLID_DIST = 155;
const GHOST_LO = 48;
const FOCUS_GHOST_RATIO = 1.2;
const CAPTION_CLIP_Y = 0.64;

function washContextPart(q, amount) {
  // Recede non-focus parts toward the cream studio: desaturate, lift, fade.
  // Darkening toward black (the old dim) raised cream-distance and made
  // context look more "solid" than the hero.
  if (!q || !q.holder) return;
  const a = Math.max(0, Math.min(1, amount == null ? 0 : amount));
  const cream = new THREE.Color(CREAM_RGB[0], CREAM_RGB[1], CREAM_RGB[2]);
  const lift = 0.28 + 0.62 * a;
  const satKeep = 1 - 0.80 * a;
  const opacity = 1 - 0.78 * a;
  q.holder.visible = true;
  q._smokeAmt = 0;
  (q.mats || []).forEach((m, j) => {
    if (!m) return;
    if (m.userData && m.userData.heatHalo) { m.visible = false; return; }
    const src = (q.col0 && q.col0[j]) ? q.col0[j] : m.color;
    const col = src.clone();
    const lum = 0.2126 * col.r + 0.7152 * col.g + 0.0722 * col.b;
    col.setRGB(
      col.r * satKeep + lum * (1 - satKeep),
      col.g * satKeep + lum * (1 - satKeep),
      col.b * satKeep + lum * (1 - satKeep),
    );
    col.lerp(cream, lift);
    m.color.copy(col);
    m.opacity = Math.max(0.06, opacity);
    m.transparent = m.opacity < 0.98;
    m.depthWrite = m.opacity > 0.88;
    m.needsUpdate = true;
  });
}

function isolateNeedsContrastTune(beat) {
  const names = beat && (beat.focus || beat.names);
  if (!Array.isArray(names) || !names.length) return false;
  return names.some(n => /^(pcm|bms|pcb)$/i.test(n || '')) || names.some(n => /_close/i.test(n || ''));
}

function dilateMask(mask, W, H, r) {
  const out = new Uint8Array(mask);
  if (!(r > 0)) return out;
  for (let y = 0; y < H; y++) {
    for (let x = 0; x < W; x++) {
      if (!mask[y * W + x]) continue;
      const y0 = Math.max(0, y - r), y1 = Math.min(H - 1, y + r);
      const x0 = Math.max(0, x - r), x1 = Math.min(W - 1, x + r);
      for (let yy = y0; yy <= y1; yy++) {
        for (let xx = x0; xx <= x1; xx++) out[yy * W + xx] = 1;
      }
    }
  }
  return out;
}

function measureFocusGhostContrast(S) {
  if (!S || !S.renderer || !S.W || !S.H) return { sc: 0, gc: 0, solidN: 0, ghostN: 0, ratio: Infinity };
  if (typeof S.render === 'function') S.render();
  else S.renderer.render(S.scene, S.camera);
  const gl = S.renderer.getContext();
  const W = S.W, H = S.H;
  const buf = new Uint8Array(W * H * 4);
  gl.readPixels(0, 0, W, H, gl.RGBA, gl.UNSIGNED_BYTE, buf);
  const cap = Math.floor(H * CAPTION_CLIP_Y);
  const solid = new Uint8Array(W * H);
  const ghost0 = new Uint8Array(W * H);
  const luma = new Float32Array(W * H);
  for (let y = 0; y < H; y++) {
    const imgY = H - 1 - y;
    for (let x = 0; x < W; x++) {
      const si = (y * W + x) * 4;
      const di = imgY * W + x;
      const r = buf[si], g = buf[si + 1], b = buf[si + 2];
      luma[di] = (r + g + b) / 3;
      if (imgY >= cap) continue;
      const dist = Math.abs(r - CREAM_U8[0]) + Math.abs(g - CREAM_U8[1]) + Math.abs(b - CREAM_U8[2]);
      if (dist > SOLID_DIST) solid[di] = 1;
      else if (dist > GHOST_LO) ghost0[di] = 1;
    }
  }
  const halo = dilateMask(solid, W, H, 1);
  let solidN = 0, ghostN = 0, sSum = 0, sSq = 0, gSum = 0, gSq = 0;
  for (let i = 0; i < solid.length; i++) {
    if (solid[i]) {
      solidN += 1; sSum += luma[i]; sSq += luma[i] * luma[i];
    } else if (ghost0[i] && !halo[i]) {
      ghostN += 1; gSum += luma[i]; gSq += luma[i] * luma[i];
    }
  }
  const sc = solidN ? Math.sqrt(Math.max(0, sSq / solidN - (sSum / solidN) ** 2)) : 0;
  const gc = ghostN ? Math.sqrt(Math.max(0, gSq / ghostN - (gSum / ghostN) ** 2)) : 0;
  const ratio = (ghostN >= 80 && gc > 1e-6) ? (sc / gc) : Infinity;
  return { sc, gc, solidN, ghostN, ratio };
}

function posePartsForBeat(parts, p, beat, lastIdx) {
  const assembled = beat.idx === 0 || beat.idx === lastIdx;
  const gK = assembled ? 0 : (((p.timeline && p.timeline.ghost_scale) != null) ? p.timeline.ghost_scale : 0.35);
  (parts || []).forEach(q => {
    if (!q.holder) return;
    q.holder.position.set(
      q.pos[0] + q.ex[0] * gK,
      q.pos[1] + q.ex[1] * gK,
      q.pos[2] + q.ex[2] * gK,
    );
    q.holder.rotation.set(q.rot[0], q.rot[1], q.rot[2], 'ZYX');
    q.holder.visible = !q._absorbed;
  });
  if (!assembled) applyPcbPresentForBeat(parts, beat);
  (parts || []).forEach(q => { if (q.holder) q.holder.updateWorldMatrix(true, true); });
}

function hideBlockContext(p, beat, parts) {
  const focus = new Set((beat && beat.focus) || []);
  const hide = [];
  visibleAllowForBeat(beat, parts).forEach(nm => { if (!focus.has(nm)) hide.push(nm); });
  const beats = (p._cam_plan && p._cam_plan.beats) || [];
  for (const b of beats) {
    if (b.block_id !== beat.block_id) continue;
    const cur = new Set(b.hide_overflow_parts || []);
    hide.forEach(n => cur.add(n));
    b.hide_overflow_parts = [...cur];
  }
  return hide;
}

function measureBeatFocusGhost(S, parts, p, beat, lastIdx) {
  posePartsForBeat(parts, p, beat, lastIdx);
  p._cam_beat = beat;
  applyBlockFrame(S, p);
  applyIsolateVisibility(S, parts, p);
  return measureFocusGhostContrast(S);
}

function beatsOverlappingWindow(p, beats) {
  const w = p && p.window;
  if (!w || !Array.isArray(w)) return beats.slice();
  return beats.filter(b => (b.u1 > w[0] + 1e-6) && (b.u0 < w[1] - 1e-6));
}

function tuneFocusGhostContrast(S, parts, p) {
  if (!p || !p._cam_plan || p.auto_frame === false) return;
  const beats = p._cam_plan.beats || [];
  const lastIdx = beats.length - 1;
  const targets = beatsOverlappingWindow(p, beats).filter(isolateNeedsContrastTune);
  if (!targets.length) return;
  if (!p._cam_plan.ghost_tune) p._cam_plan.ghost_tune = { amount: 0, hide: false };
  const savedBeat = p._cam_beat;
  const cam = S.camera;
  const savedCam = {
    pos: cam.position.clone(), quat: cam.quaternion.clone(),
    up: cam.up.clone(), fov: cam.fov,
  };
  const saves = savePartXforms(parts);
  const steps = [0, 0.25, 0.45, 0.65, 0.85];
  const issues = [];
  try {
    for (const beat of targets) {
      let ok = false;
      let last = null;
      p._cam_plan.ghost_tune.hide = false;
      for (const amt of steps) {
        p._cam_plan.ghost_tune.amount = amt;
        last = measureBeatFocusGhost(S, parts, p, beat, lastIdx);
        beat.focus_contrast = Math.round(last.sc * 10) / 10;
        beat.ghost_contrast = Math.round(last.gc * 10) / 10;
        beat.ghost_n = last.ghostN;
        beat.focus_ghost_ratio = last.ratio === Infinity ? null : Math.round(last.ratio * 100) / 100;
        if (last.solidN < 80) continue;
        if (last.ratio >= FOCUS_GHOST_RATIO - 1e-6) { ok = true; break; }
      }
      if (!ok) {
        const hidden = hideBlockContext(p, beat, parts);
        p._cam_plan.ghost_tune.hide = true;
        p._cam_plan.ghost_tune.hidden = hidden;
        last = measureBeatFocusGhost(S, parts, p, beat, lastIdx);
        beat.focus_contrast = Math.round(last.sc * 10) / 10;
        beat.ghost_contrast = Math.round(last.gc * 10) / 10;
        beat.ghost_n = last.ghostN;
        beat.focus_ghost_ratio = last.ratio === Infinity ? null : Math.round(last.ratio * 100) / 100;
        beat.ghost_hidden = true;
        if (last.solidN >= 80 && last.ratio < FOCUS_GHOST_RATIO - 1e-6) {
          const who = (beat.focus || ['isolate']).join('+');
          issues.push(`${who}: focus contrast ${last.sc.toFixed(1)} < ${FOCUS_GHOST_RATIO}× ghost ${last.gc.toFixed(1)} (hidden context)`);
        } else {
          ok = true;
        }
      }
      void ok;
    }
  } finally {
    restorePartXforms(parts, saves);
    p._cam_beat = savedBeat;
    cam.position.copy(savedCam.pos);
    cam.quaternion.copy(savedCam.quat);
    cam.up.copy(savedCam.up);
    cam.fov = savedCam.fov;
    cam.updateProjectionMatrix();
    cam.updateMatrixWorld(true);
  }
  if (issues.length) {
    throw new Error('assembly: plan focus contrast failed: ' + issues.join('; '));
  }
}

function applyIsolateVisibility(S, parts, p) {
  const beat = p._cam_beat;
  const names = beat && beat.focus;
  if (p._contactBlob) {
    const lookingDown = isLookingDown(beat && beat.view, planFrame(p));
    p._contactBlob.visible = !(beat && beat.closeup) && !lookingDown;
  }
  if (!Array.isArray(names) || !names.length) {
    parts.forEach(q => { if (q.holder && !q._absorbed) q.holder.visible = true; });
    return;
  }
  const allow = new Set(names);
  const cellFocus = names.some(n => /^cell/i.test(n));
  const pcbFocus = names.some(n => /^(pcm|bms|pcb)$/i.test(n));
  const cam = S.camera;
  const W = S.W || 1080, H = S.H || 1920;
  cam.updateMatrixWorld(true);
  let fx0 = Infinity, fy0 = Infinity, fx1 = -Infinity, fy1 = -Infinity, focusMinD = Infinity;
  for (const q of parts) {
    if (!allow.has(q.ps && q.ps.name)) continue;
    q.holder.visible = true;
    const pr = projectPartScreen(cam, q, W, H);
    if (!pr) continue;
    if (pr.x0 < fx0) fx0 = pr.x0; if (pr.y0 < fy0) fy0 = pr.y0;
    if (pr.x1 > fx1) fx1 = pr.x1; if (pr.y1 > fy1) fy1 = pr.y1;
    if (pr.minD < focusMinD) focusMinD = pr.minD;
    // Focus part is the readable subject: fully opaque, no ghost/smoke.
    q._smokeAmt = 0;
    (q.mats || []).forEach((m, j) => {
      if (!m) return;
      if (m.userData && m.userData.heatHalo) return;
      m.opacity = 1;
      m.transparent = false;
      m.depthWrite = true;
      if (q.phys0 && q.phys0[j] && m.transmission !== undefined) {
        const P = q.phys0[j];
        m.transmission = P.transmission; m.thickness = P.thickness;
        m.attenuationColor.copy(P.attenuationColor); m.attenuationDistance = P.attenuationDistance;
        m.roughness = P.roughness; m.clearcoat = P.clearcoat;
        m.clearcoatRoughness = P.clearcoatRoughness; m.envMapIntensity = P.envMapIntensity; m.ior = P.ior;
      }
      if (q.col0 && q.col0[j]) m.color.copy(q.col0[j]);
      m.needsUpdate = true;
    });
  }
  const frameArea = W * H;
  const haveFocus = Number.isFinite(fx0);
  for (const q of parts) {
    const nm = (q.ps && q.ps.name) || '';
    if (q._absorbed) { hidePart(q); continue; }
    if (allow.has(nm)) continue;
    // Holder stays around seated cells so the module does not collapse
    // into floating cylinders. Authored strip boxes are absorbed into the
    // holder (thin nickel ribbons + welds) and stay hidden.
    if (cellFocus && nm === 'tray') {
      // Close-up of 2-3 cells: hide the full multi-layer holder so empty
      // upper socket plates do not clip and walk the frame. Module shots
      // keep an opaque black holder around the seated cells.
      if (beat && beat.closeup) { hidePart(q); continue; }
      q.holder.visible = true;
      q._smokeAmt = 0;
      (q.mats || []).forEach(m => {
        if (!m) return;
        m.opacity = 1;
        m.transparent = false;
        m.depthWrite = true;
        m.needsUpdate = true;
      });
      continue;
    }
    // PCM/BMS focus: keep the cell module as dimmed but opaque context
    // so the board reads large on a filled silhouette, not a cream void.
    if (pcbFocus && isCellModuleName(nm)) {
      const hideSet = new Set((beat && beat.hide_overflow_parts) || []);
      const tune = (p._cam_plan && p._cam_plan.ghost_tune) || {};
      if (hideSet.has(nm) || tune.hide) { hidePart(q); continue; }
      washContextPart(q, tune.amount || 0);
      continue;
    }
    if (beat && Array.isArray(beat.hide_overflow_parts) && beat.hide_overflow_parts.includes(nm)) {
      hidePart(q);
      continue;
    }
    // Focus beats: other non-focus parts fade to 0 or leave the frame.
    // Never leave a partial-opacity layer overlapping the focus part.
    hidePart(q);
  }
  hideOverflowingContext(S, parts, p);
}

function hideOverflowingContext(S, parts, p) {
  // Honor the planned hide list for the whole angle block. Do not
  // discover new hides at runtime: independently rendered shots in
  // the same block would otherwise pick different context sets.
  const beat = p && p._cam_beat;
  if (!beat || !S || !S.camera) return;
  if (!Array.isArray(beat.focus) || !beat.focus.length) return;
  const focus = new Set(beat.focus || []);
  const hidden = new Set(beat.hide_overflow_parts || []);
  const beats = (p._cam_plan && p._cam_plan.beats) || [];
  for (const b of beats) {
    if (b.block_id !== beat.block_id) continue;
    (b.hide_overflow_parts || []).forEach(nm => hidden.add(nm));
  }
  for (const q of parts) {
    const nm = q && q.ps && q.ps.name;
    if (!nm || focus.has(nm) || q._absorbed) continue;
    if (hidden.has(nm)) hidePart(q);
  }
}

function ensureCameraOutsideVisible(S, parts) {
  const cam = S.camera;
  const view = new THREE.Vector3();
  cam.getWorldDirection(view);
  const box = new THREE.Box3();
  for (let guard = 0; guard < 24; guard++) {
    let inside = false;
    for (const q of parts) {
      if (!q.holder || q.holder.visible === false) continue;
      box.setFromObject(q.holder, true);
      if (!box.isEmpty() && box.containsPoint(cam.position)) { inside = true; break; }
    }
    if (!inside) break;
    cam.position.addScaledVector(view, -0.25);
    cam.updateMatrixWorld(true);
  }
}

function projectFocusScreen(cam, p, W, H) {
  const v = new THREE.Vector3();
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity, n = 0;
  const box = p._cam_focus_box;
  const pts = [];
  if (box && box[0] && box[1]) {
    const mn = box[0], mx = box[1];
    for (let i = 0; i < 8; i++) {
      pts.push(new THREE.Vector3(i & 1 ? mx[0] : mn[0], i & 2 ? mx[1] : mn[1], i & 4 ? mx[2] : mn[2]));
    }
  } else if (p._cam_look) {
    pts.push(new THREE.Vector3(...p._cam_look));
  }
  for (const pt of pts) {
    v.copy(pt).project(cam);
    if (!isFinite(v.x) || !isFinite(v.y)) continue;
    const x = v.x * 0.5 + 0.5, y = -v.y * 0.5 + 0.5;
    if (x < x0) x0 = x; if (y < y0) y0 = y;
    if (x > x1) x1 = x; if (y > y1) y1 = y;
    n += 1;
  }
  if (!n) return null;
  return { x: (x0 + x1) * 0.5, y: (y0 + y1) * 0.5, w: Math.max(0, x1 - x0), h: Math.max(0, y1 - y0) };
}

function recordCamSample(S, p, u) {
  const view = new THREE.Vector3();
  S.camera.getWorldDirection(view);
  const beat = p._cam_beat;
  const W = S.W || 1080, H = S.H || 1920;
  const foc = projectFocusScreen(S.camera, p, W, H);
  const look = p._cam_look ? new THREE.Vector3(...p._cam_look) : null;
  let look_xy = null;
  if (look) {
    const lv = look.project(S.camera);
    if (isFinite(lv.x) && isFinite(lv.y)) {
      look_xy = [Math.round((lv.x * 0.5 + 0.5) * 1000) / 1000, Math.round((-lv.y * 0.5 + 0.5) * 1000) / 1000];
    }
  }
  const sample = {
    u: +(+u).toFixed(5),
    planned_angle: beat ? beat.angle : null,
    planned_view: beat && beat.view ? beat.view : null,
    pos: [S.camera.position.x, S.camera.position.y, S.camera.position.z].map(v => Math.round(v * 1000) / 1000),
    view: view.toArray().map(v => Math.round(v * 1000) / 1000),
    focus_xy: look_xy || (foc ? [Math.round(foc.x * 1000) / 1000, Math.round(foc.y * 1000) / 1000] : null),
    focus_wh: foc ? [Math.round(foc.w * 1000) / 1000, Math.round(foc.h * 1000) / 1000] : null,
  };
  p._cam_samples = p._cam_samples || [];
  p._cam_samples.push(sample);
  if (p._cam_plan) p._cam_plan.samples = p._cam_samples;
  if (typeof window !== 'undefined') {
    window.__camPlan = p._cam_plan || window.__camPlan;
    window.__camSamples = p._cam_samples;
  }
}

export async function build(S, p) {
  // sRGB cream so rendered pixels stay about #F4EFE4 (K.col would treat the
  // tuple as linear and wash it). Same void for the 1 s in-use hook.
  const bg = p.bg ?? CREAM;
  S.scene.background = new THREE.Color().setRGB(bg[0], bg[1], bg[2], THREE.SRGBColorSpace);
  if (K.loadStudioHDRI) await K.loadStudioHDRI(S, p.env ?? (p.quality_rig ? 1.05 : 0.7));
  else K.studioEnv(S, p.env ?? (p.quality_rig ? 1.05 : 0.7));
  const lights = p.lights ?? (p.quality_rig
    ? [[[6, -8, 11], 2.8, [1.0, 0.96, 0.88]], [[-7, -3, 5], 0.55, [0.62, 0.74, 0.95]], [[3, 9, 2], 1.9, [0.85, 0.90, 1.0]]]
    : [[[5, -6, 9], 2.4, [1, 0.97, 0.9]], [[-6, -2, 4], 1.15, [0.7, 0.84, 1.0]], [[2, 6, -3], 1.7, [0.72, 0.84, 1.0]]]);
  lights.forEach(([pos, k, c], i) => { const l = new THREE.DirectionalLight(K.col(c), k); l.position.set(...pos);
    if (i === 0 && p.shadows !== false) { l.castShadow = true; l.shadow.mapSize.set(1024, 1024); const sc = l.shadow.camera, e = p.shadow_extent ?? 12; sc.left = sc.bottom = -e; sc.right = sc.top = e; sc.near = 0.5; sc.far = 80; l.shadow.bias = -0.0004; l.shadow.normalBias = 0.02; l.position.multiplyScalar(4); }
    S.scene.add(l); });
  S.scene.add(new THREE.HemisphereLight(K.col([0.85, 0.92, 1.0]), K.col([0.5, 0.45, 0.4]), p.hemi ?? (p.quality_rig ? 0.22 : 0.5)));
  const heatLight = new THREE.PointLight(new THREE.Color(1.0, 0.38, 0.08), 0, 7.5, 2);
  heatLight.visible = false;
  S.scene.add(heatLight);
  p._heatLight = heatLight;
  const R = p.root ?? {}, root = new THREE.Group(); root.position.set(...(R.pos ?? [0, 0, 0])); S.scene.add(root);
  // Visible floor disk disabled unless floor.force: a large lit circle of a different
  // value than the world reads as a horizon, and studio lights blow it toward white.
  if (p.floor && p.floor.force) { const f = new THREE.Mesh(new THREE.CircleGeometry(p.floor.radius ?? 30, 64), K.toon(p.floor.color ?? p.bg ?? CREAM, { rough: 0.9 })); f.position.z = p.floor.z ?? -3; f.receiveShadow = true; S.scene.add(f); }
  const T = { fly: 0.03, overshoot: 1.6, float: 0, float_cycles: 2, pulse: 0.04, shake: 0, ghost: true, ghost_scale: 0.35, ghost_alpha0: 0.30, alive: true, ...(p.timeline || {}) };
  T.shake = 0;   // house: never shake
  T.float = 0;   // house: no bobbing
  T.float_cycles = Math.round(T.float_cycles || 2);
  await preloadLibrary(['li_ion_18650', 'circuit_board']);
  const cellLayout = (p.parts || []).filter(ps => /^cell\d+$/i.test(ps.name || '') && ps.pos && ps.geo)
    .map(ps => ({ name: ps.name, pos: ps.pos, r: (ps.geo && ps.geo.r) || 0.9, h: (ps.geo && ps.geo.h) || 6.5 }));
  const hasCellModule = cellLayout.length >= 2;
  const parts = (p.parts || []).map((ps, i) => {
    const mat = material(ps, {}), extraMats = [];
    let o;
    if (isLiIonCell(ps)) {
      const r = (ps.geo && ps.geo.r) || 0.9, h = (ps.geo && ps.geo.h) || 6.5;
      o = libraryHas('li_ion_18650') ? instanceCell(extraMats, { r, h }) : null;
      if (!o) o = buildLiIonCell(ps, mat, extraMats);
    } else if ((ps.geo && ps.geo.type === 'cell_holder') || (ps.name === 'tray' && hasCellModule)) {
      o = buildCellHolder(ps, mat, extraMats, cellLayout);
    } else if (isPcbPart(ps)) {
      const luma = (ps.color || [1, 1, 1]);
      const L = 0.2126 * luma[0] + 0.7152 * luma[1] + 0.0722 * luma[2];
      const pcb = { ...ps, geo: { ...(ps.geo || {}), type: 'pcb' }, color: L < 0.28 ? ps.color : [0.045, 0.16, 0.07] };
      delete pcb.emit;
      const wantBms = ((ps.geo && ps.geo.type) === 'bms') || /^(pcm|bms)$/i.test(ps.name || '') || ps.category === 'bms';
      if (wantBms) {
        o = instanceBms(extraMats, { size: (ps.geo && ps.geo.size) || [9.2, 2.8, 0.16] });
        ps.category = ps.category || 'bms';
      } else {
        o = libraryHas('circuit_board') ? instanceBoard(extraMats, { size: (ps.geo && ps.geo.size) || [6.6, 5.2, 0.4] }) : null;
      }
      if (!o) o = buildNamedPart(pcb, mat, extraMats) || mesh(pcb, mat, extraMats);
      mat.emissive.setRGB(0, 0, 0);
      mat.emissiveIntensity = 0;
      mat.transparent = false; mat.opacity = 1; mat.depthWrite = true;
    } else if ((ps.name || '') === 'housing' && ps.geo && ps.geo.type === 'box') {
      o = buildPackHousing(ps, mat, extraMats);
    } else if ((ps.name || '') === 'latch' && ps.geo && ps.geo.type === 'box') {
      o = buildLatchLock(ps, mat, extraMats);
    } else if ((ps.name || '') === 'rail' && ps.geo && ps.geo.type === 'box') {
      o = buildMountRail(ps, mat, extraMats);
    } else {
      o = mesh(ps, mat, extraMats);
    }
    const mats = [mat, ...extraMats];
    if (!isLiIonCell(ps) && !isPcbPart(ps)) {
      for (const sb of ps.sub || []) { const m2 = sb.color || sb.alpha !== undefined || sb.metal !== undefined ? material(sb, ps) : mat; if (m2 !== mat) mats.push(m2);
        const so = mesh(sb, m2); so.position.set(...(sb.pos ?? [0, 0, 0])); const r = sb.rot ?? [0, 0, 0]; so.rotation.set(r[0] * D, r[1] * D, r[2] * D, 'ZYX'); o.add(so); }
    }
    const holder = new THREE.Group();
    holder.name = ps.name || (`part_${i}`);
    if (o && !o.name) o.name = holder.name;
    holder.add(o); root.add(holder);
    const at = ps.at ?? (0.1 + 0.6 * i / Math.max(1, (p.parts.length - 1)));
    const lockModule = hasCellModule && (
      /^cell\d+$/i.test(ps.name || '') || /^strip\d+$/i.test(ps.name || '') || ps.name === 'tray'
    );
    return { ps, holder, mats, alpha0: mats.map(m => m.opacity), col0: mats.map(m => m.color.clone()),
      phys0: mats.map(m => ({
        transmission: m.transmission || 0, thickness: m.thickness || 0,
        attenuationColor: m.attenuationColor ? m.attenuationColor.clone() : new THREE.Color(1, 1, 1),
        attenuationDistance: m.attenuationDistance || 2, roughness: m.roughness,
        clearcoat: m.clearcoat || 0, clearcoatRoughness: m.clearcoatRoughness || 0,
        envMapIntensity: m.envMapIntensity, ior: m.ior || 1.5,
      })),
      at, fly: ps.fly ?? T.fly, seed: i * 1.7 + 0.3,
      shell: isShell(ps) && !(hasCellModule && ps.name === 'tray'),
      _absorbed: hasCellModule && /^strip\d+$/i.test(ps.name || ''),
      pos: ps.pos ?? [0, 0, 0], rot: (ps.rot ?? [0, 0, 0]).map(v => v * D),
      ex: lockModule ? [0, 0, 0] : (ps.explode ?? [0, 0, 0]),
      exr: lockModule ? [0, 0, 0] : (ps.explode_rot ?? [0, 0, 0]).map(v => v * D),
      sc: ps.scale ?? [1, 1, 1] };
  });
  parts.forEach(q => { if (q._absorbed) hidePart(q); });
  parts.forEach(q => {
    if (!q.holder) return;
    q.holder.position.set(q.pos[0], q.pos[1], q.pos[2]);
    q.holder.rotation.set(q.rot[0], q.rot[1], q.rot[2], 'ZYX');
  });
  snapNickelOntoCells(parts);
  const guideMat = new THREE.MeshBasicMaterial({
    color: 0x9a9288, transparent: true, opacity: 0.42, depthWrite: false,
  });
  const explodeGuides = [];
  for (const q of parts) {
    const nm = (q.ps && q.ps.name) || '';
    if (!/^(handle_|foot|housing|top_deck|latch)/.test(nm)) continue;
    const mesh = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.03, 1, 6), guideMat);
    mesh.name = 'guide_' + nm;
    mesh.visible = false;
    mesh.renderOrder = 2;
    mesh.userData.annotation = true;
    mesh.userData.decoration = true;
    mesh.userData.annotationBeats = ['shell_fade'];
    root.add(mesh);
    explodeGuides.push({ q, mesh });
  }
  p._explodeGuides = explodeGuides;
  remapBuriedCellHeat(p, parts);
  const byName = Object.fromEntries(parts.map(q => [q.ps.name, q]));
  const acts = (p.actions || []).map(a => ({ ...a, tgt: (a.parts || []).map(n => { if (!byName[n]) throw new Error('assembly: action part ' + n); return byName[n]; }) }));
  const O = p.outro, I = p.intro, cam = p.camera; S.setLens(p.lens ?? 40);
  if (p.near) { S.camera.near = p.near; S.camera.updateProjectionMatrix(); }   // thin layered parts: more depth precision (SwiftShader)
  // soft contact shadow (world floor, radial-gradient blob) - premium product-shot grounding
  let blob = null;
  if (p.contact_shadow) {
    const c = p.contact_shadow;
    const size = 512;
    const cv = document.createElement('canvas');
    cv.width = cv.height = size;
    const g = cv.getContext('2d');
    const cx = size / 2;
    const gr = g.createRadialGradient(cx, cx, 0, cx, cx, cx);
    gr.addColorStop(0, 'rgba(0,0,0,0.70)');
    gr.addColorStop(0.22, 'rgba(0,0,0,0.38)');
    gr.addColorStop(0.48, 'rgba(0,0,0,0.16)');
    gr.addColorStop(0.72, 'rgba(0,0,0,0.05)');
    gr.addColorStop(1, 'rgba(0,0,0,0)');
    g.fillStyle = gr;
    g.fillRect(0, 0, size, size);
    // Box-blur the gradient so SwiftShader cannot dither a low-res blob
    // into a grainy gray speckle under the module.
    try {
      const img = g.getImageData(0, 0, size, size);
      const src = new Uint8ClampedArray(img.data);
      const rad = 8;
      const tmp = new Uint8ClampedArray(src.length);
      for (let y = 0; y < size; y++) {
        for (let x = 0; x < size; x++) {
          let r = 0, ga2 = 0, b = 0, a = 0, n = 0;
          for (let k = -rad; k <= rad; k++) {
            const xx = Math.min(size - 1, Math.max(0, x + k));
            const i = (y * size + xx) * 4;
            r += src[i]; ga2 += src[i + 1]; b += src[i + 2]; a += src[i + 3]; n += 1;
          }
          const o = (y * size + x) * 4;
          tmp[o] = r / n; tmp[o + 1] = ga2 / n; tmp[o + 2] = b / n; tmp[o + 3] = a / n;
        }
      }
      for (let x = 0; x < size; x++) {
        for (let y = 0; y < size; y++) {
          let r = 0, ga2 = 0, b = 0, a = 0, n = 0;
          for (let k = -rad; k <= rad; k++) {
            const yy = Math.min(size - 1, Math.max(0, y + k));
            const i = (yy * size + x) * 4;
            r += tmp[i]; ga2 += tmp[i + 1]; b += tmp[i + 2]; a += tmp[i + 3]; n += 1;
          }
          const o = (y * size + x) * 4;
          img.data[o] = r / n; img.data[o + 1] = ga2 / n; img.data[o + 2] = b / n; img.data[o + 3] = a / n;
        }
      }
      g.putImageData(img, 0, 0);
    } catch (err) { /* keep the unblurred gradient */ }
    const tex = new THREE.CanvasTexture(cv);
    tex.minFilter = THREE.LinearFilter;
    tex.magFilter = THREE.LinearFilter;
    tex.generateMipmaps = false;
    const sop = Math.min(0.18, Math.max(0.12, c.opacity ?? 0.15));
    const m = new THREE.MeshBasicMaterial({
      map: tex, color: K.col(c.color ?? SHADOW_TINT),
      transparent: true, opacity: sop, depthWrite: false, toneMapped: false,
    });
    if ('dithering' in m) m.dithering = false;
    blob = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), m);
    blob.scale.set(...(c.size ?? [3, 3]), 1);
    blob.position.set(...(c.pos ?? [0, 0, -2]));
    blob.renderOrder = -1;
    S.scene.add(blob);
    p._contactBlob = blob;
  }
  // extras: paper sheet + ink stroke (the "it writes" payoff), keyed alpha/grow
  const extras = (p.extras || []).map(x => {
    if (x.type === 'sheet') { const m = K.toon(x.color ?? [0.97, 0.96, 0.93], { rough: 0.92 }); m.transparent = true;
      if (x.omr) {
        const W = x.map_w || 2048, H = x.map_h || 2896;
        const cv = document.createElement('canvas'); cv.width = W; cv.height = H;
        const cg = cv.getContext('2d');
        cg.fillStyle = '#F3EEE4'; cg.fillRect(0, 0, W, H);
        const img = cg.getImageData(0, 0, W, H), px = img.data;
        for (let i = 0; i < px.length; i += 16) {
          const n = ((i * 13) % 17) - 8;
          px[i] = Math.min(255, Math.max(0, px[i] + n));
          px[i + 1] = Math.min(255, Math.max(0, px[i + 1] + n - 1));
          px[i + 2] = Math.min(255, Math.max(0, px[i + 2] + n - 2));
        }
        cg.putImageData(img, 0, 0);
        cg.translate(0, H); cg.scale(1, -1);
        const ink = '#C2475C', inkSoft = '#D47988', inkDeep = '#A3384C';
        const kr = '"NanumGothic","Noto Sans CJK KR","Noto Sans KR","Gothic A1",sans-serif';
        cg.fillStyle = '#1a1a1a';
        for (let i = 0; i < 42; i++) {
          const y = 80 + i * (H - 160) / 41;
          cg.fillRect(18, y, 28, 18); cg.fillRect(W - 46, y, 28, 18);
        }
        cg.fillStyle = '#E8A8B2'; cg.fillRect(56, 36, W - 112, 168);
        cg.fillStyle = '#F7F2EA'; cg.fillRect(68, 48, W - 136, 144);
        cg.lineWidth = 3; cg.textBaseline = 'middle';
        cg.font = `500 ${Math.round(W * 0.016)}px ${kr}`;
        for (const [bx, by, bw, bh, lab] of [[80, 60, 300, 58, '성명'], [400, 60, 460, 58, '번호'], [880, 60, 320, 58, '과목']]) {
          cg.strokeStyle = ink; cg.strokeRect(bx, by, bw, bh);
          cg.fillStyle = inkDeep; cg.textAlign = 'left'; cg.fillText(lab, bx + 14, by + bh / 2);
          cg.strokeStyle = inkSoft; cg.beginPath();
          cg.moveTo(bx + 90, by + bh - 14); cg.lineTo(bx + bw - 16, by + bh - 14); cg.stroke();
        }
        cg.font = `600 ${Math.round(W * 0.015)}px ${kr}`;
        cg.fillStyle = inkDeep; cg.textAlign = 'left'; cg.fillText('답안 작성란', 80, 150);
        const nCol = 3, nRow = 28, left = 70, right = W - 70, top = 230, bot = H - 70;
        const colW = (right - left) / nCol, rowH = (bot - top) / nRow;
        const circled = ['①', '②', '③', '④', '⑤'];
        for (let c = 0; c < nCol; c++) {
          const x0 = left + c * colW;
          cg.fillStyle = '#E39AA6'; cg.fillRect(x0 + 8, top - 48, colW - 16, 40);
          cg.fillStyle = '#F7F2EA'; cg.fillRect(x0 + 12, top - 44, colW - 24, 32);
          cg.fillStyle = inkDeep;
          cg.font = `600 ${Math.round(W * 0.014)}px ${kr}`;
          cg.textAlign = 'left'; cg.fillText('문번', x0 + 22, top - 28);
          cg.fillText('답란', x0 + 100, top - 28);
          cg.font = `${Math.round(W * 0.013)}px ${kr}`; cg.textAlign = 'center';
          const bubbleX0 = x0 + 118, gap = (colW - 150) / 5;
          for (let b = 0; b < 5; b++) { cg.fillStyle = inkDeep; cg.fillText(circled[b], bubbleX0 + b * gap, top - 28); }
          for (let r = 0; r < nRow; r++) {
            const y = top + r * rowH, qn = c * nRow + r + 1;
            if (r % 5 === 0) { cg.fillStyle = 'rgba(196, 71, 92, 0.06)'; cg.fillRect(x0 + 8, y, colW - 16, rowH); }
            cg.fillStyle = ink;
            cg.font = `600 ${Math.round(rowH * 0.48)}px ${kr}`;
            cg.textAlign = 'right'; cg.textBaseline = 'middle';
            cg.fillText(String(qn), x0 + 78, y + rowH * 0.52);
            const which = (c * 31 + r * 17 + 7) % 11;
            const filled = which < 2 ? -1 : (c * 3 + r * 2 + 1) % 5;
            for (let b = 0; b < 5; b++) {
              const cx = bubbleX0 + b * gap, cy = y + rowH * 0.52;
              const rx = Math.min(gap * 0.26, rowH * 0.22), ry = rowH * 0.36;
              cg.beginPath(); cg.ellipse(cx, cy, rx, ry, 0, 0, Math.PI * 2);
              if (b === filled) { cg.fillStyle = '#1c1c1c'; cg.fill(); }
              else { cg.strokeStyle = ink; cg.lineWidth = Math.max(2, W / 900); cg.stroke(); }
            }
          }
          if (c > 0) {
            cg.strokeStyle = inkSoft; cg.lineWidth = 2;
            cg.beginPath(); cg.moveTo(x0, top - 48); cg.lineTo(x0, bot); cg.stroke();
          }
        }
        cg.strokeStyle = ink; cg.lineWidth = 3; cg.strokeRect(56, 28, W - 112, H - 56);
        const map = new THREE.CanvasTexture(cv); map.colorSpace = THREE.SRGBColorSpace;
        map.anisotropy = 8; map.generateMipmaps = true; map.minFilter = THREE.LinearMipmapLinearFilter;
        m.map = map;
      } else if (x.ruled) {
        const cv = document.createElement('canvas'); cv.width = 512; cv.height = 768;
        const cg = cv.getContext('2d');
        cg.fillStyle = '#f3eee3'; cg.fillRect(0, 0, 512, 768);
        cg.fillStyle = '#ddd4c4'; cg.fillRect(24, 24, 464, 52);
        cg.fillStyle = '#cfc6b6';
        for (let i = 0; i < 5; i++) cg.fillRect(40 + i * 86, 36, 64, 26);
        cg.strokeStyle = '#c4b8a6'; cg.lineWidth = 2;
        for (let r = 0; r < 15; r++) {
          cg.fillStyle = '#b7ad9c';
          cg.fillRect(36, 106 + r * 40, 18, 11);
          for (let c = 0; c < 5; c++) {
            cg.beginPath(); cg.arc(118 + c * 72, 112 + r * 40, 9, 0, Math.PI * 2); cg.stroke();
          }
        }
        const map = new THREE.CanvasTexture(cv); map.colorSpace = THREE.SRGBColorSpace; m.map = map;
      }
      const o = new THREE.Mesh(new THREE.BoxGeometry(...(x.size ?? [6, 4, 0.02])), m); o.position.set(...(x.pos ?? [0, 0, -0.22]));
      if (x.rot) o.rotation.set(x.rot[0] * D, x.rot[1] * D, x.rot[2] * D);
      o.receiveShadow = true; S.scene.add(o); return { x, o, m }; }
    if (x.type === 'stroke') { const m = K.toon(x.color ?? [0.05, 0.12, 0.55], { rough: 0.5 }); m.transparent = true;
      const o = K.tube(S.scene, x.pts, x.r ?? 0.03, m, { seg: x.seg ?? 200, radial: 6 }); o.castShadow = false; return { x, o, m }; }
    if (x.type === 'coin') {
      const r = x.r ?? 2.28, h = x.h ?? 0.5, col = x.color ?? [0.50, 0.51, 0.53];
      const m = K.toon(col, { metal: 0.88, rough: 0.34 }); m.transparent = true; m.envMapIntensity = 1.3;
      const rimM = K.toon(x.rim_color ?? [0.62, 0.63, 0.65], { metal: 0.94, rough: 0.22 }); rimM.transparent = true; rimM.envMapIntensity = 1.45;
      const g = new THREE.Group();
      const disc = new THREE.Mesh(new THREE.CylinderGeometry(r, r, h, 96), m);
      disc.castShadow = true; g.add(disc);   // default axis +Y so group can face the camera
      const cv = document.createElement('canvas'); cv.width = cv.height = 512;
      const cg = cv.getContext('2d'); cg.fillStyle = '#8e9094'; cg.fillRect(0, 0, 512, 512);
      cg.strokeStyle = 'rgba(255,255,255,0.28)'; cg.lineWidth = 6;
      for (const k of [0.93, 0.74, 0.40]) { cg.beginPath(); cg.arc(256, 256, 256 * k, 0, Math.PI * 2); cg.stroke(); }
      cg.strokeStyle = 'rgba(30,30,32,0.22)'; cg.lineWidth = 3;
      for (let i = 0; i < 72; i++) {
        const a = i / 72 * Math.PI * 2;
        cg.beginPath();
        cg.moveTo(256 + Math.cos(a) * 210, 256 + Math.sin(a) * 210);
        cg.lineTo(256 + Math.cos(a) * 238, 256 + Math.sin(a) * 238); cg.stroke();
      }
      const faceMap = new THREE.CanvasTexture(cv); faceMap.colorSpace = THREE.SRGBColorSpace;
      const fieldM = K.toon(x.field_color ?? [0.44, 0.45, 0.47], { metal: 0.80, rough: 0.45 });
      fieldM.transparent = true; fieldM.map = faceMap; fieldM.envMapIntensity = 1.15;
      const field = new THREE.Mesh(new THREE.CylinderGeometry(r * 0.88, r * 0.88, h * 0.07, 64), fieldM);
      field.position.y = h / 2 - h * 0.05; g.add(field);
      const rim = new THREE.Mesh(new THREE.TorusGeometry(r * 0.96, Math.max(0.035, h * 0.16), 12, 96), rimM);
      rim.rotation.x = Math.PI / 2; rim.position.y = h / 2; rim.castShadow = true; g.add(rim);
      const inner = new THREE.Mesh(new THREE.TorusGeometry(r * 0.46, Math.max(0.025, h * 0.09), 10, 64), rimM);
      inner.rotation.x = Math.PI / 2; inner.position.y = h / 2; g.add(inner);
      const nReed = x.reeds ?? 110;
      const reedGeo = new THREE.BoxGeometry(0.034, h * 0.96, Math.max(0.045, r * 0.016));
      const reeds = new THREE.InstancedMesh(reedGeo, rimM, nReed);
      const dummy = new THREE.Object3D();
      for (let i = 0; i < nReed; i++) {
        const a = (i / nReed) * Math.PI * 2;
        dummy.position.set(Math.sin(a) * r, 0, Math.cos(a) * r);
        dummy.rotation.set(0, a, 0); dummy.updateMatrix();
        reeds.setMatrixAt(i, dummy.matrix);
      }
      reeds.castShadow = true; g.add(reeds);
      g.position.set(...(x.pos ?? [2.6, 0.2, 0])); S.scene.add(g); return { x, o: g, m };
    }
    if (x.type === 'hand') {
      const m = K.toon(x.color ?? [0.36, 0.26, 0.22], { rough: 0.72 }); m.transparent = true;
      const g = new THREE.Group();
      const palm = new THREE.Mesh(new RoundedBoxGeometry(1.1, 0.32, 1.35, 2, 0.08), m); palm.position.set(0, 0, 0.65); g.add(palm);
      for (let i = 0; i < 4; i++) { const f = new THREE.Mesh(new RoundedBoxGeometry(0.22, 0.26, 1.05, 2, 0.06), m); f.position.set(-0.38 + i * 0.26, 0, 1.8); g.add(f); }
      const thumb = new THREE.Mesh(new RoundedBoxGeometry(0.24, 0.26, 0.7, 2, 0.06), m); thumb.position.set(-0.72, 0, 0.65); thumb.rotation.z = 0.55; g.add(thumb);
      g.position.set(...(x.pos ?? [-1.85, 0.25, 0])); S.scene.add(g); return { x, o: g, m };
    }
    if (x.type === 'pen') {
      const L = x.length ?? 13.4, r = x.r ?? 0.18;
      const m = K.toon(x.color ?? [0.06, 0.06, 0.07], { rough: 0.42, metal: 0.12 }); m.transparent = true;
      const capM = K.toon(x.cap_color ?? [0.04, 0.04, 0.045], { rough: 0.38, metal: 0.16 }); capM.transparent = true;
      const tipM = K.toon([0.14, 0.14, 0.15], { rough: 0.34, metal: 0.22 }); tipM.transparent = true;
      const clipM = K.toon([0.08, 0.08, 0.09], { metal: 0.55, rough: 0.28 }); clipM.transparent = true;
      const g = new THREE.Group();
      const body = new THREE.Mesh(new THREE.CylinderGeometry(r, r * 0.96, L * 0.62, 22), m);
      g.add(body);
      const shoulder = new THREE.Mesh(new THREE.CylinderGeometry(r * 0.70, r * 0.96, L * 0.06, 22), m);
      shoulder.position.y = -L * 0.34; g.add(shoulder);
      const tip = new THREE.Mesh(new THREE.CylinderGeometry(r * 0.20, r * 0.52, L * 0.085, 16), tipM);
      tip.position.y = -L * 0.405; g.add(tip);
      const cap = new THREE.Mesh(new THREE.CylinderGeometry(r * 1.06, r * 1.06, L * 0.28, 22), capM);
      cap.position.y = L * 0.36; g.add(cap);
      const capEnd = new THREE.Mesh(new THREE.SphereGeometry(r * 1.06, 16, 12), capM);
      capEnd.scale.set(1, 0.55, 1); capEnd.position.y = L * 0.50; g.add(capEnd);
      const clip = new THREE.Mesh(new THREE.BoxGeometry(r * 0.22, L * 0.20, r * 0.10), clipM);
      clip.position.set(0, L * 0.38, r * 1.18); g.add(clip);
      g.position.set(...(x.pos ?? [8, 3, -2.1]));
      if (x.rot) g.rotation.set(x.rot[0] * D, x.rot[1] * D, x.rot[2] * D, 'ZYX');
      g.traverse(o => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
      S.scene.add(g); return { x, o: g, m, mats: [m, capM, tipM, clipM] };
    }
    throw new Error('assembly: unknown extra ' + x.type);
  });
  if (p.explode_layout === 'axis') {
    const gK = Math.max(0.25, T.ghost ? (T.ghost_scale ?? 0.35) : 1);
    let group = parts;
    if (p.scale_view) {
      const zs = parts.map(q => q.pos[2]);
      const z0 = Math.min(...zs), z1 = Math.max(...zs);
      const cut = z0 + 0.38 * Math.max(0.01, z1 - z0);
      group = parts.filter(q => q.pos[2] <= cut + 1e-6 || /^(tip|spring|refill|front_barrel)$/i.test(q.ps.name || ''));
    }
    const ordered = [...group].sort((a, b) => a.pos[2] - b.pos[2]);
    const gap = p.explode_gap ?? 1.65;
    const partH = (q) => { const g = q.ps.geo || {}; if (g.h) return +g.h; if (g.pts) return Math.max(...g.pts.map(pt => pt[1])); return 0.8; };
    const visible = p.scale_view
      ? parts.filter(q => /^(tip)$/i.test(q.ps.name || ''))
      : ordered.filter(q => partH(q) < 3.2 || !p.scale_view);
    if (p.scale_view) parts.forEach(q => { q._hideInScale = true; q._scaleGroup = false; });
    visible.forEach(q => { q._scaleGroup = true; q._hideInScale = false; });
    // Origins sit at the base of each part (Z-up). Pack bodies with even gaps,
    // then frame the true [base, base+h] extents so short parts are not cropped.
    const visH = visible.map(q => partH(q));
    let cursor = 0;
    const dests = visH.map(h => { const z = cursor; cursor += h + gap; return z; });
    const totalH = cursor - (visible.length ? gap : 0);
    const shift = -totalH / 2;
    visible.forEach((q, i) => {
      const destZ = dests[i] + shift;
      q.ex = [-q.pos[0] / gK, -q.pos[1] / gK, (destZ - q.pos[2]) / gK];
      if (p.scale_view) q.exr = [(p.scale_tip_pitch ?? 16) * D, (p.scale_tip_yaw ?? 38) * D, 0];
    });
    if (p.scale_view) {
      const exploded = visible.map((q, i) => {
        const destZ = dests[i] + shift;
        return { q, p: [q.pos[0] + q.ex[0] * gK, q.pos[1] + q.ex[1] * gK, destZ], h: visH[i] };
      });
      const use = exploded.length ? exploded : ordered.map(q => ({ q, p: q.pos, h: partH(q) }));
      const mn = [1e9, 1e9, 1e9], mx = [-1e9, -1e9, -1e9];
      use.forEach(x => {
        const rad = p.scale_view ? 0.18 : 0.25;
        const z0 = p.scale_view ? 0.14 : 0.15;   // tip ball sits just below the holder origin
        const z1 = p.scale_view ? 0.04 : 0.15;
        mn[0] = Math.min(mn[0], x.p[0] - rad); mx[0] = Math.max(mx[0], x.p[0] + rad);
        mn[1] = Math.min(mn[1], x.p[1] - rad); mx[1] = Math.max(mx[1], x.p[1] + rad);
        mn[2] = Math.min(mn[2], x.p[2] - z0); mx[2] = Math.max(mx[2], x.p[2] + x.h + z1);
      });
      const c = mn.map((a, i) => (a + mx[i]) / 2);
      const size = Math.max(mx[0] - mn[0], mx[1] - mn[1], mx[2] - mn[2], p.scale_view ? 0.4 : 2.2);
      const fov = (S.camera.fov || 40) * Math.PI / 180;
      const fill = p.scale_fill ?? 0.42;
      const dist = (size * 0.5) / Math.tan(fov / 2) / fill;
      const yaw = (p.scale_yaw ?? 18) * Math.PI / 180;
      const look = [c[0], c[1], c[2] - size * 0.06];
      p._scaleCam = { pos: [look[0] + dist * Math.sin(yaw), look[1] - dist * Math.cos(yaw), look[2]], tgt: look };
      const coinEx = extras.find(e => e.x && e.x.type === 'coin');
      if (coinEx) {
        const r = coinEx.x.r ?? 2.28;
        const halfH = dist * Math.tan(fov / 2);
        const halfW = halfH * ((S.W || 1080) / (S.H || 1920));
        const right = new THREE.Vector3(Math.cos(yaw), Math.sin(yaw), 0);
        const down = new THREE.Vector3(0, 0, -1);
        const vo = p.view_offset || 0;
        const downVis = halfH * (1 + 2 * vo);
        const near = new THREE.Vector3(...p._scaleCam.tgt)
          .addScaledVector(right, halfW * 0.82)
          .addScaledVector(down, downVis * 0.93);
        const brDir = right.clone().multiplyScalar(0.70).add(down.clone().multiplyScalar(0.72)).normalize();
        const coinCenter = near.clone().addScaledVector(brDir, r);
        coinEx.o.position.copy(coinCenter);
        const dir = new THREE.Vector3(...p._scaleCam.pos).sub(coinCenter).normalize();
        coinEx.o.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir);
        const tilt = (p.scale_coin_tilt ?? 48) * Math.PI / 180;
        coinEx.o.quaternion.premultiply(new THREE.Quaternion().setFromAxisAngle(right, tilt));
      }
    }
  }
  if (p.view_offset) S.camera.setViewOffset(S.W, S.H, 0, S.H * p.view_offset, S.W, S.H);   // >0: object sits higher (room for captions)

  await Promise.all(PENDING.splice(0));
  const ribbons = []; root.traverse(o => { if (o.geometry && o.geometry.userData.ribbon) ribbons.push(o.geometry.userData.ribbon); });
  const order = [...parts].sort((a, b) => a.at - b.at);
  const camBase = new THREE.Vector3();
  if (p.mask_pass) {
    // Object-ID silhouette: every product mesh is flat white, background black.
    // Glossy near-cream materials cannot disappear into the studio void.
    S.scene.background = new THREE.Color(0x000000);
    const idMat = new THREE.MeshBasicMaterial({ color: 0xffffff, toneMapped: false, transparent: false, depthWrite: true });
    root.traverse(o => {
      if (o.isMesh) { o.material = idMat; o.castShadow = o.receiveShadow = false; }
    });
    if (blob) blob.visible = false;
    extras.forEach(e => { if (e.o) e.o.visible = false; });
    if (Array.isArray(p.mask_parts) && p.mask_parts.length) {
      const allow = new Set(p.mask_parts);
      parts.forEach(q => { if (!allow.has(q.ps.name)) q.holder.visible = false; });
    }
  }
  return { update(u) {
    const rr = R.rot_deg ?? [0, 0, 0];
    // House path: lock the object transform except authored explode translations.
    // Static rest-pose rot_deg stays; no in-shot spin or keyed root roll.
    root.rotation.set(rr[0] * D, rr[1] * D, rr[2] * D, 'ZYX');
    if (R.move) root.position.set(...K.at(R.move, u));
    if (blob && p.contact_shadow && p.contact_shadow.alpha && !p.mask_pass) { const a = K.at(p.contact_shadow.alpha, u, 'sine'); const sop = Math.min(0.18, Math.max(0.12, p.contact_shadow.opacity ?? 0.15)); blob.material.opacity = sop * a; blob.visible = a > 0.01; }
    for (const e of extras) { if (p.mask_pass) { if (e.o) e.o.visible = false; continue; } const a = e.x.alpha ? K.at(e.x.alpha, u, 'sine') : 1; const emats = e.mats || (e.m ? [e.m] : []); for (const mm of emats) { mm.opacity = a; mm.depthWrite = a > 0.98; } e.o.visible = a > 0.01;
      if (e.x.grow) e.o.grow(0, K.at(e.x.grow, u)); }
    let shake = 0;
    order.forEach((q, idx) => {
      const nm = (q.ps && q.ps.name) || '';
      const s0 = q.at - q.fly, k = clamp01((u - s0) / q.fly);
      // assembly progress (0 = exploded, 1 = seated); outro reverses it with a stagger (last seated leaves first)
      let e = k <= 0 ? 0 : k >= 1 ? 1 : backOut(k, T.overshoot);
      if (I && u < s0) { const n = order.length, d0 = I.start + (I.end - I.start) * (I.stagger ?? 0.3) * idx / Math.max(1, n - 1);   // intro: finished object bursts apart
        e = 1 - burst(clamp01((u - d0) / Math.max(1e-6, I.end - d0))); }
      if (p.scale_view && (q._hideInScale || !q._scaleGroup)) { q.holder.visible = false; return; }
      if (p.scale_view && q._scaleGroup) e = 0;   // scale beat: keep a readable exploded lineup
      if (O && u > O.start) { const n = order.length, st = O.stagger ?? 0.4, span = (O.end - O.start), d0 = O.start + span * st * (n - 1 - idx) / Math.max(1, n - 1), d1 = d0 + span * (1 - st);
        e *= 1 - smooth(clamp01((u - d0) / Math.max(1e-6, d1 - d0))); }
      if (p.force_assembled) e = 1;
      else if (p.story_lock !== false && (I || p.focus_parts)) {
        // House story: only the hook and the loop are opaque+assembled.
        // Beat 1 (first scene after the hook window) starts explode/translucency,
        // even if authored intro.start is later (e.g. 0.24).
        const storyBeats = resolveBeats(p);
        const hookEnd = (storyBeats.length > 1) ? storyBeats[0].u1 : (I ? I.start : Math.min(0.08, 1.2 / (p.master_seconds || 30)));
        const back = (storyBeats.length > 1) ? storyBeats[storyBeats.length - 1].u0 : 0.88;
        const span = (I && I.end > I.start) ? Math.max(0.02, I.end - I.start) : 0.04;
        if (u + 1e-6 < hookEnd) { e = 1; q._shellFade = 1; }
        else if (u >= back - 1e-6) { e = 1; q._shellFade = 1; }
        else {
          // Fade the case to translucent for at least 0.8 s, THEN translate.
          const Tsec = p.master_seconds || 30;
          const fadeU = Math.max(0.8 / Tsec, 1e-4);
          const fadeT = clamp01((u - hookEnd) / fadeU);
          q._shellFade = 1 - smooth(fadeT);
          const moveStart = hookEnd + fadeU;
          const moveSpan = Math.max(span, 0.03);
          if (u < moveStart) e = 1;
          else {
            const n = order.length;
            const d0 = moveStart + moveSpan * (I && I.stagger != null ? I.stagger : 0.15) * idx / Math.max(1, n - 1);
            e = 1 - smooth(clamp01((u - d0) / moveSpan));
            if (u >= moveStart + moveSpan + moveSpan * 0.2) e = Math.min(e, 0);
          }
        }
      }
      const bob = T.float * (1 - Math.min(1, e)), w = 2 * Math.PI * T.float_cycles * u;   // integer cycles over u -> same pose at u=0 and u=1
      const off = [0, 0, 0], rot = [0, 0, 0], scl = [1, 1, 1]; let alpha = null, emit = null;
      for (const a of acts) if (a.tgt.includes(q)) {
        if (a.move) { const mv = K.at(a.move.map(x => [x[0], x[1]]), u, a.ease || 'sine'); for (let j = 0; j < 3; j++) off[j] += mv[j];
          if (a.move[0][2]) { const r = K.at(a.move.map(x => [x[0], x[2] ?? [0, 0, 0]]), u, a.ease || 'sine'); for (let j = 0; j < 3; j++) rot[j] += r[j] * D; } }
        if (a.scale) { const s = K.at(a.scale, u, a.ease || 'sine'); for (let j = 0; j < 3; j++) scl[j] *= s[j]; }
        if (a.alpha) alpha = K.at(a.alpha, u, 'sine');
        if (a.emit) {
          const ev = K.at(a.emit, u, 'sine');
          emit = emit == null ? ev : Math.max(emit, ev);
        }
      }
      if (T.alive !== false) {
        const Tsec = p.master_seconds || 30;
        const w = p.window;
        const uShot = w ? (u - w[0]) / Math.max(1e-6, w[1] - w[0]) : u;
        const shotSec = w ? Math.abs(w[1] - w[0]) * Tsec : Tsec;
        const cycles = Math.max(2, Math.round(shotSec / 1.4));
        const phase = 2 * Math.PI * cycles * uShot;
        const breath = 0.5 + 0.5 * Math.sin(phase);
        if (/led|lamp|cell|touch|mark|thermistor/i.test(nm)) {
          const base = emit ?? (q.ps.emitStrength ?? 0);
          if (/led|lamp|mark/i.test(nm)) {
            emit = base + 0.85 * ((Math.sin(phase) > 0.12) ? 1 : 0.12);
          } else if (/cell/i.test(nm) && isHeatBeat(p)) {
            // Heat story comes only from keyed emit. The alive breath
            // would push every cell past the glow threshold at once.
            emit = base;
          } else if (!(T.alive_skip_cell_emit && /cell/i.test(nm))) {
            emit = base + 0.55 * breath;
          }
          if (/cell/i.test(nm) && isHeatBeat(p)) {
            const swell = 1 + 0.055 * breath;
            scl[0] *= swell; scl[1] *= swell; scl[2] *= swell;
          }
        }
      }
      // State reset between beats: AFTER keyed emit and the alive-breath
      // overlay. A non-heat beat (pcm_hold, cell_close, rack_hold, ...)
      // must not inherit a runaway tail or a breathing glow, or halo
      // discs fire and layout blobs / focus scale wobble.
      // Keep this beat's own keyed emissive (heat_spread must not be
      // cleared just because a neighbor shot reset cell glow).
      if (/^cell\d+$/i.test(nm) && !isHeatBeat(p) && !(emit > 0.12)) emit = 0;
      const ex = 1 - e;
      const gK = T.ghost ? (T.ghost_scale ?? 0.35) : 1;
      q._smokeAmt = 0;
      if (T.ghost && q.shell) {
        if (T.ghost_smoked) {
          q._smokeAmt = 1 - e;
        } else {
          const fade = (q._shellFade != null) ? q._shellFade : e;
          const ga = 0.16 + 0.84 * fade;
          alpha = alpha === null ? ga : Math.min(alpha, ga);
        }
      }
      q.holder.position.set(q.pos[0] + q.ex[0] * ex * gK + off[0], q.pos[1] + q.ex[1] * ex * gK + off[1],
        q.pos[2] + q.ex[2] * ex * gK + off[2] + bob * Math.sin(w + q.seed));
      // No in-shot object rotation. Explode is translation-only.
      q.holder.rotation.set(q.rot[0], q.rot[1], q.rot[2], 'ZYX');
      const pk = (u - q.at) / 0.02, pulse = pk > 0 && pk < 1 ? T.pulse * Math.sin(Math.PI * pk) : 0;   // "click": scale pulse just after seating
      q.holder.scale.set(q.sc[0] * scl[0] * (1 + pulse), q.sc[1] * scl[1] * (1 + pulse), q.sc[2] * scl[2] * (1 + pulse));
      if (pk > 0 && pk < 1.5) shake = Math.max(shake, (1 - pk / 1.5));
      q.mats.forEach((m, j) => {
        const a = alpha === null ? q.alpha0[j] : Math.min(q.alpha0[j], alpha);
        const heatAmt = emit ?? (q.ps.emitStrength ?? 0);
        q._heatAmt = isPcbPart(q.ps) ? 0 : heatAmt;
        if (isPcbPart(q.ps)) {
          m.emissive.setRGB(0, 0, 0);
          m.emissiveIntensity = 0;
        } else if (m.userData && m.userData.heatHalo) {
          // Opacity and gradient applied after isolate so focus-color
          // resets cannot wipe the glow back to a flat orange swap.
        } else if (/^cell\d+$/i.test(nm) && isHeatBeat(p)) {
          // Emissive set continuously in applyHeatAppearance after isolate.
        } else {
          m.emissiveIntensity = heatAmt;
        }
        if (T.ghost && T.ghost_smoked && q.shell && q.phys0 && m.transmission !== undefined) {
          const amt = q._smokeAmt || 0;
          const P = q.phys0[j];
          // Dark smoked acetate: keep near-black. The previous lift toward
          // (0.24,0.24,0.26) at 0.82, transmission 0.88, clearcoat 0.95 and
          // env 1.25 let cream show through thin temple walls as white/grey bands.
          const smoke = new THREE.Color(0.06, 0.06, 0.07);
          const trans = P.transmission + (0.58 - P.transmission) * amt;
          m.transmission = trans;
          m.thickness = (P.thickness || 0.2) + (0.42 - (P.thickness || 0.2)) * amt;
          m.attenuationColor.copy(P.attenuationColor).lerp(smoke, amt);
          m.attenuationDistance = (P.attenuationDistance || 2) + (0.48 - (P.attenuationDistance || 2)) * amt;
          m.ior = (P.ior || 1.5) + (1.52 - (P.ior || 1.5)) * amt;
          m.roughness = P.roughness + (0.38 - P.roughness) * amt;
          m.clearcoat = (P.clearcoat || 0) + (0.45 - (P.clearcoat || 0)) * amt;
          m.clearcoatRoughness = (P.clearcoatRoughness || 0.2) + (0.22 - (P.clearcoatRoughness || 0.2)) * amt;
          m.envMapIntensity = (P.envMapIntensity || 1) + (0.85 - (P.envMapIntensity || 1)) * amt;
          m.color.copy(q.col0[j]).lerp(new THREE.Color(0.08, 0.08, 0.09), 0.18 * amt);
          m.transparent = true;
          m.opacity = 1.0;
          if (amt <= 0.02) m.opacity = a; // seated: honor cutaway alpha
          m.depthWrite = amt > 0.02 ? false : (a > 0.98);
          m.needsUpdate = true;
        } else {
          if (q.phys0 && m.transmission !== undefined) {
            const P = q.phys0[j];
            m.transmission = P.transmission; m.thickness = P.thickness;
            m.attenuationColor.copy(P.attenuationColor); m.attenuationDistance = P.attenuationDistance;
            m.roughness = P.roughness; m.clearcoat = P.clearcoat; m.clearcoatRoughness = P.clearcoatRoughness;
            m.envMapIntensity = P.envMapIntensity; m.ior = P.ior;
          }
          if (!(m.userData && m.userData.heatHalo)) {
            m.opacity = a; m.depthWrite = a > 0.98 || (m.transmission || 0) > 0.05;
            if (T.ghost && q.shell && q.col0) { const shade = 0.88 + 0.12 * e; m.color.copy(q.col0[j]).multiplyScalar(shade); }
            else if (q.col0) m.color.copy(q.col0[j]);
          }
        }
      });
    });
    for (const r of ribbons) r(u);
    if (p._scaleCam) {
      S.camera.up.set(0, 0, 1);
      S.camera.position.set(...p._scaleCam.pos);
      S.camera.lookAt(...p._scaleCam.tgt);
    } else if (p.camera_rules === false) {
    K.moveCamera(S, cam, u);
    let lookTgt = null;
    if (cam && cam.keys) lookTgt = new THREE.Vector3(...K.at(cam.keys.map(x => [x[0], x[2]]), u, cam.ease || 'sine'));
    if (p.hero_view && cam && cam.keys) {
      lookTgt.z -= (p.hero_look_down ?? 1.5);
      const rel = S.camera.position.clone().sub(lookTgt);
      const yaw = (p.hero_yaw ?? 34) * D;
      const rx = rel.x * Math.cos(yaw) - rel.y * Math.sin(yaw);
      const ry = rel.x * Math.sin(yaw) + rel.y * Math.cos(yaw);
      rel.x = rx; rel.y = ry;
      rel.multiplyScalar(p.hero_dolly ?? 0.68);
      S.camera.position.copy(lookTgt).add(rel);
      const tilt = (p.hero_tilt ?? 16) * D;
      S.camera.up.set(Math.sin(tilt), 0, Math.cos(tilt));
      S.camera.lookAt(lookTgt);
    } else if (p.frame_dolly && cam && cam.keys) {
      S.camera.position.sub(lookTgt).multiplyScalar(p.frame_dolly).add(lookTgt);
      S.camera.lookAt(lookTgt);
    }
    const rollDeg = (p.cam_roll != null) ? p.cam_roll : (cam && cam.roll);
    if (lookTgt && rollDeg) {
      S.camera.lookAt(lookTgt);
      S.camera.rotateZ(rollDeg * D);
    }
    if (lookTgt && p.push_in !== false) {
      const Tsec = p.master_seconds || 0;
      if (Tsec > 0) {
        const a = (p.push_in_start_s ?? 0.0) / Tsec, b = (p.push_in_end_s ?? 1.6) / Tsec;
        if (u >= a && u <= b) {
          const k = smooth(clamp01((u - a) / Math.max(1e-6, b - a)));
          const to = new THREE.Vector3().subVectors(lookTgt, S.camera.position);
          S.camera.position.addScaledVector(to, k * (p.push_in_amount ?? 0.14));
          S.camera.lookAt(lookTgt);
        }
      }
    }
    } else {
      applyBeatCamera(S, parts, p, u);
      applyPcbPresentForBeat(parts, p._cam_beat);
    }
    if (p.camera_rules !== false && !p._scaleCam) {
      const beat = p._cam_beat;
      const blockId = beat && beat.block_id != null ? beat.block_id : -1;
      applyIsolateVisibility(S, parts, p);
      ensureBlockFrames(S, parts, p);
      const lastIdx = ((p._cam_plan && p._cam_plan.beats) || []).length - 1;
      const usesHookCam = beatUsesHookCamera(beat, p);
      const framedOk = p._cam_framed && (
        usesHookCam ? p._cam_framed.idx === beat.idx
                    : (p._cam_framed.block_id === blockId
                       && p._cam_framed.idx !== 0
                       && p._cam_framed.idx !== lastIdx)
      );
      if (framedOk) {
        restoreFramedPose(S, p);
      } else {
        applyBlockFrame(S, p);
        ensureCameraOutsideVisible(S, parts);
        rememberFramedPose(S, p);
      }
      applyBeatPush(S, p, u, parts);
      applyIsolateVisibility(S, parts, p);
      applyHeatAppearance(parts, p._heatLight, p);
    } else {
      applyAutoFrame(S, parts, p, u, extras);
      applyHeatAppearance(parts, p._heatLight, p);
    }
    if (p._explodeGuides && !p.mask_pass) {
      for (const g of p._explodeGuides) {
        const q = g.q;
        if (!q || !q.holder) { g.mesh.visible = false; continue; }
        const rest = new THREE.Vector3(q.pos[0], q.pos[1], q.pos[2]);
        const cur = q.holder.position;
        const d = cur.clone().sub(rest);
        const len = d.length();
        const owns = beatMatchesAnnotation(p._cam_beat, g.mesh.userData && g.mesh.userData.annotationBeats);
        if (!owns || len < 0.45) { g.mesh.visible = false; continue; }
        g.mesh.visible = true;
        g.mesh.position.copy(rest).addScaledVector(d, 0.5);
        g.mesh.scale.set(1, len, 1);
        g.mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), d.clone().normalize());
      }
    }
    if (T.shake && shake > 0 && (p.camera_rules === false || p._scaleCam)) { camBase.copy(S.camera.position); const a = T.shake * shake; S.camera.position.set(camBase.x + a * Math.sin(u * 4000), camBase.y, camBase.z + a * Math.cos(u * 5100)); }
    if (p.camera_rules !== false && !p._scaleCam && !p.mask_pass) recordCamSample(S, p, u);
  },
    async exportHookGLTF() {
      if (p._explodeGuides) p._explodeGuides.forEach((g) => { if (g.mesh) g.mesh.visible = false; });
      parts.forEach((q) => {
        if (!q.holder) return;
        q.holder.visible = true;
        q.holder.position.set(q.pos[0], q.pos[1], q.pos[2]);
        q.holder.rotation.set(q.rot[0], q.rot[1], q.rot[2], 'ZYX');
        q.holder.traverse((o) => {
          const mats = [].concat(o.material || []);
          if (mats.some((m) => m && m.userData && m.userData.heatHalo)) o.visible = false;
          if (o.userData && (o.userData.annotation || o.userData.decoration)) o.visible = false;
        });
      });
      root.updateWorldMatrix(true, true);
      const { GLTFExporter } = await import('three/addons/exporters/GLTFExporter.js');
      const glb = await new GLTFExporter().parseAsync(root, { binary: true, onlyVisible: true });
      parts.forEach((q) => {
        if (!q.holder) return;
        q.holder.traverse((o) => { o.visible = true; });
      });
      const buf = glb instanceof ArrayBuffer ? glb : null;
      if (!buf) return null;
      const u8 = new Uint8Array(buf);
      let s = '';
      const chunk = 0x8000;
      for (let i = 0; i < u8.length; i += chunk) {
        s += String.fromCharCode.apply(null, u8.subarray(i, i + chunk));
      }
      return btoa(s);
    },
  };
}
