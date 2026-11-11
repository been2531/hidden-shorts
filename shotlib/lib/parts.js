// Reusable realistic parts for Hidden Systems assembly shots.
// Cell / cell_holder live in templates/assembly.js (every cyl named cellN
// and every tray beside those cells is upgraded there). This module adds
// the other common product parts so episodes stop shipping primitive boxes.
import * as THREE from 'three';
import * as K from '../core/kit.js';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';

const D = Math.PI / 180;

function lockMat(m) {
  m.transparent = false; m.opacity = 1; m.depthWrite = true; return m;
}

export function buildPcb(ps, boardMat, extraMats) {
  const g = ps.geo || {};
  const [sx, sy, sz] = g.size || [6.6, 5.2, 0.4];
  const grp = new THREE.Group();
  const fr4 = boardMat;
  // Force deep green FR4. Authored sage / mint (even luma < 0.28) lifts to
  // a washed board under the cream studio lights.
  const DEEP_FR4 = [0.012, 0.050, 0.022];
  fr4.color.copy(K.col(DEEP_FR4));
  fr4.roughness = 0.46;
  fr4.metalness = 0.05;
  if (fr4.envMapIntensity !== undefined) fr4.envMapIntensity = 0.22;
  if (fr4.emissive) { fr4.emissive.setRGB(0, 0, 0); fr4.emissiveIntensity = 0; }
  lockMat(fr4);
  const board = new THREE.Mesh(new THREE.BoxGeometry(sx, sy, sz), fr4);
  board.castShadow = board.receiveShadow = true;
  grp.add(board);
  const chipM = lockMat(new THREE.MeshStandardMaterial({ color: K.col([0.02, 0.02, 0.022]), roughness: 0.52, metalness: 0.04 }));
  const fetM = lockMat(new THREE.MeshStandardMaterial({ color: K.col([0.025, 0.025, 0.028]), roughness: 0.45, metalness: 0.10 }));
  const tabM = lockMat(new THREE.MeshStandardMaterial({ color: K.col([0.72, 0.73, 0.75]), roughness: 0.28, metalness: 0.82 }));
  const padM = lockMat(new THREE.MeshStandardMaterial({ color: K.col([0.78, 0.62, 0.22]), roughness: 0.32, metalness: 0.78 }));
  const copperM = lockMat(new THREE.MeshStandardMaterial({ color: K.col([0.72, 0.42, 0.14]), roughness: 0.38, metalness: 0.62 }));
  extraMats.push(chipM, fetM, tabM, padM, copperM);
  // Controller IC (large black QFP) plus two MOSFETs with metal tabs.
  const ctrl = new THREE.Mesh(new THREE.BoxGeometry(sx * 0.28, sy * 0.22, sz * 0.95), chipM);
  ctrl.position.set(sx * -0.16, sy * 0.08, sz * 0.72); grp.add(ctrl);
  const fetA = new THREE.Mesh(new THREE.BoxGeometry(sx * 0.16, sy * 0.12, sz * 0.7), fetM);
  fetA.position.set(sx * 0.26, sy * 0.18, sz * 0.62); grp.add(fetA);
  const tabA = new THREE.Mesh(new THREE.BoxGeometry(sx * 0.07, sy * 0.10, sz * 0.22), tabM);
  tabA.position.set(sx * 0.36, sy * 0.18, sz * 0.55); grp.add(tabA);
  const fetB = new THREE.Mesh(new THREE.BoxGeometry(sx * 0.16, sy * 0.12, sz * 0.7), fetM);
  fetB.position.set(sx * 0.26, sy * -0.10, sz * 0.62); grp.add(fetB);
  const tabB = new THREE.Mesh(new THREE.BoxGeometry(sx * 0.07, sy * 0.10, sz * 0.22), tabM);
  tabB.position.set(sx * 0.36, sy * -0.10, sz * 0.55); grp.add(tabB);
  const cap = new THREE.Mesh(new THREE.BoxGeometry(sx * 0.10, sy * 0.08, sz * 0.55), chipM);
  cap.position.set(sx * -0.02, sy * -0.28, sz * 0.55); grp.add(cap);
  // Copper traces + gold solder pads.
  for (const [w, h, x, y] of [
    [sx * 0.52, sy * 0.028, sx * 0.02, sy * 0.22],
    [sx * 0.028, sy * 0.42, sx * -0.08, sy * -0.02],
    [sx * 0.36, sy * 0.024, sx * 0.10, sy * -0.18],
    [sx * 0.024, sy * 0.28, sx * 0.18, sy * 0.04],
    [sx * 0.22, sy * 0.022, sx * -0.22, sy * -0.16],
    [sx * 0.30, sy * 0.020, sx * -0.18, sy * 0.30],
    [sx * 0.020, sy * 0.24, sx * 0.08, sy * -0.08],
  ]) {
    const tr = new THREE.Mesh(new THREE.BoxGeometry(w, h, sz * 0.14), copperM);
    tr.position.set(x, y, sz * 0.56); grp.add(tr);
  }
  for (const [x, y] of [[-0.38, -0.40], [0.38, -0.40], [-0.38, 0.40], [0.38, 0.40], [-0.18, -0.40], [0.18, 0.40]]) {
    const pad = new THREE.Mesh(new THREE.BoxGeometry(sx * 0.09, sy * 0.07, sz * 0.22), padM);
    pad.position.set(sx * x, sy * y, sz * 0.62); grp.add(pad);
  }
  // Balance-lead connector: white JST-style housing and a gold pin row.
  const connM = lockMat(new THREE.MeshStandardMaterial({ color: K.col([0.90, 0.90, 0.88]), roughness: 0.40, metalness: 0.06 }));
  extraMats.push(connM);
  const conn = new THREE.Mesh(new THREE.BoxGeometry(sx * 0.44, sy * 0.16, sz * 1.20), connM);
  conn.position.set(sx * -0.04, sy * 0.34, sz * 0.88); grp.add(conn);
  const slot = new THREE.Mesh(new THREE.BoxGeometry(sx * 0.36, sy * 0.08, sz * 0.45), chipM);
  slot.position.set(sx * -0.04, sy * 0.34, sz * 1.28); grp.add(slot);
  for (let i = 0; i < 6; i++) {
    const pin = new THREE.Mesh(new THREE.BoxGeometry(sx * 0.038, sy * 0.045, sz * 0.85), padM);
    pin.position.set(sx * (-0.18 + i * 0.056), sy * 0.34, sz * 1.22);
    grp.add(pin);
  }
  return grp;
}

