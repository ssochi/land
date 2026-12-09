# Shared helpers for the model scripts in this folder (run by tools/assets.mjs through `blender -b -P`).
#
# Conventions (read back by src/objects/assets.js):
#   - one mesh object per model variant and LOD level, named "<kind>.<variant>.lod<n>", standing on z = 0 at the
#     origin, in metres, +z up (the exporter turns that into the scene's +y up);
#   - the look is in vertex data, not textures: the colour attribute "Col" (linear) → aColor, the float attribute
#     "_SWAY" → wind sway, uv → leaf-atlas uv; the material's NAME picks the prop shader's material ("rock", "leaf",
#     "bark", "foliage", "wood", "plaster" …: CARDS in src/objects/assets.js);
#   - custom properties on the object travel as glTF extras → geometry.userData.
import bpy, bmesh, math, random, sys, os
from mathutils import Vector, Matrix, noise
from mathutils.bvhtree import BVHTree


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def argv():
    """arguments after `--` on the blender command line"""
    return sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []


_MATS = {}


def srgb(hexcol):
    """'#rrggbb' as written for the scene → the linear RGB Blender and glTF store"""
    c = [int(hexcol[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c)


def material(name, color=(1, 1, 1)):
    """a material whose name selects the prop-shader card; the base colour multiplies the vertex colours"""
    key = (name, tuple(color))
    if key not in _MATS:
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        b = nt.nodes['Principled BSDF']
        b.inputs['Base Color'].default_value = (*color, 1)
        b.inputs['Roughness'].default_value = 0.9
        _MATS[key] = m
    return _MATS[key]


def new_object(name, bm_or_mesh, mat=None, smooth=True):
    if isinstance(bm_or_mesh, bmesh.types.BMesh):
        me = bpy.data.meshes.new(name)
        bm_or_mesh.to_mesh(me)
        bm_or_mesh.free()
    else:
        me = bm_or_mesh
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if mat:
        me.materials.append(mat)
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    return ob


def select(ob):
    for o in bpy.context.selected_objects:
        o.select_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob


def apply_modifiers(ob):
    select(ob)
    for m in list(ob.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)


def modifier(ob, kind, **props):
    m = ob.modifiers.new(kind.lower(), kind)
    for k, v in props.items():
        setattr(m, k, v)
    return m


def duplicate(ob, name):
    c = ob.copy()
    c.data = ob.data.copy()
    c.name = name
    c.data.name = name
    bpy.context.scene.collection.objects.link(c)
    return c


def join(objs, name):
    select(objs[0])
    for o in objs:
        o.select_set(True)
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = name
    ob.data.name = name
    return ob


def set_color(ob, colors, name='Col'):
    """per-vertex linear RGB (list of 3-tuples or a function of (index, vertex))"""
    me = ob.data
    att = me.color_attributes.get(name) or me.color_attributes.new(name, 'FLOAT_COLOR', 'POINT')
    for i, v in enumerate(me.vertices):
        c = colors(i, v) if callable(colors) else colors[i]
        att.data[i].color = (c[0], c[1], c[2], 1.0)
    me.color_attributes.active_color = att
    me.color_attributes.render_color_index = list(me.color_attributes).index(att)


def get_color(ob, name='Col'):
    att = ob.data.color_attributes.get(name)
    return [tuple(d.color[:3]) for d in att.data] if att else [(1, 1, 1)] * len(ob.data.vertices)


def set_float(ob, name, values):
    """per-vertex float attribute; names starting with "_" are exported as custom glTF attributes"""
    me = ob.data
    att = me.attributes.get(name) or me.attributes.new(name, 'FLOAT', 'POINT')
    for i, v in enumerate(me.vertices):
        att.data[i].value = values(i, v) if callable(values) else values[i]


def bvh_of(objs):
    """one BVH over the evaluated meshes of objs (world space)"""
    verts, polys, base = [], [], 0
    dg = bpy.context.evaluated_depsgraph_get()
    for ob in objs:
        me = ob.evaluated_get(dg).to_mesh()
        mw = ob.matrix_world
        verts += [mw @ v.co for v in me.vertices]
        polys += [[base + i for i in p.vertices] for p in me.polygons]
        base += len(me.vertices)
    return BVHTree.FromPolygons(verts, polys)


def _hemisphere(n, k):
    """k directions over the hemisphere around n (cosine-weighted, golden spiral)"""
    t = Vector((1, 0, 0)) if abs(n.x) < 0.9 else Vector((0, 1, 0))
    u = n.cross(t).normalized()
    w = n.cross(u)
    out = []
    for i in range(k):
        r = math.sqrt((i + 0.5) / k)
        a = i * 2.399963
        out.append((u * (r * math.cos(a)) + w * (r * math.sin(a)) + n * math.sqrt(max(0.0, 1 - r * r))).normalized())
    return out


def ambient_occlusion(ob, blockers=None, rays=24, dist=2.0, ground=0.0, bias=0.01):
    """per-vertex sky visibility in 0..1: rays over the hemisphere, blocked by the meshes within dist and by the
    ground plane z = ground (None: no ground)"""
    tree = bvh_of(blockers or [ob])
    mw = ob.matrix_world
    out = []
    for v in ob.data.vertices:
        p, n = mw @ v.co, (mw.to_3x3() @ v.normal).normalized()
        o, hit = p + n * bias, 0.0
        for d in _hemisphere(n, rays):
            h = tree.ray_cast(o, d, dist)
            if h[0] is not None:
                hit += 1.0 - h[3] / dist * 0.5          # near blockers count more
            elif ground is not None and d.z < -1e-3 and (o.z - ground) / -d.z < dist:
                hit += 1.0 - (o.z - ground) / -d.z / dist * 0.5
        out.append(max(0.0, min(1.0, 1.0 - hit / rays)))
    return out


def curvature(ob, rings=1):
    """per-vertex convexity: > 0 on ridges and corners, < 0 in creases (mean of the neighbours' drop below the
    tangent plane, relative to their distance)"""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.verts.ensure_lookup_table()
    out = []
    for v in bm.verts:
        s, k = 0.0, 0
        for e in v.link_edges:
            d = e.other_vert(v).co - v.co
            if d.length > 1e-9:
                s -= v.normal.dot(d) / d.length
                k += 1
        out.append(s / k if k else 0.0)
    for _ in range(rings):   # one smoothing pass per ring
        sm = []
        for v in bm.verts:
            nb = [out[e.other_vert(v).index] for e in v.link_edges]
            sm.append((out[v.index] * 2 + sum(nb)) / (2 + len(nb)) if nb else out[v.index])
        out = sm
    bm.free()
    return out


def decimated(ob, ratio, name):
    """a lighter copy for a LOD level: edge collapse to `ratio` of the triangles, attributes interpolated"""
    c = duplicate(ob, name)
    modifier(c, 'DECIMATE', ratio=ratio, use_collapse_triangulate=True)
    apply_modifiers(c)
    return c


def tri_count(ob):
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)


def ground(ob, sink=0.0):
    """move the mesh so its lowest point sits `sink` below z = 0 and its footprint is centred on the origin"""
    me = ob.data
    zs = [v.co.z for v in me.vertices]
    lo = min(zs)
    low = [v.co for v in me.vertices if v.co.z < lo + (max(zs) - lo) * 0.25]
    cx, cy = sum(v.x for v in low) / len(low), sum(v.y for v in low) / len(low)
    me.transform(Matrix.Translation((-cx, -cy, -lo - sink)))


def export_glb(path, objs):
    for o in bpy.context.scene.objects:
        o.select_set(o in objs)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=True, export_apply=True, export_yup=True,
                              export_attributes=True, export_extras=True, export_normals=True, export_texcoords=True,
                              export_tangents=False, export_materials='EXPORT', export_vertex_color='ACTIVE',
                              export_all_vertex_colors=False, export_active_vertex_color_when_no_material=True,
                              export_animations=False, export_skins=False, export_morph=False, export_cameras=False, export_lights=False)
    print(f'exported {path}: {len(objs)} meshes, {sum(tri_count(o) for o in objs)} triangles')


