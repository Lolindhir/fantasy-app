# Mighty Giants – Week 15 (2026): Ex-ante-Lineup-Entscheidungen gegen Flo (Halbfinale, Rückspiel)

**Erfasst:** Samstag, 19.12.2026, ca. 22:45 MEZ (Europe/Berlin), vor SEA@PHI (Sa. 23:00). **Status:** **final**, vom Nutzer am So. 20.12. ca. 17:16 MEZ zur Finalisierung und Persistierung freigegeben. Letzte dokumentierte Entscheidungsepoche: So. ca. 17:05 MEZ (Abschnitt 11). Spätere Ergänzungen nur als separater datierter Nachtrag; frühere Epochen werden nicht überschrieben. Kein versiegelter Decision Record. Keine Sleeper-Mutation durch den Assistenten.

**Outcome-Firewall:** Bereits beendete Spiele (u. a. McConkey, McCaffrey) gehen nur als Matchup-State ein, nicht als Begründung früherer Calls. Keine Aussagen über noch ausstehende Ergebnisse. Rankings sind als Stand zum jeweiligen Abruf gekennzeichnet; spätere Revisionen nicht still als Lock-Snapshot ausgeben.

**Strategie-Abgleich:** Laut `fantasy-management/decisions/MIGHTY_GIANTS_STRATEGY.md` (v1.0) ist die Saison 2026 strategisch abgeschlossen; das betrifft Transaktionen, nicht die Aufstellung. Weekly-Ziel bleibt die beste legale Aufstellung für das tatsächliche Matchup. Keine Waiver-/Trade-Entscheidung in dieser Akte.

## 1. Liga, Snapshot und Provenienz

NFL Reise, 6 Teams, Full PPR (Rec 1,0, kein TE-Premium, Pass-TD 4), 13 Starter: 2 QB, 2 RB, 2 WR, 2 TE, 4 RB/WR/TE-FLEX, 1 K. Sleeper max_subs 3 (AutoSubs). Halbfinale über zwei Wochen gegen TeamID 3 (Flo); Hinspiel W14 mit 58,9 Punkten Rückstand verloren.

| Quelle (origin/main 87c5253, 19.12. 21:41 UTC) | Blob-SHA | Zweck |
|---|---|---|
| public/data/League.json | b6c413ee9f8eaaf765780f4138e018ecd8caf8e8 | Roster, Settings |
| public/data/FantasyGameContext.json | 2dbd82f8fdc8d930006b4fe6116f4f12084d01dc | W15-Kontext, Kickoffs |
| public/data/DecisionWindows.json | 24276bdbebe1694485cb9465d9043b368441f39d | Locks |
| public/data/PlayerWeekFantasy.json | 859aee9dd4788cab6f9fcd27eb949780a1f9601b | V4-C, nur Sanity Check |
| data-source/leagues/nfl-reise/seasons/2026/matchups/week-15.json | 3229d196684bd1c68a59ffdac1729e39f0830875 | kanonische Matchup-Partition |
| Sleeper API live `/league/1354177383984267264/matchups/15` | Abruf 19.12. 21:47 UTC | tatsächliche Starter und bisherige Punkte |

## 2. Aktuelle Aufstellung (Sleeper live, 21:47 UTC)

