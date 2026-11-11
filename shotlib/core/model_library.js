// Licensed glTF library. Paths are served as /project/<repo-relative>.
// Preload once in assembly.build, then clone per part so heat/opacity stay unique.
// Normalize-on-load: +Y up, origin-centered, real-world millimetres, principal
// axes snapped to XYZ. Instance helpers then rotate into the Z-up assembly.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { buildProceduralBms } from './procedural_bms.js';

export const MM_TO_SCENE = 0.1; // 1 assembly unit = 10 mm

export const LIBRARY = {
  li_ion_18650: {
    url: 'assets/models/li-ion_18650_midpoly/scene.gltf',
    title: 'Li-ion 18650 (MidPoly)',
    author: 'damir CGI',
    license: 'CC-BY-4.0',
    extract: 'firstMesh',
    up: '+Y',
    front: '+Z',
    size_mm: [18, 65, 18],
    category: 'cell',
  },
  circuit_board: {
    url: 'assets/models/circuit_board_free_download/scene.gltf',
    title: 'Circuit Board (Free Download)',
    author: 'Rowan Design',
    license: 'CC-BY-4.0',
    extract: 'scene',
    up: '+Y',
    front: '+Z',
    // Axis-aligned hull after visual-edge snap (~113 mm). The previous 142 mm
    // was the fat AABB of the still-yawed Sketchfab square.
    size_mm: [113, 10, 113],
    category: 'pcb',
  },
  procedural_bms: {
    title: 'Procedural li-ion protection board (BMS/PCM strip)',
    author: 'Hidden Systems procedural',
    license: 'internal-procedural',
    procedural: true,
    size_mm: [92, 16, 28],
    category: 'bms',
  },
};

function toUrl(p) {
  return p.startsWith('/') ? p : '/project/' + p;
}

const _loaded = new Map();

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

function samplePoints(obj, maxPts = 2400) {
  const pts = [];
  const tmp = new THREE.Vector3();
  obj.updateWorldMatrix(true, true);
  obj.traverse((o) => {
    const pos = o.isMesh && o.geometry && o.geometry.attributes && o.geometry.attributes.position;
    if (!pos || !o.matrixWorld) return;
    const step = Math.max(1, Math.floor(pos.count / 400));
    for (let i = 0; i < pos.count; i += step) {
      pts.push(tmp.fromBufferAttribute(pos, i).applyMatrix4(o.matrixWorld).clone());
    }
  });
  if (pts.length > maxPts) {
    const keep = [];
    const stride = pts.length / maxPts;
    for (let i = 0; i < maxPts; i++) keep.push(pts[Math.floor(i * stride)]);
    return keep;
  }
  return pts;
}

function yawAboutY(pts) {
  if (!pts || pts.length < 8) return 0;
  let mx = 0, mz = 0;
  for (const p of pts) { mx += p.x; mz += p.z; }
  mx /= pts.length; mz /= pts.length;
  let cxx = 0, czz = 0, cxz = 0;
  for (const p of pts) {
    const x = p.x - mx, z = p.z - mz;
    cxx += x * x; czz += z * z; cxz += x * z;
  }
  // Near-circular (cylinder): leave yaw alone.
  const ratio = Math.max(cxx, czz) / Math.max(1e-9, Math.min(cxx, czz));
  if (ratio < 1.18) return 0;
  return 0.5 * Math.atan2(2 * cxz, cxx - czz);
}

function convexHullXZ(pts) {
  const uniq = [];
  const seen = new Set();
  for (const p of pts) {
    if (!p) continue;
    const k = p.x.toFixed(4) + ',' + p.z.toFixed(4);
    if (seen.has(k)) continue;
    seen.add(k);
    uniq.push({ x: p.x, z: p.z });
  }
  uniq.sort((a, b) => (a.x === b.x ? a.z - b.z : a.x - b.x));
  if (uniq.length < 3) return uniq;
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
  upper.pop();
  lower.pop();
  return lower.concat(upper);
}

