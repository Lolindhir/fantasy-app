#!/usr/bin/env python3
"""CP8.4 transition simulation 2027 for the six real teams (Issue #1344). Research only, no league rule.

Inputs (a dated snapshot of the published App data on main, passed as a directory):
  League.json, Players.json, TeamCapOutlook.json, past_seasons Drafts_2025/2026.json, data-source/nfl/draft/2025|2026.json.
2027 salaries use the three seasons 2024, 2025 and 2026; the 2026 season is not finished, so every 2027 number is
provisional (as of the snapshot's final scored week). Salary never uses predictions or player ratings.

Systems:
  S0      today's rule: salary-v1 (3-season floor), top-20 counting, cap = top120 x 0.9 / 6 (reproduces SalaryProjected exactly).
  A       dynamic salary: performance x positional criticality (frozen CP6r curves), experience minimum from the
          previous cap with sliding 50 % rule, full counting of every held player, cap = top120 x 0.9 / 6.
Transition variants for young players under A:
  T1 retro   players in NFL years 1-3 in 2027 get a rookie contract from their real draft signals
             (65 % fantasy rookie draft, 35 % NFL draft among QB/RB/WR/TE), 100/125/150 % by contract year.
  T2 perf    only the 2027 rookie class (not yet drafted, not in the snapshot) gets rookie contracts; everyone else
             is priced by performance from 2027.
Usage: cp8_transition.py SNAPSHOTDIR OUT.json
"""
import json, sys, re, unicodedata
snap, out = sys.argv[1], sys.argv[2]
J = lambda f: json.load(open(f'{snap}/{f}'))
L, P, TCO = J('League.json'), J('Players.json'), J('TeamCapOutlook.json')
rnd = lambda x: int(x + 0.5) if x >= 0 else -int(-x + 0.5)
CREF = 8.4417
CURVES = {'QB': [7.78,6.28,4.99,4.48,4.08,3.27,2.7,2.08,1.7,1.54,1.12,.58],
 'RB': [11.56,7.95,7.23,6.77,5.67,5.12,4.3,3.94,3.42,3.07,2.76,2.61,2.29,2.15,1.9,1.39,.99,.94,.66,.41,.1,.01],
 'WR': [10.61,8.85,6.64,6,5.32,4.65,3.76,3.48,3.01,2.81,2.75,2.58,2.4,2.35,2.07,1.77,1.51,1.37,1.23,1.19,1.02,.62,.56,.45,.41,.29,.12,.05,.05,.04],
 'TE': [6.79,4.75,4.41,3.28,2.88,2.52,1.76,1.57,1.26,.92,.58,.37], 'K': [2.1,1.35,1.11,.69,.24,.11]}
def pct_min(year): return .0025 if year <= 1 else .003 if year == 2 else .0035 if year == 3 else .004 if year == 4 else .0045 if year <= 7 else .005
def dpct(rank, n): return .0025 if rank is None else .003 + .032 * max(0, 1 - (rank - 1) / (n - 1)) ** 3.5
def perf(d): return .5 * d['AvgPotentialGame'] + .5 * d['AvgGame'] if d else 0.0
def perf3(h):
    m = max([0] + h)
    if not m: return 0.0
    b = len(h) - 1 - h[::-1].index(m); fl = m * [.17, .33, .5][b]
    return sum(max(0, x, fl) for x in h) / 3
def v1(h):
    if h[-1] == 0 and h[-2] == 0: return 0
    q = perf3(h) / 20
    return rnd(5e7 * (1 + 2 * (q - 1) if q > 1 else max(0, q) ** 2))
def norm(s): s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower(); s = re.sub(r'\b(jr|sr|ii|iii|iv|v)\b', '', s); return re.sub(r'[^a-z]', '', s)

