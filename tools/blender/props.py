# Village props, each after a reference (Zelda Wiki unless noted):
#   barrel      "BotW Barrel Model 2", "TotK Barrel Model 2": bulging staves of uneven height, three riveted iron hoops
#   crate       "TotK Wooden Box Model 2/4": plank faces in a batten frame with a diagonal brace, metal corner clips
#   cart        "TotK Wagon Model 2": a flat plank bed, slatted side rails, four spoked wheels on square axles, a drawbar
#   well        "TotK Hateno Village North/West Well Exterior": a ring of big rough stones, two posts with braces
#               carrying a single-pitch plank roof
#   lantern     "BotW Lantern Model 3": a leaning pole with a cross arm and two hanging lanterns, staked at the foot
#   signpost    "BotW Sign Model 2/3": arrow boards nailed to a post; a framed shop board on two posts
#   fence.wood  "BotW Hateno Pasture House Exterior": log posts with two log rails
#   fence.stone a dry-stone wall of blocks like the rocks pack's
#   haybale, woodpile, stall: no game model found; a tied straw bale and a stook, split logs stacked between stakes,
#               a plank counter under a striped awning on four poles
# Parts are chamfered boxes, cylinders and lathes (lib.Kit): wood shows the wood texture's grain along each part
# (material "wood"), iron and cloth are plain vertex colour ("color"), stone is "rock". Level 1 drops the chamfers
# and the small parts. Colliders, lights and smoke points travel as custom properties.
#
#   blender -b -P tools/blender/props.py -- assets/props.glb [preview.png]
import bpy, bmesh, math, random, sys, os
from mathutils import Vector, Matrix, noise
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import lib
from lib import Kit, bm_box, bm_cyl, bm_lathe, at, along, srgb

WOOD, WOOD_D, WOOD_PALE, WOOD_GREY = srgb('#b38d5c'), srgb('#6e5440'), srgb('#cdb893'), srgb('#8d7d6d')
IRON, STRAW, ROPE, STONE = srgb('#3e3d42'), srgb('#d9bd6a'), srgb('#7a6648'), srgb('#9a9184')
M = {}


def mats():
    for n in ('wood', 'color', 'rock', 'thatch', 'lamp'):
        M[n] = lib.material(n)


def log(kit, a, b, r, color, n=7, taper=1.0, **kw):
    """a round log from a to b (a little irregular: each end ring nudged)"""
    L = (Vector(b) - Vector(a)).length
    bm = bm_cyl(r, r * taper, L, n)
    for v in bm.verts:
        v.co.x += kit.R.uniform(-0.1, 0.1) * r
        v.co.y += kit.R.uniform(-0.1, 0.1) * r
    m = along(a, b) @ Matrix.Rotation(math.pi / 2, 4, 'Y')      # the cylinder's z onto the beam's x
    return kit.add(bm, M['wood'], color, m, uv='grain', **kw)


def beam(kit, a, b, w, h, color, bevel=0.012, up=(0, 0, 1), **kw):
    L = (Vector(b) - Vector(a)).length
    return kit.add(bm_box(L, w, h), M['wood'], color, along(a, b, up), bevel=bevel, **kw)