| Slot | Spieler (Sleeper-ID) | NFL-Spiel | Lock MEZ | Status |
|---|---|---|---|---|
| QB1 | Patrick Mahomes (4046) | NE @ KC | Di. 02:15 | START, Hamstring Grad 1, voll trainiert, finaler Report offen |
| QB2 | Jayden Daniels (11566) | ATL @ WSH | So. 19:00 | START, **offen** (Sanders-Alternative) |
| RB1 | Chase Brown (9224) | CIN @ CAR | So. 19:00 | START |
| RB2 | D'Andre Swift (6790) | CHI @ BUF | So. 02:20 | START |
| WR1 | Ladd McConkey (11635) | – | gelockt | final 4,3 |
| WR2 | Tetairoa McMillan (12526) | CIN @ CAR | So. 19:00 | START |
| TE1 | Trey McBride (8130) | – | So. 19:00 laut Repo | START |
| TE2 | Harold Fannin Jr. (12506) | CLE @ NYG | So. 19:00 | START, voll trainiert, nicht mehr auf Report |
| FLEX1 | George Pickens (8137) | DAL @ LAR | So. 22:25 | START |
| FLEX2 | Malik Nabers (11632) | CLE @ NYG | So. 19:00 | START, nicht mehr auf Report |
| FLEX3 | Pat Bryant (12492) | DEN @ LV | So. 22:25 | START, **offen** (Hall-Alternative) |
| FLEX4 | Kenneth Walker III (8151) | NE @ KC | Di. 02:15 | START |
| K | Ka'imi Fairbairn (3451) | JAX @ HOU | So. 19:00 | START |

Die empfohlene Umstellung Walker → FLEX, Brown → RB-Slot (spät spielender Walker hält späte Tauschoptionen offen) ist in Sleeper bereits umgesetzt. Exakte Ausführungsminute unbekannt.

Bank (u. a.): Breece Hall (NYJ @ ARI, So. 22:05), Kyle Monangai (CHI @ BUF, So. 02:20), Saquon Barkley (SEA @ PHI, Sa. 23:00), Cam Skattebo, Dylan Sampson, Tyler Warren, Jaylen Waddle, Jakobi Meyers, Shedeur Sanders, Tyler Shough, Germie Bernard, Adonai Mitchell, Brian Thomas Jr., Marvin Harrison Jr., Jonathon Brooks, Colston Loveland; Puka Nacua inaktiv. IR: Dart, Love, Stribling, Adams, Pierce. Taxi: Antonio Williams, Chris Bell (Taxi-Promotion nicht Teil des Pools).

## 3. Matchup-State und Risikobudget

| | Mighty Giants | Flo |
|---|---:|---:|
| Punkte W15 bisher | 4,3 (McConkey final) | 28,2 (McCaffrey) |
| Rückstand inkl. Hinspiel | ca. 82,8 | – |

Flos Starter: Goff, Cousins, Hubbard, McCaffrey, St. Brown, Olave, Bowers, Okonkwo, Cook, Matthew Golden, Bijan Robinson, Parker Washington, McManus; Bucky Irving auf der Bank. Bei ca. 83 Punkten Rückstand ist ein Upside-/Ceiling-Bias bei engen Boundary-Entscheidungen vertretbar; das ersetzt nicht den Expertenkonsens als Basis, sondern bricht nur enge Gleichstände. Keine numerische Siegwahrscheinlichkeit behauptet.

## 4. Decision-Opportunity-Timeline

| Epoche (MEZ) | Evidenz und Empfehlung | Ausführung |
|---|---|---|
| Sa. 19.12. vor Recherche | Nutzer-Lineup aus ChatGPT-Verlauf übernommen; Frage, ob Pickens/Nabers verfügbar sind | Beide im Lineup, nicht verletzt gemeldet |
| Sa. ca. 21:30 | FantasyPros-ECR, CBS, Athlon, Injury News geprüft (Abschnitt 5) | Bestätigung: Lineup passt; Barkley und Monangai bleiben Bank |
| Sa. ca. 22:30 | Beide Stoned-Lack-Folgen einbezogen (Abschnitt 6) | Walker/Brown-Slottausch empfohlen und umgesetzt; neue Leans Sanders > Daniels, Bryant > Hall |
| Sa. 23:00 | SEA@PHI-Lock (Barkley) | Barkley Bank, Lock verstreicht bewusst |
| So. 02:20 | CHI@BUF-Lock (Swift, Monangai) | Swift START, Monangai Bank |
| So. 20.12. ca. 17:05 | Re-Check vorgezogen (Abschnitt 11): Daniels und Mahomes vom Injury Report, Sunday-ECR, Wetter | Empfehlung: aktuelle Aufstellung unverändert lassen; **Reversal Sanders-Lean → Daniels** |
| So. ca. 17:16 | Nutzer: Aufstellung abschließend, AutoSubs werden **nicht** gesetzt; Ex-ante final | Live-Lineup erneut gelesen, unverändert |
| So. ca. 17:30 | offizielle Inactives der 19:00-Spiele | Assistent prüft um ca. 17:38; Ergebnis nicht Teil dieser Akte (ggf. Nachtrag) |
| So. 19:00 | persönlicher Eingriffsschluss, erste Sonntagsspiele | keine weitere manuelle Änderung geplant |
| So. 22:05 / 22:25, Di. 02:15 | Bryant, Pickens, Mahomes/Walker | keine manuelle Reaktion und keine AutoSubs; Inactive-Risiko bewusst offen |

