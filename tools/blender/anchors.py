# anchors.py: fit the template's prop anchors (SG_<type>_<size> empties) to a block that was rebuilt with a new mesh.
# The template's roofs have their own heights (up to 5 m on Advanced Industry), so anchors kept where the template had
# them float above the rebuilt roofs. Each anchor on a roof block is dropped onto the highest upward-facing surface of
# the new mesh under it; a smoke outlet (it belonged to a chimney the new roof does not have) becomes a vapour vent;
# roof, smoke and flora anchors on wall blocks (a template annex roof, now inside the wall) are removed.
import bpy

def _top_at(me, x, y):
    best = None
    for p in me.polygons:
        if p.normal.z < 0.7: continue
        vs = [me.vertices[i].co for i in p.vertices]
        if min(v.x for v in vs) - 1e-3 <= x <= max(v.x for v in vs) + 1e-3 and min(v.y for v in vs) - 1e-3 <= y <= max(v.y for v in vs) + 1e-3:
            z = sum(v.z for v in vs) / len(vs)
            if best is None or z > best: best = z
    return best

def fit(o, roof):
    fixed = removed = 0
    for ch in list(o.children):
        if ch.type != 'EMPTY' or not ch.name.startswith('SG_'): continue
        kind = ch.name.split('_')[1]
        if kind not in ('Roof', 'Smoke', 'Flora'): continue
        if not roof:
            bpy.data.objects.remove(ch); removed += 1; continue
        local = o.matrix_world.inverted() @ ch.matrix_world
        x, y = local.translation.x, local.translation.y
        z = _top_at(o.data, x, y)
        if z is not None and z > 0.3:
            # it fell on a rooftop unit or skylight of the new roof: move it to the nearest free spot of the roof slab,
            # and ask for a smaller prop there
            spots = [(sx, sy) for sx in (-1.9, 0.0, 1.9) for sy in (-1.9, 0.0, 1.9)]
            free = [(sx, sy) for sx, sy in spots if (_top_at(o.data, sx, sy) or 0.15) <= 0.3
                    and all((_top_at(o.data, sx + dx, sy + dy) or 0.15) <= 0.3 for dx in (-0.7, 0.7) for dy in (-0.7, 0.7))]
            if free:
                x, y = min(free, key=lambda q: (q[0] - x) ** 2 + (q[1] - y) ** 2); z = _top_at(o.data, x, y)
                local.translation.x, local.translation.y = x, y
                parts = ch.name.split('.')[0].split('_')
                if len(parts) == 3 and parts[2].isdigit() and int(parts[2]) > 3: ch.name = 'SG_%s_3' % parts[1]
        local.translation.z = 0.15 if z is None else z
        ch.matrix_world = o.matrix_world @ local
        if kind == 'Smoke':
            ch.name = 'SG_Smoke_2'
        fixed += 1
    return fixed, removed