def barrel(seed, i, lod):
    R = random.Random(seed)
    kit = Kit(R, lod)
    h, n = 0.95, 14
    r0, r1 = 0.3, 0.375
    rad = lambda z: r0 + (r1 - r0) * math.sin(math.pi * max(0.0, min(1.0, z / h))) ** 0.9
    open_top = (i == 1)
    kit.add(bm_cyl(r0 - 0.035, r0 - 0.035, h - 0.1, 10), M['color'], srgb('#2a2018'), at(z=h / 2), tone=0, uv=None)   # the dark inside, behind the gaps
    for k in range(n):
        a0 = k / n * math.tau
        da = math.tau / n * 0.95
        top = h + R.uniform(-0.012, 0.012) + (R.choice([0, 0, 0.08, 0.16, 0.24]) * R.uniform(0.6, 1.0) if open_top else 0)
        off = R.uniform(-0.006, 0.006)
        bm = bmesh.new()
        rings = []
        zs = [0.0, h * 0.3, h * 0.7, top] if lod == 0 else [0.0, h * 0.5, top]
        for z in zs:
            ro, ri = rad(z) + off, rad(z) + off - 0.03
            rings.append([bm.verts.new((r * math.cos(a0 + s * da / 2), r * math.sin(a0 + s * da / 2), z)) for (r, s) in ((ro, -1), (ro, 1), (ri, 1), (ri, -1))])
        if open_top and top > h + 0.05:                       # a splintered end: the stave's top corners at different heights
            rings[-1][0].co.z -= R.uniform(0.0, 0.12)
            rings[-1][2].co.z -= R.uniform(0.0, 0.1)
        for a, b in zip(rings, rings[1:]):
            for j in range(4):
                bm.faces.new((a[j], a[(j + 1) % 4], b[(j + 1) % 4], b[j]))
        bm.faces.new(rings[0][::-1])
        bm.faces.new(rings[-1])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        kit.add(bm, M['wood'], WOOD, None, tone=0.14)
    if not open_top:
        kit.add(bm_cyl(rad(h - 0.05) - 0.028, rad(h - 0.05) - 0.028, 0.03, n), M['wood'], WOOD, at(z=h - 0.055), uv='box', tone=0.05)
    for z in (0.13, 0.475, 0.82):
        r = rad(z) + 0.007
        kit.add(bm_lathe([(r, z - 0.03), (r + 0.012, z - 0.03), (r + 0.012, z + 0.03), (r, z + 0.03)], n * 2, closed=True), M['color'], IRON, None, tone=0.05, uv=None)
        for k in range(0, n, 2):
            a = (k + 0.5) / n * math.tau
            kit.add(bm_cyl(0.012, 0.008, 0.012, 6), M['color'], IRON, at(math.cos(a) * (r + 0.014), math.sin(a) * (r + 0.014), z, rz=a, ry=math.pi / 2), tone=0, uv=None, detail=True)
    return kit.finish(f'barrel.{i}.lod{lod}', extras=dict(colliders=[0, 0, 0.4]))


def crate(seed, i, lod):
    R = random.Random(seed)
    kit = Kit(R, lod)
    s = [0.9, 0.78, 0.95][i]
    hgt = s * [1.0, 1.0, 0.72][i]
    wood = [WOOD_PALE, WOOD, WOOD_PALE][i]
    t = 0.025
    kit.add(bm_box(s - 0.06, s - 0.06, hgt - 0.06), M['color'], srgb('#2c231b'), at(z=hgt / 2), tone=0, uv=None)
    nb = 4
    for f in range(4):                                         # four sides: horizontal planks in a batten frame
        rz = f * math.pi / 2
        face = at(rz=rz) @ at(y=-(s / 2 - t / 2))
        bh = (hgt - 0.01) / nb
        for b in range(nb):
            kit.add(bm_box(s - 0.02, t, bh - 0.008), M['wood'], wood, face @ at(z=bh * (b + 0.5) + 0.005), tone=0.1)
        out = face @ at(y=-t)
        for sx in (-1, 1):
            kit.add(bm_box(0.08, t, hgt), M['wood'], wood, out @ at(x=sx * (s / 2 - 0.04), z=hgt / 2), bevel=0.005)
        for z in (0.04, hgt - 0.04):
            kit.add(bm_box(s - 0.16, t, 0.08), M['wood'], wood, out @ at(z=z), bevel=0.005)
        if f % 2 == 0:                                         # the diagonal brace
            L = math.hypot(s - 0.16, hgt - 0.16)
            kit.add(bm_box(L, t, 0.075), M['wood'], wood, out @ at(z=hgt / 2, ry=-math.atan2(hgt - 0.16, s - 0.16) * (1 if f == 0 else -1)), bevel=0.005, tone=0.1)
    for b in range(nb):                                        # lid
        bw = (s - 0.01) / nb
        kit.add(bm_box(bw - 0.008, s - 0.02, t), M['wood'], wood, at(x=-s / 2 + bw * (b + 0.5), z=hgt - t / 2), tone=0.1)
    for sx in (-1, 1):
        for sy in (-1, 1):                                     # metal clips over the top corners
            kit.add(bm_box(0.11, 0.05, 0.012), M['color'], IRON, at(sx * (s / 2 - 0.05), sy * (s / 2 - 0.02), hgt + 0.004), tone=0.05, uv=None, detail=True)
            kit.add(bm_box(0.11, 0.012, 0.07), M['color'], IRON, at(sx * (s / 2 - 0.05), sy * (s / 2 + 0.03), hgt - 0.03), tone=0.05, uv=None, detail=True)
    return kit.finish(f'crate.{i}.lod{lod}', extras=dict(colliders=[0, 0, s * 0.7]))