## 5. Externe Pregame-Evidenz (Abruf Sa. 19.12.)

**FantasyPros ECR, PPR FLEX** (Stand 19.12., 39 Experten, per Seiten-JSON `ecrData` abgerufen, Status pre_lock_captured):

| Spieler | FLEX-Rang | Spieler | FLEX-Rang |
|---|---:|---|---:|
| Walker | 6 | Bryant | 59 |
| Brown | 24 | Fannin | 61 |
| McMillan | 26 | Skattebo | 67 |
| McBride | 27 | Monangai | 70 |
| Pickens | 32 | Warren | 71 |
| Nabers | 36 | Sampson | 75 |
| Swift | 46 | Waddle | 76 |
| Hall | 50 | Meyers | 78 |
| – | – | Barkley | 86 |

Weitere FantasyPros-Positionsränge: TE McBride TE2 (13,8), Fannin TE7 (11,7), Warren TE8 (11,0); QB Mahomes QB10 (18,4), Daniels QB12 (17,8), Sanders QB18 (16,3); K Fairbairn K1.

| Quelle | Aussage | Grenze |
|---|---|---|
| CBS, Dave Richard (18.12.) | Swift und Brown Start; Monangai und Barkley nur FLEX | Non-PPR, URL nicht archiviert |
| Athlon RB-Rankings | Hall RB21, Monangai RB24, Barkley RB31 (FLEX 95) | Abrufzeit ca. Sa. Abend |
| NBC/Rotoworld (18.12.) | Fannin voll trainiert, vom Report gestrichen | – |
| FantasyPros News | Nabers vom Report gestrichen | – |
| Yahoo / The Big Lead | Mahomes Hamstring Grad 1, voll trainiert, Einsatz erwartet | finaler Report vor Montag offen |

Hinweis: Websuche lieferte mehrfach Artikel älterer Saisons (z. B. Pickens bei PIT); diese wurden verworfen. Das interne V4-C-Modell wurde nicht als Entscheidungsgrundlage verwendet.

## 6. Stoned-Lack-Evidenz

Zwei vom Nutzer bereitgestellte Transkripte: Mittwochs-Hauptfolge (Datei-Upload) und Samstag „The Aftermath“ (im Chat eingefügt). Original-URL und exakter Veröffentlichungszeitpunkt nicht verfügbar; ASR-Namen teils fehlerhaft. Takes paraphrasiert, kein Volltext gespeichert. Status pre_lock_captured.

| Spieler | Take | Konsequenz |
|---|---|---|
| Daniels | beide Hosts sitzen ihn: QB19, „Klassensitz“; Ellbogen, Antonio Williams fraglich, zuletzt dreimal nicht besser als QB20 | Gegenhypothese zu FantasyPros QB12 |
| Shedeur Sanders | QB12, „start with confidence“ (PFF QB18) | Lean Sanders > Daniels |
| Mahomes | QB9, Tony skeptisch | START |
| Bryant | WR16, beide klar dafür, würden ihn sogar vor Pickens spielen | Lean Bryant > Hall |
| Hall | Flex, Top-30, nicht Top-20 | Bank-Lean |
| Pickens | „up and down“ | START, Volumen-/Ceiling-Argument |
| Nabers | „gehört ins Lineup“ | START |
| Brown | „Traummatchup“ | START |
| McMillan | WR10 seit Week 11 | START |
| Walker | „easy start“ | START |
| McBride / Fannin | Tier über Warren | beide START |
| Monangai | Stony RB18, Tony nur „4. Option“ (PFF RB30); erwartet 50/50-Split im Shootout | Bank |
| Barkley | RB33, Sit | Bank |
| Skattebo | RB21–23 | Bank |

