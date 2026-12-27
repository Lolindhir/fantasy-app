"""Export the frozen CP8.22 research scenario; not a production publisher.
Run from repository root: python fantasy-management/league-economy/benchmark/cp8_22/export_sandbox.py
"""
import gzip
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / 'cp8_20'
ROOT = HERE.parents[3]
sys.argv = ['export', str(OLD / 'workspace_input.json')]
ns = {}
exec((OLD / 'cp8_20_real_model.py').read_text().split('# Input parity')[0], ns)
D = ns['D']
ns['dpct'] = lambda r, n: .0025 if r is None else .003 + .017 * max(0, 1-(r-1)/(n-1))**3.5
prices = ns['priced_players'](2027)
with gzip.open(HERE / 'cp8_22_live_top25.json.gz') as f:
    result = json.load(f)
s = result['scenarios']['2027']
s26 = result['scenarios']['2026']
teams26 = {t['id']: t for t in s26['teams']}
assert {t['id'] for t in s['teams']} == set(teams26)
old_ownership = {p['id']: (t['id'],p['tenure']) for t in D['teams'] for p in t['roster']}
owned = {p['id']: (t['id'],p) for t in s['teams'] for p in t['rows']}
players = []
for p in D['players']:
    i = p['id']
    q = prices[i]
    owner, row = owned.get(i, (None, {}))
    prior, tenure = old_ownership.get(i, (None, 0))
    if row:
        assert q['price'] == row['price'] and q['performance'] == row['performance']
    if q['age'] is None and not row:
        continue  # unknown experience/price: no falsely exact free-agent price
    players.append(dict(id=i, name=p['name'], pos=p['pos'], current=p['salary'],
                        old=p['projected'], price=q['price'], performance=q['performance'],
                        floor=q['floor'], fixed=q['fixed'], term=q['term'], age=q['age'],
                        reason=q['reason'], owner=owner, ir=row.get('reserve',False),
                        taxi=row.get('taxi',False), tenure=tenure if prior==owner else 0,
                        tenureAssumed=bool(owner is not None and prior!=owner)))
assert sum(x['owner'] is not None for x in players)==206
teams = [dict(id=t['id'], name=t['team'], projected=t['oldProjected'],
              current=t['oldCurrent'], payroll=t['payroll'],
              reform2026Payroll=teams26[t['id']]['payroll'],
              startDebt=max(0, teams26[t['id']]['payroll']-s26['cap']),
              cuts=[r['id'] for r in t['outlook']['cuts']]) for t in s['teams']]
# Dollar anchors in CP8.22: observed 2026 cap as preceding-year anchor.
anchor = D['cap']
draft = [[ns['rnd'](anchor*(.65*ns['dpct'](i,42)+.35*ns['dpct'](j or None,262))) for j in range(263)] for i in range(1,43)]
# NFL draft length varies by year; 262 is an illustrative grid, not a 2027 fact.
out = dict(snapshot='2026-12-26', week=D['week'], year=2027, source=result['source'],
           oldCurrentCap=D['cap'], oldCap=D['capProjected'], cap=s['cap'],
           reform2026Cap=s26['cap'],
           rookieAnchor=anchor, rookieNflGrid=262, draft=draft, teams=teams,
           omittedUnknown=len(D['players'])-len(players), players=players)
target = ROOT / 'public/salary-reform/snapshot.json'
target.parent.mkdir(parents=True,exist_ok=True)
target.write_text(json.dumps(out,ensure_ascii=False,separators=(',',':'))+'\n')
print(f'{len(players)} players, {out["omittedUnknown"]} omitted, {target}')