export function buildLens(ps, glassMat, extraMats) {
  const g = ps.geo || {};
  const r = g.r ?? 1.1, h = g.h ?? 0.55;
  const grp = new THREE.Group();
  glassMat.color.copy(K.col(ps.color || [0.72, 0.86, 0.92]));
  glassMat.roughness = 0.08;
  glassMat.metalness = 0.05;
  glassMat.transparent = true;
  glassMat.opacity = 0.72;
  const glass = new THREE.Mesh(new THREE.CylinderGeometry(r, r * 0.98, h, 48), glassMat);
  glass.rotation.x = Math.PI / 2;
  glass.castShadow = true;
  grp.add(glass);
  const ringM = lockMat(new THREE.MeshStandardMaterial({ color: K.col([0.12, 0.12, 0.13]), roughness: 0.35, metalness: 0.55 }));
  extraMats.push(ringM);
  const ring = new THREE.Mesh(new THREE.TorusGeometry(r * 1.02, Math.max(0.05, h * 0.18), 10, 48), ringM);
  grp.add(ring);
  const coat = new THREE.Mesh(new THREE.CircleGeometry(r * 0.82, 40), glassMat);
  coat.position.z = h * 0.42;
  grp.add(coat);
  return grp;
}

export function buildUsbC(ps, shellMat, extraMats) {
  const g = ps.geo || {};
  const w = g.w ?? 1.15, h = g.h ?? 0.42, d = g.d ?? 0.85;
  const grp = new THREE.Group();
  shellMat.color.copy(K.col(ps.color || [0.62, 0.63, 0.65]));
  shellMat.metalness = Math.max(shellMat.metalness || 0, 0.72);
  shellMat.roughness = Math.min(shellMat.roughness || 0.4, 0.32);
  lockMat(shellMat);
  const shell = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), shellMat);
  shell.castShadow = true;
  grp.add(shell);
  const tongueM = lockMat(new THREE.MeshStandardMaterial({ color: K.col([0.08, 0.08, 0.09]), roughness: 0.55, metalness: 0.08 }));
  const pinM = lockMat(new THREE.MeshStandardMaterial({ color: K.col([0.82, 0.72, 0.28]), roughness: 0.3, metalness: 0.7 }));
  extraMats.push(tongueM, pinM);
  const tongue = new THREE.Mesh(new THREE.BoxGeometry(w * 0.72, h * 0.18, d * 0.7), tongueM);
  tongue.position.z = d * 0.05;
  grp.add(tongue);
  for (let i = 0; i < 8; i++) {
    const pin = new THREE.Mesh(new THREE.BoxGeometry(w * 0.055, h * 0.05, d * 0.22), pinM);
    pin.position.set(-w * 0.28 + i * (w * 0.08), h * 0.08, d * 0.22);
    grp.add(pin);
  }
  return grp;
}

