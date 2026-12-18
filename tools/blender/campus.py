# campus.py GLB OUT_FBX : rebuild every block of the industrial template as a modern campus block (same slots, origins, anchors)
import bpy, bmesh, sys, math
from mathutils import Vector
a = sys.argv[sys.argv.index('--') + 1:]; glb, out = a[0], a[1]
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=glb)
S = 1400.0   # regions measured on the 1400 px preview of the template atlas (x0, y0, x1, y1, top-left origin)
R = {'ribbon': (1052, 703, 1398, 1048), 'grid': (703, 706, 1047, 1046), 'bay': (703, 1052, 1047, 1398), 'doors': (1052, 1052, 1398, 1398),
     'clad': (703, 352, 1047, 698), 'conc': (360, 20, 690, 660), 'board': (5, 705, 345, 1045), 'roof': (5, 1055, 345, 1395),
     'blue': (702, 5, 716, 345), 'red': (733, 5, 748, 345), 'dark': (790, 5, 870, 170), 'panel': (1230, 900, 1395, 1045)}
def uv(name, s, t):
    x0, y0, x1, y1 = R[name]; return ((x0 + s * (x1 - x0)) / S, 1 - (y1 - t * (y1 - y0)) / S)

class B:
    def __init__(s): s.bm = bmesh.new(); s.uv = s.bm.loops.layers.uv.new('UVMap')
    def quad(s, p, reg, st=((0, 0), (1, 0), (1, 1), (0, 1))):
        f = s.bm.faces.new([s.bm.verts.new(v) for v in p])
        for l, (u, v) in zip(f.loops, st): l[s.uv].uv = uv(reg, u, v)
    def wall(s, side, z0, z1, reg, a0=-3.0, a1=3.0, out=0.0, su=(0, 1), sv=(0, 1)):
        # outward-facing quad on side x-/x+/y-/y+ (at +-3 + out), spanning a0..a1 along the side, z0..z1
        d = 3.0 + out
        if side == 'y-': p = [(a0, -d, z0), (a1, -d, z0), (a1, -d, z1), (a0, -d, z1)]
        elif side == 'y+': p = [(a1, d, z0), (a0, d, z0), (a0, d, z1), (a1, d, z1)]
        elif side == 'x-': p = [(-d, a1, z0), (-d, a0, z0), (-d, a0, z1), (-d, a1, z1)]
        else: p = [(d, a0, z0), (d, a1, z0), (d, a1, z1), (d, a0, z1)]
        s.quad(p, reg, ((su[0], sv[0]), (su[1], sv[0]), (su[1], sv[1]), (su[0], sv[1])))
    def box(s, c, sz, reg, top='roof'):
        x, y, z = c; w, d, h = [v / 2 for v in sz]
        P = lambda i, j, k: (x + i * w, y + j * d, z + k * h)
        s.quad([P(-1, -1, -1), P(1, -1, -1), P(1, -1, 1), P(-1, -1, 1)], reg); s.quad([P(1, 1, -1), P(-1, 1, -1), P(-1, 1, 1), P(1, 1, 1)], reg)
        s.quad([P(1, -1, -1), P(1, 1, -1), P(1, 1, 1), P(1, -1, 1)], reg); s.quad([P(-1, 1, -1), P(-1, -1, -1), P(-1, -1, 1), P(-1, 1, 1)], reg)
        s.quad([P(-1, -1, 1), P(1, -1, 1), P(1, 1, 1), P(-1, 1, 1)], top)
    def canopy(s, side, a0, a1, z, depth=1.6, th=0.18, reg='clad'):
        # dock canopy: a thin slab cantilevered out of wall `side` over a0..a1 at height z (top, sides, front edge and underside)
        lo, hi = 3.0, 3.0 + depth; m = (a0 + a1) / 2; w = a1 - a0
        if side in ('y-', 'y+'): sg = -1 if side == 'y-' else 1; c = (m, sg * (lo + hi) / 2, z - th / 2); sz = (w, depth, th)
        else: sg = -1 if side == 'x-' else 1; c = ((sg * (lo + hi) / 2), m, z - th / 2); sz = (depth, w, th)
        s.box(c, sz, reg, 'conc'); x, y, zc = c; hw, hd = sz[0] / 2, sz[1] / 2; zb = zc - th / 2
        s.quad([(x - hw, y + hd, zb), (x + hw, y + hd, zb), (x + hw, y - hd, zb), (x - hw, y - hd, zb)], 'dark')
    def bumper(s, side, a, z0):
        # black rubber dock bumper standing 0.12 m proud of the wall at position a along the side
        if side in ('y-', 'y+'): sg = -1 if side == 'y-' else 1; s.box((a, sg * 3.06, z0 + 0.85), (0.25, 0.12, 0.5), 'dark', 'dark')
        else: sg = -1 if side == 'x-' else 1; s.box((sg * 3.06, a, z0 + 0.85), (0.12, 0.25, 0.5), 'dark', 'dark')
    def slab(s, z, sides, reg='roof'):
        s.quad([(-3, -3, z), (3, -3, z), (3, 3, z), (-3, 3, z)], reg)
    def done(s, me):
        s.bm.normal_update(); s.bm.to_mesh(me); s.bm.free()

