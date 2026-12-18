# logistics.py STYLE GLB OUT_FBX : rebuild every block of the industrial template as a logistics building (same slots, origins, anchors).
# STYLE: warehouse | distribution | cold | post. Blocks are 6 x 6 m; sub-sets 0-3 ground floor, 4-5 upper floors, 6-7 roofs; shapes U L H I O.
import bpy, bmesh, sys
a = sys.argv[sys.argv.index('--') + 1:]; style, glb, out = a[0], a[1], a[2]
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=glb)
S = 1400.0   # regions on the 1400 px preview of the industrial template atlas (x0, y0, x1, y1, top-left origin)
R = {'tilt': (8, 20, 342, 660), 'white': (356, 12, 694, 690), 'clad': (703, 352, 1047, 698), 'tan': (352, 705, 698, 1395),
     'ribbon': (1052, 703, 1398, 1048), 'grid': (703, 706, 1047, 1046), 'bay': (703, 1052, 1047, 1398), 'doors': (1052, 1052, 1398, 1398),
     'conc': (1052, 20, 1222, 340), 'board': (5, 705, 345, 1045), 'roof': (5, 1055, 345, 1395), 'metal': (878, 5, 1045, 340),
     'blue': (702, 5, 716, 345), 'red': (733, 5, 748, 345), 'beige': (766, 5, 786, 345), 'dark': (790, 5, 870, 170), 'panel': (1230, 900, 1395, 1045)}
# per style: wall material, colour band, whether ground dock blocks get canopies, upper-floor treatment, roof kit
ST = {'warehouse':    dict(wall='conc', band='blue', canopy=False, upper='clerestory', office='ribbon', kit='skylights'),
      'distribution': dict(wall='clad', band='red', canopy=True, upper='clad', office='ribbon', kit='hvac'),
      'cold':         dict(wall='white', band='blue', canopy=True, upper='white', office='grid', kit='reefer'),
      'post':         dict(wall='tan', band='red', canopy=True, upper='tanwin', office='ribbon', kit='hvac')}[style]
def uv(name, s, t):
    x0, y0, x1, y1 = R[name]; return ((x0 + s * (x1 - x0)) / S, 1 - (y1 - t * (y1 - y0)) / S)

class B:
    def __init__(s): s.bm = bmesh.new(); s.uv = s.bm.loops.layers.uv.new('UVMap')
    def quad(s, p, reg, st=((0, 0), (1, 0), (1, 1), (0, 1))):
        f = s.bm.faces.new([s.bm.verts.new(v) for v in p])
        for l, (u, v) in zip(f.loops, st): l[s.uv].uv = uv(reg, u, v)
    def wall(s, side, z0, z1, reg, a0=-3.0, a1=3.0, out=0.0, su=None, sv=(0, 1)):
        d = 3.0 + out; su = su or ((a0 + 3) / 6, (a1 + 3) / 6)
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
    def proud(s, side, a, z, size, reg, top=None):
        # a box standing out of wall `side` at position a along it; size = (along, out, height), z = bottom
        al, ou, h = size; sg = -1 if side in ('y-', 'x-') else 1; off = 3.0 + ou / 2
        if side in ('y-', 'y+'): s.box((a, sg * off, z + h / 2), (al, ou, h), reg, top or reg)
        else: s.box((sg * off, a, z + h / 2), (ou, al, h), reg, top or reg)
    def canopy(s, side, a0, a1, z, depth=1.6, th=0.18, reg='metal'):
        lo, hi = 3.0, 3.0 + depth; m = (a0 + a1) / 2; w = a1 - a0
        if side in ('y-', 'y+'): sg = -1 if side == 'y-' else 1; c = (m, sg * (lo + hi) / 2, z - th / 2); sz = (w, depth, th)
        else: sg = -1 if side == 'x-' else 1; c = ((sg * (lo + hi) / 2), m, z - th / 2); sz = (depth, w, th)
        s.box(c, sz, reg, 'conc'); x, y, zc = c; hw, hd = sz[0] / 2, sz[1] / 2; zb = zc - th / 2
        s.quad([(x - hw, y + hd, zb), (x + hw, y + hd, zb), (x + hw, y - hd, zb), (x - hw, y - hd, zb)], 'dark')
    def dock(s, side, a0, a1, z0, door_h, canopy):
        # roll-up truck door with a concrete dock apron in front, rubber bumpers, a dock seal frame and (optionally) a canopy
        W = ST['wall']; m = (a0 + a1) / 2
        s.wall(side, z0 + 0.4, z0 + door_h, 'bay', a0 + 0.35, a1 - 0.35, su=(0.04, 0.96), sv=(0, 0.92))
        s.wall(side, z0 + 0.4, z0 + door_h, W, a0, a0 + 0.35); s.wall(side, z0 + 0.4, z0 + door_h, W, a1 - 0.35, a1)
        s.proud(side, a0 + 0.42, z0 + 0.4, (0.14, 0.22, door_h - 0.3), 'dark'); s.proud(side, a1 - 0.42, z0 + 0.4, (0.14, 0.22, door_h - 0.3), 'dark')   # seal
        s.proud(side, m, z0 + door_h + 0.1, (a1 - a0 - 0.6, 0.22, 0.3), 'dark')
        s.proud(side, a0 + 0.55, z0 + 0.6, (0.25, 0.14, 0.45), 'dark'); s.proud(side, a1 - 0.55, z0 + 0.6, (0.25, 0.14, 0.45), 'dark')   # bumpers
        s.proud(side, m, z0, (a1 - a0, 0.6, 0.4), 'conc')                                                    # dock apron (truck bed height)
        if canopy: s.canopy(side, a0 + 0.1, a1 - 0.1, z0 + door_h + 0.75)
    def slab(s, z, reg='roof'):
        s.quad([(-3, -3, z), (3, -3, z), (3, 3, z), (-3, 3, z)], reg)
    def done(s, me):
        s.bm.normal_update(); s.bm.to_mesh(me); s.bm.free()

