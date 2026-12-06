"""Give the KFGQPC Warsh font Mashriqi dots: qaf with two dots above, fa with one dot above.

The Warsh font draws Maghrebi dots: qaf with one dot above, fa with one dot below, and
both without dots in their isolated and final forms. This script, for every glyph reached
from `qaf` and `feh` through GSUB (positional forms, alternates, ligatures):
  - qaf: doubles the dot above, side by side; adds two dots where there were none;
  - fa:  moves the dot from below to above; adds one dot where there was none;
then raises the above-mark anchors that now sit too close to the dots.

usage: python3 mashriqi_dots.py IN.ttf OUT.ttf
"""
import sys
from fontTools.ttLib import TTFont
from fontTools.pens.recordingPen import DecomposingRecordingPen  # noqa: F401  (kept for debugging)

src, dst = sys.argv[1], sys.argv[2]
f = TTFont(src)
glyf = f['glyf']


def reach(start):
    out = {start}
    gs = f['GSUB'].table
    for _ in range(4):
        for lk in gs.LookupList.Lookup:
            for st in lk.SubTable:
                if lk.LookupType == 7:
                    st = st.ExtSubTable
                if hasattr(st, 'mapping'):
                    for a, b in st.mapping.items():
                        if a in out:
                            out.add(b)
                if hasattr(st, 'alternates'):
                    for a, alts in st.alternates.items():
                        if a in out:
                            out.update(alts)
                if hasattr(st, 'ligatures'):
                    for first, ligs in st.ligatures.items():
                        for lg in ligs:
                            if first in out or any(c in out for c in lg.Component):
                                out.add(lg.LigGlyph)
    return out


def split(name):
    g = glyf[name]
    coords, ends, flags = g.getCoordinates(glyf)
    cs, s = [], 0
    for e in ends:
        cs.append((list(coords[s:e + 1]), list(flags[s:e + 1])))
        s = e + 1
    return cs


def area(pts):
    a = 0
    for i in range(len(pts)):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % len(pts)]
        a += x1 * y2 - x2 * y1
    return a / 2


def bbox(pts):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def write(name, cs):
    from fontTools.pens.ttGlyphPen import TTGlyphPen
    from fontTools.pens.pointPen import SegmentToPointPen  # noqa: F401
    g = glyf[name]
    coords = [p for pts, _ in cs for p in pts]
    flags = [fl for _, fls in cs for fl in fls]
    ends, n = [], 0
    for pts, _ in cs:
        n += len(pts)
        ends.append(n - 1)
    from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates
    g.coordinates = GlyphCoordinates(coords)
    g.flags = bytearray(flags)
    g.endPtsOfContours = ends
    g.numberOfContours = len(ends)
    g.program = g.program if hasattr(g, 'program') else None
    g.recalcBounds(glyf)


def shift(c, dx, dy):
    pts, fls = c
    return ([(x + dx, y + dy) for x, y in pts], list(fls))


# A reference dot: the one above the initial qaf.
ref_cs = split('uniFED7')
ref_body = max(ref_cs, key=lambda c: abs(area(c[0])))
sign = 1 if area(ref_body[0]) > 0 else -1
ref_dot = [c for c in ref_cs if c is not ref_body and area(c[0]) * sign > 0][0]
ref_hole = [c for c in ref_cs if area(c[0]) * sign < 0][0]
DX0, DY0, DX1, DY1 = bbox(ref_dot[0])
DOT_W = DX1 - DX0
GAP_ABOVE_HOLE = DY0 - bbox(ref_hole[0])[3]          # dot bottom above the head's counter


def dot_at(cx, bottom):
    return shift(ref_dot, cx - (DX0 + DX1) / 2, bottom - DY0)


changed = {}   # glyph -> list of (x0, x1, new dot top) for anchor fixing
report = []

