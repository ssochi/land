// Re-pack a .glb written by Blender into a compact one: positions as normalized int16 over the mesh's bounding box
// (the box goes into the node's scale and translation: KHR_mesh_quantization), normals int8, colours uint8, uvs
// uint16, other float attributes (_SWAY …) uint8 when they stay within 0–1, indices uint16. About 24 bytes a vertex
// instead of 52. Node transforms are baked (parseGLB does that), names, material names, base colours and extras kept.
import { parseGLB } from '../src/objects/glb.js';

export function packGLB(buf) {
  const meshes = parseGLB(buf);
  const json = { asset: { version: '2.0', generator: 'land tools/glb-pack.mjs' }, extensionsUsed: ['KHR_mesh_quantization'], extensionsRequired: ['KHR_mesh_quantization'],
    scene: 0, scenes: [{ nodes: [] }], nodes: [], meshes: [], materials: [], accessors: [], bufferViews: [], buffers: [{}] };
  const chunks = []; let off = 0;
  const matIndex = new Map();
  // one accessor in its own buffer view; elements padded to 4 bytes, as vertex attributes must be
  const accessor = (T, comp, type, size, count, fill, extra = {}) => {
    // vertex attributes: each element padded to a multiple of 4 bytes (the view's byteStride says so); indices are
    // packed tight, and the view is padded to 4 bytes at its end
    const w = T.BYTES_PER_ELEMENT, stride = extra.index ? w : Math.ceil(size * w / 4) * 4;
    const bytes = new Uint8Array(Math.ceil(count * stride / 4) * 4), dv = new DataView(bytes.buffer);
    const set = T === Float32Array ? (o, v) => dv.setFloat32(o, v, true)
      : { 1: (o, v) => (T === Int8Array ? dv.setInt8(o, v) : dv.setUint8(o, v)), 2: (o, v) => (T === Int16Array ? dv.setInt16(o, v, true) : dv.setUint16(o, v, true)), 4: (o, v) => dv.setUint32(o, v, true) }[w];
    for (let e = 0; e < count; e++) for (let c = 0; c < size; c++) set(e * stride + c * w, fill(e, c));
    json.bufferViews.push(Object.assign({ buffer: 0, byteOffset: off, byteLength: count * stride }, extra.index ? {} : { byteStride: stride }));
    chunks.push(bytes); off += bytes.length;
    const a = { bufferView: json.bufferViews.length - 1, componentType: comp, count, type };
    if (extra.normalized) a.normalized = true;
    if (extra.min) { a.min = extra.min; a.max = extra.max; }
    json.accessors.push(a);
    return json.accessors.length - 1;
  };
  const q = (v, n) => Math.max(-n, Math.min(n, Math.round(v * n)));
  for (const mesh of meshes) {
    // one bounding box per mesh, shared by its primitives through the node transform
    const lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
    for (const p of mesh.primitives) { const P = p.attributes.POSITION.array; for (let i = 0; i < P.length; i++) { lo[i % 3] = Math.min(lo[i % 3], P[i]); hi[i % 3] = Math.max(hi[i % 3], P[i]); } }
    const ext = hi.map((h, c) => Math.max(h - lo[c], 1e-6));
    const prims = mesh.primitives.map(p => {
      const A = p.attributes, n = A.POSITION.array.length / 3, attributes = {};
      attributes.POSITION = accessor(Uint16Array, 5123, 'VEC3', 3, n, (e, c) => Math.round((A.POSITION.array[e * 3 + c] - lo[c]) / ext[c] * 65535), { normalized: true, min: [0, 0, 0], max: [1, 1, 1] });
      if (A.NORMAL) attributes.NORMAL = accessor(Int8Array, 5120, 'VEC3', 3, n, (e, c) => q(A.NORMAL.array[e * 3 + c], 127), { normalized: true });
      for (const [name, a] of Object.entries(A)) {
        if (name === 'POSITION' || name === 'NORMAL') continue;
        const type = { 1: 'SCALAR', 2: 'VEC2', 3: 'VEC3', 4: 'VEC4' }[a.size];
        let mx = -Infinity, mn = Infinity; for (const v of a.array) { if (v > mx) mx = v; if (v < mn) mn = v; }
        if (mn < -1e-6 || mx > 1 + 1e-6) attributes[name] = accessor(Float32Array, 5126, type, a.size, n, (e, c) => a.array[e * a.size + c]);   // out of range: kept as float
        else if (name.startsWith('TEXCOORD')) attributes[name] = accessor(Uint16Array, 5123, type, a.size, n, (e, c) => q(a.array[e * a.size + c], 65535), { normalized: true });
        else attributes[name] = accessor(Uint8Array, 5121, type, a.size, n, (e, c) => q(a.array[e * a.size + c], 255), { normalized: true });
      }
      const idx = p.index || Uint32Array.from({ length: n }, (_, i) => i), big = n > 65535;
      const indices = accessor(big ? Uint32Array : Uint16Array, big ? 5125 : 5123, 'SCALAR', 1, idx.length, e => idx[e], { index: true });
      const key = p.material.name + '|' + p.material.color.join(',');
      if (!matIndex.has(key)) { matIndex.set(key, json.materials.length); json.materials.push({ name: p.material.name, pbrMetallicRoughness: { baseColorFactor: p.material.color, metallicFactor: 0, roughnessFactor: 0.9 } }); }
      return { attributes, indices, material: matIndex.get(key) };
    });
    json.meshes.push({ name: mesh.name, primitives: prims });
    const node = { name: mesh.name, mesh: json.meshes.length - 1, translation: lo, scale: ext };
    if (Object.keys(mesh.extras).length) node.extras = mesh.extras;
    json.nodes.push(node); json.scenes[0].nodes.push(json.nodes.length - 1);
  }
  json.buffers[0].byteLength = off;
  const js = new TextEncoder().encode(JSON.stringify(json)), jp = (4 - js.length % 4) % 4, total = 12 + 8 + js.length + jp + 8 + off;
  const out = new Uint8Array(total), dv = new DataView(out.buffer);
  dv.setUint32(0, 0x46546c67, true); dv.setUint32(4, 2, true); dv.setUint32(8, total, true);
  dv.setUint32(12, js.length + jp, true); dv.setUint32(16, 0x4e4f534a, true); out.set(js, 20); out.fill(0x20, 20 + js.length, 20 + js.length + jp);
  let o = 20 + js.length + jp; dv.setUint32(o, off, true); dv.setUint32(o + 4, 0x004e4942, true); o += 8;
  for (const c of chunks) { out.set(c, o); o += c.length; }
  return out;
}