def preview(path, objs, cols=4, size=(1600, 1000), sun=(0.95, 0.6), elev=18, turn=25):
    """render a contact sheet of objs with their vertex colours (EEVEE, orthographic), for looking at shapes while
    authoring: each stands on the floor in its own cell, lit by a sun from the upper left and a soft sky"""
    sc = bpy.context.scene
    hidden = [o for o in sc.objects if not o.hide_render]
    for o in hidden:
        o.hide_render = True
    shown = [duplicate(o, o.name + '.view') for o in objs]
    for o in shown:
        o.hide_render = False
    cell = max(max(o.dimensions.x, o.dimensions.y) for o in objs) * 1.25
    top = max(o.dimensions.z for o in objs)
    for i, o in enumerate(shown):
        zs = [v.co.z for v in o.data.vertices]
        o.location = ((i % cols) * cell, -(i // cols) * cell, -min(zs))
        vm = bpy.data.materials.new('view')
        vm.use_nodes = True
        nt = vm.node_tree
        att = nt.nodes.new('ShaderNodeVertexColor')
        att.layer_name = 'Col'
        bsdf = nt.nodes['Principled BSDF']
        base = o.data.materials[0].node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value[:] if o.data.materials else (1, 1, 1, 1)
        mul = nt.nodes.new('ShaderNodeVectorMath')
        mul.operation = 'MULTIPLY'
        mul.inputs[1].default_value = (base[0] * 0.6, base[1] * 0.6, base[2] * 0.6)
        nt.links.new(att.outputs['Color'], mul.inputs[0])
        nt.links.new(mul.outputs['Vector'], bsdf.inputs['Base Color'])
        bsdf.inputs['Roughness'].default_value = 1.0
        bsdf.inputs['Specular IOR Level'].default_value = 0.0
        o.data.materials.clear()
        o.data.materials.append(vm)
    rows = (len(shown) + cols - 1) // cols
    ncol = min(cols, len(shown))
    cx, cy = (ncol - 1) * cell / 2, -(rows - 1) * cell / 2
    bpy.ops.mesh.primitive_plane_add(size=cell * (ncol + rows + 8), location=(cx, cy, 0))
    floor = bpy.context.object
    fm = bpy.data.materials.new('floor')
    fm.use_nodes = True
    fm.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.2, 0.33, 0.1, 1)
    fm.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = 1.0
    floor.data.materials.append(fm)
    bpy.ops.object.light_add(type='SUN', rotation=(sun[0], 0, sun[1]))
    L = bpy.context.object
    L.data.energy = 2.6
    L.data.angle = 0.03
    sc.world = bpy.data.worlds.new('w')
    sc.world.use_nodes = True
    sc.world.node_tree.nodes['Background'].inputs['Color'].default_value = (0.5, 0.65, 0.9, 1)
    sc.world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.5
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.type = 'ORTHO'
    e, t = math.radians(elev), math.radians(turn)
    w = ncol * cell * 1.02
    h = (rows * cell * math.sin(e) + top * math.cos(e)) * 1.15 + cell * 0.2
    cam.data.ortho_scale = max(w, h * size[0] / size[1])
    d = cell * (cols + rows) * 3
    tgt = Vector((cx, cy, top * 0.45))
    cam.location = tgt + Vector((math.sin(t) * math.cos(e), -math.cos(t) * math.cos(e), math.sin(e))) * d
    cam.rotation_euler = (tgt - cam.location).to_track_quat('-Z', 'Y').to_euler()
    cam.data.clip_end = d * 3
    sc.render.engine = 'BLENDER_EEVEE_NEXT'
    sc.render.resolution_x, sc.render.resolution_y = size
    sc.view_settings.view_transform = 'Standard'
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    for o in shown + [floor, L, cam]:
        bpy.data.objects.remove(o, do_unlink=True)
    for o in hidden:
        o.hide_render = False
