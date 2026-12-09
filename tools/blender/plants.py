# Flowers, undergrowth and crops, after the plants of BotW / TotK (Zelda Wiki model renders): few, large, readable
# parts in clear colours — a thick stem, a handful of big folded leaves, a bloom you can name from across a meadow.
#   flower.daisy      "TotK Silent Princess Model 2": six pointed white petals, blue at the throat, opening flat and
#                     curling back at the tips; long stamens; three-fingered leaves up the stem; a bud on a side stalk
#   flower.poppy      a bowl of five broad red petals with a dark eye (the cup of "TotK Sundelion Model 2", in red)
#   flower.lupine     a spire of purple florets in whorls over hand-shaped leaves (the stacked head of "BotW Armoranth")
#   flower.buttercup  "BotW Hyrule Herb Model": a few stems of different heights, a yellow cup on each
#   flower.umbel      refs/ruins.png (BotW's opening meadow): lumpy heads of five-petalled white florets on dark forking stems, broad lobed leaves
#   fern              arching fronds with saw-tooth leaflets, a fiddlehead or two uncurling in the middle
#   plant.broadleaf   "BotW Fortified Pumpkin Model"'s leaves: a rosette of big heart-shaped blades, pale midribs
#   reed              tall folded blades and cattail heads
#   crop.wheat        "BotW Tabantha Wheat Model": fat golden ears of chevron grains with a beard, nodding on their stalks
#   crop.cabbage      a pale head in a bowl of broad, darker outer leaves
# Everything is solid geometry in vertex colour (material "color"); the flower material draws both faces. _SWAY grows
# with height. One level each (they are culled early), except the kinds scattered by the thousand (umbel, buttercup,
# lupine, cabbage, wheat), which have a second level of 50–90 triangles for whole meadows and fields.
#
#   blender -b -P tools/blender/plants.py -- assets/plants.glb [preview.png]
import bpy, math, random, sys, os
from mathutils import Vector
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import lib
from lib import srgb

Z = Vector((0, 0, 1))
TAU = math.tau