players = {}
for p in P:
    ph = p['PointHistory']
    h = [perf(ph.get('SeasonMinus2')), perf(ph.get('SeasonMinus1')), .5 * p['FantasyPointsAvgPotentialGame'] + .5 * p['FantasyPointsAvgGame']]
    players[p['ID']] = {'id': p['ID'], 'name': p['Name'], 'pos': p['Position'], 'year27': p['Year'] + 1, 'h': h, 'p3': perf3(h),
                        'active': True, 'nflTeam': p['TeamID'], 's0': v1(h), 'published': p['SalaryProjected']}
parity = sum(1 for p in P if abs(players[p['ID']]['s0'] - p['SalaryProjected']) <= 2)
assert parity == len(P), f'salary-v1 parity {parity}/{len(P)}'

# Draft signals for players in NFL years 1-3 in 2027 (draft classes 2025 and 2026; the 2027 class is unknown).
fant = {}
for y in (2025, 2026):
    for d in J(f'Drafts_{y}.json') if isinstance(J(f'Drafts_{y}.json'), list) else [J(f'Drafts_{y}.json')]:
        if d['DraftType'] == 'Rookie':
            for pk in d['Picks']:
                if pk.get('PlayerID'): fant[pk['PlayerID']] = (y, pk['OverallPick'], len(d['Picks']))
nfl = {}
for y in (2025, 2026):
    picks = [x for x in J(f'nfldraft_{y}.json')['Picks'] if x['Position'] in ('QB', 'RB', 'WR', 'TE')]
    picks.sort(key=lambda x: x['OverallPick'])
    for i, x in enumerate(picks): nfl.setdefault((y, norm(x['PlayerName'])), (i + 1, len(picks), x['Position']))
match = {'fantasy': 0, 'nfl': 0, 'nflUnmatched': []}
for p in players.values():
    p['rookieSignal'] = None
    cls = 2027 - p['year27'] + 1  # NFL entry season
    if p['year27'] <= 3 and cls in (2025, 2026):
        f = fant.get(p['id']); n = nfl.get((cls, norm(p['name'])))
        if f and f[0] != cls: f = None
        match['fantasy'] += bool(f); match['nfl'] += bool(n)
        if not n and f: match['nflUnmatched'].append(p['name'])
        p['rookieSignal'] = {'class': cls, 'fantasyPick': f[1] if f else None, 'nFantasy': f[2] if f else 30,
                             'nflRank': n[0] if n else None, 'nNfl': n[1] if n else None}

prevCap = TCO['SalaryCap']  # 2026 cap: the cap basis for 2027 minimums and rookie contracts
def dynamic(variant):
    ranks = {}
    for pos in CURVES:
        ps = sorted([p for p in players.values() if p['active'] and p['pos'] == pos], key=lambda p: (-p['p3'], p['id']))
        for i, p in enumerate(ps): ranks[p['id']] = .75 + .5 * min((CURVES[pos][i] if i < len(CURVES[pos]) else 0) / CREF, 1)
    price = {}
    for p in players.values():
        if not p['active']: price[p['id']] = 0; continue
        mn = rnd(prevCap * pct_min(p['year27']))
        rs = p['rookieSignal']
        if variant == 'T1' and rs:
            nN = rs['nNfl'] or max((v[1] for k, v in nfl.items() if k[0] == rs['class']), default=80)
            base = prevCap * (.65 * dpct(rs['fantasyPick'], rs['nFantasy']) + .35 * dpct(rs['nflRank'], nN))
            price[p['id']] = max(mn, rnd(base * {1: 1, 2: 1.25, 3: 1.5}[p['year27']]))
        else:
            q = p['p3'] * ranks.get(p['id'], .75) / 20
            Pp = rnd(5e7 * (q ** 1.5 if q <= 1 else 1 + (q - 1) * 1.5))
            price[p['id']] = max(Pp, rnd(mn + .5 * Pp))
    return price
def cap_from(price, factor=.9): return rnd(sum(sorted(price.values(), reverse=True)[:120]) * factor / 6)

