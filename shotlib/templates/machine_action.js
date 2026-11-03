// TEMPLATE machine_action — one stylized machine doing one job in a world. Machines (procedural, own work):
//   cable_ship  : ship pays out cable over a stern A-frame sheave (sea surface)
//   repair_ship : repair ship hauls a cable end over its bow sheave with a grapnel (sea surface)
//   plough      : sea plough buries a cable in a trench (shallow seabed)
//   anchor_drag : dragged ship anchor snags a data cable -> spark, cable parts, pulses stop beyond the break (seabed)
// params: machine, frames[f0,f1] (window of the machine's 1-based action timeline to show), camera{keys} (optional override),
//         hull_color, world{...}, lens, seed
import * as THREE from 'three';
import * as K from '../core/kit.js';
const D = Math.PI / 180;
const M = {};

function ship(S, repair, p) {
  const sh = new THREE.Group(); S.scene.add(sh);
  const H = { hull: K.toon(p.hull_color ?? (repair ? [0.92, 0.92, 0.95] : [0.04, 0.14, 0.48]), { rough: 0.4 }), red: K.toon([0.85, 0.1, 0.08], { rough: 0.5 }),
    white: K.toon([0.96, 0.96, 0.98], { rough: 0.5 }), win: K.toon([0.05, 0.08, 0.15], { rough: 0.2 }), yel: K.toon([1.0, 0.75, 0.05], { rough: 0.4 }),
    orange: K.toon([1.0, 0.42, 0.08], { rough: 0.4 }), deck: K.toon([0.55, 0.6, 0.62], { rough: 0.7 }), cab: K.toon([0.03, 0.035, 0.045], { rough: 0.35 }) };
  K.box(sh, [8, 2.1, 1.5], [0, 0, 0.45], H.hull, { bevel: 0.12 });
  K.box(sh, [1.5, 1.5, 1.5], [4.0, 0, 0.45], H.hull, { bevel: 0.12, rot: [0, 0, 45 * D] });
  K.box(sh, [8.06, 2.14, 0.3], [0, 0, -0.18], H.red, { bevel: 0.02 });
  K.box(sh, [8.04, 2.12, 0.14], [0, 0, 1.05], repair ? H.red : H.white, { bevel: 0.02 });
  K.box(sh, [7.6, 1.9, 0.08], [0, 0, 1.22], H.deck, { bevel: 0 });
  const bx = repair ? -1.2 : 1.6;
  K.box(sh, [2.1, 1.7, 1.2], [bx, 0, 1.85], H.white); K.box(sh, [2.14, 1.74, 0.26], [bx, 0, 2.15], H.win, { bevel: 0.02 });
  K.box(sh, [1.4, 1.3, 0.6], [bx, 0, 2.75], H.white); K.box(sh, [0.1, 0.1, 1.4], [bx, 0, 3.6], H.white, { bevel: 0 });
  K.cylinder(sh, 0.32, 1.0, [bx - 1.2, 0, 2.3], H.orange);
  return { sh, H };
}

M.cable_ship = (S, p) => {
  const N = 55, w = K.seaSurfaceWorld(S, p.world || {}); const { sh, H } = ship(S, false, p);
  for (const s of [-1, 1]) K.box(sh, [0.2, 0.2, 2.0], [-3.8, s * 0.8, 2.2], H.yel, { rot: [0, -15 * D, 0] });
  K.box(sh, [0.25, 1.8, 0.25], [-4.05, 0, 3.15], H.yel);
  const whl = K.cylinder(sh, 0.45, 0.3, [-4.15, 0, 2.75], H.yel, [90 * D, 0, 0]);
  K.cylinder(sh, 0.65, 1.4, [-1.3, 0, 1.95], H.cab, [90 * D, 0, 0]);
  K.tube(sh, [[-1.3, 0, 2.6], [-3.0, 0, 3.05], [-4.15, 0, 3.2], [-4.7, 0, 2.6], [-5.6, 0, 1.2], [-6.6, 0, -0.2], [-7.5, 0, -1.5]], 0.11, H.cab, { seg: 80 });
  const r = K.rng(p.seed ?? 7), foamM = K.toon([1, 1, 1], { emit: [1, 1, 1], emitStrength: 0.4, alpha: 0.8 }), ico = new THREE.IcosahedronGeometry(1, 2);
  for (let j = 0; j < 26; j++) { const o = new THREE.Mesh(ico, foamM); const s = K.uni(r, 0.12, 0.3); o.scale.set(s, s, s * 0.25); o.position.set(-4.4 - j * 0.45, K.uni(r, -1, 1) * (0.5 + j * 0.06), 0.05); sh.add(o); }
  const cam = p.camera ?? { keys: [[0, [-10.5, -7.0, 3.6], [-3.2, 0, 1.3]], [1, [-6.0, -7.2, 3.0], [0.2, 0, 1.5]]] };
  return { N, update(f, u, t) { w.update(u, t); sh.position.x = 3.2 * (f - 1) / (N - 1); whl.rotation.y = -720 * D * (f - 1) / (N - 1); sh.rotation.x = 1.2 * D * Math.sin(t * 2.1); K.moveCamera(S, cam, (f - 1) / (N - 1)); } };
};

