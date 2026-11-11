// Procedural li-ion protection board (BMS/PCM strip).
// Scene units: 1 = 10 mm. Board lies in XY, thin +Z (same convention as
// instanceBoard) so applyPcbPresent can face +Z at the camera.
import * as THREE from 'three';

function std(color, { rough = 0.45, metal = 0.05, env = 0.35 } = {}) {
  const m = new THREE.MeshStandardMaterial({
    color: new THREE.Color().setRGB(color[0], color[1], color[2], THREE.SRGBColorSpace),
    roughness: rough,
    metalness: metal,
  });
  if (m.envMapIntensity !== undefined) m.envMapIntensity = env;
  m.transparent = false;
  m.opacity = 1;
  m.depthWrite = true;
  return m;
}

function addBox(grp, mat, w, h, d, x, y, z) {
  const mesh = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat);
  mesh.position.set(x, y, z);
  mesh.castShadow = mesh.receiveShadow = true;
  grp.add(mesh);
  return mesh;
}

// Sit a part on the board top (z = +sz/2). h is the part's thickness in Z.
function sitZ(sz, h) {
  return sz / 2 + h / 2;
}

export function buildProceduralBms(extraMats, { size = [9.2, 2.8, 0.16] } = {}) {
  const [sx, sy, sz] = size;
  const grp = new THREE.Group();
  const fr4 = std([0.045, 0.26, 0.11], { rough: 0.55, metal: 0.03, env: 0.22 });
  const mask = std([0.035, 0.20, 0.085], { rough: 0.48, metal: 0.04, env: 0.2 });
  const copper = std([0.72, 0.42, 0.14], { rough: 0.36, metal: 0.72, env: 0.55 });
  const solder = std([0.72, 0.73, 0.74], { rough: 0.32, metal: 0.88, env: 0.6 });
  const fetBody = std([0.04, 0.04, 0.045], { rough: 0.48, metal: 0.08, env: 0.2 });
  const tab = std([0.70, 0.71, 0.73], { rough: 0.28, metal: 0.86, env: 0.55 });
  const ic = std([0.03, 0.03, 0.032], { rough: 0.5, metal: 0.04, env: 0.18 });
  const resin = std([0.12, 0.09, 0.05], { rough: 0.55, metal: 0.04, env: 0.15 });
  const header = std([0.08, 0.08, 0.085], { rough: 0.5, metal: 0.04, env: 0.2 });
  const pin = std([0.82, 0.70, 0.28], { rough: 0.3, metal: 0.85, env: 0.5 });
  extraMats.push(fr4, mask, copper, solder, fetBody, tab, ic, resin, header, pin);

  const board = new THREE.Mesh(new THREE.BoxGeometry(sx, sy, sz), fr4);
  board.castShadow = board.receiveShadow = true;
  grp.add(board);

  // Soldermask inset so the copper pours read at the edges.
  addBox(grp, mask, sx * 0.92, sy * 0.82, 0.012, 0.15, 0.02, sitZ(sz, 0.012));

  // B- / P- / C- copper pads on the left short edge, stacked along Y.
  const padW = 0.95, padH = 0.52, padD = 0.035;
  const padX = -sx / 2 + padW * 0.58;
  const padYs = [-0.85, 0.0, 0.85];
  for (const py of padYs) {
    addBox(grp, copper, padW, padH, padD, padX, py, sitZ(sz, padD));
    // Flattened solder blob sitting on the pad (hemisphere, not a floating sphere).
    const blob = new THREE.Mesh(new THREE.SphereGeometry(0.18, 24, 16, 0, Math.PI * 2, 0, Math.PI / 2), solder);
    blob.scale.set(1.35, 1.25, 0.78);
    blob.position.set(padX, py, sitZ(sz, padD) + padD * 0.45);
    blob.castShadow = true;
    grp.add(blob);
    const fillet = new THREE.Mesh(new THREE.TorusGeometry(0.155, 0.032, 10, 20), solder);
    fillet.scale.set(1.15, 1.05, 0.62);
    fillet.position.set(padX, py, sitZ(sz, padD) + padD * 0.28);
    fillet.castShadow = true;
    grp.add(fillet);
  }

  // Shunt resistors (2512) next to the power pads.
  for (let i = 0; i < 4; i++) {
    addBox(grp, resin, 0.32, 0.16, 0.08, padX + 0.85, -0.55 + i * 0.36, sitZ(sz, 0.08));
  }

  // Row of TO-252 / DPAK MOSFETs along the +Y (image-bottom after present) edge.
  const nFet = 8;
  const fetY = sy / 2 - 0.42;
  const fetW = 0.62, fetH = 0.55, fetD = 0.22;
  const fet0 = -sx * 0.18;
  const fetPitch = 0.78;
  for (let i = 0; i < nFet; i++) {
    const jitter = (((i * 17 + 11) % 10) - 4.5) * 0.014;
    const fx = fet0 + i * fetPitch + jitter;
    addBox(grp, fetBody, fetW, fetH, fetD, fx, fetY, sitZ(sz, fetD));
    addBox(grp, tab, 0.42, 0.26, 0.05, fx, fetY + 0.36, sitZ(sz, 0.05));
    // three short leads toward the board center
    for (const dx of [-0.16, 0, 0.16]) {
      addBox(grp, tab, 0.08, 0.22, 0.03, fx + dx, fetY - 0.32, sitZ(sz, 0.03));
    }
  }

  // Balance / protection IC (SOP-20 style).
  addBox(grp, ic, 1.35, 0.72, 0.18, 0.35, -0.35, sitZ(sz, 0.18));
  for (let i = 0; i < 10; i++) {
    const lx = 0.35 - 0.60 + i * 0.13;
    addBox(grp, tab, 0.06, 0.16, 0.025, lx, -0.35 + 0.48, sitZ(sz, 0.025));
    addBox(grp, tab, 0.06, 0.16, 0.025, lx, -0.35 - 0.48, sitZ(sz, 0.025));
  }

  // Small passives.
  for (const [x, y, w, h] of [
    [1.7, -0.95, 0.22, 0.12],
    [2.05, -0.95, 0.22, 0.12],
    [1.7, 0.15, 0.18, 0.10],
    [-0.9, -0.95, 0.20, 0.12],
    [-0.55, -0.95, 0.20, 0.12],
    [0.9, 0.25, 0.16, 0.10],
    [2.4, -0.15, 0.28, 0.16],
    [-1.35, 0.15, 0.18, 0.10],
  ]) {
    addBox(grp, resin, w, h, 0.07, x, y, sitZ(sz, 0.07));
  }

  // Copper traces sitting on the mask (not floating).
  const traceD = 0.02;
  const tz = sitZ(sz, traceD);
  addBox(grp, copper, 3.6, 0.07, traceD, 0.2, 0.55, tz);
  addBox(grp, copper, 0.07, 1.15, traceD, 1.15, -0.15, tz);
  addBox(grp, copper, 2.2, 0.06, traceD, -0.4, -0.85, tz);
  addBox(grp, copper, 0.06, 0.9, traceD, -1.6, 0.05, tz);
  addBox(grp, copper, 1.6, 0.06, traceD, 2.1, 0.35, tz);

  // JST-XH style balance header on the right, with colored wires leaving the pins.
  const hx = sx / 2 - 1.05;
  const hy = -0.15;
  const nPin = 7;
  const pitch = 0.22;
  addBox(grp, header, nPin * pitch + 0.16, 0.48, 0.32, hx, hy, sitZ(sz, 0.32));
  const wireCols = [
    [0.08, 0.08, 0.08],
    [0.75, 0.12, 0.10],
    [0.85, 0.72, 0.12],
    [0.18, 0.62, 0.18],
    [0.15, 0.32, 0.72],
    [0.85, 0.85, 0.82],
    [0.85, 0.42, 0.08],
  ];
  for (let i = 0; i < nPin; i++) {
    const px = hx - ((nPin - 1) * pitch) / 2 + i * pitch;
    addBox(grp, pin, 0.06, 0.06, 0.20, px, hy, sitZ(sz, 0.32) + 0.10);
    const wmat = std(wireCols[i], { rough: 0.55, metal: 0.08, env: 0.25 });
    extraMats.push(wmat);
    const curve = new THREE.QuadraticBezierCurve3(
      new THREE.Vector3(px, hy, sitZ(sz, 0.32) + 0.22),
      new THREE.Vector3(px + 0.15, hy + 0.05, sitZ(sz, 0.32) + 0.85),
      new THREE.Vector3(px + 0.85, hy + 0.35 + i * 0.06, sitZ(sz, 0.32) + 0.55),
    );
    const tube = new THREE.Mesh(new THREE.TubeGeometry(curve, 10, 0.035, 6, false), wmat);
    tube.castShadow = true;
    grp.add(tube);
  }

  grp.userData.category = 'bms';
  grp.userData.fromLibrary = 'procedural_bms';
  return grp;
}

export const BMS_CATEGORY = 'bms';
