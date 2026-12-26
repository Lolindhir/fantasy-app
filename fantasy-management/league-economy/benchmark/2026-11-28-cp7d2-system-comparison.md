# CP7d.2 – Gemeinsamer Systemvergleich S0 / A / B / C

> 28.11.2026 · Issue #1344 · Draft PR #1576 · **Fünfjahres-Benchmark mit historischen S0-Kontrollen, keine Ligaregel, keine abschließende Systemvalidierung.** Der geschützte Nordstern bleibt unverändert. Die vier Buchstaben sind die am 28.11. freigegebenen Forschungsvarianten, nicht identisch mit der älteren Bezeichnung A/B/C in den Team-Window-Konzeptpapieren.

## 1. Ausgangsfrage und reproduzierbare Herkunft

Der Nutzer hat den Vergleich mit dem heutigen Ligasystem und die Untersuchung von langfristiger Spielerbindung freigegeben. Kein Auftrag, Live-Regeln zu ändern oder PR #1576 zu mergen. Historisch exakt rekonstruierte S0-Preise und Kader sind getrennt von den synthetischen 2027–31-Welten. Der erste V1-Lauf scheiterte bei A/Seed11 2028 mit 13 Startern und 5.244.451 $ Overhang, weil nur ersatzlose Cuts gesucht wurden; **kein ökonomischer Insolvenzbeweis**. V2 ergänzt einen begrenzten gleichpositionellen Ersatzspielersuchraum bei fehlender Drop-Lösung, Rookie-Mindestgehaltsprüfung und behandelt unbekannte Rookie-Garantien nicht mehr als R1/2. Der korrigierte Seed11 läuft vollständig. V1 und Daten bleiben als Forschungshistorie erhalten.