for family, wanted in (('qaf', 2), ('feh', 1)):
    for name in sorted(reach(family)):
        g = glyf[name]
        if g.isComposite() or g.numberOfContours <= 0:
            continue
        cs = split(name)
        body = max(cs, key=lambda c: abs(area(c[0])))
        sgn = 1 if area(body[0]) > 0 else -1
        holes = [c for c in cs if area(c[0]) * sgn < 0]
        others = [c for c in cs if c is not body and area(c[0]) * sgn > 0]
        # the letter's counter: the hole whose dot we look for (qaf/fa head)
        if not holes:
            report.append((name, 'skipped: no counter'))
            continue
        new = [c for c in cs]
        tops = []

        def has_dot(hole):
            hx0, hy0, hx1, hy1 = bbox(hole[0])
            for c in others:
                x0, y0, x1, y1 = bbox(c[0])
                if x0 < hx1 + 160 and x1 > hx0 - 160 and (x1 - x0) < 1.4 * DOT_W and (y1 - y0) < 1.4 * DOT_W:
                    if (family == 'qaf' and y0 > hy1) or (family == 'feh' and y1 < hy0):
                        return True
            return False

        dotted = [h for h in holes if has_dot(h)]
        if dotted:
            holes = dotted[:1]
        elif len(holes) > 1:
            report.append((name, 'skipped: ligature without a dot to move'))
            continue
        for hole in holes:
            hx0, hy0, hx1, hy1 = bbox(hole[0])
            hcx = (hx0 + hx1) / 2
            near = [c for c in others
                    if bbox(c[0])[0] < hx1 + 160 and bbox(c[0])[2] > hx0 - 160
                    and (bbox(c[0])[2] - bbox(c[0])[0]) < 1.4 * DOT_W
                    and (bbox(c[0])[3] - bbox(c[0])[1]) < 1.4 * DOT_W]
            above = [c for c in near if bbox(c[0])[1] > hy1]
            below = [c for c in near if bbox(c[0])[3] < hy0]
            if family == 'qaf':
                if len(above) == 1:
                    d = above[0]
                    x0, y0, x1, y1 = bbox(d[0])
                    w = x1 - x0
                    new.remove(d)
                    new.append(shift(d, -0.58 * w, 0))
                    new.append(shift(d, 0.58 * w, 0))
                    tops.append((x0 - w, x1 + w, y1))
                elif not above and not below:
                    b = hy1 + GAP_ABOVE_HOLE
                    for dx in (-0.58 * DOT_W, 0.58 * DOT_W):
                        new.append(dot_at(hcx + dx, b))
                    tops.append((hcx - 1.2 * DOT_W, hcx + 1.2 * DOT_W, b + (DY1 - DY0)))
            else:
                if len(below) == 1:
                    d = below[0]
                    x0, y0, x1, y1 = bbox(d[0])
                    new.remove(d)
                    b = hy1 + GAP_ABOVE_HOLE
                    new.append(shift(d, 0, b - y0))
                    tops.append((x0 - 0.5 * DOT_W, x1 + 0.5 * DOT_W, b + (y1 - y0)))
                elif not above and not below:
                    b = hy1 + GAP_ABOVE_HOLE
                    new.append(dot_at(hcx, b))
                    tops.append((hcx - DOT_W, hcx + DOT_W, b + (DY1 - DY0)))
            if tops:
                break   # one letter head per glyph is enough: qaf/fa is the first letter of its ligatures
        if tops:
            write(name, new)
            changed[name] = tops
            report.append((name, family, len(cs), '->', len(new)))
        else:
            report.append((name, 'unchanged'))

# Raise above-mark anchors that now collide with a dot.
ref_top_gap = None
gp = f['GPOS'].table


def anchors_for(st, glyph):
    """Yield (anchor) objects of `glyph` in a MarkBase or MarkLig subtable."""
    if st.Format != 1:
        return
    if hasattr(st, 'BaseCoverage'):
        cov = st.BaseCoverage.glyphs
        if glyph in cov:
            rec = st.BaseArray.BaseRecord[cov.index(glyph)]
            for a in rec.BaseAnchor:
                if a is not None:
                    yield a
    elif hasattr(st, 'LigatureCoverage'):
        cov = st.LigatureCoverage.glyphs
        if glyph in cov:
            att = st.LigatureArray.LigatureAttach[cov.index(glyph)]
            for comp in att.ComponentRecord:
                for a in comp.LigatureAnchor:
                    if a is not None:
                        yield a


def subtables(kinds):
    for lk in gp.LookupList.Lookup:
        for st in lk.SubTable:
            if lk.LookupType == 9:
                st = st.ExtSubTable
            if getattr(st, 'LookupType', lk.LookupType) in kinds:
                yield st


# gap between the dot's top and the anchor of a mark above it, measured on the initial qaf
ref_top = bbox(ref_dot[0])[3]
gaps = [a.YCoordinate - ref_top for st in subtables({4, 5}) for a in anchors_for(st, 'uniFED7')
        if a.YCoordinate > ref_top - 200]
MIN_GAP = min(gaps) if gaps else 120
raised = 0
for st in subtables({4, 5}):
    for name, tops in changed.items():
        for a in anchors_for(st, name):
            for x0, x1, top in tops:
                if x0 - 250 <= a.XCoordinate <= x1 + 250 and a.YCoordinate > top - 600 and a.YCoordinate < top + MIN_GAP:
                    a.YCoordinate = int(round(top + MIN_GAP))
                    raised += 1

for line in report:
    print(*line)
print('changed glyphs:', len(changed), 'anchors raised:', raised, 'gap:', MIN_GAP)
f['head'].fontRevision = f['head'].fontRevision
f.save(dst)
