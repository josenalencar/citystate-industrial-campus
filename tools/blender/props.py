# props.py -- builds the industrial lot props (real sizes, metres, Z up, front -Y, pivot at base centre), one FBX each.
# Flat colours are matched to texels of the game's Prop_0 atlas (exported by -modtemplate); containers, boxes and pallets use named atlas regions (REG).
# The vehicles are modelled from side profiles (extruded and bevelled), lathed tyres with rims and hubs, and thin trim plates
# (framed glass, seams, lamps), smooth-shaded with hard edges above 40 degrees, so they read like the game's own vehicles.
# Run: Blender -b --factory-startup -P props.py -- OUTDIR PROP_0_ALBEDO.png
import bpy, bmesh, math, sys, os, random
from mathutils import Vector, Matrix
ARGS = sys.argv[sys.argv.index('--') + 1:]; OUT = ARGS[0]; ATLAS = ARGS[1] if len(ARGS) > 1 else None; os.makedirs(OUT, exist_ok=True)
import numpy as np
UVS = {}
def texture(path):   # an image as compact bytes, freed at once: reading .pixels[:] as a list takes ten gigabytes for an 8192 atlas
    im = bpy.data.images.load(path); w, h = im.size; a = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(a); bpy.data.images.remove(im)
    a *= 255; a += .5; return a.astype(np.uint8).reshape(h, w, 4)
if ATLAS:   # flat-colour texels of the Prop_0 atlas: 3x3 uniform neighbourhoods, sampled on a grid
    px = texture(ATLAS); h, w = px.shape[:2]
    st = max(1, w // 1024); g = px[st // 2::st, st // 2::st, :3].astype(np.float32) / 255; gh, gw = g.shape[:2]   # sampled where uv_for points
    var = np.zeros((gh, gw), np.float32)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1): var = np.maximum(var, np.abs(np.roll(np.roll(g, dy, 0), dx, 1) - g).sum(2))
    # a spot is used only if it is opaque (the game cuts away what is not, and far away the texels around it blend in), not metallic, not in baked shade
    mp = texture(ATLAS.replace('albedo', 'mask')); q_ = mp.shape[0] / gw; ii = ((np.arange(gw) + .5) * q_).astype(int); mg = mp[ii][:, ii].astype(np.float32) / 255; del mp   # metal, occlusion, -, smoothness
    full = px[:, :, 3].reshape(gh, st, gw, st).min(axis=(1, 3)) > 252; solid = full.copy(); del px   # every texel of the cell
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1): solid &= np.roll(np.roll(full, dy, 0), dx, 1)
    ok = (var < 0.06) & solid & (mg[:, :, 0] < .1) & (mg[:, :, 1] > .8) & (mg[:, :, 3] < .93); ys, xs = np.nonzero(ok); cols = g[ys, xs]; print('ATLAS', w, h, 'flat texels', len(xs))
def uv_for(c):
    if c in UVS: return UVS[c]
    t = np.array(PAL[c], np.float32); i = int(np.argmin(((cols - t) ** 2).sum(1))); y, x = ys[i] * st + st // 2, xs[i] * st + st // 2
    UVS[c] = ((x + 0.5) / w, (y + 0.5) / h); print('COLOR', c, PAL[c], '->', tuple(round(float(v), 2) for v in cols[i]), UVS[c]); return UVS[c]
PAL = {'red': (0.55, 0.12, 0.08), 'blue': (0.10, 0.22, 0.45), 'green': (0.15, 0.35, 0.20), 'orange': (0.80, 0.38, 0.08), 'grey': (0.45, 0.46, 0.47),
       'white': (0.82, 0.82, 0.80), 'dark': (0.07, 0.07, 0.08), 'steel': (0.55, 0.56, 0.58), 'wood': (0.55, 0.40, 0.24), 'card': (0.62, 0.48, 0.30),
       'yellow': (0.85, 0.65, 0.08), 'glass': (0.10, 0.13, 0.16), 'rubber': (0.03, 0.03, 0.03), 'teal': (0.10, 0.38, 0.40), 'wrap': (0.75, 0.78, 0.80),
       'pv': (0.05, 0.09, 0.20), 'lime': (0.45, 0.70, 0.15), 'navy': (0.08, 0.12, 0.28), 'concrete': (0.62, 0.61, 0.58),
       # vehicle colours, each chosen to land on an existing flat texel of the atlas (stored sRGB values)
       'cabblue': (0.17, 0.31, 0.58), 'chrome': (0.52, 0.53, 0.54), 'graphite': (0.19, 0.20, 0.20), 'tyre': (0.10, 0.10, 0.10),
       'lamp': (0.89, 0.90, 0.89), 'lampred': (0.94, 0.22, 0.13)}
SHARP = math.radians(40)   # vehicles: edges sharper than this keep a hard normal, the rest are smoothed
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
        return vs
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

    # ---- detail helpers for the vehicles: bevelled boxes, extruded side profiles, thin plates, bars, lathed shapes ----
    def bevel(s, verts, r, seg=2, min_angle=0.35):
        # rounds the edges of one piece (the edges among `verts` whose faces meet at more than min_angle radians)
        if r <= 0: return
        vset = set(verts); es = {e for v in vset for e in v.link_edges if e.verts[0] in vset and e.verts[1] in vset}
        for f in {f for e in es for f in e.link_faces}: f.normal_update()
        es = [e for e in es if e.is_manifold and e.calc_face_angle(0.0) > min_angle]
        if es: bmesh.ops.bevel(s.bm, geom=es, offset=r, offset_type='OFFSET', profile_type='SUPERELLIPSE', segments=seg, profile=0.5, affect='EDGES',
                               clamp_overlap=True, material=-1, miter_outer='SHARP', miter_inner='SHARP', vmesh_method='ADJ')
    def rbox(s, c, ctr, size, r=0.03, seg=2, rz=0.0, rx=0.0):   # box with rounded edges
        vs = s.box(c, ctr, size, rz, rx); s.bevel(vs, min(r, min(size) * 0.45), seg if max(size) > 0.4 else 1)   # small parts: one bevel segment
    def prism(s, c, prof, x0, x1, r=0.0, seg=3):
        # side profile [(y, z), ...] extruded across the width from x0 to x1, edges rounded by r
        if sum(prof[k][0] * prof[(k + 1) % len(prof)][1] - prof[(k + 1) % len(prof)][0] * prof[k][1] for k in range(len(prof))) < 0: prof = prof[::-1]
        bm = s.bm; n = len(prof); a = [bm.verts.new((x0, y, z)) for y, z in prof]; b = [bm.verts.new((x1, y, z)) for y, z in prof]; i = s.mi(c)
        fs = [bm.faces.new(list(reversed(a))), bm.faces.new(b)] + [bm.faces.new([a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]]) for k in range(n)]
        for f in fs: f.material_index = i; f.normal_update()
        s.bevel(a + b, r, seg); return fs
    def slab(s, c, pts, t=0.015, out=None):
        # thin plate (glass, seams, panels) raised t off a planar polygon given by 3D corner points
        P = [Vector(p) for p in pts]; n = (P[1] - P[0]).cross(P[2] - P[0]).normalized()
        if out is not None and n.dot(Vector(out)) < 0: n = -n
        bm = s.bm; a = [bm.verts.new(p) for p in P]; b = [bm.verts.new(p + n * t) for p in P]; k_ = len(P); i = s.mi(c)
        for f in [bm.faces.new(list(reversed(a))), bm.faces.new(b)] + [bm.faces.new([a[k], a[(k + 1) % k_], b[(k + 1) % k_], b[k]]) for k in range(k_)]: f.material_index = i
    def window(s, pts, out, frame=0.045):   # glass pane sitting in a dark rubber frame a little larger than it
        P = [Vector(p) for p in pts]; c = sum(P, Vector()) / len(P)
        s.slab('graphite', [p + (p - c).normalized() * frame for p in P], 0.01, out); s.slab('glass', P, 0.018, out)
    def bar(s, c, p0, p1, w, h=None):   # square bar between two points
        p0, p1 = Vector(p0), Vector(p1); d = p1 - p0
        q = d.to_track_quat('Z', 'X' if abs(d.normalized().z) > 0.9 else 'Y').to_matrix().to_4x4()
        vs = bmesh.ops.create_cube(s.bm, size=1.0)['verts']
        bmesh.ops.transform(s.bm, matrix=Matrix.Translation((p0 + p1) / 2) @ q @ Matrix.Diagonal((w, h or w, d.length, 1)), verts=vs); i = s.mi(c)
        for f in {f for v in vs for f in v.link_faces}: f.material_index = i
    def tube(s, c, ctr, r, h, axis='Z', seg=16, cap=0.0):   # cylinder with rounded rims (tanks, stacks); cap = rim radius
        k = min(cap, r * 0.4, h * 0.4); a = h / 2
        prof = [(0, -a, c), (r - k, -a, c), (r - 0.3 * k, -a + 0.3 * k, c), (r, -a + k, c), (r, a - k, c), (r - 0.3 * k, a - 0.3 * k, c), (r - k, a, c), (0, a, None)] if k > 0 \
            else [(0, -a, c), (r, -a, c), (r, a, c), (0, a, None)]
        s.lathe(prof, ctr, axis, seg)
    def lathe(s, prof, ctr, axis='X', seg=20):
        # surface of revolution: prof [(radius, axial, colour of the band to the next point)]; radius 0 closes an end
        bm = s.bm; C = Vector(ctr); rings = []
        def P(r, a, k):
            u, v = r * math.cos(2 * math.pi * k / seg), r * math.sin(2 * math.pi * k / seg)
            return C + Vector({'X': (a, u, v), 'Y': (u, a, v), 'Z': (u, v, a)}[axis])
        for r, a, _ in prof: rings.append([bm.verts.new(P(0, a, 0))] if r < 1e-6 else [bm.verts.new(P(r, a, k)) for k in range(seg)])
        for j in range(len(prof) - 1):
            A, B = rings[j], rings[j + 1]; i = s.mi(prof[j][2])
            for k in range(seg):
                k2 = (k + 1) % seg
                vs = [A[0], B[k], B[k2]] if len(A) == 1 else ([A[k], A[k2], B[0]] if len(B) == 1 else [A[k], A[k2], B[k2], B[k]])
                bm.faces.new(vs).material_index = i

    def save(s, name, far=False, smooth=False):
        if not far and len(s.bm.faces) > 1000:   # a light copy for the distance: small parts gone, round edges flattened, colours untouched
            q = M(); q.bm = s.bm.copy(); q.mats = list(s.mats); q.tex = s.tex; q.bm.faces.ensure_lookup_table(); seen = set(); gone = []
            for f0 in q.bm.faces:
                if f0 in seen: continue
                part = []; todo = [f0]; seen.add(f0)
                while todo:
                    f = todo.pop(); part.append(f)
                    for e in f.edges:
                        for g in e.link_faces:
                            if g not in seen: seen.add(g); todo.append(g)
                vs = {v for f in part for v in f.verts}; ext = sorted(max(v.co[k] for v in vs) - min(v.co[k] for v in vs) for k in range(3))
                if ext[2] < .45 or ext[1] < .09: gone += list(vs)
            bmesh.ops.delete(q.bm, geom=list(set(gone)), context='VERTS'); bmesh.ops.remove_doubles(q.bm, verts=q.bm.verts[:], dist=.004)
            bmesh.ops.dissolve_limit(q.bm, angle_limit=.42, verts=q.bm.verts[:], edges=q.bm.edges[:], delimit={'MATERIAL', 'UV'}); n0 = len(s.bm.faces); q.save(name + ' far', True); print('LIGHT', name, n0, '->', len(bpy.data.meshes[name + ' far'].polygons) if name + ' far' in bpy.data.meshes else '?')
        if smooth:   # vehicles: triangulated, smooth normals with hard creases and hard material borders, normals exported as they are
            bm = s.bm; bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method='BEAUTY', ngon_method='BEAUTY'); bm.normal_update()
            for f in bm.faces: f.smooth = True
            for e in bm.edges:
                lf = e.link_faces
                e.smooth = len(lf) == 2 and lf[0].material_index == lf[1].material_index and e.calc_face_angle(0.0) <= SHARP
        else: bmesh.ops.recalc_face_normals(s.bm, faces=s.bm.faces)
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
        bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + '.fbx'), use_selection=True, apply_unit_scale=True, bake_space_transform=False, object_types={'MESH'},
                                 mesh_smooth_type='OFF' if smooth else 'FACE', add_leaf_bones=False)
        bpy.data.objects.remove(o); print('PROP', name, len(me.polygons), 'faces', s.mats)

