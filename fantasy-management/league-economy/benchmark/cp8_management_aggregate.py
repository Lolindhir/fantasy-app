#!/usr/bin/env python3
"""Aggregate CP8.2 management factorial runs (Issue #1344). Usage: cp8_management_aggregate.py OUT.json RUN.json...

Long-term layer: skill = start-premium-adjusted points-per-game advantage of the focus team with sustained good
off-season decisions; skillStop5 = same team that reverts to average decisions after 2031 (persistence test).
In-season layer (same points units): cell gap = focus team minus mean of the other five, averaged over all six
focus teams so roster strength cancels. Effects relative to avg-low: quality, activity, both; absence cost.
"""
import json, sys, statistics as st
out, files = sys.argv[1], sys.argv[2:]
runs = [json.load(open(f)) for f in files]
mean = lambda xs: round(st.mean(xs), 3) if xs else None
res = {'schema': 'cp8-management-aggregate-v1', 'runs': len(runs), 'systems': {}}
for v in sorted({r['variant'] for r in runs}):
    rs = [r for r in runs if r['variant'] == v]
    lt = lambda key, lo, hi: [mean([y[key] for y in r['longTerm'] if lo <= y['year'] <= hi]) for r in rs]
    sys_ = {'seeds': sorted(r['seed'] for r in rs),
            'longTerm': {'skill2027_31': mean(lt('skill', 2027, 2031)), 'skill2032_36': mean(lt('skill', 2032, 2036)),
                         'skillStop5_2032_36': mean(lt('skillStop5', 2032, 2036)), 'spread2027_36': mean(lt('spread', 2027, 2036))}}
    lts = sys_['longTerm']
    lts['persistenceShare'] = round(lts['skillStop5_2032_36'] / lts['skill2032_36'], 3) if lts['skill2032_36'] else None
    for opp in ('identical', 'hetero'):
        cells = {}
        for r in rs:
            for y in r['inSeason']:
                if y['opponents'] != opp: continue
                for c, val in y['cells'].items(): cells.setdefault(c, {'gap': [], 'claims': [], 'rank': []}); cells[c]['gap'].append(val['gap']); cells[c]['claims'].append(val['claims']); cells[c]['rank'].append(val['rank'])
        g = {c: mean(x['gap']) for c, x in cells.items()}
        # sign robustness of the quality and activity effects per seed (mean over seasons)
        def seedEffect(a, b):
            pos = 0
            for r in rs:
                ys = [y for y in r['inSeason'] if y['opponents'] == opp]
                if st.mean(y['cells'][a]['gap'] - y['cells'][b]['gap'] for y in ys) > 0: pos += 1
            return f'{pos}/{len(rs)}'
        sys_[opp] = {'cellGap': g, 'cellRank': {c: mean(x['rank']) for c, x in cells.items()}, 'claims': {c: mean(x['claims']) for c, x in cells.items()},
                     'effects': {'quality': round(g['high-low'] - g['avg-low'], 3), 'activity': round(g['avg-high'] - g['avg-low'], 3),
                                 'activityGivenHighQuality': round(g['high-high'] - g['high-low'], 3), 'both': round(g['high-high'] - g['avg-low'], 3),
                                 'absenceCostHighQuality': round(g['high-high'] - g['high-absent'], 3), 'absenceCostAvgQuality': round(g['avg-high'] - g['avg-absent'], 3)},
                     'seedsPositive': {'quality': seedEffect('high-low', 'avg-low'), 'activity': seedEffect('avg-high', 'avg-low'), 'activityGivenHighQuality': seedEffect('high-high', 'high-low')}}
    res['systems'][v] = sys_
json.dump(res, open(out, 'w'), indent=1)
for v, s in res['systems'].items():
    print(v, s['longTerm'], s['identical']['effects'], s['identical']['seedsPositive'], s['hetero']['effects'])
