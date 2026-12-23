# CP8.9 Dead Cap nach Haltedauer, Überzug bis 150 % und Dead Cap in der Offseason

Issue #1344, Stand 23.12.2026. Reine Forschung, keine Ligaregel.

## Anlass

Robert (23.12.2026, nach CP8.8): Warum nicht Überzug bis 150 %, dafür muss man in der Offseason wieder unter den Cap kommen? Auch Cuts in der Offseason sollen Dead Cap kosten, damit mehr getradet wird. Und der Dead Cap soll sich nach der Dauer im Team richten.

## Methode

- Die Haltedauer-Staffel stammt aus dem bestehenden Konzept `salary/salary-dead-cap-concept.md` (Abschnitt 2): Haltedauer = aktuelle Saison minus Saison der Aufnahme ins Team; 0 → 50 %, 1 → 30 %, 2 → 15 %, 3 und mehr → 5 % des aktuellen Gehalts. Ein Trade beendet die Haltedauer.
- **Saison:** `cp8_9_tenure_dead.mjs` ist eine Kopie von `cp8_8_softcap_dead.mjs` (bleibt unverändert) mit der Haltedauer aus dem Kern (Kohorte, neu als Snapshot-Feld `acq` in `cp8_mechanics.mjs`; ohne `KEEPWORLD` unverändert, A-Seed-11 weiter byte-gleich mit CP8.1). In der Saison geholte Spieler haben Haltedauer 0.
- Neue Regeln (`-T` = Staffel nach Haltedauer, `-maxNN` = Obergrenze Gehälter plus Dead Cap in Prozent des Caps):
  - `ov-T-maxNN`: wie CP8.8 `ov` (Überzug am Saisonende wird im Folgejahr angerechnet, Dead Cap zählt mit).
  - `full-T-max15`: Dead Cap immer ins Folgejahr, dazu der Überzug.
  - `trim-T-maxNN` (Roberts Variante): Der Dead Cap aus der Saison zählt nur gegen die Obergrenze und verfällt an der Cap Deadline. Es wird keine Schuld übertragen, aber was über dem Cap liegt, muss an der Cap Deadline abgebaut werden. Grobe Annahme: Abbau durch Cuts mit Haltedauer 1, also 30 % Dead Cap; Folgejahr-Belastung = 1,3 × Überzug.
- Bewertung wie CP8.8: aktives gegen passives Team, 5 Seeds, 10 Saisons, Folgejahr nur über λ abgeschätzt („netto“).
- **Offseason:** Dead Cap nach Haltedauer für Cuts vor der Cap Deadline ist im Mehrjahreskern schon als Variante B gerechnet (CP8.1, `2026-12-23-cp8-1-mechanics-aggregate.json`, Modus `retained_cycle` mit derselben Staffel, Prüfung an der Deadline einschließlich Dead Cap). Hier nur neu ausgewertet.

## Ergebnisse in der Saison (aktives gegen passives Team)

| Regel | Aktivitätsvorteil | Claims aktiv | Schnelle Revisionen | Höchster Überzug aktiv | Dead Cap aktiv | Folgejahr-Belastung aktiv | Liga im Mittel | netto |
|---|---|---|---|---|---|---|---|---|
| Cap ganzjährig (CP8.7) | +10,0 | 23,6 | 4,3 | 0 | 0 | 0 | 0 | +10,0 |
| 50 %, max. 110 % (CP8.8) | +11,1 | 16,8 | 0,5 | 7,7 % | 6,1 % | 9,4 % | 9,0 % | −5,5 |
| 50 %, max. 150 % | +11,2 | 20,8 | 0,8 | 14,1 % | 7,8 % | 17,3 % | 14,1 % | −33,0 |
| **Haltedauer, max. 110 %** | +12,3 | 20,0 | 0,9 | 9,4 % | 1,8 % | 9,2 % | 8,6 % | −4,7 |
| Haltedauer, max. 120 % | +12,1 | 21,2 | 0,8 | 16,1 % | 2,0 % | 15,9 % | 12,9 % | −30,1 |
| Haltedauer, max. 130 % | +12,1 | 21,7 | 0,8 | 18,1 % | 2,2 % | 18,1 % | 13,4 % | −37,9 |
| Haltedauer, max. 150 % | +12,1 | 21,8 | 0,8 | 18,2 % | 2,2 % | 18,2 % | 13,5 % | −38,2 |
| Haltedauer, ohne Obergrenze | +12,1 | 21,8 | 0,8 | 18,2 % | 2,2 % | 18,2 % | 13,5 % | −38,2 |
| Haltedauer, Dead Cap immer ins Folgejahr, max. 150 % | +12,0 | 21,8 | 0,8 | 18,2 % | 2,2 % | 18,2 % | 13,5 % | −38,1 |
| Roberts Variante, max. 150 % | +10,3 | 23,4 | **2,5** | 11,5 % | 2,7 % | 12,9 % | 11,9 % | −19,2 |
| Roberts Variante, max. 110 % | +10,3 | 21,7 | **2,0** | 8,2 % | 2,2 % | 8,3 % | 8,7 % | −3,2 |

