# props.py -- builds the industrial lot props (real sizes, metres, Z up, front -Y, pivot at base centre), one FBX each.
# Flat colours are matched to texels of the game's Prop_0 atlas (exported by -modtemplate); containers, boxes and pallets use named atlas regions (REG).
# Run: Blender -b --factory-startup -P props.py -- OUTDIR PROP_0_ALBEDO.png
import bpy, bmesh, math, sys, os, random
from mathutils import Vector, Matrix
ARGS = sys.argv[sys.argv.index('--') + 1:]; OUT = ARGS[0]; ATLAS = ARGS[1] if len(ARGS) > 1 else None; os.makedirs(OUT, exist_ok=True)
import numpy as np
UVS = {}
if ATLAS:   # flat-colour texels of the Prop_0 atlas: 3x3 uniform neighbourhoods, sampled on a grid
    im = bpy.data.images.load(ATLAS); w, h = im.size; px = np.array(im.pixels[:], dtype=np.float32).reshape(h, w, 4)[:, :, :3]
    st = max(1, w // 512); g = px[::st, ::st]; gh, gw = g.shape[:2]
    var = np.zeros((gh, gw), np.float32)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1): var = np.maximum(var, np.abs(np.roll(np.roll(g, dy, 0), dx, 1) - g).sum(2))
    ok = var < 0.03; ys, xs = np.nonzero(ok); cols = g[ys, xs]; print('ATLAS', w, h, 'flat texels', len(xs))
def uv_for(c):
    if c in UVS: return UVS[c]
    t = np.array(PAL[c], np.float32); i = int(np.argmin(((cols - t) ** 2).sum(1))); y, x = ys[i] * st + st // 2, xs[i] * st + st // 2
    UVS[c] = ((x + 0.5) / w, (y + 0.5) / h); print('COLOR', c, PAL[c], '->', tuple(round(float(v), 2) for v in cols[i]), UVS[c]); return UVS[c]
PAL = {'red': (0.55, 0.12, 0.08), 'blue': (0.10, 0.22, 0.45), 'green': (0.15, 0.35, 0.20), 'orange': (0.80, 0.38, 0.08), 'grey': (0.45, 0.46, 0.47),
       'white': (0.82, 0.82, 0.80), 'dark': (0.07, 0.07, 0.08), 'steel': (0.55, 0.56, 0.58), 'wood': (0.55, 0.40, 0.24), 'card': (0.62, 0.48, 0.30),
       'yellow': (0.85, 0.65, 0.08), 'glass': (0.10, 0.13, 0.16), 'rubber': (0.03, 0.03, 0.03), 'teal': (0.10, 0.38, 0.40), 'wrap': (0.75, 0.78, 0.80),
       'pv': (0.05, 0.09, 0.20), 'lime': (0.45, 0.70, 0.15), 'navy': (0.08, 0.12, 0.28), 'concrete': (0.62, 0.61, 0.58)}
