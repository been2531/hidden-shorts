// TEMPLATE macro_tunnel — macro dolly along a bundle of strands (optical fibres, wires, veins, pipes) with light pulses racing along.
// params: strands{colors[], ring, radius, length, period[min,max], strength, travel}, dust{count}, camera{keys}, lens, bg, seed
import * as THREE from 'three';
import * as K from '../core/kit.js';
export async function build(S, p) {
  S.scene.background = K.col(p.bg ?? [0.0, 0.04, 0.12]); S.scene.fog = new THREE.FogExp2(K.col(p.bg ?? [0.0, 0.04, 0.12]), p.fog ?? 0.025);
  const r = K.rng(p.seed ?? 3), st = { colors: [[0.1, 0.55, 1.0], [1.0, 0.25, 0.3], [0.2, 0.95, 0.4], [1.0, 0.8, 0.1], [0.65, 0.35, 1.0], [1.0, 0.5, 0.1], [0.9, 0.95, 1.0], [0.0, 0.9, 0.9]],
    ring: 0.42, radius: 0.17, length: 240, period: [3.0, 4.5], strength: 1.4, travel: 55, ...(p.strands || {}) };
  const P = st.colors.map((c, k) => {
    const a = 2 * Math.PI * k / st.colors.length, y = st.ring * Math.cos(a), z = st.ring * Math.sin(a);
    const pm = K.pulseMaterial(c.map(v => 0.35 + 0.5 * v), c.map(v => 0.55 + 0.45 * v), { period: K.uni(r, ...st.period), width: 0.5, length: st.length, strength: st.strength, rough: 0.25, axis: 'v' });
    K.cylX(S.scene, st.radius, st.length, st.length / 2, pm.mat, y, z, 32); return [pm, K.uni(r, 0, 3)];
  });
  K.dust(S, p.dust?.count ?? 90, [-8, 26, -4, 4, -3, 3], [0.6, 0.9, 1.0], 0.05);
  const l = new THREE.DirectionalLight(K.col([0.6, 0.85, 1.0]), 2.2); l.position.set(0, -3, 3); S.scene.add(l); S.scene.add(new THREE.AmbientLight(0xffffff, 0.25));
  const cam = p.camera ?? { keys: [[0, [-6.0, -1.2, 1.5], [3.0, 0.3, -0.5]], [1, [6.0, -1.0, 1.1], [15.0, 0.3, -0.5]]] };
  S.setLens(p.lens ?? 28);
  return { update(u) { for (const [pm, ph] of P) pm.set(ph + st.travel * u); K.moveCamera(S, cam, u); } };
}