REG = {'red_door': (4621, 2064, 5108, 2540, 0), 'red_side': (5131, 2064, 5623, 3052, 1), 'green_door': (5643, 2064, 6081, 2545, 0), 'green_side': (6102, 2064, 7155, 2545, 0),
       'blue_door': (5643, 2567, 6081, 3052, 0), 'blue_side': (6102, 2567, 7155, 3052, 0), 'parcel': (7180, 3090, 8180, 4080, 0), 'wood': (2070, 10, 3060, 1010, 0),
       'red_roof': (5131, 2064, 5623, 2300, 1), 'green_roof': (6102, 2064, 6330, 2545, 0), 'blue_roof': (6102, 2567, 6330, 3052, 0),
       'whitepanel': (2070, 1545, 3060, 2035, 0), 'corrugated': (10, 1030, 1010, 2030, 0), 'bin': (1040, 2066, 1516, 2534, 0),
       'plainwhite': (2080, 1560, 2330, 2025, 0), 'shutter': (10, 1030, 1010, 2030, 1)}   # clean weathered white sheet (trailer walls); corrugation turned horizontal (roller door)
def reg_uv(name, s_, t_):
    x0, y0, x1, y1, rot = REG[name]
    if rot: x, y = x1 - t_ * (x1 - x0), y1 - s_ * (y1 - y0)
    else: x, y = x0 + s_ * (x1 - x0), y1 - t_ * (y1 - y0)
    return (x / 8192, 1 - y / 8192)

# ---- shared vehicle parts ----
def arc(yc, zc, r, zcut, n=10):   # wheel-arch cut for a side profile: points over the wheel from front to rear, starting and ending at height zcut
    a = math.asin(max(-1.0, min(1.0, (zcut - zc) / r)))
    return [(yc + r * math.cos(t), zc + r * math.sin(t)) for t in [math.pi - a - (math.pi - 2 * a) * k / n for k in range(n + 1)]]
def lerp(p, q, t): return tuple(a + (b - a) * t for a, b in zip(p, q))
def wheel(m, x, y, r, w, side, dual=False, seg=24, rim='chrome'):
    # tyre with rounded shoulders and sidewall bulge, recessed rim with lip, dish and hub, lathed about X;
    # side=+1/-1 puts the rim face outwards; dual = twin tyres with a groove between them
    h = w / 2
    p = [(0, -h, 'graphite'), (0.6 * r, -h, 'tyre'), (0.9 * r, -0.97 * h, 'tyre'), (r, -0.72 * h, 'tyre')]
    if dual: p += [(r, -0.05, 'tyre'), (0.88 * r, -0.015, 'tyre'), (0.88 * r, 0.015, 'tyre'), (r, 0.05, 'tyre')]
    p += [(r, 0.72 * h, 'tyre'), (0.93 * r, 0.97 * h, 'tyre'), (0.8 * r, h + 0.004, 'tyre'), (0.68 * r, h, rim),
          (0.63 * r, h - 0.025, rim), (0.54 * r, h - 0.06, rim), (0.34 * r, h - 0.06, rim),
          (0.3 * r, h - 0.03, 'graphite'), (0.2 * r, h - 0.015, 'graphite'), (0, h - 0.015, None)]
    m.lathe([(rr, side * a, c) for rr, a, c in p], (x, y, r), 'X', seg)
    for k in range(6):   # wheel nuts
        t = 2 * math.pi * (k + 0.5) / 6; m.box('graphite', (x + side * (h - 0.05), y + 0.42 * r * math.cos(t), r + 0.42 * r * math.sin(t)), (0.025, 0.035, 0.035))
def fender(m, c, yc, zc, rin, rout, x0, x1, a0=25, a1=155, n=10):   # curved mudguard over a wheel
    ang = [math.radians(a1 - (a1 - a0) * k / n) for k in range(n + 1)]
    m.prism(c, [(yc + rout * math.cos(t), zc + rout * math.sin(t)) for t in ang] + [(yc + rin * math.cos(t), zc + rin * math.sin(t)) for t in reversed(ang)], x0, x1)
def side_pane(m, c, X, s_, pts, t=0.012):   # flat plate on the side wall x = X (pts in (y, z)), facing outwards
    m.slab(c, [(X, y, z) for y, z in pts], t, (s_, 0, 0))
def side_window(m, X, s_, pts, frame=0.045): m.window([(X, y, z) for y, z in pts], (s_, 0, 0), frame)
def sloped(p, q, t0, t1, xa, xb):   # rectangle on the sloped face of a profile between profile points p and q
    lo, hi = lerp(p, q, t0), lerp(p, q, t1); return [(xa, *lo), (xb, *lo), (xb, *hi), (xa, *hi)]
def mirror(m, X, s_, y, z, reach, tall=0.5, c='graphite'):   # west-coast mirror on two arms
    for dz in (-tall * 0.35, tall * 0.35): m.bar(c if c != 'graphite' else 'chrome', (X, y + 0.05, z + dz), (X + s_ * reach, y, z + dz * 0.8), 0.03)
    m.rbox('graphite', (X + s_ * (reach + 0.03), y, z), (0.07, 0.2, tall), 0.03); m.slab('glass', [(X + s_ * (reach + 0.031), y + 0.07, z - tall * 0.4), (X + s_ * (reach + 0.031), y + 0.07, z + tall * 0.4),
           (X + s_ * (reach + 0.031), y - 0.0, z + tall * 0.4), (X + s_ * (reach + 0.031), y - 0.0, z - tall * 0.4)], 0.005, (0, -1, 0))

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
def reels():   # wooden cable drums: planked flanges with a steel rim and bolts, a hollow hub, cable wound in layers, chocks
    m = M()
    for (x, y, r, col) in [(-1.3, 0, 0.9, 'dark'), (0.6, -0.6, 0.75, 'orange'), (0.75, 1.25, 0.6, 'dark')]:
        for s_ in (-1, 1):
            cx = x + s_ * 0.42; n = 7
            for k in range(n):   # planks, cut to the round
                z0 = -r + 2 * r * k / n + 0.006; z1 = -r + 2 * r * (k + 1) / n - 0.006; pts = []
                for q in range(7): z = z0 + (z1 - z0) * q / 6; pts.append((math.sqrt(max(0, (r - .015) ** 2 - z * z)), z))
                ring = pts + [(-u, z) for u, z in reversed(pts)]; vs = [[m.bm.verts.new((cx + e * 0.028, y + u, r + z)) for u, z in ring] for e in (-1, 1)]; i = m.mi('wood')
                faces = [vs[0], vs[1][::-1]] + [[vs[0][q], vs[1][q], vs[1][(q + 1) % len(ring)], vs[0][(q + 1) % len(ring)]] for q in range(len(ring))]
                for fc in faces: m.bm.faces.new(fc).material_index = i
            m.lathe([(r - 0.02, -0.04, 'steel'), (r, -0.04, 'steel'), (r, 0.04, 'steel'), (r - 0.02, 0.04, None)], (cx, y, r), 'X', 40)
            for ang in (0.5, 2.6): m.box('wood', (cx + s_ * 0.045, y, r), (0.035, 0.12, 1.72 * r), rx=ang)
            m.cyl('steel', (cx + s_ * 0.07, y, r), 0.13, 0.02, 'X', 20); m.cyl('rubber', (cx + s_ * 0.075, y, r), 0.07, 0.03, 'X', 16)
            for q in range(8): a_ = 0.785 * q; m.cyl('steel', (cx + s_ * 0.04, y + math.cos(a_) * r * 0.5, r + math.sin(a_) * r * 0.5), 0.022, 0.03, 'X', 6)
        turns = 11; prof = []
        for q in range(turns):
            u = -0.385 + 0.77 * q / turns; w = 0.77 / turns
            for t in range(4): prof.append((r * 0.74 + w * 0.45 * math.sin(math.pi * t / 4), u + w * t / 4, col))
        m.lathe([(0.1, -0.385, col)] + prof + [(r * 0.74, 0.385, col), (0.1, 0.385, None)], (x, y, r), 'X', 28)
        for sy in (-1, 1): m.prism('wood', [(y + sy * 0.62 * r, 0.0), (y + sy * (0.62 * r + 0.3), 0.0), (y + sy * (0.62 * r + 0.3), 0.12), ], x - 0.1, x + 0.1)
    m.save('Cable reels', smooth=True)
