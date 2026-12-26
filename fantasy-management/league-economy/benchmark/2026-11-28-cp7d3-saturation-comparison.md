# CP7d.3 – Zehnjahresvergleich mit hoher Kaderbelegung und Kaderlimits 40/45/50

> 28.11.2026 · Issue #1344 · Draft PR #1576 · **Synthetische Research-Ergebnisse, kein Regelbeschluss.** Kein produktiver Writer, keine Salary-/Sleeper-Regel, kein Merge. Nordstern bleibt geschützt und unverändert.

## 1. Design und Herkunft

Fortsetzung von [CP7d.2](2026-11-28-cp7d2-system-comparison.md). Dort 20 Startspieler pro Team, fünf Jahre; hier 2027–36 (zehn Jahre), 30/40/45/50 Startspieler. CP7d.2 bleibt unverändert. Rechenkern [V1](cp7d3_saturation.mjs) Blob 6b8caa741c9eed7c1c762875f48bf7d60150d4ea, [V2](cp7d3_saturation_v2.mjs) Blob 6cf68445fe940a6aa91865e2f034c7f1489b36ee; Frozen CP6r/CSV/Dead-Cap-Quellen mit SHA-Prüfung wie CP7d.2. V1 verwendet für die 18 Hauptpfade mit 40 Startspielern unveränderte CP7d.2-Ökonomie; V2 korrigiert S0-Coverage-Reparatur bei Überbelegung vor Capacity-Trim (temporär gemeinsames Add/Drop-Bundle in jährlicher Offseason; keine Berechtigung zu live-Overcapacity). Konkret 2036 Seed11 S0 Team4: 31 reguläre Spieler, kein Taxi, nur ein QB mit positivem Index; V1 blockiert Zugang und jeden einzelnen legalen Cut, V2 erlaubt Zugang und anschließenden Trim, prüft Coverage nach Bundle. V2 auch in den weiteren gemeinsamen und vollbelegten Starttests. V1-S0-Abbruch kein Insolvenzbeweis. Node-Beispiel: `node fantasy-management/league-economy/benchmark/cp7d3_saturation_v2.mjs 11 10 40 50 A,B,C`. Ausführung in V8 bestätigt; unabhängiger Node-CLI-/CI-Lauf offen.

Gemeinsame Ausgangswelten Seeds 11/29, CP6r 20er-Kern ergänzt in sechs-Team-Round-Robin mit jeweils günstigstem aktiven, positivem Known-Index-Spieler; Tie-Break höherer Known-Index, dann ID. Je Seed und Startgröße identische Ownership in den verglichenen Lanes. Die Erweiterungen sind nested, nicht frei neu optimierte Kader; zusätzlicher Startbestand hat keine echte Ownership-Historie. Startvintage synthetisch, Erwerbsjahr 2026. **Teilweise initial über Cap:** hoher Übergangsdruck bewusst zulässig bis erster Settlement-Gate. Kein Beweis einer 40er/45er/50er voll cap-konformen Startallokation. 40er Start plus drei Reform-Kaderlimits je zwei Seeds = 18 Pfade; gemeinsame 30er Startbasis S0 (30 regulär+2 Taxi) und A/B/C (45 regulär) je zwei Seeds = 8 Pfade; vollbelegte 45er und 50er Starts je ein Seed und A/B/C = 6 Pfade. Insgesamt 32 überlappende, nicht unabhängige Pfade.

Wie CP7d.2: 0,90 endogener Top120-Cap in allen Modellen; S0 Top20, A/B/C Full Salary. A/B jährlich Veteranen-Salary, C feste 3y-Schedules 100/125/150 %, A keine Dead Cap, B Retained 50/30/15/5 bis nächstem modellierten Reprice, C Vintage-Garantien; Rookie-Regeln wie V2, keine neuen Parameter. Gleiche synthetische Karrierepfade/Rookie-IDs, Draftorder-Proxy, fünf optionale FA-Adds, begrenzte 1:1 Trades und Cut-/Replacement-Suche. Jahresablauf: Reprice und NFL-Exits, Coverage/Capacity-Repair, Rookie Draft mit sofortigem Capacity-Trim, dann Handel vor Cut-Settlement, Deadline, FA-Fenster (Reform-Cap-Check, S0 ohne). Es findet **kein** zusätzliches Repricing am FA-Check statt. Kein echter wöchentlicher Kalender, keine Verletzungen/IR, kein realer Taxi-Lock, keine tatsächlichen Käuferzustimmungen oder Manager-Minuten. DMLI-Frozen-Proxy, keine vollständige dynamische Criticality. 13er Mindestcoverage, keine Mindestzahl 20 im Betrieb. Cap-Faktor 0,90 nicht endgültig entschieden. Keine adaptive Reallokation der Startkader zur Simulation eines gezielt cap-legalen Equilibriums.

