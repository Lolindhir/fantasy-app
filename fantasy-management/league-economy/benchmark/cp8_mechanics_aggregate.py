#!/usr/bin/env python3
"""Aggregate CP8.1 mechanic-isolation runs (Issue #1344). Usage: cp8_mechanics_aggregate.py RUNDIR OUT.json"""
import json, sys, glob, os, statistics as st
rundir, out = sys.argv[1], sys.argv[2]
runs = {}
for f in sorted(glob.glob(os.path.join(rundir, '*.json'))):
    d = json.load(open(f)); runs.setdefault(d['variant'], {})[d['seed']] = d
def m(x): x = [v for v in x if v is not None]; return round(st.mean(x), 3) if x else None
def block(series, key, lo, hi): return m([s[key] for s in series if lo <= s['year'] <= hi])
res = {}
base = 'A'
for v, seeds in runs.items():
    per = {}
    for s, d in seeds.items():
        se, ec = d['series'], d['economy']
        per[s] = {
            'legal': all(d['legal'].values()) and all(e['legal'] for e in ec),
            'startPremium_y1_5': block(se, 'startPremium', 2027, 2031), 'startPremium_y6_10': block(se, 'startPremium', 2032, 2036),
            'skillDelta_y1_5': block(se, 'skillDelta', 2027, 2031), 'skillDelta_y6_10': block(se, 'skillDelta', 2032, 2036),
            'weakSkillRank_y6_10': block(se, 'weakSkillRank', 2032, 2036), 'weakControlRank_y6_10': block(se, 'weakControlRank', 2032, 2036),
            'strongControlRank_y6_10': block(se, 'strongControlRank', 2032, 2036),
            **{k: m([e[k] for e in ec[1:]]) for k in ['capCuts','capacityCuts','exitCuts','trades','fa','deadNow','avgRegular','spread','leaderMargin','rankPersistence','topRepeat','capUsage']},
            'tenure3Share_end': ec[-1]['tenure3Share'], 'tenure5Share_end': ec[-1]['tenure5Share'], 'draftedKeptShare_end': ec[-1]['draftedKeptShare'],
        }
    keys = next(iter(per.values())).keys()
    res[v] = {'seeds': sorted(per), 'config': next(iter(seeds.values()))['config'], 'allLegal': all(p['legal'] for p in per.values()),
              'mean': {k: m([p[k] for p in per.values()]) for k in keys if k != 'legal'}, 'perSeed': per}
# Paired sign consistency against A per seed.
for v in res:
    if v == base or base not in res: continue
    sign = {}
    for k in ['startPremium_y1_5','startPremium_y6_10','skillDelta_y1_5','skillDelta_y6_10','capCuts','fa','tenure3Share_end','rankPersistence']:
        diffs = [res[v]['perSeed'][s][k] - res[base]['perSeed'][s][k] for s in res[v]['perSeed'] if s in res[base]['perSeed'] and res[v]['perSeed'][s][k] is not None and res[base]['perSeed'][s][k] is not None]
        sign[k] = {'meanDiff': m(diffs), 'pos': sum(d > 0 for d in diffs), 'neg': sum(d < 0 for d in diffs), 'n': len(diffs)}
    res[v]['vsA'] = sign
json.dump({'schema': 'cp8-mechanics-aggregate-v1', 'variants': res}, open(out, 'w'), indent=1)
print(f"{'variant':10} legal sp1-5 sp6-10 sk1-5 sk6-10 capC capaC FA trade reg ten3 drKept persist spread")
for v, r in res.items():
    a = r['mean']; print(f"{v:10} {str(r['allLegal'])[0]} {a['startPremium_y1_5']:6} {a['startPremium_y6_10']:6} {a['skillDelta_y1_5']:6} {a['skillDelta_y6_10']:6} {a['capCuts']:5} {a['capacityCuts']:5} {a['fa']:5} {a['trades']:5} {a['avgRegular']:5} {a['tenure3Share_end']} {a['draftedKeptShare_end']} {a['rankPersistence']} {a['spread']}")
