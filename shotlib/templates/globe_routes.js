// TEMPLATE globe_routes — stylized self-lit Earth, glowing routes grow across it (cables, shipping lanes, flights, pipelines),
// globe turns while the camera pushes in. Routes are stylized waypoint lists (lat, lon), not survey data.
// params: texture, coast_texture?, routes[[ [lat,lon],... ]], route{color,radius,start,stagger,grow}, spin_deg[a,b], camera{keys}, lens, bg, emission
import * as THREE from 'three';
import * as K from '../core/kit.js';
const xyz = (lat, lon, r = 1) => { const a = lat * Math.PI / 180, o = lon * Math.PI / 180; return new THREE.Vector3(r * Math.cos(a) * Math.cos(o), r * Math.cos(a) * Math.sin(o), r * Math.sin(a)); };
async function img(url) { const i = new Image(); i.src = '/project/' + url; await i.decode(); return i; }
export async function build(S, p) {
  S.scene.background = K.col(p.bg ?? [0.01, 0.04, 0.13]);
  const root = new THREE.Group(); S.scene.add(root);
  const base = await img(p.texture ?? 'assets/textures/earth_stylized_bright_2048.png');
  const cv = document.createElement('canvas'); cv.width = base.width; cv.height = base.height; const g = cv.getContext('2d'); g.drawImage(base, 0, 0);
  const em = document.createElement('canvas'); em.width = base.width; em.height = base.height; const e = em.getContext('2d'); e.drawImage(base, 0, 0);
  if (p.coast_texture !== null) { e.globalCompositeOperation = 'lighter'; e.drawImage(await img(p.coast_texture ?? 'assets/textures/earth_coast_emission_bright_2048.png'), 0, 0); }
  const map = new THREE.CanvasTexture(cv); map.colorSpace = THREE.SRGBColorSpace; const emap = new THREE.CanvasTexture(em); emap.colorSpace = THREE.SRGBColorSpace;
  const sg = new THREE.SphereGeometry(1, 128, 64); sg.rotateX(Math.PI / 2);   // poles on Z; default UVs == equirect(lon,lat) of xyz()
  const earth = new THREE.Mesh(sg, new THREE.MeshStandardMaterial({ map, emissive: 0xffffff, emissiveMap: emap, emissiveIntensity: p.emission ?? 0.55, roughness: 0.6 }));
  root.add(earth);
  const atm = new THREE.Mesh(new THREE.SphereGeometry(1.035, 96, 48), new THREE.ShaderMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    uniforms: { c: { value: K.col([0.15, 0.55, 1.0]) }, k: { value: p.atmosphere ?? 1.4 } },
    vertexShader: 'varying vec3 n; varying vec3 v; void main(){ vec4 mv = modelViewMatrix*vec4(position,1.); n = normalize(normalMatrix*normal); v = normalize(-mv.xyz); gl_Position = projectionMatrix*mv; }',
    fragmentShader: 'uniform vec3 c; uniform float k; varying vec3 n; varying vec3 v; void main(){ float f = pow(1.0-max(dot(n,v),0.0),4.0); gl_FragColor = vec4(c*k*f, f); }' }));
  root.add(atm);
  const R = { color: [0.0, 0.95, 1.0], radius: 0.008, start: 1 / 59, stagger: 3 / 59, grow: 22 / 59, ...(p.route || {}) };
  const rm = K.glow(R.color, 1.6), dm = K.glow([0.8, 0.95, 1.0], 3);
  const tubes = (p.routes || []).map((wp, i) => {
    const pts = []; for (let k = 0; k < wp.length - 1; k++) { const a = xyz(...wp[k]), b = xyz(...wp[k + 1]); for (let j = 0; j < 16; j++) pts.push(a.clone().lerp(b, j / 16).normalize().multiplyScalar(1.004).toArray()); }
    pts.push(xyz(...wp[wp.length - 1], 1.004).toArray());
    const t = K.tube(root, pts, R.radius, rm, { seg: pts.length * 2, radial: 6 }); t.castShadow = false;
    for (const ll of [wp[0], wp[wp.length - 1]]) { const d = new THREE.Mesh(new THREE.SphereGeometry(0.012, 12, 8), dm); d.position.copy(xyz(...ll, 1.005)); root.add(d); }
    return [t, R.start + i * R.stagger];
  });
  K.sun(S, [Math.cos(0.6), -0.6, 0.55], p.sun ?? 2.2, [1, 0.95, 0.9], { shadow: 0 });
  S.scene.add(new THREE.AmbientLight(0xffffff, 0.15));
  const spin = p.spin_deg ?? [-70, -25];
  const cam = p.camera ?? { keys: [[0, [0, -5.2, 1.9], [0, 0, 0.12]], [1, [0, -3.0, 1.0], [0, 0, 0.12]]], ease: 'sine' };
  S.setLens(p.lens ?? 40);
  return { update(u) { root.rotation.z = K.at([[0, spin[0]], [1, spin[1]]], u, 'sine') * Math.PI / 180; for (const [t, s] of tubes) t.grow((u - s) / R.grow); K.moveCamera(S, cam, u); } };
}