M.repair_ship = (S, p) => {
  const N = 40, w = K.seaSurfaceWorld(S, p.world || {}); const { sh, H } = ship(S, true, p);
  K.box(sh, [0.25, 1.4, 0.25], [4.25, 0, 2.3], H.yel); for (const s of [-1, 1]) K.box(sh, [0.2, 0.2, 1.1], [4.25, s * 0.6, 1.75], H.yel);
  const whl = K.cylinder(sh, 0.4, 0.3, [4.6, 0, 2.3], H.yel, [90 * D, 0, 0]);
  const haul = K.tube(sh, [[-1, 0, 1.5], [2, 0, 2.0], [4.6, 0, 2.7], [5.2, 0, 2.1], [5.8, 0, 0.8], [6.3, 0, -0.6], [6.6, 0, -2.0]], 0.11, H.cab, { seg: 120 });
  const grap = K.toon([1.0, 0.6, 0.05], { rough: 0.4, metal: 0.3 }), g = new THREE.Group(); sh.add(g);
  K.box(g, [0.12, 0.12, 0.9], [0, 0, 0], grap, { bevel: 0.02 });
  for (let a = 0; a < 4; a++) K.box(g, [0.5, 0.1, 0.1], [0.22 * Math.cos(a * Math.PI / 2), 0.22 * Math.sin(a * Math.PI / 2), -0.45], grap, { bevel: 0.02, rot: [0, -35 * D, a * Math.PI / 2] });
  K.box(sh, [0.3, 0.3, 3.0], [2.6, 0.7, 2.7], H.yel); K.box(sh, [5.0, 0.25, 0.25], [4.9, 0.4, 4.2], H.yel, { rot: [0, -10 * D, -8 * D] });
  const r = K.rng(p.seed ?? 7), spl = K.toon([1, 1, 1], { emit: [1, 1, 1], emitStrength: 0.8, alpha: 0.8 }), drops = [];
  for (let j = 0; j < 8; j++) { const o = new THREE.Mesh(new THREE.IcosahedronGeometry(0.12, 1), spl); o.position.set(6.4 + K.uni(r, -.5, .5), K.uni(r, -.5, .5), 0); sh.add(o); drops.push([o, 1 + j * 4, K.uni(r, 0.6, 1.3)]); }
  const cam = p.camera ?? { keys: [[0, [12.0, -8.5, 4.4], [3.6, 0, 1.2]], [1, [10.2, -6.8, 3.4], [4.4, 0, 1.4]]] };
  return { N, update(f, u, t) { const k = (f - 1) / (N - 1); w.update(u, t);
    haul.grow(0, 0.55 + 0.45 * k); g.position.set(6.5 - 1.2 * k, 0, -0.9 + 3.1 * k); whl.rotation.y = 360 * D * k; sh.rotation.x = 1.2 * D * Math.sin(t * 2.1);
    for (const [o, f0, h] of drops) o.position.z = K.at([[f0, 0], [f0 + 7, h], [f0 + 13, 0]], f);
    K.moveCamera(S, cam, k); } };
};

