"""CP8.0 joint CP7f evaluation (Issue #1344): aggregates all CP7f seed x mode runs.

Reads the committed CP7f result files ({seed, sourceBlobs, runs}) and prints block
means (years 1-3, 4-7, 8-10) per mode, averaged over seeds, plus audit totals.
The ex-post 13-slot starter index is a strength proxy, not a title probability.
Usage: python3 cp8_cp7f_joint.py OUT.json
"""
import glob, json, os, statistics, sys
HERE = os.path.dirname(os.path.abspath(__file__))
runs = {}
for f in sorted(glob.glob(os.path.join(HERE, '*-cp7f-seed*-*.json'))):
    for r in json.load(open(f))['runs']:
        runs[(r['seed'], r['mode'])] = (os.path.basename(f), r)
BLOCKS = {'y1-3': range(0, 3), 'y4-7': range(3, 7), 'y8-10': range(7, 10)}
METRICS = ['startPremium', 'weakSkillDelta', 'weakSkillRelativeDelta', 'strongGap', 'weakGap', 'weakSkillLeaderGap']
out = {'schema': 'cp8-cp7f-joint-v1', 'cells': sorted(f'{s}-{m}' for s, m in runs), 'files': sorted({v[0] for v in runs.values()}), 'modes': {}}
for mode in ('S0', 'A', 'B', 'C'):
    rs = [r for (s, m), (_, r) in runs.items() if m == mode]
    seeds = sorted(r['seed'] for r in rs)
    res = {'seeds': seeds, 'blocks': {}, 'year10': {}, 'audits': {}}
    for b, idx in BLOCKS.items():
        res['blocks'][b] = {k: round(statistics.mean(statistics.mean(r['series'][i][k] for i in idx) for r in rs), 2) for k in METRICS}
    for k in ('strongRanks', 'weakRanks'):
        res['year1'] = res.get('year1', {}); res['year1'][k] = round(statistics.mean(statistics.mean(r['series'][0][k]) for r in rs), 2)
        res['year10'][k] = round(statistics.mean(statistics.mean(r['series'][9][k]) for r in rs), 2)
    for k in ('weakSkillRank', 'weakControlRank'):
        res['year10'][k] = round(statistics.mean(r['series'][9][k] for r in rs), 2)
    for lane in ('control', 'swap', 'weakSkill'):
        tot = [r['audits'][lane]['totals'] for r in rs]
        res['audits'][lane] = {'legalAllYears': all(r['audits'][lane]['legal'] for r in rs),
                               **{k: round(statistics.mean(t[k] for t in tot), 1) for k in ('trades', 'cuts', 'fa')}}
    out['modes'][mode] = res
json.dump(out, open(sys.argv[1], 'w'), indent=1, sort_keys=True)
for m, r in out['modes'].items():
    print(m, r['seeds'], {b: (v['startPremium'], v['weakSkillDelta']) for b, v in r['blocks'].items()}, r['year10'], r['audits']['control'])