def wheel(kit, c, r, axis_y=1):
    """a spoked cart wheel in the x–z plane at c: felloes, an iron tyre, eight spokes, a hub"""
    m = at(*c) @ Matrix.Rotation(math.pi / 2, 4, 'X')
    kit.add(bm_lathe([(r - 0.07, -0.03), (r, -0.03), (r, 0.03), (r - 0.07, 0.03)], 16, closed=True), M['wood'], WOOD_GREY, m, uv='box', tone=0.05)
    kit.add(bm_lathe([(r, -0.034), (r + 0.012, -0.034), (r + 0.012, 0.034), (r, 0.034)], 16, closed=True), M['color'], IRON, m, uv=None, tone=0.03)
    kit.add(bm_cyl(0.085, 0.07, 0.16, 8), M['wood'], WOOD_D, m, bevel=0.008, uv='box')
    for k in range(8):
        a = k / 8 * math.tau + 0.2
        kit.add(bm_box(r - 0.12, 0.035, 0.03), M['wood'], WOOD_GREY, m @ at(rz=a) @ at(x=(r - 0.07 + 0.07) / 2 + 0.02))


def cart(seed, i, lod):
    R = random.Random(seed)
    kit = Kit(R, lod)
    L, W, zb, r = 2.3, 1.15, 0.66, 0.38
    for b in range(5):                                         # bed planks, lengthwise
        w = W / 5
        beam(kit, (-L / 2, -W / 2 + w * (b + 0.5), zb), (L / 2 + R.uniform(-0.02, 0.02), -W / 2 + w * (b + 0.5), zb), w - 0.008, 0.045, WOOD_GREY, tone=0.1)
    for sy in (-1, 1):                                         # the frame under the bed and the slatted side rails
        beam(kit, (-L / 2 + 0.05, sy * (W / 2 - 0.12), zb - 0.075), (L / 2 - 0.05, sy * (W / 2 - 0.12), zb - 0.075), 0.09, 0.1, WOOD_D)
        if i == 1 and sy > 0:
            continue                                           # the second cart has lost a side
        for x in (-L / 2 + 0.1, 0.0, L / 2 - 0.1):
            beam(kit, (x, sy * (W / 2 - 0.035), zb), (x, sy * (W / 2 - 0.035), zb + 0.42), 0.06, 0.06, WOOD_D)
        beam(kit, (-L / 2 + 0.04, sy * (W / 2 - 0.035), zb + 0.4), (L / 2 - 0.04, sy * (W / 2 - 0.035), zb + 0.4), 0.05, 0.07, WOOD_D)
        beam(kit, (-L / 2 + 0.06, sy * (W / 2 - 0.03), zb + 0.2), (L / 2 - 0.06, sy * (W / 2 - 0.03), zb + 0.2), 0.025, 0.16, WOOD_GREY, tone=0.1)
    beam(kit, (-L / 2 + 0.03, -W / 2 + 0.05, zb + 0.2), (-L / 2 + 0.03, W / 2 - 0.05, zb + 0.2), 0.03, 0.36, WOOD_GREY)      # tailboard
    for x in (-0.72, 0.72):
        beam(kit, (x, -W / 2 - 0.16, r), (x, W / 2 + 0.16, r), 0.1, 0.1, WOOD_D)
        beam(kit, (x, -W / 2 + 0.1, r + 0.1), (x, W / 2 - 0.1, r + 0.1), 0.14, 0.12, WOOD_D)
        for sy in (-1, 1):
            wheel(kit, (x, sy * (W / 2 + 0.1), r), r)
    tip = (L / 2 + 1.45, 0, 0.07)                              # drawbar down to the ground, with its crossbar
    beam(kit, (L / 2 - 0.3, 0, zb - 0.1), tip, 0.08, 0.08, WOOD_D)
    beam(kit, (tip[0] - 0.12, -0.42, 0.1), (tip[0] - 0.12, 0.42, 0.1), 0.06, 0.06, WOOD_D)
    return kit.finish(f'cart.{i}.lod{lod}', ao_dist=0.8, extras=dict(colliders=[-0.6, 0, 0.75, 0.6, 0, 0.75, 1.9, 0, 0.3]))