reels()
m = M()   # two process tanks: domed tops with rail and hatch, caged ladder, pipework with valves, footings
for (x, y) in [(-1.6, 0), (1.6, 0)]:
    m.tcyl('corrugated', (x, y, 0.9 + 2.4), 1.4, 4.8, 40, 'steel')
    m.lathe([(1.4, 0, 'steel'), (1.44, 0.03, 'steel'), (1.44, 0.1, 'steel')] + [(1.4 * math.cos(q * math.pi / 16), 0.1 + 0.5 * math.sin(q * math.pi / 16), 'steel') for q in range(1, 8)] + [(0.02, 0.6, None)], (x, y, 5.68), 'Z', 40)
    m.lathe([(0.3, 0, 'chrome'), (0.3, 0.14, 'chrome'), (0.26, 0.18, 'chrome'), (0.02, 0.2, None)], (x, y, 6.25), 'Z', 24)
    m.lathe([(0.35, -0.3, 'steel'), (1.38, -0.02, 'steel'), (1.42, 0.02, None)], (x, y, 0.92), 'Z', 40)
    for q in range(14):
        a_ = 2 * math.pi * q / 14; m.cyl('yellow', (x + 1.33 * math.cos(a_), y + 1.33 * math.sin(a_), 6.2), 0.018, 0.85, 'Z', 8)
    for z in (6.25, 6.62): m.lathe([(1.315, -0.018, 'yellow'), (1.345, -0.018, 'yellow'), (1.345, 0.018, 'yellow'), (1.315, 0.018, 'yellow'), (1.315, -0.018, None)], (x, y, z), 'Z', 40)
    for a in range(4):
        px, py = x + 1.12 * math.cos(a * math.pi / 2 + 0.78), y + 1.12 * math.sin(a * math.pi / 2 + 0.78); m.cyl('steel', (px, py, 0.55), 0.08, 1.1, 'Z', 16); m.rbox('concrete', (px, py, 0.05), (0.42, 0.42, 0.1), 0.02)
    for sx in (-0.21, 0.21): m.box('yellow', (x + sx, y - 1.55, 3.65), (0.04, 0.05, 6.1))
    for q in range(20): m.cyl('yellow', (x, y - 1.55, 0.75 + q * 0.3), 0.014, 0.42, 'X', 8)
    for z in (1.6, 3.2, 4.8): m.box('steel', (x, y - 1.47, z), (0.46, 0.14, 0.05))
    m.cyl('steel', (x, y + 1.0, 0.45), 0.09, 0.5, 'Z', 16)
m.cyl('steel', (0, 0.0, 4.5), 0.08, 0.6, 'X', 16); m.cyl('steel', (0, -1.0, 0.45), 0.09, 4.2, 'X', 16)
for x in (-2.1, -0.4, 0.4, 2.1): m.cyl('graphite', (x, -1.0, 0.45), 0.15, 0.05, 'X', 20)
m.cyl('blue', (0, -1.0, 0.45), 0.16, 0.26, 'X', 20); m.cyl('blue', (0, -1.0, 0.72), 0.03, 0.3, 'Z', 10); m.lathe([(0.12, -0.012, 'red'), (0.15, -0.012, 'red'), (0.15, 0.012, 'red'), (0.12, 0.012, 'red'), (0.12, -0.012, None)], (0, -1.0, 0.87), 'Z', 24); m.box('red', (0, -1.0, 0.87), (0.27, 0.02, 0.015))
m.save('Storage tanks', smooth=True)

def forklift():   # counterbalance forklift, forks to -Y: drive wheels under the mast, steer wheels under the counterweight
    m = M(); Y = 'yellow'
    prof = [(-0.72, 0.30)] + arc(-0.33, 0.33, 0.37, 0.30) + arc(0.62, 0.27, 0.31, 0.30) + \
           [(1.00, 0.30), (1.03, 0.95), (0.96, 1.20), (0.52, 1.22), (0.40, 0.98), (-0.48, 0.98), (-0.56, 1.22), (-0.70, 1.22)]
    m.prism(Y, prof, -0.55, 0.55, 0.05)
    m.rbox('graphite', (0, 0.99, 0.62), (1.12, 0.12, 0.62), 0.05)                                    # counterweight face
    m.rbox('graphite', (0, 1.06, 0.4), (0.9, 0.06, 0.16), 0.02)
    for s_ in (-1, 1): m.rbox('lampred', (s_ * 0.42, 1.06, 0.85), (0.1, 0.03, 0.07), 0.01); m.rbox('orange', (s_ * 0.42, 1.06, 0.77), (0.1, 0.03, 0.04), 0.008)
    m.rbox('graphite', (0, -0.04, 0.99), (0.96, 0.86, 0.02), 0.005)                                  # floor mat
    m.rbox('graphite', (0, 0.6, 1.29), (0.5, 0.45, 0.12), 0.05); m.rbox('graphite', (0, 0.80, 1.57), (0.5, 0.1, 0.5), 0.05, rx=-0.2)   # seat
    for s_ in (-1, 1): m.rbox('graphite', (s_ * 0.27, 0.6, 1.42), (0.04, 0.35, 0.05), 0.015)
    m.rbox('graphite', (0, -0.6, 1.1), (0.7, 0.2, 0.25), 0.05)                                       # dash cowl
    m.bar('graphite', (0, -0.6, 1.15), (0, -0.4, 1.5), 0.06)
    m.lathe([(0.15, -0.015, 'graphite'), (0.18, -0.015, 'graphite'), (0.18, 0.015, 'graphite'), (0.15, 0.015, 'graphite'), (0.15, -0.015, None)], (0, -0.38, 1.52), 'Z', 20)
    m.cyl('graphite', (0, -0.38, 1.52), 0.04, 0.05, 'Z', 10)
    for k in range(3): m.bar('graphite', (0.16 + k * 0.07, -0.55, 1.2), (0.16 + k * 0.07, -0.5, 1.42), 0.02); m.rbox('red', (0.16 + k * 0.07, -0.5, 1.44), (0.035, 0.035, 0.05), 0.012)
    for s_ in (-1, 1):   # overhead guard: tubular posts and roof grid
        m.bar('graphite', (s_ * 0.5, -0.55, 1.15), (s_ * 0.5, -0.42, 2.15), 0.07); m.bar('graphite', (s_ * 0.5, 0.95, 1.18), (s_ * 0.5, 0.85, 2.15), 0.07)
        m.rbox('graphite', (s_ * 0.5, 0.215, 2.17), (0.07, 1.35, 0.08), 0.02)
        m.bar('graphite', (s_ * 0.5, 0.75, 1.75), (s_ * 0.5, 0.95, 1.3), 0.04)
    for y in (-0.42, 0.85): m.rbox('graphite', (0, y, 2.17), (1.07, 0.08, 0.08), 0.02)
    for k in range(6): m.box('graphite', (-0.375 + k * 0.15, 0.215, 2.18), (0.04, 1.27, 0.05))
    for s_ in (-1, 1):
        m.rbox('graphite', (s_ * 0.45, -0.47, 2.07), (0.13, 0.08, 0.1), 0.02); m.slab('lamp', [(s_ * 0.45 - 0.05, -0.512, 2.03), (s_ * 0.45 + 0.05, -0.512, 2.03), (s_ * 0.45 + 0.05, -0.512, 2.11), (s_ * 0.45 - 0.05, -0.512, 2.11)], 0.006, (0, -1, 0))
    m.tube('orange', (0.35, 0.85, 2.28), 0.05, 0.12, 'Z', 14, 0.02); m.cyl('graphite', (0.35, 0.85, 2.21), 0.06, 0.03, 'Z', 14)
    m.tube('chrome', (0, 1.05, 1.4), 0.16, 0.85, 'X', 20, 0.08); m.box('graphite', (0, 1.05, 1.25), (0.7, 0.1, 0.06))   # LPG bottle and cradle
    for x in (-0.25, 0.25): m.lathe([(0.165, -0.02, 'graphite'), (0.175, -0.02, 'graphite'), (0.175, 0.02, 'graphite'), (0.165, 0.02, None)], (x, 1.05, 1.4), 'X', 20)
    m.rbox('graphite', (0, 0.42, 1.08), (1.1, 0.2, 0.2), 0.04)                                       # hood hinge line
    for s_ in (-1, 1):   # mast: outer and inner channels, tilt cylinders, chains, fork shanks and blades
        m.rbox('graphite', (s_ * 0.36, -0.80, 1.3), (0.1, 0.13, 2.3), 0.015); m.rbox('chrome', (s_ * 0.27, -0.84, 1.52), (0.08, 0.1, 2.55), 0.015)
        m.tube('graphite', (s_ * 0.45, -0.62, 1.07), 0.05, 0.4, 'Y', 12); m.tube('chrome', (s_ * 0.45, -0.88, 1.07), 0.03, 0.2, 'Y', 10)
        m.box('graphite', (s_ * 0.12, -0.92, 1.6), (0.035, 0.025, 1.7)); m.cyl('chrome', (s_ * 0.12, -0.87, 2.62), 0.07, 0.04, 'X', 14)
        m.rbox('graphite', (s_ * 0.3, -0.985, 0.4), (0.12, 0.05, 0.7), 0.01); m.rbox('graphite', (s_ * 0.3, -1.385, 0.06), (0.12, 0.85, 0.045), 0.01)
        m.slab('graphite', [(s_ * 0.3 - 0.06, -1.81, 0.04), (s_ * 0.3 + 0.06, -1.81, 0.04), (s_ * 0.3 + 0.06, -1.81, 0.08), (s_ * 0.3 - 0.06, -1.81, 0.08)], 0.004, (0, -1, 0))
    for z in (0.35, 1.45, 2.4): m.rbox('graphite', (0, -0.80, z), (0.82, 0.1, 0.08), 0.015)
    m.rbox('graphite', (0, -0.84, 2.76), (0.62, 0.08, 0.08), 0.015); m.tube('chrome', (0, -0.74, 1.25), 0.045, 2.0, 'Z', 12, 0.01); m.tube('graphite', (0, -0.74, 0.6), 0.06, 0.6, 'Z', 12, 0.01)
    for z in (0.3, 0.7): m.rbox('graphite', (0, -0.93, z), (1.0, 0.06, 0.1), 0.015)   # carriage and load backrest
    for k in range(6): m.box('graphite', (-0.45 + k * 0.18, -0.94, 1.0), (0.035, 0.03, 0.6))
    m.rbox('graphite', (0, -0.94, 1.3), (1.0, 0.04, 0.05), 0.01)
    for s_ in (-1, 1): wheel(m, s_ * 0.42, -0.33, 0.33, 0.24, s_, rim='red'); wheel(m, s_ * 0.42, 0.62, 0.27, 0.2, s_, rim='red', seg=20)
    m.save('Forklift', smooth=True)