## 7. Offene Boundary-Entscheidungen

| Frage | Stand Sa. 22:45 | Für A | Für B | Deadline |
|---|---|---|---|---|
| **Daniels vs Sanders** (QB2) | Lean Sanders, Konfidenz niedrig–mittel | Daniels: FantasyPros QB12 vs Sanders QB18, Rushing-Ceiling | Sanders: Stoned Lack QB12 vs Daniels QB19, Daniels-Ellbogen, Antonio-Williams-Status, schwache letzte drei Spiele | So. 19:00 (beide früh) |
| **Bryant vs Hall** (FLEX3) | Lean Bryant | Bryant: Stoned Lack WR16, Volumen; Ceiling bei Rückstand | Hall: FantasyPros FLEX50 vor Bryant FLEX59; Athlon RB21 | So. 22:05 (Hall lockt zuerst) |
| **Mahomes** | START | voller Trainingsteilnehmer, Einsatz erwartet | finaler Report, Wind in KC am Montag noch zu prüfen | Di. 02:15; manueller Ersatz nur mit früher spielendem Bankspieler vor dessen Lock möglich |

Bereits entschieden: Barkley Bank (RB33/FLEX86), Monangai Bank (FLEX70, Committee), Swift START, Walker auf FLEX, Brown auf RB-Slot.

## 8. AutoSubs (vorgeschlagen, Ausführung unbestätigt)

| Starter | Ersatz | Anmerkung |
|---|---|---|
| Swift | Monangai | gleiches Spiel, gleicher Lock |
| Fannin | Warren | TE-Absicherung |
| Mahomes | Sanders | vermutlich wirkungslos, weil Sanders vor Mahomes spielt und lockt; in Sleeper nicht verifiziert |

Samstagsstand: unbestätigt. Finaler Stand: laut Nutzer keine AutoSubs gesetzt (Abschnitt 11).

## 9. Datenqualität und Lücken

- Kein harmonisierter Usage-Snapshot (Snaps, Routes, Targets, Carries) für die Boundary-Kandidaten erstellt; nachholen beim Re-Check, sofern Zeit.
- Kein Wetter-/Venue-Check bislang (Pflicht laut `MONITORING_AND_WEEKLY_DECISIONS.md`); offen für den Sonntag-Re-Check, insbesondere Montag in KC und offene Stadien der Boundary-Spieler.
- Einzelne Quellen-URLs und Abrufminuten nicht archiviert; Werte stammen aus dem Gesprächsstand.

## 10. Prüfpunkte für den Re-Check und das Postmortem

- Finale Inactives und Sonntagsrankings für Daniels/Sanders und Bryant/Hall.
- Wurde das ca. 83-Punkte-Defizit bei den Boundary-Entscheidungen angemessen als Upside-Argument gewichtet, ohne den Konsens zu übergehen?
- Stoned Lack vs FantasyPros bei Daniels und Bryant: welche Quelle lag näher, getrennt nach Decision und Outcome Regret.

## 11. Epoche Sonntag, 20.12., ca. 17:05 MEZ (Re-Check)

**Matchup-State (Sleeper live, 16:05 UTC):** Mighty Giants 20,8 (McConkey 4,3, Swift 16,5), Flo 39,7. Rückstand inkl. Hinspiel ca. 77,8. Barkley (Bank) 7,6 und Monangai (Bank) 12,9 sind Outcomes und keine Begründung früherer Calls. Aufstellung gegenüber Samstag unverändert.

**Neue Evidenz seit Samstag:**

