# Hateno-style houses, each design after a reference (Zelda Wiki):
#   house.0  the chief's house — "TotK Village Chief's House": a low, wide house under a big roof, a slim square
#            tower with stone quoins and a steep pyramid roof at its front corner, a tall chimney
#   house.1  the inn — "TotK The Great Ton Pu Inn": two storeys, three dormers, a wing behind, a pergola at the door
#   house.2  pasture cottage — "BotW Hateno Pasture House Exterior": gable to the street, a vine-grown pergola over
#            the door, rough stone at the corners and foot, a tall propped chimney behind, a lean-to at the side
#   house.3  shop cottage — "TotK East Wind": eave to the street, a little tiled canopy over the door, a tall
#            chimney propped with poles against one gable, a cloth banner
#   house.4  tower cottage — "TotK Kochi Dye Shop" and "TotK Silo": a cottage with a round plastered tower under a
#            conical roof of wooden shingles
#   house.5  a second small cottage (the pasture cottage's plan, mirrored and shorter, without the lean-to)
#   wall.yard, arch  "TotK Village Chief's House": a low rubble wall under a rounded plaster coping; a stone arch gate
#   windmill  the windmills behind "TotK Kochi Dye Shop": a stout round tower, conical roof, four arms with triangular sails
# How they are made: walls are solid plaster blocks with softly rounded corners; doors and windows are cut out of
# them (boolean difference), so every opening has a real reveal; roofs are thick tiled slabs in half-metre courses
# with a sagging ridge, capped with half-round ridge tiles, on dark timber (bargeboards, purlin ends); chimneys taper
# and carry a little tiled cap. Materials by name (src/objects/assets.js CARDS): plaster, tile, shingle, wood, rubble,
# stone, glass, lamp, leaf, color. Plaster uv: v is the height above the wall's foot (the shader wears the plaster
# off there). Levels: 0 full; 1 without chamfers and small parts; 2 without cut openings (windows painted on).
# Each model faces −y here (+z in the scene) and carries what the village needs as custom properties: width, depth,
# doorA (door offset along the front), foot (footprint rectangles), colliders, smoke, lights.
#
#   blender -b -P tools/blender/buildings.py -- assets/buildings.glb [preview.png]
import bpy, bmesh, math, random, sys, os
from mathutils import Vector, Matrix, noise
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import lib
from lib import Kit, bm_box, bm_cyl, bm_lathe, at, along, srgb

WASH = [srgb(c) for c in ('#efe3cc', '#f3e9d8', '#e9dcc2', '#f0e6cf')]
TIMBER, TIMBER_L, FRAME, SHUT = srgb('#5c4838'), srgb('#9c8468'), srgb('#c9bda6'), [srgb(c) for c in ('#8197a2', '#8c9ea8', '#8e9c8c')]
STONE, QUOIN, IRON, GLOW, WHITE = srgb('#cfc8b6'), srgb('#e0d8c4'), srgb('#34322f'), srgb('#ffd9a0'), (1, 1, 1)
LEAFC = [srgb(c) for c in ('#234a22', '#3c6e2a', '#6f983a')]
M = {}
RZ = lambda a: Matrix.Rotation(a, 4, 'Z')
# wall faces in a block's frame: x along the wall, y out of it, z up (see Block.face)
FACE = {'b': 0.0, 'f': math.pi, 'r': -math.pi / 2, 'l': math.pi / 2}


def mats():
    for n in ('plaster', 'tile', 'shingle', 'wood', 'rubble', 'stone', 'glass', 'lamp', 'leaf', 'color', 'thatch', 'rock'):
        M[n] = lib.material(n)
    M['reveal'] = lib.material('plaster.reveal', (0.78, 0.77, 0.75))      # the cut faces of openings: shaded plaster


class House:
    def __init__(self, seed, lod, tint=0):
        self.R = random.Random(seed)
        self.kit = Kit(self.R, lod)
        self.lod = lod
        self.wash = WASH[tint % len(WASH)]
        self.shut = SHUT[tint % len(SHUT)]
        self.smoke, self.lights, self.foot = [], [], []
        self.meta = {}

    def add_foot(self, F, a, y, w, d):
        """a footprint rectangle given in a wall face's frame (centre a along the wall, y out from it; w along, d out)"""
        c = F @ Vector((a, y, 0))
        ax = F.to_3x3() @ Vector((1, 0, 0))
        self.foot.append((c.x, c.y, w, d) if abs(ax.x) > abs(ax.y) else (c.x, c.y, d, w))

    def finish(self, name):
        foot, coll = [], []
        for cx, cy, w, d in self.foot:                       # rectangles → engine frame [cx, cz, w, d], and circles along them
            foot += [cx, -cy, w, d]
            r = min(w, d) / 2
            n = max(1, math.ceil(max(w, d) / (2 * r) - 0.2))
            for k in range(n):
                t = ((k + 0.5) / n - 0.5) * (max(w, d) - 2 * r) * (n / max(1, n - 1) if n > 1 else 0)
                coll += [cx + (t if w >= d else 0), -(cy + (t if d > w else 0)), r * 1.1]
        ex = dict(self.meta, foot=foot, colliders=coll, smoke=lib.engine_points(self.smoke, 3), lights=lib.engine_points(self.lights, 4))
        return self.kit.finish(name, ao_dist=1.6, ao_min=0.68, extras=ex, ground=None)


