// Renderer + scene + camera + optional bloom. Presets keep the look consistent across templates.
import * as THREE from 'three';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';

// Blender camera: sensor 36 mm on the larger (vertical, portrait) side -> vertical FOV
export const lensToFov = (mm) => 2 * Math.atan(18 / mm) * 180 / Math.PI;

export function makeStage(W, H, o = {}) {
  const renderer = new THREE.WebGLRenderer({ antialias: o.msaa !== false, preserveDrawingBuffer: true, powerPreference: 'high-performance', logarithmicDepthBuffer: !!o.logdepth });   // logdepth: thin layered parts (SwiftShader depth precision)
  renderer.setPixelRatio(1); renderer.setSize(W, H);
  renderer.toneMapping = o.tonemap === 'agx' ? THREE.AgXToneMapping : THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = o.exposure ?? 0.9;
  renderer.shadowMap.enabled = o.shadows !== false; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  document.body.appendChild(renderer.domElement);
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(lensToFov(o.lens ?? 30), W / H, 0.05, 2000);
  let composer = null;
  const bloom = o.bloom ?? { strength: 0.35, radius: 0.4, threshold: 0.9, scale: 0.5 };
  if (bloom) {
    composer = new EffectComposer(renderer);
    composer.addPass(new RenderPass(scene, camera));
    // bloom at reduced resolution (scale) - glow is soft anyway, saves most of the cost
    const bp = new UnrealBloomPass(new THREE.Vector2(W * (bloom.scale ?? 0.5), H * (bloom.scale ?? 0.5)), bloom.strength, bloom.radius, bloom.threshold);
    composer.addPass(bp); composer.addPass(new OutputPass());
  }
  const S = { THREE, renderer, scene, camera, composer, W, H,
    setLens(mm) { camera.fov = lensToFov(mm); camera.updateProjectionMatrix(); },
    render() { composer ? composer.render() : renderer.render(scene, camera); } };
  return S;
}