Prozent = Anteil am Cap. Vorteile in Punkten pro Spiel. „Höchster Überzug“ = Gehälter über dem Cap in der Saison (ohne Dead Cap). Netto je Seed: Haltedauer max. 110 % −6,9 bis −2,9; Haltedauer max. 150 % −44,1 bis −30,6; Roberts Variante max. 110 % −7,0 bis +1,2.

## Ergebnisse in der Offseason (CP8.1, neu ausgewertet)

| | A (Cuts vor der Deadline frei) | B (Dead Cap nach Haltedauer) |
|---|---|---|
| Trades pro Jahr (Liga) | 0,27 | 0,51 (höher in 4 von 5 Seeds) |
| Cap-Cuts pro Jahr | 3,7 | 4,3 |
| Startprämie Jahr 1–5 | 12,0 | 11,1 (nicht robust) |
| Kaderbindung (3+ Jahre) | 67 % | 67 % |

## Was das heißt

1. **150 % ist praktisch keine Grenze.** Kein Team kommt in der Saison über rund 118 %. Ab 130 % ist das Ergebnis identisch mit „ohne Obergrenze“, und auch 120 % greift kaum. Wer den Puffer hat, nutzt ihn: Aktive Teams stehen am Saisonende rund 18 % über dem Cap, die Liga im Mittel 13 bis 14 %. Genau diesen Betrag müssten sie an der Cap Deadline abbauen. Bei durchschnittlich rund 2 % des Caps je Spieler sind das etwa neun Spieler oder ein bis zwei Stars. Erst 110 % halbiert das auf rund 9 %.
2. **Die Rechnung kippt.** Mit 150 % gewinnt das aktive Team in der Saison rund 12 Punkte pro Spiel, die Folgejahr-Belastung ist im Modell aber deutlich mehr wert (netto −30 bis −44, 5/5 Seeds). Mit 110 % liegt es leicht im Minus (−3 bis −7). Die Simulationsmanager planen kurzsichtig; echte Manager würden sich vermutlich weniger verschulden. Die Tendenz ist trotzdem klar.
3. **Dead Cap nach Haltedauer bindet frische Entscheidungen genauso, macht alte billig.** Neu geholte Spieler kosten beim Cut 50 %, daher bleiben die schnellen Revisionen niedrig (0,8 bis 0,9). Lange gehaltene Spieler kosten nur 5 %, daher ist der Dead Cap insgesamt viel kleiner (rund 2 % statt 6 bis 8 % des Caps) und es gibt mehr Claims (20 statt 17 bei 110 %). Der Aktivitätsvorteil steigt dadurch leicht (+1,2, 5/5 Seeds). Das passt zum Ziel: Bindung an neue Entscheidungen, Treue wird belohnt.
4. **Wenn der Dead Cap aus der Saison an der Cap Deadline verfällt, bindet er weniger.** In Roberts Variante steigen die schnellen Revisionen von 0,8 auf 2,0 bis 2,5. Grund: Der Dead Cap kostet dann nur Raum bis zur Obergrenze, nicht im nächsten Jahr. Bindung entsteht nur, wenn der Dead Cap an der nächsten Cap Deadline noch mitzählt.
5. **Dead Cap in der Offseason fördert Trades, aber auf niedrigem Niveau.** Mit Dead Cap nach Haltedauer vor der Deadline verdoppeln sich die Trades im Kern fast (0,27 auf 0,51 pro Jahr, 4/5 Seeds). Der Kern bildet Trades nur grob ab, der absolute Wert ist daher wenig aussagekräftig; die Richtung stimmt mit Roberts Erwartung überein. Sonst bleibt alles gleich. Damit er wirkt, muss die Prüfung an der Deadline den Dead Cap der Cuts seit Veröffentlichung der neuen Gehälter einschließen (CP8.3).

## Regelvorschlag (ersetzt den Vorschlag aus CP8.8)

Eine einzige Dead-Cap-Regel für das ganze Jahr, ohne Schuldenkonto:

- **Jeder Cut kostet Dead Cap nach Haltedauer:** 50 % des aktuellen Gehalts im ersten Jahr im Team, 30 % im zweiten, 15 % im dritten, 5 % ab dem vierten. Trades erzeugen keinen Dead Cap und beenden die Haltedauer.
- **Dead Cap zählt bis einschließlich zur nächsten Cap Deadline.** Ein Cut in der Saison zählt also noch bei der nächsten Prüfung mit, ein Cut in der Offseason bei der anschließenden Prüfung. Danach verfällt er. Es gibt kein Weiterschieben über mehrere Jahre.
- **In der Saison** dürfen Gehälter plus Dead Cap bis zu **110 % des Caps** betragen [Empfehlung; Wertentscheidung Robert].
- **An der Cap Deadline** müssen neue Gehälter plus Dead Cap unter 100 % liegen (bestehende Compliance-Regel).
- Damit entfällt die Frage nach dem dauerhaften Verschleppen: Es gibt keine Überzugsschuld, nur Dead Cap, der spätestens an der nächsten Deadline endet.