forklift()

def skip():   # open builders' skip, sloped ends, heaped with rubble
    m = M(); r = random.Random(8)
    m.prism('green', [(-1.25, 0.12), (1.25, 0.12), (1.95, 1.2), (-1.95, 1.2)], -0.95, 0.95, 0.03)
    for sx in (-1, 1):
        m.rbox('green', (sx * 0.97, 0, 1.36), (0.07, 4.0, 0.34), 0.015); m.rbox('green', (sx * 1.0, 0, 1.53), (0.14, 4.1, 0.08), 0.02)
        for y in (-1.0, -0.35, 0.35, 1.0): m.rbox('green', (sx * 0.985, y, 0.68), (0.07, 0.1, 1.06), 0.015)
        for y in (-0.75, 0.75): m.cyl('chrome', (sx * 1.06, y, 0.95), 0.055, 0.2, 'X', 14); m.cyl('chrome', (sx * 1.15, y, 0.95), 0.09, 0.03, 'X', 14)
        m.rbox('dark', (sx * 0.7, 0, 0.06), (0.16, 2.5, 0.12), 0.02)
        for k in range(6): m.box('white' if k % 2 else 'red', (sx * 1.075, -1.9 + 0.12 * k, 1.53), (0.012, 0.11, 0.07))
    for sy in (-1, 1): m.rbox('green', (0, sy * 1.97, 1.36), (2.0, 0.07, 0.34), 0.015); m.rbox('green', (0, sy * 2.0, 1.53), (2.1, 0.14, 0.08), 0.02)
    m.box('concrete', (0, 0, 1.22), (1.88, 3.9, 0.1))
    for k in range(150):
        x, y = r.uniform(-0.78, 0.78), r.uniform(-1.75, 1.75); h = 0.5 * (1 - (x / 0.95) ** 2) * (1 - (y / 2) ** 2); q = r.uniform(0.12, 0.34)
        m.box(r.choice(('concrete', 'concrete', 'steel', 'orange_brick', 'orange_brick', 'white')), (x, y, 1.2 + h * r.uniform(0.6, 1)), (q, q * r.uniform(0.5, 1), q * r.uniform(0.35, 0.7)), r.random() * 3.1, r.uniform(-0.5, 0.5))
    for k in range(9): a = r.random() * 6.28; x, y = r.uniform(-0.4, 0.4), r.uniform(-1.2, 1.2); L = r.uniform(0.4, 0.6); m.bar('wood', (x - L * math.cos(a) * 0.6, y - L * math.sin(a), 1.5), (x + L * math.cos(a) * 0.6, y + L * math.sin(a), 1.68 + r.random() * 0.25), 0.12, 0.035)
    m.save('Skip bin', smooth=True)
PAL['orange_brick'] = (0.5, 0.25, 0.17)
skip()
def box_truck():   # cab-over medium-duty box truck, front -Y; steer axle y -2.6, dual rear axle y 2.2; box y -1.7..3.5
    m = M()
    for sx in (-0.45, 0.45): m.box('graphite', (sx, 0.2, 0.8), (0.12, 6.6, 0.24))
    m.tbox(lambda f: ('tex', 'plainwhite') if f[0] == 'x' else (('tex', 'shutter') if f == 'y+' else 'white'), (0, 0.9, 2.2), (2.45, 5.2, 2.3))
    for k in range(9): m.box('graphite', (0, -1.5 + k * 0.6, 0.98), (2.3, 0.08, 0.14))
    for sx in (-1, 1):
        for y in (-1.7, 3.5): m.rbox('chrome', (sx * 1.215, y, 2.2), (0.08, 0.08, 2.32), 0.02)
        m.rbox('chrome', (sx * 1.23, 0.9, 3.32), (0.05, 5.24, 0.08), 0.015); m.rbox('graphite', (sx * 1.23, 0.9, 1.12), (0.06, 5.24, 0.2), 0.015)
        for k in range(1, 6): m.box('chrome', (sx * 1.228, -1.7 + k * 5.2 / 6, 2.2), (0.012, 0.04, 2.1))       # side posts
        for z in (0.55, 0.85): m.rbox('chrome', (sx * 1.17, 0.25, z), (0.04, 2.8, 0.07), 0.015)       # side guard
        for y in (-1.0, 1.5): m.box('graphite', (sx * 1.05, y, 0.75), (0.22, 0.04, 0.3))
        m.rbox('orange', (sx * 1.1, -1.75, 3.3), (0.08, 0.03, 0.05), 0.01); m.rbox('lampred', (sx * 1.1, 3.55, 3.3), (0.08, 0.03, 0.05), 0.01)
        for y in (0.0, 1.9): m.rbox('orange', (sx * 1.24, y, 1.15), (0.02, 0.1, 0.05), 0.008)
        m.rbox('lampred', (sx * 1.05, 3.55, 1.45), (0.14, 0.03, 0.24), 0.015); m.rbox('orange', (sx * 1.05, 3.55, 1.25), (0.14, 0.03, 0.08), 0.01)
        m.box('graphite', (sx * 0.6, 3.5, 0.75), (0.08, 0.08, 0.5))
        m.box('graphite', (sx * 0.93, 2.85, 0.55), (0.6, 0.02, 0.55)); m.box('chrome', (sx * 0.8, 2.84, 0.85), (0.6, 0.04, 0.04))   # mudflap
    m.box('chrome', (0, 3.53, 3.27), (2.5, 0.08, 0.16)); m.box('chrome', (0, 3.53, 1.1), (2.5, 0.1, 0.15)); m.rbox('chrome', (0, 3.56, 1.35), (0.5, 0.04, 0.05), 0.01)
    m.rbox('chrome', (0, 3.55, 0.5), (2.2, 0.1, 0.12), 0.02)                                     # underride bar
    m.rbox('graphite', (0, 3.6, 0.82), (0.6, 0.25, 0.05), 0.01)                                    # rear step
    m.tube('chrome', (-0.85, -0.5, 0.62), 0.26, 0.9, 'Y', 24, 0.08)
    for yy in (-0.8, -0.2): m.lathe([(0.262, -0.025, 'graphite'), (0.272, -0.025, 'graphite'), (0.272, 0.025, 'graphite'), (0.262, 0.025, None)], (-0.85, yy, 0.62), 'Y', 24)
    m.rbox('graphite', (0.85, -0.5, 0.65), (0.45, 0.7, 0.45), 0.03)
    cab = [(-3.46, 0.62)] + arc(-2.6, 0.48, 0.56, 0.62) + [(-1.78, 0.62), (-1.78, 2.75), (-3.12, 2.75), (-3.30, 2.60), (-3.42, 1.50)]
    m.prism('white', cab, -1.15, 1.15, 0.1)
    m.prism('white', [(-1.8, 2.75), (-1.75, 2.75), (-1.75, 3.25), (-2.2, 3.25), (-2.9, 2.75)], -1.1, 1.1, 0.06)   # roof air deflector
    ws = ((-3.42, 1.50), (-3.30, 2.60))
    m.window(sloped(*ws, 0.08, 0.9, -1.0, 1.0), (0, -1, 0.1), 0.05)
    lo = ((-3.46, 0.62), (-3.42, 1.50))
    m.slab('graphite', sloped(*lo, 0.25, 0.6, -0.6, 0.6), 0.02, (0, -1, 0))                              # grille
    for k in range(4): m.slab('chrome', sloped(*lo, 0.29 + k * 0.08, 0.31 + k * 0.08, -0.58, 0.58), 0.03, (0, -1, 0))
    m.slab('chrome', sloped(*lo, 0.63, 0.67, -0.6, 0.6), 0.02, (0, -1, 0))
    for s_ in (-1, 1):
        m.slab('graphite', sloped(*lo, 0.23, 0.47, s_ * 0.7, s_ * 1.02), 0.012, (0, -1, 0))
        m.slab('lamp', sloped(*lo, 0.25, 0.45, s_ * 0.72, s_ * 1.0), 0.022, (0, -1, 0))
        m.slab('orange', sloped(*lo, 0.49, 0.55, s_ * 0.72, s_ * 1.0), 0.02, (0, -1, 0))
        X = s_ * 1.15
        side_window(m, X, s_, [(-3.30, 1.62), (-2.40, 1.62), (-2.40, 2.48), (-3.20, 2.48)])
        side_pane(m, 'graphite', X, s_, [(-2.27, 0.75), (-2.245, 0.75), (-2.245, 2.62), (-2.27, 2.62)], 0.006)   # door seams
        side_pane(m, 'graphite', X, s_, [(-3.36, 2.6), (-2.245, 2.6), (-2.245, 2.625), (-3.3, 2.625)], 0.006)
        m.rbox('chrome', (X + s_ * 0.02, -2.4, 1.5), (0.03, 0.16, 0.04), 0.01)
        m.bar('chrome', (X + s_ * 0.03, -2.2, 0.9), (X + s_ * 0.03, -2.2, 2.1), 0.03)                     # grab handle
        for z in (0.42, 0.72): m.rbox('graphite', (s_ * 1.0, -1.92, z), (0.3, 0.22, 0.05), 0.01)
        mirror(m, s_ * 1.12, s_, -3.2, 2.02, 0.28, 0.45)
        m.rbox('orange', (s_ * 1.155, -2.95, 1.2), (0.02, 0.12, 0.06), 0.008)
        wheel(m, s_ * 1.0, -2.6, 0.48, 0.3, s_); wheel(m, s_ * 0.92, 2.2, 0.48, 0.58, s_, dual=True)
    m.rbox('graphite', (0, -3.48, 0.52), (2.32, 0.2, 0.32), 0.06)
    for y in (-2.6, 2.2): m.cyl('graphite', (0, y, 0.48), 0.07, 1.6, 'X', 10)
    m.save('Box truck', smooth=True)
