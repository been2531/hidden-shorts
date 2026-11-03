// TEMPLATE exploded_view — concentric layers of a long object (cable, pipe, wire, tunnel lining) telescope out of a flush cut;
// optional scale-reference prop beside it (e.g. garden hose). Studio lighting + environment reflections for metals.
// params: layers[{name, radius, color, metal?, rough?, ring?{count,radius,wire}}], cores{count,radius,ring,colors}, step, explode{start,stagger,move} (u),
//         spin_deg[a,b], tilt_deg[y,z], reference{radius,color,offset_y,visible:[u0,u1]}, camera{keys}, lens, bg
import * as THREE from 'three';
import * as K from '../core/kit.js';
export async function build(S, p) {
  S.scene.background = K.col(p.bg ?? [0.0, 0.22, 0.34]);
  K.studioEnv(S, p.env ?? 0.8);
  const L = p.length ?? 8.0, root = new THREE.Group(); S.scene.add(root);
  const groups = [];
  (p.layers || []).forEach((ly) => {
    const m = K.toon(ly.color, { metal: ly.metal ?? 0, rough: ly.rough ?? 0.3 }), objs = [];
    if (ly.ring) for (let k = 0; k < ly.ring.count; k++) { const a = 2 * Math.PI * k / ly.ring.count; objs.push(K.cylX(root, ly.ring.wire, L, 0, m, ly.ring.radius * Math.cos(a), ly.ring.radius * Math.sin(a), 16)); }
    else objs.push(K.cylX(root, ly.radius, L, 0, m, 0, 0, 64));
    groups.push(objs);
  });
  if (p.cores) { const c = p.cores, objs = []; for (let k = 0; k < c.count; k++) { const a = 2 * Math.PI * k / c.count, col = c.colors[k % c.colors.length];
    objs.push(K.cylX(root, c.radius, L, 0, K.toon(col, { emit: col, emitStrength: c.glow ?? 0.35, rough: 0.3 }), c.ring * Math.cos(a), c.ring * Math.sin(a), 12)); } groups.push(objs); }
  const E = { start: 32 / 74, stagger: 3 / 74, move: 20 / 74, ...(p.explode || {}) }, STEP = p.step ?? 0.62, last = groups.length - 1;
  groups.forEach((objs, i) => objs.forEach(o => { o.userData.x0 = o.position.x; o.userData.dx = STEP * i + (i === last && p.cores ? 0.5 : 0); o.userData.s = E.start + i * E.stagger; }));
  let ref = null;
  if (p.reference) { const r = p.reference; ref = K.cylX(root, r.radius, L, 0, K.toon(r.color, { rough: 0.35 }), r.offset_y ?? 1.35, 0, 48); ref.userData.vis = r.visible ?? [0, 1]; }
  const tilt = p.tilt_deg ?? [-32, -10]; root.rotation.set(0, tilt[0] * Math.PI / 180, tilt[1] * Math.PI / 180, 'ZYX');   // ZYX == Blender 'XYZ' euler
  const lights = p.lights ?? [[[4, -4, 5], 2.6, [1, 1, 1]], [[-2, 4, 2], 2.0, [0.4, 0.75, 1.0]], [[6, 2, -2], 1.0, [1.0, 0.8, 0.6]]];
  for (const [pos, k, c] of lights) { const l = new THREE.DirectionalLight(K.col(c), k); l.position.set(...pos); S.scene.add(l); }
  const spin = p.spin_deg ?? [0, 40];
  const cam = p.camera; S.setLens(p.lens ?? 40);
  return { update(u) {
    root.rotation.x = K.at([[0, spin[0]], [1, spin[1]]], u) * Math.PI / 180;
    for (const objs of groups) for (const o of objs) { const k = Math.max(0, Math.min(1, (u - o.userData.s) / E.move)); o.position.x = o.userData.x0 + o.userData.dx * k; }
    if (ref) ref.visible = u >= ref.userData.vis[0] && u <= ref.userData.vis[1];
    K.moveCamera(S, cam, u);
  } };
}