class M:
    def __init__(s): s.bm = bmesh.new(); s.mats = []; s.tex = set()
    def mi(s, c):
        if c not in s.mats: s.mats.append(c)
        return s.mats.index(c)
    def box(s, c, ctr, size, rz=0.0, rx=0.0):
        r = bmesh.ops.create_cube(s.bm, size=1.0); vs = r['verts']
        T = Matrix.Translation(Vector(ctr)) @ Matrix.Rotation(rz, 4, 'Z') @ Matrix.Rotation(rx, 4, 'X') @ Matrix.Diagonal((size[0], size[1], size[2], 1))
        bmesh.ops.transform(s.bm, matrix=T, verts=vs); i = s.mi(c)
        for f in {f for v in vs for f in v.link_faces}: f.material_index = i
    def tbox(s, regions, ctr, size, rz=0.0):
        # regions(face) -> ('tex', region) or colour; face in 'x+','x-','y+','y-','z+','z-'. UVs follow the face (s along width, t up).
        bm = s.bm; uvl = bm.loops.layers.uv.get('UVMap') or bm.loops.layers.uv.new('UVMap')
        sx, sy, sz = [v / 2 for v in size]; T = Matrix.Translation(Vector(ctr)) @ Matrix.Rotation(rz, 4, 'Z')
        C = {}
        def V(x, y, z):
            k = (x, y, z)
            if k not in C: C[k] = bm.verts.new((T @ Vector((x * sx, y * sy, z * sz, 1))).to_3d())
            return C[k]
        F = {'x+': [(1, -1, -1), (1, 1, -1), (1, 1, 1), (1, -1, 1)], 'x-': [(-1, 1, -1), (-1, -1, -1), (-1, -1, 1), (-1, 1, 1)],
             'y+': [(1, 1, -1), (-1, 1, -1), (-1, 1, 1), (1, 1, 1)], 'y-': [(-1, -1, -1), (1, -1, -1), (1, -1, 1), (-1, -1, 1)],
             'z+': [(-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)], 'z-': [(-1, 1, -1), (1, 1, -1), (1, -1, -1), (-1, -1, -1)]}
        ST = [(0, 0), (1, 0), (1, 1), (0, 1)]
        for k, cs in F.items():
            r = regions(k); f = bm.faces.new([V(*c) for c in cs])
            if isinstance(r, tuple): f.material_index = s.mi('tex'); s.tex.add(f.index if False else id(f))
            else: f.material_index = s.mi(r)
            for li, l in enumerate(f.loops): l[uvl].uv = reg_uv(r[1], *ST[li]) if isinstance(r, tuple) else (0, 0)
    def cyl(s, c, ctr, r, h, axis='Z', seg=16, rz=0.0):
        res = bmesh.ops.create_cone(s.bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=h); vs = res['verts']
        R = {'Z': Matrix(), 'X': Matrix.Rotation(math.pi / 2, 4, 'Y'), 'Y': Matrix.Rotation(math.pi / 2, 4, 'X')}[axis]
        bmesh.ops.transform(s.bm, matrix=Matrix.Translation(Vector(ctr)) @ Matrix.Rotation(rz, 4, 'Z') @ R, verts=vs); i = s.mi(c)
        for f in {f for v in vs for f in v.link_faces}: f.material_index = i
    def tcyl(s, region, ctr, r, h, seg=24, cap='white'):
        bm = s.bm; uvl = bm.loops.layers.uv.get('UVMap') or bm.loops.layers.uv.new('UVMap'); cx, cy, cz = ctr; ti = s.mi('tex'); ci = s.mi(cap)
        bot = [bm.verts.new((cx + r * math.cos(2 * math.pi * k / seg), cy + r * math.sin(2 * math.pi * k / seg), cz - h / 2)) for k in range(seg)]
        top = [bm.verts.new((v.co.x, v.co.y, cz + h / 2)) for v in bot]
        for k in range(seg):
            k2 = (k + 1) % seg; f = bm.faces.new([bot[k], bot[k2], top[k2], top[k]]); f.material_index = ti
            for l, st in zip(f.loops, [(k / seg, 0), ((k + 1) / seg, 0), ((k + 1) / seg, 1), (k / seg, 1)]): l[uvl].uv = reg_uv(region, *st)
        for ring, rev in ((top, False), (bot, True)):
            f = bm.faces.new(list(reversed(ring)) if rev else ring); f.material_index = ci
    def save(s, name, far=False):
        bmesh.ops.recalc_face_normals(s.bm, faces=s.bm.faces)
        if not s.bm.loops.layers.uv.get('UVMap'): s.bm.loops.layers.uv.new('UVMap')
        me = bpy.data.meshes.new(name); s.bm.to_mesh(me); uvl = me.uv_layers['UVMap']
        if ATLAS:
            for p in me.polygons:
                if s.mats[p.material_index] == 'tex': continue
                u = uv_for(s.mats[p.material_index])
                for li in p.loop_indices: uvl.data[li].uv = u
        for c in s.mats:
            col = PAL.get(c, (0.5, 0.5, 0.5)); mn = 'Prop_0' if c == 'tex' else 'C_%02x%02x%02x' % tuple(int(v * 255) for v in col); m = bpy.data.materials.get(mn) or bpy.data.materials.new(mn)
            m.diffuse_color = (*col, 1); me.materials.append(m)
        o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
        for x in list(bpy.context.scene.objects):
            x.select_set(x == o)
        bpy.context.view_layer.objects.active = o
        bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + '.fbx'), use_selection=True, apply_unit_scale=True, bake_space_transform=False, object_types={'MESH'}, mesh_smooth_type='FACE', add_leaf_bones=False)
        bpy.data.objects.remove(o); print('PROP', name, len(me.polygons), 'faces', s.mats)