box_truck()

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

def semi_tractor():   # conventional long-nose tractor with sleeper, front -Y; steer axle y -2.3, drive tandem y 2.0 / 3.35
    m = M(); B = 'cabblue'
    for sx in (-0.43, 0.43): m.box('graphite', (sx, 0.3, 0.88), (0.12, 7.0, 0.26))
    for y in (-2.9, -1.0, 1.3, 2.6, 3.7): m.box('graphite', (0, y, 0.88), (0.86, 0.12, 0.18))
    m.rbox('chrome', (0, -3.33, 0.66), (2.44, 0.26, 0.36), 0.1, 3)                                               # bumper
    for s_ in (-1, 1): m.rbox('graphite', (s_ * 0.75, -3.465, 0.62), (0.3, 0.02, 0.1), 0.01); m.tube('chrome', (s_ * 0.35, -3.5, 0.95), 0.06, 0.35, 'Z', 12, 0.03)   # tow hooks / horns
    m.prism(B, [(-3.24, 0.80), (-1.65, 0.80), (-1.65, 2.02), (-2.5, 1.98), (-3.18, 1.88), (-3.24, 1.75)], -0.80, 0.80, 0.08)   # hood
    m.rbox('chrome', (0, -3.25, 1.31), (1.30, 0.09, 1.0), 0.04); m.box('graphite', (0, -3.30, 1.31), (1.10, 0.02, 0.86))   # grille
    for k in range(9): m.box('chrome', (0, -3.315, 0.93 + k * 0.095), (1.10, 0.02, 0.025))
    m.tube('chrome', (0, -3.24, 1.93), 0.04, 0.12, 'Z', 10, 0.02)                                                # hood emblem
    for s_ in (-1, 1): m.bar('chrome', (s_ * 0.3, -3.05, 1.89), (s_ * 0.3, -2.0, 2.02), 0.02)                    # hood trim strips
    cab = [(-1.70, 0.95), (0.95, 0.95), (0.95, 3.62), (-0.35, 3.62), (-1.05, 3.22), (-1.42, 3.18), (-1.70, 2.10)]
    m.prism(B, cab, -1.2, 1.2, 0.09)                                                                             # cab, sleeper and roof fairing
    ws = ((-1.70, 2.10), (-1.42, 3.18))
    for xa, xb in ((-1.06, -0.04), (0.04, 1.06)): m.window(sloped(*ws, 0.08, 0.93, xa, xb), (0, -1, 0.3), 0.04)   # split windscreen
    m.rbox(B, (0, -1.52, 3.2), (2.3, 0.38, 0.06), 0.025)                                                           # sun visor and marker lamps
    for k in range(5): m.rbox('orange', (-0.6 + k * 0.3, -1.70, 3.24), (0.1, 0.04, 0.05), 0.012)
    m.box('chrome', (0, 1.55, 1.03), (1.2, 0.9, 0.04))                                                           # deck plate
    m.box('graphite', (0, 2.65, 1.1), (1.1, 0.7, 0.16)); m.tube('graphite', (0, 2.65, 1.22), 0.62, 0.08, 'Z', 32, 0.02)   # fifth wheel
    m.box('chrome', (0, 3.05, 1.265), (0.22, 0.7, 0.015))
    for s_ in (-1, 1): m.bar('graphite', (s_ * 0.3, 0.95, 2.6), (s_ * 0.15, 1.9, 1.1), 0.03)                   # air and electric lines
    m.rbox('graphite', (0, 0.98, 2.6), (0.5, 0.06, 0.3), 0.02)
    for y in (-2.3, 2.0, 3.35): m.cyl('graphite', (0, y, 0.52), 0.07, 1.7, 'X', 10)
    for s_ in (-1, 1):
        x0, x1 = sorted((s_ * 0.80, s_ * 1.22))
        m.prism(B, [(-3.22, 0.75)] + arc(-2.3, 0.52, 0.66, 0.75, 12) + [(-1.62, 0.75), (-1.62, 1.86), (-3.10, 1.70), (-3.24, 1.48)], x0, x1, 0.07, 2)   # fender
        m.rbox('graphite', (s_ * 1.0, -3.24, 1.2), (0.36, 0.04, 0.22), 0.03)
        m.slab('lamp', [(s_ * 0.86, -3.262, 1.13), (s_ * 1.14, -3.262, 1.13), (s_ * 1.14, -3.262, 1.27), (s_ * 0.86, -3.262, 1.27)], 0.012, (0, -1, 0))
        m.rbox('orange', (s_ * 1.0, -3.24, 1.03), (0.22, 0.05, 0.06), 0.015); m.rbox('orange', (s_ * 1.215, -2.95, 1.35), (0.02, 0.12, 0.05), 0.008)
        X = s_ * 1.2
        side_window(m, X, s_, [(-1.58, 2.25), (-0.62, 2.25), (-0.62, 3.0), (-1.38, 3.06)])
        side_window(m, X, s_, [(0.15, 2.65), (0.6, 2.65), (0.6, 2.9), (0.15, 2.9)], 0.03)                   # bunk window
        side_pane(m, 'graphite', X, s_, [(-0.55, 1.05), (-0.525, 1.05), (-0.525, 3.08), (-0.55, 3.08)], 0.006)  # door seams
        side_pane(m, 'graphite', X, s_, [(-1.64, 1.05), (-1.615, 1.05), (-1.615, 2.12), (-1.64, 2.12)], 0.006)
        side_pane(m, 'graphite', X, s_, [(0.2, 1.1), (0.75, 1.1), (0.75, 1.9), (0.2, 1.9)], 0.008)            # side locker door
        m.rbox('chrome', (X + s_ * 0.02, -0.72, 2.0), (0.03, 0.18, 0.04), 0.01)
        m.bar('chrome', (X + s_ * 0.03, -1.55, 1.2), (X + s_ * 0.03, -1.55, 2.4), 0.035)                      # grab handle
        for z in (0.6, 0.95): m.rbox('graphite', (s_ * 1.02, -1.2, z), (0.36, 0.42, 0.05), 0.01)              # steps
        m.rbox(B, (s_ * 1.17, -1.2, 0.78), (0.05, 0.46, 0.45), 0.02)
        m.tube('chrome', (s_ * 0.88, 0.15, 0.72), 0.32, 1.2, 'Y', 20, 0.1)                                  # fuel tank, straps, cap
        for yy in (-0.3, 0.6): m.lathe([(0.322, -0.03, 'graphite'), (0.335, -0.03, 'graphite'), (0.335, 0.03, 'graphite'), (0.322, 0.03, None)], (s_ * 0.88, yy, 0.72), 'Y', 20)
        m.tube('graphite', (s_ * 0.88, 0.5, 1.05), 0.06, 0.05, 'Z', 12, 0.015)
        mirror(m, s_ * 1.18, s_, -1.6, 2.5, 0.24, 0.55, 'chrome')
        m.bar('chrome', (s_ * 1.12, -2.9, 1.8), (s_ * 1.3, -2.95, 2.03), 0.02); m.rbox('graphite', (s_ * 1.3, -2.95, 2.1), (0.05, 0.14, 0.14), 0.02)
        side_pane(m, B, X, s_, [(0.95, 1.25), (1.2, 1.25), (1.2, 3.5), (0.95, 3.5)], 0.04)                    # cab extender
        m.tube('chrome', (s_ * 1.0, 1.12, 2.6), 0.085, 3.3, 'Z', 16, 0.01); m.tube('chrome', (s_ * 1.0, 1.12, 3.0), 0.11, 0.9, 'Z', 16, 0.02)   # stacks
        for z in (1.6, 3.8): m.bar('chrome', (s_ * 0.95, 0.95, z), (s_ * 1.0, 1.06, z), 0.03)
        m.tube('graphite', (s_ * 0.72, -1.2, 1.55), 0.17, 0.7, 'Z', 16, 0.04)                                # air cleaner behind the fender
        for yc in (2.0, 3.35): fender(m, 'graphite', yc, 0.52, 0.6, 0.64, *sorted((s_ * 0.62, s_ * 1.25)), n=10)
        m.box('graphite', (s_ * 0.93, 3.96, 0.62), (0.62, 0.025, 0.6)); m.rbox('chrome', (s_ * 0.85, 3.92, 0.95), (0.7, 0.04, 0.04), 0.01)
        m.rbox('lampred', (s_ * 0.43, 3.81, 0.8), (0.12, 0.03, 0.1), 0.01)
        wheel(m, s_ * 1.02, -2.3, 0.52, 0.32, s_)
        for y in (2.0, 3.35): wheel(m, s_ * 0.93, y, 0.52, 0.6, s_, dual=True)
    m.save('Semi tractor', smooth=True)