def stone_ring(kit, r_in, r_out, h, n, color):
    """a kerb of big rough stones round a shaft: wedges of uneven width and height, their corners knocked about"""
    R = kit.R
    cuts = sorted(R.uniform(0, 1) for _ in range(n))
    cuts = [(k + 0.5 * (c - 0.5)) / n * math.tau for k, c in enumerate(cuts)]          # uneven joints
    for k in range(n):
        a0, a1 = cuts[k], cuts[(k + 1) % n] + (math.tau if k == n - 1 else 0)
        a, w = (a0 + a1) / 2, (a1 - a0) * (r_in + r_out) / 2
        d, hh = r_out - r_in + R.uniform(-0.04, 0.08), h * R.uniform(0.82, 1.1)
        bm = bm_box(d, w * 1.05, hh)
        for v in bm.verts:                                     # wedge: wider outside, each corner out of true
            v.co.y *= 1 + 0.24 * (v.co.x / d)
            v.co += Vector((R.uniform(-1, 1), R.uniform(-1, 1), R.uniform(-1, 1) * 0.6)) * 0.05
            if v.co.z > 0:
                v.co.x *= 0.9
        kit.add(bm, M['rock'], color, at(rz=a) @ at(x=(r_in + r_out) / 2 + R.uniform(-0.03, 0.03), z=hh / 2 - 0.05), bevel=0.07, tone=0.14, uv=None)


def well(seed, i, lod):
    R = random.Random(seed)
    kit = Kit(R, lod)
    stone_ring(kit, 0.62, 1.0, 0.72, 7 + i, STONE)
    kit.add(bm_cyl(0.66, 0.66, 0.02, 14), M['color'], srgb('#16262c'), at(z=0.3), tone=0, uv=None)                # the dark water down the shaft
    py, ph, pitch = -0.82, 2.55, math.radians(20)
    for sx in (-1, 1):
        beam(kit, (sx * 0.98, py, -0.1), (sx * 0.98 + R.uniform(-0.03, 0.03), py, ph), 0.14, 0.14, WOOD_D, bevel=0.015)
        # rafter running forward and down from the post head, and a brace from the post up to it
        a, b = Vector((sx * 0.98, py - 0.55, ph + 0.2)), Vector((sx * 0.98, py + 2.0, ph + 0.2 - 2.55 * math.tan(pitch)))
        beam(kit, a, b, 0.1, 0.12, WOOD_D)
        beam(kit, (sx * 0.98, py, ph - 0.75), (sx * 0.98, py + 0.85, ph - 0.13), 0.08, 0.08, WOOD_D)
    beam(kit, (-1.1, py, ph - 0.04), (1.1, py, ph - 0.04), 0.1, 0.1, WOOD_D)
    nb = 7                                                     # roof boards, running down the slope
    for b in range(nb):
        x = -1.3 + 2.6 * (b + 0.5) / nb
        over = R.uniform(-0.05, 0.08)
        a, c = Vector((x, py - 0.75, ph + 0.34)), Vector((x, py + 2.15 + over, ph + 0.34 - (2.9 + over) * math.tan(pitch)))
        beam(kit, a, c, 2.6 / nb - 0.012, 0.035, WOOD_GREY, tone=0.12, up=(1, 0, 0))
    if i == 1:                                                 # a bucket on the rim
        kit.add(bm_cyl(0.13, 0.16, 0.26, 10), M['wood'], WOOD, at(0.55, 0.62, 0.9), uv='grain', detail=True)
    return kit.finish(f'well.{i}.lod{lod}', ao_dist=1.2, extras=dict(colliders=[0, 0, 1.25]))


