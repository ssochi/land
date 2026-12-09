// Minimal reader for binary glTF 2.0 (.glb), enough for static meshes exported from Blender: the JSON and BIN chunks,
// accessors (interleaved or not, normalized integers turned into floats, as KHR_mesh_quantization writes them),
// node transforms baked into positions and normals, material name and base colour. No textures, skins, animation,
// sparse accessors or Draco: models carry their look in vertex attributes (src/objects/assets.js maps them onto the
// prop shader's). Pure data in, plain typed arrays out, so it runs in the browser and in Node alike.
//
// parseGLB(arrayBuffer) → [{ name, extras, primitives: [{ attributes: { POSITION: { array, size }, … }, index, material: { name, color } }] }]
// one entry per node that has a mesh, named after the node.

const COMP = { 5120: Int8Array, 5121: Uint8Array, 5122: Int16Array, 5123: Uint16Array, 5125: Uint32Array, 5126: Float32Array };
const NORM = { 5120: 127, 5121: 255, 5122: 32767, 5123: 65535 };
const SIZE = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4, MAT4: 16 };

const mul = (a, b) => {   // column-major 4×4 product a·b
  const o = new Array(16);
  for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) o[c * 4 + r] = a[r] * b[c * 4] + a[4 + r] * b[c * 4 + 1] + a[8 + r] * b[c * 4 + 2] + a[12 + r] * b[c * 4 + 3];
  return o;
};
const IDENT = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];
function nodeMatrix(n) {
  if (n.matrix) return n.matrix;
  const [x, y, z, w] = n.rotation || [0, 0, 0, 1], [sx, sy, sz] = n.scale || [1, 1, 1], [tx, ty, tz] = n.translation || [0, 0, 0];
  return [(1 - 2 * (y * y + z * z)) * sx, 2 * (x * y + z * w) * sx, 2 * (x * z - y * w) * sx, 0,
    2 * (x * y - z * w) * sy, (1 - 2 * (x * x + z * z)) * sy, 2 * (y * z + x * w) * sy, 0,
    2 * (x * z + y * w) * sz, 2 * (y * z - x * w) * sz, (1 - 2 * (x * x + y * y)) * sz, 0, tx, ty, tz, 1];
}

export function parseGLB(buf) {
  const dv = new DataView(buf);
  if (dv.getUint32(0, true) !== 0x46546c67 || dv.getUint32(4, true) !== 2) throw new Error('not a glTF 2.0 binary (.glb) file');
  let json = null, bin = null;
  for (let o = 12; o < dv.getUint32(8, true);) {
    const len = dv.getUint32(o, true), type = dv.getUint32(o + 4, true);
    if (type === 0x4e4f534a) json = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, o + 8, len)));
    else if (type === 0x004e4942) bin = { o: o + 8, len };
    o += 8 + len;
  }
  if (!json) throw new Error('glb: no JSON chunk');

  // accessor → { array (Float32Array, or the index type for integers that are not normalized), size }
  const accessor = (i) => {
    const a = json.accessors[i], size = SIZE[a.type], T = COMP[a.componentType];
    if (!T || !size || a.sparse) throw new Error(`glb: unsupported accessor ${i} (${a.type}, ${a.componentType}${a.sparse ? ', sparse' : ''})`);
    const out = a.normalized || a.componentType === 5126 ? new Float32Array(a.count * size) : new T(a.count * size);
    if (a.bufferView == null) return { array: out, size };   // all zeros
    const bv = json.bufferViews[a.bufferView];
    if (bv.buffer !== 0 || !bin) throw new Error('glb: only the embedded binary chunk is supported');
    const base = bin.o + (bv.byteOffset || 0) + (a.byteOffset || 0), w = T.BYTES_PER_ELEMENT, stride = bv.byteStride || w * size, k = a.normalized ? 1 / NORM[a.componentType] : 1;
    const get = { 5120: 'getInt8', 5121: 'getUint8', 5122: 'getInt16', 5123: 'getUint16', 5125: 'getUint32', 5126: 'getFloat32' }[a.componentType];
    for (let e = 0; e < a.count; e++) for (let c = 0; c < size; c++) {
      const v = dv[get](base + e * stride + c * w, true);
      out[e * size + c] = a.normalized ? Math.max(-1, v * k) : v;
    }
    return { array: out, size };
  };

  const out = [];
  const visit = (ni, parent) => {
    const n = json.nodes[ni], M = mul(parent, nodeMatrix(n));
    if (n.mesh != null) {
      const mesh = json.meshes[n.mesh], prims = [];
      // normals take the inverse transpose; for the rotations and scales exporters write, the upper 3×3 with each
      // column divided by its squared length is that, up to a factor the final normalize removes
      const cl = [0, 1, 2].map(c => M[c * 4] ** 2 + M[c * 4 + 1] ** 2 + M[c * 4 + 2] ** 2 || 1);
      for (const p of mesh.primitives) {
        if (p.mode != null && p.mode !== 4) continue;   // triangles only
        const attributes = {};
        for (const [name, ai] of Object.entries(p.attributes)) attributes[name] = accessor(ai);
        const P = attributes.POSITION, N = attributes.NORMAL;
        if (!P) continue;
        if (!(P.array instanceof Float32Array)) P.array = Float32Array.from(P.array);
        for (let i = 0; i < P.array.length; i += 3) {
          const x = P.array[i], y = P.array[i + 1], z = P.array[i + 2];
          P.array[i] = M[0] * x + M[4] * y + M[8] * z + M[12]; P.array[i + 1] = M[1] * x + M[5] * y + M[9] * z + M[13]; P.array[i + 2] = M[2] * x + M[6] * y + M[10] * z + M[14];
        }
        if (N) for (let i = 0; i < N.array.length; i += 3) {
          const x = N.array[i] / cl[0], y = N.array[i + 1] / cl[1], z = N.array[i + 2] / cl[2];
          const a = M[0] * x + M[4] * y + M[8] * z, b = M[1] * x + M[5] * y + M[9] * z, c = M[2] * x + M[6] * y + M[10] * z, l = Math.hypot(a, b, c) || 1;
          N.array[i] = a / l; N.array[i + 1] = b / l; N.array[i + 2] = c / l;
        }
        const m = p.material != null ? json.materials[p.material] : null;
        prims.push({ attributes, index: p.indices != null ? accessor(p.indices).array : null,
          material: { name: m ? m.name || '' : '', color: (m && m.pbrMetallicRoughness && m.pbrMetallicRoughness.baseColorFactor) || [1, 1, 1, 1] } });
      }
      if (prims.length) out.push({ name: n.name || mesh.name || '', extras: Object.assign({}, mesh.extras, n.extras), primitives: prims });
    }
    for (const c of n.children || []) visit(c, M);
  };
  const scene = json.scenes && json.scenes[json.scene || 0];
  const roots = scene ? scene.nodes : (json.nodes || []).map((_, i) => i).filter(i => !(json.nodes || []).some(n => (n.children || []).includes(i)));
  for (const r of roots) visit(r, IDENT);
  return out;
}