semi_tractor()

def trailer(name, Lb, axles, legs, reefer=False):
    # semi-trailer parked on its landing legs, body Lb long (y -Lb/2..Lb/2, z 1.25..4.05), rear doors +Y
    m = M(); h = Lb / 2; z0, z1 = 1.25, 4.05; zc = (z0 + z1) / 2
    m.tbox(lambda f: ('tex', 'plainwhite') if f[0] == 'x' else 'white', (0, 0, zc), (2.6, Lb, 2.8))
    for s_ in (-1, 1):
        m.rbox('chrome', (s_ * 1.3, 0, z1 - 0.05), (0.06, Lb + 0.02, 0.1), 0.015); m.rbox('chrome', (s_ * 1.3, 0, z0 + 0.11), (0.06, Lb + 0.02, 0.22), 0.015)
        m.rbox('chrome', (s_ * 1.27, -h, zc), (0.08, 0.08, 2.8), 0.02)
        n = int(Lb / (2.4 if reefer else 1.2))   # side posts (a plate trailer), or the panel seams of a reefer
        for k in range(1, n): m.box('chrome' if not reefer else 'graphite', (s_ * 1.302, -h + k * Lb / n, zc), (0.008, 0.05 if not reefer else 0.012, 2.6))
        for y in (-h + 0.3, -h / 2, 0, h / 2, h - 0.3): m.rbox('orange', (s_ * 1.335, y, z0 + 0.11), (0.02, 0.1, 0.06), 0.008)
        for k in range(int(Lb / 2)): m.box('graphite', (s_ * 1.2, -h + 1 + k * 2, z0 - 0.08), (0.08, 0.1, 0.16))   # floor cross-member ends
    for z in (z1 - 0.05,): m.rbox('chrome', (0, -h, z), (2.6, 0.06, 0.1), 0.015)
    # rear frame, doors, lock rods, hinges, lights, bumper
    for s_ in (-1, 1): m.rbox('chrome', (s_ * 1.23, h + 0.03, zc), (0.14, 0.12, 2.8), 0.02)
    m.rbox('chrome', (0, h + 0.03, z1 - 0.11), (2.6, 0.12, 0.22), 0.02); m.rbox('graphite', (0, h + 0.03, z0 + 0.1), (2.6, 0.14, 0.2), 0.02)
    for s_ in (-1, 1):
        m.rbox('white', (s_ * 0.565, h + 0.02, zc + 0.02), (1.08, 0.03, 2.4), 0.01)
        for xb in (0.28, 0.85):
            x = s_ * xb; m.cyl('chrome', (x, h + 0.06, zc + 0.02), 0.022, 2.45, 'Z', 8)
            for z in (z0 + 0.22, z1 - 0.2): m.rbox('graphite', (x, h + 0.06, z), (0.07, 0.05, 0.07), 0.01)
            for z in (z0 + 0.6, z1 - 0.6): m.box('graphite', (x, h + 0.045, z), (0.08, 0.03, 0.04))
            m.bar('chrome', (x, h + 0.08, z0 + 0.95), (x + s_ * 0.1, h + 0.08, z0 + 1.2), 0.03)
        for z in (z0 + 0.4, z0 + 1.1, z0 + 1.8, z1 - 0.35): m.rbox('graphite', (s_ * 1.08, h + 0.05, z), (0.18, 0.04, 0.06), 0.01)
        m.rbox('graphite', (s_ * 0.95, h + 0.1, z0 + 0.1), (0.3, 0.02, 0.12), 0.01)
        for dx, c in ((-0.09, 'lampred'), (0, 'orange'), (0.09, 'lampred')): m.tube(c, (s_ * 0.95 + dx, h + 0.11, z0 + 0.1), 0.04, 0.02, 'Y', 12)
        m.box('graphite', (s_ * 0.7, h - 0.1, 0.9), (0.1, 0.1, 0.65))
    for x in (-0.2, 0, 0.2): m.rbox('lampred', (x, h + 0.1, z1 - 0.11), (0.06, 0.02, 0.04), 0.008)
    m.box('graphite', (0, h + 0.015, zc + 0.02), (0.03, 0.01, 2.4))
    m.rbox('chrome', (0, h - 0.05, 0.55), (2.3, 0.12, 0.14), 0.03)
    # running gear: frame rails, axles with suspension and dual wheels, mudflaps
    for sx in (-0.5, 0.5): m.box('graphite', (sx, 0, z0 - 0.09), (0.14, Lb - 0.6, 0.18))
    for y in axles:
        m.cyl('graphite', (0, y, 0.52), 0.07, 1.7, 'X', 10)
        for s_ in (-1, 1):
            m.box('graphite', (s_ * 0.5, y - 0.42, 1.0), (0.12, 0.25, 0.3)); m.bar('graphite', (s_ * 0.5, y - 0.42, 0.9), (s_ * 0.5, y, 0.55), 0.09)
            m.tube('graphite', (s_ * 0.5, y + 0.3, 0.9), 0.13, 0.3, 'Z', 16, 0.05)
            wheel(m, s_ * 0.95, y, 0.52, 0.6, s_, dual=True)
    for s_ in (-1, 1): m.box('graphite', (s_ * 0.95, axles[-1] + 0.65, 0.6), (0.62, 0.02, 0.55)); m.rbox('chrome', (s_ * 0.8, axles[-1] + 0.64, 0.9), (0.7, 0.04, 0.04), 0.01)
    # landing gear
    for s_ in (-1, 1):
        x = s_ * 0.9; m.rbox('graphite', (x, legs, z0 - 0.42), (0.13, 0.13, 0.84), 0.015); m.box('chrome', (x, legs, 0.27), (0.09, 0.09, 0.4))
        m.rbox('graphite', (x, legs, 0.04), (0.3, 0.3, 0.08), 0.02); m.box('graphite', (x, legs + 0.12, z0 - 0.25), (0.04, 0.35, 0.5))
    m.bar('graphite', (-0.9, legs, 0.75), (0.9, legs, 0.75), 0.06); m.bar('graphite', (-0.9, legs, 0.75), (0, legs + 0.9, z0 - 0.05), 0.05)
    m.bar('graphite', (0.9, legs, 0.75), (0, legs + 0.9, z0 - 0.05), 0.05)
    m.rbox('graphite', (1.02, legs, 1.0), (0.12, 0.16, 0.16), 0.02); m.bar('chrome', (1.08, legs, 1.0), (1.22, legs, 0.85), 0.03); m.bar('chrome', (1.22, legs, 0.85), (1.22, legs + 0.2, 0.85), 0.03)
    # front: kingpin plate, glad hands, and for the reefer the refrigeration unit, its fuel tank and side skirts
    m.box('graphite', (0, -h + 0.8, z0 - 0.02), (2.4, 1.3, 0.04)); m.cyl('chrome', (0, -h + 0.9, z0 - 0.1), 0.05, 0.15, 'Z', 10)
    m.box('lampred', (-0.2, -h - 0.02, z0 + 0.3), (0.08, 0.05, 0.08)); m.box('cabblue', (0.2, -h - 0.02, z0 + 0.3), (0.08, 0.05, 0.08))
    m.box('graphite', (0, -h - 0.02, z0 + 0.3), (0.12, 0.05, 0.12))
    if reefer:
        m.rbox('white', (0, -h - 0.25, 2.65), (2.1, 0.55, 1.95), 0.1, 3)
        m.tbox(lambda f: ('tex', 'whitepanel') if f == 'y-' else 'white', (0, -h - 0.535, 3.15), (1.7, 0.04, 0.8))
        m.rbox('graphite', (0, -h - 0.53, 2.15), (1.7, 0.03, 0.75), 0.01)
        for k in range(6): m.box('chrome', (0, -h - 0.55, 1.85 + k * 0.12), (1.7, 0.02, 0.03))
        for s_ in (-1, 1): m.lathe([(0, 0, 'graphite'), (0.28, 0, 'graphite'), (0.3, 0.02, 'chrome'), (0.3, 0.04, 'chrome'), (0, 0.04, None)], (s_ * 0.45, -h - 0.54, 3.15), 'Y', 24)   # condenser fan rings (behind the panel)
        m.rbox('chrome', (0.6, -h + 2.2, 0.95), (0.6, 0.9, 0.45), 0.06)
        y0, y1 = legs + 0.4, axles[0] - 0.75
        for s_ in (-1, 1): m.rbox('graphite', (s_ * 1.25, (y0 + y1) / 2, z0 - 0.33), (0.03, y1 - y0, 0.65), 0.01)
    m.save(name, smooth=True)
trailer('Box trailer', 8.5, [2.9], -2.2)