export function buildLogoPlate(ps, plateMat, extraMats) {
  const g = ps.geo || {};
  const [sx, sy, sz] = g.size || [3.2, 1.1, 0.08];
  const grp = new THREE.Group();
  plateMat.color.copy(K.col(ps.color || [0.78, 0.78, 0.80]));
  plateMat.metalness = Math.max(plateMat.metalness || 0, 0.55);
  plateMat.roughness = Math.min(plateMat.roughness || 0.4, 0.35);
  lockMat(plateMat);
  const plate = new THREE.Mesh(new THREE.BoxGeometry(sx, sy, sz), plateMat);
  plate.castShadow = true;
  grp.add(plate);
  // Recessed blank cartouche — no brand lettering.
  const recessM = lockMat(new THREE.MeshStandardMaterial({ color: K.col([0.62, 0.63, 0.65]), roughness: 0.4, metalness: 0.5 }));
  extraMats.push(recessM);
  const recess = new THREE.Mesh(new THREE.BoxGeometry(sx * 0.62, sy * 0.42, sz * 0.45), recessM);
  recess.position.z = sz * 0.4;
  grp.add(recess);
  return grp;
}

export const PART_TYPES = ['pcb', 'lens', 'usbc', 'usb_c', 'logo_plate'];

export function buildNamedPart(ps, mat, extraMats) {
  const t = (ps.geo && ps.geo.type) || '';
  if (t === 'pcb') return buildPcb(ps, mat, extraMats);
  if (t === 'lens') return buildLens(ps, mat, extraMats);
  if (t === 'usbc' || t === 'usb_c') return buildUsbC(ps, mat, extraMats);
  if (t === 'logo_plate') return buildLogoPlate(ps, mat, extraMats);
  return null;
}


function housingPlasticMaps() {
  // Fine orange-peel, not the 64x64 tiled roughness noise that read as TV static.
  const cv = document.createElement('canvas');
  cv.width = cv.height = 256;
  const g = cv.getContext('2d');
  g.fillStyle = '#1a1c1e';
  g.fillRect(0, 0, 256, 256);
  const id = g.getImageData(0, 0, 256, 256);
  for (let y = 0; y < 256; y++) for (let x = 0; x < 256; x++) {
    const i = (y * 256 + x) * 4;
    const n = (Math.random() - 0.5) * 12;
    const edge = Math.min(x, y, 255 - x, 255 - y);
    const wear = edge < 18 ? (18 - edge) / 18 : 0;
    id.data[i] += n + wear * 28;
    id.data[i + 1] += n + wear * 26;
    id.data[i + 2] += n + wear * 24;
  }
  g.putImageData(id, 0, 0);
  g.strokeStyle = 'rgba(0,0,0,0.22)';
  g.lineWidth = 2;
  g.beginPath(); g.moveTo(0, 128); g.lineTo(256, 128); g.stroke();
  const color = new THREE.CanvasTexture(cv);
  color.wrapS = color.wrapT = THREE.RepeatWrapping;
  color.repeat.set(3, 7);
  color.colorSpace = THREE.SRGBColorSpace;
  const rc = document.createElement('canvas');
  rc.width = rc.height = 256;
  const rg = rc.getContext('2d');
  const rid = rg.createImageData(256, 256);
  for (let y = 0; y < 256; y++) for (let x = 0; x < 256; x++) {
    const i = (y * 256 + x) * 4;
    const edge = Math.min(x, y, 255 - x, 255 - y);
    const wear = edge < 18 ? (18 - edge) / 18 : 0;
    const n = 168 + Math.floor(Math.random() * 22) + Math.floor(wear * 40);
    rid.data[i] = rid.data[i + 1] = rid.data[i + 2] = n;
    rid.data[i + 3] = 255;
  }
  rg.putImageData(rid, 0, 0);
  const rough = new THREE.CanvasTexture(rc);
  rough.wrapS = rough.wrapT = THREE.RepeatWrapping;
  rough.repeat.set(3, 7);
  return { color, rough };
}

