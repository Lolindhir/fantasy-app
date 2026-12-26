"""CP8.11 what-if: dead cap on the real cuts of the 2026 season (Issue #1344).

Read-only research. Applies the proposed cut rule to the actual 2026 League transactions:
dead cap = 50 / 30 / 15 / 5 % of the player's salary at the time of the cut, by the number of
Cap Deadlines the player survived on the cutting team. Trades are no cuts and cost nothing.

Inputs (pinned git revision, argv[1], default origin/main):
  data-derived/league-transactions/nfl-reise/<2024..2026>.json  (adds, drops, trades)
  data-derived/league-drafts/nfl-reise/<2024..2026>.json        (draft acquisitions)
  data-derived/player-valuation/nfl-reise/2026/week-NN.json      (salary in effect at the cut)
  public/data/League.json                                        (team names)

Assumptions (stated in the report):
  - Cap Deadlines 2025-06-30 and 2026-06-30 (2026 from data-meta; 2025 assumed on the same date).
  - Salary at the cut = today's salary-v1 value of the weekly snapshot before the cut week
    (week-00 for offseason cuts); under the new system the annual salary would differ.
  - A cut before the 2026 deadline counts at the 2026 deadline, a later cut at the 2027 deadline.
  - Players without a recorded acquisition on that team came from the 2024 startup draft.
"""
import json, subprocess, sys
from collections import defaultdict
from datetime import datetime, timezone

REV = sys.argv[1] if len(sys.argv) > 1 else 'origin/main'
OUT = sys.argv[2] if len(sys.argv) > 2 else None


def show(path):
    return json.loads(subprocess.check_output(['git', 'show', f'{REV}:{path}']))


def iso_ms(s):
    s = s.replace('Z', '')
    if '.' in s:
        s = s[:s.index('.') + 7]
    return int(datetime.fromisoformat(s).replace(tzinfo=timezone.utc).timestamp() * 1000)


DEADLINES = [iso_ms('2025-06-30T23:59:59'), iso_ms('2026-06-30T23:59:59')]
RATE = [0.50, 0.30, 0.15, 0.05]

teams = {t['TeamID']: t['Team'] for t in show('public/data/League.json')['Teams']}
names = {}
acq = defaultdict(list)  # (pid, roster) -> [ms]
drops = []
for y in (2024, 2025, 2026):
    T = show(f'data-derived/league-transactions/nfl-reise/{y}.json')
    for pid, ref in (T.get('PlayerRefs') or {}).items():
        names.setdefault(pid, f"{ref.get('Name')} ({ref.get('Position')})")
    for t in T['Transactions']:
        if t['Status'] != 'complete':
            continue
        at = t['EffectiveAt']
        for pid, r in (t.get('Adds') or {}).items():
            acq[(pid, r)].append(at)
        if t['Type'] == 'trade' or y != 2026:
            continue
        for pid, r in (t.get('Drops') or {}).items():
            drops.append({'pid': pid, 'roster': r, 'at': at, 'week': t.get('LeagueWeek'), 'date': t['CreatedDate'], 'type': t['Type']})
    D = show(f'data-derived/league-drafts/nfl-reise/{y}.json')
    for pid, ref in (D.get('PlayerRefs') or {}).items():
        names.setdefault(pid, f"{ref.get('Name')} ({ref.get('Position')})")
    for d in D['Drafts']:
        if d.get('Status') != 'Complete' or not d.get('DraftStartTimeUtc'):
            continue
        at = iso_ms(d['DraftStartTimeUtc'])
        for p in d['Picks']:
            if p.get('PlayerID'):
                acq[(p['PlayerID'], p['CurrentOwnerRosterID'])].append(at)
                names.setdefault(p['PlayerID'], p.get('PlayerName'))

pv = {}
def salary(pid, week):
    w = 0 if not week else min(max(week - 1, 0), 15)
    if w not in pv:
        pv[w] = {p['PlayerID']: p.get('Salary') or 0 for p in show(f'data-derived/player-valuation/nfl-reise/2026/week-{w:02d}.json')['Players']}
    return pv[w].get(pid, 0), w

cap = show('data-derived/player-valuation/nfl-reise/2026/week-15.json')['League']
rows = []
for c in drops:
    prior = [a for a in acq[(c['pid'], c['roster'])] if a < c['at']]
    since = max(prior) if prior else iso_ms('2024-08-27T18:02:38')
    survived = sum(1 for dl in DEADLINES if since < dl < c['at'])
    sal, w = salary(c['pid'], c['week'])
    rate = RATE[min(survived, 3)]
    rows.append({**c, 'team': teams[c['roster']], 'name': names.get(c['pid'], c['pid']), 'salary': sal, 'pvWeek': w,
                 'survived': survived, 'rate': rate, 'dead': round(sal * rate), 'counts': 2026 if c['at'] < DEADLINES[1] else 2027,
                 'acqKnown': bool(prior)})

agg = defaultdict(lambda: {'cuts': 0, 'dead': 0, 'cuts50': 0})
for r in rows:
    a = agg[(r['team'], r['counts'])]
    a['cuts'] += 1; a['dead'] += r['dead']; a['cuts50'] += r['rate'] == 0.5
res = {'revision': subprocess.check_output(['git', 'rev-parse', REV]).decode().strip(), 'cap2026': cap['SalaryCap'],
       'capProjected2027': cap['SalaryCapProjected'],
       'teams': [{'team': k[0], 'countsAtDeadline': k[1], **v} for k, v in sorted(agg.items())], 'cuts': sorted(rows, key=lambda r: -r['dead'])}
txt = json.dumps(res, indent=1, ensure_ascii=False)
if OUT:
    open(OUT, 'w').write(txt + '\n')
for t in res['teams']:
    print(t['team'], t['countsAtDeadline'], t['cuts'], t['cuts50'], round(t['dead'] / 1e6, 1), f"{t['dead'] / (cap['SalaryCap'] if t['countsAtDeadline'] == 2026 else cap['SalaryCapProjected']):.1%}")
for r in res['cuts'][:25]:
    print(r['team'], r['name'], r['date'], r['survived'], round(r['salary'] / 1e6, 1), round(r['dead'] / 1e6, 1), r['counts'], r['acqKnown'])
