// TEMPLATE import_preview — contact stills of a downloaded third-party mesh.
// params.files: [{path, format, color?}], y_up, size, explode, bg, floor, views?
// Four discrete cameras (front, side, 3/4, top). STL/OBJ get studio materials.
import * as THREE from 'three';
import * as K from '../core/kit.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { STLLoader } from 'three/addons/loaders/STLLoader.js';
import { OBJLoader } from 'three/addons/loaders/OBJLoader.js';

function toUrl(p) { return p.startsWith('/') ? p : '/project/' + p; }

function hueColor(i, n) {
  const h = ((i * 0.61803398875) % 1);
  return new THREE.Color().setHSL(h, 0.55, 0.52);
}

async function loadOne(file, index, total) {
  const url = toUrl(file.path);
  const fmt = (file.format || file.path.split('.').pop() || '').toLowerCase();
  if (fmt === 'glb' || fmt === 'gltf') {
    const g = await new GLTFLoader().loadAsync(url);
    return g.scene;
  }
  if (fmt === 'stl') {
    const geom = await new STLLoader().loadAsync(url);
    geom.computeVertexNormals();
    const mat = new THREE.MeshStandardMaterial({
      color: file.color ? new THREE.Color(file.color) : hueColor(index, total),
      roughness: 0.45, metalness: 0.08,
    });
    const mesh = new THREE.Mesh(geom, mat);
    mesh.castShadow = mesh.receiveShadow = true;
    return mesh;
  }
  if (fmt === 'obj') {
    const obj = await new OBJLoader().loadAsync(url);
    obj.traverse(o => {
      if (o.isMesh) {
        if (!o.material || (o.material.isMeshPhongMaterial && !o.material.map)) {
          o.material = new THREE.MeshStandardMaterial({
            color: file.color ? new THREE.Color(file.color) : hueColor(index, total),
            roughness: 0.5, metalness: 0.05,
          });
        }
        o.castShadow = o.receiveShadow = true;
      }
    });
    return obj;
  }
  throw new Error('unsupported format: ' + fmt + ' (' + file.path + ')');
}

export async function build(S, p) {
  S.scene.background = K.col(p.bg ?? [0.22, 0.22, 0.24]);
  K.studioEnv(S, p.env ?? 0.35);
  const files = p.files || (p.model ? [{ path: p.model, format: p.format }] : []);
  if (!files.length) throw new Error('import_preview: no files');
  const root = new THREE.Group();
  const parts = [];
  for (let i = 0; i < files.length; i++) {
    const obj = await loadOne(files[i], i, files.length);
    const wrap = new THREE.Group();
    wrap.add(obj);
    wrap.userData.partName = files[i].name || files[i].path.split('/').pop();
    root.add(wrap);
    parts.push(wrap);
  }
  const yUp = p.y_up !== false && files.every(f => {
    const fmt = (f.format || f.path.split('.').pop() || '').toLowerCase();
    return fmt === 'glb' || fmt === 'gltf' || fmt === 'obj';
  });
  // STL is usually Z-up already in print files; glTF/OBJ are Y-up.
  if (p.y_up === true || (p.y_up == null && yUp)) root.rotation.x = Math.PI / 2;

  const tmp = new THREE.Box3(), size = new THREE.Vector3(), center = new THREE.Vector3();
  function measure() { tmp.setFromObject(root); tmp.getCenter(center); tmp.getSize(size); }
  measure();
  // optional explode along the longest horizontal axis, from each part's own center
  const explode = p.explode ?? 0;
  if (explode > 0 && parts.length > 1) {
    const partBoxes = parts.map(pr => new THREE.Box3().setFromObject(pr));
    const axis = size.x >= size.y ? 'x' : 'y';
    const span = axis === 'x' ? size.x : size.y;
    const mid = axis === 'x' ? center.x : center.y;
    parts.forEach((pr, i) => {
      const c = partBoxes[i].getCenter(new THREE.Vector3());
      const v = (axis === 'x' ? c.x : c.y) - mid;
      const dir = Math.abs(v) < 1e-6 ? (i - (parts.length - 1) / 2) : Math.sign(v);
      const offset = (Math.abs(v) + span * 0.15) * explode * (dir === 0 ? 1 : dir);
      if (axis === 'x') pr.position.x += offset; else pr.position.y += offset;
    });
    measure();
  }
  // scale FIRST around the model origin, then sit the scaled bbox on z=0.
  // (scaling after a pre-scale sit leaves the base at min_z*(scale-1), i.e. under the floor.)
  const target = p.size ?? 1;
  const longest = Math.max(size.x, size.y, size.z) || 1;
  root.scale.setScalar(target / longest);
  root.updateMatrixWorld(true);
  measure();
  root.position.sub(new THREE.Vector3(center.x, center.y, tmp.min.z));
  S.scene.add(root);

  if (p.floor !== false) {
    const f = new THREE.Mesh(
      new THREE.CircleGeometry(8, 64),
      K.toon(p.floor ?? [0.28, 0.28, 0.27], { rough: 0.95 }),
    );
    f.receiveShadow = true;
    S.scene.add(f);
  }
  K.sun(S, [0.45, -0.55, 0.75], p.sun ?? 1.15, [1, 0.97, 0.92], { extent: 3, shadow: 1024 });
  S.setLens(p.lens ?? 35);
  const r = (p.dist ?? 1.65);
  const h = p.height ?? 0.5;
  const views = p.views || [
    { pos: [0, -r, h], look: [0, 0, target * 0.35] },
    { pos: [r, 0, h], look: [0, 0, target * 0.35] },
    { pos: [r * 0.72, -r * 0.72, h * 1.15], look: [0, 0, target * 0.35] },
    { pos: [0.02, -0.02, r * 1.15], look: [0, 0, 0] },
  ];
  return {
    update(u) {
      const i = Math.min(views.length - 1, Math.round(u * (views.length - 1)));
      const v = views[i];
      S.camera.position.set(...v.pos);
      S.camera.lookAt(...v.look);
    },
  };
}