class Block:
    """a walled, roofed box: w along its ridge (local x), d across (local y), walls h high, placed by m"""

    def __init__(self, H, m, w, d, h, pitch=42, base=2.2, roof='tile', wall='plaster', gables='lr', ov=0.55, og=0.45, floor=0.0):
        self.H, self.m, self.w, self.d, self.h, self.roof_mat, self.wall_mat = H, m, w, d, h, roof, wall
        self.tp = math.tan(math.radians(pitch))
        self.base, self.ov, self.og, self.gables, self.floor = base, ov, og, gables, floor
        self.cuts = []
        self.ridge = h + d / 2 * self.tp

    def face(self, f):
        """frame of wall f ('f' front −y, 'b' back, 'l' −x, 'r' +x): x along the wall, y outward from its surface, z up"""
        half = self.d / 2 if f in 'fb' else self.w / 2
        return self.m @ RZ(FACE[f]) @ at(y=half)

    def length(self, f):
        return self.w if f in 'fb' else self.d

    def cut(self, f, a, z, ww, wh, depth=0.22):
        self.cuts.append((f, a, z, ww, wh, depth))

    def walls(self):
        """the wall solid (with gables), openings cut out; plaster uv and shading"""
        H, kit, w, d, h = self.H, self.H.kit, self.w, self.d, self.h
        bm = bmesh.new()
        prof = [(-d / 2, self.floor - 0.05), (d / 2, self.floor - 0.05), (d / 2, h), (0, self.ridge - 0.02), (-d / 2, h)]
        a = [bm.verts.new((-w / 2, y, z)) for y, z in prof]
        b = [bm.verts.new((w / 2, y, z)) for y, z in prof]
        bm.faces.new(a)
        bm.faces.new(b[::-1])
        for k in range(5):
            bm.faces.new((a[k], b[k], b[(k + 1) % 5], a[(k + 1) % 5]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        if H.lod == 0:                                        # the four upright corners rounded off
            edges = [e for e in bm.edges if abs(e.verts[0].co.x - e.verts[1].co.x) < 1e-6 and abs(e.verts[0].co.y - e.verts[1].co.y) < 1e-6]
            bmesh.ops.bevel(bm, geom=edges, offset=0.09, offset_type='OFFSET', segments=2, affect='EDGES', profile=0.5)
        me = bpy.data.meshes.new('wall')
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new('wall', me)
        bpy.context.scene.collection.objects.link(ob)
        me.materials.append(M[self.wall_mat])
        me.materials.append(M['reveal'] if self.wall_mat == 'plaster' else M[self.wall_mat])
        if self.cuts and H.lod < 2:
            cb = bmesh.new()
            for f, aa, z, ww, wh, depth in self.cuts:
                box = bm_box(ww, depth * 2, wh)
                box.transform(RZ(FACE[f]) @ at(y=(self.d / 2 if f in 'fb' else self.w / 2)) @ at(x=aa, z=z + wh / 2))
                tmp = bpy.data.meshes.new('t')
                box.to_mesh(tmp)
                box.free()
                cb.from_mesh(tmp)
                bpy.data.meshes.remove(tmp)
            cme = bpy.data.meshes.new('cut')
            cb.to_mesh(cme)
            cb.free()
            cme.materials.append(M['plaster'])
            cme.materials.append(M['reveal'])
            for p in cme.polygons:
                p.material_index = 1
            cutter = bpy.data.objects.new('cut', cme)
            bpy.context.scene.collection.objects.link(cutter)
            lib.modifier(ob, 'BOOLEAN', operation='DIFFERENCE', solver='EXACT', object=cutter)
            lib.apply_modifiers(ob)
            bpy.data.objects.remove(cutter, do_unlink=True)
        me = ob.data
        if H.lod < 2:
            # cut the big wall faces along a ~1.2 m grid: the baked occlusion and gradients are per vertex, and across
            # a wall-sized triangle they would show as hard-edged shapes
            gb = bmesh.new()
            gb.from_mesh(me)
            for axis, lo, hi in ((0, -w / 2, w / 2), (1, -d / 2, d / 2), (2, self.floor, self.ridge)):
                n = max(1, round((hi - lo) / (1.2 if H.lod == 0 else 2.4)))
                for k in range(1, n):
                    co = [0, 0, 0]
                    co[axis] = lo + (hi - lo) * k / n
                    no = [0, 0, 0]
                    no[axis] = 1
                    bmesh.ops.bisect_plane(gb, geom=gb.verts[:] + gb.edges[:] + gb.faces[:], plane_co=co, plane_no=no)
            gb.to_mesh(me)
            gb.free()
        # uv: u runs along each wall, v is the height above the foot; shading: darker at the ground and under the eaves
        uv = me.uv_layers.new(name='UVMap')
        for p in me.polygons:
            n = p.normal
            p.use_smooth = abs(n.z) < 0.3         # upright faces only: the sloping tops under the roof must not bend the gable's normals
            for li in p.loop_indices:
                co = me.vertices[me.loops[li].vertex_index].co
                u = (co.x if abs(n.y) > abs(n.x) else co.y) if abs(n.z) < 0.7 else co.x
                uv.data[li].uv = (u + 20, co.z - self.floor + 0.05)
        wash = H.wash if self.wall_mat == 'plaster' else STONE

        def col(i, v):
            z = v.co.z - self.floor
            k = 0.9 + 0.1 * min(1.0, max(0.0, z / 0.7))
            k *= 1.0 - 0.2 * min(1.0, max(0.0, (z - (h - 1.2)) / 1.2)) * (1 if z <= h + 0.05 else 0.6)
            return (wash[0] * k, wash[1] * k, wash[2] * k)
        lib.set_color(ob, col)
        me.transform(self.m)
        ob['_smooth'] = 0
        kit.objs.append(ob)
        # the stone base the house stands on: down into the ground, a hand proud of the plaster
        kit.add(bm_box(w + 0.1, d + 0.1, self.base + 0.42), M['rubble'], STONE, self.m @ at(z=self.floor + 0.42 - (self.base + 0.42) / 2), bevel=0.04, uv='box', tone=0.03)

    def roof(self, sag=0.06, bargeboards=True, ridge_tiles=True):
        H, kit, w, d, h, tp = self.H, self.H.kit, self.w, self.d, self.h, self.tp
        mat = M[self.roof_mat]
        ov, og, thick = self.ov, self.og, 0.16
        x0 = -w / 2 - (og if 'l' in self.gables else -0.02)
        x1 = w / 2 + (og if 'r' in self.gables else -0.02)
        rid = self.ridge + 0.2
        for s in (-1, 1):
            top_a, top_b = Vector((x0, 0, rid)), Vector((x1, 0, rid))
            ey = s * (d / 2 + ov)
            ez = rid - (d / 2 + ov) * tp
            roof_slab(kit, self.m, top_a, top_b, Vector((x0, ey, ez)), Vector((x1, ey, ez)), thick, mat, H.lod, sag, R=H.R)
            if H.lod < 2:                                      # rafter tails under the eave
                n = max(2, round(w / 0.9))
                for k in range(n):
                    x = -w / 2 + 0.35 + (w - 0.7) * k / (n - 1)
                    a, b = Vector((x, s * (d / 2 - 0.05), h + 0.12)), Vector((x, s * (d / 2 + ov - 0.1), h + 0.12 - (ov - 0.05) * tp))
                    kit.add(bm_box((b - a).length, 0.1, 0.1), M['wood'], TIMBER, self.m @ along(a, b), detail=True, tone=0.05)
        if bargeboards:
            for g, x in (('l', x0), ('r', x1)):
                if g not in self.gables:
                    continue
                for s in (-1, 1):                              # a board along each rake, under the tiles' edge
                    a = Vector((x, 0, rid - 0.2))
                    b = Vector((x, s * (d / 2 + ov), rid - 0.2 - (d / 2 + ov) * tp))
                    kit.add(bm_box((b - a).length + 0.1, 0.07, 0.24), M['wood'], TIMBER, self.m @ along(a, b), bevel=0.012, tone=0.05)
                sx = -1 if g == 'l' else 1
                for yy in (0, d * 0.27, -d * 0.27):             # purlin ends through the gable
                    kit.add(bm_box(og + 0.3, 0.2, 0.2), M['wood'], TIMBER, self.m @ at(sx * (w / 2 + og / 2 - 0.05), yy, self.ridge - abs(yy) * tp - 0.05), bevel=0.02, detail=(yy != 0))
        if ridge_tiles:
            n = max(1, round((x1 - x0) / 0.45)) if H.lod == 0 else 1
            ln = (x1 - x0 + 0.1) / n
            for k in range(n):
                xm = x0 - 0.05 + ln * (k + 0.5)
                dz = -sag * (1 - (2 * xm / (x1 - x0)) ** 2)
                kit.add(bm_cyl(0.17, 0.2, ln + 0.03, 8), mat, WHITE, self.m @ at(xm, 0, rid - 0.01 + dz) @ Matrix.Rotation(math.pi / 2, 4, 'Y'), uv='box', tone=0.08, smooth=True)

    def window(self, f, a, z, ww=0.7, wh=0.85, shutters=True, box=False, small=False):
        H, kit = self.H, self.H.kit
        F = self.face(f)
        deep = H.lod < 2
        dp = 0.2 if deep else -0.012
        if deep:
            self.cut(f, a, z, ww, wh, 0.2)
        kit.add(bm_box(ww, 0.01, wh), M['glass'], GLOW, F @ at(a, -dp + 0.006, z + wh / 2), uv=None, tone=0)
        if H.lod < 2:
            for sx in (-1, 1):
                kit.add(bm_box(0.06, 0.05, wh), M['wood'], FRAME, F @ at(a + sx * (ww / 2 - 0.03), -dp + 0.03, z + wh / 2), tone=0.04)
            for zz in (z + 0.03, z + wh - 0.03):
                kit.add(bm_box(ww, 0.05, 0.06), M['wood'], FRAME, F @ at(a, -dp + 0.03, zz), tone=0.04)
            kit.add(bm_box(0.035, 0.035, wh), M['wood'], FRAME, F @ at(a, -dp + 0.025, z + wh / 2), detail=True, tone=0.04)
            kit.add(bm_box(ww, 0.035, 0.035), M['wood'], FRAME, F @ at(a, -dp + 0.025, z + wh * 0.55), detail=True, tone=0.04)
            kit.add(bm_box(ww + 0.2, 0.2, 0.08), M['stone'], QUOIN, F @ at(a, 0.03, z - 0.04), bevel=0.015, uv='box', tone=0.05)
        if shutters and not small:
            for sx in (-1, 1):
                sw = ww / 2 + 0.04
                kit.add(bm_box(sw, 0.04, wh + 0.06), M['wood'], H.shut, F @ at(a + sx * (ww / 2 + 0.04 + sw / 2), 0.02, z + wh / 2), bevel=0.008, tone=0.06)
                for zz in (z + 0.14, z + wh - 0.14):
                    kit.add(bm_box(sw - 0.06, 0.02, 0.05), M['wood'], tuple(c * 0.75 for c in H.shut), F @ at(a + sx * (ww / 2 + 0.04 + sw / 2), 0.045, zz), detail=True, tone=0.03)
        if box and H.lod == 0:                                 # a flower box under the sill
            kit.add(bm_box(ww + 0.2, 0.24, 0.18), M['wood'], TIMBER_L, F @ at(a, 0.14, z - 0.2), bevel=0.012)
            bloom = self.H.R.choice([srgb('#e8642a'), srgb('#d8402f'), srgb('#e8c33a'), srgb('#e070a0'), srgb('#f2efe6')])
            for k in range(9):
                u = (k + 0.5) / 9 - 0.5
                cardquad(kit, F @ at(a + u * (ww + 0.1), 0.14 + H.R.uniform(-0.05, 0.05), z - 0.08), 0.22, LEAFC[1] if k % 3 else bloom, H.R, sway=0.1)

    def door(self, f, a, ww=1.05, wh=2.1, lamp=True, canopy=False):
        H, kit = self.H, self.H.kit
        F = self.face(f)
        z = self.floor
        deep = H.lod < 2
        dp = 0.16 if deep else -0.012
        if deep:
            self.cut(f, a, z - 0.05, ww, wh + 0.05, 0.16)
        nb = 4 if H.lod == 0 else 1
        for b in range(nb):                                    # an upright-planked leaf
            pw = ww / nb
            kit.add(bm_box(pw - (0.006 if nb > 1 else 0), 0.04, wh), M['wood'], tuple(c * 0.88 for c in TIMBER_L), F @ at(a - ww / 2 + pw * (b + 0.5), -dp + 0.02, z + wh / 2), tone=0.07)
        if H.lod < 2:
            for sx in (-1, 1):
                kit.add(bm_box(0.15, 0.14, wh + 0.08), M['wood'], TIMBER, F @ at(a + sx * (ww / 2 + 0.07), 0.01, z + wh / 2 + 0.04), bevel=0.012)
            kit.add(bm_box(ww + 0.44, 0.16, 0.2), M['wood'], TIMBER, F @ at(a, 0.02, z + wh + 0.1), bevel=0.012)
            for zz in (z + 0.4, z + wh - 0.45):
                kit.add(bm_box(ww * 0.7, 0.015, 0.06), M['color'], IRON, F @ at(a - 0.1, -dp + 0.045, zz), uv=None, tone=0, detail=True)
            for k, (dd, zz) in enumerate(((0.5, z - 0.16), (0.9, z - 0.36))):       # two stone steps
                kit.add(bm_box(ww + 0.5 + k * 0.3, dd, 0.34), M['stone'], QUOIN, F @ at(a, dd / 2 - 0.02, zz), bevel=0.03, uv='box', tone=0.06)
        if lamp and H.lod < 2:
            lx = a - ww / 2 - 0.5
            kit.add(bm_box(0.04, 0.4, 0.04), M['color'], IRON, F @ at(lx, 0.2, z + 2.3), uv=None, tone=0)
            kit.add(bm_box(0.18, 0.18, 0.24), M['lamp'], GLOW, F @ at(lx, 0.34, z + 2.0), uv=None, tone=0)
            kit.add(bm_cyl(0.17, 0.02, 0.12, 4), M['color'], IRON, F @ at(lx, 0.34, z + 2.18, rz=math.pi / 4), uv=None, tone=0)
            kit.add(bm_box(0.22, 0.22, 0.03), M['color'], IRON, F @ at(lx, 0.34, z + 1.865), uv=None, tone=0)
            p = (F @ Vector((lx, 0.5, z + 2.0)))
            H.lights.append((p.x, p.y, p.z, 7))
        if canopy:                                             # a little tiled roof on two brackets
            cw, cd, cz, tilt = ww + 0.8, 0.85, z + wh + 0.45, 0.38
            top_a, top_b = Vector((a - cw / 2, 0.0, cz)), Vector((a + cw / 2, 0.0, cz))
            bot = Vector((0, cd * math.cos(tilt), -cd * math.sin(tilt)))
            roof_slab(kit, F, top_b, top_a, top_b + bot, top_a + bot, 0.07, M['tile'], max(H.lod, 1), 0, R=H.R)
            for sx in (-1, 1):
                x = a + sx * (cw / 2 - 0.15)
                kit.add(bm_box(0.75, 0.07, 0.07), M['wood'], TIMBER, F @ along((x, 0.02, cz - 0.6), (x, cd - 0.15, cz - 0.28)), detail=True)
        p = F @ Vector((a, 1.3, 0))
        return p


def cardquad(kit, m, size, color, R, sway=0.15):
    """one leaf card (the leaf atlas' broadleaf half), tilted at random"""
    bm = bmesh.new()
    layer = bm.loops.layers.uv.verify()
    vs = [bm.verts.new((sx * size / 2, 0, sy * size / 2)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    uvs = ((0, 0), (0.5, 0), (0.5, 1), (0, 1))
    for order in ((0, 1, 2, 3), (3, 2, 1, 0)):                 # both faces: a house's material is drawn one-sided
        f = bm.faces.new([bm.verts.new(vs[k].co) for k in order])
        for loop, k in zip(f.loops, order):
            loop[layer].uv = uvs[k]
    for v in vs:
        bm.verts.remove(v)
    ob = kit.add(bm, M['leaf'], color, m @ Matrix.Rotation(R.uniform(-0.9, 0.9), 4, 'X') @ Matrix.Rotation(R.uniform(0, math.tau), 4, 'Y'), uv=None, tone=0.15, detail=False)
    if ob:
        lib.set_float(ob, '_SWAY', [sway] * 8)
    return ob


def roof_slab(kit, m, top_a, top_b, bot_a, bot_b, thick, mat, lod, sag, R=None):
    """a tiled roof plane between its ridge edge (top_a→top_b) and eave edge (bot_a→bot_b): at level 0 in half-metre
    courses, each lower edge raised by a tile's lip; the underside and edges closed; uv u along the ridge, v down the
    slope (the tile texture's courses line up with the geometry's). sag lowers the middle of the ridge and eave."""
    span = (top_b - top_a).length or (bot_b - bot_a).length
    ridge_dir = (top_b - top_a).normalized() if (top_b - top_a).length > 1e-6 else (bot_b - bot_a).normalized()
    down = ((bot_a + bot_b) / 2 - (top_a + top_b) / 2)
    sl = down.length
    down.normalize()
    n = ridge_dir.cross(down).normalized()
    if n.z < 0:
        n = -n
    pc, lip = 0.5, 0.07
    nC = max(1, math.ceil(sl / pc - 0.05)) if lod == 0 else (max(1, round(sl / 1.5)) if lod == 1 else 1)
    cols = max(2, round(span / 1.2)) if sag else 1
    bm = bmesh.new()
    layer = bm.loops.layers.uv.verify()

    def P(t, u, up):
        a = top_a.lerp(bot_a, t)
        b = top_b.lerp(bot_b, t)
        p = a.lerp(b, u) + n * up
        if sag:
            p.z -= sag * (1 - (2 * u - 1) ** 2)
        return p

    def quad(pts, uvs, want):
        nn = (pts[1] - pts[0]).cross(pts[2] - pts[0]) + (pts[2] - pts[0]).cross(pts[3] - pts[0])
        if nn.dot(want) < 0:
            pts, uvs = pts[::-1], uvs[::-1]
        pts2, uvs2 = [], []
        for p, uv in zip(pts, uvs):                            # a pyramid's top course is a triangle
            if not pts2 or (p - pts2[-1]).length > 1e-6:
                pts2.append(p)
                uvs2.append(uv)
        if len(pts2) > 2 and (pts2[0] - pts2[-1]).length < 1e-6:
            pts2.pop()
            uvs2.pop()
        if len(pts2) < 3:
            return
        f = bm.faces.new([bm.verts.new(p) for p in pts2])
        for loop, uv in zip(f.loops, uvs2):
            loop[layer].uv = uv
    for k in range(nC):
        t0, t1 = k / nC, (k + 1) / nC
        up = lip if (lod == 0 and k < nC - 1) else (lip if lod == 0 else 0)
        for c in range(cols):
            u0, u1 = c / cols, (c + 1) / cols
            wa = (top_a.lerp(bot_a, t0).lerp(top_b.lerp(bot_b, t0), u0) - top_a).dot(ridge_dir)
            wb = (top_a.lerp(bot_a, t0).lerp(top_b.lerp(bot_b, t0), u1) - top_a).dot(ridge_dir)
            wc = (top_a.lerp(bot_a, t1).lerp(top_b.lerp(bot_b, t1), u1) - top_a).dot(ridge_dir)
            wd = (top_a.lerp(bot_a, t1).lerp(top_b.lerp(bot_b, t1), u0) - top_a).dot(ridge_dir)
            v0, v1 = t0 * sl, t0 * sl + (t1 - t0) * sl * (0.86 if lod == 0 else 1.0)
            quad([P(t0, u0, thick), P(t0, u1, thick), P(t1, u1, thick + up), P(t1, u0, thick + up)], [(wa, v0), (wb, v0), (wc, v1), (wd, v1)], n)
            if up:                                             # the course's thick lower edge
                quad([P(t1, u0, thick + up), P(t1, u1, thick + up), P(t1, u1, thick if k < nC - 1 else 0), P(t1, u0, thick if k < nC - 1 else 0)],
                     [(wd, v1), (wc, v1), (wc, v1 + 0.03), (wd, v1 + 0.03)], down)
    if lod < 2:
        # underside, and the slab's edges (eave when not already closed by the last lip, rakes)
        if lod != 0:
            quad([P(1, 0, thick), P(1, 1, thick), P(1, 1, 0), P(1, 0, 0)], [(0, sl), (span, sl), (span, sl + 0.03), (0, sl + 0.03)], down)
        quad([P(0, 0, thick), P(1, 0, thick), P(1, 0, 0), P(0, 0, 0)], [(0, 0), (0, sl), (0.05, sl), (0.05, 0)], -ridge_dir)
        quad([P(1, 1, thick), P(0, 1, thick), P(0, 1, 0), P(1, 1, 0)], [(span, sl), (span, 0), (span - 0.05, 0), (span - 0.05, sl)], ridge_dir)
    if lod < 2:                                                # the underside: dark boarding, seen from the street under every overhang
        ub = bmesh.new()
        pts = [P(0, 0, 0), P(1, 0, 0), P(1, 1, 0), P(0, 1, 0)]
        if (pts[1] - pts[0]).cross(pts[2] - pts[0]).dot(n) > 0:
            pts = pts[::-1]
        vs, seen = [], []
        for p in pts:
            if not any((p - q).length < 1e-6 for q in seen):
                seen.append(p)
                vs.append(ub.verts.new(p))
        if len(vs) > 2:
            ub.faces.new(vs)
            kit.add(ub, M['color'], tuple(c * 0.55 for c in TIMBER), m, uv=None, tone=0.0)
        else:
            ub.free()
    return kit.add(bm, mat, WHITE, m, uv=None, tone=0.0)


def chimney(H, m, height, w=1.5, d=1.15, top=0.62, props=True, base=2.2):
    """a tall tapering plastered stack (as wide as a doorway at the foot), a stone band and a little tiled cap; two
    poles prop it"""
    kit = H.kit
    bm = bmesh.new()
    rings = []
    for k in range(7):
        t = k / 6
        z = -0.05 + t * (height + 0.05)
        s = 1 - (1 - top / w) * t ** 0.85
        rings.append([bm.verts.new((sx * w / 2 * s, sy * d / 2 * (1 - (1 - top / d) * t ** 0.85), z)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    for a, b in zip(rings, rings[1:]):
        for j in range(4):
            bm.faces.new((a[j], a[(j + 1) % 4], b[(j + 1) % 4], b[j]))
    bm.faces.new(rings[-1])
    bm.faces.new(rings[0][::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if H.lod == 0:
        edges = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) > 0.2]
        bmesh.ops.bevel(bm, geom=edges, offset=0.1, offset_type='OFFSET', segments=2, affect='EDGES')
    layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        for loop in f.loops:
            co = loop.vert.co
            loop[layer].uv = ((co.x if abs(f.normal.y) > abs(f.normal.x) else co.y) + 40, co.z + 6)       # v high: a stack's plaster does not wear off
    kit.add(bm, M['plaster'], H.wash, m, uv=None, tone=0.02, smooth=True)
    kit.add(bm_box(w + 0.1, d + 0.1, base + 0.3), M['rubble'], STONE, m @ at(z=0.3 - (base + 0.3) / 2), bevel=0.04, uv='box', tone=0.03)
    kit.add(bm_box(top + 0.16, top + 0.16, 0.16), M['stone'], QUOIN, m @ at(z=height + 0.06), bevel=0.02, uv='box')
    kit.add(bm_box(top - 0.04, top - 0.04, 0.3), M['plaster'], tuple(c * 0.92 for c in H.wash), m @ at(z=height + 0.28), uv=None, tone=0.02)
    for sx, sy in ((1, 0), (-1, 0), (0, 1), (0, -1)):          # dark vents
        kit.add(bm_box(0.22 if sy else 0.012, 0.012 if sy else 0.22, 0.16), M['color'], srgb('#241f1c'), m @ at(sx * (top / 2 - 0.016), sy * (top / 2 - 0.016), height + 0.28), uv=None, tone=0, detail=True)
    cap = bm_cyl((top + 0.3) * 0.72, 0.03, 0.36, 4)
    kit.add(cap, M['tile'], WHITE, m @ at(z=height + 0.61, rz=math.pi / 4), uv='box', tone=0.05)
    p = m @ Vector((0, 0, height + 0.5))
    H.smoke.append((p.x, p.y, p.z))
    if props:
        for sy in (-1, 1):
            a = m @ Vector((0.1, sy * 0.12, height - 1.0))
            b = m @ Vector((1.6, sy * 2.3, -base * 0.3 + 0.6))
            lib_log(kit, a, b, 0.055, TIMBER)


def lib_log(kit, a, b, r, color, n=6):
    L = (Vector(b) - Vector(a)).length
    return kit.add(bm_cyl(r, r * 0.85, L, n), M['wood'], color, along(a, b) @ Matrix.Rotation(math.pi / 2, 4, 'Y'), uv='grain', tone=0.06)


def quoins(H, blk, corners='flfrblbr', top=None, big=0.6):
    """rough stones up the corners, long and short in turn (BotW's pasture house; TotK's tower)"""
    kit, R = H.kit, H.R
    top = top if top is not None else blk.h - 0.3
    for c in (corners[i:i + 2] for i in range(0, len(corners), 2)):
        sx = -1 if 'l' in c else 1
        sy = -1 if 'f' in c else 1
        z, k = blk.floor, 0
        while z < top:
            bh = R.uniform(0.34, 0.5)
            l1, l2 = (big, big * 0.55) if k % 2 else (big * 0.55, big)
            l1, l2 = l1 * R.uniform(0.9, 1.12), l2 * R.uniform(0.9, 1.12)
            bm = bm_box(l1, l2, min(bh, top - z + 0.1))
            for v in bm.verts:
                v.co += Vector((R.uniform(-1, 1), R.uniform(-1, 1), R.uniform(-1, 1))) * 0.018
            kit.add(bm, M['stone'], QUOIN, blk.m @ at(sx * (blk.w / 2 - l1 / 2 + 0.045), sy * (blk.d / 2 - l2 / 2 + 0.045), z + bh / 2), bevel=0.04, uv='box', tone=0.1)
            z += bh
            k += 1


def pergola(H, blk, f, a, w=3.0, d=1.9, vines=True):
    """a timber frame before the door: two posts, a beam, rafters back to the wall; vines over it"""
    kit, R = H.kit, H.R
    F = blk.face(f)
    z0, zt = blk.floor - 0.4, blk.floor + 2.35
    for sx in (-1, 1):
        kit.add(bm_box(0.15, 0.15, zt - z0), M['wood'], TIMBER, F @ at(a + sx * (w / 2 - 0.1), d, (z0 + zt) / 2), bevel=0.015)
        kit.add(bm_box(0.09, 0.09, 0.9), M['wood'], TIMBER, F @ along((a + sx * (w / 2 - 0.1), d, zt - 0.6), (a + sx * (w / 2 - 0.65), d, zt - 0.02)), detail=True)
    kit.add(bm_box(w + 0.5, 0.16, 0.18), M['wood'], TIMBER, F @ at(a, d, zt + 0.06), bevel=0.015)
    n = 6
    for k in range(n):
        x = a - w / 2 + 0.15 + (w - 0.3) * k / (n - 1)
        kit.add(bm_box(0.09, d + 0.5, 0.11), M['wood'], TIMBER, F @ at(x, d / 2 + 0.1, zt + 0.2, rx=-0.06), bevel=0.01, tone=0.08)
    if vines and H.lod < 2:
        for k in range(46 if H.lod == 0 else 20):
            x, y = a + R.uniform(-w / 2 - 0.2, w / 2 + 0.2), R.uniform(0.1, d + 0.3)
            hang = R.random() < 0.3
            z = zt + 0.3 - (R.uniform(0.2, 1.2) if hang and abs(x - a) > w / 2 - 0.4 else R.uniform(-0.05, 0.12))
            cardquad(kit, F @ at(x, y, z), R.uniform(0.45, 0.7) * (1 if H.lod == 0 else 1.4), LEAFC[R.randint(0, 2)], R)
    H.add_foot(F, a, d / 2, w + 0.4, d + 0.4)


def lean_to(H, blk, f, a, w=3.2, d=2.0):
    """a shed roof on posts against a wall, with a stack of firewood under it"""
    kit, R = H.kit, H.R
    F = blk.face(f)
    zt, zb = blk.floor + 2.5, blk.floor + 1.95
    roof_slab(kit, F, Vector((a + w / 2, 0.05, zt)), Vector((a - w / 2, 0.05, zt)), Vector((a + w / 2, d + 0.3, zb)), Vector((a - w / 2, d + 0.3, zb)), 0.1, M['shingle'], max(H.lod, 1), 0, R=R)
    for sx in (-1, 1):
        kit.add(bm_box(0.13, 0.13, zb + 0.5), M['wood'], TIMBER, F @ at(a + sx * (w / 2 - 0.15), d, (zb - 0.5) / 2 + 0.05), bevel=0.012)
    kit.add(bm_box(w, 0.12, 0.13), M['wood'], TIMBER, F @ at(a, d, zb - 0.02), bevel=0.012)
    if H.lod < 2:
        for row in range(3):
            for k in range(7 - row % 2):
                r = 0.1
                lib_log(kit, F @ Vector((a - 0.7 + (row % 2) * r + k * 2 * r, 0.25, blk.floor - 0.3 + r + row * 0.18)), F @ Vector((a - 0.7 + (row % 2) * r + k * 2 * r, 1.05, blk.floor - 0.3 + r + row * 0.18)), r * R.uniform(0.8, 1.0), TIMBER_L, n=6)
    H.add_foot(F, a, d / 2, w + 0.4, d + 0.4)


def banner(H, blk, f, a, z, color):
    """a shop's cloth hanging from a rod (TotK's East Wind, Ventest): a long narrow cloth with a forked tail, darker
    bands across it near the rod and above the tail, and a pale round emblem"""
    kit = H.kit
    F = blk.face(f)
    L, hw, pale = 1.9, 0.27, srgb('#efe6c8')
    band = tuple(c * 0.5 for c in color[:3]) + tuple(color[3:])                              # the bands are the cloth's own dye, darker
    kit.add(bm_box(0.78, 0.05, 0.05), M['wood'], TIMBER, F @ at(a, 0.1, z), detail=False)
    wave = lambda t: 0.12 + 0.035 * math.sin(t * 7.0) * t                                     # hangs flat at the rod, ripples lower down
    sway = lambda i, v: 0.3 * max(0.0, min(1.0, (z - v.co.z) / L))                               # the cloth's free end moves most

    def strip(t0, t1, col, x0=-hw, x1=hw, lift=0.0, rows=1):
        bm = bmesh.new()
        grid = [[bm.verts.new((x, wave(t0 + (t1 - t0) * k / rows) + lift, z - 0.03 - (t0 + (t1 - t0) * k / rows) * L)) for x in (x0, x1)] for k in range(rows + 1)]
        for k in range(rows):
            bm.faces.new((grid[k][0], grid[k][1], grid[k + 1][1], grid[k + 1][0]))
        lib.set_float(kit.add(bm, M['color'], col, F @ at(a), uv=None, tone=0, smooth=True), '_SWAY', sway)

    strip(0.0, 0.06, color)
    strip(0.06, 0.13, band)
    strip(0.13, 0.72, color, rows=4)
    strip(0.72, 0.78, band)
    strip(0.78, 0.84, color)
    bm = bmesh.new()                                                                          # the forked tail
    y0, y1 = wave(0.84), wave(1.0)
    for sx in (-1, 1):
        bm.faces.new([bm.verts.new(p) for p in ((sx * hw, y0, z - 0.03 - 0.84 * L), (0, y0, z - 0.03 - 0.84 * L), (0, y0, z - 0.03 - 0.9 * L), (sx * hw, y1, z - 0.03 - L))][::-sx])
    lib.set_float(kit.add(bm, M['color'], color, F @ at(a), uv=None, tone=0, smooth=True), '_SWAY', sway)
    bm = bmesh.new()                                                                          # the emblem: a pale disc
    c = bm.verts.new((0, wave(0.42) + 0.006, z - 0.03 - 0.42 * L))
    ring = [bm.verts.new((0.15 * math.cos(k * math.tau / 14), wave(0.42 - 0.08 * math.sin(k * math.tau / 14)) + 0.006, z - 0.03 - 0.42 * L + 0.15 * math.sin(k * math.tau / 14))) for k in range(14)]
    for k in range(14):
        bm.faces.new((c, ring[(k + 1) % 14], ring[k]))
    lib.set_float(kit.add(bm, M['color'], pale, F @ at(a), uv=None, tone=0, smooth=True), '_SWAY', sway)


def tower_square(H, m, s, height, pitch=66, base=2.2):
    """a slim square tower: quoins up its corners, a stone band, small windows, a steep pyramid of tiles"""
    blk = Block(H, m, s, s, height, base=base)
    for f, z in (('f', height - 1.5), ('r', height * 0.5), ('f', 1.3), ('l', height - 1.6)):
        blk.window(f, 0, z, 0.42, 0.62, shutters=False, small=True)
    walls_box(H, blk)
    quoins(H, blk, top=height - 0.25, big=0.52)
    H.kit.add(bm_box(s + 0.16, s + 0.16, 0.2), M['stone'], QUOIN, m @ at(z=height - 0.1), bevel=0.02, uv='box')
    hh = (s / 2 + 0.3) * math.tan(math.radians(pitch))
    apex = Vector((0, 0, height + hh))
    e = s / 2 + 0.3
    for k in range(4):
        a0, a1 = k * math.pi / 2 + math.pi / 4, (k + 1) * math.pi / 2 + math.pi / 4
        c0 = Vector((math.cos(a0) * e * math.sqrt(2), math.sin(a0) * e * math.sqrt(2), height))
        c1 = Vector((math.cos(a1) * e * math.sqrt(2), math.sin(a1) * e * math.sqrt(2), height))
        roof_slab(H.kit, m, apex, apex, c1, c0, 0.12, M['tile'], H.lod, 0, R=H.R)
        H.kit.add(bm_box((apex - c0).length, 0.2, 0.14), M['tile'], WHITE, m @ along(apex + Vector((0, 0, 0.1)), c0 + Vector((0, 0, 0.12))), uv='box', tone=0.05)
    H.kit.add(bm_box(0.1, 0.1, 0.4), M['wood'], TIMBER, m @ at(z=height + hh + 0.18))
    return blk


def walls_box(H, blk):
    """flat-topped walls (a tower's): the block's wall solid without gables"""
    r = blk.ridge
    blk.ridge = blk.h + 0.02
    blk.walls()
    blk.ridge = r


def tower_round(H, m, r, height, base=2.2):
    """the round plastered tower of Hateno's dye shop and silos: a slight batter, small windows, a cone of shingles"""
    kit = H.kit
    segs = 20 if H.lod == 0 else 12 if H.lod == 1 else 8
    prof = [(r * 1.05, -0.05), (r * 1.02, 0.8), (r * 0.97, height * 0.6), (r * 0.94, height)]
    bm = bm_lathe(prof, segs)
    layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        for loop in f.loops:
            co = loop.vert.co
            ang = math.atan2(co.y, co.x)
            if ang < -math.pi + 1e-4 and f.calc_center_median().y > 0:
                ang += math.tau
            loop[layer].uv = (ang * r + 60, co.z + 0.05)
    kit.add(bm, M['plaster'], H.wash, m, uv=None, tone=0.02, smooth=True)
    kit.add(bm_cyl(r * 1.09, r * 1.09, base + 0.4, segs), M['rubble'], STONE, m @ at(z=0.4 - (base + 0.4) / 2), uv='box', tone=0.03, smooth=True)
    if H.lod < 2:
        for k, (ang, z) in enumerate(((-1.2, height * 0.55), (0.6, height * 0.78), (2.4, height * 0.4))):
            F = m @ RZ(ang) @ at(y=r * 0.97)
            kit.add(bm_box(0.42, 0.06, 0.6), M['glass'], GLOW, F @ at(0, -0.02, z), uv=None, tone=0)
            kit.add(bm_box(0.6, 0.12, 0.09), M['stone'], QUOIN, F @ at(0, 0.0, z - 0.34), uv='box')
            for sx in (-1, 1):
                kit.add(bm_box(0.07, 0.08, 0.66), M['wood'], FRAME, F @ at(sx * 0.24, 0.0, z))
            kit.add(bm_box(0.56, 0.08, 0.08), M['wood'], FRAME, F @ at(0, 0.0, z + 0.33))
        for k in range(8):                                     # beam ends under the eaves
            ang = k / 8 * math.tau
            kit.add(bm_box(0.5, 0.16, 0.16), M['wood'], TIMBER, m @ RZ(ang) @ at(x=r * 0.94 + 0.12, z=height - 0.12), detail=(k % 2 == 1))
    e, hh = r + 0.55, r * 1.25
    cone = bm_lathe([(0.02, height + hh), (e * 0.45, height + hh * 0.62), (e, height - 0.12)], segs)
    layer = bm_uv_cone(cone, e)
    kit.add(cone, M['shingle'], srgb('#b98a68'), m, uv=None, tone=0.03, smooth=True)
    kit.add(bm_lathe([(e, height - 0.12), (e - 0.1, height - 0.22), (e * 0.5, height - 0.05)], segs), M['color'], tuple(c * 0.5 for c in TIMBER), m, uv=None, tone=0, smooth=True)


def bm_uv_cone(bm, e):
    layer = bm.loops.layers.uv.verify()
    top = max(v.co.z for v in bm.verts)
    for f in bm.faces:
        cy = f.calc_center_median()
        for loop in f.loops:
            co = loop.vert.co
            ang = math.atan2(co.y, co.x)
            if abs(ang - math.atan2(cy.y, cy.x)) > math.pi:
                ang += math.tau if ang < 0 else -math.tau
            loop[layer].uv = (ang * e, (top - co.z) * 1.25)
    return layer


def dormer(H, main, x, w=1.35):
    """a small gabled window house on the front roof"""
    zf = main.d / 2 - 0.7
    surf = main.h + (main.d / 2 - zf) * main.tp + 0.2
    hgt = 1.0
    m = main.m @ at(x, -(zf - 0.75), surf - 0.45) @ RZ(math.pi / 2)
    d = Block(H, m, 1.5, w, hgt + 0.45, pitch=44, base=0.0, gables='l', ov=0.18, og=0.2, floor=0.0)
    d.window('l', 0, 0.55, 0.52, 0.62, shutters=False, small=True)
    walls_no_base(d)
    d.roof(sag=0, bargeboards=False, ridge_tiles=True)


def walls_no_base(blk):
    kit = blk.H.kit
    blk.walls()
    ob = kit.objs.pop()                                        # the base box
    bpy.data.objects.remove(ob, do_unlink=True)


def cottage(H, i, w=6.6, d=8.0, wall=2.95, mirror=1, lean=True, tint=0):
    """gable to the street (BotW's pasture house): the ridge runs front to back"""
    R = H.R
    m = RZ(math.pi / 2)                                        # the block's ridge (its x) runs front to back: its −x gable ('l') is the street front
    blk = Block(H, m, d, w, wall, pitch=43)
    da = -1.3 * mirror
    front = 'l'                                                # in this turned block the face toward the street (house −y); along it, +x runs toward house −x
    blk.door(front, -da, lamp=True)
    blk.window(front, -1.55 * mirror, 1.0, 0.8, 0.85, box=True)
    blk.window(front, 0, wall + 0.6, 0.46, 0.56, shutters=False, small=True)
    for f, n in (('f', 2), ('b', 2)):
        for k in range(n):
            a = -d / 2 + (k + 0.5) * d / n + R.uniform(-0.3, 0.3)
            if lean and f == ('f' if mirror > 0 else 'b') and k == 1:
                continue
            blk.window(f, a, 1.0, 0.7, 0.82, box=(k == 0))
    blk.walls()
    blk.roof(sag=0.07)
    quoins(H, blk, corners='flbl', top=wall - 0.3)
    pergola(H, blk, front, -da, w=2.9, d=1.8)
    chimney(H, RZ(0) @ at(0.3 * mirror, d / 2 + 0.5, 0), blk.ridge + R.uniform(1.6, 2.4))
    if lean:
        lean_to(H, blk, 'f' if mirror > 0 else 'b', d * 0.2, w=3.0, d=1.9)
    H.foot += [(0, 0, w, d), (0.3 * mirror, d / 2 + 0.5, 1.8, 1.5)]
    H.meta.update(width=w, depth=d, doorA=da, floors=1, tower=0, towerSide=0, chimSide=0)


def shop(H, i, w=7.8, d=5.8, wall=2.8, tint=1):
    """eave to the street (TotK's East Wind): door under a tiled canopy, chimney on the left gable, a banner"""
    R = H.R
    blk = Block(H, Matrix.Identity(4), w, d, wall, pitch=41)
    da = -0.9
    blk.door('f', -da, canopy=True)                            # along the front face, +x runs toward house −x
    blk.window('f', -(da + 2.5), 1.0, 0.8, 0.85, box=True)
    blk.window('f', -(da - 2.2), 1.0, 0.7, 0.85, box=False)
    blk.window('r', 0.6, 1.0, 0.7, 0.82)
    blk.window('r', 0, wall + 0.55, 0.46, 0.56, shutters=False, small=True)
    blk.window('b', 1.6, 1.0, 0.7, 0.82)
    blk.window('b', -1.8, 1.0, 0.7, 0.82)
    blk.walls()
    blk.roof(sag=0.08)
    quoins(H, blk, corners='frbr', top=wall - 0.3)
    chimney(H, at(-w / 2 - 0.5, 0.2, 0) @ RZ(math.pi / 2), blk.ridge + R.uniform(1.8, 2.6))
    banner(H, blk, 'f', -(da - 1.15), wall - 0.15, srgb('#b0703a'))
    H.foot += [(0, 0, w, d), (-w / 2 - 0.5, 0.2, 1.5, 1.8)]
    H.meta.update(width=w, depth=d, doorA=da, floors=1, tower=0, towerSide=0, chimSide=-1)


def inn(H, i, w=11.6, d=7.2, tint=2):
    """two storeys, three dormers, a wing behind, a pergola at the door (TotK's Great Ton Pu Inn)"""
    R = H.R
    wall = 5.5
    blk = Block(H, Matrix.Identity(4), w, d, wall, pitch=43)
    da = 0.6
    blk.door('f', -da)
    for fl, z in ((0, 1.0), (1, 3.75)):
        for a in (-4.3, -2.2, 2.6, 4.4):
            if fl == 0 and abs(a - da) < 1.5:
                continue
            blk.window('f', -a, z, 0.72, 0.84, box=(fl == 0))
        for f in 'lr':
            blk.window(f, 1.2, z, 0.7, 0.82)
        for a in (-3.8, 3.9):
            blk.window('b', a, z, 0.7, 0.82)
    blk.walls()
    blk.roof(sag=0.1)
    quoins(H, blk, top=wall - 0.3, big=0.66)
    for x in (-3.4, 0.0, 3.4):
        dormer(H, blk, x)
    wing = Block(H, at(2.6, d / 2 + 1.2, 0) @ RZ(math.pi / 2), 2.4 + d / 2, 4.6, wall, pitch=43, gables='r')
    wing.window('r', 0, 1.0, 0.7, 0.82)
    wing.window('r', 0, 3.75, 0.7, 0.82)
    wing.window('f', 1.0, 1.0, 0.7, 0.82)
    wing.walls()
    wing.roof(sag=0.04)
    pergola(H, blk, 'f', -da, w=3.2, d=1.9)
    chimney(H, at(-w / 2 - 0.5, -0.3, 0) @ RZ(math.pi / 2), blk.ridge + 1.7)
    banner(H, blk, 'f', -(da + 1.9), wall - 0.4, srgb('#5f7f3f'))
    H.foot += [(0, 0, w, d), (2.6, d / 2 + 2.1, 4.6, 4.2), (-w / 2 - 0.5, -0.3, 1.5, 1.8)]
    H.meta.update(width=w, depth=d, doorA=da, floors=2, tower=0, towerSide=0, chimSide=-1)


def chief(H, i, w=11.2, d=7.4, tint=3):
    """a low, wide house under a big roof with a slim square tower at its front corner (TotK's chief's house)"""
    R = H.R
    wall = 3.3
    blk = Block(H, Matrix.Identity(4), w, d, wall, pitch=42)
    da = -1.6
    blk.door('f', -da, canopy=True)
    for a in (-4.2, 0.9):
        blk.window('f', -a, 1.0, 0.8, 0.85, box=True)
    blk.window('l', 0.5, 1.0, 0.7, 0.82)
    blk.window('l', 0, wall + 0.7, 0.46, 0.56, shutters=False, small=True)
    for a in (-3.2, 0.2, 3.4):
        blk.window('b', a, 1.0, 0.7, 0.82)
    blk.walls()
    blk.roof(sag=0.1)
    quoins(H, blk, corners='flbl', top=wall - 0.3)
    s = 2.6
    tx, ty = w / 2 - s * 0.32, -(d / 2 - s * 0.32)
    tower_square(H, at(tx, ty, 0), s, blk.ridge + 5.2)
    chimney(H, at(-w / 2 - 0.5, 0.4, 0) @ RZ(math.pi / 2), blk.ridge + 1.8)
    H.foot += [(0, 0, w, d), (tx, ty, s, s), (-w / 2 - 0.5, 0.4, 1.5, 1.8)]
    H.meta.update(width=w, depth=d, doorA=da, floors=1, tower=1, towerSide=1, chimSide=-1)


def tower_cottage(H, i, w=7.0, d=5.6, tint=0):
    """a cottage with a round tower behind one end (TotK's Kochi Dye Shop and the silos)"""
    R = H.R
    wall = 2.85
    blk = Block(H, Matrix.Identity(4), w, d, wall, pitch=42)
    da = 0.8
    blk.door('f', -da, canopy=True)
    blk.window('f', -(da - 2.4), 1.0, 0.8, 0.85, box=True)
    blk.window('f', -(da + 1.9), 1.0, 0.7, 0.85)
    blk.window('r', 0.3, 1.0, 0.7, 0.82)
    blk.window('r', 0, wall + 0.55, 0.46, 0.56, shutters=False, small=True)
    blk.window('b', 1.5, 1.0, 0.7, 0.82)
    blk.walls()
    blk.roof(sag=0.08)
    r = 1.9
    tx, ty = -(w / 2 + r * 0.55), d / 2 - r * 0.3
    tower_round(H, at(tx, ty, 0), r, 7.4)
    banner(H, blk, 'f', -(da - 1.2), wall - 0.15, srgb('#a3456b'))
    H.foot += [(0, 0, w, d), (tx, ty, 2 * r + 0.2, 2 * r + 0.2)]
    H.meta.update(width=w, depth=d, doorA=da, floors=1, tower=1, towerSide=-1, chimSide=0)


def yard_wall(i, lod):
    """one 2.4 m span of a yard wall (TotK chief's house): rubble stone under a smooth, rounded plaster coping"""
    R = random.Random(300 + i)
    kit = Kit(R, lod)
    h = 0.82 + 0.06 * i
    kit.add(bm_box(2.42, 0.42, h + 0.5), M['rubble'], STONE, at(z=(h - 0.5) / 2), bevel=0.04, uv='box', tone=0.04)
    # coping: a half-round cap, slightly wider than the wall, sagging a little along its length
    segs = 8 if lod == 0 else 4
    bm = bmesh.new()
    rings = []
    for k in range(5):
        x = -1.21 + 2.42 * k / 4
        dz = -0.02 * math.sin(math.pi * k / 4) * (1 if i % 2 else -1)
        rings.append([bm.verts.new((x, 0.27 * math.cos(math.pi * j / segs), h + dz + 0.2 * math.sin(math.pi * j / segs))) for j in range(segs + 1)])
    for a, b in zip(rings, rings[1:]):
        for j in range(segs):
            bm.faces.new((a[j], b[j], b[j + 1], a[j + 1]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1][::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        for loop in f.loops:
            loop[layer].uv = (loop.vert.co.x + 5, loop.vert.co.z + 6)        # v high: the coping's plaster does not wear off
    kit.add(bm, M['plaster'], WASH[1], None, uv=None, tone=0.02, smooth=True)
    return kit.finish(f'wall.yard.{i}.lod{lod}', ao_dist=0.6, ao_min=0.7, extras=dict(colliders=[-0.8, 0, 0.3, 0, 0, 0.3, 0.8, 0, 0.3]))


def arch_gate(i, lod):
    """a gate in a yard wall (TotK chief's house): two rubble piers, an arch of dressed stones, a plaster cap"""
    R = random.Random(320 + i)
    kit = Kit(R, lod)
    r, pw, t = 0.95 + 0.1 * i, 0.55, 0.5
    spring = 1.45
    for sx in (-1, 1):
        kit.add(bm_box(pw, t, spring + 0.5), M['rubble'], STONE, at(sx * (r + pw / 2), 0, (spring - 0.5) / 2), bevel=0.04, uv='box', tone=0.04)
    n = 9
    for k in range(n):                                         # voussoirs: wedges round the arch
        a = math.pi * (k + 0.5) / n
        bm = bm_box(0.5, t + 0.06, math.pi * (r + 0.25) / n * 1.02)
        for v in bm.verts:
            v.co.z *= 1 + 0.5 * v.co.x          # wider at the outside
            v.co += Vector((R.uniform(-1, 1), R.uniform(-1, 1), R.uniform(-1, 1))) * 0.015
        m = at(z=spring) @ Matrix.Rotation(-a, 4, 'Y') @ at(x=r + 0.25)
        kit.add(bm, M['stone'], QUOIN, m, bevel=0.03, uv='box', tone=0.1)
    return kit.finish(f'arch.{i}.lod{lod}', ao_dist=0.8, ao_min=0.7, extras=dict(colliders=[-(r + pw / 2), 0, 0.42, r + pw / 2, 0, 0.42]))


def windmill(i, lod):
    """Hateno's windmills (seen behind TotK's Kochi Dye Shop and the inn): a stout round tower with a slight batter
    under a conical roof, and four long arms through a hub, each carrying a triangular cloth sail. The rotor's
    vertices are marked (_CARD 20 + material, _SWAY the hub height): the prop shader turns them with the wind."""
    H = House(900 + i, lod, tint=1)
    kit = H.kit
    r, height = 2.35, 8.6
    tower_round(H, Matrix.Identity(4), r, height, base=2.0)
    door = RZ(math.pi) @ at(y=r * 1.03)
    kit.add(bm_box(1.0, 0.12, 2.0), M['wood'], TIMBER_L, door @ at(0, 0.0, 1.0), tone=0.05)
    kit.add(bm_box(1.3, 0.2, 0.2), M['wood'], TIMBER, door @ at(0, 0.03, 2.1), bevel=0.015)
    hub = Vector((0, -(r + 0.75), height - 1.3))
    kit.add(bm_cyl(0.16, 0.16, 1.6, 8), M['wood'], TIMBER, at(0, hub.y + 0.7, hub.z, rx=math.pi / 2), uv='grain')
    n0 = len(kit.objs)
    cloth = srgb('#cfc7b4')
    L = 6.4
    for k in range(4):
        rot = Matrix.Translation(hub) @ Matrix.Rotation(k * math.pi / 2 + 0.3, 4, 'Y')
        kit.add(bm_box(0.12, 0.12, L), M['wood'], TIMBER, rot @ at(z=L / 2 - 0.3), bevel=0.012)
        bm = bmesh.new()                                       # the sail: a triangle from the arm's tip back toward the hub
        pts = [(0.06, 0.02, L - 0.4), (0.06, 0.02, L * 0.22), (1.7, 0.1, L * 0.3)]
        for order in ((0, 1, 2), (2, 1, 0)):
            bm.faces.new([bm.verts.new(pts[j]) for j in order])
        kit.add(bm, M['color'], cloth, rot, uv=None, tone=0.04)
        kit.add(bm_box(1.75, 0.05, 0.05), M['wood'], TIMBER, rot @ along((0.0, 0.05, L * 0.24), (1.7, 0.1, L * 0.3)), detail=True)
    kit.add(bm_cyl(0.3, 0.22, 0.4, 8), M['wood'], TIMBER, at(0, hub.y, hub.z, rx=math.pi / 2), uv='grain')
    cards = {'wood': 7, 'color': 0}
    for ob in kit.objs[n0:]:                                   # everything added since the axle turns
        k = cards[ob.data.materials[0].name.split('.')[0]]
        lib.set_float(ob, '_CARD', [20.0 + k] * len(ob.data.vertices))
        lib.set_float(ob, '_SWAY', [hub.z] * len(ob.data.vertices))
    H.foot.append((0, 0, 2 * r + 0.4, 2 * r + 0.4))
    ob = H.finish(f'windmill.{i}.lod{lod}')
    ob['colliders'] = [0, 0, r + 0.3]
    return ob


DESIGNS = [(chief, {}), (inn, {}), (cottage, {}), (shop, {}), (tower_cottage, {}), (cottage, dict(w=6.2, d=6.8, mirror=-1, lean=False))]


def build(i, lod):
    fn, kw = DESIGNS[i]
    H = House(1000 + i * 17, lod, tint=i)
    fn(H, i, **kw)
    return H.finish(f'house.{i}.lod{lod}')


def main():
    args = lib.argv()
    out = args[0] if args else 'assets/buildings.glb'
    lib.reset()
    mats()
    objs, firsts = [], []
    only = os.environ.get('ONLY')
    for i in range(len(DESIGNS)):
        if only and str(i) not in only.split(','):
            continue
        made = [build(i, l) for l in range(3)]
        objs += made
        firsts.append(made[0])
        print('house', i, [lib.tri_count(o) for o in made], flush=True)
    for kind, fn, n, levels in (('wall.yard', yard_wall, 3, 2), ('arch', arch_gate, 2, 2), ('windmill', windmill, 1, 2)):
        if only and kind not in only.split(','):
            continue
        for i in range(n):
            made = [fn(i, l) for l in range(levels)]
            objs += made
            firsts.append(made[0])
            print(kind, i, [lib.tri_count(o) for o in made], flush=True)
    lib.export_glb(out, objs)
    if len(args) > 1:
        for k in range(0, len(firsts), 3):
            lib.preview(args[1].replace('.png', f'_{k // 3}.png'), firsts[k:k + 3], cols=3, size=(1800, 800), elev=20, turn=-28)


main()