## 2. Hauptvergleich (40er Startbasis, 2 Seeds, 12 Teams pro Zelle)

| Modell | Slots | Ø Endroster | Ø Endindex | Ø Endspread | Cap-Cuts | Capacity-Cuts | Trades | bei 8+ Jahren gehalten | ursprüngliche Spieler /480 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 40 | 38,17 | 159,88 | 28,90 | 180 | 401 | 2 | 152 | 141 |
| B | 40 | 39,50 | 159,40 | 23,04 | 91 | 457 | 9 | 176 | 153 |
| C | 40 | 30,00 | 157,87 | 12,10 | 421 | 290 | 41 | 66 | 53 |
| A | 45 | 41,08 | 159,94 | 27,42 | 277 | 279 | 1 | 186 | 168 |
| B | 45 | 43,00 | 158,66 | 24,05 | 180 | 331 | 12 | 184 | 171 |
| C | 45 | 31,25 | 158,33 | 10,22 | 502 | 171 | 32 | 79 | 71 |
| A | 50 | 44,25 | 160,29 | 26,00 | 328 | 204 | 3 | 208 | 184 |
| B | 50 | 46,58 | 158,26 | 17,74 | 197 | 282 | 15 | 223 | 199 |
| C | 50 | 28,00 | 158,79 | 8,70 | 699 | 49 | 11 | 59 | 53 |

Je 120 Teamjahre pro Zelle, 359/480 Ausgangsspieler noch NFL-aktiv am Ende. Tenure 8+ enthält alle gehaltenen Spieler inklusive später erworbener, nicht nur ursprüngliche. Year1-Cap-Cuts/Capacity-Cuts getrennt in JSON, alle übrigen Jahre sind eingeschlossen. 50 statt 45: A +3,17 Spieler/Team, B +3,58; A Capacity-Cuts 279→204, B 331→282, Gesamtsumme aus Cap+Capacity 556→532 bzw. 511→479. Bei C sinken Capacity-Cuts 171→49, Cap-Cuts steigen 502→699 (Gesamt 673→748); hoher wirtschaftlicher Druck, kein zusätzlicher durchschnittlicher Kaderumfang. In A/B bleiben mehr ursprüngliche Spieler und 8+ Tenure-Spieler bei 50; **mehr eigene Rookie-Starter entstehen nicht automatisch** (A 79→75, B 88→85). Durchschnittliche Starterqualität ändert sich kaum; höchste beobachtete Indizes sind Stichprobenwerte, keine bewiesenen Obergrenzen. Gegenüber CP7d.1/d.2 ist 50 wieder ernsthafter Kandidat. 50 ist keine finale Empfehlung: Marktliquidität, Bench-Nutzen, Spielerverfügbarkeit und überlegene Managementqualität fehlen, alternative Starts und mehr Seeds nötig.

## 3. Gemeinsame 30er Startbasis inkl. S0 (2 Seeds)

| Modell | Ø Endroster | Ø Endindex | Ø stärkstes Team | Ø Endspread | Cap-Cuts | Capacity-Cuts | ursprüngliche /360 | 8+ Tenure | eigene Rookie-Starter /480 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| S0 | 32,00 | 164,45 | 180,43 | 24,15 | 0 | 532 | 77 | 93 | 85 |
| A | 42,00 | 159,97 | 169,17 | 17,85 | 208 | 225 | 151 | 180 | 77 |
| B | 43,08 | 159,34 | 172,16 | 20,96 | 171 | 227 | 155 | 183 | 86 |
| C | 29,25 | 158,88 | 167,48 | 14,89 | 602 | 11 | 52 | 63 | 96 |

S0 bindet im Modell mehr Leistung an Starter als die Reformpakete, bei größerem Endspread; A/B halten mehr ursprüngliche Spieler und mehr Rookies insgesamt (179/214/222/160 von 480). B ist gegenüber A **nicht konsistent** überlegen: hier höherer Spread, im 40er/50er-Haupttest teils niedriger; 40er Start 45 Slots bei A/B 168/171 ursprüngliche Spieler, 50 Slots 184/199. C bringt mehr Rookie-Starter, bei deutlich geringerer ursprünglicher Spielerbindung und höherer Schuld. S0 hat in beiden Zehnjahreswelten keine Cap-Cuts und keine post-FA Überhänge; nicht auf reale Liga übertragen (historische S0-Lane CP7d.2: tatsächliche Juni-Cuts, spätere Over-Cap-Kader). Günstige initiale Tiefe, frühzeitige Capacity-Cuts, beschränkte FA-Adds und jährliches Known-Index-Managerverhalten können S0 hier entlasten. Kein Beweis, dass S0 dauerhaft keine wirtschaftlichen Konsequenzen hat.

