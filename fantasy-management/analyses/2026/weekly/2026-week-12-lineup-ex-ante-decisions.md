# Mighty Giants – Week 12 (2026): Ex-ante-Lineup- und Waiver-Entscheidungen gegen Dennis

**Entscheidungsstand:** Sonntag, 29.11.2026, vor dem ersten Sonntag-Lock (19:00 MEZ). Sonntag-Recherche im Chat ab 11:23 MEZ, Waiver-Erfolg vom Nutzer um 12:23 MEZ gemeldet, nachfolgender Lineup-Wechsel bestätigt. Externe Nachprüfung für diese Akte am 29.11. um ca. 13:15 MEZ (Europe/Berlin; genaue Abrufminute je Quelle unbekannt).  
**Team:** Mighty Giants, TeamID 1, 6–5, Platz 2; Gegner Team DennisLACards, TeamID 5, 3–8. Liga: 6 Teams, Full PPR, 2 QB / 2 RB / 2 WR / 2 TE / 4 RB-WR-TE-FLEX / 1 K, 13 Starter. Playoffs ab Week 14.  
**Status:** Manuelle, ausdrücklich angeforderte Ex-ante-Analyse; kein versiegelter Decision Record. Sunday-Entscheidungen zeitgenössisch, frühere Thanksgiving-Entscheidungen aus der damaligen Gesprächsevidenz rekonstruiert. Keine Sleeper-Mutation durch den Assistenten. Konkrete AutoSubs unbestätigt. **Outcome-Firewall:** fünf NFL-Partien bereits abgeschlossen; deren Ergebnisse nur als Sunday-Matchup-State und getrennte Beobachtung, nicht als rückwirkende Rechtfertigung früherer Calls. Keine Aussagen über noch ausstehende Resultate.

## 1. Technischer Snapshot und Provenienz

| Quelle | Git-Blob-SHA / Stand | Zweck |
|---|---|---|
| public/data/League.json | 292680f4fe10665070dad8bb46d312b27a223cdf | 13 Starter, Roster, Settings, Standings |
| data-source/providers/sleeper/leagues/1354177383984267264/matchups/week-12.json | b7eb046ba78044c2c053b65cd41017ca461020f4 | Provider-Beleg tatsächlicher Starter, bisherige Punkte |
| public/data/PlayerWeekFantasy.json | 737ac678eebb3fd4857ef33eda0029bad11c1f84 | V4-C, Teilnahme-bedingte Projektionen |
| public/data/MatchupProjections.json | 19eea821fe8beb459036f54aa38ccc77aae6470b | Modellstand nach Meyers-Swap |
| public/data/FantasyGameContext.json | 154c03be22072afff4c53beb455293c894b94ee8 | Game- und Fantasy-Kontext |
| public/data/DecisionWindows.json | 3c0d0fe88ab42e96ae52b83b43fbb2b8e436d | Locks |
| public/data/Schedule.json | 3d1de485fa2394ee846adf6dc93c2d46b819c372 | Spielplan; Uhrzeiten aus Repo, keine vollständige unabhängige Schedule-Revalidierung |
| fantasy-management/generated/operations/managed-roster-signals.json | 325a81bce4de565bc47ca87cf4bf3f5c1c43f53e | aktueller Kader; generated_at 29.11. 04:47 UTC ist quellenderiviert, kein Beweis des letzten Refresh-Zeitpunkts |
| data-source/market/expert-consensus/fantasypros/dynasty-superflex-ppr/snapshots/2026-11-29/ranking.csv | 29.11.2026 | Dynasty-Konsens |
| data-source/market/market-value/fantasycalc/dynasty-superflex-ppr-8-team/snapshots/2026-11-29/ranking.csv | 29.11.2026 | Marktwert-Proxy; 8 Teams statt unserer 6 |

League und Sleeper bestätigen exakt dieselben 13 Starter, Meyers (5947) im Kader und McMillan (12526) auf Bank; McGowan (13424) nicht mehr im Kader. Aktuell 37 kontrollierte Spieler (30 aktiv, 5 Reserve, 2 Taxi). Das vollständige FA-Readmodel war über den Connector nicht abrufbar; Kandidaten wurden über FantasyCalc-Sleeper-ID gegen die Ownership-Union der sechs Teams abgeglichen. Nicht jeder FA ist damit abgedeckt. Keine Salary-/Dead-Cap-Neuberechnung. Kein vollständiger harmonisierter Usage-Snapshot (Snaps, Routes, Targets, Carries, High-Value-Usage) erstellt. Quellenlücken bleiben explizit.

## 2. Bestätigte Starting Lineup nach Waiver und Reversal