m = M()   # gatehouse: panelled booth with framed windows, door, counter and roof plant; lifting barrier with its cabinet along +X
m.rbox('concrete', (0, 0, 0.09), (3.0, 2.6, 0.18), 0.03); m.rbox('white', (0, 0, 0.72), (2.2, 1.8, 1.08), 0.03); m.box('graphite', (0, 0, 0.26), (2.22, 1.82, 0.14))
for k in range(1, 6): m.box('grey', (-1.1 + 2.2 * k / 6, -0.905, 0.8), (0.015, 0.02, 0.84))
for k in range(1, 5): m.box('grey', (-1.105, -0.9 + 1.8 * k / 5, 0.8), (0.02, 0.015, 0.84))
m.box('glass', (0, 0, 1.83), (2.1, 1.7, 1.14)); m.rbox('white', (0, 0, 2.5), (2.22, 1.82, 0.24), 0.02); m.box('white', (0.02, 0, 1.28), (2.26, 1.86, 0.05))
for x in (-1.06, -0.35, 0.35, 1.06):
    for y in (-0.86, 0.86): m.rbox('white', (x, y, 1.83), (0.1, 0.1, 1.16), 0.012)
for y in (-0.3, 0.3):
    for x in (-1.06, 1.06): m.rbox('white', (x, y, 1.83), (0.08, 0.08, 1.16), 0.012)
m.box('white', (0, -0.875, 1.72), (2.1, 0.04, 0.04)); m.rbox('steel', (0.7, -1.02, 1.3), (0.66, 0.26, 0.04), 0.01)   # service hatch
m.rbox('grey', (-0.35, 0.92, 1.2), (0.82, 0.05, 2.02), 0.015); m.box('glass', (-0.35, 0.95, 1.7), (0.58, 0.02, 0.8)); m.cyl('chrome', (-0.05, 0.98, 1.15), 0.02, 0.2, 'Z', 10); m.rbox('concrete', (-0.35, 1.42, 0.07), (1.0, 0.4, 0.14), 0.02)
m.rbox('white', (0, 0, 2.72), (3.1, 2.7, 0.2), 0.04); m.box('grey', (0, 0, 2.825), (2.9, 2.5, 0.02)); m.rbox('graphite', (0, -1.35, 2.72), (3.06, 0.03, 0.12), 0.01)
m.rbox('chrome', (-0.5, 0.35, 3.02), (0.85, 0.6, 0.38), 0.04); m.lathe([(0, 0, 'graphite'), (0.19, 0, 'graphite'), (0.21, 0.015, 'grey'), (0.21, 0.03, None)], (-0.5, 0.35, 3.21), 'Z', 24)
for k in range(5): m.box('graphite', (-0.5, 0.04, 2.9 + k * 0.06), (0.7, 0.02, 0.025))
m.cyl('steel', (1.0, 0.8, 3.3), 0.018, 0.95, 'Z', 10); m.rbox('white', (1.0, 0.62, 3.6), (0.1, 0.32, 0.1), 0.02); m.cyl('glass', (1.0, 0.45, 3.6), 0.04, 0.03, 'Y', 14)
for x in (-0.9, 0.9): m.rbox('white', (x, -1.05, 2.6), (0.4, 0.14, 0.04), 0.01)
m.rbox('concrete', (1.75, -1.0, 0.06), (0.6, 0.6, 0.12), 0.02); m.rbox('yellow', (1.75, -1.0, 0.64), (0.36, 0.42, 1.08), 0.04); m.box('graphite', (1.75, -1.215, 0.55), (0.24, 0.015, 0.55)); m.rbox('graphite', (1.75, -1.0, 1.2), (0.3, 0.36, 0.06), 0.02); m.cyl('orange', (1.75, -1.0, 1.29), 0.06, 0.12, 'Z', 16)
m.cyl('graphite', (1.75, -1.24, 1.02), 0.1, 0.08, 'Y', 20); m.rbox('graphite', (1.5, -1.3, 1.02), (0.5, 0.06, 0.16), 0.02)
for k in range(9): m.rbox('red' if k % 2 == 0 else 'white', (1.85 + 0.5 * k + 0.25, -1.3, 1.02), (0.5, 0.05, 0.11), 0.012)
m.cyl('yellow', (6.25, -1.3, 0.46), 0.05, 0.92, 'Z', 16); m.box('steel', (6.25, -1.3, 0.93), (0.06, 0.16, 0.05)); m.rbox('concrete', (6.25, -1.3, 0.04), (0.35, 0.35, 0.08), 0.01)
for x, y in ((-1.7, -1.45), (1.35, -1.45)): m.cyl('yellow', (x, y, 0.5), 0.075, 1.0, 'Z', 18); m.cyl('graphite', (x, y, 0.8), 0.078, 0.1, 'Z', 18)
bmesh.ops.translate(m.bm, vec=Vector((-1.9, 0, 0)), verts=m.bm.verts)   # pivot at the centre of booth + barrier
m.save('Gatehouse', smooth=True)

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
trailer('Reefer trailer', 12.0, [4.2, 5.4], -3.4, reefer=True)

def van(m, xc, c):   # high-roof panel van (Sprinter class), nose to -Y; wheels y -2.0 and 1.6
    prof = [(-2.80, 0.42)] + arc(-2.0, 0.36, 0.44, 0.42, 14) + arc(1.6, 0.36, 0.44, 0.42, 14) + \
           [(2.64, 0.42), (2.64, 2.46), (2.55, 2.58), (-1.15, 2.58), (-1.40, 2.42), (-1.98, 1.30), (-2.62, 1.10), (-2.84, 0.92)]
    m.prism(c, prof, xc - 1.0, xc + 1.0, 0.1, 3)
    m.window(sloped((-1.98, 1.30), (-1.40, 2.42), 0.06, 0.9, xc - 0.9, xc + 0.9), (0, -1, 0.5), 0.05)
    fr = ((-2.80, 0.42), (-2.84, 0.92))
    m.slab('graphite', sloped(*fr, 0.5, 0.95, xc - 0.52, xc + 0.52), 0.02, (0, -1, 0))                       # grille
    for k in range(3): m.slab('chrome', sloped(*fr, 0.58 + k * 0.12, 0.61 + k * 0.12, xc - 0.5, xc + 0.5), 0.03, (0, -1, 0))
    m.tube('chrome', (xc, -2.855, 0.8), 0.06, 0.02, 'Y', 16)                                                      # badge
    for s_ in (-1, 1):
        hd = ((-2.84, 0.92), (-2.62, 1.10))
        m.slab('graphite', sloped(*hd, 0.1, 1.0, xc + s_ * 0.55, xc + s_ * 0.95), 0.012, (0, -1, 1.2))
        m.slab('lamp', sloped(*hd, 0.2, 0.9, xc + s_ * 0.6, xc + s_ * 0.9), 0.022, (0, -1, 1.2))
        m.rbox('orange', (xc + s_ * 0.995, -2.5, 1.02), (0.02, 0.1, 0.05), 0.008)
        X = xc + s_ * 1.0
        side_window(m, X, s_, [(-1.84, 1.42), (-1.05, 1.42), (-1.05, 2.2), (-1.42, 2.2)], 0.04)
        side_pane(m, 'graphite', X, s_, [(-1.0, 0.6), (-0.975, 0.6), (-0.975, 2.3), (-1.0, 2.3)], 0.006)
        m.rbox('chrome', (X + s_ * 0.015, -1.15, 1.5), (0.02, 0.14, 0.035), 0.008)
        m.window([(xc + s_ * 0.1, 2.64, 1.6), (xc + s_ * 0.8, 2.64, 1.6), (xc + s_ * 0.8, 2.64, 2.25), (xc + s_ * 0.1, 2.64, 2.25)], (0, 1, 0), 0.04)
        m.rbox('graphite', (xc + s_ * 0.93, 2.645, 1.05), (0.13, 0.03, 0.55), 0.012)
        m.slab('lampred', [(xc + s_ * 0.88, 2.66, 1.1), (xc + s_ * 0.98, 2.66, 1.1), (xc + s_ * 0.98, 2.66, 1.3), (xc + s_ * 0.88, 2.66, 1.3)], 0.01, (0, 1, 0))
        m.slab('orange', [(xc + s_ * 0.88, 2.66, 0.95), (xc + s_ * 0.98, 2.66, 0.95), (xc + s_ * 0.98, 2.66, 1.08), (xc + s_ * 0.88, 2.66, 1.08)], 0.01, (0, 1, 0))
        m.slab('lamp', [(xc + s_ * 0.88, 2.66, 0.82), (xc + s_ * 0.98, 2.66, 0.82), (xc + s_ * 0.98, 2.66, 0.93), (xc + s_ * 0.88, 2.66, 0.93)], 0.01, (0, 1, 0))
        m.bar('graphite', (X, -1.72, 1.55), (xc + s_ * 1.08, -1.78, 1.5), 0.04); m.rbox('graphite', (xc + s_ * 1.11, -1.8, 1.52), (0.07, 0.17, 0.3), 0.03)
        m.slab('glass', [(xc + s_ * 1.08, -1.887, 1.4), (xc + s_ * 1.14, -1.887, 1.4), (xc + s_ * 1.14, -1.887, 1.64), (xc + s_ * 1.08, -1.887, 1.64)], 0.005, (0, -1, 0))
        for y in (-2.0, 1.6): wheel(m, xc + s_ * 0.86, y, 0.36, 0.24, s_, seg=20)
        for yc in (-2.0, 1.6):   # black plastic arch liners
            m.prism('graphite', [(yc + 0.45 * math.cos(t), 0.36 + 0.45 * math.sin(t)) for t in [math.radians(170 - 160 * k / 12) for k in range(13)]] +
                    [(yc + 0.43 * math.cos(t), 0.36 + 0.43 * math.sin(t)) for t in [math.radians(10 + 160 * k / 12) for k in range(13)]],
                    *sorted((X - s_ * 0.06, X + s_ * 0.008)))
    X = xc + 1.0   # sliding door on the kerb side
    for y in (-0.85, 0.75): side_pane(m, 'graphite', X, 1, [(y, 0.55), (y + 0.025, 0.55), (y + 0.025, 2.32), (y, 2.32)], 0.006)
    side_pane(m, 'graphite', X, 1, [(-0.85, 2.32), (0.775, 2.32), (0.775, 2.345), (-0.85, 2.345)], 0.006)
    side_pane(m, 'graphite', X, 1, [(0.75, 1.74), (2.5, 1.74), (2.5, 1.77), (0.75, 1.77)], 0.012)
    m.rbox('chrome', (X + 0.015, -0.7, 1.4), (0.02, 0.14, 0.035), 0.008)
    m.slab('graphite', [(xc - 0.012, 2.64, 0.5), (xc + 0.012, 2.64, 0.5), (xc + 0.012, 2.64, 2.42), (xc - 0.012, 2.64, 2.42)], 0.006, (0, 1, 0))
    m.rbox('graphite', (xc, 2.66, 1.45), (0.3, 0.02, 0.04), 0.008)
    m.rbox('graphite', (xc, -2.82, 0.52), (2.04, 0.22, 0.3), 0.06, 3); m.rbox('graphite', (xc, 2.66, 0.5), (2.02, 0.14, 0.22), 0.05, 3)
    m.rbox('lamp', (xc, -2.935, 0.55), (0.5, 0.01, 0.11), 0.004)                                                  # number plate
    m.rbox('lamp', (xc, 2.735, 0.55), (0.5, 0.01, 0.11), 0.004)