| Quelle (Abruf So. ca. 17:00) | Aussage |
|---|---|
| FantasyPros News, 18.12. | Daniels (Ellbogen) die ganze Woche voll trainiert, vom Injury Report gestrichen |
| FantasyPros News (Schefter/Pelissero), 19.12. | Mahomes (Hamstring) vom Report gestrichen, startet Montag |
| FantasyPros News | Nabers (Finger) vom Report gestrichen; Fannin (Leiste) Mi./Do. limitiert, laut NBC 18.12. danach voll und ohne Designation |
| FantasyPros News (RotoUnderworld) | Bryant: 12 Rec, 194 Yds, 3 TD in den letzten zwei Spielen, „WR2 consideration“; Hall: 14 Touches gegen 17 von Braelon Allen, Split begrenzt Upside |
| FantasyPros ECR 20.12., FLEX PPR (34 Experten) | Walker 6, Brown 19, McBride 24, McMillan 26, Pickens 29, Nabers 38, Hall 48, Bryant 58, Fannin 59, Skattebo 61, Sampson 71, Waddle 74, Warren 79, Meyers 84 |
| FantasyPros ECR 20.12., QB (38) | Daniels QB10 (18,4), Mahomes QB12 (17,8), Sanders QB18 (16,3) |
| FantasyPros ECR 20.12., TE (32) | McBride TE1, Fannin TE6, Warren TE8 |
| NWS Hourly Forecast (api.weather.gov), Abruf So. ca. 17:00 | MetLife 13 Uhr ET 5 °C, 9 mph, sonnig; Charlotte 10 °C, 7 mph, sonnig; Landover 8 °C, 7 mph; Kansas City Mo. 19 Uhr CT 14 °C, **Wind 20 mph**, trocken. LV, LAR indoor. |

**Entscheidungen:**

- **QB2 Daniels statt Sanders (Reversal des Samstag-Leans).** Delta: Daniels ohne Designation und voll trainiert, FantasyPros hob ihn von QB12 auf QB10; Sanders unverändert QB18. Stoned Lack (QB19) bleibt Gegenhypothese, ist aber vor dem Wegfall des Injury-Risikos entstanden. Bei ca. 78 Punkten Rückstand spricht auch Daniels’ Rushing-Ceiling für ihn. Konfidenz mittel.
- **FLEX3 Bryant statt Hall bleibt.** FantasyPros sieht Hall knapp vorne (48 vs 58), aber Halls Rolle schrumpft im Split mit Allen, Bryant ist im Aufwärtstrend und Stoned Lack (WR16) klar für ihn. Bei Rückstand zählt Ceiling. Konfidenz niedrig–mittel, echter Grenzfall.
- **Mahomes START.** Kein Report-Status mehr; 20 mph Wind in KC dämpft das Passspiel leicht, aber keine Alternative ist besser (Sanders QB18). Kein fixer Abschlag.
- Restliche Slots unverändert; keine Bankoption übertrifft die Starter im Konsens.

**AutoSub-Vorschlag (max. 3, Mechanik nicht in Sleeper verifiziert):** Fannin → Warren, Nabers → Skattebo (gleiches Spiel), Bryant → Waddle (gleiches Spiel). Swift → Monangai entfällt (beide gespielt). **Nutzerentscheidung 17:16: keine AutoSubs gesetzt.** Ein überraschender Inactive nach 19:00 bleibt damit ungedeckt; im Postmortem als bewusste Ausführungsentscheidung werten, nicht als Decision Regret der Lineup-Wahl.

**Offen:** Inactives der 19:00-Spiele ab ca. 17:30, der späten Spiele ab ca. 20:35/20:55 (nach dem persönlichen Eingriffsschluss, nur über AutoSubs abgedeckt). Antonio-Williams-Status (WSH) nicht gefunden. Usage-Tabelle nur qualitativ aus News, nicht harmonisiert.

## 12. Finale Aufstellung (Sleeper live, So. 20.12. ca. 17:16 MEZ)

QB Mahomes, Daniels · RB Brown, Swift · WR McConkey, McMillan · TE McBride, Fannin · FLEX Pickens, Nabers, Bryant, Walker · K Fairbairn. Identisch mit Abschnitt 2. Keine AutoSubs.