## 4. Vollbelegte Start-Stressprobe (nur Seed11)

| Start/Limit | Modell | Ø Endroster | Ø Endindex | ursprüngliche /Startkohorte | Cap/Capacity-Cuts (10y) |
|---|---|---:|---:|---:|---:|
| 45/45 | A | 40,00 | 161,00 | 82/270 | 122/184 |
| 45/45 | B | 43,00 | 160,08 | 95/270 | 83/203 |
| 45/45 | C | 30,17 | 160,22 | 28/270 | 240/141 |
| 50/50 | A | 43,33 | 159,82 | 98/300 | 132/177 |
| 50/50 | B | 44,33 | 159,07 | 99/300 | 126/181 |
| 50/50 | C | 32,17 | 158,97 | 39/300 | 282/111 |

Vollbelegung erzeugt im ersten Draft je 30 Capacity-Cuts bei allen drei Reformpaketen; hohe Startbelegung darf nicht als dauerhaft finanzierbare Allokation interpretiert werden. Startgröße wird hier zugleich mit dem Limit variiert, deshalb **kein isolierter Vergleich des Limits**. Die Hauptprobe mit konstant 40 Startspielern liefert dafür die sauberere Gegenprobe.

## 5. Audit und Finanzachsen

[Maschinenlesbares Aggregat mit Source-Blobs, Jahresreihen und Kennzahlen](2026-11-28-cp7d3-aggregate.json), Blob c440564fa4d075e13ec7a88b571e844ae4c32979. Erneutes Auslesen aller zehn JSON-Run-Dateien, 32/32 vollständige Pfade, 1920 Deadline-/Endroster-Teamjahre, 213 Trade-Buchungen, 9566 Abgangsbuchungen mit before/after, 442 FA-Buchungen, 28 Coverage-Repair-Ereignisse. Recheck: jede Deadline legal; Ownership eindeutig; Regular/Taxi-Zählung/positiver Index, Reform-FA-Gate cap-konform; Seller-Relief/Buyer-Burden-Differenzen, Full-Salary-Trade-Erhaltung, keine neu erzeugte Trade-Schuld, Cut-Bilanz und FA-Mehrkosten geprüft. Kein unabhängiger Runtime-/CI-Replay, keine vollständige Vintage-Kontenprüfung oder Investor-artiger Rückzahlungsnachweis. Buyer costs in realem Markt unobserved, hypothetische Käufer akzeptieren nicht nachweislich. Future scheduled salary/debt und frozen cap headroom im Eventledger, keine garantierte Rückzahlung künftiger realer Preise.

Für 40er Startbasis bei 45/50 Slots (je Summe über zwei alternative Welten, keine echte Ligabilanz): B current debt 32502002/33722928 $, future 0; C current 688692138/884816560 $, future 158943512/251483904 $. S0/A keine Dead Cap. Operator-Minuten, echte Vollstreckung und rechtliche Sanktionen nicht modelliert.

## 6. Nordstern und nächste Forschung

(1) Endspread in mehreren Reformvarianten kleiner, kein Titelwahrscheinlichkeitsbeweis; (2) Skill nicht isoliert; (3) Endindex/Spread keine Dauer-Maximalgrenze, Superteam-/Aufholtests offen; (4) wirtschaftliche Abwägungen wirksam, C hohe Folgepflichten; (5) 50er Kader in A/B erhöhen langfristige Bindung und erlauben mehr Tiefe, aber nicht mehr eigene Rookie-Starter als 45; (6) alle modellierten Deadline-Gates legal, operative Durchsetzbarkeit und Aufwand unbekannt. A/B bleiben gleichberechtigte Forschungskandidaten, B hat im Langzeittest mehr Trades und teils höhere Bindung, aber 1:1-Markt eng und Mehrwert nicht bewiesen. Keine endgültige Wahl von Slots, Salary-Reset, Dead Cap oder Vertragsregime.

CP7d.3 liefert den geplanten Zehnjahres-/Sättigungsbenchmark, nicht die endgültige Regelentscheidung. Nächster eigener Checkpoint CP7e: isolierter Management-Skill bei gleichen Startkadern/gleichen Informationen, gekoppelte Worlds mit unterschiedlichen Scout-Fehlern und Entscheidungskompetenz, nicht rückblickend optimierte perfekte Zukunft; Strategien getrennt von Skill. 45/50 als relevante Sensitivitäten, S0/A/B/C im Vergleich, gegebenenfalls zusätzliche S0-Emulation, echte dynamische Criticality, Injury/FA/Reset und isolierte Vertragsfaktor-Matrix weiterhin als Validierungsgates. CP7f Dominanz und Aufholbarkeit separat. Keine produktive Änderung oder Ratifizierung.
