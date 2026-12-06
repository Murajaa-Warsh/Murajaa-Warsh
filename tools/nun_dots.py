"""Give final and isolated nun a dot above, as in Mashriqi script (the Warsh font leaves them dotless).

Dot positions follow the KFGQPC Hafs font, whose nun bodies are the same drawings:
isolated nun dot centred at (554.5, 870.5), final nun dot at (615.5, 485). Ligatures ending in a
final nun get the dot at the same place relative to their nun bowl. Marks drawn above these
glyphs are raised so they sit above the dot.
usage: python3 nun_dots.py IN.ttf OUT.ttf
"""
import sys
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates

f = TTFont(sys.argv[1])
glyf = f['glyf']


def contours(name):
    g = glyf[name]
    c, e, fl = g.getCoordinates(glyf)
    out, s = [], 0
    for x in e:
        out.append((list(c[s:x + 1]), list(fl[s:x + 1])))
        s = x + 1
    return out


def write(name, cs):
    g = glyf[name]
    g.coordinates = GlyphCoordinates([p for pts, _ in cs for p in pts])
    g.flags = bytearray([v for _, fl in cs for v in fl])
    ends, n = [], 0
    for pts, _ in cs:
        n += len(pts)
        ends.append(n - 1)
    g.endPtsOfContours = ends
    g.numberOfContours = len(ends)
    g.recalcBounds(glyf)


DOT = contours('_')[0]                       # the font's own nun dot (initial/medial nun)
dx0 = min(x for x, _ in DOT[0]); dx1 = max(x for x, _ in DOT[0])
dy0 = min(y for _, y in DOT[0]); dy1 = max(y for _, y in DOT[0])


def dot_at(cx, cy):
    ox, oy = cx - (dx0 + dx1) / 2, cy - (dy0 + dy1) / 2
    return ([(x + ox, y + oy) for x, y in DOT[0]], list(DOT[1]))


def inner_bottom(name):
    body = max(contours(name), key=lambda c: len(c[0]))[0]
    xmin = min(x for x, _ in body)
    ys = [y for x, y in body if xmin + 235 <= x <= xmin + 635]
    return xmin, max(ys)


REF_XMIN, REF_BOTTOM = inner_bottom('uniFEE6')
FINAL_C = (615.5, 485)
ISOL_C = (554.5, 870.5)

targets = {'noon': ISOL_C}
for name in ('uniFEE6', '_345', 'uniFEE6_afii57456_uni06E2',
             'uniFEA3_uni06E1_uniFEE4_afii57454_uni0670_uniFEE6_afii57456'):
    xm, bot = inner_bottom(name)
    targets[name] = (FINAL_C[0] + xm - REF_XMIN, FINAL_C[1] + bot - REF_BOTTOM)

added = {}
for name, (cx, cy) in targets.items():
    cs = contours(name)
    cs.append(dot_at(cx, cy))
    write(name, cs)
    added[name] = (cx - 160, cx + 160, cy + (dy1 - dy0) / 2)
    print(f'{name}: dot centred at ({cx:.0f}, {cy:.0f})')

# glyphs that show the new dot through a component
users = {}
for n in f.getGlyphOrder():
    g = glyf[n]
    if g.isComposite():
        for c in g.components:
            if c.glyphName in added:
                x0, x1, top = added[c.glyphName]
                users[n] = (x0 + c.x, x1 + c.x, top + c.y)
print('composites showing a new dot:', sorted(users))
added.update(users)

# The disjoined nun of 68:1 is a precomposed glyph (nun + shadda + damma + maddah) whose sah sign has
# no anchor and sits at a fixed height, so its marks cannot be lifted. Give it its own nun whose dot
# sits inside the bowl, below the marks, instead of above the tips.
pre = 'noon_afii57457_afii57455_uni0653'
PRE_LIFT = 0
if pre in glyf.glyphs:
    from fontTools.ttLib.tables._g_l_y_f import Glyph
    low = Glyph()
    low.numberOfContours = 0
    from fontTools.ttLib.tables import ttProgram
    low.program = ttProgram.Program()
    low.program.fromBytecode(b'')
    glyf.glyphs['noon.low'] = low
    order = f.getGlyphOrder() + ['noon.low']
    f.setGlyphOrder(order)
    glyf.glyphOrder = order
    f['hmtx'].metrics['noon.low'] = f['hmtx'].metrics['noon']
    body = [c for c in contours('noon')][:1]          # the original body, before its new dot
    write('noon.low', body + [dot_at(ISOL_C[0], 420)])
    for c in glyf[pre].components:
        if c.glyphName == 'noon':
            c.glyphName = 'noon.low'
    glyf[pre].recalcBounds(glyf)
    users.pop(pre, None)
    added.pop(pre, None)
    print(pre, '-> uses noon.low (dot inside the bowl)')

# raise above-mark anchors that would now sit on the dot
gp = f['GPOS'].table
ref_gap = 115
raised = 0
lift, moved = {}, set()
for lk in gp.LookupList.Lookup:
    for st in lk.SubTable:
        if lk.LookupType == 9:
            st = st.ExtSubTable
        t = getattr(st, 'LookupType', lk.LookupType)
        if t == 4:
            cov = st.BaseCoverage.glyphs
            groups = [(g, [st.BaseArray.BaseRecord[i].BaseAnchor]) for i, g in enumerate(cov) if g in added]
        elif t == 5:
            cov = st.LigatureCoverage.glyphs
            groups = [(g, [c.LigatureAnchor for c in st.LigatureArray.LigatureAttach[i].ComponentRecord])
                      for i, g in enumerate(cov) if g in added]
        else:
            continue
        for g, comps in groups:
            x0, x1, top = added[g]
            for anchors in comps:
                for a in anchors:
                    if a is None:
                        continue
                    if x0 - 250 <= a.XCoordinate <= x1 + 250 and top - 700 < a.YCoordinate < top + ref_gap:
                        d = int(round(top + ref_gap)) - a.YCoordinate
                        lift[g] = max(lift.get(g, 0), d)
                        a.YCoordinate += d
                        moved.add(id(a))
                        raised += 1
print('anchors raised:', raised)

# Signs that sit higher still (the sah sign, waqf signs) keep their distance from the marks below them:
# lift them by the largest amount this glyph's marks were lifted.
high = 0
for lk in gp.LookupList.Lookup:
    for st in lk.SubTable:
        if lk.LookupType == 9:
            st = st.ExtSubTable
        t = getattr(st, 'LookupType', lk.LookupType)
        if t == 4:
            groups = [(g, [st.BaseArray.BaseRecord[i].BaseAnchor]) for i, g in enumerate(st.BaseCoverage.glyphs) if g in lift]
        elif t == 5:
            groups = [(g, [c.LigatureAnchor for c in st.LigatureArray.LigatureAttach[i].ComponentRecord])
                      for i, g in enumerate(st.LigatureCoverage.glyphs) if g in lift]
        else:
            continue
        for g, comps in groups:
            x0, x1, top = added[g]
            for anchors in comps:
                for a in anchors:
                    if a is None or id(a) in moved:
                        continue
                    if x0 - 700 <= a.XCoordinate <= x1 + 700 and a.YCoordinate >= top + ref_gap:
                        a.YCoordinate += lift[g]
                        moved.add(id(a))
                        high += 1
print('higher signs lifted:', high, lift)
f.save(sys.argv[2])