Quellen: produktive Modelle [salary-v1](https://github.com/Lolindhir/fantasy-app/blob/main/tools/derived_data_lib/models/salary/v1.py), [salary-cap-v1](https://github.com/Lolindhir/fantasy-app/blob/main/tools/derived_data_lib/models/salary_cap/v1.py), [roster-cap-v1](https://github.com/Lolindhir/fantasy-app/blob/main/tools/derived_data_lib/models/roster_cap/v1.py), [metadata](https://github.com/Lolindhir/fantasy-app/blob/main/data-meta/nfl-reise/metadata.json). Die drei Modelle sind in 2026 metadata gewählt. Kein produktives auto-cut-v1 als tatsächliches Managerverhalten angenommen. S0 Rookie-Salary ist in salary-v1 **keine garantierte Vertragstabelle**: niedrige Werte folgen unvollständiger Leistungshistorie, zwei neueste Nulljahre führen zu Null. Simulation wendet die produktive Floor-/Mapping-Kernlogik auf künstliche Saisonpunkte an, nicht auf echte zukünftige Spielstatistiken.

### Historische S0-Lane

[Neu geladener Replay](2026-11-28-cp7d2-s0-historical-replay.json), Blob 814110433af09298c64484a15c26828743bca3da: aus archivierten League.json und vollständigen Players.json-Blobs desselben Stichtags, alle gehaltenen IDs zugeordnet, Top120-Cap exakt reproduziert in 6/6. Roster-Zählung trennt regulär, Taxi, IR und zählt alle eindeutigen IDs für Top20. Beobachtete Übergangs-Überbelegungen in Offseason (z.B. 34 reguläre Spieler am 25.08.) werden nicht als ganzjährige Regelverletzung interpretiert. Deadline 30.06.2026 23:59:59 UTC; kein bindender In-Season Cap.

| Datum | Cap $ | über Cap |
|---|---:|---:|
| 2026-06-07 | 434255984 | 3/6 |
| 2026-06-09 | 434255984 | 2/6 |
| 2026-06-29 | 434255984 | 0/6 |
| 2026-08-25 | 434255984 | 0/6 |
| 2026-09-09 | 434255984 | 4/6 |
| 2026-11-05 | 427653631 | 5/6 |

Replay wiederholt bewusst CP2b aus historischen Quellen, keine Rekonstruktion sämtlicher Zwischenereignisse. 2025/26 Rookie-Vintages und echte Acquisition-Tenure weiterhin nicht vollständig für alle vier Alternativen rekonstruiert.

## 2. Gemeinsames Experiment

[Ausführbarer V2-Rechenkern](cp7d2_system_comparison_v2.mjs), Blob fe742c1cd23fb2f466adaae4ed7fa25a3de2a982. Frozen CP6r- und CSV-Blobs und Cut-Probe im Source per Git-Blob-SHA abgesichert; `node fantasy-management/league-economy/benchmark/cp7d2_system_comparison_v2.mjs 11 5` (Seed, Jahre). Erfolgreich im V8-Lauf mit drei Seeds 11/29/47; unabhängiger Node-CLI/CI-Lauf noch offen. Gleiches Start-Ownership je Seed (20 pro Team, synthetisch, nicht heutige Manager), 2027–31 gleiche exogene Rookie-IDs, Spielerentwicklung und NFL-Exits; gleiche 13er-Starterstruktur und gleiches Auswahlverfahren. 5 Rookie-Runden, Reihenfolge als Proxy aus jährlichem Starterindex, 5 optionale FA-Runden (nur Adds, kein vollwertiger Waiver-/FA-Draft, Reverse-Index statt echtem All-Time-Draftorder). Gleiche Modell-Utility und begrenzte 1:1-Markt-/Cut-Suche; kein Management-Skill-Test. Alle Cap-Faktoren 0.90 auf jeweilige Top120-Preismärkte, also **nicht identische Dollar-Caps**. Initiale S0-Preise aus Oktober-CSV, spätere S0-Salaries aus synthetischem h-Vektor; echte historische Saisonwerte nicht erfunden. CP6r-Initialgeschichte h=[s,s,s], keine echten drei Saisonwerte. Criticality hier CP6r positionsrangabhängiger **eingefrorener DMLI-Kurvenproxy**, nicht jährlich neu ermittelte DMLI-Kurve. A/B annual, C fixe 3y-Veteranenstaffel 100/125/150 %, P2-Rookietier 100/100/100, 100/100/50, 100/50/25. Unbekannte initiale Rookie-Draftrunden nutzen expliziten Fallback [1,.5,.25], keine historische Vertragsrekonstruktion. Initiale Erwerbsjahre für B synthetisch 2026. A/B/C Rookie-Schedule mit 65/35-Draft-Salary und Vorjahres-Cap-Floor, P1 bei Reacquisition rabattiertes Salary bis Reprice. P2 cut-and-reacquire innerhalb desselben Zyklus blockiert mangels finaler Regel. C behält neue/verlängerte Vertragspreise, Markt-Cap aus gleichen externen Marktpreisen wie A/B. P1 current-cycle Dead Cap entsteht am modellierten Settlement nach dem jährlichen Reprice und wird vor nächstem Zyklus gelöscht; kein historisches datiertes Old-Price-Reset-Gate.

S0 30 regulär + bis 2 Taxi, nur modellierte Year-1-Nichtstarter, keine reale Lock-/IR-Historie (0 IR ohne simulierte Verletzungen; 5 zulässige IR in Ist-Regel). Taxi allokiert pro Stichtag und aus Starterindex ausgeschlossen; keine Weekly-Byes. S0 erlaubt nach Deadline im FA-Fenster Over-Cap. A/B/C 45 regulär, volle Salary-Anrechnung; **zusätzlicher Cap-Check bei FA-Zugängen** ist bewusste Forschungshypothese, kein abschließend beschlossenes Enforcement. Der Effekt dieser Kontrollregel ist im Paketvergleich mit enthalten. Alle 4 Lanes haben nur 13er-Lineup-Deckung als hartes Mindestmaß, im Unterschied zu CP7d.1 mit 20 Mindestbelegung und tiefer Positionsdeckung. Die Ergebnisse nicht mit älterem CP7c/d.1 zu einer Stichprobe aggregieren.

## 3. Ergebnisse

[Seed11 V2](2026-11-28-cp7d2-seed11-v2.json) · [Seed29 V2](2026-11-28-cp7d2-seed29-v2.json) · [Seed47 V2](2026-11-28-cp7d2-seed47-v2.json) · [Aggregate und Audit](2026-11-28-cp7d2-aggregate.json).

Je 18 Teams im Endjahr; 3 × 5 × 6 = 90 Teamjahre je Modell. 12/12 Pfade durch alle fünf modellierten Deadline-Prüfungen; 360 Teamjahre gesamt. 52 Trade-, 1074 Cut-/Abgangsbuchungen mit before/after, 191 FA-Buchungen und 360 Endroster unabhängig aus gespeicherten JSON-Jahreszuständen auf Identität/Cap/Slots/Ownership geprüft (kein unabhängiger Runtime-Replay).

| Modell | Ø Endindex | Ø Max Endindex | höchster beobachteter Index | Ø Endspread | Ø Endroster | Trades | Cap-Cuts | Capacity-Cuts | Over-Cap Teamjahre nach FA |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| S0 | 178,84 | 197,50 | 204,81 | 35,12 | 32,00 | 10 | 17 | 233 | 10 |
| A | 180,08 | 193,61 | 203,25 | 21,92 | 33,44 | 8 | 234 | 0 | 0 |
| B | 179,89 | 189,93 | 201,65 | 17,70 | 33,17 | 11 | 232 | 0 | 0 |
| C | 170,98 | 175,97 | 201,66 | 9,50 | 29,28 | 23 | 313 | 0 | 0 |

| Modell | Anfangsspieler beim selben Owner /360 | Eigene Rookie-Picks 2027–29 gehalten /270 | davon Starter im Endjahr | Ø verfügbare Spieler Known-Index >=8 (FA-eligible) | Anfangsleader Rang1 /15 Team-Saisons* |
|---|---:|---:|---:|---:|---:|
| S0 | 206 | 168 | 58 | 124,67 | 11 |
| A | 257 | 145 | 31 | 116,67 | 13 |
| B | 243 | 151 | 36 | 119,67 | 13 |
| C | 108 | 198 | 75 | 102,33 | 8 |

*Genauer: 15 Liga-Jahresendstände über drei Seeds; Leader pro Lane anhand erster Opening-Messung nach Rookie-Draft, nicht vor allen Eingriffen eingefrorener Startleader. Kein kausaler Dominanz- oder Skill-Test. 330/360 ursprüngliche Spieler in allen Lanes noch NFL-aktiv. Own-Rookie-Kohorte enthält auch unmittelbar gecuttete Picks im Nenner; Reacquisition unterbricht Cohort. S0 in fünf Jahren insgesamt 233 Capacity-Cuts, A/B/C null. A/B/C nie 45 voll: Max A 41, B 40, C 35. S0 geringere Anfangskaderbindung als A/B, aber höhere Eigenstarterzahl als A/B; C deutlich höhere Rookie-Integration bei schwächerem Gesamtindex, nicht isoliert kausal. Weniger Spreizung nicht gleich bessere Liga: A/B Opening-Leader bleibt öfter Rang1 als S0 trotz kleinerer Spreizung. Höchstwerte **beobachtete Stichprobenwerte, keine mathematischen Obergrenzen**.

## 4. Fünf Finanzachsen / North Star

Seller relief und buyer burden sind für alle 52 Trades anhand vollständiger Vor-/Nach-Kader bewertet; S0 Top20 kann nicht-additive Marginalkosten erzeugen, A/B/C Full-Salary-Transfers sind in Summe identisch; kein Trade erzeugt neues Dead Cap. Buyer muss an Trade-Gate unter Cap sein, min. Headroom nach Trade siehe JSON; keine tatsächliche Zustimmung. Roster: validierte reguläre/Taxi-Belegung und 13er-Starterfähigkeit im Modell, keine IR-Verletzungen; S0 post-FA überschreiten 10 Teamjahre erlaubt das Cap, Reformvarianten 0 durch zusätzliche Testregel. Debt: Ende 2031 Summe über drei alternative Welten, keine echte Ligabilanz:
- S0: 0 $ current; 0 $ future.
- A: 0 $ current; 0 $ future.
- B: 99181705 $ current; 0 $ future.
- C: 483145301 $ current; 163114197 $ future.
Future repayment: jährliche Settlement-Prüfung aller modellierten Jahre legal; die Eventdaten enthalten laufende und 2-jährige scheduled contractual obligations / frozen-cap headroom, nicht echte künftige Preise oder garantierte Rückzahlung. P1 keine Zukunftsschuld, C verbleibt im Horizontendzustand mit 163.114.197 $ Zukunftsschuld über drei Welten. Vollständige künftige jährliche Cap-Neupreisung ist nicht im frozen headroom enthalten. Tatsächlicher Commissioner-Aufwand ungemessen. V2-Eventdaten enthalten Buchungen, kein vollständiger Vintage-Audit sämtlicher historischer Acquisition-Zeitpunkte oder zukünftiger Preiszustände.

Nordstern: (1) A/B reduzieren Endspread bei ähnlichem durchschnittlichen Index, keine Titelchancen; (2) Managementqualität nicht isoliert; (3) Maxima/Persistenz als Proxy, A/B kein Nachweis der Entzementierung; (4) reale modellierte Cap-Trade-offs, C hohe persistentere Schuld; (5) A/B reduzieren erzwungene Capacity-Cuts und erhöhen Anfangsbindung, C mehr eigene Rookie-Starter bei niedrigerem Index; (6) 12/12 jährliche Deadline-Checks im Suchmodell, nicht Sleeper-Vollzug. Keine gewichtete Gesamtpunktzahl und kein endgültiger Gewinner. B bleibt ein plausibler Kandidat, A wichtige Kontrolle.

## 5. Handoff

CP7d.2: **gemeinsamer Vier-System-Benchmark mit sechs exakten historischen S0-Stichtagen und drei synthetischen Fünfjahres-Seeds geliefert.** Keine vollständige historisch-dynamische S0-Liga-Emulation: tatsächlicher Zeitkalender, 2025/26 historische Owner-/Draft-Vintages, All-Time-FA-Draftorder, In-Season-Transaktionen, Verletzungen/IR und exakte Taxi-Locks fehlen. Auch vollständige dynamische Criticality, isolierter Faktorvergleich Fixpreis ohne Garantien vs jährlich mit Garantien, 0/-20% Stress, endogene Waiver/Trade-Marktbedingungen, unabhängig ausgeführter Node-CLI/CI und analytische nachhaltige Startergrenze offen. CP7d.3 ist als eigener nächster Schritt geplant: 10 Jahre und volle Startkader, 40/45/50, vorab klare Kontrollzeitachse; keine Regelratifizierung. Kein Merge und kein produktiver Writer verändert. Der V1-Abbruch war ein Modell-/Suchfehler, nicht Insolvenz.
