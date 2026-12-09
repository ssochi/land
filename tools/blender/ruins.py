# Ruins, after BotW's (Zelda Wiki: "BotW Moor Garrison Ruins Korok", "BotW Sacred Ground Ruins Aerial Shot", "BotW
# Temple of Time Climbing"): grey-green ashlar in big blocks, laid in courses on a wider plinth, a moulded cap where
# the wall still stands to its full height; the top steps down block by block to where it fell; moss on every stone
# left open to the sky; fallen blocks half sunk in the ground at the foot.
#   ruin.wall    0 a long wall stepping down to one end · 1 a wall with an arched opening, broken at both ends ·
#                2 a corner: two walls meeting, each falling away
#   ruin.pillar  eight-sided shafts of drums on a stepped base (the Sacred Ground's): 0 whole, under its capital ·
#                1 broken half way, the top drums and capital lying by it · 2 a stump among its pieces
#   ruin.arch    two piers carrying an arch of wedge stones under a stretch of wall: 0 whole · 1 half the ring fallen
#   tower        a landmark keep (see tower()): 0 square · 1 round
# Every stone is its own chamfered block (material "stone": the dressed-stone texture, damp and mossy at the foot in
# the shader); level 1 drops the chamfers, level 2 merges each course's stones into runs. Colliders travel as extras.
#
#   blender -b -P tools/blender/ruins.py -- assets/ruins.glb [preview.png]
import bpy, bmesh, math, random, sys, os
from mathutils import Vector, Matrix
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import lib
from lib import Kit, bm_box, bm_cyl, bm_lathe, at, srgb

STONE, MOSS = srgb('#b3b5a6'), srgb('#6f8a45')
COURSE = 0.5
M = {}


