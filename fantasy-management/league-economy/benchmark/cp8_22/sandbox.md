# Salary Reform – disposable discussion sandbox (#1344)

Standalone static asset, deliberately outside Angular routing, `public/data`, model registry, league metadata and all writers. Open `salary-reform/index.html` on the deployed site. No external requests apart from same-directory snapshot/CSS/JS; no persistence or Sleeper actions. Reload resets the scenario. Revert/remove this directory and the two CP8.22 support scripts to retire it.

Frozen CP8.22 data, roster snapshot 2026-12-26, finalized W15; compare actual 2026, old projected 2027, reform shadow 2027. Historical rookie contracts are a research transition assumption, not league approval. Start with zero debts. Tenure uses CP8.20 preceding snapshot and resets for changed owners; marked as assumption. Free agents with unknown experience excluded (305); exact prices of the remaining 589 are frozen, including 206 held players. Fictitious rookies use the observed 2026 anchor and an illustrative 262-pick NFL grid, and have no observed performance. No draft ownership, old-rule transaction legality, future pricing, actual market availability or NFL outcomes modeled. A simulated deadline is terminal per team (undo/reset to try again).

Reproduce from repository root:
```sh
python fantasy-management/league-economy/benchmark/cp8_22/export_sandbox.py
node fantasy-management/league-economy/benchmark/cp8_22/sandbox-check.cjs
python -m http.server 8000 --directory public
```
The checker is a research reproduction command, not part of the production CI test inventory. It verifies all six baseline cap usage/current/old/new/payroll + auto-cut lists, trade contract preservation, cut floor, marginal repeat debts, deadline and draft. Visual browser QA still required. No operational architecture or Handbook changes; standalone identity text rather than Angular player cards is an intentional isolation choice.