def mixc(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def out(a):
    return Vector((math.cos(a), math.sin(a), 0))


class Plant:
    def __init__(self, seed):
        self.R = random.Random(seed)
        self.verts, self.faces, self.cols = [], [], []

    def v(self, p, c):
        self.verts.append(Vector(p))
        self.cols.append(c)
        return len(self.verts) - 1

    def tube(self, path, radii, sides, c0, c1=None, tip=True):
        """a stem along `path` (radii per point, or one number); the far end closes to a point"""
        c1 = c1 or c0
        n = len(path)
        rings = []
        for i, p in enumerate(path):
            t = (path[min(i + 1, n - 1)] - path[max(i - 1, 0)]).normalized()
            ref = Z if abs(t.z) < 0.9 else Vector((1, 0, 0))
            u = t.cross(ref).normalized()
            w = t.cross(u)
            r = radii[i] if isinstance(radii, (list, tuple)) else radii
            col = mixc(c0, c1, i / max(1, n - 1))
            rings.append([self.v(p + (u * math.cos(k / sides * TAU) + w * math.sin(k / sides * TAU)) * r, col) for k in range(sides)])
        for a, b in zip(rings, rings[1:]):
            for k in range(sides):
                self.faces.append((a[k], a[(k + 1) % sides], b[(k + 1) % sides], b[k]))
        if tip:
            e = self.v(path[-1] + (path[-1] - path[-2]).normalized() * (radii[-1] if isinstance(radii, (list, tuple)) else radii), c1)
            for k in range(sides):
                self.faces.append((rings[-1][k], rings[-1][(k + 1) % sides], e))
        return path[-1]

    def blade(self, base, o, e0, curl, L, W, c0, c1, a=0.6, b=0.9, fold=0.2, segs=4, mid=None, wave=0.0, twist=0.0):
        """a leaf or petal: starts at `base` heading along horizontal direction `o` raised by e0 radians, its
        heading dropping by `curl` over its length (negative: cupping upward); width follows t^a (1 - t)^b; the
        midrib sits `fold` × width below the edges; `mid` colours the midrib. Returns the tip."""
        o = Vector(o).normalized()
        side0 = Z.cross(o).normalized()
        peak = (a / (a + b)) ** a * (b / (a + b)) ** b
        p = Vector(base)
        prev = None
        for i in range(segs + 1):
            t = i / segs
            e = e0 - curl * t
            d = o * math.cos(e) + Z * math.sin(e)
            nrm = -o * math.sin(e) + Z * math.cos(e)
            tw = twist * t
            side = side0 * math.cos(tw) + nrm * math.sin(tw)
            w = W * 0.5 * (max(t, 1e-4) ** a) * ((1 - t) ** b) / peak if 0 < i < segs else (W * 0.5 * (0.02 ** a) / peak if i == 0 else 0.0)
            col = mixc(c0, c1, t)
            cm = mixc(mid, col, t * 0.6) if mid else col
            if i == segs:
                cur = [self.v(p, col)]
            else:
                wv = wave * W * (1 if i % 2 else -1)
                cur = [self.v(p - side * w + nrm * wv, col), self.v(p - nrm * fold * w * 2, cm), self.v(p + side * w - nrm * wv, col)]
            if prev:
                if len(cur) == 3:
                    self.faces += [(prev[0], prev[1], cur[1], cur[0]), (prev[1], prev[2], cur[2], cur[1])]
                else:
                    self.faces += [(prev[0], prev[1], cur[0]), (prev[1], prev[2], cur[0])]
            prev = cur
            p = p + d * (L / segs)
        return p - (o * math.cos(e0 - curl) + Z * math.sin(e0 - curl)) * (L / segs)

    def bulb(self, c, rx, rz, col, top=None, sides=6, rings=3, axis=Z):
        """an ellipsoid (rx across, rz along `axis`), `top` colours its upper pole"""
        axis = Vector(axis).normalized()
        ref = Z if abs(axis.z) < 0.9 else Vector((1, 0, 0))
        u = axis.cross(ref).normalized()
        w = axis.cross(u)
        top = top or col
        lo = self.v(Vector(c) - axis * rz, col)
        rs = []
        for j in range(1, rings + 1):
            ph = -math.pi / 2 + math.pi * j / (rings + 1)
            cc = mixc(col, top, j / (rings + 1))
            rs.append([self.v(Vector(c) + axis * math.sin(ph) * rz + (u * math.cos(k / sides * TAU + j * 0.4) + w * math.sin(k / sides * TAU + j * 0.4)) * math.cos(ph) * rx, cc) for k in range(sides)])
        hi = self.v(Vector(c) + axis * rz, top)
        for k in range(sides):
            self.faces.append((lo, rs[0][(k + 1) % sides], rs[0][k]))
            self.faces.append((rs[-1][k], rs[-1][(k + 1) % sides], hi))
        for a, b in zip(rs, rs[1:]):
            for k in range(sides):
                self.faces.append((a[k], a[(k + 1) % sides], b[(k + 1) % sides], b[k]))

    def stem(self, base, lean, H, r0, r1, c0, c1, sides=5, segs=4, bow=0.0):
        """a stem from `base` to height H, leaning by `lean` (a horizontal offset at the top) with a bow; the points"""
        lean = Vector(lean)
        pts = []
        for i in range(segs + 1):
            t = i / segs
            pts.append(Vector(base) + lean * (t * t) + Z * (H * t) + lean.normalized() * bow * math.sin(math.pi * t) if lean.length > 1e-6 else Vector(base) + Z * (H * t))
        self.tube(pts, [r0 + (r1 - r0) * i / segs for i in range(segs + 1)], sides, c0, c1, tip=False)
        return pts

    def finish(self, name, sway=0.14, power=1.8, shade=0.35):
        H = max(v.z for v in self.verts) or 1.0
        me = bpy.data.meshes.new(name)
        me.from_pydata([tuple(v) for v in self.verts], [], self.faces)
        me.update()
        ob = lib.new_object(name, me, MAT, smooth=True)
        # darker toward the ground, where the plant shades itself and the grass stands round it
        lib.set_color(ob, [tuple(c * (1 - shade + shade * min(1.0, max(0.0, v.z) / (0.4 * H))) for c in col) for v, col in zip(self.verts, self.cols)])
        lib.set_float(ob, '_SWAY', [(max(v.z, 0.0) / H) ** power * sway for v in self.verts])
        return ob


G0, G1, G2 = srgb('#3a7a33'), srgb('#63a544'), srgb('#93c453')       # leaf greens: deep, mid, light
ST0, ST1 = srgb('#4f8a36'), srgb('#8dbb4c')                             # stems


def daisy(seed, i, lod):
    P = Plant(seed)
    R = P.R
    H = R.uniform(0.44, 0.58)
    la = R.uniform(0, TAU)
    pts = P.stem((0, 0, 0), out(la) * R.uniform(0.03, 0.08), H, 0.012, 0.008, ST0, ST1, bow=0.02)
    for k in range(3):                                           # three-fingered leaves
        p = pts[1 + k % 3] if k < 2 else pts[1]
        a = la + 2.2 * k + R.uniform(-0.3, 0.3)
        for da, L in ((0, 0.15), (0.55, 0.1), (-0.55, 0.1)):
            P.blade(p, out(a + da), R.uniform(0.5, 0.8), R.uniform(0.9, 1.3), L * R.uniform(0.9, 1.15), 0.04, G0, G1, a=0.7, b=0.8, fold=0.25, segs=3)
    top = pts[-1]
    white, throat = srgb('#fbfdff'), srgb('#4fb4e2')
    a0 = R.uniform(0, TAU)
    for k in range(6):
        P.blade(top, out(a0 + k * TAU / 6), 1.0 if k % 2 else 0.85, R.uniform(0.75, 1.0), R.uniform(0.14, 0.165), 0.075, throat, white, a=0.7, b=0.65, fold=0.22, segs=4)
    P.bulb(top + Z * 0.012, 0.014, 0.012, srgb('#e9c838'), srgb('#f6e27a'), sides=5, rings=2)
    for k in range(5):                                           # stamens, teal at the tip
        P.blade(top + Z * 0.01, out(a0 + 0.4 + k * TAU / 5), 1.25, 0.5, 0.075, 0.009, srgb('#f1f6e8'), srgb('#2fbfc0'), a=0.2, b=0.3, fold=0.0, segs=2)
    if i != 1:                                                    # a bud on a side stalk
        a = la + 2.6
        b0 = pts[3]
        b1 = b0 + out(a) * 0.07 + Z * 0.06
        b2 = b1 + out(a) * 0.035 - Z * 0.01
        P.tube([b0, b1, b2], [0.006, 0.005, 0.005], 4, ST0, ST1, tip=False)
        P.bulb(b2 + out(a) * 0.02 - Z * 0.012, 0.016, 0.03, srgb('#d8ecf4'), white, sides=5, rings=2, axis=out(a) * 0.7 - Z * 0.5)
        for k in range(3):
            P.blade(b2, out(a + k * 2.1), -0.2, -0.4, 0.035, 0.016, G1, G2, a=0.5, b=0.8, fold=0.2, segs=2)
    return P.finish(f'flower.daisy.{i}.lod{lod}')


def poppy(seed, i, lod):
    P = Plant(seed)
    R = P.R
    H = R.uniform(0.38, 0.5)
    la = R.uniform(0, TAU)
    pts = P.stem((0, 0, 0), out(la) * R.uniform(0.03, 0.09), H, 0.01, 0.007, srgb('#5a8a44'), srgb('#86b25a'), bow=0.03)
    for k in range(3):
        P.blade((0, 0, 0.01), out(la + 2.1 * k + R.uniform(-0.4, 0.4)), R.uniform(0.8, 1.1), R.uniform(1.0, 1.5), R.uniform(0.14, 0.2), 0.055, srgb('#3f7a3c'), srgb('#6ea250'), a=0.55, b=0.9, fold=0.25, segs=4, wave=0.12)
    top = pts[-1]
    red0, red1, eye = srgb('#b81f14'), srgb('#f4583a'), srgb('#2a1210')
    a0 = R.uniform(0, TAU)
    for k in range(5):
        tip = P.blade(top, out(a0 + k * TAU / 5), 0.3 + 0.1 * (k % 2), -0.85, 0.09, 0.1, red0, red1, a=0.45, b=0.35, fold=0.18, segs=4, wave=0.03)
    P.bulb(top + Z * 0.016, 0.018, 0.016, eye, srgb('#3d4a22'), sides=6, rings=2)
    for k in range(6):                                           # the dark eye spreads onto the petals' feet
        P.blade(top + Z * 0.004, out(a0 + 0.3 + k * TAU / 6), 0.35, -0.4, 0.03, 0.02, eye, eye, a=0.3, b=0.5, fold=0.1, segs=2)
    if i == 2:                                                    # a nodding bud
        a = la + 2.8
        b1 = pts[2] + out(a) * 0.06 + Z * 0.12
        b2 = b1 + out(a) * 0.03 - Z * 0.02
        P.tube([pts[2], b1, b2], [0.006, 0.005, 0.005], 4, srgb('#5a8a44'), srgb('#86b25a'), tip=False)
        P.bulb(b2 - Z * 0.022, 0.016, 0.026, srgb('#6a9a4c'), srgb('#8fb85e'), sides=5, rings=2)
    return P.finish(f'flower.poppy.{i}.lod{lod}')


def lupine(seed, i, lod):
    P = Plant(seed)
    R = P.R
    H = R.uniform(0.62, 0.86)
    la = R.uniform(0, TAU)
    pts = P.stem((0, 0, 0), out(la) * R.uniform(0.02, 0.06), H, 0.013, 0.006, ST0, ST1, sides=5 if lod == 0 else 3, segs=6 if lod == 0 else 2)
    lean = out(la) * (pts[-1] - pts[0]).xy.length
    at = lambda z: Vector((0, 0, z)) + lean * (z / H) ** 2
    lo, hi, bud = srgb('#5b46c0'), srgb('#a890ee'), srgb('#9aa884')
    if lod:                                                      # from a distance: the spike as one tapering column, three leaves
        zs = [0.4, 0.55, 0.78, 1.0]
        P.tube([at(H * z) for z in zs], [0.03, 0.05, 0.034, 0.012], 5, mixc(lo, (0, 0, 0), 0.12), mixc(hi, bud, 0.3))
        for k in range(3):
            a = la + 2.1 * k
            P.blade((0, 0, 0.16), out(a), 0.35, 0.5, 0.2, 0.12, G0, G1, a=0.6, b=0.8, fold=0.2, segs=2)
        return P.finish(f'flower.lupine.{i}.lod{lod}')
    tiers = 9
    for j in range(tiers):                                       # whorls of florets, smaller toward the tip
        t = j / (tiers - 1)
        z = H * (0.42 + 0.58 * t)
        r = 0.03 * (1 - 0.72 * t)
        col = mixc(mixc(lo, hi, t), bud, max(0.0, (t - 0.75) * 3))
        for k in range(5):
            a = k * TAU / 5 + j * 0.63
            P.bulb(at(z) + out(a) * r * 1.2, r * 0.85, r * 1.15, mixc(col, (0, 0, 0), 0.25), col, sides=4, rings=2, axis=out(a) * 0.8 + Z * 0.6)
    P.bulb(at(H) + Z * 0.008, 0.008, 0.016, bud, bud, sides=4, rings=1)
    for k in range(3):                                           # hand-shaped leaves on their own stalks
        a = la + 2.1 * k + R.uniform(-0.3, 0.3)
        hub = out(a) * R.uniform(0.09, 0.13) + Z * R.uniform(0.14, 0.24)
        P.tube([Vector((0, 0, 0.03)), hub * 0.6 + Z * 0.03, hub], [0.006, 0.005, 0.004], 4, ST0, ST1, tip=False)
        for f in range(7):
            P.blade(hub, out(a + (f - 3) * 0.75), 0.3, 0.5, R.uniform(0.085, 0.105), 0.028, G0, G1, a=0.6, b=0.8, fold=0.25, segs=2)
    return P.finish(f'flower.lupine.{i}.lod{lod}')


def buttercup(seed, i, lod):
    P = Plant(seed)
    R = P.R
    a0 = R.uniform(0, TAU)
    y0, y1, eye = srgb('#f0b90c'), srgb('#ffe85a'), srgb('#c98f10')
    for s in range(3 + (i == 2)):
        a = a0 + s * 2.2 + R.uniform(-0.3, 0.3)
        H = R.uniform(0.2, 0.42)
        pts = P.stem(out(a) * 0.01, out(a) * R.uniform(0.04, 0.12), H, 0.007, 0.005, ST0, ST1, sides=4 if lod == 0 else 3, segs=3 if lod == 0 else 1, bow=0.02)
        top = pts[-1]
        b0 = R.uniform(0, TAU)
        if lod:                                                  # from a distance: each flower a yellow five-sided cup
            c = P.v(top - Z * 0.004, eye)
            rim = [P.v(top + out(b0 + k * TAU / 5) * 0.04 + Z * 0.016, y1) for k in range(5)]
            P.faces += [(c, rim[k], rim[(k + 1) % 5]) for k in range(5)]
            continue
        for k in range(5):
            P.blade(top, out(b0 + k * TAU / 5), 0.45, -0.75, 0.04, 0.042, y0, y1, a=0.45, b=0.35, fold=0.15, segs=3)
        P.bulb(top + Z * 0.008, 0.009, 0.008, eye, y0, sides=5, rings=1)
        for k in range(2):                                       # a pair of small leaves part way up
            P.blade(pts[1 + k], out(a + 1.6 + 3.1 * k), 0.7, 0.9, 0.06, 0.022, G0, G1, a=0.6, b=0.8, segs=2)
    for k in range(5):                                           # lobed leaves at the foot
        a = a0 + k * TAU / 5 + R.uniform(-0.3, 0.3)
        for da, L in ((0, 0.11), (0.5, 0.08), (-0.5, 0.08)) if lod == 0 else ((0, 0.12),):
            P.blade((0, 0, 0.01), out(a + da), R.uniform(0.45, 0.75), R.uniform(0.7, 1.1), L, 0.045 if lod == 0 else 0.1, G0, G1, a=0.6, b=0.7, fold=0.2, segs=3 if lod == 0 else 2)
    return P.finish(f'flower.buttercup.{i}.lod{lod}')


def umbel(seed, i, lod):
    """the white flowers of BotW's opening meadow (refs/ruins.png): knee-high plants on dark forking stems, each stem
    ending in a lumpy head of a dozen five-petalled white florets, broad three-lobed leaves below"""
    P = Plant(seed)
    R = P.R
    H = R.uniform(0.5, 0.82)
    la = R.uniform(0, TAU)
    st0, st1 = srgb('#4d5a2a'), srgb('#6f8a3c')
    pts = P.stem((0, 0, 0), out(la) * R.uniform(0.03, 0.12), H, 0.009, 0.006, st0, st1, sides=4 if lod == 0 else 3, segs=4, bow=0.03)
    heart, notch, white, under = srgb('#a9bd90'), srgb('#dfe8d2'), srgb('#ffffff'), srgb('#cfdac2')

    def floret(c, n, r, tone=None):
        """a flat five-petalled flower facing n: round petals with shallow notches between them, a green heart"""
        n = Vector(n).normalized()
        u = n.cross(Z if abs(n.z) < 0.9 else Vector((1, 0, 0))).normalized()
        w = n.cross(u)
        a0 = R.uniform(0, TAU)
        tip = tone or white
        mid = P.v(Vector(c) + n * r * 0.15, heart)
        rim = []
        for k in range(10):
            a = a0 + k * TAU / 10
            rr = r if k % 2 == 0 else r * 0.74
            rim.append(P.v(Vector(c) + (u * math.cos(a) + w * math.sin(a)) * rr - n * (r * 0.12 if k % 2 == 0 else 0), tip if k % 2 == 0 else mixc(notch, tip, 0.3)))
        for k in range(10):
            P.faces.append((mid, rim[k], rim[(k + 1) % 10]))

    def head(p, r, n):
        """florets crowded over a ball of radius r: one on top, a ring leaning outward, a ring facing sideways under it"""
        p = Vector(p)
        if lod:                                                  # from a distance: the ball itself, white above and greyed below
            r *= 1.12
            top = P.v(p + Z * r * 0.62, mixc(white, heart, 0.3))     # the florets' green hearts and the gaps between them, averaged in
            ring = [P.v(p + out(k * TAU / 6) * r * 1.05 + Z * r * 0.05, mixc(white, under, 0.6)) for k in range(6)]
            low = P.v(p - Z * r * 0.5, under)
            for k in range(6):
                P.faces += [(top, ring[k], ring[(k + 1) % 6]), (low, ring[(k + 1) % 6], ring[k])]
            return
        fr = r * 0.36
        floret(p + Z * r * 0.45, Z, fr)
        b0 = R.uniform(0, TAU)
        for k in range(n):
            a = b0 + k * TAU / n + R.uniform(-0.2, 0.2)
            floret(p + out(a) * r * R.uniform(0.55, 0.7) + Z * r * R.uniform(0.2, 0.4), out(a) * 1.0 + Z, fr * R.uniform(0.85, 1.1))
        m = n + 3
        for k in range(m):
            a = b0 + (k + 0.5) * TAU / m + R.uniform(-0.25, 0.25)
            floret(p + out(a) * r * R.uniform(0.92, 1.05) + Z * r * R.uniform(-0.38, -0.1), out(a) + Z * 0.2, fr * R.uniform(0.8, 1.05), mixc(white, under, R.uniform(0.2, 0.8)))

    head(pts[-1], R.uniform(0.05, 0.065), 6)
    for k in range(1 + (i != 0)):                               # side stems, each with a smaller head
        a = la + 2.3 + k * 2.6 + R.uniform(-0.3, 0.3)
        b0 = pts[2 + k]
        e = b0 + out(a) * R.uniform(0.1, 0.18) + Z * R.uniform(0.12, 0.22)
        P.tube([b0, (b0 + e) / 2 + out(a) * 0.025, e] if lod == 0 else [b0, e], [0.006, 0.005, 0.004] if lod == 0 else [0.006, 0.004], 3, st0, st1, tip=False)
        head(e, R.uniform(0.036, 0.048), 5)
    l0, l1 = srgb('#3f7a2c'), srgb('#74ad42')
    for k in range(3):                                          # broad leaves of three lobes, held out on the lower stem
        a = la + 2.1 * k + R.uniform(-0.4, 0.4)
        p = pts[1 + k % 2]
        L = R.uniform(0.12, 0.17)
        for da, s in ((0, 1.0), (0.75, 0.72), (-0.75, 0.72)) if lod == 0 else ((0, 1.3),):
            P.blade(p, out(a + da), R.uniform(0.25, 0.6), R.uniform(0.5, 0.9), L * s, L * s * 0.62, l0, l1, a=0.5, b=0.8, fold=0.18, segs=2)
    return P.finish(f'flower.umbel.{i}.lod{lod}')


def frond(P, base, o, e0, curl, L, W, c0, c1, segs=12, taper=0.8):
    """a fern frond: a midrib with a saw-tooth leaflet either side of every segment"""
    o = Vector(o).normalized()
    side = Z.cross(o).normalized()
    p = Vector(base)
    mids, frames = [], []
    for i in range(segs + 1):
        t = i / segs
        e = e0 - curl * t
        mids.append(P.v(p, mixc(c0, c1, t)))
        frames.append((Vector(p), o * math.cos(e) + Z * math.sin(e), -o * math.sin(e) + Z * math.cos(e), t))
        p = p + (o * math.cos(e) + Z * math.sin(e)) * (L / segs)
    for i in range(segs):
        p0, d, n, t = frames[i]
        tm = (i + 0.5) / segs
        w = W * (min(1.0, tm * 5) ** 0.6) * (1 - tm) ** taper + 0.012
        col = mixc(c0, c1, tm)
        for s in (-1, 1):
            apex = P.v(p0 + d * (L / segs) * 1.5 + side * s * w - n * w * 0.18, mixc(col, c1, 0.4))
            P.faces.append((mids[i], mids[i + 1], apex) if s > 0 else (mids[i + 1], mids[i], apex))


def fern(seed, i, lod):
    P = Plant(seed)
    R = P.R
    a0 = R.uniform(0, TAU)
    n = 8 + i
    d0, d1, y0, y1 = srgb('#2c682c'), srgb('#62a440'), srgb('#5a9c3a'), srgb('#a3cf5c')
    for k in range(n):
        a = a0 + k * TAU / n + R.uniform(-0.25, 0.25)
        inner = k % 3 == 0
        frond(P, out(a) * 0.02, out(a), R.uniform(1.25, 1.42) if inner else R.uniform(1.0, 1.25), R.uniform(1.1, 1.4) if inner else R.uniform(1.4, 1.8),
              R.uniform(0.5, 0.7) if inner else R.uniform(0.7, 1.0), 0.15 if inner else 0.2, y0 if inner else d0, y1 if inner else d1)
    for k in range(2):                                           # fiddleheads uncurling
        a = a0 + 1.3 + k * 2.9
        frond(P, (0, 0, 0), out(a), 1.5, 4.6, R.uniform(0.28, 0.4), 0.035, y0, y1, segs=10, taper=0.3)
    return P.finish(f'fern.{i}.lod{lod}', sway=0.1, shade=0.45)


def broadleaf(seed, i, lod):
    P = Plant(seed)
    R = P.R
    a0 = R.uniform(0, TAU)
    n = 6 + i
    edge, mid, rib = srgb('#225a2a'), srgb('#3c8236'), srgb('#74ad52')
    for k in range(n):
        a = a0 + k * 2.4 + R.uniform(-0.2, 0.2)                 # a spiral: each leaf turned 137° from the last
        big = 1 - 0.45 * k / n
        e0 = 1.35 - 0.6 * big + R.uniform(-0.1, 0.1)
        stalk = R.uniform(0.07, 0.16) * big
        hub = (out(a) * math.cos(e0) + Z * math.sin(e0)) * stalk
        P.tube([Vector((0, 0, 0)), hub], [0.007, 0.005], 4, ST0, ST1, tip=False)
        L = R.uniform(0.3, 0.44) * (0.6 + 0.4 * big)
        P.blade(hub, out(a), e0 - 0.1, R.uniform(0.8, 1.3), L * 1.15, L * 0.7, edge, mid, a=0.42, b=0.65, fold=0.16, segs=5, mid=rib, wave=0.035, twist=R.uniform(-0.3, 0.3))
    return P.finish(f'plant.broadleaf.{i}.lod{lod}', sway=0.08, shade=0.45)


def reed(seed, i, lod):
    P = Plant(seed)
    R = P.R
    g0, g1, dry = srgb('#3f7030'), srgb('#7fa243'), srgb('#c2b866')
    for k in range(13 + 2 * i):
        a = R.uniform(0, TAU)
        b = out(R.uniform(0, TAU)) * R.uniform(0, 0.16)
        L = R.uniform(0.9, 1.7)
        P.blade(b, out(a), R.uniform(1.25, 1.5), R.uniform(0.25, 0.9), L, 0.034, g0, mixc(g1, dry, R.uniform(0.1, 0.9)), a=0.12, b=0.9, fold=0.35, segs=5, twist=R.uniform(-0.6, 0.6))
    head0, head1 = srgb('#5a3620'), srgb('#7d5030')
    for k in range(3 + i):
        a = R.uniform(0, TAU)
        b = out(R.uniform(0, TAU)) * R.uniform(0, 0.12)
        H = R.uniform(1.25, 1.85)
        pts = P.stem(b, out(a) * R.uniform(0.02, 0.14), H, 0.008, 0.005, g0, g1, sides=4, segs=4)
        d = (pts[-1] - pts[-2]).normalized()
        P.bulb(pts[-1] - d * 0.12, 0.022, 0.085, head0, head1, sides=6, rings=3, axis=d)
        P.tube([pts[-1] - d * 0.04, pts[-1] + d * 0.09], [0.004, 0.002], 3, srgb('#a89a5a'), srgb('#a89a5a'))
    return P.finish(f'reed.{i}.lod{lod}', sway=0.2, power=1.5, shade=0.4)


def wheat(seed, i, lod):
    P = Plant(seed)
    R = P.R
    s0, s1 = srgb('#9c8a3a'), srgb('#d8bd52')
    gold, deep, pale = srgb('#e6c348'), srgb('#b48a26'), srgb('#f2dc86')
    n = (8 + i) if lod == 0 else 5
    for k in range(n):
        a = k * 2.4 + R.uniform(-0.3, 0.3)
        b = out(a) * R.uniform(0.02, 0.13)
        H = R.uniform(0.72, 0.98)
        pts = P.stem(b, out(a + R.uniform(-0.5, 0.5)) * R.uniform(0.05, 0.2), H, 0.007, 0.005, s0, s1, sides=3, segs=3 if lod == 0 else 1)
        d = (pts[-1] - pts[-2]).normalized()
        d = (d + out(a) * 0.35 - Z * 0.1).normalized()            # the ear nods outward
        L = R.uniform(0.2, 0.26)
        ref = Z if abs(d.z) < 0.9 else Vector((1, 0, 0))
        u = d.cross(ref).normalized()
        w = d.cross(u)
        if lod == 0:
            # two crossed cards with a chevron outline: grains standing out left and right, a dark notch between them
            rows = 6
            for side in (u, w):
                spine = [P.v(pts[-1] + d * L * j / rows, mixc(deep, gold, 0.5)) for j in range(rows + 1)]
                for sgn in (-1, 1):
                    for j in range(rows):
                        wd = 0.042 * (0.7 + 0.3 * math.sin(math.pi * (j + 0.5) / rows))
                        apex = P.v(pts[-1] + d * L * (j + 0.95) / rows + side * sgn * wd, pale if j % 2 else gold)
                        P.faces.append((spine[j], spine[j + 1], apex) if sgn > 0 else (spine[j + 1], spine[j], apex))
            tip = pts[-1] + d * L
            for q in range(3):                                   # the beard
                e = tip + (d + (u * math.cos(q * 2.1) + w * math.sin(q * 2.1)) * 0.3).normalized() * 0.09
                P.tube([tip - d * 0.02, e], [0.003, 0.001], 3, gold, pale)
            if k % 2 == 0:                                       # a strap leaf off the stalk
                P.blade(pts[1], out(a + 1.5), 1.0, 1.3, R.uniform(0.25, 0.35), 0.022, s0, srgb('#b7b04e'), a=0.15, b=0.9, fold=0.3, segs=3)
        else:
            c = pts[-1] + d * L * 0.5
            ring = [P.v(c + (u * math.cos(q * TAU / 4) + w * math.sin(q * TAU / 4)) * 0.034, gold) for q in range(4)]
            lo_, hi_ = P.v(pts[-1], deep), P.v(pts[-1] + d * (L + 0.06), pale)
            for q in range(4):
                P.faces += [(lo_, ring[(q + 1) % 4], ring[q]), (ring[q], ring[(q + 1) % 4], hi_)]
    return P.finish(f'crop.wheat.{i}.lod{lod}', sway=0.22, power=1.6, shade=0.3)


def cabbage(seed, i, lod):
    P = Plant(seed)
    R = P.R
    a0 = R.uniform(0, TAU)
    edge, mid, rib = srgb('#2f7a36'), srgb('#58a046'), srgb('#a9cf80')
    r = R.uniform(0.11, 0.135)
    P.bulb((0, 0, r * 0.95), r * (1.0 if lod == 0 else 1.12), r * 0.88, srgb('#7fb552'), srgb('#bcd884'), sides=8 if lod == 0 else 5, rings=3 if lod == 0 else 2)
    for k in range(4 if lod == 0 else 0):                        # the head's wrapping leaves, tight against it
        a = a0 + k * TAU / 4 + 0.4
        P.blade(out(a) * r * 0.55 + Z * 0.02, out(a), 1.25, -0.9, r * 2.0, r * 1.5, srgb('#6aa648'), srgb('#a6cc74'), a=0.45, b=0.45, fold=-0.12, segs=4, mid=rib)
    for k in range(7 + i if lod == 0 else 5):                    # the open outer leaves (from a distance: five broad ones)
        a = a0 + k * (2.4 if lod == 0 else TAU / 5) + R.uniform(-0.2, 0.2)
        P.blade(out(a) * 0.03 + Z * 0.01, out(a), R.uniform(0.4, 0.75), R.uniform(-0.45, 0.3), R.uniform(0.3, 0.37), R.uniform(0.24, 0.3) * (1.0 if lod == 0 else 1.35), edge, mid, a=0.42, b=0.4, fold=0.12, segs=4 if lod == 0 else 2, mid=rib, wave=0.05 if lod == 0 else 0.0)
    return P.finish(f'crop.cabbage.{i}.lod{lod}', sway=0.02, shade=0.4)


# kind, maker, seeds, levels: the kinds scattered by the thousand get a second, far level of some tens of triangles
PLANTS = [('flower.daisy', daisy, [11, 12, 13], 1), ('flower.poppy', poppy, [21, 22, 23], 1), ('flower.lupine', lupine, [31, 32, 33], 2),
          ('flower.buttercup', buttercup, [41, 42, 43], 2), ('flower.umbel', umbel, [51, 52, 53], 2), ('fern', fern, [61, 62, 63], 1),
          ('plant.broadleaf', broadleaf, [71, 72, 73], 1), ('reed', reed, [81, 82, 83], 1), ('crop.wheat', wheat, [91, 92, 93], 2),
          ('crop.cabbage', cabbage, [101, 102], 2)]


def main():
    global MAT
    args = lib.argv()
    outp = args[0] if args else 'assets/plants.glb'
    lib.reset()
    MAT = lib.material('color')
    objs, firsts = [], []
    only = os.environ.get('ONLY')
    for kind, fn, seeds, levels in PLANTS:
        if only and kind not in only.split(','):
            continue
        for i, s in enumerate(seeds):
            made = [fn(s, i, l) for l in range(levels)]
            objs += made
            if i == 0:
                firsts.append(made[0])
            print(kind, i, [lib.tri_count(o) for o in made], flush=True)
    lib.export_glb(outp, objs)
    if len(args) > 1:
        lib.preview(args[1], firsts, cols=5, size=(1800, 900))


main()
