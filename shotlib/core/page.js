// Browser side: window.setup(job) builds a template; window.frame(i) renders frame i and returns a JPEG data URL.
import * as THREE from 'three';
import { makeStage } from './stage.js';
THREE.Object3D.DEFAULT_UP.set(0, 0, 1);            // Blender-style Z-up so shot coordinates port 1:1
let S = null, T = null, J = null;
window.setup = async (job) => {
  J = job;
  const mod = await import(`/templates/${job.template}.js?v=${job.version || 0}`);
  S = makeStage(job.width, job.height, job.params.stage || {});
  T = await mod.build(S, job.params, job);
  return { frames: job.frames };
};
window.frame = (i) => {
  let u = J.frames > 1 ? i / (J.frames - 1) : 0;         // normalized shot time 0..1
  const w = J.params.window; if (w) u = w[0] + (w[1] - w[0]) * u;   // show only part of a template's timeline
  T.update(u, i / J.fps);
  S.render();
  return S.renderer.domElement.toDataURL('image/jpeg', J.quality || 0.9);
};
window.amp_ready = true;