export function buildPackHousing(ps, mat, extraMats) {
  const g = ps.geo || {};
  const [sx, sy, sz] = g.size || [9.6, 9.0, 24.5];
  const grp = new THREE.Group();
  const maps = housingPlasticMaps();
  mat.map = maps.color;
  mat.roughnessMap = maps.rough;
  mat.roughness = 0.74;
  mat.metalness = 0.05;
  if (mat.envMapIntensity !== undefined) mat.envMapIntensity = 0.28;
  mat.needsUpdate = true;
  const bev = g.bevel !== undefined ? g.bevel : 0.95;
  const body = new THREE.Mesh(
    bev > 0
      ? new RoundedBoxGeometry(sx, sy, sz, 3, Math.min(bev, Math.min(sx, sy, sz) / 2 - 1e-3))
      : new THREE.BoxGeometry(sx, sy, sz),
    mat,
  );
  body.castShadow = body.receiveShadow = true;
  grp.add(body);
  const seamM = lockMat(new THREE.MeshStandardMaterial({ color: K.col([0.028, 0.03, 0.032]), roughness: 0.55, metalness: 0.08 }));
  const screwM = lockMat(new THREE.MeshStandardMaterial({ color: K.col([0.42, 0.43, 0.45]), roughness: 0.32, metalness: 0.74 }));
  const portM = lockMat(new THREE.MeshStandardMaterial({ color: K.col([0.10, 0.10, 0.11]), roughness: 0.42, metalness: 0.30 }));
  extraMats.push(seamM, screwM, portM);
  for (const z of [-sz * 0.20, sz * 0.18]) {
    const seam = new THREE.Mesh(new THREE.BoxGeometry(sx * 1.012, sy * 1.012, 0.065), seamM);
    seam.position.z = z;
    grp.add(seam);
  }
  const vseam = new THREE.Mesh(new THREE.BoxGeometry(0.065, sy * 1.012, sz * 0.78), seamM);
  grp.add(vseam);
  const screwR = 0.15, screwH = 0.11;
  const xs = [-sx * 0.36, sx * 0.36];
  const zs = [-sz * 0.36, -sz * 0.08, sz * 0.20, sz * 0.40];
  for (const ySign of [-1, 1]) {
    for (const x of xs) {
      for (const z of zs) {
        const head = new THREE.Mesh(new THREE.CylinderGeometry(screwR, screwR * 0.92, screwH, 12), screwM);
        head.rotation.x = Math.PI / 2;
        head.position.set(x, ySign * (sy / 2 + screwH * 0.32), z);
        grp.add(head);
        const hex = new THREE.Mesh(new THREE.CylinderGeometry(screwR * 0.42, screwR * 0.42, screwH * 0.45, 6), seamM);
        hex.rotation.x = Math.PI / 2;
        hex.position.set(x, ySign * (sy / 2 + screwH * 0.52), z);
        grp.add(hex);
      }
    }
  }
  const port = new THREE.Mesh(new THREE.CylinderGeometry(0.52, 0.52, 0.32, 24), portM);
  port.rotation.z = Math.PI / 2;
  port.position.set(sx / 2 + 0.04, -sy * 0.16, -sz * 0.30);
  grp.add(port);
  const barrel = new THREE.Mesh(new THREE.CylinderGeometry(0.26, 0.26, 0.20, 16), screwM);
  barrel.rotation.z = Math.PI / 2;
  barrel.position.set(sx / 2 + 0.16, -sy * 0.16, -sz * 0.30);
  grp.add(barrel);
  const ring = new THREE.Mesh(new THREE.TorusGeometry(0.52, 0.045, 8, 20), seamM);
  ring.rotation.y = Math.PI / 2;
  ring.position.set(sx / 2 + 0.02, -sy * 0.16, -sz * 0.30);
  grp.add(ring);
  return grp;
}

