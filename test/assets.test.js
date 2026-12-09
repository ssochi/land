// The .glb reader and the Blender-made models in assets/.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { parseGLB } from '../src/objects/glb.js';
import { registerGLB, resetAssets, assetGeo, assetVariants, assetLevels, assetKinds } from '../src/objects/assets.js';
import { KINDS, kindGeo, lodLevels } from '../src/objects/kinds.js';
import { packGLB } from '../tools/glb-pack.mjs';

const ASSETS = fileURLToPath(new URL('../assets/', import.meta.url));

// a .glb with one node per mesh: [{ name, pos: Float32Array, idx, node: {translation…}, material, extra attributes }]
function glb(meshes) {
  const chunks = [], views = [], accessors = [], json = { asset: { version: '2.0' }, scene: 0, scenes: [{ nodes: [] }], nodes: [], meshes: [], materials: [], bufferViews: views, accessors, buffers: [{}] };
  let off = 0;
  const acc = (arr, type, extra = {}) => {
    const bytes = new Uint8Array(arr.buffer, arr.byteOffset, arr.byteLength), pad = (4 - bytes.length % 4) % 4;
    views.push({ buffer: 0, byteOffset: off, byteLength: bytes.length }); chunks.push(bytes, new Uint8Array(pad)); off += bytes.length + pad;
    const comp = arr instanceof Float32Array ? 5126 : arr instanceof Uint16Array ? 5123 : arr instanceof Int16Array ? 5122 : arr instanceof Int8Array ? 5120 : 5121;
    accessors.push(Object.assign({ bufferView: views.length - 1, componentType: comp, count: arr.length / { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4 }[type], type }, extra));
    return accessors.length - 1;
  };
  for (const m of meshes) {
    const attributes = { POSITION: acc(m.pos, 'VEC3') };
    for (const [k, [arr, type, extra]] of Object.entries(m.attrs || {})) attributes[k] = acc(arr, type, extra);
    json.materials.push({ name: m.material || 'rock', pbrMetallicRoughness: { baseColorFactor: m.color || [1, 1, 1, 1] } });
    json.meshes.push({ primitives: [{ attributes, indices: acc(m.idx, 'SCALAR'), material: json.materials.length - 1 }] });
    json.nodes.push(Object.assign({ name: m.name, mesh: json.meshes.length - 1 }, m.node)); json.scenes[0].nodes.push(json.nodes.length - 1);
  }
  json.buffers[0].byteLength = off;
  let js = new TextEncoder().encode(JSON.stringify(json)); const jp = (4 - js.length % 4) % 4;
  const total = 12 + 8 + js.length + jp + 8 + off, out = new Uint8Array(total), dv = new DataView(out.buffer);
  dv.setUint32(0, 0x46546c67, true); dv.setUint32(4, 2, true); dv.setUint32(8, total, true);
  dv.setUint32(12, js.length + jp, true); dv.setUint32(16, 0x4e4f534a, true); out.set(js, 20); out.fill(0x20, 20 + js.length, 20 + js.length + jp);
  let o = 20 + js.length + jp; dv.setUint32(o, off, true); dv.setUint32(o + 4, 0x004e4942, true); o += 8;
  for (const c of chunks) { out.set(c, o); o += c.length; }
  return out.buffer;
}
const TRI = new Float32Array([0, 0, 0, 1, 0, 0, 0, 1, 0]), IDX = new Uint16Array([0, 1, 2]);

test('parseGLB reads meshes, bakes node transforms, and denormalizes quantized attributes', () => {
  const meshes = parseGLB(glb([
    { name: 'a', pos: TRI, idx: IDX, node: { translation: [10, 0, 0], scale: [2, 2, 2] },
      attrs: { NORMAL: [new Int8Array([0, 0, 127, 0, 0, 127, 0, 0, 127, 0, 0, 0]).subarray(0, 9), 'VEC3', { normalized: true }], COLOR_0: [new Uint8Array([255, 0, 0, 255, 0, 255, 0, 255, 0, 0, 255, 255]), 'VEC4', { normalized: true }] } }
  ]));
  assert.equal(meshes.length, 1);
  const p = meshes[0].primitives[0];
  assert.deepEqual([...p.attributes.POSITION.array], [10, 0, 0, 12, 0, 0, 10, 2, 0]);
  assert.deepEqual([...p.attributes.NORMAL.array.slice(0, 3)], [0, 0, 1]);
  assert.deepEqual([...p.attributes.COLOR_0.array.slice(0, 4)], [1, 0, 0, 1]);
  assert.deepEqual([...p.index], [0, 1, 2]);
  assert.equal(p.material.name, 'rock');
  assert.throws(() => parseGLB(new ArrayBuffer(16)), /not a glTF/);
});

