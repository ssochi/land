// Loads the Blender-made models (assets/*.glb) before the first build: from the page's inlined copies in a built
// page (window.__assets: file name → base64, written by tools/build.mjs), else fetched next to the page as listed in
// assets/index.json. A missing or broken pack only costs its models: the kinds fall back to their generators.
import { registerGLB } from '../objects/assets.js';

const fromBase64 = b64 => { const s = atob(b64), u = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) u[i] = s.charCodeAt(i); return u.buffer; };

export async function loadAssets() {
  const kinds = [];
  const add = (name, buf) => { try { kinds.push(...registerGLB(buf)); } catch (e) { console.error(`asset ${name}: ${e.message}`); } };
  if (window.__assets) { for (const [name, b64] of Object.entries(window.__assets)) add(name, fromBase64(b64)); return kinds; }
  let list = [];
  try { const r = await fetch('assets/index.json'); if (r.ok) list = (await r.json()).files || []; } catch { /* no assets next to the page */ }
  await Promise.all(list.map(async name => {
    try { const r = await fetch('assets/' + name); if (r.ok) add(name, await r.arrayBuffer()); else console.error(`asset ${name}: HTTP ${r.status}`); }
    catch (e) { console.error(`asset ${name}: ${e.message}`); }
  }));
  return kinds;
}