S0price = {k: p['s0'] for k, p in players.items()}
AT1, AT2 = dynamic('T1'), dynamic('T2')
# (price, counted players or None = all held, cap factor)
systems = {'S0': (S0price, 20, .9), 'A-T1': (AT1, None, .9), 'A-T2': (AT2, None, .9), 'A-T1-top30': (AT1, 30, .9),
           'A-T1-top25': (AT1, 25, .9), 'A-T1-f1.0': (AT1, None, 1.0), 'A-T1-f1.2': (AT1, None, 1.2),
           'S0-full': (S0price, None, .9), 'S0-full-f1.0': (S0price, None, 1.0), 'S0-full-f1.1': (S0price, None, 1.1), 'S0-full-f1.2': (S0price, None, 1.2),
           'A-T1-f1.1': (AT1, None, 1.1)}
caps = {k: cap_from(v[0], v[2]) for k, v in systems.items()}
SLOTS = {'QB': 2, 'RB': 2, 'WR': 2, 'TE': 2, 'K': 1}
def starter_index(ids):
    # 13-starter lineup by three-season performance (the published salary signal, not a prediction).
    ps = sorted((players[i] for i in ids), key=lambda p: (-p['p3'], p['id'])); used = set(); tot = 0
    for pos, k in SLOTS.items():
        for p in [p for p in ps if p['pos'] == pos][:k]: used.add(p['id']); tot += p['p3']
    for p in [p for p in ps if p['pos'] in ('RB', 'WR', 'TE') and p['id'] not in used][:4]: tot += p['p3']
    return tot
def comply(ids, price, n, cap):
    # Illustrative compliance: cut the player whose removal costs the least starter index per dollar saved,
    # never below one player per lineup slot. Not a rule and not a sanction: it shows the size of the adjustment.
    ids = list(ids); cuts = []
    def used(x): v = sorted((price[i] for i in x), reverse=True); return sum(v[:n]) if n else sum(v)
    while used(ids) > cap and len(ids) > 13:
        base = starter_index(ids); best = None
        for i in ids:
            rest = [x for x in ids if x != i]; save = used(ids) - used(rest)
            if save <= 0: continue
            cost = (base - starter_index(rest)) / save
            if best is None or cost < best[0] or (cost == best[0] and save > best[2]): best = (cost, i, save)
        if not best: break
        ids.remove(best[1]); cuts.append(best[1])
    return ids, cuts
teams = []
for t in L['Teams']:
    ids = [i for i in t['Roster'] if i in players]
    missing = [i for i in t['Roster'] if i not in players]
    row = {'teamId': t['TeamID'], 'team': t['Team'], 'held': len(t['Roster']), 'missingFromPlayers': missing, 'systems': {}}
    si0 = starter_index(ids)
    for name, (price, n, _) in systems.items():
        vals = sorted((price[i] for i in ids), reverse=True)
        used = sum(vals[:n]) if n else sum(vals)
        kept, cuts = comply(ids, price, n, caps[name])
        row['systems'][name] = {'cap': caps[name], 'used': used, 'room': caps[name] - used, 'usedPctOfCap': round(100 * used / caps[name], 1),
                                'complianceCuts': len(cuts), 'cutSalary': sum(price[i] for i in cuts), 'keptPlayers': len(kept),
                                'starterIndexBefore': round(si0, 2), 'starterIndexAfter': round(starter_index(kept), 2),
                                'cutNames': [players[i]['name'] for i in cuts], 'cutDepthP3': round(sum(players[i]['p3'] for i in cuts), 1),
                                'residualOverCap': max(0, (lambda v: sum(v[:n]) if n else sum(v))(sorted((price[i] for i in kept), reverse=True)) - caps[name]),
                                'top5': [(players[i]['name'], price[i]) for i in sorted(ids, key=lambda i: -price[i])[:5]]}
    teams.append(row)

