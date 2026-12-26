# CP8.2 Management-Faktorial (Forschungsstand, keine Ligaregel)

Issue #1344, Research-Branch. Skripte: `benchmark/cp8_management.mjs` (Lauf), `benchmark/cp8_management_aggregate.py` (Auswertung).
Läufe: 4 Systeme (S0, S0-45, A, B) × 5 Seeds (11, 29, 47, 83, 101) × 10 Saisons 2027-2036, alle ohne Fehler.
Rohdaten: `2026-12-23-cp8-2-management-runs.tar.gz`, Auswertung: `2026-12-23-cp8-2-management-aggregate.json`.

## Aufbau

- **Langfristige Entscheidungsqualität** (Offseason: Kader, Trades, Draft, Cap): eingefrorener CP7e-Kernel. Das Fokus-Team entscheidet dauerhaft besser (`skill`), oder nur bis 2031 und danach durchschnittlich (`skillStop5`, Test auf Nachwirkung).
- **In-Season-Schicht** auf denselben Kadern: 14 Wochen, Verletzungen (5 % pro Woche, 65 % Fortsetzung), Bye-Wochen, verrauschte Wochenpunkte. Lineup wird immer gesetzt. Qualität = wie genau ein Manager den wahren Wert schätzt (hoch σ 0,75, durchschnittlich σ 3). Aktivität = Waiver-Checks pro Saison (hoch 12, niedrig 3). Abwesenheit = hohe Aktivität, aber zwei Wochen ohne Waiver (10 Checks). Bis zu zwei Claims pro Check.
- Gegner: identisch (alle durchschnittlich, 6 Checks) oder gemischt. Jedes der sechs Teams ist einmal Fokus-Team, dadurch fällt die Kaderstärke heraus.
- Alle Werte in Punkten pro Spiel Vorsprung des Fokus-Teams gegenüber dem Mittel der anderen fünf (Teams erzielen rund 168 Punkte pro Spiel).

## Ergebnisse (Mittel über 5 Seeds)

| | S0 heute | S0 mit 45 Slots | A | B |
|---|---|---|---|---|
| Langfristiger Skill-Vorsprung 2027-2031 | 13,5 | 4,7 | 6,2 | 4,1 |
| Langfristiger Skill-Vorsprung 2032-2036 | 14,2 | 13,6 | 10,9 | 11,2 |
| Nachwirkung nach Rückkehr auf Durchschnitt (Anteil) | 45 % | 22 % | 22 % | 12 % |
| In-Season-Qualität (hoch statt durchschnittlich, 3 Checks) | 7,0 | 8,7 | 8,9 | 9,1 |
| In-Season-Aktivität (12 statt 3 Checks, Ø-Qualität) | 13,5 | 10,3 | 12,8 | 12,1 |
| Beides | 23,2 | 21,4 | 22,6 | 22,1 |
| Kosten von 2 Wochen Abwesenheit (hohe Qualität) | 1,3 | 1,0 | 1,2 | 1,2 |
| Aktivität bei gemischten Gegnern | 11,1 | 8,0 | 11,2 | 10,6 |

Qualitäts- und Aktivitätseffekt sind in allen 5 Seeds positiv (5/5) für alle Systeme und beide Gegner-Varianten.

## Was das bedeutet

1. **Gutes langfristiges Management lohnt sich unter A dauerhaft** (rund 11 Punkte pro Spiel in den Jahren 6-10). Hört ein Team damit auf, ist der Vorsprung nach fünf Jahren zu rund vier Fünfteln weg (Nachwirkung 22 %). Unter S0 bleibt fast die Hälfte. Das passt zur Präferenz: dauerhaftes gutes Management wird belohnt, ein einmal aufgebauter Kader allein trägt nicht ewig.
2. **Die Waiver-Aktivität wirkt im Modell stärker als die In-Season-Qualität** und ähnlich stark wie langfristiges Management. Das Salary-System ändert daran fast nichts (A, B, S0 alle 12-13,5). Nur größere Kader senken den Effekt etwas (S0 mit 45 Slots 10,3, bei gemischten Gegnern 8,0 statt 11,1), weil der Free-Agent-Pool dünner wird.
3. **Vorbehalt:** Die Claims sind im Modell fast immer voll ausgeschöpft (24 von 24 bei hoher Aktivität). Der Free-Agent-Pool im Modell ist also eher zu reich. Die absolute Größe des Aktivitätseffekts ist deshalb eine Obergrenze. Die echte Liga hatte 2026 rund 31 Waiver- und FA-Adds pro Team, die Aktivität ist also real relevant.
4. **Abwesenheit von zwei Wochen kostet wenig** (rund 1 Punkt pro Spiel über die Saison), solange das Lineup gesetzt wird.
5. **B (Dead Cap) ändert nichts Wesentliches** gegenüber A, die Nachwirkung ist sogar etwas kleiner.

## Konsequenz für die Systemwahl

Die Präferenz "nicht von Waiver-Grinding dominiert" lässt sich über das Salary-System nicht erreichen. Hebel wären Kadergröße (hilft etwas) oder Waiver-Regeln. Waiver-Limits sind laut Auftrag keine Vorentscheidung und werden hier nicht vorgeschlagen. Ich bringe das als Hinweis in die gebündelten Entscheidungen ein.