def lantern(seed, i, lod):
    R = random.Random(seed)
    kit = Kit(R, lod)
    lean = 0.07
    top = Vector((lean * 3.3, 0, 3.3))
    log(kit, (0, 0, -0.3), top, 0.07, WOOD_D, n=7, taper=0.8)
    for s in (-1, 1):                                          # stakes propping the foot
        log(kit, (s * 0.5, s * 0.16, -0.1), (lean * 1.0, 0, 1.0), 0.04, WOOD_D, n=5)
    arm_z = 2.9
    a, b = Vector((lean * arm_z - 0.5, 0, arm_z - 0.05)), Vector((lean * arm_z + 0.55, 0, arm_z + 0.1))
    log(kit, a, b, 0.035, WOOD_D, n=6)
    lights = []
    for p in (a + Vector((0.08, 0, 0)), b - Vector((0.08, 0, 0))):
        c = p - Vector((0, 0, 0.42))
        kit.add(bm_box(0.012, 0.012, 0.25), M['color'], IRON, at(p.x, p.y, p.z - 0.13), tone=0, uv=None)
        kit.add(bm_box(0.17, 0.17, 0.24), M['lamp'], srgb('#ffd9a0'), at(*c), tone=0, uv=None)
        for sx in (-1, 1):
            for sy in (-1, 1):
                kit.add(bm_box(0.022, 0.022, 0.27), M['color'], IRON, at(c.x + sx * 0.09, c.y + sy * 0.09, c.z), tone=0, uv=None, detail=True)
        kit.add(bm_box(0.22, 0.22, 0.03), M['color'], IRON, at(c.x, c.y, c.z - 0.135), tone=0, uv=None)
        kit.add(bm_cyl(0.17, 0.03, 0.12, 4), M['color'], IRON, at(c.x, c.y, c.z + 0.18, rz=math.pi / 4), tone=0, uv=None)
        lights.append((c.x, c.y, c.z, 9))
    return kit.finish(f'lantern.{i}.lod{lod}', extras=dict(colliders=[0, 0, 0.2], lights=lib.engine_points(lights, 4)))


