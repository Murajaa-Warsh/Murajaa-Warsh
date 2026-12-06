import json, sys, collections
src, out = sys.argv[1], sys.argv[2]
d = json.load(open(src))
w = d['words']
mt = d['mark_types']
after = collections.defaultdict(str); before = collections.defaultdict(str)
for pos, t in d['marks']:
    m = mt[t]
    if m['side'] == 'after': after[pos] += m['sign']
    else: before[pos] += m['sign'] + ' '
disp = [before[i] + x + after[i] for i, x in enumerate(w)]
ps, ls, ss = d['page_starts'], d['line_starts'], d['surah_starts']
# stats: lines per page + headings
sset = set(ss)
cnt = collections.Counter()
lines_per_page = []
j = 0
for p in range(len(ps)):
    a, b = ps[p], ps[p+1] if p+1 < len(ps) else len(w)
    nl = sum(1 for x in ls if a <= x < b)
    heads = sum(1 for x in ss if a <= x < b)
    bas = sum(1 for k, x in enumerate(ss) if a <= x < b and d['surahs'][k]['has_basmalah'] and k > 0)
    lines_per_page.append((nl, heads, bas))
    cnt[nl + heads + bas] += 1
print('total lines incl headings per page:', sorted(cnt.items()))
print('surah starts on line starts:', all(x in set(ls) for x in ss))
print('page starts on line starts:', all(x in set(ls) for x in ps))
odd = [(p+1, v) for p, v in enumerate(lines_per_page) if sum(v) != 15]
print('pages not 15:', odd[:30], len(odd))
S = [[s['name_ar'], 1 if s['has_basmalah'] else 0, s['ayah_count'], s['first_ayah']] for s in d['surahs']]
json.dump({'w': disp, 'juz': d['juz_starts'], 'hizb': d['hizb_starts'], 'page': ps, 'line': ls, 'ayah': d['ayah_starts'], 'surah': ss, 's': S,
           'src': 'quran-ws/quran-text (KFGQPC Warsh v3.0), CC BY 4.0'}, open(out, 'w'), ensure_ascii=False, separators=(',', ':'))
