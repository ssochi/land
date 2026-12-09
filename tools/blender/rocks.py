# Rocks, built the way Breath of the Wild's are (refs: Zelda Wiki "BotW Boulder Model", "TotK Rock Model"): a
# low-poly polyhedron of a couple of dozen broad planar cuts with slightly softened edges; bigger formations are
# piles of such blocks. The surface detail is the prop shader's rock texture; the mesh carries shape and shading.
#   rock.boulder  ~1.6 m: one block, often with a smaller stone or two against it
#   rock.cliff    7–10 m crags of bedded blocks, stepping back as they rise, rubble at the foot
#   rock.pebble   river stones: one block with wide, round chamfers
# Vertex colours: white × sky occlusion × a darker foot, chamfers a little lighter (material "rock": the shader
# lays the rock texture and the scene's rock tint over them and grows moss on what faces up).
#
#   blender -b -P tools/blender/rocks.py -- assets/rocks.glb [preview.png]
import bpy, bmesh, math, random, sys, os
from mathutils import Vector, Matrix, noise
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import lib


def block(R, size, n=12, bevel=0.06, segs=2, squash=0.0, boxy=0.0):
    """one stone: the convex hull of n points on a bumpy ellipsoid (broad planar cuts), coplanar hull triangles
    merged into faces, the edges between faces chamfered by `bevel` × its size (segs 0: left sharp)"""
    bm = bmesh.new()
    for k in range(n):
        # even-ish directions (golden spiral) jittered, radius varied: faces of mixed size, no sliver cuts
        z = 1 - 2 * (k + 0.5) / n
        a = k * 2.399963 + R.uniform(-0.5, 0.5)
        z = max(-1, min(1, z + R.uniform(-0.25, 0.25)))
        r = math.sqrt(max(0.0, 1 - z * z))
        rad = R.uniform(0.74, 1.0)
        p = Vector((r * math.cos(a), r * math.sin(a), z))
        if boxy:                                   # toward a box: flat top, upright sides (a quarried, bedded block)
            p = p.lerp(p / max(abs(p.x), abs(p.y), abs(p.z)), boxy)
        p *= rad
        if squash and p.z < -0.2:
            p.z *= 1 - squash                      # flatter underside: the stone sits, it does not balance
        bm.verts.new((p.x * size[0], p.y * size[1], p.z * size[2]))
    bmesh.ops.convex_hull(bm, input=bm.verts)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(7), verts=bm.verts, edges=bm.edges)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if segs:
        w = bevel * min(size)
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=w, offset_type='OFFSET', segments=segs, profile=0.5, affect='EDGES', clamp_overlap=True)
    return bm


def assemble(R, name, pieces, lod, mat):
    """pieces: [(size, location, euler, n, bevel)] → one object; lod 0 chamfers with 2 segments, 1 with one, 2 not at
    all (the same stones at every level: only the edge treatment gets lighter)"""
    objs = []
    for k, piece in enumerate(pieces):
        size, loc, rot, n, bevel = piece[:5]
        boxy = piece[5] if len(piece) > 5 else 0.0
        Rk = random.Random(R.random() * 1e9)
        ob = lib.new_object(f'piece{k}', block(Rk, size, n=n, bevel=bevel, segs=[2, 1, 0][lod], squash=0.0 if boxy else 0.35, boxy=boxy), mat)
        ob.location, ob.rotation_euler = loc, rot
        objs.append(ob)
    ob = lib.join(objs, name) if len(objs) > 1 else objs[0]
    ob.name = ob.data.name = name
    lib.select(ob)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return ob


def shade(ob, ao_dist, top=0.0):
    """vertex colours: sky occlusion (the ground and the other stones of the pile count), a damp darker foot, and
    the chamfers a little lighter than the faces (worn edges catch the light)"""
    ao = lib.ambient_occlusion(ob, rays=40, dist=ao_dist, ground=0.0)
    cv = lib.curvature(ob, rings=0)
    lo = min(v.co.z for v in ob.data.vertices)
    hi = max(v.co.z for v in ob.data.vertices)

    def col(i, v):
        a = 0.5 + 0.5 * ao[i] ** 0.9
        k = 1.0 + max(-0.25, min(0.14, cv[i] * 0.5))
        g = 0.84 + 0.16 * min(1.0, (v.co.z - lo) / max(0.3, (hi - lo) * 0.3))
        s = min(1.0, a * k * g)
        return (s, s, s)
    lib.set_color(ob, col)


def finish(ob, sink):
    lib.ground(ob, sink)
    me = ob.data
    for p in me.polygons:
        p.use_smooth = True
    # faces stay flat, the chamfers round the turn: normals weighted by face area (the mid-poly look)
    lib.modifier(ob, 'WEIGHTED_NORMAL', keep_sharp=False, weight=80, mode='FACE_AREA')
    lib.modifier(ob, 'TRIANGULATE', keep_custom_normals=True)
    lib.apply_modifiers(ob)
    return ob


