// Models made in Blender (tools/blender/*.py → assets/*.glb): parsed once, kept as prop geometry per kind / variant /
// LOD level, and used by the model library (kinds.js) in place of a kind's procedural generator when present.
//
// Naming: a mesh object "<kind>.<variant>.lod<n>" (e.g. "rock.boulder.2.lod1") is variant 2, level 1 of rock.boulder.
// What a mesh carries, and what it becomes for the prop shader (src/render/props.js):
//   POSITION, NORMAL                     as is (glTF is y up, metres, like the scene; the model stands on y = 0)
//   COLOR_0 × the material's base colour → aColor (linear in the file, the scene's sRGB values here)
//   TEXCOORD_0                           → aUV (v flipped back to Blender's, v up)
//   _SWAY (float attribute)              → aSway: how much the vertex moves with the wind
//   material name                        → aCard, the shader's material: see CARDS (a name's first word counts, so
//                                           "leaf.dark" and "leaf" are both leaf cards); _CARD, where above 0, overrides it
//   custom properties (extras)           → geometry.userData (colliders, lights, smoke …)
import * as THREE from 'three';
import { parseGLB } from './glb.js';

// material name → prop-shader card (docs/architecture.md lists what each draws)
export const CARDS = { color: 0, bark: 0, leaf: 1, masonry: 2, rock: 3, thatch: 4, shingle: 5, glass: 6, wood: 7, plaster: 8, tile: 9, rubble: 10, lamp: 11, foliage: 12, stone: 13 };

const ASSETS = new Map();   // kind → [variant → [level → BufferGeometry]]
let version = 0;
export const assetsVersion = () => version;
export const hasAsset = kind => ASSETS.has(kind);
export const assetKinds = () => [...ASSETS.keys()];
export function resetAssets() { ASSETS.clear(); version++; }

const srgb = v => (v <= 0.0031308 ? v * 12.92 : 1.055 * Math.pow(v, 1 / 2.4) - 0.055);

function toGeometry(mesh) {
  let n = 0, ni = 0;
  for (const p of mesh.primitives) { n += p.attributes.POSITION.array.length / 3; ni += p.index ? p.index.length : p.attributes.POSITION.array.length / 3; }
  const pos = new Float32Array(n * 3), nrm = new Float32Array(n * 3), col = new Float32Array(n * 3), sway = new Float32Array(n), uv = new Float32Array(n * 2), card = new Float32Array(n);
  const idx = n > 65535 ? new Uint32Array(ni) : new Uint16Array(ni);
  let v0 = 0, i0 = 0;
  for (const p of mesh.primitives) {
    const A = p.attributes, cnt = A.POSITION.array.length / 3, mc = p.material.color;
    pos.set(A.POSITION.array, v0 * 3);
    if (A.NORMAL) nrm.set(A.NORMAL.array, v0 * 3);
    const C = A.COLOR_0, cs = C ? C.size : 0;
    for (let i = 0; i < cnt; i++) for (let c = 0; c < 3; c++) col[(v0 + i) * 3 + c] = srgb(Math.max(0, (C ? C.array[i * cs + c] : 1) * mc[c]));
    if (A.TEXCOORD_0) for (let i = 0; i < cnt; i++) { uv[(v0 + i) * 2] = A.TEXCOORD_0.array[i * 2]; uv[(v0 + i) * 2 + 1] = 1 - A.TEXCOORD_0.array[i * 2 + 1]; }
    if (A._SWAY) sway.set(A._SWAY.array, v0);
    const k = CARDS[p.material.name.split(/[.\s_-]/)[0].toLowerCase()] || 0;
    for (let i = 0; i < cnt; i++) card[v0 + i] = A._CARD && A._CARD.array[i] > 0.5 ? A._CARD.array[i] : k;   // _CARD marks single vertices (a windmill's rotor)
    if (p.index) for (let i = 0; i < p.index.length; i++) idx[i0 + i] = p.index[i] + v0; else for (let i = 0; i < cnt; i++) idx[i0 + i] = v0 + i;
    v0 += cnt; i0 += p.index ? p.index.length : cnt;
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  g.setAttribute('normal', new THREE.BufferAttribute(nrm, 3));
  g.setAttribute('aColor', new THREE.BufferAttribute(col, 3));
  g.setAttribute('aSway', new THREE.BufferAttribute(sway, 1));
  g.setAttribute('aUV', new THREE.BufferAttribute(uv, 2));
  g.setAttribute('aCard', new THREE.BufferAttribute(card, 1));
  g.setIndex(new THREE.BufferAttribute(idx, 1));
  if (!mesh.primitives.some(p => p.attributes.NORMAL)) g.computeVertexNormals();
  g.computeBoundingSphere(); g.computeBoundingBox();
  // extras arrive flat (Blender's custom properties hold plain number lists): colliders [x, z, r, …], lights
  // [x, y, z, radius, …], smoke [x, y, z, …] — regrouped into the tuples the placement and render code read
  const chunk = (a, n) => (Array.isArray(a) && typeof a[0] === 'number' ? Array.from({ length: Math.floor(a.length / n) }, (_, i) => a.slice(i * n, i * n + n)) : a || []);
  const ex = mesh.extras || {};
  g.userData = Object.assign({ asset: mesh.name }, ex, { colliders: chunk(ex.colliders, 3), lights: chunk(ex.lights, 4), smoke: chunk(ex.smoke, 3) });
  if (ex.foot) g.userData.foot = chunk(ex.foot, 4);   // a building's footprint rectangles [cx, cz, w, d]
  return g;
}

// register every "<kind>.<variant>.lod<n>" mesh of a .glb; returns the kinds it holds (meshes named otherwise are skipped)
export function registerGLB(buf) {
  const kinds = new Set();
  for (const mesh of parseGLB(buf)) {
    const m = /^(.+)\.(\d+)\.lod(\d+)$/.exec(mesh.name);
    if (!m) continue;
    const [, kind, v, l] = m;
    if (!ASSETS.has(kind)) ASSETS.set(kind, []);
    const vs = ASSETS.get(kind);
    (vs[+v] || (vs[+v] = []))[+l] = toGeometry(mesh);
    kinds.add(kind);
  }
  version++;
  return [...kinds];
}

// the model for a kind's variant at a LOD level (variants wrap round, levels clamp to the coarsest stored), or null
export function assetGeo(kind, v, lod = 0) {
  const vs = ASSETS.get(kind);
  if (!vs) return null;
  const have = vs.filter(Boolean), levels = have[((v % have.length) + have.length) % have.length].filter(Boolean);
  return levels[Math.min(lod, levels.length - 1)];
}
export const assetVariants = kind => (ASSETS.get(kind) || []).filter(Boolean).length;
export const assetLevels = kind => Math.max(0, ...(ASSETS.get(kind) || []).filter(Boolean).map(l => l.filter(Boolean).length));
