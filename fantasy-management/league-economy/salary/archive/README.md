# Archiv: konsolidierte Salary-Forschungs-PRs (#1511, #1567)

> Stand: 23.12.2026 · **Research-Archiv, keine Ligaregel** · Owner: [Issue #1344](https://github.com/Lolindhir/fantasy-app/issues/1344), zentraler Forschungs-PR [#1576](https://github.com/Lolindhir/fantasy-app/pull/1576).

Die beiden älteren Draft-PRs wurden in den zentralen Forschungsstand von #1344/#1576 überführt. Jede Datei, die die PRs gegenüber `main` hinzugefügt oder geändert haben, liegt hier **byte-identisch** (Git-Blob-SHA geprüft) unter ihrem ursprünglichen relativen Pfad unterhalb von `salary/`. Zusätzlich ist der PR-Text als `PR-BODY.md` gesichert (die PRs hatten keine Kommentare und keine Reviews, Stand 23.12.2026).

Die Quell-Branches werden **nicht gelöscht**. Die vollständige Commit-Historie (Zwischenstände, z. B. die ersetzten Pilotzahlen in #1511) bleibt dort erhalten.

## Provenienz

| PR | Titel | Branch | Head-SHA | Datei | Blob-SHA |
|---|---|---|---|---|---|
| #1511 | CP6f – dynamische Fünfjahres-Zielökonomie mit virtuellem Expansionstest | `research/cp6f-equilibrium-expansion-20261116` | `b78c111b1a9dbe217be8a3308b19c79e110b298b` | `README.md` | `93e9c4330df03cde786111a34b8c68aeb8309561` |
| | | | | `analyses/2026-11-16-cp6f-5y-summary.json` | `e3e6d26d5ee1c1bfbe2911f0427f06cab0290bb5` |
| | | | | `analyses/2026-11-16-cp6f-dynamisches-zielmodell-expansion.md` | `300c53894f299042fc1207a31f570a065547aed3` |
| | | | | `simulation/cp6f_equilibrium.mjs` | `6c4a9b3f3db436760c7386376dcb46f41eec2e14` |
| #1567 | CP6i – 40er-Kader, vollständige Salary-Anrechnung und Starterindex-Stresstest | `research/1344-cp6i-full-salary-starter-ceiling-20261119` | `5c50ed8fcb2487ac8e6e1c0f72de263c91f2967c` | `README.md` | `0f811a775e8ae3ffd4365cbdf2db2e5f8be75d2f` |
| | | | | `analyses/2026-11-19-cp6i-full-salary-starter-ceiling-metrics.json` | `f80039f2a5d1ce874396d73a49dc0a6af91cded2` |
| | | | | `analyses/2026-11-19-cp6i-full-salary-starter-ceiling.md` | `d1b41368a00c916bf16a853abbdfd74f12c9c799` |
| | | | | `simulation/cp6i_starter_ceiling.mjs` | `438ce6b32ffbbb60d91818e32b950bbb5f8d83a9` |

Prüfung: `git hash-object <archivdatei>` ergibt für alle acht Dateien exakt die oben genannte Blob-SHA, die die GitHub-API für die PR-Dateien liefert.

## Ausführbarkeit

Die archivierten Skripte importieren Eingaben relativ zu ihrem ursprünglichen Ort. Für eine Reproduktion den jeweiligen Head-SHA auschecken und dort ausführen; die Archivkopie ist Evidenz, kein lauffähiger Zweitpfad.

## Eindeutige Evidenz und offene Widersprüche

**#1511 (CP6f/CP6g):**
- 15 interne Fünfjahresläufe (3 Seeds × Cap-Faktor 0,90/0,85/0,80/0,75/0,70) mit 6×30er-Kadern, Top-20-Anrechnung, ohne Dead Cap; alle cap- und slot-konform. Median relative Stärke eines virtuellen Expansionsteams 89,2 / 86,7 / 91,2 / 90,5 / 91,8 %.
- **Offener Widerspruch:** Der parallele CP6g-Explorationsprototyp fand bei 0,75/0,70 **0/6** cap-konforme Vierer-Expansionen (andere Annahmen: 50 undrafted Rookies pro Jahr, vorausschauender Draftplaner). Die Divergenz ist nicht aufgelöst. Folge für die Synthese: CP6f/CP6g begründen **keinen** Cap-Faktor unter 0,90. Der finale Vergleich (CP8) rechnet den Cap-Faktor mit identischen Eingaben neu, statt diese Zahlen zu übernehmen.

**#1567 (CP6i, Variante „Full Salary Starter Ceiling“):**
- Zweite, parallel entstandene Ausarbeitung von CP6i. Der zentrale Branch enthält unter gleichem Skriptnamen eine **andere** Fassung (`salary/simulation/cp6i_starter_ceiling.mjs`, Blob `72677903…`, 58 Zeilen, mit Bericht `2026-11-19-cp6i-starter-ceiling-40er-full-salary.md`); die Archivfassung hat 196 Zeilen. Beide bleiben getrennt erhalten, keine wird überschrieben.
- Eindeutige Zahlen: 2026 Ist-Salary bei Faktor 1,00 Cap 475.170.701 $, erreichter 13er-Starterindex 274,670 (Obergrenze 275,257); historischer Oktober-Preisproxy Cap 489,862 Mio. $, Index 268,199 (Obergrenze 269,135); 40er-Bank mit preisminimaler Besetzung Index 266,700, Bankkosten 31,182 Mio. $.
- Diese Werte sind **Obergrenzen für ein einzelnes Team** in einer statischen Preiswelt, keine Mehrjahres- oder Titelaussage.

Beide PRs werden nach dieser Archivierung mit Verweis hierher geschlossen.