M.plough = (S, p) => {
  const N = 45, w = K.seabedWorld(S, { shallow: true, ...(p.world || {}) });
  const yel = K.toon([1.0, 0.72, 0.03], { rough: 0.4 }), dark = K.toon([0.08, 0.08, 0.1], { rough: 0.5 });
  const pl = new THREE.Group(); S.scene.add(pl);
  K.box(pl, [2.6, 1.3, 0.7], [0, 0, 0.75], yel); for (const s of [-1, 1]) K.box(pl, [3.4, 0.22, 0.18], [0, s * 0.85, 0.12], dark);
  K.box(pl, [0.3, 0.35, 1.0], [-0.9, 0, 0.1], dark, { rot: [0, 25 * D, 0] }); K.box(pl, [2.0, 0.15, 0.15], [2.0, 0, 1.1], yel, { rot: [0, -20 * D, 0] });
  K.box(pl, [0.8, 0.5, 0.35], [0.4, 0, 1.25], dark);
  const cm = K.toon([0.035, 0.04, 0.05], { rough: 0.35 });
  K.tube(pl, [[0.4, 0, 1.4], [2.5, 0, 3.2], [8, 0, 9], [14, 0, 16]], 0.12, cm); K.tube(pl, [[3.0, 0, 1.45], [6, 0.3, 4.2], [12, 0.4, 11], [16, 0.4, 17]], 0.05, dark);
  const md = K.tube(S.scene, Array.from({ length: 61 }, (_, i) => [-30 + i, 0, 0]), 0.45, K.toon([0.78, 0.55, 0.32], { rough: 0.95 }), { seg: 240 }); md.scale.z = 0.4;
  const r = K.rng(p.seed ?? 7), puffM = K.toon([0.98, 0.88, 0.68], { rough: 1, alpha: 0.4 }), puffs = [];
  for (let j = 0; j < 7; j++) { const o = new THREE.Mesh(new THREE.SphereGeometry(0.3, 12, 8), puffM); o.position.set(-1.4 - j * 0.35, K.uni(r, -.5, .5), 0.35); pl.add(o); puffs.push([o, j]); }
  const X0 = -3, X1 = 3, cam = p.camera ?? { keys: [[0, [X0 - 3.5, -6.5, 2.6], [X0 + 0.3, 0, 0.7]], [1, [X1 - 2.0, -5.2, 2.0], [X1 + 0.3, 0, 0.7]]] };
  return { N, update(f, u, t) { const k = (f - 1) / (N - 1), x = X0 + (X1 - X0) * k; w.update(u, t); pl.position.x = x; md.grow(0, (x - 1.3 + 30) / 60);
    for (const [o, j] of puffs) { const ph = ((f - 1 - j * 2) % 14 + 14) % 14; o.scale.setScalar(ph < 7 ? 0.6 + 1.3 * ph / 7 : 1.9 - 1.3 * (ph - 7) / 7); }
    K.moveCamera(S, cam, k); } };
};