| Slot | Spieler (Sleeper-ID) | NFL-Gegner | Lock MEZ | V4-C vor Einsatz | Status / bisherige Punkte |
|---|---|---|---|---:|---|
| QB1 | Patrick Mahomes (4046) | @ BUF | Fr. 27.11. 02:20 | 20,45 | final 7,16 |
| QB2 | Jayden Daniels (11566) | @ ARI | So. 22:25 | 19,54 | START |
| RB1 | Saquon Barkley (4866) | @ DAL | Do. 26.11. 22:30 laut Repo | 9,22 | final 0,70 |
| RB2 | D'Andre Swift (6790) | @ DET | Do. 26.11. 19:00 laut Repo | 16,37 | final 29,20 |
| WR1 | George Pickens (8137) | vs PHI | Do. 26.11. 22:30 laut Repo | 16,39 | final 11,70 |
| WR2 | Malik Nabers (11632) | @ IND | So. 19:00 | 15,64 | START |
| TE1 | Colston Loveland (12517) | @ DET | Do. 26.11. 19:00 laut Repo | 10,12 | final −0,50 |
| TE2 | Trey McBride (8130) | vs WAS | So. 22:25 | 16,88 | START |
| FLEX1 | Cam Skattebo (12481) | @ IND | So. 19:00 | 14,02 | START |
| FLEX2 | Chase Brown (9224) | vs NO | So. 19:00 | 14,38 | START |
| FLEX3 | Breece Hall (8155) | @ MIA | So. 19:00 | 13,88 | START |
| FLEX4 | Jakobi Meyers (5947) | vs TEN | So. 19:00 | 9,40 | START, knapper Reversal |
| K | Ka'imi Fairbairn (3451) | vs BAL | So. 19:00 | 10,46 | START |

Die Donnerstag-Uhrzeiten wurden im ursprünglichen Chat teils eine Stunde früher genannt; hier UTC aus dem Repo nach MEZ umgerechnet. Keine nachträgliche Behauptung, dass ein einzelner Wechsel genau zu einer bestimmten Minute ausgeführt wurde. Bekannte Thanksgiving-Punkte summieren sich auf 48,26. Noch ausstehende Starter: 8.

## 3. Decision-Opportunity-Timeline

| Epoche | Verfügbare Informationen / Ausführung | Entscheidung und Abgrenzung |
|---|---|---|
| Do. 26.11. ca. 05:30 MEZ, nach GB@LAR | damaliger Chat, 30 aktive Spieler; Nacua/Adams nicht verfügbar; Walker OUT; Meyers noch FA | Swift, Loveland, Barkley, Pickens, Mahomes starten; Barkley in festen RB-Slot, Brown in FLEX für spätere Flexibilität. Monangai Bank; Waddle/Pat Bryant/Bernard Bank. McMillan fraglich für Monday; vorläufig McMillan halten, McConkey/Fannin als bedingte Alternativen. |
| Do./Fr. individuelle Locks | CHI@DET, PHI@DAL, KC@BUF, DEN@PIT abgeschlossen | 5 Starter gelockt. Swift 29,2; Loveland −0,5; Barkley 0,7; Pickens 11,7; Mahomes 7,16. Bench Monangai 15,9, Waddle 10,3, Bryant 8,2, Bernard 6,8. Diese Werte sind Outcomes, keine damaligen Entscheidungsinputs. |
| So. 29.11. ab 11:23, vor 12:00 Waiver | Washington OUT, Herbert OUT, McMillan ohne Game Designation, Loveland/Barkley verletzt | Erst Meyers, Okonkwo, Cameron als McGowan-Alternativen empfohlen. Nutzer bevorzugte Meyers/Cameron/Shipley, verzichtete auf TE. Vertiefung: McGowan > Shipley als Dynasty-Stash; Cameron nicht klar > McGowan bei RB-Need; nur Meyers-Claim blieb gesetzt. |
| So. 12:00 Waiver / 12:23 Meldung | Nutzer bestätigt Meyers erhalten; Repo belegt Add/Drop | Meyers erst jetzt legaler Kandidat. Ursprünglich Bank empfohlen; keine Rückwirkung auf Thanksgiving. |
| So. nach Add, vor 19:00 | Sunday-Rankings mit divergierenden Einschätzungen, CBS-Rollenargument, McMillan offiziell freigegeben aber begrenztes Training | knapper Wechsel Meyers für McMillan, qualitative Konfidenz mittel (55:45 als subjektiver Lean, keine statistische Wahrscheinlichkeit). Nutzer führt Wechsel aus, danach bestätigt durch League und Provider. |
| So. 17:45–19:00 | offizielle Inactives noch nicht vorliegend beim Capture | recheck; kein weiteres bestätigtes Late-Swap- oder AutoSub-Setup. |
| So. 22:05 / 22:25, Mo. 02:20, Di. 02:15 | LAC/NE, WAS/ARI, LV/CLE, CAR/TB | getrennte spätere Decision Windows; keine Outcomes antizipieren. |

### Thanksgiving-Rationale (rekonstruiert, pre_lock_referenced_unarchived)

