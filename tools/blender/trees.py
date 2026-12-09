# Broadleaf trees and bushes, after Breath of the Wild's (refs: Zelda Wiki "BotW Tree Model 2…7" — the green
# broadleaf with a gnarled, flared trunk forking low into heavy boughs under pads of leaf cards; the bare tree,
# which shows the skeleton: two or three limbs, each dividing twice, tapering to twigs).
#   tree.oak    ~10 m: trunk forks at a third of its height into 3–5 boughs, a domed crown of leaf pads
#   tree.big    ~13 m landmark: short thick trunk, long near-level boughs, a wide umbrella
#   tree.birch  ~9 m: a slender pale leader with short side branches, a narrow crown
#   tree.pine   10–13 m conifer: tiers of drooping pointed skirts on a straight trunk (see pine())
#   bush        ~1.5 m: leaf pads from the ground, no trunk to speak of
# Wood: a skeleton of nodes with radii, skinned into one mesh (Skin modifier: real forks, not stuck-together tubes),
# bark colour, occlusion and moss in vertex colours (material "bark"). Leaves: cards on the leaf atlas (material
# "leaf") laid like shingles over a lobe at every branch end, their normals bent toward the lobe's and the crown's
# outward direction so a crown shades as a few soft volumes; darker inside and underneath, lighter on top.
# _SWAY grows with height and reach. Each LOD level is the same tree with fewer, larger cards and lighter wood.
#
#   blender -b -P tools/blender/trees.py -- assets/trees.glb [preview.png]
import bpy, bmesh, math, random, sys, os
from mathutils import Vector, Matrix, noise
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import lib

UP = Vector((0, 0, 1))


def perp(d, R):
    """a random unit vector perpendicular to d"""
    a = Vector((R.uniform(-1, 1), R.uniform(-1, 1), R.uniform(-1, 1)))
    p = a - d * a.dot(d)
    return p.normalized() if p.length > 1e-6 else perp(d, R)