def walls_of(o):
    # sides whose outer plane (+-3 in the block's local frame) carries a lot of outward-facing area
    me = o.data; A = {'x-': 0, 'x+': 0, 'y-': 0, 'y+': 0}
    for p in me.polygons:
        n, c = p.normal, p.center
        for k, ax, sg in (('x-', 0, -1), ('x+', 0, 1), ('y-', 1, -1), ('y+', 1, 1)):
            if n[ax] * sg > 0.7 and abs(c[ax] - 3 * sg) < 0.8: A[k] += p.area
    return [k for k, v in A.items() if v > 6.0], A

def build(name, sides, z0, z1):
    sub = int(name[1]); shape = name.split('_')[1]; b = B(); H = z1 - z0
    for sd in sides:
        if sub <= 3:   # ground floor variants
            b.wall(sd, z0, z0 + 0.4, 'board', out=0.05)                       # plinth
            if sub in (0, 3):   # loading dock: bay door in the middle, cladding around
                b.wall(sd, z0 + 0.4, z0 + 4.6, 'clad', -3, -1.9); b.wall(sd, z0 + 0.4, z0 + 4.6, 'bay', -1.9, 1.9); b.wall(sd, z0 + 0.4, z0 + 4.6, 'clad', 1.9, 3)
                b.wall(sd, z0 + 4.6, z1, 'ribbon', sv=(0.45, 1)) if sub == 3 else b.wall(sd, z0 + 4.6, z1, 'clad')
                b.canopy(sd, -2.3, 2.3, z0 + 5.0); b.bumper(sd, -2.1, z0); b.bumper(sd, 2.1, z0)
                if sub == 0: b.wall(sd, z1 - 0.35, z1, 'blue', out=0.03, su=(0, 1))
                else: b.wall(sd, z1 - 0.35, z1, 'red', out=0.03)
            elif sub == 1:   # wide truck door (the block the game repeats along long facades): one roller shutter, cladding around, glass above
                b.wall(sd, z0 + 0.4, z0 + 4.8, 'clad', -3, -2.2, su=(0, 0.13)); b.wall(sd, z0 + 0.4, z0 + 4.8, 'bay', -2.2, 2.2); b.wall(sd, z0 + 0.4, z0 + 4.8, 'clad', 2.2, 3, su=(0.87, 1))
                b.wall(sd, z0 + 4.8, z1, 'ribbon', sv=(0.45, 1)) if z1 - z0 > 5.2 else None
                b.canopy(sd, -2.6, 2.6, z0 + 5.2); b.bumper(sd, -2.45, z0); b.bumper(sd, 2.45, z0)
            else:   # office ground: windows with a single staff door, glass band above
                b.wall(sd, z0 + 0.4, z0 + 3.2, 'ribbon', -3, 0.8, su=(0, 0.63)); b.wall(sd, z0 + 0.4, z0 + 3.2, 'doors', 0.8, 2.2, su=(0.5, 1))
                b.wall(sd, z0 + 0.4, z0 + 3.2, 'ribbon', 2.2, 3, su=(0.87, 1)); b.wall(sd, z0 + 3.2, z1, 'ribbon')
        elif sub <= 5:   # upper floors: two storeys of 3 m
            reg = 'ribbon' if sub == 4 else 'grid'
            b.wall(sd, z0, z0 + H / 2, reg); b.wall(sd, z0 + H / 2, z1, reg)
            if sub == 5: b.wall(sd, z1 - 0.25, z1, 'conc', out=0.04)
        else:   # roofs: parapet on the wall sides
            b.wall(sd, 0, 1.0, 'clad', out=0.0)
    if sub <= 5 and not sides: b.slab(z1, sides, 'conc')
    if sub >= 6:
        b.slab(0.15, sides, 'roof')
        if sub == 7 and shape in ('O', 'H'): b.box((0.5, 0.4, 0.15 + 0.7), (2.6, 1.8, 1.4), 'clad', 'dark')         # rooftop HVAC
        if sub == 6 and shape == 'O': b.box((0, 0, 0.15 + 0.4), (1.8, 1.8, 0.8), 'panel', 'dark')                 # skylight box
    return b

SH = {'U': ['x-', 'y-', 'y+'], 'L': ['x-', 'y-'], 'H': ['x-', 'x+'], 'I': ['x-'], 'O': []}
n = 0
objs = [o for o in bpy.data.objects if o.type == 'MESH' and o.parent is None and o.name[:1] == 's']
info = {}
for o in objs:
    base = o.name.replace('_LOD1', '')
    if o.name == base:
        zs = [v.co.z for v in o.data.vertices]; _, A = walls_of(o); sides = SH[base.split('_')[1]]
        info[base] = (sides, (min(zs) if int(base[1]) <= 5 else 0.0), (max(zs) if int(base[1]) <= 5 else 1.0), A)
for o in objs:
    base = o.name.replace('_LOD1', ''); sides, z0, z1, A = info[base]
    if int(base[1]) <= 5: z1 = round(z1 * 2) / 2 if abs(z1 - round(z1)) < 0.3 else z1
    me = bpy.data.meshes.new(o.name + '_c'); build(base, sides, z0, z1).done(me)
    me.materials.append(o.data.materials[0] if o.data.materials else bpy.data.materials.new('M'))
    o.data = me; n += 1
    if o.name == base: print('BLOCK', base, sides, 'z %.2f..%.2f' % (z0, z1), {k: round(v) for k, v in A.items()})
bpy.ops.export_scene.fbx(filepath=out, object_types={'MESH', 'EMPTY'}, add_leaf_bones=False)
print('CAMPUS', n, 'blocks ->', out)
