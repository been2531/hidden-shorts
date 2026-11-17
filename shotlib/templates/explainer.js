// TEMPLATE explainer — story engine v1 (spec 2026-11-17).
// Replays a per-frame plan from explainer/camera.py verbatim: camera pose,
// per-part explode offset, opacity, cutaway clip, spin. No camera logic here,
// so the analytic QC in Python sees exactly what is rendered.
// params: { model, index, plan_url, bg, exposure, env, inserts:[...] }
import * as THREE from 'three';
import * as K from '../core/kit.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';

const HOUSE = {
  copper: { color: 0xc27a45, metalness: 1.0, roughness: 0.32 },
  steel: { color: 0x9aa0a6, metalness: 1.0, roughness: 0.38 },
  dark_steel: { color: 0x4a4f55, metalness: 0.9, roughness: 0.45 },
  magnet_n: { color: 0xc8483c, metalness: 0.2, roughness: 0.45 },
  magnet_s: { color: 0x3f6fb5, metalness: 0.2, roughness: 0.45 },
  plastic: { color: 0xe9e4d8, metalness: 0.0, roughness: 0.55 },
  matte_black: { color: 0x26272a, metalness: 0.1, roughness: 0.6 },
  aluminium: { color: 0xd3d6da, metalness: 1.0, roughness: 0.28 },
  wire_red: { color: 0xc23b30, metalness: 0.0, roughness: 0.5 },
};
const house = (k) => new THREE.MeshStandardMaterial({ ...(HOUSE[k] || HOUSE.steel), side: THREE.DoubleSide });

function m4(R, s, c) {
  // world = s * (R @ src - c)
  const m = new THREE.Matrix4();
  m.set(s * R[0][0], s * R[0][1], s * R[0][2], -s * c[0],
        s * R[1][0], s * R[1][1], s * R[1][2], -s * c[1],
        s * R[2][0], s * R[2][1], s * R[2][2], -s * c[2],
        0, 0, 0, 1);
  return m;
}

function coilRing(ins) {
  const g = new THREE.Group(), r = ins.r, h = ins.h, n = ins.teeth || 12;
  const core = new THREE.Mesh(new THREE.CylinderGeometry(r * 0.5, r * 0.5, h, 48), house('steel'));
  core.rotation.x = Math.PI / 2; g.add(core);
  const hub = new THREE.Mesh(new THREE.CylinderGeometry(r * 0.22, r * 0.22, h * 1.6, 32), house('dark_steel'));
  hub.rotation.x = Math.PI / 2; g.add(hub);
  for (let k = 0; k < n; k++) {
    const a = k / n * Math.PI * 2, piv = new THREE.Group(); piv.rotation.z = a; g.add(piv);
    const tooth = new THREE.Mesh(new THREE.BoxGeometry(r * 0.52, r * 0.12, h * 0.9), house('steel'));
    tooth.position.x = r * 0.72; piv.add(tooth);
    const coil = new THREE.Mesh(new RoundedBoxGeometry(r * 0.34, r * 0.24, h * 1.0, 3, r * 0.06), house('copper'));
    coil.position.x = r * 0.7; piv.add(coil);
  }
  return g;
}

function magnetRing(ins) {
  const g = new THREE.Group(), r = ins.r, h = ins.h, n = ins.poles || 12;
  const back = new THREE.Mesh(new THREE.CylinderGeometry(r * 1.08, r * 1.08, h, 64, 1, true), house('dark_steel'));
  back.rotation.x = Math.PI / 2; g.add(back);
  for (let k = 0; k < n; k++) {
    const a = (k + 0.5) / n * Math.PI * 2, piv = new THREE.Group(); piv.rotation.z = a; g.add(piv);
    const w = 2 * Math.PI * r / n * 0.86;
    const seg = new THREE.Mesh(new RoundedBoxGeometry(r * 0.12, w, h * 0.92, 2, r * 0.02), house(k % 2 ? 'magnet_s' : 'magnet_n'));
    seg.position.x = r; piv.add(seg);
  }
  return g;
}

function cageRotor(ins) {
  // Squirrel-cage outer rotor of a PSC induction fan motor: laminated steel
  // ring with skewed die-cast aluminium bars shorted by two end rings.
  const g = new THREE.Group(), r = ins.r, h = ins.h, n = ins.bars || 23, skew = ins.skew ?? 0.35;
  const steel = new THREE.Mesh(new THREE.CylinderGeometry(r, r, h, 72, 1, true), house('dark_steel'));
  steel.rotation.x = Math.PI / 2; g.add(steel);
  const inner = new THREE.Mesh(new THREE.CylinderGeometry(r * 0.9, r * 0.9, h, 72, 1, true), house('steel'));
  inner.rotation.x = Math.PI / 2; g.add(inner);
  for (const z of [-h / 2, h / 2]) {
    const ring = new THREE.Mesh(new THREE.TorusGeometry(r * 0.95, h * 0.09, 10, 72), house('aluminium'));
    ring.position.z = z; g.add(ring);
  }
  const len = Math.hypot(h, 2 * Math.PI * r / n * skew * 2);
  for (let k = 0; k < n; k++) {
    const a = k / n * Math.PI * 2, piv = new THREE.Group(); piv.rotation.z = a; g.add(piv);
    const bar = new THREE.Mesh(new THREE.BoxGeometry(r * 0.07, r * 0.07, len), house('aluminium'));
    bar.position.x = r * 0.93; bar.rotation.x = Math.atan2(2 * Math.PI * r / n * skew * 2, h); piv.add(bar);
  }
  return g;
}