def signpost(seed, i, lod):
    R = random.Random(seed)
    kit = Kit(R, lod)
    if i == 2:                                                 # a shop board in a frame on two posts
        for sx in (-1, 1):
            beam(kit, (sx * 0.62, 0, -0.2), (sx * 0.62, 0, 1.25), 0.14, 0.1, WOOD_D, bevel=0.012)
        pts = [(-0.55, 0.3), (-0.4, 0.5), (0.4, 0.5), (0.55, 0.3), (0.55, -0.3), (0.4, -0.5), (-0.4, -0.5), (-0.55, -0.3)]
        bm = bmesh.new()
        f = [bm.verts.new((x, -0.025, 0.95 + z * 0.62)) for x, z in pts]
        bk = [bm.verts.new((x, 0.025, 0.95 + z * 0.62)) for x, z in pts]
        bm.faces.new(f)
        bm.faces.new(bk[::-1])
        for k in range(8):
            bm.faces.new((f[k], bk[k], bk[(k + 1) % 8], f[(k + 1) % 8]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        kit.add(bm, M['wood'], WOOD, None, bevel=0.008)
        beam(kit, (-0.55, 0, 0.5), (0.55, 0, 0.5), 0.05, 0.14, WOOD_D)
        return kit.finish(f'signpost.{i}.lod{lod}', extras=dict(colliders=[0, 0, 0.5]))
    lean = R.uniform(-0.04, 0.04)
    beam(kit, (0, 0, -0.25), (lean * 2.1, 0, 2.1), 0.1, 0.1, WOOD_D, bevel=0.012)
    for k in range(2 if i == 0 else 1):                        # arrow boards, pointing opposite ways
        z, d = 1.78 - k * 0.5, (1 if k == 0 else -1)
        bm = bmesh.new()
        pts = [(-0.38, 0.11), (0.25, 0.11), (0.42, 0.0), (0.25, -0.11), (-0.38, -0.11)]
        f = [bm.verts.new((x * d, -0.016, zz)) for x, zz in pts]
        bk = [bm.verts.new((x * d, 0.016, zz)) for x, zz in pts]
        bm.faces.new(f)
        bm.faces.new(bk[::-1])
        for j in range(5):
            bm.faces.new((f[j], bk[j], bk[(j + 1) % 5], f[(j + 1) % 5]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        kit.add(bm, M['wood'], WOOD, at(lean * z + d * 0.1, -0.066, z, ry=R.uniform(-0.06, 0.06)), bevel=0.006, tone=0.1)
    return kit.finish(f'signpost.{i}.lod{lod}', extras=dict(colliders=[0, 0, 0.15]))


def fence_wood(seed, i, lod):
    """one span along x from −1.2 to 1.2: the post at the start (the next span brings the end post), two log rails"""
    R = random.Random(seed)
    kit = Kit(R, lod)
    lean = R.uniform(-0.04, 0.04)
    log(kit, (-1.2, 0, -0.25), (-1.2 + lean, 0, 1.18 + R.uniform(-0.05, 0.06)), 0.075, WOOD_D, n=7, taper=0.85)
    for z in (0.42, 0.88):
        dz = R.uniform(-0.03, 0.03)
        log(kit, (-1.3, 0.09, z + dz), (1.24, 0.09, z - dz + R.uniform(-0.02, 0.02)), 0.055, WOOD, n=6, taper=R.uniform(0.75, 1.0), tone=0.12)
    return kit.finish(f'fence.wood.{i}.lod{lod}', extras=dict(colliders=[-1.2, 0, 0.18, -0.6, 0, 0.18, 0, 0, 0.18, 0.6, 0, 0.18]))


def fence_stone(seed, i, lod):
    R = random.Random(seed)
    kit = Kit(R, lod)
    y, row = 0.0, 0
    while y < 0.72:
        hh = R.uniform(0.2, 0.28)
        x = -1.2 + (row % 2) * 0.16
        while x < 1.2:
            sx = min(R.uniform(0.3, 0.55), 1.22 - x)
            bm = bm_box(sx, 0.5 - y * 0.18 + R.uniform(-0.04, 0.04), hh)
            for v in bm.verts:
                v.co += Vector((R.uniform(-1, 1), R.uniform(-1, 1), R.uniform(-1, 1))) * 0.022
            kit.add(bm, M['rock'], STONE, at(x + sx / 2, R.uniform(-0.03, 0.03), y + hh / 2, rz=R.uniform(-0.06, 0.06)), bevel=0.045, tone=0.14, uv=None)
            x += sx + 0.012
        y += hh + 0.008
        row += 1
    return kit.finish(f'fence.stone.{i}.lod{lod}', extras=dict(colliders=[-1.2, 0, 0.4, -0.4, 0, 0.4, 0.4, 0, 0.4]))


def haybale(seed, i, lod):
    R = random.Random(seed)
    kit = Kit(R, lod)
    if i == 0:                                                 # a tied rectangular bale
        bm = bm_box(1.15, 0.62, 0.5)
        bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=2, use_grid_fill=True)
        for v in bm.verts:
            v.co += v.co.normalized() * R.uniform(-0.02, 0.035)
        kit.add(bm, M['thatch'], STRAW, at(z=0.26), bevel=0.05, uv='box')
        for x in (-0.3, 0.3):
            kit.add(bm_lathe([(0, 0)], 4) if False else bm_box(0.025, 0.66, 0.54), M['color'], ROPE, at(x, 0, 0.26), tone=0.05, uv=None)
        col = [-0.3, 0, 0.5, 0.3, 0, 0.5]
    else:                                                      # a stook: a rounded stack with a pole through it
        prof = [(0.02, 2.0), (0.35, 1.8), (0.75, 1.3), (0.95, 0.7), (0.98, 0.25), (0.9, -0.05)]
        bm = bm_lathe(prof, 14)
        for v in bm.verts:
            v.co += Vector((v.co.x, v.co.y, 0)).normalized() * R.uniform(-0.05, 0.06) if v.co.z < 1.9 else Vector()
        kit.add(bm, M['thatch'], STRAW, None, uv='box', smooth=True)
        log(kit, (0, 0, 1.7), (0.04, 0, 2.45), 0.04, WOOD_D, n=5)
        col = [0, 0, 1.0]
    return kit.finish(f'haybale.{i}.lod{lod}', ao_dist=0.8, extras=dict(colliders=col))


def woodpile(seed, i, lod):
    R = random.Random(seed)
    kit = Kit(R, lod)
    L = 0.85
    cut = srgb('#d8bf94')
    for sx in (-1, 1):
        for sy in (-1, 1):
            log(kit, (sx * 0.72, sy * (L / 2 - 0.12), -0.15), (sx * 0.72, sy * (L / 2 - 0.12), 0.95), 0.04, WOOD_D, n=5)
    rows = 4 if i == 0 else 3
    for row in range(rows):
        r = 0.105
        n = int((1.36 - (row % 2) * r) / (2 * r))
        for k in range(n):
            x = -0.66 + (row % 2) * r + r + k * 2 * r + R.uniform(-0.01, 0.01)
            rr = r * R.uniform(0.82, 1.0)
            y0 = R.uniform(-0.05, 0.05)
            bm = bm_cyl(rr, rr * R.uniform(0.85, 1.0), L * R.uniform(0.9, 1.0), 7)

            def colour(idx, v, rr=rr):
                end = abs(v.co.z) > L * 0.35 and math.hypot(v.co.x, v.co.y) < rr * 0.5
                return cut if end else tuple(c * 0.9 for c in WOOD_D)
            kit.add(bm, M['wood'], WOOD_D, at(x, y0, rr + row * 2 * r * 0.88, rx=math.pi / 2, rz=0), uv='grain', tone=0.12)
    return kit.finish(f'woodpile.{i}.lod{lod}', extras=dict(colliders=[-0.4, 0, 0.6, 0.4, 0, 0.6]))


def stall(seed, i, lod):
    R = random.Random(seed)
    kit = Kit(R, lod)
    W, D = 2.4, 1.5
    stripe = [srgb('#c94f3f'), srgb('#3f6fa8'), srgb('#d8a53a'), srgb('#4f8a56')][i]
    white = srgb('#efe6d2')
    for sx in (-1, 1):
        for sy, hgt in ((-1, 2.05), (1, 2.5)):
            log(kit, (sx * W / 2, sy * D / 2, -0.2), (sx * W / 2, sy * D / 2, hgt), 0.05, WOOD_D, n=6)
    # counter: a plank top on a boarded front
    for b in range(3):
        beam(kit, (-W / 2 + 0.1, -D / 2 + 0.16 + b * 0.19, 0.92), (W / 2 - 0.1, -D / 2 + 0.16 + b * 0.19, 0.92), 0.18, 0.04, WOOD, tone=0.1)
    for b in range(4):
        beam(kit, (-W / 2 + 0.12, -D / 2 + 0.1, 0.12 + b * 0.2), (W / 2 - 0.12, -D / 2 + 0.1, 0.12 + b * 0.2), 0.03, 0.19, WOOD_GREY, tone=0.1)
    # awning: cloth sagging between the front and back rails, striped, with a scalloped front edge
    nx, ny = 12, 6
    bm = bmesh.new()
    grid = []
    for iy in range(ny + 1):
        v = iy / ny
        row = []
        for ix in range(nx + 1):
            u = ix / nx
            x = (u - 0.5) * (W + 0.5)
            y = -D / 2 - 0.45 + v * (D + 0.75)
            z = 2.0 + v * 0.55 - 0.1 * math.sin(math.pi * v) - 0.05 * math.sin(math.pi * u) * (1 - v)
            if iy == 0:
                z -= 0.14 * abs(math.sin(u * math.pi * 6))            # scallops
            row.append(bm.verts.new((x, y, z)))
        grid.append(row)
    for iy in range(ny):
        for ix in range(nx):
            bm.faces.new((grid[iy][ix], grid[iy][ix + 1], grid[iy + 1][ix + 1], grid[iy + 1][ix]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    kit.add(bm, M['color'], lambda k, v: (stripe if int((v.co.x / (W + 0.5) + 0.5) * 6.999) % 2 == 0 else white), None, uv=None, tone=0, smooth=True)
    # produce in shallow crates on the counter
    fruit = [srgb('#c23b2e'), srgb('#e0a52e'), srgb('#6f9a3a'), srgb('#8a4f9a')]
    for c in range(3):
        cx = -0.75 + c * 0.75
        kit.add(bm_box(0.5, 0.36, 0.1), M['wood'], WOOD_PALE, at(cx, -D / 2 + 0.35, 1.0), bevel=0.006, detail=False)
        for k in range(7):
            kit.add(bm_lathe([(0.0, -0.07), (0.05, -0.05), (0.07, 0.0), (0.05, 0.05), (0.0, 0.07)], 6), M['color'], fruit[(c + i) % 4],
                    at(cx - 0.17 + (k % 4) * 0.115 + R.uniform(-0.01, 0.01), -D / 2 + 0.27 + (k // 4) * 0.14, 1.09 + R.uniform(0, 0.02)), uv=None, tone=0.15, detail=True)
    return kit.finish(f'stall.{i}.lod{lod}', ao_dist=1.0, extras=dict(colliders=[-1.0, 0, 0.7, 0, 0, 0.7, 1.0, 0, 0.7]))


PROPS = [('barrel', barrel, [11, 12, 13], 2), ('crate', crate, [21, 22, 23], 2), ('cart', cart, [31, 32], 2), ('well', well, [41, 42], 2),
         ('lantern', lantern, [51], 2), ('signpost', signpost, [61, 62, 63], 1), ('fence.wood', fence_wood, [71, 72, 73, 74], 2),
         ('fence.stone', fence_stone, [81, 82, 83], 1), ('haybale', haybale, [91, 92], 2), ('woodpile', woodpile, [101, 102], 2), ('stall', stall, [111, 112, 113, 114], 2)]


def main():
    args = lib.argv()
    out = args[0] if args else 'assets/props.glb'
    lib.reset()
    mats()
    objs, firsts = [], []
    only = os.environ.get('ONLY')
    for kind, fn, seeds, levels in PROPS:
        if only and kind not in only.split(','):
            continue
        for i, s in enumerate(seeds):
            made = [fn(s, i, l) for l in range(levels)]
            objs += made
            firsts.append(made[0])
            print(kind, i, [lib.tri_count(o) for o in made], flush=True)
    lib.export_glb(out, objs)
    if len(args) > 1:
        for k in range(0, len(firsts), 6):
            lib.preview(args[1].replace('.png', f'_{k // 6}.png'), firsts[k:k + 6], cols=6, size=(1800, 620))


main()