# Biggest single-player salary changes S0 -> A-T1 among rostered players (windfall / burden candidates).
rostered = {i for t in L['Teams'] for i in t['Roster'] if i in players}
moves = sorted(((systems['A-T1'][0][i] - S0price[i], players[i]['name'], players[i]['pos'], players[i]['year27'], S0price[i], systems['A-T1'][0][i]) for i in rostered), key=lambda x: x[0])
# Financial axes of the real player trades (2025 and 2026) under 2027 salaries: for each side the counted cap usage of
# today's roster minus the counted usage if the trade were reversed (received players out, sent players back in).
# Positive = the trade burdens this team's cap (buyer burden), negative = relief (seller relief). Annual salary without
# dead cap creates no league-wide debt and no future repayment; those two axes only exist under retained salary (B).
roster = {t['TeamID']: [i for i in t['Roster'] if i in players] for t in L['Teams']}
def counted(ids, price, n): v = sorted((price[i] for i in ids if i in price), reverse=True); return sum(v[:n]) if n else sum(v)
trades = []
for f in ('Transactions_2025.json', 'Transactions.json'):
    for t in J(f):
        if t['Type'] != 'trade' or not t['Adds']: continue
        sides = []
        for rid in t['RosterIDs']:
            got = [i for i, r in t['Adds'].items() if r == rid and i in players]
            gave = [i for i, r in (t['Drops'] or {}).items() if r == rid and i in players]
            cur = roster.get(rid, []); rev = [i for i in cur if i not in got] + [i for i in gave if i not in cur]
            stillHeld = sum(1 for i in got if i in cur)
            sides.append({'team': rid, 'received': [players[i]['name'] for i in got], 'sent': [players[i]['name'] for i in gave], 'receivedStillHeld': stillHeld,
                          'capDelta': {k: counted(cur, v[0], v[1]) - counted(rev, v[0], v[1]) for k, v in systems.items() if k in ('S0', 'A-T1')},
                          'salaryIn': {k: sum(v[0][i] for i in got) - sum(v[0][i] for i in gave) for k, v in systems.items() if k in ('S0', 'A-T1')}})
        trades.append({'season': t['Season'], 'week': t.get('LeagueWeek', t['Week']), 'picks': len(t['DraftPicks'] or []), 'sides': sides})
res = {'schema': 'cp8-transition-v1', 'snapshot': {'season': L['Season'], 'asOfFinalScoredWeek': TCO['AsOfFinalScoredWeek'], 'cap2026': prevCap,
       'publishedCapProjected2027': TCO['SalaryCapProjected']}, 'salaryV1Parity': f'{parity}/{len(P)}', 'draftMatch': match, 'caps2027': caps,
       'teams': teams, 'trades': trades,
       'players': sorted(({'name': players[i]['name'], 'pos': players[i]['pos'], 'nflYear2027': players[i]['year27'], 'team': next(t['Team'] for t in L['Teams'] if i in t['Roster']),
                    'S0': S0price[i], 'A-T1': systems['A-T1'][0][i], 'A-T2': systems['A-T2'][0][i]} for i in rostered), key=lambda r: -r['A-T1']), 'largestDecreases': moves[:12], 'largestIncreases': moves[-12:][::-1],
       'note': 'Provisional: the 2026 season is not final; 2027 rookies, retirements and FA are unknown and excluded.'}
json.dump(res, open(out, 'w'), indent=1, ensure_ascii=False)
print('caps', caps, 'parity', res['salaryV1Parity'], 'draft', match['fantasy'], match['nfl'], match['nflUnmatched'][:10])
for r in teams:
    print(r['teamId'], f"{r['team'][:20]:20}", r['held'], ' | '.join(f"{k}: {v['usedPctOfCap']}% c{v['complianceCuts']} d{v['cutDepthP3']} r{round(v['residualOverCap']/1e6)} SI{round(v['starterIndexAfter']-v['starterIndexBefore'],1)}" for k, v in r['systems'].items()))
print('down', moves[:6]); print('up', moves[-6:])
