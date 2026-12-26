# CP8.7 Cap ganzjährig und Rookie-Vertrag nur für das Draft-Team

Issue #1344, Stand 23.12.2026. Reine Forschung, keine Ligaregel.

## Anlass

Robert hat am 23.12.2026 gefragt, was passiert, wenn der Cap nur an der Cap Deadline geprüft wird. Ein führendes Team könnte zur Deadline cutten, im FA-Draft wieder über den Cap gehen und in der Saison teure Spieler dazuholen. Außerdem könnten Rookies vom Waiver billig rotiert werden, statt die eigenen zu halten.

## Was die bisherige Simulation schon annahm (geprüft im Kernel)

- In-Season-Trades: Der Käufer muss nach dem Trade unter dem Cap liegen.
- FA-Adds nach der Deadline: Ein Add, der den Cap überschreitet, wird übersprungen.
- Die wöchentliche Waiver-Schicht aus CP8.2 hat Gehälter **nicht** berücksichtigt.

Die Ergebnisse von CP8.1 bis CP8.6 setzen also für Trades und FA-Adds schon einen ganzjährigen Cap voraus. Offen war nur der Waiver während der Saison.

## Methode

- `cp8_7_inseason_cap.mjs`: dieselbe Wochenschicht wie CP8.2 (gleiche Hashes, Verletzungen, Byes, Wahrnehmungsrauschen) auf den Kadern der CP8.1-Kontrollspur von System A, jetzt mit Gehalt je Spieler.
- Zwei Regeln: **deadline** (kein Check in der Saison, wie CP8.2) und **hard** (jeder Waiver-Claim muss das Team unter dem Cap lassen; der Manager nimmt dann den besten bezahlbaren Spieler).
- Ein geclaimter Spieler kostet seinen aktuellen Preis. Keine Predictions oder Ratings im Gehalt.
- Fokusteam: aktiv und gut (12 Checks, hohe Entscheidungsqualität) gegen passiv und durchschnittlich (3 Checks). Gegner identisch (Durchschnitt, 6 Checks). Mittel über alle sechs Fokusteams, 5 Seeds, 10 Saisons.
- Rookie-Bindung: neue Kernel-Varianten `A-bind` und `A-40-bind` (Rookie-Vertrag nur beim Draft; wer einen Rookie später verpflichtet, zahlt das normale Gehalt), 5 Seeds, 10 Saisons. Zusätzlich in der Wochenschicht: Gehalt der geclaimten Rookies im Folgejahr als Rookie-Vertrag (125 %) gegen normales Leistungsgehalt.

## Ergebnisse

| | Cap nur an der Deadline | Cap ganzjährig |
|---|---|---|
| Teams am Saisonende über dem Cap (von 6) | 5,8 | 0 |
| Aktives Team, höchste Überschreitung in der Saison | +87 % des Caps | 0 |
| Vorsprung aktives Team (Punkte pro Spiel vor dem Schnitt) | +18,1 | +9,4 |
| Rückstand passives Team | −4,5 | −0,6 |
| Aktivitätsvorteil (aktiv minus passiv) je Seed | 19,9 bis 24,5 | 7,6 bis 11,4 |
| Claims aktives Team pro Saison | 24,0 | 23,6 |
| Wert der Claims aktives Team | 204 | 96 |
| davon Rookie-Claims | 0,8 | 8,5 |

- Mit Cap nur an der Deadline läuft praktisch jedes Team in der Saison über den Cap. Ein sehr aktives Team kommt bis auf fast das Doppelte. Der Cap wäre in der Saison wirkungslos.
- Mit ganzjährigem Cap halbiert sich der Vorteil durch Waiver-Aktivität, in allen 5 Seeds. Aktive Teams claimen gleich oft, aber billigere Spieler.
- Genau dadurch verlagert sich die Rotation auf günstige Rookies (8,5 statt 0,8 Rookie-Claims pro Saison beim aktiven Team). Das ist Roberts Einwand.
- Rookie-Bindung: In der Offseason-Simulation sind `A-bind` und `A` identisch, dort werden Rookies außerhalb des Drafts nie mit Rookie-Vertrag verpflichtet. In der Wochenschicht kosten die geclaimten Rookies im Folgejahr als Rookie-Vertrag 3,1 % des Caps, mit normalem Gehalt 3,4 %. Im Mittel sind es also meist schwache Rookies, bei denen der Vertrag kaum etwas spart. Die Bindung schließt die Lücke für einzelne Breakouts, ihr messbarer Gesamteffekt ist aber klein.

## Bewertung

- **Cap ganzjährig: klare Empfehlung.** Ohne ihn ist der Cap in der Saison wirkungslos, und der Waiver-Aufwand zählt doppelt so viel. Das widerspricht „Strategie vor Zeitaufwand“ und „Super-Kader angreifbar“.
- **Rookie-Vertrag nur für das Draft-Team: kleine Klarstellung, Empfehlung mit geringem Gewicht.** Sie verhindert, dass ein Breakout vom Waiver drei Jahre billig bleibt. Messbar ist der Effekt im Mittel klein. Die Liga kann sie weglassen, wenn sie die Regel schlanker will.
- Zur Bindung an eigene Spieler: Das Modell belohnt langes Halten nur schwach. Der ganzjährige Cap macht schnelles Austauschen teurer, weil gute Spieler vom Waiver Gehalt kosten. Eine gezielte Belohnung für lange Haltedauer ist nicht getestet und wird nicht vorgeschlagen.

## Regelformulierung (Vorschlag)

- Der Cap gilt das ganze Jahr ab Veröffentlichung der neuen Gehälter. Jeder Add, Waiver-Claim und Trade muss das Team unter dem Cap lassen. An der Cap Deadline werden die neuen Gehälter wirksam.
- Ein Rookie-Vertrag entsteht nur durch den Rookie Draft und geht per Trade mit. Wird der Spieler gecuttet, endet der Rookie-Vertrag. Wer ihn danach verpflichtet, zahlt das normale Gehalt.
- Sleeper kann den Cap nicht sperren. Die App zeigt Summe, Cap und Raum je Team. Was bei einem Verstoß passiert (rückgängig machen, Frist), entscheidet die Liga.

## Grenzen

- Die Wochenschicht ist ein vereinfachtes Modell (14 Wochen, eine Saison, keine Trades in der Saison). Die Waiver-Effekte sind eine Obergrenze wie in CP8.2.
- Teams starten mit rund 87 % Cap-Auslastung. Mit mehr bewusst freigehaltenem Raum wäre der Unterschied kleiner.
- Ob ein Claim in der Saison sofort zählt oder erst bei Freigabe, ist nicht modelliert.

## Evidenz

- `cp8_7_inseason_cap.mjs`, Varianten `A-bind` und `A-40-bind` in `cp8_mechanics.mjs`
- `2026-12-23-cp8-7-cap-scope-aggregate.json`, `2026-12-23-cp8-7-cap-scope-runs.tar.gz`
- Reproduktion: `node cp8_7_inseason_cap.mjs SEED 10 A` für SEED 11, 29, 47, 83, 101; `node cp8_mechanics.mjs SEED 10 A-bind`.
- Kontrolle: `A` mit den neuen Hooks ist byte-identisch mit dem archivierten CP8.1-Lauf `A-s11.json`.
