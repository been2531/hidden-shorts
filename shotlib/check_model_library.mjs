#!/usr/bin/env node
// Load every LIBRARY model through normalizeObject and assert +Y-up,
// origin-centered, declared millimetres, and axis-aligned principal axes.
if (typeof globalThis.self === 'undefined') globalThis.self = globalThis;
if (typeof globalThis.ProgressEvent === 'undefined') {
  globalThis.ProgressEvent = class ProgressEvent {
    constructor(type, init = {}) {
      this.type = type;
      this.lengthComputable = !!init.lengthComputable;
      this.loaded = init.loaded || 0;
      this.total = init.total || 0;
    }
  };
}
import fs from 'fs';
import path from 'path';
import { fileURLToPath, pathToFileURL } from 'url';
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { LIBRARY, normalizeObject, measureAligned } from './core/model_library.js';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const loader = new GLTFLoader();

function loadGltf(rel) {
  const abs = path.join(ROOT, rel);
  const dir = path.dirname(abs);
  const gltf = JSON.parse(fs.readFileSync(abs, 'utf8'));
  for (const b of gltf.buffers || []) {
    if (b.uri && !String(b.uri).startsWith('data:')) {
      const bin = fs.readFileSync(path.join(dir, b.uri));
      b.uri = 'data:application/octet-stream;base64,' + bin.toString('base64');
    }
  }
  // Geometry-only: skip image/texture loads (no DOM / `self` in Node).
  delete gltf.textures;
  delete gltf.images;
  for (const m of gltf.materials || []) {
    if (m.pbrMetallicRoughness) {
      delete m.pbrMetallicRoughness.baseColorTexture;
      delete m.pbrMetallicRoughness.metallicRoughnessTexture;
    }
    delete m.normalTexture;
    delete m.occlusionTexture;
    delete m.emissiveTexture;
  }
  return new Promise((resolve, reject) => {
    loader.parse(JSON.stringify(gltf), '', resolve, reject);
  });
}

const why = [];
for (const [id, spec] of Object.entries(LIBRARY)) {
  if (spec.procedural || !spec.url) continue;
  try {
    const gltf = await loadGltf(spec.url);
    const norm = normalizeObject(gltf.scene, { ...spec, id });
    if (!norm) { why.push(`${id}: normalize returned null`); continue; }
    const m = measureAligned(norm.object);
    const target = spec.size_mm;
    const centerMax = Math.max(...m.center.map(Math.abs));
    const yaw = Math.abs(m.yaw_deg);
    const sizeOk = target.every((t, i) => Math.abs(m.size[i] - t) <= Math.max(1.5, 0.08 * t));
    if (centerMax > 1.0) why.push(`${id}: center ${m.center.map(v => v.toFixed(3))} not at origin`);
    if (yaw > 3) why.push(`${id}: in-plane yaw ${yaw.toFixed(2)}° (max 3°)`);
    if (!sizeOk) why.push(`${id}: size ${m.size.map(v => v.toFixed(2))} != declared ${target} mm`);
    if (spec.up && spec.up !== '+Y') why.push(`${id}: up ${spec.up} (expected +Y)`);
    console.log(JSON.stringify({ id, size: m.size.map(v => +v.toFixed(3)), center: m.center.map(v => +v.toFixed(3)), yaw_deg: +m.yaw_deg.toFixed(3), target }));
  } catch (err) {
    why.push(`${id}: ${err && err.message ? err.message : err}`);
  }
}
if (why.length) {
  console.error(JSON.stringify({ ok: false, why }, null, 2));
  process.exit(1);
}
console.log(JSON.stringify({ ok: true, n: Object.keys(LIBRARY).length }));