REG = {'red_door': (4621, 2064, 5108, 2540, 0), 'red_side': (5131, 2064, 5623, 3052, 1), 'green_door': (5643, 2064, 6081, 2545, 0), 'green_side': (6102, 2064, 7155, 2545, 0),
       'blue_door': (5643, 2567, 6081, 3052, 0), 'blue_side': (6102, 2567, 7155, 3052, 0), 'parcel': (7180, 3090, 8180, 4080, 0), 'wood': (2070, 10, 3060, 1010, 0),
       'red_roof': (5131, 2064, 5623, 2300, 1), 'green_roof': (6102, 2064, 6330, 2545, 0), 'blue_roof': (6102, 2567, 6330, 3052, 0),
       'whitepanel': (2070, 1545, 3060, 2035, 0), 'corrugated': (10, 1030, 1010, 2030, 0), 'bin': (1040, 2066, 1516, 2534, 0)}
def reg_uv(name, s_, t_):
    x0, y0, x1, y1, rot = REG[name]
    if rot: x, y = x1 - t_ * (x1 - x0), y1 - s_ * (y1 - y0)
    else: x, y = x0 + s_ * (x1 - x0), y1 - t_ * (y1 - y0)
    return (x / 8192, 1 - y / 8192)
L, W, H = 6.06, 2.44, 2.59   # 20 ft ISO container
def container(m, c, x, y, z, rz=0.0):
    side, door = c + '_side', c + '_door'
    m.tbox(lambda f: ('tex', side) if f[0] == 'x' else (('tex', c + '_roof') if f == 'z+' else (('tex', door) if f[0] == 'y' else 'dark')), (x, y, z + H / 2), (W, L, H), rz)

def stack(name, places, seed):
    random.seed(seed); m = M(); cols = ['red', 'blue', 'green']
    for (x, y, z, rz) in places: container(m, random.choice(cols), x, y, z, rz)
    m.save(name)
stack('Containers 2x2', [(-1.24, 0, 0, 0), (1.24, 0, 0, 0), (-1.24, 0, H, 0), (1.24, 0, H, 0)], 1)
stack('Containers column of 3', [(-1.24, 0, 0, 0), (-1.24, 0, H, 0), (-1.24, 0, 2 * H, 0), (1.24, 0, 0, 0)], 2)
stack('Containers pyramid', [(-1.24, 0, 0, 0), (1.24, 0, 0, 0), (0, 0, H, 0)], 3)
stack('Containers 2 high', [(0, 0, 0, 0), (0, 0, H, 0.06)], 4)

def pallet(m, x, y, z, load='card', layers=2):
    for k in range(3): m.box('wood', (x, y - 0.5 + k * 0.5, z + 0.05), (1.2, 0.1, 0.1))
    m.tbox(lambda f: ('tex', 'wood'), (x, y, z + 0.125), (1.2, 1.0, 0.04))
    for i in range(layers):
        if load == 'card': m.tbox(lambda f: ('tex', 'parcel'), (x, y, z + 0.145 + 0.25 + i * 0.5), (1.12, 0.92, 0.48))
        else: m.box(load, (x, y, z + 0.145 + 0.25 + i * 0.5), (1.12, 0.92, 0.48))
m = M()
for i, (x, y) in enumerate([(-1.4, -1.1), (0, -1.1), (1.4, -1.1), (-1.4, 0.2), (0, 0.2), (-0.7, 1.5), (0.7, 1.5)]):
    pallet(m, x, y, 0, 'wrap' if i % 3 == 0 else 'card', 1 + (i % 3))
