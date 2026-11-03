// TEMPLATE path_follow — camera travels along/onto a linear system (cable, pipe, conveyor, wire) laid in a world,
// with data/flow pulses racing along it. hs_001: seabed (beat 1, loop target) + dive (beat 8b, lands on seabed frame 1).
// params: world{type:'seabed', shallow?, seed?, caustics?}, path{x0,x1,amp,freq,z,radius,color}, pulse{color,period,width,strength,from,to}|false,
//         camera: preset name | {keys:[[u,[pos],[target]],...], ease}, lens
import * as K from '../core/kit.js';
export const PRESETS = {
  track_low: { keys: [[0, [-3.2, -2.3, 1.25], [0.2, 0, -0.1]], [1, [-0.4, -2.1, 1.05], [3.0, 0, -0.1]]] },
  descend_to_track: { keys: [[0, [-5.5, -1.2, 9.0], [-2.0, 0.6, 0.0]], [1, [-3.2, -2.3, 1.25], [0.2, 0, -0.1]]] },
  hero_side: { keys: [[0, [0, -6, 2.0], [0, 0, 0.2]], [1, [3, -5.5, 1.6], [3, 0, 0.2]]], ease: 'sine' },
};
export async function build(S, p) {
  const w = p.world || { type: 'seabed' };
  const world = K.seabedWorld(S, w);
  const P = { x0: -40, x1: 40, amp: 0.35, freq: 0.15, z: 0.13, radius: 0.13, color: [0.035, 0.04, 0.05], ...(p.path || {}) };
  const pts = []; for (let i = 0; i <= 160; i++) { const x = P.x0 + (P.x1 - P.x0) * i / 160; pts.push([x, P.amp * Math.sin(x * P.freq), P.z]); }
  const pu = p.pulse === false ? null : { color: [0.0, 0.85, 1.0], period: 3.2, width: 0.35, strength: 1.6, from: 0, to: 18, ...(p.pulse || {}) };
  const pm = pu ? K.pulseMaterial(P.color, pu.color, { period: pu.period, width: pu.width, length: P.x1 - P.x0, strength: pu.strength }) : { mat: K.toon(P.color, { rough: 0.35 }), set() {} };
  K.tube(S.scene, pts, P.radius, pm.mat, { seg: 400, radial: 16 });
  const cam = typeof p.camera === 'string' ? PRESETS[p.camera] : (p.camera || PRESETS.track_low);
  S.setLens(p.lens ?? 30);
  return { update(u, t) { world.update(u, t); if (pu) pm.set(pu.from + (pu.to - pu.from) * u); K.moveCamera(S, cam, u); } };
}