## Grenzen

- Das Folgejahr wird nicht simuliert; netto ist eine Abschätzung über einen Durchschnittspreis. Der Abbau in Roberts Variante (30 % Dead Cap) ist eine Annahme.
- Die genaue Kombination „Dead Cap zählt an der nächsten Deadline, Überzug ohne Schuld“ ist nicht als eigene Regel gerechnet. Am nächsten liegen `ov-T-max10` und `full-T` (in CP8.8 und hier fast gleich).
- In der Saison ist der Dead Cap ein Aufschlag beim abgebenden Team (neues Team zahlt das normale Gehalt). Variante B im Offseason-Kern rechnet ihn wie das Konzeptpapier als Retained Salary (neues Team zahlt nur den Rest). Für die Wirkung auf Trades spielt das vermutlich kaum eine Rolle, geprüft ist es nicht.
- Saison- und Offseason-Teil sind getrennte Modelle. Der Kern bildet Trades und Trade-Verhandlungen nur grob ab.

## Fünf Finanzachsen (AGENTS.md)

Seller Relief: Trade volles Gehalt; Cut 50 bis 95 % je nach Haltedauer. Buyer Burden: volles Gehalt. Roster Capacity: 45 Plätze, Cap mit Puffer bis 110 % in der Saison. Ligaweite Schuld: keine Überzugsschuld; Dead Cap im Modell rund 2 % des Caps je aktivem Team. Spätere Rückzahlung: Dead Cap zählt noch an der nächsten Cap Deadline, danach nicht mehr.

## Nachtrag: Haltedauer nach überstandenen Cap Deadlines (Robert, 23.12.2026)

Robert zählt die Haltedauer als Zahl der Cap Deadlines, die der Spieler im Team überstanden hat. Regel `-D` in `cp8_9_tenure_dead.mjs`: im Modell geschieht jeder Zugang vor der Saison in der Offseason vor der Deadline und zählt in der Saison als ein Jahr (30 %); Zugänge in der Saison zählen 0 (50 %), auch beim Abbau an der nächsten Deadline (Näherung beim Abbau: 1,5 statt 1,3 mal Überzug). Lesart der Offseason-Zugänge ist eine Annahme.

| Regel | Aktivitätsvorteil | Claims aktiv | Revisionen | max. Überzug aktiv | Netto |
|---|---|---|---|---|---|
| ov-T-max10 (CP8.9) | 12,3 | 20,0 | 0,9 | 9,4 % | −4,7 |
| ov-D-max10 | 12,4 | 20,9 | 1,2 | 9,5 % | −4,7 |
| ov-D (ohne Grenze) | 12,1 | 22,1 | 0,9 | 18,4 % | −37,9 |
| trim-D-max10 | 10,3 | 22,5 | 2,4 | 7,0 % | −1,0 |
| trim-D (ohne Grenze) | 10,2 | 23,3 | 2,8 | 8,4 % | −8,7 |

Befund: Die Zählweise ändert die Ergebnisse kaum. Die Grenze von 110 % bleibt der entscheidende Hebel gegen Verschuldung. Mittel über fünf Seeds und zehn Saisons; die Folgekosten im nächsten Jahr sind wie in CP8.8 nur mit λ genähert.

## Evidenz

- `cp8_9_tenure_dead.mjs`, `2026-12-23-cp8-9-tenure-dead-aggregate.json`, `2026-12-23-cp8-9-tenure-dead-runs.tar.gz`, Nachtrag `2026-12-23-cp8-9-deadline-tenure-runs.tar.gz` (`CP89_RULES=ov-D-max10,ov-D,trim-D-max10,trim-D`)
- Reproduktion: `node cp8_9_tenure_dead.mjs SEED 10 A` für SEED 11, 29, 47, 83, 101; Regeln `ov-T-max12`, `ov-T-max13`, `trim-T-max10`, `trim-T-max15` mit `CP89_RULES=…` in eigenen Läufen. Die Regeln `deadline`, `hard` und `ov-50-max10` reproduzieren CP8.7/CP8.8 exakt; `ov-50-max15` ist identisch mit CP8.8 `ov-50` (ohne Obergrenze), weil 150 % nie erreicht wird.
- Offseason: `2026-12-23-cp8-1-mechanics-aggregate.json`, Varianten `A` und `B`.