for x in (-0.6, 0.6): m.box('wood', (x, 0.2, 1.6), (1.2, 0.1, 0.1))
m.save('Pallets and boxes')
m = M()
for (x, y, r) in [(-1.3, 0, 0.9), (0.6, -0.6, 0.75), (0.7, 1.2, 0.6)]:
    for s in (-1, 1): m.cyl('wood', (x + s * 0.4, y, r), r, 0.06, 'X', 20)
    m.cyl('dark', (x, y, r), r * 0.55, 0.8, 'X', 16)
m.save('Cable reels')
m = M()
for (x, y) in [(-1.6, 0), (1.6, 0)]:
    m.tcyl('corrugated', (x, y, 0.9 + 2.4), 1.4, 4.8, 24, 'steel'); m.cyl('steel', (x, y, 0.9 + 4.8 + 0.15), 1.2, 0.3, 'Z', 24)
    for a in range(4): m.box('steel', (x + 1.0 * math.cos(a * math.pi / 2 + 0.78), y + 1.0 * math.sin(a * math.pi / 2 + 0.78), 0.45), (0.15, 0.15, 0.9))
    m.box('steel', (x, y - 1.45, 3.2), (0.45, 0.06, 4.6))
m.box('steel', (0, 0, 4.5), (0.5, 0.15, 0.15)); m.cyl('steel', (0, -1.0, 1.0), 0.12, 2.0, 'Z', 8)
m.save('Storage tanks')
m = M()   # forklift, forks to -Y
m.box('yellow', (0, 0.2, 0.75), (1.1, 1.6, 0.8)); m.box('dark', (0, 0.85, 0.75), (1.05, 0.4, 0.9))
for sx in (-0.5, 0.5):
    for sy in (-0.35, 0.6): m.cyl('rubber', (sx, sy, 0.3), 0.3, 0.25, 'X', 12)
    m.box('dark', (sx * 0.8, 0.5, 1.6), (0.06, 0.06, 1.3)); m.box('steel', (sx * 0.7, -0.75, 1.5), (0.1, 0.1, 2.6))
m.box('dark', (0, 0.5, 2.25), (1.0, 1.0, 0.06)); m.box('dark', (0, -0.65, 0.4), (1.0, 0.08, 0.5))
for sx in (-0.3, 0.3): m.box('steel', (sx, -1.25, 0.08), (0.12, 1.1, 0.05))
m.save('Forklift')
m = M()   # skip bin
m.tbox(lambda f: ('tex', 'bin') if f != 'z+' and f != 'z-' else 'dark', (0, 0, 0.8), (2.2, 4.0, 1.5)); m.box('dark', (0, 0, 1.58), (2.3, 4.1, 0.08))
m.box('dark', (0, 0, 0.06), (1.8, 3.6, 0.12)); m.save('Skip bin')
m = M()   # box truck, cab to -Y
m.tbox(lambda f: ('tex', 'whitepanel') if f[0] in 'xy' else 'white', (0, 0.9, 2.05), (2.45, 5.2, 2.6)); m.box('dark', (0, 0.3, 0.75), (2.0, 7.0, 0.35))
m.box('white', (0, -2.55, 1.55), (2.35, 1.9, 2.1)); m.box('glass', (0, -3.48, 2.0), (2.1, 0.06, 0.9)); m.box('glass', (0, -2.6, 2.05), (2.37, 0.9, 0.7))
m.box('dark', (0, -3.5, 0.75), (2.4, 0.15, 0.4)); m.box('steel', (0, 3.52, 2.05), (2.4, 0.04, 2.5))
for sy in (-2.6, 1.9, 3.0):
    for sx in (-1.0, 1.0): m.cyl('rubber', (sx, sy, 0.5), 0.5, 0.35, 'X', 14)
m.save('Box truck')