def mixc(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def stone(kit, bm, m, moss=0.0, bevel=0.035, tone=0.1, jitter=0.012):
    """one stone: nudged out of true, toned, mossy on its upper face where `moss` says it lies open"""
    R = kit.R
    if kit.lod == 0 and jitter:
        for v in bm.verts:
            v.co += Vector((R.uniform(-1, 1), R.uniform(-1, 1), R.uniform(-1, 1))) * jitter
    top = max(v.co.z for v in bm.verts)
    k = 1 + R.uniform(-tone, tone)
    base = tuple(min(1, c * k) for c in STONE)
    if R.random() < 0.3:                                        # the odd stone gone green all over
        base = mixc(base, MOSS, R.uniform(0.12, 0.3))
    mk = moss * R.uniform(0.55, 1.0)
    low = m.translation.z < 0.9                                 # damp near the ground

    def col(i, v):
        c = mixc(base, MOSS, mk if v.co.z > top - 0.07 else mk * 0.25)
        return tuple(x * 0.86 for x in c) if low else c
    return kit.add(bm, M['stone'], col, m, bevel=bevel, tone=0, uv='box')


def masonry(kit, m, length, thick, height, courses=None, gap=None, cap=None, plinth=True):
    """a wall in the frame m (x along it, z up): `height(x)` in metres gives its broken top; `gap(z)` → (x0, x1) or
    None leaves an opening at that height; `cap(x)` true where the full-height wall keeps its moulded cap"""
    R = kit.R
    rows = courses or int(max(height(-length / 2 + length * k / 40) for k in range(41)) / COURSE + 0.999)
    for row in range(rows):
        z0 = row * COURSE
        th = thick + (0.1 if plinth and row == 0 else 0.0)
        spans = [(-length / 2, length / 2)]
        g = gap(z0 + COURSE / 2) if gap else None
        if g:
            spans = [(a, b) for a, b in ((-length / 2, g[0]), (g[1], length / 2)) if b - a > 0.15]
        for a, b in spans:
            x = a
            run = None
            first = True
            while x < b - 0.05:
                bl = R.uniform(0.75, 1.3) * (0.55 if first and row % 2 else 1.0)
                first = False
                if b - (x + bl) < 0.4:
                    bl = b - x
                xc = x + bl / 2
                if height(xc) >= z0 + COURSE * 0.6:
                    open_top = height(xc) < z0 + COURSE * 1.6 or (g is None and gap and gap(z0 + COURSE * 1.5) and gap(z0 + COURSE * 1.5)[0] < xc < gap(z0 + COURSE * 1.5)[1])
                    if kit.lod < 2:
                        stone(kit, bm_box(bl - 0.012, th + R.uniform(-0.03, 0.03), COURSE - 0.012), m @ at(xc, R.uniform(-0.015, 0.015), z0 + COURSE / 2), moss=0.8 if open_top else 0.0)
                    else:
                        run = (run[0], x + bl, run[2] or open_top) if run else (x, x + bl, open_top)
                elif run:
                    stone(kit, bm_box(run[1] - run[0], th, COURSE), m @ at((run[0] + run[1]) / 2, 0, z0 + COURSE / 2), moss=0.6 if run[2] else 0.0, tone=0.05)
                    run = None
                x += bl
            if run:
                stone(kit, bm_box(run[1] - run[0], th, COURSE), m @ at((run[0] + run[1]) / 2, 0, z0 + COURSE / 2), moss=0.6 if run[2] else 0.0, tone=0.05)
    if cap:                                                     # the moulded cap: a thin band under a wider coping
        x = -length / 2
        while x < length / 2 - 0.05:
            bl = min(R.uniform(1.0, 1.5), length / 2 - x)
            xc = x + bl / 2
            if cap(xc) and cap(x + 0.05) and cap(x + bl - 0.05):
                zt = int(height(xc) / COURSE + 0.4) * COURSE
                if kit.lod < 2:
                    stone(kit, bm_box(bl - 0.01, thick + 0.06, 0.12), m @ at(xc, 0, zt + 0.06), bevel=0.02, jitter=0.004)
                stone(kit, bm_box(bl - 0.01, thick + 0.22, 0.24), m @ at(xc, 0, zt + (0.24 if kit.lod < 2 else 0.12)), moss=0.9, bevel=0.04, jitter=0.006)
            x += bl


def fallen(kit, spots, big=1.0):
    """blocks that came down: each lying askew, part sunk in the ground"""
    R = kit.R
    for (x, y) in spots[:len(spots) if kit.lod < 2 else max(1, len(spots) // 2)]:
        sx, sy, sz = R.uniform(0.6, 1.1) * big, R.uniform(0.5, 0.8) * big, COURSE * R.uniform(0.8, 1.0)
        stone(kit, bm_box(sx, sy, sz), at(x, y, sz * R.uniform(0.1, 0.35), rz=R.uniform(0, math.tau), rx=R.uniform(-0.35, 0.35), ry=R.uniform(-0.3, 0.3)), moss=0.9, bevel=0.05, jitter=0.03)


def steps(R, x0, x1, h0, h1, n):
    """a stair of n uneven steps from height h0 at x0 to h1 at x1 → height(x) between them"""
    xs = sorted(x0 + (x1 - x0) * (k + R.uniform(-0.3, 0.3)) / n for k in range(1, n))
    hs = [min(max(h0, h1), max(min(h0, h1), h0 + (h1 - h0) * (k + R.uniform(-0.25, 0.25)) / n)) for k in range(n)]

    def f(x):
        k = sum(1 for s in xs if (x > s) == (x1 > x0))
        return hs[k]
    return f


def wall(seed, i, lod):
    R = random.Random(seed)
    kit = Kit(R, lod)
    thick = 0.85
    I = Matrix.Identity(4)
    if i == 0:
        L, H = R.uniform(8.0, 9.5), R.choice([3.5, 4.0])
        brk = -L / 2 + L * R.uniform(0.3, 0.45)
        st = steps(R, brk, L / 2, H - 0.5, 0.5, 6)
        height = lambda x: H if x < brk else st(x)
        masonry(kit, I, L, thick, height, cap=lambda x: x < brk - 0.1)
        fallen(kit, [(L * 0.3, 1.2), (L * 0.42, -1.0), (L * 0.15, -1.4), (L * 0.5 + 0.6, 0.3), (L * 0.05, 1.5)])
        col = [(x, 0, 0.6) for x in (-L * 0.4, -L * 0.2, 0, L * 0.2, L * 0.38)]
    elif i == 1:
        L, H = R.uniform(7.0, 8.0), 4.0
        ax, r, zs = R.uniform(-0.6, 0.6), 0.9, 1.5                       # the opening: jambs up to zs, a round head above
        sl, sr = steps(R, ax - r - 1.0, -L / 2, H, 1.0, 4), steps(R, ax + r + 1.2, L / 2, H - 0.5, 0.5, 4)
        height = lambda x: sl(x) if x < ax - r - 1.0 else sr(x) if x > ax + r + 1.2 else H

        def gap(z):
            if z < zs:
                return (ax - r, ax + r)
            d = z - zs
            ro = r + 0.42
            return (ax - math.sqrt(ro * ro - d * d), ax + math.sqrt(ro * ro - d * d)) if d < ro else None
        masonry(kit, I, L, thick, height, gap=gap, cap=lambda x: ax - r - 0.9 < x < ax + r + 1.1)
        n = 9
        for k in range(n):                                              # the ring of wedge stones
            a = math.pi * (k + 0.5) / n
            big = 1.25 if k == n // 2 else 1.0
            stone(kit, bm_box(0.42 * big, thick + 0.08, math.pi * (r + 0.2) / n - 0.012), at(ax + math.cos(a) * (r + 0.21 * big), 0, zs + math.sin(a) * (r + 0.21 * big), ry=-a), bevel=0.03, jitter=0.006)
        fallen(kit, [(-L * 0.42, 1.1), (L * 0.4, -1.2), (L * 0.3, 1.3), (-L * 0.25, -1.3)])
        col = [(x, 0, 0.6) for x in (-L * 0.4, -L * 0.22, ax - r - 0.4, ax + r + 0.4, L * 0.25, L * 0.4)]
    else:
        La, Lb, H = R.uniform(5.5, 6.5), R.uniform(4.0, 5.0), R.choice([3.0, 3.5])
        sa, sb = steps(R, -La / 2 + 1.6, La / 2, H, 0.5, 5), steps(R, -Lb / 2 + 1.4, Lb / 2, H - 0.5, 0.5, 4)
        ha = lambda x: H if x < -La / 2 + 1.6 else sa(x)
        hb = lambda x: H if x < -Lb / 2 + 1.4 else sb(x)
        # the corner stands at (−La/2, 0): one wall runs along +x, the other along +y from it
        masonry(kit, I, La, thick, ha, cap=lambda x: x < -La / 2 + 1.5)
        masonry(kit, at(-La / 2 + thick / 2, Lb / 2 + thick / 2 - 0.02, 0, rz=math.pi / 2), Lb, thick, hb, cap=lambda x: x < -Lb / 2 + 1.3)
        fallen(kit, [(La * 0.3, 1.3), (0.5, 2.2), (-La / 2 + 1.8, Lb * 0.8), (La * 0.45, -1.0)])
        col = [(x, 0, 0.6) for x in (-La * 0.4, -La * 0.15, La * 0.1, La * 0.35)] + [(-La / 2 + thick / 2, y, 0.6) for y in (1.2, 2.4, 3.6)]
    return kit.finish(f'ruin.wall.{i}.lod{lod}', ao_dist=1.2, ao_min=0.55, extras=dict(colliders=lib.engine_points(col, 0)))


def drum(kit, r, h, m, moss=0.0, n=8, bevel=0.03):
    return stone(kit, bm_cyl(r, r, h, n if kit.lod < 2 else 6), m, moss=moss, bevel=bevel, jitter=0.006)


def capital(kit, m, r):
    """the flaring neck and square slab a shaft ends under"""
    prof = [(r + 0.02, 0.0), (r + 0.06, 0.1), (r + 0.06, 0.18), (r + 0.26, 0.42), (r + 0.26, 0.5)]
    stone(kit, bm_lathe([(0, 0.0)] + prof + [(0, 0.5)], 8 if kit.lod < 2 else 6), m, bevel=0, jitter=0)
    stone(kit, bm_box(r * 2 + 0.75, r * 2 + 0.75, 0.3), m @ at(z=0.65), moss=0.9, bevel=0.05)


def base(kit, r):
    """a square plinth, a narrower step, an eight-sided moulded foot → the height the shaft starts at"""
    stone(kit, bm_box(r * 2 + 1.0, r * 2 + 1.0, 0.4), at(z=0.2), moss=0.5, bevel=0.05)
    stone(kit, bm_box(r * 2 + 0.6, r * 2 + 0.6, 0.3), at(z=0.55), moss=0.3, bevel=0.05)
    if kit.lod < 2:
        prof = [(r + 0.2, 0.0), (r + 0.2, 0.12), (r + 0.08, 0.22), (r + 0.08, 0.3)]
        stone(kit, bm_lathe([(0, 0.0)] + prof + [(0, 0.3)], 8), at(z=0.7), bevel=0, jitter=0)
    return 1.0


def pillar(seed, i, lod):
    R = random.Random(seed)
    kit = Kit(R, lod)
    r = 0.42
    z = base(kit, r)
    dh = 0.95
    standing = [5, 3, 1][i]
    for k in range(standing):
        last = k == standing - 1 and i > 0
        if last:                                                # the broken drum: shorter, its top knocked askew
            bm = bm_cyl(r, r * 0.96, dh * 0.7, 8)
            for v in bm.verts:
                if v.co.z > 0:
                    v.co.z += (v.co.x * R.uniform(-0.5, 0.5) + v.co.y * R.uniform(-0.5, 0.5)) * 0.6 + R.uniform(-0.06, 0.06)
            stone(kit, bm, at(z=z + dh * 0.35, rz=R.uniform(0, 1)), moss=1.0, bevel=0.03, jitter=0.0)
        else:
            drum(kit, r, dh - 0.012, at(R.uniform(-0.012, 0.012), R.uniform(-0.012, 0.012), z + dh / 2, rz=R.uniform(-0.1, 0.1)))
        z += dh
    if i == 0:
        capital(kit, at(z=z), r)
    else:                                                        # what fell: drums on their sides, the capital tipped over
        a = R.uniform(0, math.tau)
        for k in range(2 if i == 1 else 3):
            d = 1.6 + k * 1.15 + R.uniform(-0.2, 0.2)
            aa = a + R.uniform(-0.25, 0.25)
            drum(kit, r, dh, at(math.cos(aa) * d, math.sin(aa) * d, r * 0.82, rz=aa + R.uniform(-0.3, 0.3), ry=math.pi / 2 + R.uniform(-0.12, 0.12)), moss=0.8)
        d = 1.6 + (2 if i == 1 else 3) * 1.15 + 0.3
        capital(kit, at(math.cos(a + 0.3) * d, math.sin(a + 0.3) * d, 0.45, rz=a, ry=R.uniform(1.9, 2.3)), r)
        fallen(kit, [(math.cos(a + 2.4) * 1.5, math.sin(a + 2.4) * 1.5), (math.cos(a - 1.9) * 1.8, math.sin(a - 1.9) * 1.8)], big=0.7)
    return kit.finish(f'ruin.pillar.{i}.lod{lod}', ao_dist=1.0, ao_min=0.55, extras=dict(colliders=lib.engine_points([(0, 0, 0.95)], 0)))


def arch(seed, i, lod):
    R = random.Random(seed)
    kit = Kit(R, lod)
    r, pw, thick = R.uniform(1.5, 1.8), 1.1, 0.9                        # the opening's half width, the piers' width
    zs = R.choice([2.5, 3.0])                                           # springing height
    n = 11
    keep = n if i == 0 else 6
    for s in (-1, 1):                                                   # piers: a plinth, courses, an impost slab
        cx = s * (r + pw / 2)
        stone(kit, bm_box(pw + 0.3, thick + 0.3, 0.4), at(cx, 0, 0.2), moss=0.4, bevel=0.05)
        rows = int((zs - 0.4) / COURSE)
        hp = rows if (i == 0 or s < 0) else rows - 1
        for k in range(hp):
            if kit.lod < 2:
                stone(kit, bm_box(pw - 0.012, thick + R.uniform(-0.03, 0.03), COURSE - 0.012), at(cx + R.uniform(-0.015, 0.015), 0, 0.4 + (k + 0.5) * COURSE), moss=0.9 if (k == hp - 1 and hp < rows) else 0.0)
        if kit.lod == 2:
            stone(kit, bm_box(pw, thick, hp * COURSE), at(cx, 0, 0.4 + hp * COURSE / 2), tone=0.04)
        if hp == rows:
            stone(kit, bm_box(pw + 0.22, thick + 0.22, 0.22), at(cx, 0, 0.4 + rows * COURSE + 0.11 - 0.02), moss=0.0 if s < 0 or i == 0 else 0.9, bevel=0.04)
    z0 = 0.4 + int((zs - 0.4) / COURSE) * COURSE + 0.2
    dep = 0.5
    for k in range(keep):                                               # the ring, from the left pier over
        a = math.pi - math.pi * (k + 0.5) / n
        big = 1.2 if k == n // 2 else 1.0
        stone(kit, bm_box(dep * big, thick + 0.06, math.pi * (r + dep / 2) / n - 0.012), at(math.cos(a) * (r + dep * big / 2), 0, z0 + math.sin(a) * (r + dep * big / 2), ry=-a), moss=0.9 if (k == keep - 1 and keep < n) else 0.0, bevel=0.035, jitter=0.006)
    # the wall the ring carried: above the left haunch (and the crown, when whole), stepping away
    ro = r + dep + 0.02
    L = 2 * (r + pw)
    top = z0 + ro + (1.0 if i == 0 else 0.5)
    if i == 0:
        sr = steps(R, 0.3, L / 2, top, z0 + 0.4, 4)
        height = lambda x: top if x < 0.3 else sr(x)
    else:
        sr = steps(R, -L / 2 + 0.8, 0.2, top, z0 + 0.3, 3)
        height = lambda x: top if x < -L / 2 + 0.8 else sr(x) if x < 0.2 else 0.0

    def gap(z):
        d = z - z0
        if d < 0:
            return (-L / 2 - 1, L / 2 + 1)                              # below the springing only the piers stand (built above)
        return (-math.sqrt(ro * ro - d * d), math.sqrt(ro * ro - d * d)) if d < ro else None
    kit2 = kit
    # courses above the springing, measured from z0: shift the frame up and ask for heights relative to it
    masonry(kit2, at(z=z0), L, thick, lambda x: height(x) - z0, gap=lambda z: gap(z + z0), cap=(lambda x: x < 0.2) if i == 0 else (lambda x: x < -L / 2 + 0.7), plinth=False)
    spots = [(R.uniform(-1, 1) * (r + 1), s * R.uniform(1.0, 1.8)) for s in (-1, 1, -1, 1)]
    if i == 1:
        spots += [(r * 0.5, 0.2), (r * 1.1, -0.6), (r * 0.2, -1.1)]
    fallen(kit, spots, big=0.85)
    return kit.finish(f'ruin.arch.{i}.lod{lod}', ao_dist=1.2, ao_min=0.55, extras=dict(colliders=lib.engine_points([(-(r + pw / 2), 0, 0.75), (r + pw / 2, 0, 0.75)], 0)))


def tower(seed, i, lod):
    """a keep seen from far off, after the towers of BotW's Hyrule Castle ("BotW Hyrule Castle Courtyard"): a tall
    battered shaft on a spreading plinth, string courses, slit windows in stone frames, a corbelled gallery with
    battlements and corner turrets, a steep slate spire with a finial. 0 square, 1 round."""
    R = random.Random(seed)
    kit = Kit(R, lod)
    H = R.uniform(18.5, 21.0)                                           # gallery height; the spire adds half as much again
    w0, w1 = R.uniform(7.2, 8.0), R.uniform(6.0, 6.6)
    wall_c, slate, dark = srgb('#c2beae'), srgb('#5d6772'), srgb('#1d1f22')
    round_ = i == 1
    n = 16 if lod == 0 else 10 if lod == 1 else 8
    wz = lambda z: w0 + (w1 - w0) * z / H

    def ring(z, h, grow, mat='stone', color=STONE, moss=0.0):
        """a band round the shaft at height z, standing `grow` proud of it"""
        ww = wz(z) + grow * 2
        bm = bm_cyl(ww / 2, ww / 2, h, n) if round_ else bm_box(ww, ww, h)
        return stone(kit, bm, at(z=z + h / 2), moss=moss, bevel=0.05 if not round_ else 0, jitter=0)

    # plinth and shaft
    ring(0.0, 0.9, 0.45, moss=0.4)
    ring(0.9, 0.5, 0.2)
    if round_:
        bm = bm_cyl(w0 / 2, w1 / 2, H, n, caps=False)
    else:
        bm = bm_box(1, 1, H)
        for v in bm.verts:
            ww = w0 if v.co.z < 0 else w1
            v.co.x *= ww
            v.co.y *= ww
    kit.add(bm, M['masonry'], wall_c, at(z=H / 2), tone=0.0, uv=None, smooth=round_)
    for z in (H * 0.36, H * 0.68):
        ring(z, 0.35, 0.12)
    # corner stones (square) — every other one long
    if not round_ and lod < 2:
        k = 0
        z = 1.4
        while z < H - 0.6:
            for sx in (-1, 1):
                for sy in (-1, 1):
                    long_x = (k % 2 == 0) == (sx * sy > 0)
                    ww = wz(z) / 2
                    stone(kit, bm_box(1.3 if long_x else 0.7, 0.7 if long_x else 1.3, 0.62), at(sx * (ww - (0.65 if long_x else 0.35) + 0.07), sy * (ww - (0.35 if long_x else 0.65) + 0.07), z + 0.31), bevel=0.04, jitter=0.004)
            z += 0.64
            k += 1
    # slit windows in stone frames, a doorway
    faces = 4
    for f in range(faces):
        a = f * math.pi / 2
        F = lambda z, off=0.0: Matrix.Rotation(a, 4, 'Z') @ at(0, -(wz(z) / 2 + off), z)
        for z in ((H * 0.24, H * 0.52, H * 0.84) if f % 2 == 0 else (H * 0.5, H * 0.84)):
            kit.add(bm_box(0.42, 0.3, 1.9), M['color'], dark, F(z, -0.06), tone=0, uv=None)
            if lod < 2:
                for sx in (-1, 1):
                    stone(kit, bm_box(0.3, 0.42, 2.1), F(z, -0.02) @ at(sx * 0.36), bevel=0.03, jitter=0)
                stone(kit, bm_box(1.3, 0.5, 0.32), F(z, 0.0) @ at(z=1.2), bevel=0.03, jitter=0)
                stone(kit, bm_box(1.2, 0.56, 0.22), F(z, 0.02) @ at(z=-1.15), bevel=0.03, jitter=0)
    F0 = at(0, -(w0 / 2 + 0.1), 0)
    kit.add(bm_box(1.5, 0.3, 2.9), M['wood'], srgb('#6a5038'), F0 @ at(z=1.45 + 0.9), tone=0.03)
    if lod < 2:
        for sx in (-1, 1):
            stone(kit, bm_box(0.5, 0.6, 3.1), F0 @ at(sx * 1.0, 0, 1.55 + 0.9), bevel=0.04, jitter=0)
        stone(kit, bm_box(2.9, 0.7, 0.5), F0 @ at(z=3.25 + 0.9), bevel=0.04, jitter=0)
        for k in range(3):                                              # steps up to the door
            stone(kit, bm_box(2.4, 0.45, 0.3), F0 @ at(0, -0.45 - k * 0.42, 0.75 - k * 0.3), moss=0.3, bevel=0.03, jitter=0)
    # the gallery: corbels, a slab, battlements, corner turrets
    ring(H - 0.5, 0.5, 0.3)
    ring(H, 0.45, 0.75, moss=0.3)
    g = w1 / 2 + 0.75
    if lod < 2:
        m_n = 5
        for f in range(4):
            a = f * math.pi / 2
            for k in range(m_n):
                x = (k - (m_n - 1) / 2) * (2 * g - 1.4) / (m_n - 1) * 0.78
                stone(kit, bm_box(0.95, 0.5, 1.05), Matrix.Rotation(a, 4, 'Z') @ at(x, -(g - 0.3), H + 0.45 + 0.52), moss=0.5, bevel=0.04)
    else:
        ring(H + 0.45, 0.7, 0.72)
    for sx in (-1, 1):
        for sy in (-1, 1):
            c = at(sx * (g - 0.15) * (0.74 if round_ else 1.0), sy * (g - 0.15) * (0.74 if round_ else 1.0), 0)
            kit.add(bm_cyl(0.75, 0.7, 3.6, 8 if lod < 2 else 5), M['masonry'], wall_c, c @ at(z=H - 0.6 + 1.8), tone=0.03, uv=None, smooth=True)
            kit.add(bm_cyl(0.95, 0.0, 2.6, 8 if lod < 2 else 5), M['shingle'], slate, c @ at(z=H + 3.0 + 1.3), tone=0.03, uv='box', smooth=False)
    # the spire
    sw = w1 - 1.0
    kit.add(bm_cyl(sw / 2 + 0.15, sw / 2 + 0.15, 2.2, n if round_ else 4), M['masonry'], wall_c, at(z=H + 0.45 + 1.1, rz=0 if round_ else math.pi / 4) if round_ else at(z=H + 0.45 + 1.1, rz=math.pi / 4), tone=0.02, uv=None, smooth=round_)
    sh = H * 0.5
    bm = bm_cyl((sw / 2 + 0.6) * (1.0 if round_ else 1.414), 0.0, sh, n if round_ else 4)
    kit.add(bm, M['shingle'], slate, at(z=H + 2.65 + sh / 2, rz=0 if round_ else math.pi / 4), tone=0.0, uv='box', smooth=round_)
    kit.add(bm_cyl(0.07, 0.03, 2.2, 5), M['color'], srgb('#3a3a3e'), at(z=H + 2.65 + sh + 0.9), tone=0, uv=None)
    kit.add(bm_cyl(0.22, 0.22, 0.22, 6), M['color'], srgb('#b79a4a'), at(z=H + 2.65 + sh + 0.55), tone=0, uv=None)
    return kit.finish(f'tower.{i}.lod{lod}', ao_dist=2.5, ao_min=0.6, extras=dict(colliders=lib.engine_points([(0, 0, w0 / 2 + 0.6)], 0)))


RUINS = [('ruin.wall', wall, [11, 12, 13], 3), ('ruin.pillar', pillar, [21, 22, 23], 3), ('ruin.arch', arch, [31, 32], 3), ('tower', tower, [41, 42], 3)]


def main():
    args = lib.argv()
    outp = args[0] if args else 'assets/ruins.glb'
    lib.reset()
    for nme in ('stone', 'masonry', 'shingle', 'wood', 'color'):
        M[nme] = lib.material(nme)
    objs, firsts = [], []
    only = os.environ.get('ONLY')
    for kind, fn, seeds, levels in RUINS:
        if only and kind not in only.split(','):
            continue
        for i, s in enumerate(seeds):
            made = [fn(s, i, l) for l in range(levels)]
            objs += made
            firsts.append(made[0])
            print(kind, i, [lib.tri_count(o) for o in made], flush=True)
    lib.export_glb(outp, objs)
    if len(args) > 1:
        lib.preview(args[1], firsts, cols=4, size=(1800, 1000))


main()