- Swift: externe RB10/11 (NBC/FantasyPros laut Donnerstag-Chat); Detroit-Effizienzrisiko und Monangai-Rückkehr, aber Receiving-Floor. Monangai geringere Rollenstabilität; kein Start allein wegen späterer zwei TD-/Goal-Line-Nutzung.
- Loveland: damaliger externer TE3/4 (NBC/FantasyPros) vor Warren/Fannin; Verletzung während des Spiels ist kein ex-ante bekannter Grund für Sit. McBride klarer zweiter TE.
- Barkley: extern RB13 FantasyPros, günstige Dallas-Run-Defense, TD-Abhängigkeit, schwächere Receiving-Rolle; V4-C nur 9,22. Stoned Lack Mittwoch deutlich skeptischer (RB24). Entscheidung trotzdem Start; späterer Stinger/0,7 kein rückwirkender Beleg. 
- Pickens: NBC WR6, Sporting News WR9 laut Chat; Matchup und Rolle. Mahomes: NBC QB3, Sporting News QB2. Wetter-/Low-Score-Outcome erst später, keine rückwirkend konstruierte Wetterevidenz.
- Waddle: unzureichende Target-/Route-Rolle, NBC WR38 laut Chat; Pat Bryant und Bernard ebenfalls Bank. Walker OUT: V4-C 23,64 konditional ist nicht startfähiger Wert. Nacua IR, Adams Reserve.

Keine damaligen Originalrevisionen oder exakten Abrufminuten separat archiviert; Thursday-Rankzeilen sind Gesprächsevidenz, nicht heute neu verifizierte historische Webseiten.

## 4. Sunday: gemeinsamer FLEX-/Starter-Boundary-Vergleich

| Spieler | V4-C | Entscheidungsrelevante Evidenz und Gegenhypothese | Urteil |
|---|---:|---|---|
| Cam Skattebo | 14,02 | FantasyPros RB9 (früherer Chat), DraftSharks FLEX15/RB7, CBS RB1-Upside; Lead-Rolle und IND. Risiko geteilter Target-Fokus mit Nabers | START hoch |
| Chase Brown | 14,38 | FantasyPros RB10, Yahoo FLEX7 im Chat; NO und PPR-Opportunity. Negatives/zu einseitiges Game Script möglich | START hoch |
| Breece Hall | 13,88 | FantasyPros RB14, Stoned Lack RB10; Receiving-Rolle, MIA; gegnerischer Braelon Allen konkurriert um Touches | START hoch |
| Jakobi Meyers | 9,40 | Berry FLEX35 Half-PPR; Inside the Ten FLEX38 PPR; FFC 13,7 PPR; CBS Washington-Opportunity; Athlon FLEX36, FP WR32; zuletzt 3 Spiele mit mindestens 6 Targets laut CBS. Hypothese: neue Targets bleiben bei Thomas/Cameron/Strange oder Run-heavy Blowout | START knapp |
| Tetairoa McMillan | 14,59 | Berry FLEX52 Half-PPR, Inside the Ten FLEX44 PPR, FFC 13,6; Athlon FLEX31, FP WR21 B+; Panthers offiziell freigegeben trotz DNP/LP/LP. Etablierter WR1 und Ceiling. Gegenhypothese: volle Belastung und stabilere Targets schlagen Meyers | BENCH knapp |
| Harold Fannin Jr. | 11,97 | FP TE6 (Chat), Athlon FLEX19 (Chat, genaue Zeile nicht erneut abrufbar); LV, kein Repo-Injury-Flag; gute alternative Opportunity. FSN FLEX32 vor McMillan FLEX39. RB/WR/TE-Pool ausdrücklich gemeinsam bewertet. Externe Meinungsdivergenz, Groin-Training vorher limitiert | BENCH, ernsthafte Alternative |
| Dylan Sampson | 10,01 | Receiving-Upside, unsichere Backfield-Anteile; Sunday Night | BENCH |
| Tyler Warren | 10,15 | FP TE16 (Chat), schwächere IND-Offense, geringe Ceiling-Sicherheit | BENCH |
| Jack Bech | 7,32 | Bowers-abhängige Rolle; Stoned Lack Aftermath ca. 43:35–44:37; Bowers offiziell Q laut NFL. Frühere Chat-Evidenz 8/9 für 88 Yds + TD ohne Bowers, Originalrevision unarchiviert. Nicht vor belastbarer Boundary; spät spielend | BENCH / Watch |
| Adonai Mitchell | 8,93 | Volumen-/Effizienzrisiko, geringere Zuverlässigkeit | BENCH |
| Ladd McConkey | 10,43 | Herbert offiziell OUT; Uiagalelei, QB-Qualitätsrisiko; Stoned Lack Aftermath ca. 1:00:31 | BENCH |
| Brian Thomas Jr. | 5,98 | sehr gutes TEN-Matchup + Washington OUT, aber schwächere aktuelle Rolle; Cameron als Konkurrenz. Stoned Lack Aftermath ca. 54:57–57:34. Gegenhypothese: mehr Targets im offenen WR-Pool | BENCH |
| Marvin Harrison Jr. | 5,39 | keine aktuelle Verletzungsdesignation im Repo, bislang wenig belastbare Weekly-Produktion | BENCH |

