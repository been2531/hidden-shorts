#!/usr/bin/env node
// Render one or more shot jobs with ONE headless Chrome (software GL / SwiftShader, no GPU needed).
// Usage: node runner.mjs jobs.json            jobs.json = [{template, params, width, height, fps, seconds, out, quality?}]
// Writes <out>/0001.jpg... and <out>/shot.json {timing}; prints one JSON line per job + a summary line.
import puppeteer from 'puppeteer-core'; import fs from 'fs'; import http from 'http'; import path from 'path'; import { fileURLToPath } from 'url';
const ROOT = path.dirname(fileURLToPath(import.meta.url));
const jobs = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const MIME = { '.js': 'text/javascript', '.mjs': 'text/javascript', '.html': 'text/html', '.png': 'image/png', '.jpg': 'image/jpeg', '.json': 'application/json', '.glb': 'model/gltf-binary', '.gltf': 'model/gltf+json', '.bin': 'application/octet-stream', '.stl': 'model/stl', '.obj': 'text/plain', '.mtl': 'text/plain' };
const PROJECT = path.resolve(ROOT, '..');
const srv = http.createServer((q, s) => {
  let u = decodeURIComponent(q.url.split('?')[0]); if (u === '/favicon.ico') { s.statusCode = 204; return s.end(); }
  const f = u.startsWith('/project/') ? path.join(PROJECT, u.slice(9)) : path.join(ROOT, u);   // /project/assets/... for textures + glTF
  s.setHeader('Content-Type', MIME[path.extname(f)] || 'application/octet-stream');
  fs.createReadStream(f).on('error', () => { s.statusCode = 404; s.end(); }).pipe(s);
}).listen(0);
const port = srv.address().port;
const browser = await puppeteer.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', headless: true, protocolTimeout: 900000,   // nice-19 Chrome can stall for minutes when the box is busy
  args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--disable-background-timer-throttling', `--renderer-process-limit=1`] });
const t00 = Date.now(); let total = 0;
for (const job of jobs) {
  const pg = await browser.newPage(); const errs = [];
  pg.on('pageerror', e => errs.push(e.message)); pg.on('console', m => { if (m.type() === 'error') errs.push(m.text()); });
  await pg.setViewport({ width: job.width, height: job.height });
  await pg.goto(`http://127.0.0.1:${port}/stage.html`, { timeout: 300000 }); await pg.waitForFunction('window.amp_ready', { timeout: 300000 });
  job.frames = Math.max(2, Math.round(job.seconds * job.fps));
  const t0 = Date.now();
  try { await pg.evaluate(j => window.setup(j), job); }
  catch (e) { console.log(JSON.stringify({ out: job.out, ok: false, error: String(e), errs })); process.exitCode = 3; await pg.close().catch(() => {}); continue; }
  const tb = Date.now(); fs.mkdirSync(job.out, { recursive: true });
  const hookish = /hook/i.test(String((job.params && job.params.shot_label) || job.out || ''));
  if (hookish) {
    try {
      const b64 = await pg.evaluate(() => window.exportAssemblyGLTF && window.exportAssemblyGLTF());
      if (b64) fs.writeFileSync(path.join(job.out, 'assembly_hook.glb'), Buffer.from(b64, 'base64'));
    } catch (e) { errs.push('export_hook_gltf: ' + String(e && e.message || e)); }
  }
  const sample = Array.isArray(job.sample_us) && job.sample_us.length ? job.sample_us : null;
  const indexes = sample
    ? sample.map(u => Math.max(0, Math.min(job.frames - 1, Math.round(u * (job.frames - 1)))))
    : Array.from({ length: job.frames }, (_, i) => i);
  let written = 0;
  for (const i of indexes) {
    const d = await pg.evaluate(i => window.frame(i), i);
    fs.writeFileSync(path.join(job.out, String(++written).padStart(4, '0') + '.jpg'), Buffer.from(d.slice(d.indexOf(',') + 1), 'base64'));
  }
  const te = Date.now(); total += job.frames;
  let camPlan = null;
  try { camPlan = await pg.evaluate(() => window.__camPlan || null); } catch (e) { camPlan = null; }
  if (camPlan) fs.writeFileSync(path.join(job.out, 'camera_plan.json'), JSON.stringify(camPlan, null, 2));
  const info = { out: job.out, ok: errs.length === 0, template: job.template, frames: job.frames, build_s: (tb - t0) / 1000, render_s: (te - tb) / 1000, s_per_frame: +((te - tb) / 1000 / job.frames).toFixed(3), errs };
  fs.writeFileSync(path.join(job.out, 'shot.json'), JSON.stringify({ job, timing: info }, null, 1));
  console.log(JSON.stringify(info)); if (errs.length) process.exitCode = 3;
  await pg.close().catch(() => {});
}
console.log(JSON.stringify({ summary: true, jobs: jobs.length, frames: total, wall_s: (Date.now() - t00) / 1000 }));
await browser.close().catch(() => {}); srv.close();
