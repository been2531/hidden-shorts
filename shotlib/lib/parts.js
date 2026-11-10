// Reusable realistic parts for Hidden Systems assembly shots.
// Cell / cell_holder live in templates/assembly.js (every cyl named cellN
// and every tray beside those cells is upgraded there). This module adds
// the other common product parts so episodes stop shipping primitive boxes.
import * as THREE from 'three';
import * as K from '../core/kit.js';

const D = Math.PI / 180;

function lockMat(m) {
  m.transparent = false; m.opacity = 1; m.depthWrite = true; return m;
}

export function buildPcb(ps, boardMat, extraMats) {
  const g = ps.geo || {};
  const [sx, sy, sz] = g.size || [6.6, 5.2, 0.4];
  const grp = new THREE.Group();
  const fr4 = boardMat;
  fr4.color.copy(K.col(ps.color || [0.06, 0.22, 0.10]));
  fr4.roughness = Math.max(fr4.roughness || 0.4, 0.48);
  lockMat(fr4);
  const board = new THREE.Mesh(new THREE.BoxGeometry(sx, sy, sz), fr4);
  board.castShadow = board.receiveShadow = true;
  grp.add(board);
  const chipM = lockMat(new THREE.MeshStandardMaterial({ color: K.col([0.08, 0.08, 0.09]), roughness: 0.5, metalness: 0.05 }));
  const padM = lockMat(new THREE.MeshStandardMaterial({ color: K.col([0.78, 0.79, 0.81]), roughness: 0.28, metalness: 0.88 }));
  const traceM = lockMat(new THREE.MeshStandardMaterial({ color: K.col([0.48, 0.36, 0.14]), roughness: 0.4, metalness: 0.45 }));
  extraMats.push(chipM, padM, traceM);
  const chips = [
    [sx * -0.22, sy * 0.12, sz * 0.7, sx * 0.24, sy * 0.20, sz * 0.8],
    [sx * 0.24, sy * -0.16, sz * 0.65, sx * 0.16, sy * 0.14, sz * 0.65],
    [sx * 0.28, sy * 0.28, sz * 0.55, sx * 0.11, sy * 0.12, sz * 0.5],
    [sx * -0.02, sy * -0.28, sz * 0.5, sx * 0.13, sy * 0.10, sz * 0.45],
  ];
  for (const [x, y, z, w, h, d] of chips) {
    const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), chipM);
    m.position.set(x, y, z); grp.add(m);
  }
  const trace = new THREE.Mesh(new THREE.BoxGeometry(sx * 0.42, sy * 0.018, sz * 0.12), traceM);
  trace.position.set(sx * 0.04, sy * 0.18, sz * 0.55); grp.add(trace);
  const trace2 = new THREE.Mesh(new THREE.BoxGeometry(sx * 0.018, sy * 0.38, sz * 0.12), traceM);
  trace2.position.set(sx * -0.06, 0, sz * 0.55); grp.add(trace2);
  for (const [x, y] of [[-0.36, -0.38], [0.36, -0.38], [-0.36, 0.38], [0.36, 0.38]]) {
    const pad = new THREE.Mesh(new THREE.BoxGeometry(sx * 0.08, sy * 0.06, sz * 0.2), padM);
    pad.position.set(sx * x, sy * y, sz * 0.6); grp.add(pad);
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