Meyers vs McMillan ist ein **knapper Reversal**, nicht eine eindeutige Ranglistenmehrheit. Der ursprüngliche Sunday-Call war McMillan trotz Injury-Risiko; nach Add und neu verglichenen Quellen wurde Meyers bevorzugt. McMillan ist nicht OUT und darf nicht als medizinisch unsicherer Einsatz dargestellt werden; Restunsicherheit betrifft Workload/Effizienz. Die verfügbare FantasyPros-ECR-Spiegelung LeagueLogs meldet Meyers WR21/FLEX47 (Stand 28.11. 23:11 EST), während FantasyPros Grades WR32 nennen; verschiedene Produkte/Revisionen, nicht mehrere unabhängige Stimmen. Matthew Berry Half-PPR nicht direkt gleichwertig mit Full PPR. FFC praktisch Gleichstand. Der Wechsel opfert Modellmedian und späte Flexibilität zugunsten einer günstigeren erwarteten Rolle und Matchup-Konstellation. Keine mathematisch kalibrierte 55%-Wahrscheinlichkeit.

Pflichtpositionen: Daniels vor Shough (FP QB5 laut Chat, Fantasy Six Pack QB6 vs QB14); Nabers WR11, McBride TE1; Fairbairn extern K1–3. Keine Verbesserung aus anderen legalen Spielern erkennbar. Rankings aus vorigem Chat soweit nicht erneut mit Originalzeile bestätigt als pre_lock_referenced_unarchived. 

## 5. Roster und Matchup-State / Risikobudget

| Zustand | Mighty Giants | Dennis |
|---|---:|---:|
| bereits erzielte Punkte | 48,26 (5 Starter) | 35,60 (4 Starter) |
| interne Projektion vor Sunday-Swap | 167,65 | 147,20 |
| interne Projektion nach Sunday-Swap | 162,46 | 147,20 |
| Modell-WinProbability vor / nach Swap | 73% / 68% | 27% / 32% |

V4-C bleibt konditional auf Teilnahme und nicht extern hinreichend kalibriert. Der Wechsel reduziert den modellierten Endscore um 5,19; dies bewusst dokumentieren, keine nachträgliche Re-Kalibrierung. Die Gegnermannschaft hat 3–8, aber echte Upside: final Emmett Johnson 19,6, Rashee Rice 3,9, Freiermuth 1,1, K-ID 7042 11; offene Starter Fernando Mendoza, Cam Ward, Travis Etienne, Zay Flowers, Tre Tucker, Mark Andrews, Braelon Allen, Tony Pollard, Ashton Jeanty. Dennis hat DeVonta Smith (43) und Bo Nix (3,46) bereits auf der gelockten Bank, kein verfügbares Late-Swap-Potenzial. Weitere Bankoptionen u.a. Jalen Coker, Aaron Jones, Stefon Diggs, Quinshon Judkins, Drake London, Kyle Pitts, Caleb Douglas; Herbert OUT. Eine erneute Ownership-Abfrage ergibt auch Konata Mumpfield auf seiner Bank. Namen über FantasyCalc-ID aufgelöst, Kicker-ID und einzelner gelockter Bankspieler nicht aufgelöst. Gegnerische mögliche Inactives und Positionsreparaturen, saisonale Form und jüngste Usage nicht vollständig extern auditiert. Deshalb keine belastbare numerische Favoriteneinschätzung und keine künstliche Floor-Optimierung allein aus Score/Modell. Gegenläufige Exposure Hall/Allen und Meyers vs. Pollard/Ward sind zu beachten; Nabers + Skattebo gleicher NFL-Angriff, Daniels und McBride gegnerische Offenses, kein bewusst erzwungener Stack. 

### Kaderbestand und Locks

Aktive Bank nach Meyers-Swap: McMillan, Shough, Waddle (gelockt), Monangai (gelockt), Walker (OUT/gelockt), Nacua (IR/gelockt), Love (IR), Sampson, Fannin, Warren, Mitchell, Harrison, Thomas, McConkey, Bech, Bryant (gelockt), Bernard (gelockt). Reserve: Adams, Pierce, Brooks, Dart, Stribling. Taxi: Antonio Williams und Chris Bell. Taxi-Promotion wäre ein gesonderter irreversibler Roster-Capacity-Pfad, nicht im frei verfügbaren aktiven Pool; kein entsprechender Move durchgeführt.

## 6. Waiver-Entscheidung: Meyers für Seth McGowan