def build(name, sides, z0, z1):
    sub = int(name[1]); shape = name.split('_')[1]; b = B(); W = ST['wall']; band = ST['band']; dh = min(4.4, max(3.2, z1 - z0 - 0.9))
    for sd in sides:
        if sub <= 3:   # ground floor
            b.wall(sd, z0, z0 + 0.4, 'board', out=0.05)                       # plinth
            if sub in (0, 1, 3):   # loading docks (the game repeats these along long facades)
                if style == 'cold' and sub == 1:   # cold store: blank insulated panel with a small staff door
                    b.wall(sd, z0 + 0.4, z1, W, -3, 1.4); b.wall(sd, z0 + 0.4, z0 + 2.6, 'doors', 1.4, 2.4, su=(0.52, 0.98), sv=(0, 0.95)); b.wall(sd, z0 + 0.4, z1, W, 2.4, 3)
                    b.wall(sd, z0 + 2.6, z1, W, 1.4, 2.4)
                else:
                    b.dock(sd, -3, 3, z0, dh, ST['canopy'] or sub == 0)
                    b.wall(sd, z0 + dh, z1, W)
            else:   # office corner: windows and the staff entrance
                b.wall(sd, z0 + 0.4, z0 + 3.0, ST['office'], -3, 0.9, su=(0, 0.6)); b.wall(sd, z0 + 0.4, z0 + 3.0, 'doors', 0.9, 2.3, su=(0.52, 0.98), sv=(0, 0.95))
                b.wall(sd, z0 + 0.4, z0 + 3.0, ST['office'], 2.3, 3, su=(0.9, 1)); b.wall(sd, z0 + 3.0, z1, W)
                b.canopy(sd, 0.5, 2.7, z0 + 3.2, depth=1.2, th=0.12)
            b.wall(sd, z1 - 0.35, z1, band, out=0.03, su=(0, 1))              # brand band at the top of the ground floor
        elif sub <= 5:   # upper floors: high warehouse walls, not office storeys
            up = ST['upper']; H = z1 - z0
            if up == 'clerestory':   # tilt-up wall with a strip of high windows on the top storey
                b.wall(sd, z0, z1 - (1.1 if sub == 5 else 0), W)
                if sub == 5: b.wall(sd, z1 - 1.1, z1, 'ribbon', sv=(0.55, 0.85))
            elif up == 'tanwin':     # post office: brick with tall sorting-hall windows
                b.wall(sd, z0, z1, W, -3, -2.2); b.wall(sd, z0 + 0.5, z1 - 0.5, 'grid', -2.2, 2.2, su=(0, 1)); b.wall(sd, z0, z1, W, 2.2, 3)
                b.wall(sd, z0, z0 + 0.5, W, -2.2, 2.2); b.wall(sd, z1 - 0.5, z1, W, -2.2, 2.2)
            else: b.wall(sd, z0, z1, up)
            if sub == 5: b.wall(sd, z1 - 0.3, z1, 'conc', out=0.04)
        else:   # roofs: parapet with a coloured coping
            b.wall(sd, 0, 0.9, W); b.wall(sd, 0.9, 1.05, band, out=0.02)
    if sub <= 5 and not sides: b.slab(z1, 'conc')
    if sub >= 6:
        b.slab(0.15, 'roof'); kit = ST['kit']
        if kit == 'skylights' and shape in ('O', 'H', 'U'):
            for x in (-1.5, 1.5): b.box((x, 0, 0.35), (1.2, 4.2, 0.4), 'panel', 'panel')
        elif kit == 'reefer' and shape in ('O', 'H', 'L'):   # refrigeration condensers: a row of fan boxes
            for x in (-1.8, 0, 1.8): b.box((x, 0.8, 0.15 + 0.55), (1.5, 1.2, 1.1), 'metal', 'dark')
            b.box((0, -1.4, 0.15 + 0.3), (5.0, 0.5, 0.6), 'metal', 'metal')
        elif kit == 'hvac' and sub == 7 and shape in ('O', 'H'):
            b.box((0.5, 0.4, 0.15 + 0.7), (2.6, 1.8, 1.4), 'metal', 'dark')
    return b

SH = {'U': ['x-', 'y-', 'y+'], 'L': ['x-', 'y-'], 'H': ['x-', 'x+'], 'I': ['x-'], 'O': []}
objs = [o for o in bpy.data.objects if o.type == 'MESH' and o.parent is None and o.name[:1] == 's']; info = {}; n = 0
for o in objs:
    base = o.name.replace('_LOD1', '')
    if o.name == base:
        zs = [v.co.z for v in o.data.vertices]; sides = SH[base.split('_')[1]]
        info[base] = (sides, (min(zs) if int(base[1]) <= 5 else 0.0), (max(zs) if int(base[1]) <= 5 else 1.0))
for o in objs:
    base = o.name.replace('_LOD1', ''); sides, z0, z1 = info[base]
    if int(base[1]) <= 5: z1 = round(z1 * 2) / 2 if abs(z1 - round(z1)) < 0.3 else z1
    me = bpy.data.meshes.new(o.name + '_g'); build(base, sides, z0, z1).done(me)
    me.materials.append(o.data.materials[0] if o.data.materials else bpy.data.materials.new('M'))
    o.data = me; n += 1
bpy.ops.export_scene.fbx(filepath=out, object_types={'MESH', 'EMPTY'}, add_leaf_bones=False)
print('LOGISTICS', style, n, 'blocks ->', out)
