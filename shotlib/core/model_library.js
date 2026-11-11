// Licensed glTF library. Paths are served as /project/<repo-relative>.
// Preload once in assembly.build, then clone per part so heat/opacity stay unique.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

export const LIBRARY = {
  li_ion_18650: {
    url: 'assets/models/li-ion_18650_midpoly/scene.gltf',
    title: 'Li-ion 18650 (MidPoly)',
    author: 'damir CGI',
    license: 'CC-BY-4.0',
  },
  circuit_board: {
    url: 'assets/models/circuit_board_free_download/scene.gltf',
    title: 'Circuit Board (Free Download)',
    author: 'Rowan Design',
    license: 'CC-BY-4.0',
  },
};

function toUrl(p) {
  return p.startsWith('/') ? p : '/project/' + p;
}

const _loaded = new Map();

async function loadRaw(id) {
  if (_loaded.has(id)) return _loaded.get(id);
  const spec = LIBRARY[id];
  if (!spec) throw new Error('model_library: unknown id ' + id);
  const gltf = await new GLTFLoader().loadAsync(toUrl(spec.url));
  const rec = { spec, scene: gltf.scene };
  _loaded.set(id, rec);
  return rec;
}

export async function preloadLibrary(ids = Object.keys(LIBRARY)) {
  const out = {};
  await Promise.all(ids.map(async (id) => {
    try {
      out[id] = await loadRaw(id);
    } catch (err) {
      console.warn('model_library: failed to load', id, err && err.message);
      out[id] = null;
    }
  }));
  return out;
}

export function libraryHas(id) {
  return _loaded.has(id) && !!_loaded.get(id);
}

function firstMesh(root) {
  let found = null;
  root.traverse((o) => { if (!found && o.isMesh) found = o; });
  return found;
}

function prepareClone(obj) {
  const c = obj.clone(true);
  c.traverse((o) => {
    if (!o.isMesh) return;
    o.castShadow = o.receiveShadow = true;
    if (Array.isArray(o.material)) o.material = o.material.map((m) => m && m.clone());
    else if (o.material) o.material = o.material.clone();
  });
  return c;
}

function collectMats(root, extraMats) {
  root.traverse((o) => {
    if (!o.isMesh || !o.material) return;
    const list = Array.isArray(o.material) ? o.material : [o.material];
    for (const m of list) {
      if (m && extraMats.indexOf(m) < 0) extraMats.push(m);
    }
  });
}

function orientLongestToZ(obj) {
  obj.updateMatrixWorld(true);
  const box = new THREE.Box3().setFromObject(obj);
  const size = box.getSize(new THREE.Vector3());
  if (size.x >= size.y && size.x >= size.z) obj.rotation.y += Math.PI / 2;
  else if (size.y >= size.x && size.y >= size.z) obj.rotation.x += Math.PI / 2;
  obj.updateMatrixWorld(true);
}

function sitAndScale(obj, { height, radius, box } = {}) {
  obj.updateMatrixWorld(true);
  const b = new THREE.Box3().setFromObject(obj);
  const size = b.getSize(new THREE.Vector3());
  if (box) {
    const [sx, sy, sz] = box;
    const k = Math.min(
      sx / Math.max(size.x, 1e-6),
      sy / Math.max(size.y, 1e-6),
      sz / Math.max(size.z, 1e-6),
    );
    obj.scale.multiplyScalar(k);
    obj.updateMatrixWorld(true);
    const b2 = new THREE.Box3().setFromObject(obj);
    const c2 = b2.getCenter(new THREE.Vector3());
    obj.position.x -= c2.x;
    obj.position.y -= c2.y;
    obj.position.z -= c2.z;
  } else {
    const kH = height ? height / Math.max(size.z, 1e-6) : 1;
    let k = kH;
    if (radius) {
      const curR = 0.5 * Math.max(size.x, size.y);
      k = 0.5 * (kH + radius / Math.max(curR, 1e-6));
    }
    obj.scale.multiplyScalar(k);
    obj.updateMatrixWorld(true);
    const b2 = new THREE.Box3().setFromObject(obj);
    const c2 = b2.getCenter(new THREE.Vector3());
    obj.position.x -= c2.x;
    obj.position.y -= c2.y;
    obj.position.z -= b2.min.z;
  }
}

export function instanceCell(extraMats, { r = 0.9, h = 6.5 } = {}) {
  const rec = _loaded.get('li_ion_18650');
  if (!rec) return null;
  const mesh = firstMesh(rec.scene);
  if (!mesh) return null;
  const grp = new THREE.Group();
  const cell = prepareClone(mesh);
  cell.position.set(0, 0, 0);
  cell.rotation.set(0, 0, 0);
  cell.scale.set(1, 1, 1);
  grp.add(cell);
  // Scale the mesh, not the wrapper: later scene-unit children (heat
  // halos) must not inherit the ~100x metres-to-scene scale.
  // Source mesh is already Z-long (18650 in metres). Do not apply a second Y-up tilt.
  orientLongestToZ(cell);
  sitAndScale(cell, { height: h, radius: r });
  grp.traverse((o) => {
    if (!o.isMesh || !o.material) return;
    const mats = Array.isArray(o.material) ? o.material : [o.material];
    mats.forEach((m) => {
      if (!m) return;
      if (m.envMapIntensity !== undefined) m.envMapIntensity = 0.55;
      if (m.color && m.map) m.color.multiplyScalar(0.92);
      m.userData = m.userData || {};
      m.userData.fromLibrary = 'li_ion_18650';
      m.userData.cellCap = true;
    });
  });
  collectMats(grp, extraMats);
  return grp;
}

export function instanceBoard(extraMats, { size = [6.6, 5.2, 0.4] } = {}) {
  const rec = _loaded.get('circuit_board');
  if (!rec) return null;
  const grp = new THREE.Group();
  const board = prepareClone(rec.scene);
  board.rotation.x = Math.PI / 2;
  grp.add(board);
  sitAndScale(grp, { box: size });
  grp.traverse((o) => {
    if (!o.isMesh || !o.material) return;
    const mats = Array.isArray(o.material) ? o.material : [o.material];
    mats.forEach((m) => {
      if (!m) return;
      if (m.emissive) { m.emissive.setRGB(0, 0, 0); m.emissiveIntensity = 0; }
      if (m.envMapIntensity !== undefined) m.envMapIntensity = 0.35;
      m.userData = m.userData || {};
      m.userData.fromLibrary = 'circuit_board';
    });
  });
  collectMats(grp, extraMats);
  return grp;
}