# ---- modern industrial park additions: rooftop solar, EV charging, tractor-trailer, gatehouse, staff pergola ----
def solar(name, rows, length):
    m = M(); tilt = math.radians(15); d = 1.7   # panel row: 1.7 m deep, tilted 15 deg to the south (-Y), rows 2.2 m apart
    for i in range(rows):
        y = (i - (rows - 1) / 2) * 2.2; zc = 0.35 + d / 2 * math.sin(tilt)
        m.box('pv', (0, y, zc), (length, d, 0.05), 0, tilt)
        for k in range(int(length / 1.05) + 1):   # module joints
            x = -length / 2 + k * length / int(length / 1.05)
            m.box('steel', (x, y, zc + 0.03), (0.04, d, 0.02), 0, tilt)
        m.box('steel', (0, y, zc + 0.03), (length, 0.03, 0.02), 0, tilt)
        for x in (-length / 2 + 0.2, 0, length / 2 - 0.2):   # ballast frames
            m.box('steel', (x, y - 0.75, 0.15), (0.08, 0.08, 0.3)); m.box('steel', (x, y + 0.75, 0.3), (0.08, 0.08, 0.6))
            m.box('concrete', (x, y, 0.05), (0.35, 1.9, 0.1))
    m.save(name)
solar('Solar array', 3, 5.4)
solar('Solar array small', 2, 3.3)

m = M()   # three EV charging posts on a kerb, cable holsters, yellow bollards in front (front -Y)
m.box('concrete', (0, 0.1, 0.07), (4.6, 0.9, 0.14))
for x in (-1.5, 0, 1.5):
    m.box('white', (x, 0.15, 0.14 + 0.8), (0.42, 0.3, 1.6)); m.box('lime', (x, 0.15, 0.14 + 1.45), (0.44, 0.32, 0.12))
    m.box('dark', (x, -0.01, 0.14 + 1.15), (0.28, 0.02, 0.32)); m.cyl('dark', (x + 0.24, 0.1, 0.9), 0.05, 0.9, 'Z', 8)
    m.box('dark', (x + 0.24, 0.05, 1.05), (0.08, 0.12, 0.18))
    m.cyl('yellow', (x + 0.75, -0.55, 0.5), 0.09, 1.0, 'Z', 10)
m.box('lime', (0, -0.9, 0.01), (4.6, 0.1, 0.02))
m.save('EV chargers')

m = M()   # semi tractor (conventional), front -Y
m.box('dark', (0, 0.4, 0.75), (1.0, 6.6, 0.3))
m.box('navy', (0, -2.55, 1.35), (2.2, 1.5, 1.1)); m.box('navy', (0, -1.0, 1.95), (2.45, 1.7, 2.3)); m.box('navy', (0, 0.35, 2.15), (2.45, 1.0, 2.7))
m.box('glass', (0, -1.86, 2.55), (2.2, 0.05, 0.85), 0, math.radians(-12)); m.box('glass', (0, -1.0, 2.6), (2.47, 1.2, 0.6))
m.box('steel', (0, -3.32, 1.2), (1.6, 0.06, 0.8)); m.box('steel', (0, -3.4, 0.62), (2.4, 0.2, 0.3))
for sx in (-1.25, 1.25): m.cyl('steel', (sx * 0.95, -0.05, 0.85), 0.32, 1.2, 'Y', 14); m.cyl('steel', (sx * 0.98, 0.6, 3.1), 0.09, 2.4, 'Z', 8)
m.box('dark', (0, 2.6, 1.12), (1.6, 1.3, 0.14))
for sy in (-2.3, 2.0, 3.35):
    for sx in (-1.0, 1.0): m.cyl('rubber', (sx, sy, 0.52), 0.52, 0.4 if sy < 0 else 0.6, 'X', 14)
m.save('Semi tractor')

m = M()   # 28 ft box trailer parked on its landing legs, rear doors +Y
m.tbox(lambda f: ('tex', 'whitepanel') if f[0] in 'x' else ('white' if f != 'y+' else 'steel'), (0, 0, 1.25 + 1.4), (2.6, 8.5, 2.8))
m.box('dark', (0, 1.0, 1.1), (2.3, 6.0, 0.3)); m.box('dark', (0, 4.3, 1.0), (2.5, 0.15, 0.2))
for sx in (-1.0, 1.0):
    m.cyl('rubber', (sx, 2.9, 0.52), 0.52, 0.6, 'X', 14); m.box('steel', (sx * 0.9, -2.2, 0.6), (0.12, 0.12, 1.2)); m.box('steel', (sx * 0.9, -2.2, 0.04), (0.3, 0.3, 0.08))
