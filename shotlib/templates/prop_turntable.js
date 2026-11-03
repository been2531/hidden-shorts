// TEMPLATE prop_turntable — hero reveal of one glTF prop (CC0 asset or own model) on a studio floor: orbit + push-in.
// Good for "this is the [object]" beats. params: model (path under project), size, orbit_deg[a,b], dist[a,b], height, floor, bg, lens
import * as THREE from 'three';
import * as K from '../core/kit.js';
import { loadProp } from '../core/gltf.js';
export async function build(S, p) {
  S.scene.background = K.col(p.bg ?? [0.02, 0.18, 0.28]); K.studioEnv(S, p.env ?? 0.25);
  const prop = await loadProp(p.model, { size: p.size ?? 2 }); S.scene.add(prop);
  if (p.floor !== false) { const f = new THREE.Mesh(new THREE.CircleGeometry(30, 64), K.toon(p.floor ?? [0.45, 0.33, 0.22], { rough: 0.9 })); f.receiveShadow = true; S.scene.add(f); }
  K.sun(S, [0.4, -0.5, 0.8], p.sun ?? 1.6, [1, 0.96, 0.88], { extent: 4 });
  const orb = p.orbit_deg ?? [-30, 30], dist = p.dist ?? [6, 4.5], h = p.height ?? 1.6, tz = (p.size ?? 2) * 0.4;
  S.setLens(p.lens ?? 40);
  return { update(u) { const a = K.at([[0, orb[0]], [1, orb[1]]], u, 'sine') * Math.PI / 180, r = K.at([[0, dist[0]], [1, dist[1]]], u, 'sine');
    S.camera.position.set(r * Math.sin(a), -r * Math.cos(a), h); S.camera.lookAt(0, 0, tz); } };
}
