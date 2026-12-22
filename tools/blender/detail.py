# detail.py: small facade details shared by campus.py and logistics.py (b is their block builder: b.box(centre, size, region, top)).
# side: x-, x+, y-, y+ (the wall plane sits at +-3 m in the block's frame); a: position along the side; out: distance in front of the wall.

def _xy(side, a, out):
    d = 3.0 + out
    return {'y-': (a, -d), 'y+': (a, d), 'x-': (-d, a), 'x+': (d, a)}[side]

def _box(b, side, a, out, z, along, depth, h, reg, top=None):
    x, y = _xy(side, a, out + depth / 2)
    sz = (along, depth, h) if side in ('y-', 'y+') else (depth, along, h)
    b.box((x, y, z + h / 2), sz, reg, top or reg)

def downspout(b, side, a, z0, z1):
    # rainwater pipe down the wall with a shoe at the bottom
    _box(b, side, a, 0.04, z0 + 0.25, 0.12, 0.12, z1 - z0 - 0.25, 'dark')
    _box(b, side, a, 0.04, z0, 0.16, 0.3, 0.25, 'dark')

def lamp(b, side, a, z):
    # wall-pack light: a dark housing with a bright lens underneath
    _box(b, side, a, 0.0, z, 0.36, 0.22, 0.2, 'dark', 'dark')

def _cyl(b, cx, cy, z0, z1, r0, r1, reg, n=12):
    import math
    ring = lambda r, z: [(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n), z) for k in range(n)]
    lo, hi = ring(r0, z0), ring(r1, z1)
    for k in range(n):
        j = (k + 1) % n
        b.quad([lo[k], lo[j], hi[j], hi[k]], reg, ((k / n, 0), ((k + 1) / n, 0), ((k + 1) / n, 1), (k / n, 1)))
    return hi

def bollard(b, side, a, z0, dist=0.75):
    # round steel bollard (12 sides) with a domed cap and a dark reflective band
    cx, cy = _xy(side, a, dist + 0.1)
    _cyl(b, cx, cy, z0, z0 + 0.62, 0.1, 0.1, 'red')
    _cyl(b, cx, cy, z0 + 0.62, z0 + 0.72, 0.1, 0.1, 'dark')
    _cyl(b, cx, cy, z0 + 0.72, z0 + 0.88, 0.1, 0.1, 'red')
    top = _cyl(b, cx, cy, z0 + 0.88, z0 + 0.95, 0.1, 0.06, 'red')
    for k in range(len(top)):
        b.quad([top[k], top[(k + 1) % len(top)], (cx, cy, z0 + 0.97)], 'red', ((0, 0), (1, 0), (0.5, 1)))

def louvre(b, side, a0, a1, z0, z1, slats=5):
    # ventilation grille: a dark recess-coloured panel with a few proud slats
    _box(b, side, (a0 + a1) / 2, 0.0, z0, a1 - a0, 0.03, z1 - z0, 'dark')
    for k in range(slats):
        _box(b, side, (a0 + a1) / 2, 0.03, z0 + (k + 0.5) * (z1 - z0) / slats - 0.03, a1 - a0 - 0.06, 0.05, 0.06, 'panel')

def sign(b, side, a, z, w=1.4, h=0.5):
    # small company sign box by an entrance
    _box(b, side, a, 0.0, z, w, 0.1, h, 'blue', 'dark')