m.box('steel', (0, 4.26, 2.65), (0.04, 0.02, 2.7))
m.save('Box trailer')

m = M()   # gatehouse with flat roof overhang and a striped boom barrier along +X
m.box('concrete', (0, 0, 0.1), (2.8, 2.4, 0.2)); m.box('white', (0, 0, 0.2 + 0.5), (2.2, 1.8, 1.0))
m.box('glass', (0, 0, 1.2 + 0.6), (2.2, 1.8, 1.2)); m.box('white', (0, 0, 2.4 + 0.15), (2.2, 1.8, 0.3))
for (x, y) in [(-1.08, -0.88), (1.08, -0.88), (-1.08, 0.88), (1.08, 0.88)]: m.box('dark', (x, y, 1.8), (0.06, 0.06, 1.2))
m.box('dark', (0, 0, 2.6 + 0.08), (3.0, 2.6, 0.16)); m.box('lime', (0, -1.31, 2.68), (3.0, 0.02, 0.16))
m.box('yellow', (1.7, -1.0, 0.55), (0.35, 0.35, 1.1))
for k in range(8): m.box('red' if k % 2 == 0 else 'white', (1.95 + 0.5 * k + 0.25, -1.0, 1.0), (0.5, 0.1, 0.1))
m.cyl('yellow', (6.2, -1.0, 0.45), 0.08, 0.9, 'Z', 8)
bmesh.ops.translate(m.bm, vec=Vector((-1.9, 0, 0)), verts=m.bm.verts)   # pivot at the centre of booth + barrier
m.save('Gatehouse')

m = M()   # staff break area: steel pergola with timber slats, two picnic tables, planters
for (x, y) in [(-2.3, -1.6), (2.3, -1.6), (-2.3, 1.6), (2.3, 1.6)]: m.box('dark', (x, y, 1.4), (0.14, 0.14, 2.8))
for y in (-1.6, 1.6): m.box('dark', (0, y, 2.75), (4.9, 0.16, 0.2))
for k in range(12): m.box('wood', (-2.2 + k * 0.4, 0, 2.9), (0.08, 3.6, 0.1))
for x in (-1.1, 1.1):
    m.box('wood', (x, 0, 0.74), (0.85, 1.9, 0.05))
    for sx in (-0.62, 0.62): m.box('wood', (x + sx, 0, 0.44), (0.3, 1.9, 0.04))
    for sy in (-0.75, 0.75): m.box('dark', (x, sy, 0.37), (1.5, 0.06, 0.06)); m.box('dark', (x, sy, 0.37), (0.06, 0.06, 0.74))
for (x, y) in [(-2.9, 0), (2.9, 0)]: m.box('concrete', (x, y, 0.3), (0.6, 2.4, 0.6)); m.box('green', (x, y, 0.65), (0.5, 2.3, 0.2))
m.save('Staff pergola')


# ---- logistics (1.2): reefer trailer, delivery vans, parcel roll cages, yard tractor ----
m = M()   # 53 ft refrigerated trailer on its landing legs, reefer unit on the front wall (-Y), rear doors +Y
m.tbox(lambda f: ('tex', 'whitepanel') if f[0] in 'x' else ('white' if f != 'y+' else 'steel'), (0, 0, 1.25 + 1.4), (2.6, 12.0, 2.8))
m.box('white', (0, -6.25, 2.6), (2.1, 0.5, 1.9)); m.tbox(lambda f: ('tex', 'whitepanel') if f == 'y-' else 'white', (0, -6.52, 2.6), (1.9, 0.06, 1.6))
m.box('dark', (0, -6.52, 3.15), (1.4, 0.07, 0.4)); m.box('dark', (0, 1.5, 1.1), (2.3, 8.5, 0.3)); m.box('dark', (0, 6.05, 1.0), (2.5, 0.15, 0.2))
for sy in (4.2, 5.4):
    for sx in (-1.0, 1.0): m.cyl('rubber', (sx, sy, 0.52), 0.52, 0.6, 'X', 14)