| Spieler | Dynasty-Konsens (29.11.) | FantasyCalc 8-Team Wert / 30-Tage-Trend | Entscheidung |
|---|---|---|---|
| Meyers | WR52 | 1282 / −77 | ADD, bestätigt; Win-now, Washington OUT, Nacua/Adams fehlen |
| McGowan | RB59 | 1134 / +21 | DROP für Meyers, sonst HOLD; hamstring OUT, Week-13-Bye, günstiger Rookie-Vertrag und mögliche langfristige RB-Rolle |
| Josh Cameron | WR132 | 988 / +400 | Claim nach Nutzerabwägung gestrichen; beobachteter Upside, noch keine etablierte Rolle; eher WR-Prospect tauschen |
| Will Shipley | RB83 | 367 / +205 | Claim gestrichen; Barkley-Handcuff/kurzfristige Versicherung, geringer belegter eigenständiger Dynasty-Wert |
| Chig Okonkwo | TE17 | 1429 / +16 | kein Claim; vier langfristige TE (McBride, Fannin, Warren, Loveland), Loveland laut Nutzer keine IR-Platzierung erwartet, nicht unabhängig bestätigt |

McGowan vs Shipley: Ausgangsfrage des Nutzers war langfristige RB-Need, möglicher Taylor-Trade, nicht nur aktueller Spieltag. Chat-recherchierter Case: McGowan hat 58 Carries/292 Yards/2 TD, geringe Receiving-Arbeit; primärer Backup/Rotationsperspektive; Taylor gerade verlängert, Trade ist Upside-Szenario, kein Basisszenario. Shipley hat eigene Barkley-Absicherung und potenziellen Weg bei Abgang, aber weniger belegte Rolle. Vertrag/Depth-Chart-Details aus damaliger Recherche nicht erneut im Original gesichert; keine Garantie. Der Nutzer entschied bewusst nur Meyers als höherwertige Win-now-Ausnahme; bei Nicht-Erhalt hätte McGowan bleiben sollen. Cameron nicht automatisch vor McGowan trotz Breakout-Hype. Salary/Dead Cap nicht überprüft, daher kein vollständiges ökonomisches Urteil. Keine pauschale RB-Drop-Regel.

## 7. Late-Swap und AutoSubs

League Settings max_subs=3, sub_start_time_eligibility=0, sub_lock_if_starter_active=0, bench_lock=1. Offizielle Sleeper-Dokumentation: https://support.sleeper.com/en/articles/9731991-how-does-player-autosubs-work — inaktiv gewordener Starter kann durch vorher zugeordneten kompatiblen Bench-Spieler ersetzt werden; beide locken beim früheren Kickoff, nur eine Paarung pro Sub. Keine Absicherung für In-Game-Verletzung oder begrenzte Snaps. 

| Starter / Slot | Vorgeschlagener Ersatzpfad | Spätester Set-Zeitpunkt (MEZ) | Ausführung |
|---|---|---|---|
| Daniels QB | Shough | So. 19:00 (Shough zuerst) | unconfirmed |
| McBride TE | Fannin | So. 22:25 (McBride zuerst) | unconfirmed |
| Meyers FLEX | McMillan als kompatibler später Sub, falls vor Meyers-Lock nicht ohnehin direkt gewechselt; keine zusätzliche Paarung behauptet | So. 19:00 | mögliche neue Option, nicht ursprünglich bestätigt |

Vor dem Swap wurde McMillan/Bech oder Sampson als spätes Backup diskutiert. Dieser Pfad ist nach Meyers-Start **überholt**. Vor 19:00 offizielle Inactives prüfen; kein späteres Umstellen von Meyers nach Kickoff. Kein Claim oder AutoSub vom Assistenten ausgeführt. 

## 8. Externe Evidenz, Zeit und Unabhängigkeit

Die folgenden Sonntag-Quellen wurden am 29.11. ca. 13:15 MEZ vor 19:00 erneut erfasst; Zeilen nicht als vor Thanksgiving bekannte Evidenz ausgeben. Andere ältere Chat-Zahlen ohne Originalrevision sind pre_lock_referenced_unarchived, nicht vollständig archivierte Rankings. Bei unklarer exakter Update-Minute diese offenlassen. Punktuelle Fakten statt vollständiger Ranglisten.