// Min-area-rect yaw of the XZ silhouette. Covariance yaw is 0 on a near-square
// board, which left Sketchfab's in-plane rotation in the mesh (PCM ~22°).
function hullYawAboutY(pts) {
  const hull = convexHullXZ(pts);
  if (hull.length < 4) return yawAboutY(pts);
  let bestArea = Infinity;
  let bestAng = 0;
  for (let i = 0; i < hull.length; i++) {
    const a = hull[i], b = hull[(i + 1) % hull.length];
    const edgeAng = Math.atan2(b.z - a.z, b.x - a.x);
    const c = Math.cos(-edgeAng), s = Math.sin(-edgeAng);
    let minX = Infinity, maxX = -Infinity, minZ = Infinity, maxZ = -Infinity;
    for (const pt of hull) {
      const x = pt.x * c - pt.z * s;
      const z = pt.x * s + pt.z * c;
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
  return bestAng;
}

function covariance3(pts) {
  const n = pts.length;
  const mean = new THREE.Vector3();
  pts.forEach((p) => mean.add(p));
  mean.multiplyScalar(1 / n);
  let xx = 0, yy = 0, zz = 0, xy = 0, xz = 0, yz = 0;
  for (const p of pts) {
    const x = p.x - mean.x, y = p.y - mean.y, z = p.z - mean.z;
    xx += x * x; yy += y * y; zz += z * z;
    xy += x * y; xz += x * z; yz += y * z;
  }
  return { xx, yy, zz, xy, xz, yz };
}

function jacobiEigen3(C) {
  const a = [
    [C.xx, C.xy, C.xz],
    [C.xy, C.yy, C.yz],
    [C.xz, C.yz, C.zz],
  ];
  const v = [[1, 0, 0], [0, 1, 0], [0, 0, 1]];
  for (let iter = 0; iter < 24; iter++) {
    let p = 0, q = 1, max = Math.abs(a[0][1]);
    if (Math.abs(a[0][2]) > max) { p = 0; q = 2; max = Math.abs(a[0][2]); }
    if (Math.abs(a[1][2]) > max) { p = 1; q = 2; max = Math.abs(a[1][2]); }
    if (max < 1e-12) break;
    const app = a[p][p], aqq = a[q][q], apq = a[p][q];
    const tau = (aqq - app) / (2 * apq);
    const t = (tau >= 0 ? 1 : -1) / (Math.abs(tau) + Math.sqrt(1 + tau * tau));
    const c = 1 / Math.sqrt(1 + t * t), s = t * c;
    const app2 = c * c * app - 2 * s * c * apq + s * s * aqq;
    const aqq2 = s * s * app + 2 * s * c * apq + c * c * aqq;
    a[p][p] = app2; a[q][q] = aqq2; a[p][q] = a[q][p] = 0;
    for (let r = 0; r < 3; r++) {
      if (r === p || r === q) continue;
      const arp = a[r][p], arq = a[r][q];
      a[r][p] = a[p][r] = c * arp - s * arq;
      a[r][q] = a[q][r] = s * arp + c * arq;
    }
    for (let r = 0; r < 3; r++) {
      const vrp = v[r][p], vrq = v[r][q];
      v[r][p] = c * vrp - s * vrq;
      v[r][q] = s * vrp + c * vrq;
    }
  }
  return {
    values: [a[0][0], a[1][1], a[2][2]],
    vecs: [
      new THREE.Vector3(v[0][0], v[1][0], v[2][0]),
      new THREE.Vector3(v[0][1], v[1][1], v[2][1]),
      new THREE.Vector3(v[0][2], v[1][2], v[2][2]),
    ],
  };
}

function principalAxis(pts, mode) {
  const eig = jacobiEigen3(covariance3(pts));
  let idx = 0;
  for (let i = 1; i < 3; i++) {
    if (mode === 'min' ? eig.values[i] < eig.values[idx] : eig.values[i] > eig.values[idx]) idx = i;
  }
  const axis = eig.vecs[idx];
  if (axis.lengthSq() < 1e-10) return new THREE.Vector3(0, 1, 0);
  if (axis.y < 0) axis.negate();
  return axis.normalize();
}

function alignAxisToY(obj, axis) {
  if (!axis || axis.lengthSq() < 1e-10) return;
  const q = new THREE.Quaternion().setFromUnitVectors(axis.clone().normalize(), new THREE.Vector3(0, 1, 0));
  obj.quaternion.premultiply(q);
  obj.position.applyQuaternion(q);
  obj.updateMatrixWorld(true);
}

function rotateAroundWorldOrigin(obj, axis, angle) {
  const q = new THREE.Quaternion().setFromAxisAngle(axis, angle);
  obj.quaternion.premultiply(q);
  obj.position.applyQuaternion(q);
  obj.updateMatrixWorld(true);
}

function bboxOf(obj) {
  obj.updateWorldMatrix(true, true);
  // precise=true uses vertices; the AABB of a rotated local box around a
  // cylinder is fatter than the cylinder itself.
  const box = new THREE.Box3().setFromObject(obj, true);
  return {
    box,
    size: box.getSize(new THREE.Vector3()),
    center: box.getCenter(new THREE.Vector3()),
  };
}

// Bake the first mesh (or the whole scene) including parent matrices so
// Sketchfab scale/yaw are not thrown away, then snap to +Y up / XYZ axes
// and the declared real-world millimetres.
export function normalizeObject(src, spec = {}) {
  const grp = new THREE.Group();
  let piece;
  if (spec.extract === 'firstMesh') {
    const mesh = firstMesh(src);
    if (!mesh) return null;
    mesh.updateWorldMatrix(true, false);
    piece = prepareClone(mesh);
    piece.matrix.copy(mesh.matrixWorld);
    piece.matrix.decompose(piece.position, piece.quaternion, piece.scale);
    piece.matrixAutoUpdate = true;
  } else {
    piece = prepareClone(src);
  }
  grp.add(piece);
  grp.updateWorldMatrix(true, true);

  const pts0 = samplePoints(grp);
  const { size: size0 } = bboxOf(grp);
  const dims = [size0.x, size0.y, size0.z].sort((a, b) => a - b);
  // A board is much thinner than the other two sides; a cell is much longer.
  const isBoard = dims[0] < dims[1] * 0.45;
  if (pts0.length >= 12) {
    alignAxisToY(grp, principalAxis(pts0, isBoard ? 'min' : 'max'));
  } else {
    const upSrc = isBoard ? 'min' : 'max';
    const axis = (upSrc === 'min')
      ? [size0.x, size0.y, size0.z].every((v, i, a) => a.indexOf(Math.min(...a)) !== i || v === Math.min(...a))
      : null;
    void axis;
    if (size0.x >= size0.y && size0.x >= size0.z && !isBoard) rotateAroundWorldOrigin(grp, new THREE.Vector3(0, 0, 1), Math.PI / 2);
    else if (size0.z >= size0.y && size0.z >= size0.x && !isBoard) rotateAroundWorldOrigin(grp, new THREE.Vector3(1, 0, 0), -Math.PI / 2);
    else if (isBoard && size0.x <= size0.y && size0.x <= size0.z) rotateAroundWorldOrigin(grp, new THREE.Vector3(0, 0, 1), Math.PI / 2);
    else if (isBoard && size0.z <= size0.y && size0.z <= size0.x) rotateAroundWorldOrigin(grp, new THREE.Vector3(1, 0, 0), -Math.PI / 2);
  }

  for (let i = 0; i < 3; i++) {
    const pts = samplePoints(grp);
    const yaw = isBoard ? hullYawAboutY(pts) : yawAboutY(pts);
    if (Math.abs(yaw) < 5e-4) break;
    rotateAroundWorldOrigin(grp, new THREE.Vector3(0, 1, 0), -yaw);
  }

  // Longest in-plane side → +X (front stays +Z).
  let { size } = bboxOf(grp);
  if (size.z > size.x * 1.08) rotateAroundWorldOrigin(grp, new THREE.Vector3(0, 1, 0), Math.PI / 2);

  let measured = bboxOf(grp);
  grp.position.sub(measured.center);
  grp.updateMatrixWorld(true);

  const target = spec.size_mm || [
    measured.size.x, measured.size.y, measured.size.z,
  ];
  measured = bboxOf(grp);
  const k = Math.min(
    target[0] / Math.max(measured.size.x, 1e-9),
    target[1] / Math.max(measured.size.y, 1e-9),
    target[2] / Math.max(measured.size.z, 1e-9),
  );
  grp.scale.multiplyScalar(k);
  grp.updateMatrixWorld(true);
  measured = bboxOf(grp);
  grp.position.sub(measured.center);
  grp.updateMatrixWorld(true);

  const final = bboxOf(grp);
  const manifest = {
    id: spec.id || null,
    title: spec.title || null,
    up: spec.up || '+Y',
    front: spec.front || '+Z',
    size_mm: [target[0], target[1], target[2]],
    measured_mm: [
      +final.size.x.toFixed(3),
      +final.size.y.toFixed(3),
      +final.size.z.toFixed(3),
    ],
    center: [
      +final.center.x.toFixed(4),
      +final.center.y.toFixed(4),
      +final.center.z.toFixed(4),
    ],
  };
  grp.userData.manifest = manifest;
  return { object: grp, manifest };
}

export function measureAligned(obj) {
  const { size, center } = bboxOf(obj);
  const pts = samplePoints(obj);
  const dims = [size.x, size.y, size.z].sort((a, b) => a - b);
  const isBoard = dims[0] < dims[1] * 0.45;
  const yaw = isBoard ? hullYawAboutY(pts) : yawAboutY(pts);
  return {
    size: [size.x, size.y, size.z],
    center: [center.x, center.y, center.z],
    yaw_deg: yaw * 180 / Math.PI,
  };
}

async function loadRaw(id) {
  if (_loaded.has(id)) return _loaded.get(id);
  const spec = LIBRARY[id];
  if (!spec) throw new Error('model_library: unknown id ' + id);
  const gltf = await new GLTFLoader().loadAsync(toUrl(spec.url));
  const norm = normalizeObject(gltf.scene, { ...spec, id });
  const rec = {
    spec,
    scene: gltf.scene,
    normalized: norm && norm.object,
    manifest: norm && norm.manifest,
  };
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
  const rec = _loaded.get(id);
  return !!(rec && rec.normalized);
}

export function libraryManifest(id) {
  const rec = _loaded.get(id);
  return (rec && rec.manifest) || null;
}

function instanceNormalized(id, extraMats) {
  const rec = _loaded.get(id);
  if (!rec || !rec.normalized) return null;
  const grp = new THREE.Group();
  const inner = rec.normalized.clone(true);
  inner.traverse((o) => {
    if (!o.isMesh) return;
    o.castShadow = o.receiveShadow = true;
    if (Array.isArray(o.material)) o.material = o.material.map((m) => m && m.clone());
    else if (o.material) o.material = o.material.clone();
  });
  grp.add(inner);
  collectMats(grp, extraMats);
  return grp;
}

export function instanceCell(extraMats, { r = 0.9, h = 6.5 } = {}) {
  const grp = instanceNormalized('li_ion_18650', extraMats);
  if (!grp) return null;
  const inner = grp.children[0];
  // Normalized cell is +Y up in millimetres. Assembly cells stand on +Z.
  inner.rotation.x += Math.PI / 2;
  inner.updateMatrixWorld(true);
  const cur = bboxOf(inner).size; // after +Y → +Z, Z is height in mm
  const kH = h / Math.max(cur.z, 1e-9);
  const kR = (2 * r) / Math.max(cur.x, cur.y, 1e-9);
  inner.scale.multiplyScalar(0.5 * (kH + kR));
  inner.updateMatrixWorld(true);
  const { center, box } = bboxOf(inner);
  inner.position.x -= center.x;
  inner.position.y -= center.y;
  inner.position.z -= box.min.z;
  grp.traverse((o) => {
    if (!o.isMesh || !o.material) return;
    const mats = Array.isArray(o.material) ? o.material : [o.material];
    mats.forEach((m) => {
      if (!m) return;
      if (m.envMapIntensity !== undefined) m.envMapIntensity = 0.55;
      if (m.color && m.map) m.color.multiplyScalar(0.92);
      m.userData = m.userData || {};
      m.userData.fromLibrary = 'li_ion_18650';
      const n = String((o.name || m.name || '')).toLowerCase();
      if (/cap|button|anode|cathode|terminal|vent|insulator|washer/.test(n)) {
        m.userData.cellCap = true;
      } else {
        m.userData.cellBody = true;
      }
    });
  });
  collectMats(grp, extraMats);
  return grp;
}

export function instanceBoard(extraMats, { size = [6.6, 5.2, 0.4] } = {}) {
  const grp = instanceNormalized('circuit_board', extraMats);
  if (!grp) return null;
  const inner = grp.children[0];
  // Normalized board: +Y = thickness. Assembly boards lie in XY, thin +Z.
  inner.rotation.x += Math.PI / 2;
  inner.updateMatrixWorld(true);
  const { size: cur } = bboxOf(inner);
  const [sx, sy, sz] = size;
  const k = Math.min(
    sx / Math.max(cur.x, 1e-9),
    sy / Math.max(cur.y, 1e-9),
    sz / Math.max(cur.z, 1e-9),
  );
  inner.scale.multiplyScalar(k);
  inner.updateMatrixWorld(true);
  const after = bboxOf(inner);
  inner.position.sub(after.center);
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


export function instanceBms(extraMats, opts = {}) {
  const grp = buildProceduralBms(extraMats, opts);
  collectMats(grp, extraMats);
  return grp;
}

export function categoryForCaption(caption) {
  const s = String(caption || '').toLowerCase();
  if (/protection board|battery management|\bbms\b|\bpcm\b/.test(s)) return 'bms';
  if (/lithium cells|cells in a rack|rows of lithium|\b18650\b/.test(s)) return 'cell';
  return null;
}

export function libraryCategory(id) {
  return (LIBRARY[id] && LIBRARY[id].category) || null;
}