for sx in (-1.0, 1.0): m.box('steel', (sx * 0.9, -3.4, 0.6), (0.12, 0.12, 1.2)); m.box('steel', (sx * 0.9, -3.4, 0.04), (0.3, 0.3, 0.08))
m.box('steel', (0, 6.02, 2.65), (0.04, 0.02, 2.7))
m.save('Reefer trailer')

def van(m, x, c, rz=0.0):   # high-roof delivery van, nose to -Y
    m.box(c, (x, 0.45, 1.45), (2.0, 4.3, 2.3)); m.box(c, (x, -2.25, 1.05), (1.95, 1.1, 1.3))
    m.box('glass', (x, -1.72, 1.85), (1.85, 0.06, 0.75), 0, math.radians(-25)); m.box('glass', (x, -1.25, 1.95), (2.02, 0.9, 0.55))
    m.box('dark', (x, -2.82, 0.7), (2.0, 0.12, 0.35)); m.box('dark', (x, 2.62, 0.55), (2.0, 0.1, 0.25)); m.box('glass', (x, 2.61, 1.9), (1.6, 0.04, 0.7))
    m.box('dark', (x + 1.01, 0.4, 1.3), (0.02, 1.4, 1.7))   # sliding door
    for sy in (-2.0, 1.6):
        for sx in (-0.88, 0.88): m.cyl('rubber', (x + sx, sy, 0.36), 0.36, 0.25, 'X', 12)
m = M(); m.box('concrete', (0, 0, 0.01), (7.4, 6.0, 0.02))
for k, (x, c) in enumerate([(-2.4, 'white'), (0, 'white'), (2.4, 'orange')]):
    van(m, x, c); m.box('white', (x - 1.2, 0.0, 0.021), (0.12, 5.6, 0.02))
m.box('white', (3.6, 0.0, 0.021), (0.12, 5.6, 0.02)); m.save('Delivery vans')

m = M()   # parcel roll cages: steel mesh cages on castors, some full of boxes, by a dock
for i, (x, y) in enumerate([(-1.6, -0.5), (-0.8, -0.5), (0, -0.5), (0.8, -0.5), (-1.2, 0.6), (-0.4, 0.6), (0.4, 0.6)]):
    for sx in (-0.33, 0.33):
        for sy in (-0.38, 0.38): m.box('steel', (x + sx, y + sy, 0.95), (0.03, 0.03, 1.7)); m.cyl('rubber', (x + sx, y + sy, 0.07), 0.07, 0.05, 'X', 8)
    for z in (0.15, 0.95, 1.78): m.box('steel', (x, y - 0.38, z), (0.7, 0.03, 0.03)); m.box('steel', (x, y + 0.38, z), (0.7, 0.03, 0.03))
    m.box('steel', (x, y, 0.15), (0.7, 0.8, 0.04))
    for j in range(1 + i % 3):
        m.tbox(lambda f: ('tex', 'parcel'), (x + (j % 2 - 0.5) * 0.25, y, 0.37 + j * 0.42), (0.55, 0.62, 0.4))
m.save('Parcel cages')

m = M()   # yard tractor (terminal tractor): one-seat cab offset to the side, fifth wheel behind, front -Y
m.box('dark', (0, 0.3, 0.8), (1.2, 5.0, 0.35)); m.box('yellow', (0, -1.6, 1.15), (2.3, 1.4, 0.9))
m.box('yellow', (-0.55, -0.6, 2.05), (1.2, 1.6, 2.1)); m.box('glass', (-0.55, -1.42, 2.4), (1.1, 0.05, 1.0)); m.box('glass', (-1.16, -0.6, 2.4), (0.05, 1.4, 1.0))
m.box('steel', (0, 1.7, 1.15), (1.6, 1.4, 0.12)); m.box('dark', (0, 1.7, 1.25), (1.0, 0.9, 0.1))
for sy in (-1.6, 1.8):
    for sx in (-1.05, 1.05): m.cyl('rubber', (sx, sy, 0.55), 0.55, 0.45, 'X', 14)
m.save('Yard tractor')