ROCK = None


def boulder(seed, i, lod):
    R = random.Random(seed)
    w = R.uniform(0.8, 1.05)
    main = ((w, w * R.uniform(0.72, 0.95), w * R.uniform(0.55, 0.8)), (0, 0, 0), (R.uniform(-0.2, 0.2), R.uniform(-0.2, 0.2), R.uniform(0, 6.28)), R.randint(12, 16), 0.09)
    pieces = [main]
    for _ in range(R.choice([0, 1, 1, 2])):          # a smaller stone or two leaning against it
        a, s = R.uniform(0, 6.28), w * R.uniform(0.32, 0.5)
        pieces.append(((s, s * R.uniform(0.7, 1), s * R.uniform(0.55, 0.8)), (math.cos(a) * w * 0.85, math.sin(a) * w * 0.8, -main[0][2] * 0.5 + s * 0.3), (R.uniform(-0.4, 0.4), R.uniform(-0.4, 0.4), R.uniform(0, 6.28)), R.randint(9, 12), 0.1))
    ob = assemble(R, f'rock.boulder.{i}.lod{lod}', pieces, lod, ROCK)
    finish(ob, 0.1)
    shade(ob, ao_dist=1.0)
    return ob


def pebble(seed, i, lod):
    R = random.Random(seed)
    w = 0.26
    ob = assemble(R, f'rock.pebble.{i}.lod{lod}', [((w, w * R.uniform(0.7, 0.9), w * R.uniform(0.4, 0.55)), (0, 0, 0), (0, 0, R.uniform(0, 6.28)), 14, 0.3)], min(lod + 1, 2) if lod else 0, ROCK)
    finish(ob, 0.03)
    shade(ob, ao_dist=0.3)
    return ob


def outcrop(seed, i, lod):
    """a crag: one rock mass, not a pile — a few tall prisms of bedded stone standing against each other, of
    different heights, all dipping the same way, sunk well into one another; fallen blocks at the foot
    (refs: the grey slabs of BotW's Dueling Peaks foothills, Hateno's limestone bluffs)"""
    R = random.Random(seed)
    W, H = R.uniform(3.0, 4.2), R.uniform(7.0, 10.5)
    dip = (R.uniform(-0.12, 0.12), R.uniform(-0.12, 0.12))
    pieces = [((W, W * R.uniform(0.75, 0.95), H * 0.5), (0, 0, H * 0.5), (dip[0], dip[1], R.uniform(0, 6.28)), R.randint(16, 20), 0.08, 0.55)]
    a0 = R.uniform(0, 6.28)
    nb = R.randint(3, 4)
    for b in range(nb):
        a = a0 + b / nb * 6.28 + R.uniform(-0.3, 0.3)
        h = H * R.uniform(0.35, 0.82)
        w = W * R.uniform(0.6, 0.9)
        r = W * R.uniform(0.55, 0.8)
        pieces.append(((w, w * R.uniform(0.7, 0.95), h * 0.5), (math.cos(a) * r, math.sin(a) * r, h * 0.5),
                       (dip[0] + R.uniform(-0.05, 0.05), dip[1] + R.uniform(-0.05, 0.05), R.uniform(0, 6.28)), R.randint(14, 18), 0.08, 0.5))
    for _ in range(R.randint(2, 4)):
        a, sz = R.uniform(0, 6.28), R.uniform(0.6, 1.2)
        pieces.append(((sz, sz * R.uniform(0.7, 1), sz * R.uniform(0.5, 0.75)), (math.cos(a) * W * 1.5, math.sin(a) * W * 1.45, sz * 0.3), (R.uniform(-0.4, 0.4), R.uniform(-0.4, 0.4), R.uniform(0, 6.28)), R.randint(9, 12), 0.1))
    ob = assemble(R, f'rock.cliff.{i}.lod{lod}', pieces, lod, ROCK)
    finish(ob, 0.6)
    shade(ob, ao_dist=4.0)
    return ob


def main():
    global ROCK
    args = lib.argv()
    out = args[0] if args else 'assets/rocks.glb'
    lib.reset()
    ROCK = lib.material('rock', lib.srgb('#7b7266'))   # warm grey; the scene's rock tint (m.env rock) multiplies it
    objs, firsts = [], {}
    for name, fn, seeds, levels in (('boulder', boulder, [11, 23, 37, 41], 3), ('cliff', outcrop, [5, 17, 29, 43], 3), ('pebble', pebble, [3, 8, 13], 1)):
        for i, s in enumerate(seeds):
            made = [fn(s, i, l) for l in range(levels)]
            objs += made
            firsts.setdefault(name, []).append(made[0])
            print(name, i, [lib.tri_count(o) for o in made], flush=True)
    lib.export_glb(out, objs)
    if len(args) > 1:
        for tag, group in firsts.items():
            lib.preview(args[1].replace('.png', f'_{tag}.png'), group, cols=4, size=(1600, 640))


main()