function capacitor(ins) {
  // Fan run capacitor (metallised-film, rectangular can) with two leads.
  const g = new THREE.Group(), [sx, sy, sz] = ins.size || [0.05, 0.022, 0.03];
  const body = new THREE.Mesh(new RoundedBoxGeometry(sx, sy, sz, 3, Math.min(sx, sy, sz) * 0.18), house('matte_black'));
  g.add(body);
  const plate = new THREE.Mesh(new THREE.BoxGeometry(sx * 0.7, sy * 0.04, sz * 0.55), house('plastic'));
  plate.position.y = -sy / 2 - sy * 0.01; g.add(plate);
  for (const [dx, mat] of [[-sx * 0.2, 'wire_red'], [sx * 0.2, 'matte_black']]) {
    const w = new THREE.Mesh(new THREE.CylinderGeometry(sz * 0.05, sz * 0.05, sz * 0.5, 10), house(mat));
    w.rotation.x = Math.PI / 2; w.position.set(dx, 0, sz / 2 + sz * 0.2); g.add(w);
  }
  return g;
}

const BUILDERS = { ring: magnetRing, coil_ring: coilRing, cage: cageRotor, capacitor };

export async function build(S, p) {
  const plan = await (await fetch(p.plan_url)).json();
  const idx = p.index;
  S.scene.background = new THREE.Color(p.bg || '#F4EFE4');
  K.studioEnv(S, p.env ?? 0.9);
  const key = new THREE.DirectionalLight(0xffffff, p.key ?? 1.6); key.position.set(-2, -3, 4); S.scene.add(key);
  const rim = new THREE.DirectionalLight(0xfff2e0, 0.7); rim.position.set(3, 2, 2); S.scene.add(rim);
  S.renderer.localClippingEnabled = true;
  S.camera.near = 0.01; S.camera.far = 50; S.camera.updateProjectionMatrix();

  const g = await new GLTFLoader().loadAsync(p.model.startsWith('/') ? p.model : '/project/' + p.model);
  g.scene.updateMatrixWorld(true);
  const T = idx.transform, M = m4(T.rotation, T.scale, T.centre);
  const parts = {};
  for (const [name, info] of Object.entries(idx.parts)) {
    const wrap = new THREE.Group(), pivot = new THREE.Group(), inner = new THREE.Group();
    const c = info.centre;
    pivot.position.set(c[0], c[1], c[2]); inner.position.set(-c[0], -c[1], -c[2]);
    wrap.add(pivot); pivot.add(inner); S.scene.add(wrap);
    let obj = null;
    if (info.source === 'asset') {
      obj = g.scene.getObjectByName(name);
      if (!obj) throw new Error('explainer: part not in model: ' + name);
      const wm = obj.matrixWorld.clone();
      obj.parent && obj.parent.remove(obj);
      obj.matrixAutoUpdate = false; obj.matrix.copy(M.clone().multiply(wm));
      inner.add(obj);
    } else {
      const ins = (p.inserts || []).find(i => i.name === name) || {};
      obj = (BUILDERS[ins.kind] || coilRing)(ins);
      obj.position.set(...(ins.at || [0, 0, 0]));
      inner.add(obj);
    }
    const mats = [];
    obj.traverse(o => {
      if (!o.isMesh) return;
      o.material = Array.isArray(o.material) ? o.material.map(m => m.clone()) : o.material.clone();
      for (const m of [].concat(o.material)) { m.side = THREE.DoubleSide; m.clippingPlanes = []; mats.push(m); }
    });
    const plane = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0);
    parts[name] = { wrap, pivot, mats, plane, info, op: 1 };
  }
  S.camera.up.set(0, 0, 1);

  return {
    plan,
    update(u, tsec) {
      const n = plan.frames.length;
      const fi = Math.max(0, Math.min(n - 1, Math.round(tsec * plan.fps)));
      const f = plan.frames[fi];
      const c = f.cam;
      S.camera.position.set(...c.eye); S.camera.fov = c.fov; S.camera.updateProjectionMatrix();
      S.camera.lookAt(new THREE.Vector3(...c.target));
      for (const [name, P] of Object.entries(parts)) {
        const st = f.parts[name]; if (!st) continue;
        P.wrap.position.set(...st.off);
        P.pivot.rotation.z = THREE.MathUtils.degToRad(st.spin || 0);
        const op = st.op;
        P.wrap.visible = op > 0.01;
        const lo = P.info.bbox[0][1] + st.off[1], mid = P.info.centre[1] + st.off[1];
        const cut = st.cut || 0;
        // keep y >= plane level: level sweeps from below the part (no cut) to its centre (half cut)
        P.plane.constant = -(lo - 1e-3 + cut * (mid - lo + 1e-3));
        for (const m of P.mats) {
          const tr = op < 0.999, clip = cut > 1e-4;
          // transparent / clipping toggles change the shader program.
          if (m.transparent !== tr || (m.clippingPlanes.length > 0) !== clip) m.needsUpdate = true;
          m.transparent = tr; m.opacity = op; m.depthWrite = !tr;
          m.clippingPlanes = clip ? [P.plane] : [];
        }
      }
    },
  };
}
