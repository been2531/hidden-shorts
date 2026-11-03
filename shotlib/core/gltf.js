// glTF props (CC0/QAL assets fetched with tools/fetch_asset.py into /project/assets/3d). Z-up scenes: glTF is Y-up -> rotate +90 deg about X.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
export async function loadProp(url, { size = null, yUp = true } = {}) {
  const g = await new GLTFLoader().loadAsync(url.startsWith('/') ? url : '/project/' + url);
  const root = new THREE.Group(), s = g.scene; if (yUp) s.rotation.x = Math.PI / 2; root.add(s);
  s.traverse(o => { if (o.isMesh) { o.castShadow = o.receiveShadow = true; } });
  const b = new THREE.Box3().setFromObject(root), c = b.getCenter(new THREE.Vector3()), d = b.getSize(new THREE.Vector3());
  s.position.sub(new THREE.Vector3(c.x, c.y, b.min.z));                      // centre on XY, sit on z=0
  if (size) root.scale.setScalar(size / Math.max(d.x, d.y, d.z));
  return root;
}