test('registerGLB files meshes by "<kind>.<variant>.lod<n>" and maps materials to shader cards', () => {
  resetAssets();
  const kinds = registerGLB(glb([
    { name: 'rock.boulder.0.lod0', pos: TRI, idx: IDX, material: 'rock', color: [0.5, 0.5, 0.5, 1] },
    { name: 'rock.boulder.0.lod1', pos: TRI, idx: IDX, material: 'rock' },
    { name: 'rock.boulder.1.lod0', pos: TRI, idx: IDX, material: 'leaf.dark', attrs: { _SWAY: [new Float32Array([0, 0.5, 1]), 'SCALAR'], TEXCOORD_0: [new Float32Array([0, 0, 1, 0, 0, 1]), 'VEC2'] } },
    { name: 'helper', pos: TRI, idx: IDX }
  ]));
  assert.deepEqual(kinds, ['rock.boulder']);
  assert.equal(assetVariants('rock.boulder'), 2); assert.equal(assetLevels('rock.boulder'), 2);
  const g = assetGeo('rock.boulder', 0, 0);
  assert.equal(g.attributes.aCard.array[0], 3);
  assert.ok(Math.abs(g.attributes.aColor.array[0] - 0.735) < 0.01, 'linear 0.5 → sRGB 0.735');
  assert.equal(assetGeo('rock.boulder', 0, 5), assetGeo('rock.boulder', 0, 1), 'levels clamp to the coarsest stored');
  const leaf = assetGeo('rock.boulder', 3, 0);   // variants wrap: 3 → 1
  assert.equal(leaf.attributes.aCard.array[0], 1); assert.equal(leaf.attributes.aSway.array[2], 1);
  assert.deepEqual([...leaf.attributes.aUV.array], [0, 1, 1, 1, 0, 0], 'v flipped back to v-up');
  assert.equal(kindGeo('rock.boulder', 0, 0), g, 'the model library serves the asset in place of the generator');
  resetAssets();
  assert.notEqual(kindGeo('rock.boulder', 0, 0).userData.asset, 'rock.boulder.0.lod0', 'without assets the generator is used');
});

test('every pack in assets/index.json loads: known kinds, enough LOD levels, sane geometry', () => {
  resetAssets();
  const index = JSON.parse(readFileSync(ASSETS + 'index.json', 'utf8'));
  assert.ok(index.files.length > 0);
  for (const f of index.files) { assert.ok(existsSync(ASSETS + f), `${f} is listed but missing`); registerGLB(readFileSync(ASSETS + f).buffer.slice(0)); }
  // one uv set per mesh: a part whose uvs slipped into a second set (Blender joins uv layers by name) would be
  // drawn without its texture — the engine reads TEXCOORD_0 only
  for (const f of index.files) for (const m of parseGLB(readFileSync(ASSETS + f).buffer.slice(0))) for (const p of m.primitives) {
    assert.ok(!p.attributes.TEXCOORD_1, `${f} ${m.name} (${p.material.name}): a second uv set`);
  }
  for (const kind of assetKinds()) {
    assert.ok(KINDS[kind], `${kind}: asset for a kind the model library does not have`);
    assert.ok(assetLevels(kind) >= lodLevels(kind), `${kind}: ${assetLevels(kind)} LOD levels stored, ${lodLevels(kind)} needed`);
    for (let v = 0; v < assetVariants(kind); v++) {
      let prev = Infinity;
      for (let l = 0; l < lodLevels(kind); l++) {
        const g = assetGeo(kind, v, l), P = g.attributes.position.array, N = g.attributes.normal.array, tris = g.index.count / 3;
        assert.ok(tris > 0 && tris <= prev, `${kind}.${v} lod${l}: ${tris} triangles after ${prev}`); prev = tris;
        assert.ok(P.every(Number.isFinite) && g.attributes.aColor.array.every(c => c >= 0 && c <= 1.001), `${kind}.${v} lod${l}: bad positions or colours`);
        for (let i = 0; i < N.length; i += 3) assert.ok(Math.abs(Math.hypot(N[i], N[i + 1], N[i + 2]) - 1) < 0.05, `${kind}.${v} lod${l}: normal ${i / 3} is not unit length`);
        const bb = g.boundingBox;
        assert.ok(bb.min.y > -3.5 && bb.min.y < 0.05, `${kind}.${v} lod${l}: stands at y ${bb.min.y.toFixed(2)}, expected on or below 0 (a house's base reaches down a slope)`);
      }
    }
  }
  resetAssets();
});

test('packGLB quantizes a .glb without changing what it reads back as', () => {
  const pos = new Float32Array([0, 0, 0, 2, 0, 0, 0, 3, 0, 2, 3, -1]), idx = new Uint16Array([0, 1, 2, 2, 1, 3]);
  const src = glb([{ name: 'tree.oak.0.lod0', pos, idx, material: 'leaf', color: [0.5, 0.6, 0.7, 1], node: { translation: [1, 0, 0] },
    attrs: { NORMAL: [new Float32Array([0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 1, 0]), 'VEC3'], _SWAY: [new Float32Array([0, 0.25, 0.5, 1]), 'SCALAR'], TEXCOORD_0: [new Float32Array([0, 0, 0.5, 0, 0, 1, 0.5, 1]), 'VEC2'] } }]);
  const packed = packGLB(src);
  assert.ok(packed.byteLength % 4 === 0);
  const a = parseGLB(src)[0].primitives[0], b = parseGLB(packed.buffer)[0].primitives[0];
  assert.deepEqual([...b.index], [...a.index]);
  for (const k of ['POSITION', 'NORMAL', '_SWAY', 'TEXCOORD_0']) {
    assert.equal(b.attributes[k].array.length, a.attributes[k].array.length, k);
    a.attributes[k].array.forEach((v, i) => assert.ok(Math.abs(v - b.attributes[k].array[i]) < 0.01, `${k}[${i}]: ${v} vs ${b.attributes[k].array[i]}`));
  }
  assert.equal(b.material.name, 'leaf'); assert.deepEqual(b.material.color, [0.5, 0.6, 0.7, 1]);
});
