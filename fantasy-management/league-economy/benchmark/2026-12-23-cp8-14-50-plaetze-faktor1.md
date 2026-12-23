# CP8.14 Roberts Hauptvorschlag: 50 Plätze, Cap ohne Abschlag (Faktor 1,0)

Stand 23.12.2026, Issue #1344. Reine Forschung. Variante `A-50-f1.0` in `cp8_mechanics.mjs` ergänzt; `S0-50` über `cp8_14_s0_50.mjs`. 5 Seeds (11, 29, 47, 83, 101), 10 Saisons, Aggregat `2026-12-23-cp8-14-50-plaetze-faktor1-aggregate.json` (gleicher Aggregator wie CP8.1).

| System | Startvorsprung J1-5 | J6-10 | Management-Vorteil J1-5 | J6-10 | Kaderbindung 3+ Jahre | Cap-Cuts Liga/Jahr |
|---|---|---|---|---|---|---|
| S0 heute (30 Plätze) | 28,5 | 5,7 | 13,5 | 14,2 | 53 % | 0 |
| S0 mit 45 Plätzen | 13,3 | 1,4 | 4,7 | 13,6 | 68 % | 0 |
| S0 mit 50 Plätzen | 13,8 | −0,8 | 7,8 | 18,2 | 71 % | 0 |
| A, 45, Faktor 0,9 (bisheriger Vorschlag) | 12,0 | 1,3 | 6,2 | 10,9 | 67 % | 3,7 |
| A, 50, Faktor 0,9 | 12,1 | 3,5 | 6,4 | 12,0 | 69 % | 9,8 |
| **A, 50, Faktor 1,0 (Robert)** | **17,9** | 4,0 | 3,7 | **9,1** | 70 % | 4,4 |

Saison (Wochenschicht, `cp8_12_overage_penalty.mjs`, Variante A-50-f1.0): Vorteil eines sehr aktiven Managers heute (nur Deadline) 23,2, mit freiem Überzug und Dead Cap 10,8, mit Strafe 11,1 Punkte pro Spiel; schnelle Revisionen 0,85 bzw. 1,2.

## Befund

1. Robert-Paket: Starke Kader bleiben länger vorn als im bisherigen Vorschlag (17,9 statt 12,0), immer noch deutlich kürzer als heute (28,5). Der Management-Vorteil in den späten Jahren sinkt auf 9,1 (heute 14,2, bisher 10,9). Ursache ist der höhere Cap: Er erlaubt starken Teams, mehr Qualität zu halten, und nimmt dem Cap Wirkung.
2. Gegenüber „nur 50 Plätze mit heutigem Salary“ (S0-50) schneidet das Robert-Paket in den Nordstern-Zielen 1 bis 3 schlechter ab: S0-50 ist angreifbarer (13,8) und belohnt Management stärker (18,2). Das neue System bringt dann vor allem: Cap wirkt wirklich (volle Anrechnung, Ziel 4), Rookie-Verträge, Positionskritikalität, halbierter Waiver-Vorteil durch Dead Cap.
3. Den Waiver-Vorteil halbiert der Dead Cap auch hier (23 auf 11). Ob er auch mit heutigem Salary so wirkt, ist nicht gerechnet.

Offene Entscheidung (Robert): Hauptvorschlag so übernehmen, Faktor 0,9 beibehalten oder S0-50 plus Dead Cap prüfen.

## Entscheidung und Nachtrag Faktor 0,8 (23.12.2026)

Robert: 50 Plätze, Faktor 0,9 bleibt. Gegenprobe Faktor 0,8 (Variante `A-50-f0.8`, gleiche Seeds):

| System | Startvorsprung J1-5 | Management-Vorteil J6-10 | Cap-Cuts Liga/Jahr | belegte Plätze im Schnitt | gedraftete Rookies noch beim Draft-Team (Mittel) | Waiver-Vorteil |
|---|---|---|---|---|---|---|
| A, 50, Faktor 0,8 | 7,9 | 9,9 | 16,1 | 42,8 | 57 % | 10,7 |
| A, 50, Faktor 0,9 | 12,1 | 12,0 | 9,8 | 46,5 | 64 % | – |
| A, 50, Faktor 1,0 | 17,9 | 9,1 | 4,4 | 48,4 | 67 % | 10,8 |

Faktor 0,8 macht starke Kader angreifbarer, aber die Teams können die 50 Plätze nicht mehr füllen (rund 43 belegt), Rookies gehen deutlich häufiger (57 %) und Management zahlt sich weniger aus. 0,9 liegt bei allen drei Zielen in der Mitte und ist bei Management am besten.

## Nachtrag Faktor 0,95 (Cap etwa Top 18 je Team = 13 Starter plus 5 Backups, Wunsch Robert)

Gemessen mit Gehältern 2027: Top 16 je Team ohne Faktor entspricht 0,9 × Top 20 auf 0,8 % genau, Top 18 liegt 6,2 % höher (etwa Faktor 0,95), Faktor 1,0 entspricht Top 20.

| 50 Plätze, Faktor | Startvorsprung J1-5 | Management-Vorteil J6-10 | gedraftete Rookies beim Draft-Team | Cap-Cuts Liga/Jahr | Waiver-Vorteil |
|---|---|---|---|---|---|
| 0,9 (etwa Top 16) | 12,1 | 12,0 | 64 % | 9,8 | 10,0 |
| 0,95 (etwa Top 18) | 16,0 | 10,8 | 65 % | 7,1 | 10,6 |
| 1,0 (Top 20) | 17,9 | 9,1 | 67 % | 4,4 | 10,8 |

Fünf statt drei teure Backups bringen bei der Rookie-Bindung fast nichts (+1 Punkt), kosten aber Angreifbarkeit (16,0 statt 12,1) und Management-Vorteil (10,8 statt 12,0).