def lerp(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


class Skeleton:
    def __init__(self):
        self.pos, self.rad, self.par, self.depth, self.lobes = [], [], [], [], []

    def add(self, p, r, parent, depth):
        self.pos.append(Vector(p))
        self.rad.append(r)
        self.par.append(parent)
        self.depth.append(depth)
        return len(self.pos) - 1


def grow(R, S):
    """the tree's wood as nodes (position, radius, parent) and its leaf lobes [(centre, radius, depth)]"""
    sk = Skeleton()
    seg = S['seg']
    base = sk.add((0, 0, -0.5), S['r0'] * 1.25, -1, 0)
    foot = sk.add((0, 0, 0.15), S['r0'] * 1.12, base, 0)
    for k in range(S.get('roots', 0)):                      # buttress roots: the flare where the trunk meets the ground
        a = k / S['roots'] * math.tau + R.uniform(-0.3, 0.3)
        d = S['r0'] * R.uniform(1.5, 2.1)
        mid = sk.add((math.cos(a) * d * 0.55, math.sin(a) * d * 0.55, 0.12), S['r0'] * 0.5, foot, 0)
        sk.add((math.cos(a) * d, math.sin(a) * d, -0.25), S['r0'] * 0.26, mid, 0)

    def shoot(start, d, length, r0, depth, tropism):
        """a branch from node `start`: bends as it goes, tapers to a twig, forks along its outer half, ends in a lobe"""
        n = max(2, round(length / seg))
        p, last, kids = sk.pos[start].copy(), start, []
        spec = S['levels'][depth - 1] if depth >= 1 else None
        forks = spec['forks'] if spec else 0
        fork_at = sorted(R.sample(range(max(1, n // 3), n), min(forks, n - max(1, n // 3)))) if forks else []
        for s in range(n):
            t = (s + 1) / n
            d = (d + UP * tropism + perp(d, R) * S['jitter']).normalized()
            p = p + d * (length / n)
            r = r0 * (1 - 0.72 * t ** 0.9)
            last = sk.add(p, max(r, S['tip']), last, depth)
            if s in fork_at and depth < len(S['levels']):
                nxt = S['levels'][depth]
                side = (d * math.cos(nxt['angle']) + perp(d, R) * math.sin(nxt['angle'])).normalized()
                kids.append((last, side, length * nxt['len'] * R.uniform(0.8, 1.15), r * 0.8, depth + 1))
        if depth >= 1:
            sk.lobes.append((p + d * S['lobe'] * 0.25, S['lobe'] * R.uniform(0.8, 1.15) * (1.0 if depth > 1 else 1.15), depth))
        for a in kids:
            shoot(*a, S['tropism'])
        return last

    # trunk: a little sinuous, leaning; a leader keeps going to the top with side branches, else it forks
    d = (UP + Vector((R.uniform(-1, 1), R.uniform(-1, 1), 0)) * S['lean']).normalized()
    p, last, r = sk.pos[foot].copy(), foot, S['r0']
    H = S['trunk']
    n = max(2, round(H / seg))
    for s in range(n):
        t = (s + 1) / n
        d = (d + perp(d, R) * S['wobble'] + UP * 0.12).normalized()
        p = p + d * (H / n)
        r = S['r0'] * (1 - (1 - S['taper']) * t)
        last = sk.add(p, r, last, 0)
    L1 = S['levels'][0]
    if S.get('leader'):
        # the leader runs on, thinning, throwing a side branch every step or two all the way up
        top_len, m = S['leader'], max(3, round(S['leader'] / seg))
        az = R.uniform(0, math.tau)
        for s in range(m):
            t = (s + 1) / m
            d = (d + perp(d, R) * S['wobble'] * 0.6 + UP * 0.2).normalized()
            p = p + d * (top_len / m)
            last = sk.add(p, max(S['tip'], r * (1 - 0.85 * t)), last, 0)
            if s % 2 == 0 or R.random() < 0.4:
                az += 2.4 + R.uniform(-0.4, 0.4)
                side = (Vector((math.cos(az), math.sin(az), 0)) * math.sin(L1['angle']) + UP * math.cos(L1['angle'])).normalized()
                shoot(last, side, L1['len'] * (1 - 0.55 * t) * R.uniform(0.85, 1.15), r * (1 - 0.8 * t) * 0.55 + S['tip'], 1, S['tropism'])
        sk.lobes.append((p, S['lobe'] * 0.9, 1))
    else:
        k = L1['count']
        az = R.uniform(0, math.tau)
        for b in range(k):
            a = az + b / k * math.tau + R.uniform(-0.35, 0.35)
            ang = L1['angle'] * R.uniform(0.8, 1.2) * (0.45 if b == 0 and k > 3 else 1.0)   # one bough keeps climbing: the crown's top
            side = (Vector((math.cos(a), math.sin(a), 0)) * math.sin(ang) + UP * math.cos(ang)).normalized()
            shoot(last, side, L1['len'] * R.uniform(0.85, 1.15), r * (0.62 if k > 2 else 0.75), 1, S['tropism'])
    return sk


def wood_mesh(sk, name, max_depth, min_rad, subdiv):
    """skin the skeleton (nodes deeper than max_depth or thinner than min_rad are left out: lighter LOD levels)"""
    keep = [i for i in range(len(sk.pos)) if sk.depth[i] <= max_depth and (sk.rad[i] >= min_rad or sk.depth[i] == 0)]
    idx = {i: k for k, i in enumerate(keep)}
    me = bpy.data.meshes.new(name)
    me.from_pydata([sk.pos[i] for i in keep], [(idx[sk.par[i]], idx[i]) for i in keep if sk.par[i] in idx], [])
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    lib.modifier(ob, 'SKIN', use_smooth_shade=True, branch_smoothing=0.6)
    sv = me.skin_vertices[0].data
    for k, i in enumerate(keep):
        sv[k].radius = (sk.rad[i], sk.rad[i])
        sv[k].use_root = (sk.par[i] == -1)
    if subdiv:
        lib.modifier(ob, 'SUBSURF', levels=subdiv)
    lib.apply_modifiers(ob)
    return ob


def bark_colors(ob, S, seed):
    """bark: its own colour mottled in long vertical streaks, moss up the weather side and on top of the boughs,
    darker where it is occluded (crotches, under boughs, the foot)"""
    ao = lib.ambient_occlusion(ob, rays=20, dist=1.2, ground=0.0)
    dark, light, moss = lib.srgb(S['bark'][0]), lib.srgb(S['bark'][1]), lib.srgb('#6f7a3c')
    patch = lib.srgb(S['bark'][2]) if len(S['bark']) > 2 else None

    def col(i, v):
        p = v.co
        a = math.atan2(p.y, p.x)
        n1 = noise.noise(Vector((a * 1.3, p.z * 0.35, seed)))
        c = lerp(dark, light, 0.5 + 0.5 * max(-1, min(1, n1 * 1.6)))
        if patch and noise.noise(Vector((a * 2.0, p.z * 3.2, seed + 9))) > 0.28:
            c = patch                                   # birch: dark lenticel bands on white bark
        m = max(0.0, min(1.0, noise.noise(Vector((p.x * 0.5, p.y * 0.5, p.z * 0.25 + seed))) * 1.5 + 0.1)) * S.get('moss', 0.5)
        m *= 0.35 + 0.65 * max(0.0, v.normal.z)
        c = lerp(c, moss, m)
        k = 0.45 + 0.55 * ao[i]
        return (c[0] * k, c[1] * k, c[2] * k)
    lib.set_color(ob, col)


def crown_extent(sk):
    cs = [c for c, r, d in sk.lobes]
    cz = sum(c.z for c in cs) / len(cs)
    centre = Vector((sum(c.x for c in cs) / len(cs), sum(c.y for c in cs) / len(cs), cz))
    rad = max((c - centre).length + r for c, r, d in sk.lobes)
    top = max(c.z + r for c, r, d in sk.lobes)
    return centre, rad, top


def leaf_cards(sk, S, R, share, grow_k):
    """cards over every lobe; `share` of them are kept (the same ones first at every level) and grown by grow_k"""
    centre, crad, top = crown_extent(sk)
    low = min(c.z - r for c, r, d in sk.lobes)
    verts, faces, uvs, normals, colors, sways = [], [], [], [], [], []
    dark, mid, light = (lib.srgb(c) for c in S['leaf'])
    for li, (c, r, depth) in enumerate(sk.lobes):
        RL = random.Random(R.random() * 1e9)
        hue = RL.uniform(0.9, 1.08)
        n = S['cards']
        for k in range(n):
            # shingled over the lobe's upper three quarters, a few through its middle so it is not hollow from below
            u = RL.random()
            z = 1 - 1.55 * ((k + 0.5) / n) if k >= 2 else RL.uniform(-0.2, 0.4)
            a = k * 2.399963 + RL.uniform(-0.4, 0.4)
            rr = math.sqrt(max(0.0, 1 - z * z))
            d = Vector((rr * math.cos(a), rr * math.sin(a), z * S.get('flat', 0.8)))
            keep = RL.random()                                   # drawn for every card so levels share the stream
            dist = r * (RL.uniform(0.55, 0.85) if k >= 2 else RL.uniform(0.0, 0.3))
            pc = c + d * dist
            fn = (d * 0.75 + UP * 0.45 + Vector((RL.uniform(-1, 1), RL.uniform(-1, 1), RL.uniform(-1, 1))) * 0.35).normalized()
            size = r * S['leafsize'] * RL.uniform(0.85, 1.2) * grow_k
            roll = RL.uniform(0, math.tau)
            if keep > share:
                continue
            ax = perp(fn, RL) if False else (fn.cross(UP).normalized() if abs(fn.z) < 0.95 else Vector((1, 0, 0)))
            ay = fn.cross(ax).normalized()
            ax, ay = ax * math.cos(roll) + ay * math.sin(roll), ay * math.cos(roll) - ax * math.sin(roll)
            base = len(verts)
            for (sx, sy, uu, vv) in ((-1, -1, 0.0, 0.0), (1, -1, 0.5, 0.0), (1, 1, 0.5, 1.0), (-1, 1, 0.0, 1.0)):
                p = pc + ax * (sx * size * 0.5) + ay * (sy * size * 0.5)
                verts.append(p)
                uvs.append((uu, vv))
                out = (p - c)
                nn = (out.normalized() * 0.5 + (p - centre).normalized() * 0.45 + UP * 0.3).normalized()
                normals.append(nn)
                # colour: light on top and outside, dark underneath and within (the read of a lit volume)
                h = max(0.0, min(1.0, (p.z - low) / max(1e-3, top - low)))
                o = max(0.0, min(1.0, (p - centre).length / crad))
                t = max(0.0, min(1.0, 0.25 + 0.45 * nn.z + 0.3 * o + 0.25 * (h - 0.5)))
                col = lerp(dark, mid, min(1.0, t * 2)) if t < 0.5 else lerp(mid, light, (t - 0.5) * 2)
                colors.append(tuple(min(1.0, v * hue) for v in col))
                sways.append(S['sway'] * (max(0.0, p.z) / top) ** 1.7 + 0.04 * Vector((p.x, p.y, 0)).length / crad + 0.05)
            faces.append((base, base + 1, base + 2, base + 3))
    return verts, faces, uvs, normals, colors, sways


def leaf_mesh(name, data, mat):
    verts, faces, uvs, normals, colors, sways = data
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    uv = me.uv_layers.new(name='UVMap')
    for poly in me.polygons:
        for li in poly.loop_indices:
            uv.data[li].uv = uvs[me.loops[li].vertex_index]
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    me.materials.append(mat)
    for p in me.polygons:
        p.use_smooth = True
    me.normals_split_custom_set_from_vertices(normals)
    lib.set_color(ob, colors)
    lib.set_float(ob, '_SWAY', sways)
    return ob


def leaf_blobs(sk, S, name, mat):
    """the far level's foliage: every lobe as a squashed 42-vertex ball in the same colours (material "foliage": no
    alpha, lit like leaves), a little larger than the lobe so the crown keeps its mass and outline"""
    centre, crad, top = crown_extent(sk)
    low = min(c.z - r for c, r, d in sk.lobes)
    dark, mid, light = (lib.srgb(c) for c in S['leaf'])
    bm = bmesh.new()
    cols, nrms, sways = [], [], []
    for li, (c, r, depth) in enumerate(sk.lobes):
        RL = random.Random(li * 977 + 13)
        hue = RL.uniform(0.9, 1.08)
        made = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0)
        for v in made['verts']:
            d = v.co.copy()
            p = c + Vector((d.x * r * 1.12, d.y * r * 1.12, d.z * r * 0.95 * S.get('flat', 0.8) + r * 0.1))
            v.co = p
            nn = (d * 0.55 + (p - centre).normalized() * 0.45 + UP * 0.25).normalized()
            h = max(0.0, min(1.0, (p.z - low) / max(1e-3, top - low)))
            o = max(0.0, min(1.0, (p - centre).length / crad))
            t = max(0.0, min(1.0, 0.25 + 0.45 * nn.z + 0.3 * o + 0.25 * (h - 0.5)))
            col = lerp(dark, mid, min(1.0, t * 2)) if t < 0.5 else lerp(mid, light, (t - 0.5) * 2)
            cols.append(tuple(min(1.0, x * hue * 0.92) for x in col))
            nrms.append(nn)
            sways.append(S['sway'] * (max(0.0, p.z) / top) ** 1.7 + 0.04 * Vector((p.x, p.y, 0)).length / crad)
    bm.verts.index_update()
    ob = lib.new_object(name, bm, mat)
    ob.data.normals_split_custom_set_from_vertices(nrms)
    lib.set_color(ob, cols)
    lib.set_float(ob, '_SWAY', sways)
    return ob


def tree(kind, i, seed, S):
    out = []
    for lod, (share, grow_k, depth, minr, subdiv, ratio) in enumerate(S['lods']):   # ratio: wood triangle budget
        R = random.Random(seed)
        sk = grow(R, S)
        name = f'{kind}.{i}.lod{lod}'
        parts = []
        if S.get('wood', True):
            wood = wood_mesh(sk, name + '.wood', depth, minr, subdiv)
            n = lib.tri_count(wood)
            if n > ratio:                               # `ratio` is this level's triangle budget for the wood
                lib.modifier(wood, 'DECIMATE', ratio=ratio / n)
                lib.apply_modifiers(wood)
            wood.data.materials.append(BARK)
            bark_colors(wood, S, seed)
            centre, crad, top = crown_extent(sk)
            lib.set_float(wood, '_SWAY', lambda k, v: S['sway'] * (max(0.0, v.co.z) / top) ** 1.7 + 0.02 * Vector((v.co.x, v.co.y, 0)).length / crad)
            # zero normals on the wood are fine; uv unused
            parts.append(wood)
        if share > 0:
            parts.append(leaf_mesh(name + '.leaf', leaf_cards(sk, S, random.Random(seed + 1), share, grow_k), LEAF))
        else:
            parts.append(leaf_blobs(sk, S, name + '.leaf', FOLIAGE))
        ob = lib.join(parts, name)
        out.append(ob)
    return out


OAK = dict(seg=0.5, r0=0.52, taper=0.74, tip=0.035, trunk=2.7, lean=0.07, wobble=0.12, jitter=0.11, tropism=0.07, roots=5, lobe=1.9, cards=14, leafsize=1.15, flat=0.75,
           levels=[dict(count=4, angle=math.radians(58), len=4.3, forks=2), dict(angle=math.radians(42), len=0.6, forks=2), dict(angle=math.radians(45), len=0.6, forks=0)],
           bark=('#4a3f33', '#74654f'), moss=0.55, leaf=('#1d4020', '#356426', '#6f983a'), sway=0.5,
           lods=[(1.0, 1.0, 9, 0.0, 1, 2600), (0.65, 1.22, 2, 0.06, 0, 700), (0, 0, 1, 0.1, 0, 220)])
BIG = dict(OAK, r0=0.85, trunk=3.3, taper=0.78, roots=6, lobe=2.3, cards=15, leafsize=1.15, tropism=0.04, flat=0.6,
           levels=[dict(count=5, angle=math.radians(68), len=6.4, forks=3), dict(angle=math.radians(40), len=0.55, forks=2), dict(angle=math.radians(45), len=0.55, forks=0)],
           lods=[(1.0, 1.0, 9, 0.0, 1, 3600), (0.65, 1.22, 2, 0.08, 0, 900), (0, 0, 1, 0.14, 0, 280)])
BIRCH = dict(seg=0.45, r0=0.17, taper=0.8, tip=0.02, trunk=3.2, leader=5.6, lean=0.04, wobble=0.035, jitter=0.1, tropism=-0.02, roots=0, lobe=0.95, cards=9, leafsize=1.15, flat=1.0,
             levels=[dict(count=0, angle=math.radians(58), len=1.9, forks=1), dict(angle=math.radians(40), len=0.6, forks=0)],
             bark=('#cfcabb', '#e6e2d4', '#3a342e'), moss=0.0, leaf=('#28501f', '#4a7a2c', '#8cb048'), sway=0.75,
             lods=[(1.0, 1.0, 9, 0.0, 1, 1400), (0.65, 1.22, 2, 0.02, 0, 420), (0, 0, 1, 0.03, 0, 140)])

BARK = LEAF = FOLIAGE = None


def bush(i, seed):
    out = []
    for lod, (share, grow_k) in enumerate(((1.0, 1.0), (0.6, 1.25))):
        R = random.Random(seed)
        sk = Skeleton()
        for k in range(R.randint(5, 7)):
            a, d = R.uniform(0, math.tau), R.uniform(0.0, 0.75)
            sk.lobes.append((Vector((math.cos(a) * d, math.sin(a) * d, R.uniform(0.35, 0.8))), R.uniform(0.5, 0.75), 1))
        S = dict(cards=8, leafsize=1.3, flat=0.9, leaf=('#1c3e1f', '#336026', '#6a9238'), sway=0.25)
        ob = leaf_mesh(f'bush.{i}.lod{lod}', leaf_cards(sk, S, random.Random(seed + 1), share, grow_k), LEAF)
        out.append(ob)
    return out


def pine(i, seed):
    """a conifer after BotW's (ref: refs/faron.png, the two spruces by the mossy boulders): a slender straight trunk,
    bare for its lowest quarter, under tiers of drooping, pointed skirts that shrink to a spire; needle sprays lie on
    the skirts and stick out past their rims. Levels: every spray (the skirts are hidden under them from close by) · one in six, larger · skirts only · every
    other skirt, evened out to six points (far forest)."""
    out = []
    dkA, dkB, tipc, under, bark = (lib.srgb(c) for c in ('#1f3a22', '#35592f', '#7f9d4a', '#243f2a', '#5a4332'))
    for lod in range(4):
        R = random.Random(seed)
        H = R.uniform(9.5, 13.5)
        verts, faces, uvs, normals, colors, sways, mats = [], [], [], [], [], [], []

        def sway(p):
            return (max(p.z, 0.0) / H) ** 2 * 0.4

        def vert(p, n, c, uv=(0.0, 0.0), extra=0.0):
            verts.append(Vector(p)); normals.append(Vector(n).normalized()); colors.append(c); uvs.append(uv); sways.append(sway(Vector(p)) + extra)
            return len(verts) - 1

        # trunk: a tapering tube with a slight lean
        lean = Vector((R.uniform(-0.03, 0.03), R.uniform(-0.03, 0.03), 0))
        sides = [8, 6, 4, 3][lod]
        rings = [(-0.4, 0.34), (H * 0.3, 0.24), (H * 0.65, 0.14), (H * 0.97, 0.03)]
        ring_ids = []
        for z, r in rings:
            ids = []
            for k in range(sides):
                a = k / sides * math.tau
                n = Vector((math.cos(a), math.sin(a), 0.15))
                tone = 0.85 + 0.3 * (0.5 + 0.5 * noise.noise(Vector((a * 2, z * 0.8, seed))))
                ids.append(vert(lean * z + Vector((math.cos(a) * r, math.sin(a) * r, z)), n, tuple(v * tone for v in bark)))
            ring_ids.append(ids)
        for a, b in zip(ring_ids, ring_ids[1:]):
            for k in range(sides):
                faces.append((a[k], a[(k + 1) % sides], b[(k + 1) % sides], b[k])); mats.append(0)
        tiers = R.randint(10, 12)
        spikes = 9
        for t in range(tiers):
            u = t / (tiers - 1)
            z0 = H * (0.27 + 0.73 * u) + 0.4
            Rr = (1 - u) ** 0.95 * R.uniform(2.1, 2.6) + 0.26
            drop = 0.75 + Rr * 0.5
            rot = R.uniform(0, math.tau)
            topc = lerp(dkA, dkB, 0.3 + 0.7 * u)
            off = lean * z0 + Vector((R.uniform(-0.5, 0.5) * Rr * 0.12, R.uniform(-0.5, 0.5) * Rr * 0.12, 0))
            star = [(rot + k / spikes * math.tau + R.uniform(-0.12, 0.12), Rr * R.uniform(0.75, 1.2), drop * R.uniform(0.75, 1.25), R.uniform(0.5, 0.85)) for k in range(spikes)]
            cards = [(R.uniform(0, math.tau), Rr * (0.3 + 0.8 * math.sqrt(R.random())), R.uniform(0.2, 0.5), R.uniform(-0.5, 0.5), R.uniform(-0.5, 0.5), Rr * R.uniform(0.42, 0.62), R.uniform(0.85, 1.05)) for _ in range(spikes * 6)]
            if lod == 3 and t % 2 and t < tiers - 1:        # the far forest keeps every other skirt, drawn deeper to close the gap
                continue
            if lod == 3 and t < tiers - 1:
                drop *= 1.7
            ns = 6 if lod == 3 else spikes
            T = vert(off + Vector((0, 0, z0)), (0, 0, 1), topc)
            U = vert(off + Vector((0, 0, z0 - drop * 0.55)), (0, 0, 0.15), under) if lod < 2 else -1
            tu, nu, td, nd = [], [], [], []
            for k in range(ns):
                a, rr, dy, mix = star[k] if lod < 3 else (rot + k / ns * math.tau, Rr * 0.98, drop, 0.7)
                a2 = a + math.pi / ns
                re = rr if lod < 2 else rr * 1.12
                tp = off + Vector((math.cos(a) * re, math.sin(a) * re, z0 - dy))
                npt = off + Vector((math.cos(a2) * rr * 0.6, math.sin(a2) * rr * 0.6, z0 - dy * 0.66))
                tn, nn = (math.cos(a) * 0.6, math.sin(a) * 0.6, 0.8), (math.cos(a2) * 0.45, math.sin(a2) * 0.45, 0.89)
                tu.append(vert(tp, tn, lerp(topc, tipc, mix), extra=0.05))
                nu.append(vert(npt, nn, topc if lod < 2 else lerp(topc, tipc, 0.25)))
                if lod < 2:                              # undersides keep an outward normal: shaded by the skirt above, not black
                    td.append(vert(tp, (tn[0], tn[1], 0.1), under, extra=0.05))
                    nd.append(vert(npt, (nn[0], nn[1], 0.1), under))
            for k in range(ns):
                k2 = (k + 1) % ns
                faces.append((T, tu[k], nu[k])); mats.append(0)
                faces.append((T, nu[k], tu[k2])); mats.append(0)
                if lod < 2:
                    faces.append((U, nd[k], td[k])); mats.append(0)
                    faces.append((U, td[k2], nd[k])); mats.append(0)
            if lod >= 2:
                continue
            for c, (a, rad, down, nx, ny, sz, tone) in enumerate(cards):
                if lod == 1 and c % 6:
                    continue
                sz *= 1.6 if lod else 1.0
                P = off + Vector((math.cos(a) * rad, math.sin(a) * rad, z0 - drop * (rad / Rr) * 0.8 + 0.14))
                outd = Vector((math.cos(a), math.sin(a), -down)).normalized()
                nrm = Vector((math.cos(a) * 0.5 + nx * 0.4, math.sin(a) * 0.5 + ny * 0.4, 0.85)).normalized()
                ax = outd.cross(nrm).normalized()
                base = P - outd * sz * 0.45
                k = max(0.0, min(1.0, rad / Rr))
                col = tuple(v * tone for v in lerp(topc, tipc, 0.08 + 0.4 * k))
                ids = [vert(base + ax * (x * sz * 0.6) + outd * (y * sz * 1.2), nrm, col, (0.5 + uu * 0.5, vv), 0.04 * y) for x, y, uu, vv in ((-1, 0, 0, 0), (1, 0, 1, 0), (1, 1, 1, 1), (-1, 1, 0, 1))]
                faces.append(tuple(ids)); mats.append(1)
        name = f'tree.pine.{i}.lod{lod}'
        me = bpy.data.meshes.new(name)
        me.from_pydata(verts, [], faces)
        me.materials.append(BARK); me.materials.append(LEAF)
        uv = me.uv_layers.new(name='UVMap')
        for poly in me.polygons:
            poly.use_smooth = True
            poly.material_index = mats[poly.index]
            for li in poly.loop_indices:
                uv.data[li].uv = uvs[me.loops[li].vertex_index]
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        me.normals_split_custom_set_from_vertices(normals)
        lib.set_color(ob, colors)
        lib.set_float(ob, '_SWAY', sways)
        out.append(ob)
    return out


def main():
    global BARK, LEAF, FOLIAGE
    args = lib.argv()
    out = args[0] if args else 'assets/trees.glb'
    lib.reset()
    BARK, LEAF, FOLIAGE = lib.material('bark'), lib.material('leaf'), lib.material('foliage')
    objs, firsts = [], {}
    only = os.environ.get('ONLY')
    for kind, S, seeds in (('tree.oak', OAK, [3, 14, 27]), ('tree.big', BIG, [6, 19]), ('tree.birch', BIRCH, [2, 9, 21])):
        if only and kind != only:
            continue
        for i, s in enumerate(seeds):
            made = tree(kind, i, s, S)
            objs += made
            firsts.setdefault(kind, []).append(made[0])
            print(kind, i, [lib.tri_count(o) for o in made], flush=True)
    if not only or only == 'tree.pine':
        for i, sd in enumerate([5, 16, 28]):
            made = pine(i, sd)
            objs += made
            firsts.setdefault('tree.pine', []).append(made[0])
            print('tree.pine', i, [lib.tri_count(o) for o in made], flush=True)
    if not only or only == 'bush':
        for i, s in enumerate([4, 12, 30]):
            made = bush(i, s)
            objs += made
            firsts.setdefault('bush', []).append(made[0])
            print('bush', i, [lib.tri_count(o) for o in made], flush=True)
    lib.export_glb(out, objs)
    if len(args) > 1:
        for tag, group in firsts.items():
            lib.preview(args[1].replace('.png', f'_{tag}.png'), group, cols=4, size=(1600, 800))


main()