export function buildLatchLock(ps, mat, extraMats) {
  const g = ps.geo || {};
  const [sx, sy, sz] = g.size || [2.6, 1.2, 1.4];
  const grp = new THREE.Group();
  mat.roughness = Math.max(mat.roughness || 0.4, 0.42);
  mat.metalness = Math.min(mat.metalness || 0.2, 0.28);
  lockMat(mat);
  const bev = g.bevel !== undefined ? g.bevel : 0.18;
  const body = new THREE.Mesh(
    bev > 0
      ? new RoundedBoxGeometry(sx, sy, sz, 2, Math.min(bev, Math.min(sx, sy, sz) / 2 - 1e-3))
      : new THREE.BoxGeometry(sx, sy, sz),
    mat,
  );
  body.castShadow = true;
  grp.add(body);
  const steel = lockMat(new THREE.MeshStandardMaterial({ color: K.col([0.62, 0.63, 0.65]), roughness: 0.28, metalness: 0.82 }));
  const dark = lockMat(new THREE.MeshStandardMaterial({ color: K.col([0.04, 0.04, 0.045]), roughness: 0.45, metalness: 0.15 }));
  extraMats.push(steel, dark);
  const cyl = new THREE.Mesh(new THREE.CylinderGeometry(Math.min(sy, sz) * 0.28, Math.min(sy, sz) * 0.28, sy * 0.55, 20), steel);
  cyl.rotation.x = Math.PI / 2;
  cyl.position.set(0, -sy * 0.22, 0);
  grp.add(cyl);
  const key = new THREE.Mesh(new THREE.BoxGeometry(Math.min(sy, sz) * 0.10, sy * 0.12, Math.min(sy, sz) * 0.28), dark);
  key.position.set(0, -sy * 0.42, 0);
  grp.add(key);
  const slider = new THREE.Mesh(new THREE.BoxGeometry(sx * 0.55, sy * 0.22, sz * 0.35), steel);
  slider.position.set(0, sy * 0.28, sz * 0.22);
  grp.add(slider);
  return grp;
}

export function buildMountRail(ps, mat, extraMats) {
  const g = ps.geo || {};
  const [sx, sy, sz] = g.size || [3.4, 1.05, 18.5];
  const grp = new THREE.Group();
  mat.roughness = Math.max(mat.roughness || 0.45, 0.48);
  mat.metalness = Math.min(mat.metalness || 0.25, 0.30);
  lockMat(mat);
  const spine = new THREE.Mesh(new THREE.BoxGeometry(sx * 0.42, sy, sz), mat);
  spine.castShadow = spine.receiveShadow = true;
  grp.add(spine);
  const lipM = lockMat(mat.clone());
  extraMats.push(lipM);
  for (const xSign of [-1, 1]) {
    const lip = new THREE.Mesh(new THREE.BoxGeometry(sx * 0.34, sy * 0.38, sz), lipM);
    lip.position.set(xSign * sx * 0.33, sy * 0.28, 0);
    grp.add(lip);
  }
  const steel = lockMat(new THREE.MeshStandardMaterial({ color: K.col([0.50, 0.51, 0.53]), roughness: 0.34, metalness: 0.70 }));
  extraMats.push(steel);
  for (const z of [-sz * 0.38, 0, sz * 0.38]) {
    const bolt = new THREE.Mesh(new THREE.CylinderGeometry(0.14, 0.14, sy * 0.55, 10), steel);
    bolt.rotation.x = Math.PI / 2;
    bolt.position.set(0, -sy * 0.15, z);
    grp.add(bolt);
  }
  return grp;
}