m = M(); m.box('concrete', (0, 0, 0.01), (7.4, 6.0, 0.02))
for k, (x, c) in enumerate([(-2.4, 'white'), (0, 'white'), (2.4, 'orange')]):
    van(m, x, c); m.box('white', (x - 1.2, 0.0, 0.021), (0.12, 5.6, 0.02))
m.box('white', (3.6, 0.0, 0.021), (0.12, 5.6, 0.02)); m.save('Delivery vans', smooth=True)

m = M()   # parcel roll cages: steel mesh cages on castors, some full of boxes, by a dock
for i, (x, y) in enumerate([(-1.6, -0.5), (-0.8, -0.5), (0, -0.5), (0.8, -0.5), (-1.2, 0.6), (-0.4, 0.6), (0.4, 0.6)]):
    for sx in (-0.33, 0.33):
        for sy in (-0.38, 0.38): m.box('steel', (x + sx, y + sy, 0.95), (0.03, 0.03, 1.7)); m.cyl('rubber', (x + sx, y + sy, 0.07), 0.07, 0.05, 'X', 8)
    for z in (0.15, 0.95, 1.78): m.box('steel', (x, y - 0.38, z), (0.7, 0.03, 0.03)); m.box('steel', (x, y + 0.38, z), (0.7, 0.03, 0.03))
    m.box('steel', (x, y, 0.15), (0.7, 0.8, 0.04))
    for j in range(1 + i % 3):
        m.tbox(lambda f: ('tex', 'parcel'), (x + (j % 2 - 0.5) * 0.25, y, 0.37 + j * 0.42), (0.55, 0.62, 0.4))
m.save('Parcel cages')

def yard_tractor():   # terminal tractor: one-seat cab on the left, low engine hood in front, lifting fifth wheel behind, front -Y
    m = M(); Y = 'yellow'
    for sx in (-0.42, 0.42): m.box('graphite', (sx, 0.3, 0.85), (0.14, 4.9, 0.3))
    m.prism(Y, [(-2.28, 0.72), (-0.95, 0.72), (-0.95, 1.62), (-2.12, 1.55), (-2.28, 1.35)], -0.8, 0.8, 0.07)   # engine hood
    m.slab('graphite', [(-0.55, -2.28, 0.85), (0.55, -2.28, 0.85), (0.55, -2.28, 1.25), (-0.55, -2.28, 1.25)], 0.02, (0, -1, 0))
    for k in range(5): m.box('graphite', (0, -2.305, 0.89 + k * 0.08), (1.1, 0.012, 0.025))
    for s_ in (-1, 1): m.bar('graphite', (s_ * 0.3, -2.1, 1.57), (s_ * 0.3, -1.0, 1.63), 0.03)          # hood latches / ribs
    m.rbox('graphite', (0, -2.33, 0.6), (1.9, 0.2, 0.25), 0.05, 3)
    m.prism(Y, [(-1.02, 1.0), (0.38, 1.0), (0.38, 3.02), (-0.92, 3.02), (-1.02, 2.9)], -1.18, 0.02, 0.08)       # cab
    m.rbox('graphite', (-0.58, -0.32, 3.05), (1.0, 1.1, 0.05), 0.02)                                           # roof cap
    m.window([(-1.08, -1.02, 1.75), (-0.08, -1.02, 1.75), (-0.08, -1.02, 2.82), (-1.08, -1.02, 2.82)], (0, -1, 0), 0.05)
    m.window([(-1.06, 0.38, 1.85), (-0.1, 0.38, 1.85), (-0.1, 0.38, 2.85), (-1.06, 0.38, 2.85)], (0, 1, 0), 0.05)
    for X, s_ in ((-1.18, -1), (0.02, 1)): side_window(m, X, s_, [(-0.9, 1.75), (0.25, 1.75), (0.25, 2.85), (-0.9, 2.85)], 0.05)
    side_pane(m, 'graphite', -1.18, -1, [(-0.95, 1.05), (-0.925, 1.05), (-0.925, 2.95), (-0.95, 2.95)], 0.006)
    side_pane(m, 'graphite', -1.18, -1, [(0.3, 1.05), (0.325, 1.05), (0.325, 2.95), (0.3, 2.95)], 0.006)
    m.rbox('chrome', (-1.2, 0.15, 1.6), (0.03, 0.14, 0.04), 0.01); m.bar('chrome', (-1.21, -0.95, 1.1), (-1.21, -0.95, 2.6), 0.035)
    m.tube('graphite', (-0.55, -0.3, 3.09), 0.12, 0.05, 'Z', 16, 0.02); m.tube('orange', (-0.55, -0.3, 3.18), 0.08, 0.14, 'Z', 16, 0.04)   # beacon
    for s_ in (-1, 1): m.rbox('graphite', (-0.58 + s_ * 0.35, -0.95, 3.07), (0.14, 0.08, 0.08), 0.02); m.slab('lamp', [(-0.58 + s_ * 0.35 - 0.05, -0.992, 3.04), (-0.58 + s_ * 0.35 + 0.05, -0.992, 3.04), (-0.58 + s_ * 0.35 + 0.05, -0.992, 3.1), (-0.58 + s_ * 0.35 - 0.05, -0.992, 3.1)], 0.005, (0, -1, 0))
    mirror(m, -1.18, -1, -0.98, 2.3, 0.18, 0.35)
    for z in (0.55, 0.82): m.rbox('graphite', (-1.1, -0.35, z), (0.25, 0.5, 0.05), 0.01)
    m.rbox(Y, (0.62, -0.45, 1.3), (0.95, 1.0, 0.7), 0.06, 3); m.tube('graphite', (0.75, -0.3, 1.9), 0.15, 0.5, 'Z', 18, 0.04)   # radiator box, air filter
    for k in range(4): m.box('graphite', (1.095, -0.75 + k * 0.15, 1.3), (0.01, 0.08, 0.45))                    # louvres
    m.tube('chrome', (0.95, 0.15, 2.1), 0.065, 2.2, 'Z', 14, 0.01); m.tube('chrome', (0.95, 0.15, 2.4), 0.09, 0.8, 'Z', 14, 0.02)   # exhaust and guard
    m.box('chrome', (0, 0.65, 1.15), (2.0, 0.5, 0.05))                                                          # catwalk
    for x in (-0.95, 0.95): m.bar('chrome', (x, 0.45, 1.17), (x, 0.45, 2.0), 0.035)
    m.bar('chrome', (-0.95, 0.45, 2.0), (-0.3, 0.45, 2.0), 0.035)
    m.box('graphite', (0, 1.85, 1.28), (1.3, 1.5, 0.12)); m.tube('graphite', (0, 1.85, 1.38), 0.58, 0.08, 'Z', 32, 0.02)
    m.box('chrome', (0, 2.25, 1.425), (0.2, 0.6, 0.012)); m.box('graphite', (0, 2.72, 1.12), (1.4, 0.5, 0.05), 0, -0.6)
    for s_ in (-1, 1):
        m.rbox('graphite', (s_ * 0.65, -2.285, 1.2), (0.22, 0.04, 0.16), 0.02)
        m.slab('lamp', [(s_ * 0.65 - 0.08, -2.307, 1.14), (s_ * 0.65 + 0.08, -2.307, 1.14), (s_ * 0.65 + 0.08, -2.307, 1.26), (s_ * 0.65 - 0.08, -2.307, 1.26)], 0.008, (0, -1, 0))
        m.rbox('orange', (s_ * 0.65, -2.3, 1.05), (0.12, 0.04, 0.05), 0.01)
        fender(m, 'graphite', -1.6, 0.55, 0.6, 0.66, *sorted((s_ * 0.8, s_ * 1.3)), n=14)
        m.tube('chrome', (s_ * 0.35, 1.5, 1.05), 0.08, 0.4, 'Z', 12, 0.01); m.tube('graphite', (s_ * 0.35, 1.5, 0.8), 0.11, 0.25, 'Z', 12, 0.02)   # lift cylinders
        m.rbox('graphite', (s_ * 0.96, 1.8, 1.2), (0.62, 1.35, 0.04), 0.01); m.box('graphite', (s_ * 0.96, 2.5, 0.6), (0.6, 0.02, 0.5))
        m.rbox('lampred', (s_ * 0.42, 2.76, 0.95), (0.12, 0.03, 0.1), 0.01)
        wheel(m, s_ * 1.05, -1.6, 0.55, 0.45, s_); wheel(m, s_ * 0.96, 1.8, 0.55, 0.62, s_, dual=True)
    for y in (-1.6, 1.8): m.cyl('graphite', (0, y, 0.55), 0.07, 1.6, 'X', 10)
    m.save('Yard tractor', smooth=True)
yard_tractor()