| Quelle / URL | Format / Zeitpunkt | Entscheidungsdaten | Status |
|---|---|---|---|
| [Matthew Berry, Fantasy Life](https://www.fantasylife.com/articles/fantasy/matthew-berrys-week-12-fantasy-football-rankings-top-75-half-ppr) | Week 12 FLEX Half-PPR; 29.11. 00:00 ET / 06:00 MEZ | Meyers 35, McMillan 52 | pre_lock_captured |
| [Inside the Ten](https://insidetheten.com/rankings/2026/week-12/flex) | Week 12 FLEX Full PPR; 29.11. 02:34 ET / 08:34 MEZ, Snapshot wk12-proj-full-ppr-11290734 | Meyers 38 (11,4), McMillan 44 (11,0) | pre_lock_captured, Suchauszug; Detailabruf Cache miss |
| [Fantasy Football Calculator](https://fantasyfootballcalculator.com/rankings/ppr/flex) | Week 12 Full PPR, updated 29.11., Minute unbekannt | Meyers 13,7, McMillan 13,6 | pre_lock_captured |
| [Cory Bonini, Athlon](https://athlonsports.com/fantasy/fantasy-football-flex-ppr-rankings-2026-nfl-week12) | Week 12 PPR FLEX; 28.11. 00:16 EST / 06:16 MEZ | McMillan 31, Meyers 36 | pre_lock_captured, Suchauszug; Fannin 19 nur frühere Chat-Referenz |
| [FantasyPros Player Grades](https://www.fantasypros.com/2026/11/fantasy-football-week-12-player-grades-start-sit-advice-2026/amp/) | Week 12 Positionsgrades, 27.11.; Minute unbekannt | McMillan WR21 B+, Meyers WR32 B | pre_lock_captured |
| [LeagueLogs / FP ECR](https://leaguelogs.com/players/jakobi-meyers-wr/start-or-sit) | Week 12 PPR, Konsensabruf 28.11. 23:11 EST | Meyers WR21, FLEX47 | pre_lock_captured, abgeleiteter Konsens |
| [DraftSharks](https://www.draftsharks.com/weekly-rankings/flex/ppr) | Week 12 PPR, 28.11., Minute unbekannt | Skattebo FLEX15/RB7 | pre_lock_captured |
| [FSN](https://footballsportsnews.com/nfl/fantasy-football/week-12-2026/?position=FLEX) | Week 12 FLEX PPR, Update unbekannt | Hall 29, Fannin 32, Skattebo 37, McMillan 39 | pre_lock_captured |
| [Jamey Eisenberg, CBS sleepers](https://www.cbssports.com/fantasy/football/news/fantasy-football-2026-week-12-sleepers/) | 28.11., Minute unbekannt; Redraft Rollen-/Start-Sit | Meyers profitiert von Washington OUT; mindestens 6 Targets in drei Spielen in Folge | pre_lock_captured |
| [CBS start/sit](https://www.cbssports.com/fantasy/football/news/fantasy-football-2026-week-12-start-em-sit-em/) | 25.11., Minute unbekannt, Redraft | Skattebo RB1-Upside, TEN günstiges WR-Matchup | pre_lock_captured für Sonntag, nicht als Thursday-Capture ausgegeben |
| [Derek Brown, FantasyPros](https://www.fantasypros.com/nfl/notes/507940/jakobi-meyers-2026-week-12-outlook.php) | 27.11. 17:35 EST | Washington OUT als Meyers-Opportunity | pre_lock_captured |
| [Panthers official](https://www.panthers.com/news/week-12-saturday-injury-report-two-ruled-out-for-bucs-game-tetairoa-mcmillan-cleared) / [Bucs official](https://www.buccaneers.com/news/buccaneers-panthers-injury-report-nov-28-week-12) | 28.11. 12:21 / 13:11, lokale Teamzeit | McMillan Fuß ohne Game Designation, DNP/LP/LP | pre_lock_captured |
| [NFL official injury report](https://www.nfl.com/news/nfl-week-12-injury-report-2026-season) | Week 12, dynamisch, Minute unbekannt | Washington und Herbert OUT, Bowers Q (Knöchel) | pre_lock_captured; Stoned Lack nennt Knie, offizieller Report vorrangig |
| [NBC injury report](https://www.nbcsports.com/fantasy/football/news/nfl-week-12-injury-report-drake-mayes-updated-timeline-dalton-kincaid-returns-to-practice-and-more) | 28.11., Minute unbekannt | Herbert OUT, Washington Schulter, Fannin zunächst LP | pre_lock_captured |
| Stoned Lack Folge 612 (Mittwoch), vom Nutzer übermitteltes Transkript | vor Thanksgiving aufgezeichnet; Upload im Sunday-Chat, genaue vorherige Nutzung ungesichert | Hall RB10 12:02; Swift RB17 14:53; Barkley RB24 23:53; Meyers kontrovers 34:06–35:53; Walker OUT 37:56; Waddle schwache Target Share 53:20–55:37 | pre_lock_captured für Sunday; für gelockte Spieler post_lock_only bezüglich des vorliegenden Transkripts |
| Stoned Lack Aftermath, Nutzertranskript | nach Friday, vor Sunday | Loveland week-to-week 17:27; Swift/Monangai 18:47–24:23; Bech/Bowers 43:35–44:37; Washington/Meyers/Cameron/BTJ 52:04–59:54; McConkey 1:00:31; Okonkwo 1:05:45 | pre_lock_captured für Sunday, post_lock_only für Thanksgiving |
| Frühere Chat-Recherche: Fantasy Six Pack, Yahoo, NBC, RotoBaller, WinDaily, FFToday, FantasyPros, CBS, SB Nation | 26./29.11., genaue Original-Revision teils nicht bewahrt | WinDaily Meyers 13,6 vs McMillan 11,5; FP Fannin TE6/Warren TE16; Yahoo McMillan WR17; NBC Meyers WR21; Week-RB-Rankings s.o.; Waiver-/Dynasty-Argumente | pre_lock_referenced_unarchived; keine künstliche URL-Rekonstruktion |

Stoned Lack ist überwiegend Redraft; Dynasty-Ableitung separat. Yahoo/Athlon-Syndizierung nicht doppelt zählen; FantasyPros Grade/ECR/LeagueLogs teils überlappend; CBS Sleepers und Start/Sit gleicher Analyst. Verletzungsartikel können dieselbe offizielle Meldung referenzieren. Keine vollständig harmonisierte Usage-Tabelle; insbesondere fehlen aktuell vergleichbare Route Participation/Targets, High-Value-Touches und Snaps für den gesamten Sunday-Grenzpool. Diese Lücke reduziert Konfidenz.

## 9. Finality und Hypothesen für das spätere Postmortem

- NFL-Finality: 5 Spiele final, übrige vor Kickoff; keine Week-Finality. Offizielles League Scoring: partial 48,26:35,60, 5/4 Starter abgeschlossen. Derived Actuals nicht als vollständig final/reconciled belegt; beim vorherigen Sunday-Abruf waren Actuals unavailable. Snap-/Usage-Finality nicht geprüft. Kein vorweggenommenes Best-Ball-Oracle.
- **Meyers vs McMillan:** Teste später Punkte, Routes, Targets, Target Share, Red-Zone und tatsächliche Einsatzfähigkeit. Gegenhypothese McMillan normaler Workload und höherer Floor; V4-C erwartete McMillan höher. Same-information-Re-Decision getrennt von Outcome Regret. Kein späteres Ranking-Update als damalige Quelle.
- **Fannin/Bech:** Hatte Fannin eine stärkere tatsächliche Opportunity als beide WR? War Bowers inaktiv, und wie groß war Bechs Rolle? Nur vor Meyers-Lock verfügbare Informationen als Alternativentscheidung zählen.
- **Thanksgiving:** Barkley/Loveland In-Game-Verletzungen und Mahomes Wetterkontext von ursprünglicher Startqualität trennen. Swift/Monangai Goal-Line vs Receiving-Rolle prüfen; 29,2/15,9 sind keine ursprüngliche Evidenz. 
- **Waiver:** Hat Meyers tatsächlich Washingtons Opportunity geerbt? Cameron und Thomas im selben Angriff vergleichen (Routes/Targets/efficiency); McGowan-Drop separat langfristig evaluieren, nicht allein anhand Week-12-Punkten. Shipley nach Barkley-Diagnose, TE-Coverage mit Week-13-Warren-Bye und Loveland-Verlauf erneut bewerten. 
- **Matchup:** tatsächliche Gegneraufstellung und Inactives/AutoSubs nachziehen; Modellfehler, externe Quellenqualität, Prozess und Ergebnis getrennt.
- **Process improvement (Vorschlag, keine Regeländerung):** unmittelbar vor jedem relevanten Lock kompakten, datierten Cross-Position-Quellen-Snapshot sichern; Waiver- und Lineup-Reversal mit tatsächlicher Vorher-/Nachher-Projektion verbinden, Usage-/Salary-Lücken explizit machen. Bestehender Week-Evidence-Vertrag deckt dies bereits ab; keine neue Pipeline oder Regel nötig.

**Urteil zum Capture:** 13 Starter bestätigt; Meyers knapp vor McMillan; keine weiteren Änderungen ohne neue Informationen. Offizielle Inactives vor 19:00 prüfen. Diese Akte bleibt historische Entscheidungsevidenz; spätere Entscheidungen als separate datierte Ergänzung, niemals rückwirkend überschreiben.

## 10. Ergänzende Entscheidungsepoche – Sonntag, 29.11.2026, 18:10 MEZ

**Cutoff:** ca. 50 Minuten vor dem ersten Sonntag-Kickoff (19:00 MEZ). Dieser Abschnitt dokumentiert die im Chat um 18:10 Uhr erfolgte Pre-Lock-Nachprüfung und die anschließende Nutzerbestätigung, nicht eine neue, rückwirkende Recherche. Der ursprüngliche Mittagsstand (Abschnitte 1–9) bleibt vollständig unverändert. Keine Ergebnisse aus den ausstehenden Sonntagsspielen als Evidenz verwendet.

| Spieler / Kontext | Neue bzw. bestätigte Evidenz im 18:10-Check | Entscheidung |
|---|---|---|
| Jakobi Meyers | Parker Washington offiziell als inaktiv gemeldet; bestätigt die bereits mittags bekannte Ausfall-/Opportunity-These. STACKED-Analyse: ca. 69 % Outside-Routen, günstiges Tennessee-Matchup, WR9 als besonders optimistische Einzelmeinung. | START; kein Wechsel zurück zu McMillan. |
| Tetairoa McMillan | Kein neuer gegenteiliger Befund zur mittags bekannten Fußverletzung ohne Game Designation. | BENCH; der enge Vergleich bleibt bestehen. |
| Chase Brown | Tee Higgins offiziell inaktiv gemeldet. Mögliche zusätzliche offensive Opportunity, aber kein automatischer Beweis für mehr Brown-Touches. | START. |
| Malik Nabers / Cam Skattebo | Keine neue Ausfallmeldung im Check; Theo Johnson inaktiv gemeldet. | Beide START. |
| Breece Hall / Ka'imi Fairbairn | Hall weiterhin als Starter erwartet; Fairbairn nicht unter den gefundenen Inactives. | Beide START. |
| Harold Fannin Jr. | Nach zuvor limitiertem Training wegen Leistenproblemen wieder Full Practice laut konsultierter Meldung; Denzel Boston als voraussichtlicher Ausfall gemeldet (noch nicht endgültige Inactive-Bestätigung). Mögliche zusätzliche Targets. | Aufwertung als FLEX-Alternative; bewusst weiterhin BENCH. Die neue Evidenz reicht nicht zur Verdrängung von Meyers, Hall, Brown oder Skattebo. |
| Jayden Daniels / Trey McBride | Daniels drei Full Practices, keine Game Designation; für McBride kein neuer entscheidungsrelevanter Ausfallhinweis. | START; endgültige Inactives der späten Spiele zum Cutoff noch nicht verfügbar. |

**Quellenstatus:** Die vorstehenden Meldungen wurden im 18:10-Chat anhand externer Inactive-/Injury-Berichte und STACKED konsultiert. Einzelne vollständige Inactive-Listen waren nur als Suchauszüge zugänglich. Original-URLs, genaue Publikations-/Updatezeiten und dauerhaft überprüfbare Quellenauszüge wurden für diesen ergänzenden Check nicht separat bewahrt; daher `pre_lock_referenced_unarchived`. STACKED WR9 ist eine einzelne Analysteneinschätzung, keine neue Konsensrangliste und keine belastbare numerische Siegchance. Boston bleibt eine Erwartung, nicht bestätigte Inaktivität. Die Abwesenheit eines gefundenen Ausfallhinweises ist kein vollständiger offizieller Active-Nachweis. Keine nachträgliche Web-Revision als damalige Quelle ausgegeben.

**Erneute Boundary-Entscheidung:** Die drei bestehenden RB-FLEX-Starter bleiben klar bevorzugt; die zusätzliche Fannin-Evidenz wurde berücksichtigt, führt aber nicht zu einem Reversal. Meyers bleibt gegenüber McMillan der knappe Vorzug, nicht aufgrund eines neuen mathematischen Modells. Die offiziell gemeldete Inaktivität Washingtons bestätigt eine bereits im Mittagsstand verwendete Annahme und ist kein unabhängiger zweiter Upside-Beweis. Kein neuer harmonisierter Usage-Vergleich und keine aktualisierte Modellprojektion zum 18:10-Cutoff erhoben. Die Modellwerte in Abschnitt 5 bleiben dem Mittagsstand zugeordnet.

**Ausführung / Nutzerentscheidung:** Keine weitere Aufstellungs- oder Waiver-Änderung empfohlen; Nutzer hat die Beibehaltung der Aufstellung bestätigt und die Ablage dieses Checkpoints ausdrücklich beauftragt. Die bereits mittags technisch verifizierten 13 Starter bleiben der beabsichtigte Lineup-Stand. Kein neuer Provider-Snapshot und keine erneute AutoSub-Verifikation speziell für 18:10; keine spätere Ausführung behauptet. Daniels/McBride und die späteren Entscheidungsmöglichkeiten unterliegen weiterhin ihren individuellen Locks.

**Postmortem-Test:** Fannin gegen die tatsächlich zu diesem Cutoff verfügbaren FLEX-Kandidaten vergleichen, die neue Availability-/Target-Evidenz berücksichtigen und prüfen, ob sie eine erneute Umstellung gerechtfertigt hätte. Meyers-Washington-These weiterhin gegen tatsächliche Routes/Targets und McMillans Workload testen. Bewusstes Nicht-Handeln ist eine eigene Entscheidungsepoche; realisierte Punkte dürfen weder die Mittags- noch die 18:10-Rationale rückwirkend verändern.
