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
  // Half-open shot time: the last frame stays just inside this beat so
  // i/(frames-1)==1 does not land on the next beat's u0 (and swap isolate).
  let t = J.frames > 1 ? i / J.frames : 0;
  const w = J.params.window; let u = w ? w[0] + (w[1] - w[0]) * t : t;
  const mb = J.params.motion_blur, wins = J.params.motion_blur_windows || [];
  const blur = mb && wins.some(([a, b]) => u >= a && u <= b);
  if (blur && J.frames > 2) {
    const n = Math.max(2, mb.samples || 3), span = w ? (w[1] - w[0]) : 1;
    const du = (mb.shutter ?? 0.33) * span / Math.max(1, J.frames - 1);
    const acc = new Float32Array(S.W * S.H * 4);
    const ctx = S.renderer.domElement.getContext('2d') || null;
    for (let k = 0; k < n; k++) {
      const uk = u + du * (k / (n - 1));
      T.update(uk, i / J.fps);
      S.render();
      const gl = S.renderer.getContext();
      const buf = new Uint8Array(S.W * S.H * 4);
      gl.readPixels(0, 0, S.W, S.H, gl.RGBA, gl.UNSIGNED_BYTE, buf);
      for (let p = 0; p < acc.length; p++) acc[p] += buf[p];
    }
    const out = new Uint8Array(acc.length);
    for (let p = 0; p < acc.length; p++) out[p] = acc[p] / n;
    const gl = S.renderer.getContext();
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    // draw averaged pixels back via 2d overlay canvas
    const cv = document.createElement('canvas'); cv.width = S.W; cv.height = S.H;
    const c2 = cv.getContext('2d'); const img = c2.createImageData(S.W, S.H);
    // readPixels is origin-bottom; flip Y
    for (let y = 0; y < S.H; y++) {
      const src = (S.H - 1 - y) * S.W * 4, dst = y * S.W * 4;
      img.data.set(out.subarray(src, src + S.W * 4), dst);
    }
    c2.putImageData(img, 0, 0);
    return cv.toDataURL('image/jpeg', J.quality || 0.9);
  }
  T.update(u, i / J.fps);
  S.render();
  return S.renderer.domElement.toDataURL('image/jpeg', J.quality || 0.9);
};
window.exportAssemblyGLTF = async () => {
  if (T && typeof T.exportHookGLTF === 'function') return T.exportHookGLTF();
  return null;
};
window.amp_ready = true;