M.anchor_drag = (S, p) => {
  const N = 70, w = K.seabedWorld(S, { caustics: false, ...(p.world || {}) });
  const pts = (a, b, n) => Array.from({ length: n + 1 }, (_, i) => { const x = a + (b - a) * i / n; return [x, 0.35 * Math.sin(x * 0.15), 0.13]; });
  const mk = () => K.pulseMaterial([0.035, 0.04, 0.05], [0.0, 0.85, 1.0], { period: 3.2, width: 0.35, length: 40, strength: 1.6 });
  const PL = mk(), PR = mk();
  const pivL = new THREE.Group(); pivL.position.x = -40; S.scene.add(pivL); const L = K.tube(pivL, pts(-40, 0, 80).map(q => [q[0] + 40, q[1], q[2]]), 0.13, PL.mat, { seg: 200, radial: 16 });
  const pivR = new THREE.Group(); pivR.position.x = 40; S.scene.add(pivR); const R = K.tube(pivR, pts(0, 40, 80).map(q => [q[0] - 40, q[1], q[2]]), 0.13, PR.mat, { seg: 200, radial: 16 });
  const metal = K.toon([0.16, 0.17, 0.22], { rough: 0.4, metal: 0.5 });
  const an = new THREE.Group(); S.scene.add(an); const body = new THREE.Group(); an.add(body);
  body.rotation.x = 76 * D; body.position.z = 0.55; body.scale.setScalar(1.2);
  K.cylinder(body, 0.13, 3.0, [0, 0, 1.5], metal, [0, 0, 0], 16);
  const arc = []; for (let a = -75; a <= 75; a += 10) { const t = a * D; arc.push([1.25 * Math.sin(t), 0, 0.75 - 0.75 * Math.cos(t)]); }
  K.tube(body, arc, 0.12, metal, { seg: 40 });
  const cone = new THREE.ConeGeometry(0.42, 0.8, 3); cone.rotateX(Math.PI / 2);
  for (const s of [-1, 1]) { const t = 75 * D, f = new THREE.Mesh(cone, metal); f.position.set(s * 1.25 * Math.sin(t) - s * 0.08, 0, 0.75 - 0.75 * Math.cos(t) + 0.2); f.rotation.set(0, s * -28 * D, 0); f.scale.y = 0.35; f.castShadow = true; body.add(f); }
  K.cylinder(body, 0.09, 2.2, [0, 0, 2.65], metal, [90 * D, 0, 0], 12);
  const tor = new THREE.Mesh(new THREE.TorusGeometry(0.3, 0.07, 10, 24), metal); tor.position.set(0, 0, 3.25); tor.rotation.set(0, 90 * D, 0); body.add(tor);
  const ring = new THREE.Vector3(0, 0, 3.25).multiplyScalar(1.2).applyAxisAngle(new THREE.Vector3(1, 0, 0), 76 * D).add(new THREE.Vector3(0, 0, 0.55));
  K.tube(an, [ring.toArray(), [0, ring.y - 5, ring.z + 1.2], [0, ring.y - 14, ring.z + 5], [0, ring.y - 28, ring.z + 15]], 0.07, K.toon([0.3, 0.3, 0.33], { rough: 0.5, metal: 0.4 }), { seg: 60 });
  const spark = new THREE.Mesh(new THREE.IcosahedronGeometry(0.35, 2), K.glow([1.0, 0.75, 0.3], 4)); spark.position.set(0, 0.05, 0.25); S.scene.add(spark);
  const fl = new THREE.PointLight(K.col([1.0, 0.7, 0.3]), 0, 8); fl.position.set(0, 0.05, 0.8); S.scene.add(fl);
  const camA = { keys: [[1, [9.0, -12.0, 3.2], [0.0, -6.5, 0.6]], [35, [7.5, -6.5, 2.6], [0.0, -1.5, 0.5]], [36, [5.0, -5.2, 2.0], [0.0, -0.4, 0.4]], [70, [4.0, -4.0, 1.6], [0.0, 0.4, 0.4]]] };
  const cam = p.camera ?? camA;   // camera keys here are in machine frames
  return { N, frameCam: true, update(f, u, t) {
    w.update(u, t);
    an.position.set(...K.at([[1, [0.4, -7.5, 0]], [38, [0.4, -0.3, 0]], [48, [0.4, 0.8, 0]], [70, [0.4, 1.7, 0]]], f));
    PL.set(28 * (f - 1) / 69); PR.set(K.at([[1, 0], [40, 16]], f)); PR.setStrength(K.at([[40, 1.6], [44, 0]], f));
    const sw = K.at([[40, 0], [48, 2.2]], f) * D; pivL.rotation.z = sw; pivR.rotation.z = -sw;   // snapped ends swing apart
    const s = K.at([[39, 0.01], [41, 1.4], [45, 0.5], [49, 0.01]], f); spark.scale.setScalar(s); spark.visible = s > 0.02; fl.intensity = s * 30;
    K.moveCamera(S, cam, f);
  } };
};

export async function build(S, p) {
  const m = M[p.machine]; if (!m) throw new Error('unknown machine ' + p.machine);
  const X = m(S, p); S.setLens(p.lens ?? (p.machine === 'anchor_drag' ? 28 : 30));
  const [f0, f1] = p.frames ?? [1, X.N];
  return { update(u, t) { X.update(f0 + (f1 - f0) * u, u, t); } };
}
