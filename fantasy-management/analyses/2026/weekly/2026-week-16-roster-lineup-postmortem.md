# Mighty Giants – Week 16 (2026): Roster + Lineup Postmortem – abgeschlossen

**Aktueller Abschlussstand:** 30.12.2026 (MEZ), fachlich abgeschlossen; Scoring/Modell reconciled, Usage vollständig spielabgedeckt mit formaler Restunsicherheit. Siehe §10.

**Historischer Eröffnungsstand:** 29.12.2026 (MEZ), nach Monday Night; initialer Chat-Review, danach ausdrücklich vom Nutzer zur vorläufigen Persistierung freigegeben. **Review-Reife:** vorläufig, nicht abgeschlossen. **Datenstatus:** `league_scoring_verified__derived_pending`; NFL-Game-Finality und Liga-Matchup verifiziert, Derived-/Usage-Abgleich offen. Stoned Lack Week-16-Rückblick sowie Roberts detailliertes Feedback folgen; erst danach fachlich abschließen. Keine sealed Decision Records, keine Transaktionen, keine Änderung von Strategie, Modell, Knowledge oder State. [Historische Week-16-Ex-ante-Akte](2026-week-16-lineup-ex-ante-decisions.md) bleibt unverändert. [Week-17-Eröffnungsstand](2026-week-17-lineup-ex-ante-decisions.md) ist eine separate aktuelle Entscheidungsakte.

## 1. Quellen und Finalitätsmatrix

| Gate | Quelle | Beim initialen Review | Erneuter Readback zur Persistierung (29.12.) |
|---|---|---|---|
| A NFL-Finality | `data-canonical/nfl/game-finality/2026.json` | 16/16 Week-16-Spiele final | unverändert, Blob `26e3337780d34f1d748b06a2f272f4c81be97235` |
| B Liga | `data-canonical/leagues/nfl-reise/seasons/2026/matchups/week-16.json`; `public/data/Matchups.json`; `public/data/League.json` | Robert 175,22 und Tim 129,80, beide 13 gewertete Starter summieren exakt; Matchup final, Week CompletionState unknown, FinalScoredWeek 15 | kanonisches Matchup Blob `613f661a1d0c4916719132c1bbd3c4c8e7390e52`; Matchups `3b702477aaf3075a34a5a89a758e832d9ef94943`, Week CompletionState unknown; League `773fd2a566c6c586b98f881fc72ff6bf3fecfe46`, FinalScoredWeek 16. Eigene Punkte unverändert. Flo jetzt 174,02 statt 160,02 im ersten Import. |
| C Derived Actual | `data-derived/player-week-fantasy/nfl-reise/2026/16.json` | 854/854 Actual unavailable; ActualScoringEvidenceFinalized=false, TargetWeeklyRosterFinalized=false | unverändert, Blob `d707ae94144ddfa4ff60ffeb9289090caeb255e1`; Scoring SettingsHash `sha256:1495de25c56dd51836665d2643ee066a954c3c8941efb6ce518b83e71f137300` (41 aktive Settings). Kein finales Derived-Benchmark. |
| D Usage | `data-canonical/nfl/snap-counts/2026/16.json`, `data-canonical/nfl/player-stats/2026/16.json` | 15/16 Games; NYG@DET fehlt, Finalized=false | unverändert, Snaps `ee030734b261a9e2824d8a6dab372deade1767ca`, Stats `a9ebcf3c20cc6ba766a436799500bdd2e24303a3`; Monday-Gamebook separat, Routes nicht vollständig vorhanden. |

Projection baseline: [24.12.2026 19:36 MEZ, vor erstem Kickoff](https://github.com/Lolindhir/fantasy-app/commit/f4fc76905a1ca681a0f1ccc4a9aab610bed9e867), identischer PWF-Blob wie oben; conditional-on-participation, V4-C/PI1. `public/data/MatchupProjections.json` Week 16 Blob `c1f21216c8dca0023a877dd7fa61cd226be8bda6`. Ursprünglicher Liga-Matchup-Blob `f5f2d0ced41c2cab51c493cce21f273bb6fd2595`; aktueller Readback obige Tabelle. Ex-ante-Blob `f446d8392dde6996ff95a2ba6b63a850f57e3a4c`; externe zeitgenössische Quellen, Capture-Zeit und Grenzen dort. Vorwochendaten: Snap-Blob `0a8847072fad8935dbefaf225a65bc66c2d4b0ea`, Stats `b431e7d78c5599ff550d71d3b2c38ecdd70fde7a`. Externe Zusatzrecherche am 29.12. gesondert bezeichnet; keine Behauptung, diese zusätzlichen Artikel seien vorher konsultiert worden.

## 2. Ergebnis und Modell

Hinspiel um Platz 3 (2 Wochen, W16+17, Full PPR, 13 Slots: 2 QB, 2 RB, 2 WR, 2 TE, 4 FLEX RB/WR/TE, 1 K): **Robert (Mighty Giants) 175,22 : Tim 129,80 (+45,42)**. Marcel 209,82 : Flo 174,02 nach aktualisiertem Ligaimport; eigener Rang 2 unter vier Playoff-Teilnehmern. Flo stand beim ersten Review auf 160,02. Keine Aussage über endgültigen Seriengewinner.

| Kennzahl | Robert | Tim |
|---|---:|---:|
| Modell auf tatsächlich gewerteten Startern | 186,60 | 201,38 |
| Ist | 175,22 | 129,80 |
| Ist − Modell | −11,38 | −71,58 |
| Projektionserfüllung | 93,9 % | 64,5 % |
| Regular-Season PPG | 185,88 | 195,36 |
| MAE (13 Starter, Liga-Ist, vorläufige Diagnose) | 7,10 | 6,54 |
| RMSE | 8,47 | 7,51 |
| innerhalb 90%-PI | 10/13 | 13/13 |

Erwartete Differenz −14,78, tatsächliche +45,42; Swing +60,20. Tim underperformte stark; eigener Score lag ebenfalls unter Modell und Saison-PPG. Slot-Deltas QB +4,92; RB −4,90; WR +30,30; TE −1,60; FLEX +25,70; K −9,00. Bryant, Pickens, McMillan zusammen 80,10 (45,7 % des Scores).

| Slot | Spieler | V4-C | Liga-Ist | Delta | Usage W16 (vorläufig) |
|---|---|---:|---:|---:|---|
| QB | Patrick Mahomes | 18,14 | 14,84 | −3,30 | 23/35 für 196, 2 TD, 1 INT |
| QB | Shedeur Sanders | 10,06 | 14,68 | +4,62 | 23/37 für 232, 1 TD, 14 Rush Yards |
| RB | Kyle Monangai | 12,45 | 8,30 | −4,15 | 43 % Snaps, 13 Carries, 2/2 Targets, 63 Total Yards |
| RB | Kenneth Walker III | 22,19 | 17,10 | −5,09 | 70 %, 20 Carries, 3/4 Targets, 81 Total Yards, 1 rec TD |
| WR | Tetairoa McMillan | 16,59 | 21,70 | +5,11 | 87 %, 10/15 für 117, 44,1 % TS |
| WR | Pat Bryant | 12,30 | 27,10 | +14,80 | 73 %, 10/11 für 131, TD, Fumble lost |
| TE | Trey McBride | 16,78 | 4,20 | −12,58 | 81 %, 2/9 für 22, 29 % TS, 116 Air Yards |
| TE | Harold Fannin Jr. | 12,55 | 10,90 | −1,65 | 85 %, 5/8 für 59, 22,9 % TS |
| FLEX | George Pickens | 15,40 | 31,30 | +15,90 | 87 %, 10/15 für 93, 2 TD, 37,5 % TS, 162 Air Yards |
| FLEX | Malik Nabers | 15,02 | 6,60 | −8,42 | Gamebook: 3/8 für 34, 2 Rush Yards; Snaps/Routes fehlen |
| FLEX | Ladd McConkey | 10,91 | 10,20 | −0,71 | 79 %, 5/6 für 52, 20 % TS |
| FLEX | Cam Skattebo | 12,89 | 4,30 | −8,59 | Gamebook: 5 Carries für 16, 2/2 für 7; Snaps/Routes fehlen |
| K | Ka'imi Fairbairn | 11,32 | 4,00 | −7,32 | 1/3 FG, 2 PAT |

Tim: Jordan Love 17,20; Caleb Williams 7,40; Gibbs 24,40; Javonte Williams 5,90; Lamb 11,20; Higgins 7,30; LaPorta 5,50; Juwan Johnson 11,20; Jacobs 5,60; KC Concepcion 5,50; Stevenson 8,40; Ayomanor 7,20; McPherson 13,00. Besonders Williams (QB), Javonte, Lamb, Higgins und Jacobs unter Modell.

Ex-post-Projektionssortierung (unter Ausschluss bereits bekannter Ausfälle Nacua/Barkley/Brown und IR/Taxi): 173,96 Ist, 192,30 projiziert; gegenüber tatsächlichen Startern nur Daniels statt Sanders (−1,26). Nicht als chronologisch vollständige Modellstrategie ausgeben: Brown-Out am Samstag, individuelle Locks und tatsächliche AutoSubs nicht vollständig rekonstruiert. Ohne Availability-Filter würde die konditionale Modelloptimierung sogar Nacua und Brown aufstellen. Modell- und Availability-Ebene getrennt, kein V4-C-Fix abgeleitet. Unser Modell wurde bei der dokumentierten Week-16-Empfehlung nicht als Entscheidungsbasis verwendet.

## 3. Externe Modell-/Quellen-Diagnose

RotoWire-Werte aus dem datierten Samstag-Nachtrag (keine nachträglich aktualisierte Webseite als damaliges Ranking); gleiche zehn Spieler, Liga-Ist als Diagnose, Provider-Scoring nicht vollständig harmonisiert (insbesondere QB).

| Spieler | V4-C | RotoWire | Ist |
|---|---:|---:|---:|
| Mahomes | 18,14 | 23,5 | 14,84 |
| Sanders | 10,06 | 22,1 | 14,68 |
| Daniels | 15,76 | 19,8 | 13,42 |
| McConkey | 10,91 | 13,4 | 10,20 |
| Meyers | 9,94 | 11,0 | 15,60 |
| Skattebo | 12,89 | 11,8 | 4,30 |
| Hall | 10,87 | 12,5 | 8,00 |
| Warren | 10,14 | 11,2 | 21,30 |
| Sampson | 9,95 | 8,3 | 8,60 |
| Love | 8,78 | 6,8 | 13,80 |

MAE für diese zehn: V4-C 4,56, RotoWire 5,97; sieben Skill-Spieler 5,05 vs 5,31. Kleine nicht repräsentative Stichprobe und Scoring-Differenzen, daher keine allgemeine Rangfolge. FantasyPros ECR und LeagueLogs sind nicht unabhängig voneinander; einzelne FantasyPros-Experten divergieren, nicht separat als unabhängige Provider zählen. Stoned Lack Folge 620 + Aftermath vor Lock siehe Ex-ante; **ausstehender Postgame-Rückblick nicht enthalten**.

## 4. Decision-Opportunity-Matrix und Same-Information-Re-Decision

| Entscheidungsepoche (MEZ) | Tatsächliche Evidenz/Optionen | Ergebnis und Prozess |
|---|---|---|
| Do HOU@PHI | Fairbairn gespielt, Harrison Bank; vollständige Originalwahl vor Donnerstag fehlt | Harrison 18,6 kein nachgewiesener Decision Regret; kein nachträglicher Startcall |
| Fr 25.12. ca. 18:09–18:46 vor 19:00 GB@CHI | Swift-Trade bestätigte RB-Lücke; ECR Skattebo RB22/Monangai RB26; SL Monangai RB21/Skattebo etwa RB24–26; Athlon FLEX50/81; Monangai früh RB hält Brown-FLEX-Absicherung offen | Monangai korrekt vertretbar; 8,3 vs Skattebo 4,3, beide nach Brown-Ausfall tatsächlich gestartet. +4 kein eigenständiger Lineup-Gewinn. |
| Fr vor BUF@DEN 22:30 | Bryant WR14 ECR, aktueller Rolle folgend | guter Call (27,1); spätere TD-Serie nicht als Vorwissen |
| Sa ca. 17:10 und nach 21:17 vor 22:30 CIN@IND | Brown Q, erwartete Aktivität widersprüchlich; offiziell inactive 21:02; Skattebo priorisiert, Warren spielte im gleichen Zeitfenster wie Brown und war noch legal verfügbar, Meyers/Hall/Sampson/Love ebenfalls Kandidaten | Brown-Out korrekt behandelt; Skattebo 4,3, Warren +17,0, Meyers +11,3, Love +9,5, Sampson +4,3, Hall +3,7 ex post. Auswahl Skattebo vertretbar, aber erneuter vollständiger FLEX-Boundary-Vergleich (bes. Warren) nicht hinreichend dokumentiert. Kein sicherer Process Regret allein wegen Ergebnis; möglicher Decision Regret / erkannte Prozesslücke. |
| Sa vor 02:00 WAS@MIN (So) | Daniels als Backup-Pfad für Mahomes; AutoSub unbestätigt | Daniels 13,42, später nicht mehr als neu verfügbare Alternative behandeln |
| So 27.12. vor 19:00 | Sanders QB20 vs Daniels QB21 ECR, RotoWire Sanders 22,1 vs Daniels 19,8; beide entsprachen dem früheren Plan, Daniels schon gelockt | Sanders 14,68 vs Daniels 13,42; vertretbarer ursprünglicher Call auch ohne späteren Score; Stack Fannin kein Erwartungswertbonus |
| So 18:15–18:20 | McConkey vs Meyers: FP WR22/24, RotoBaller WR17/24, Fitzmaurice FLEX47/52, Erickson 45/64, Derek Brown 74/57; Athlon 49/46, SL eher Meyers; RotoWire 13,4/11,0; subjektive Präferenz 60:40 McConkey; Tre' Harris inactive | 10,2 vs 15,6 (+5,4 Outcome Regret). McConkey 6 Targets vs Meyers 4, Meyers TD +15 Rush Yards; ohne TD 9,6. Same-information: knapper McConkey-Call vertretbar, kein eindeutiger Fehler. Meyers blieb bis JAX-Lock als Skattebo/Nabers-Alternative. |
| So früh bzw. vor KC 22:25 | Walker vs Hall deutlicher ex-ante Vorsprung (FP RB4/RB27); McBride/Fannin statt Warren beibehalten, Warren bereits gelockt | Walker 17,1 vs Hall 8,0; richtige ursprüngliche Wahl. McBride 4,2 trotz 9 Targets, Fannin 10,9; Warren nicht rückwirkend für Sunday-Spiel disponibel. |
| Mo vor JAX/DAL 02:20 | geplante Meyers/Thomas-AutoSubs und eventueller Skattebo-Recheck | Keine belegte finale Neubewertung oder Ausführung. Nicht als nachgewiesenen Fehler behaupten. |
| Di vor NYG@DET 02:15 | Skattebo ohne Game Designation, Nabers nicht als inactive dokumentiert; späte Absicherung geplant | tatsächliche Starter Skattebo/Nabers bestätigt; Paarungen und manuelle Kontrolle nicht belegt. |

Warren ex ante zusätzlich überprüfbar: [FantasyPros Derek Brown, 24.12.](https://www.fantasypros.com/nfl/notes/525785/tyler-warren-2026-week-16-outlook.php) (28,4 % TS / 36,8 % First-Read in drei Richardson-Starts, günstiges CIN-Matchup), [DraftSharks Week 15](https://www.draftsharks.com/fantasy-football-news/85084/tyler-warren-commands-10-targets-settles-for-fringe-te1-finish) (10 Targets, schwache Team-Passoffense). Erst im Postmortem zusätzlich geprüft, keine Behauptung ursprünglicher Konsultation; vor Lock veröffentlichte Gegenhypothese. Bestehende gemeinsame FLEX- und Reversal-Regeln anwenden, keine TE-bias-Regel ergänzen. Skattebo 19 Touches in W15 vs 7 in W16, Detroit starke Run Defense, Tracy-Konkurrenz, geringe Receiving-Usage; [Giants Injury Report 26.12.](https://www.giants.com/news/injury-report-statuses-for-giants-vs-lions); kein Beleg eines In-Game-Exits oder anhaltender Erkrankung als Ursache. [Bengals offizielle Inactives 26.12. 15:02 ET](https://www.bengals.com/news/bengals-colts-inactives-week-16-2026) heute nachgeprüft, damals sekundäre Meldung und Nutzermeldung. [NFL Gamebook NYG/DET](https://static.www.nfl.com/image/upload/v1798518528/gamecenter/ac9e4d51-4feb-11f1-abca-2c54536568a9.pdf#page=2) post-lock. [McConkey Pregame Outlook](https://www.fantasypros.com/nfl/notes/525818/ladd-mcconkey-2026-week-16-outlook.php), [Meyers offizieller Log](https://www.jaguars.com/team/players-roster/jakobi-meyers/logs/), [Meyers postgame NBC](https://www.nbcsports.com/fantasy/football/player-news/2026-12-28/jakobi-meyers-finds-end-zone-on-four-looks-in-win).

## 5. Rosterweiter Outcome und Usage

| Spieler außerhalb Starter | Bereich im W16-Review | Ist | Usage / Einordnung (Snaps, Carries, Targets, REC sofern belegt) |
|---|---|---:|---|
| Tyler Warren | Bank | 21,3 | 90 %, 10 TGT, 7/83/TD; W15 87 %, 10 TGT |
| Antonio Williams | Taxi | 21,3 | 79 %, 5/6 für 103/TD; W15 44 %, 5 TGT; nicht frei aktivierbar |
| Marvin Harrison Jr. | Bank | 18,6 | 72 %, 6/8 für 66/TD; W15 52 %, 5 TGT |
| Jakobi Meyers | Bank | 15,6 | 68 %, 4/4 für 41/TD + 1/15 rush |
| Jeremiyah Love | Bank | 13,8 | 48 %, 13 Carries, 3/3 für 42; 108 Total Yards, angekündigte Begrenzung |
| Jayden Daniels | Bank | 13,42 | 13/19 für 218/TD, 7 Rush Yards |
| Chris Bell | Taxi | 10,6 | 90 %, 4/5 für 32, 1/34 rush |
| Jaylen Waddle | Bank | 9,9 | 61 %, 5/8 für 49 |
| Dylan Sampson | Bank | 8,6 | 69 %, 8 Carries, 4/5 für 18; W15 55 %; Rückkehr Judkins nicht automatisch Rollenverlust |
| Germie Bernard | Bank | 8,3 | 90 %, 3/6 für 53 |
| Breece Hall | Bank | 8,0 | 60 %, 21 Carries, 2/3 für 15; W15 39 %/13 Carries; Rollen-Recheck |
| Colston Loveland | Bank | 5,2 | 63 %, 3/5 für 22 |
| Brian Thomas Jr. | Bank | 3,5 | 59 %, 1/4 für 25 |
| Jonathon Brooks | Bank | 2,5 | 23 %, 6 Carries, 1 TGT, 0 REC |
| Adonai Mitchell | Bank | 0,0 | 63 %, keine TGT im vorliegenden Feed |
| Chase Brown | Bank | 0,0 | inactive |
| Saquon Barkley | Bank | 0,0 | inactive |
| Puka Nacua | Bank | 0,0 | season-ending injury |
| Jaxson Dart | Reserve | 0,0 | kein Usage-Beleg im aktuellen Feed (NYG@DET fehlt) |
| Tyler Shough | Reserve | 0,0 | keine Usage-Zeile |
| De'Zhaun Stribling | Reserve | 0,0 | keine Usage-Zeile |
| Davante Adams | Reserve | 0,0 | Ausfall |
| Alec Pierce | Reserve | 0,0 | keine Usage-Zeile |

Rosterbereiche aus der historischen Woche/Ex-ante, nicht als lückenloser Eligibility-Zeitpunkt ausgeben. Routes/Participation fehlen rosterweit, Monday-Gamebook ersetzt keine finalisierte harmonisierte Usage-Quelle. Fehlende Zeile ist keine belegte Null-Usage. Barkley [offizielle Inactives](https://www.philadelphiaeagles.com/news/texans-vs-eagles-inactives-nfl-week-16-thursday-night-football-christmas-eve-saquon-barkley-nolan-smith-joe-milton), Nacua [vor/um Kickoff publizierter Bericht](https://www.reuters.com/sports/nfl/rams-seahawks-vie-big-present-christmas-get-together--flm-2026-12-25/).

Dynasty-Hypothesen: Bryant (W13–16 409 Receiving Yards, 5 TD, W15 9/ W16 11 Targets) steigt über bloße TD-Serie hinaus; [Broncos Logs](https://www.denverbroncos.com/team/players-roster/pat-bryant/logs/), [Pregame FP](https://www.fantasypros.com/nfl/notes/525810/pat-bryant-2026-week-16-outlook.php), [RotoBaller](https://www.rotoballer.com/player-news/pat-bryant-enters-wr2-territory-against-buffalo/2029893), [DraftKings](https://dknetwork.draftkings.com/2026/12/23/wr-start-sit-week-16-fantasy-football-wide-receiver-picks-2026/). McMillan 44,1 % TS, 21,7 ohne TD selbst im vorher schwierigen Matchup; Pickens 37,5 % TS, 162 Air Yards, 31,3 vs Lamb+Javonte 17,1; Konkurrenz und Korrelation, kein deterministischer Stack. McBride trotz 4,2 9 Targets/116 Air Yards; QB Carson Beck vorab bekannt, [FP Beck](https://www.fantasypros.com/nfl/notes/525840/carson-beck-2026-week-16-outlook.php), [postgame NBC](https://www.nbcsports.com/fantasy/football/player-news/2026-12-27/mcbride-turns-nine-targets-into-22-yards-vs-no); kein nachgewiesener Verlust der Primary-TE-Rolle. Warren als echter gemeinsamer FLEX-Kandidat mit hoher Opportunity, Fannin stabil. Modelleffekt junger Spieler bei rollenveränderter Historie als Forschungshypothese, nicht neuer Modell- oder Player-Rating-Standard.

## 6. Ex-post-Potenzial und Prozessbewertung

| Szenario | Ist | Gap zu tatsächlichem Lineup | Status |
|---|---:|---:|---|
| tatsächliche Starter | 175,22 | – | Liga-Ist |
| nach Modell sortiert, Availability-bereinigt | 173,96 | −1,26 | statische Gegenrechnung, kein zeitgenauer Live-Plan |
| aktiver Best Ball | 221,12 | +45,90 | 79,24 % Effizienz; Ex-post-Oracle |
| kontrollierter Best Ball inkl. Taxi/Reserve | 232,22 | +57,00 | 75,45 % Effizienz; theoretisches Maximum inkl. Taxi |

Aktiver Oracle: Mahomes, Sanders, Walker, Love, Pickens, Bryant, Warren, Fannin, Fairbairn; FLEX McMillan, Harrison, Meyers, McConkey. Gesamter kontrollierter Oracle: Antonio Williams statt McConkey. Taxi-Promotion vorausgesetzt, nicht in historischem Late-Swap-Plan unterstellen. Tim theoretisch 178,98 (aktive und volle Variante identisch), Gap 49,18, Effizienz 72,52 %. Tim hätte selbst optimal nur +3,76 gegenüber Roberts tatsächlichem Score erzielt. Zwei zeitlich plausible, voneinander unabhängige Gegenrechnungen: Samstag Warren statt Skattebo +17,00 und Sonntag Meyers statt McConkey +5,40 = 197,62 (+22,40), Vorsprung 67,82. Kein Rückschluss des gesamten Best-Ball-Gaps auf Fehler.

Fünfstufiges Management-Audit (vorläufig): Strategy Alignment gut: legale Aufstellung ohne kurzfristige Asset-Opfer trotz strategisch beendetem 2026-Fenster. Evidence Quality: gute dokumentierte externe Konsens-/Gegenmeinungen und zeitliche Epochen, unvollständiges rosterweites Usage-/Weather-/Route-Capture, Donnerstag und letzte Locks fehlen. Rule Compliance: Brown-Availability-/Lock-Handling belegt; vollständige FLEX-Reversal-Prüfung bei Brown-Out und späterem Meyers-Fenster unvollständig dokumentiert, tatsächliche AutoSubs unbestätigt. Decision Quality: Monangai, Sanders, Bryant, Walker, McBride/Fannin vertretbar bis gut, McConkey knapp vertretbar; Warren hätte stärker als FLEX-Alternative geprüft werden müssen (möglicher Process Regret, nicht aus TD-Outcome ableiten). Outcome Quality: guter Hinspielvorsprung, eigene Projektion unterschritten, Tim deutlich unter Modell; junge Spielerrollen ermutigend. Kein zusammengesetzter Score.

## 7. Offene Ergänzungen und Übergang

- Roberts angekündigtes Detailfeedback und Stoned Lack Week-16-Rückblick erhalten, separat datiert interpretieren; bestehende Chat-Befunde nicht als Quellen-Takes überschreiben.
- Recheck aller Gates bei vollständigen PWF-Actuals/Snaps/Stats, Montag-Spiel und stat corrections; Modell-/Best-Ball-Benchmark nur nach Reconciliation finalisieren.
- Prüfen, ob weitere Pregame-Quellen, Routes/Air Yards, Wetter/AutoSub-Ausführungen belastbar rekonstruierbar sind. Fehlende Originaldaten nicht erfinden.
- Spielerentwicklung in W17 berücksichtigen, nicht blind extrapolieren; Warren positionsneutral im FLEX-Pool, vollständiges Boundary-Reversal bei neuer Availability, Bryant/Rollenentwicklung und Hall/Love/Sampson neu prüfen; keine Modell- oder Statistik-Implementierung freigegeben.
- Week 17 separate Akte initialisieren, Vorlauf nicht vom finalen Postmortem abhängig machen. W17 keine konkrete Aufstellung empfohlen; +45,42 erlaubt bei knappen Alternativen verlässliches Volumen zu bevorzugen, keine übertriebene Konservativität oder Asset-Opfer. Exakte Tiebreaks und Siegchance in diesem Review nicht bestimmt.

**Status bei Speicherung:** vorläufig. Fachliche Abschlussbewertung, Podcast und Nutzerfeedback ausstehend; nachfolgende Ergänzung als datierter Nachtrag in dieser Akte, frühere Befunde erhalten.

## 8. Datierter Nachtrag 29.12.2026 (MEZ) – Stoned Lack #621, Nutzertranskript und Forschungsableitungen

**Capture:** Nutzer hat das Transkript `Eingefügter Text(20261229-114431).txt` (Stoned Lack Folge 621, Monday Night noch nicht gespielt; Zeitmarken beziehen sich auf dieses Transkript, exaktes Veröffentlichungs-/Capture-Zeitfenster nicht unabhängig verifiziert) bereitgestellt und die Übernahme der Erkenntnisse in das Postmortem ausdrücklich freigegeben. Quelle ist als überwiegend Redraft-orientierte qualitative Nachlese zu behandeln. Dies ist eine entscheidungsbezogene Interpretation, keine vollständige Podcast-Extraktion, kein Source-Package und keine bestätigte Sprecher-Diarisierung. ASR-Namen anhand der bereits bekannten Spieler/aktueller Repository-Zeilen aufgelöst, unsichere Behauptungen nicht als NFL-Fakten übernommen. W16: `post_lock_only`; für W17 neue vorläufige Evidenz, keine finalen W17-Rankings, keine rückwirkende Änderung von W16-Ex-ante. Kein Nutzerfeedback zu seinen persönlichen Entscheidungen vorweggenommen.

**Datenrecheck zur Nachlese:** W16 Matchup, PWF, Snap Counts und Player Stats weiterhin identische Blobs zu Abschnitt 1. 175,22 : 129,80 (+45,42), PWF Actuals 854 unavailable, Snap-/Stats 15/16 Games; Derived-Finalität weiterhin nicht gegeben. Zahlen unten sind Liga-Ist oder beobachtete (nicht final zertifizierte) NFL-W16-Aggregate. Auch nach Verarbeitung der Quelle bleibt das Postmortem vorläufig.

### 8.1 Allgemeiner Spieltagskontext

#621 08:05–09:22: Hosts berichten eine FantasyPoints-bezogene Auswertung, nach der Starter vor Monday Night nur 72 % ihrer saisonüblichen Produktion erreichten (schlechtester W16-Drop-off seit 2000 laut Quelle). Originalauswertung/Definition, Population und Scoring nicht unabhängig bestätigt, daher nur attribuierter Kontext, kein Liga- oder Model-Benchmark. Unser Robert 175,22 / RS-PPG 185,88 = 94,3 %, Tim 129,80 / RS-PPG 195,36 = 66,4 %. Andere Population/Full PPR/Starterformat als Podcast; nicht direkt als identischer Vergleich behandeln. Eigenes Ergebnis unter eigener Norm, Tim erheblich stärker darunter; Bryant/Pickens/McMillan kompensierten Ausfälle im übrigen Lineup. Keine generalisierte Kausal- oder Kaderrobustheitsbehauptung aus einer Woche.

### 8.2 Eigene Spieler – neue Quellenevidenz und Konsequenzen

| Spieler / Zeitmarke | Quellenbeobachtung (attribuiert) und Datenabgleich | Bewertung W16 / W17 / Dynasty |
|---|---|---|
| Ladd McConkey / Quentin Johnston, 14:02–14:50 und 1:47:43–1:50:03 | Hosts sehen Johnston mit zunehmender Usage und geändertem Coaching vor McConkey, W17 KC schwierig; kein finaler Rank. W16 McConkey 6 TGT/5 REC/52 YDS/0 TD = 10,2; Johnston 7/6/34/1 = 15,4, ohne direkten TD 9,4. McConkey ohne TD geringfügig produktiver, Johnston leicht mehr Targets. W16-Ex-ante #620 hatte schon First-Read-Share 32 % QJ vs 19 % McConkey (Quellenangabe) und SL Meyers vor McConkey dokumentiert. | McConkey/Meyers bleibt enger, vertretbarer ursprünglicher Call; fehlende stärkere Gewichtung des Rollenwarnsignals ist eine überprüfbare Prozessfrage, kein eindeutiger Fehler. W17 nicht automatisch FLEX; frische Usage, QB/Matchup und gesamter legaler RB/WR/TE-Pool. Dynasty: mögliche Rollenänderung, kein pauschales Downgrade. |
| Tyler Warren, 1:43:49–1:44:12 | Positiver W16- und W17-Start-Take. W16 10 TGT/7 REC/83 YDS/1 TD = 21,3, ohne TD 15,3; 90 % Snaps, W15 10 TGT; Modell 10,14. Zwei Wochen Opportunity, nicht nur TD-Resultat. W15 10 Targets und vor Lock publizierte Richardson-/Matchup-Gegenhypothese (Abschnitt 4); erst nachträglich nachgeprüfte Quellen nicht als damals konsultiert ausgeben. | Wichtigste potenzielle Prozesslücke bleibt erneuter vollständiger FLEX-Vergleich nach Brown-Out (Warren war noch verfügbar). Nicht der Punktedelta allein, sondern schon zuvor erkennbare Opportunity rechtfertigt erneutes Prüfen. W17 vollwertiger gemeinsamer FLEX-Kandidat, ohne TE-Positionsbias. |
| Jeremiyah Love, 1:12:00–1:14:56 | Hosts positiv zum Comeback; ein Top-24-W17-RB-Take, frühe Usage laut Quelle, spätere weitere Opportunity möglich. W16 13 Carries/66 YDS, 3 TGT/3 REC/42 YDS = 13,8 ohne TD, 108 Scrimmage YDS. Allgeier weiterhin 10 Carries + 2 TGT. Hosts uneinig bezüglich früher Redraft-Draftposition 2027, Warnung vor kleinen Samples/Offense/Coaching. | W16 Bank vertretbar nach Rückkehr; W17 höherer RB/FLEX-Prüfbedarf gegen Monangai/Skattebo/Hall/Sampson/Brown/Walker und übrige legale Alternativen. Dynasty positiv, kein automatisches langfristiges Upgrade aus einem Spiel. |
| Breece Hall / Braelon Allen, 1:29:10–1:31:44 | Hall 21 Carries/3 TGT, Allen 20/1. Hall 51,2 % der Carries dieser beiden (nicht Team-/gesamte RB-Share); Podcast beschreibt Allen später stärker, Ursache/Game Script offen. Hall 8,0 Liga-Ist; 21 Carries trotz Split, kein automatischer Workhorse-Nachweis. Hosts vorsichtig gegen MIN, tendenziell Allen vor Hall. | W16 Bank vertretbar; W17 Rollenstabilität, Verteilung, Receiving und Gegner neu prüfen. Dynasty offene Konkurrenzsituation, keine Redraft-getriebene Veräußerung. |
| Antonio Williams, 51:22–55:53, 1:55:42–1:56:26 | Hosts sehen W17 als mögliche FLEX-Alternative, gute jüngere Produktion, aber begrenztes absolutes Target-Volumen und Team-/QB-/Konkurrenzkontext; diskutieren Redraft-Value 2027. W16 6 TGT/5 REC/103 YDS/1 TD. Taxi laut letzter Roster-Evidenz, nicht legaler aktiver Starter ohne Promotion. | Positiver Dynasty-Entwicklungsfall; nachhaltige Rolle noch zu belegen. Keine kurzfristige Aktivierung oder Asset-Opfer; nicht als verpasster frei verfügbarer Starter zählen. |
| Pat Bryant, 1:50:10–1:50:18 | Einer der zentral genannten Denver-Spieler; keine neuen belastbaren Detailranks. W16 11 TGT/10 REC/131 YDS/TD, W15 9 TGT. | Bestätigung des positiven Rollen-/Startsignals, nachhaltige Usage und NE-Matchup neu prüfen. Kein TD-Streak-Extrapolieren. |
| Tetairoa McMillan, 56:19–56:38 | Positive Einschätzung trotz schwerem Matchup; Vertrauen auch gegen SEA. 15 TGT/10 REC/117 YDS, 21,7 ohne TD, 44,1 % TS. | W16 Start plausibel; W17 starke Ausgangslage, keine absolute Lock-Empfehlung vor Quellencheck. |
| George Pickens, 44:56–50:43 | Starke Rolle/Produktion gegen gute Defenses; mögliche veränderte gegnerische Coverage von Lamb, Hosts selbst unsicher. 15 TGT/10 REC/93 YDS/2 TD, 31,3 / 19,3 ohne direkte TD. | Positives Signal, nicht dauerhafte WR1-Übernahme beweisen; DAL-Konkurrenz und gemeinsame Abhängigkeit mit Tims Spielern prüfen. |
| Harold Fannin Jr., 1:19:14–1:20:17; 57:25–57:41 | Sicherster Browns-Start laut Hosts; ein Host räumt frühere Unterschätzung ein. 8 TGT/5 REC/59 YDS, 10,9. | Positives Rollensignal; W16 Start plausibel, kein automatisches Ausschließen von Warren im FLEX. |
| Trey McBride, 57:01–59:30 und 1:09:28–1:11:50 | Elite-TE-Kontext; schwache QB-/Offense-Situation, kein nachgewiesener Rollenverlust. Podcast-Transkript uneindeutige Wortzahl um Targets, kanonische Daten 9 TGT/2 REC/22 YDS, 116 Air Yards, 4,2. | W16 Start vertretbar; keine Abwertung allein anhand eines schlechten Ergebnisses, QB-Qualität/Matchup W17 prüfen. |
| Kyle Monangai, 36:58–38:47 | Solider Ausgang für die erwartete Rolle in schwachem Bears-Game Script; Podcast-Score ca. 8,5, Liga-Ist 8,3 (Scoring nicht gleichsetzen). 13 Carries/2 Targets. | W16 Wahl im Kontext des leeren RB-Slots/Locks plausibel; W17 Vergleich mit gesamter RB/FLEX-Grenze. |
| Shedeur Sanders / Dylan Sampson, 1:19:14–1:20:52 | Skepsis zur Browns-Offense/QB nach Rückschlag und aufgeteiltem Backfield. Sampson 8 Carries/5 TGT, 69 % Snaps, 8,6 Liga-Ist; Podcast keine sichere exakte Rangfolge seiner Rolle. | Sanders W16 enger vertretbarer Call, W17 QB-Paar neu prüfen; Sampson positive Usage nicht gleich sichere Starterrolle, Konkurrenz/Judkins verifizieren. |
| Kenneth Walker III, 1:52:17–1:52:51 | Laut Hosts trotz schwierigem Umfeld solides Finish; W16 20 Carries/4 TGT/3 REC/Receiving TD, 17,1 Liga-Ist. | W16 vertretbar/gut, W17 relative Rollenstabilität prüfen, kein automatischer Handcuff-Zukauf im Dynasty-Kontext. |

### 8.3 Gegner Tim / Matchup-Risiko

- DAL, 44:12–50:57: Lamb zuletzt schwächer (W16 8 TGT), möglicher Coverage-/Konkurrenzkontext; Concussion-Protokoll laut Quelle, vor W17 offiziell bestätigen. Keine unbelegte Motivation („kein Bock“) oder tatsächliche In-Game-Verletzung von Javonte Williams behaupten. Javonte W16 wiederholt ausgetauscht laut Quelle, 11 Carries/2 TGT; Ursache nicht bestätigt. Pickens auf Roberts Seite schafft gemeinsame DAL-Abhängigkeit, keine mechanische negative Korrelation oder Risikominderung behaupten.
- Caleb Williams 36:58–38:47: schwaches Game Script, Start laut Hosts nachvollziehbar. KC Concepcion 1:19:14–1:20:52: jüngere schwache Produktion/Offense, weiterhin mögliche tiefe FLEX-Region, kein endgültiger W17-Rank. Stevenson 1:36:18–1:38:03: weiter möglicher Start gegen Denver und ungefähr RB20er-Region (vorläufige Quelleneinschätzung).
- Detroit/NYG: Aufnahme vor deren W16-Spiel. Aussagen zu Gibbs, LaPorta, Nabers, Skattebo etc. während der Folge sind vorherige Erwartungen, keine Spielnachlese. Nicht zur rückwirkenden Begründung eigener Entscheidungen verwenden.

### 8.4 Forschung und Prozess – Einzelfälle als Hypothesengenerator

- **Recent Role & Opportunity Dynamics:** #1451 zentral, [Kommentar 8177325239](https://github.com/Lolindhir/fantasy-app/issues/1451#issuecomment-8177325239) nachweislich vorhanden (Body-Update seinerzeit nicht verifiziert); #697 konditionale Player-Prognose, #1785 separates Rating. Antonio Williams (55:17–55:53), Johnston (1:48:38–1:49:16), Bryant/Warren gegen längerfristige Historie sind Entwicklungsfälle, McBride Gegenbeispiel. Adaptive Gewichtung/Change-Point, positionsbezogene Usage, Coaching/Konkurrenz nach Coverage-/As-of-Prüfung testen, keine automatische Formkorrektur.
- **Situative Usage / Spielphasen:** [#1780](https://github.com/Lolindhir/fantasy-app/issues/1780), operativer Research-Owner, und [CP1](https://github.com/Lolindhir/fantasy-app/blob/main/research/nfl-games/2026/2026-12-02-situative-player-usage-cp1.md) enthalten bereits Pre-play Score/Clock/WP, competitive-game-state vs Garbage-Time-Sensitivität, Drive, Down, Red Zone/Goal Line, Führung/Rückstand, Kontrollfälle und echte On-field-Evidenz als Voraussetzung für situative Snaps. #1785 Opportunity Quality und Environment; #1451/#697 spätere unabhängige Prognosevalidierung. Originalasset-Replay dort noch blockiert, keine Timeline/Ergebnisse behaupten.
- Neue W16-Fälle: Estime (1:02:11–1:05:48) laut Hosts 8 seiner Touches in den letzten drei Drives bei 31:15, aber frühe Goal-Line-Opportunity; Hall/Allen zeitliche Rotation; Love/Allgeier frühe Rückkehr-Usage; Tuten/Dobbins (1:39:17–1:43:46) bereits in ersten Drives geteilt, nicht nur Garbage Time; Henry/Hill (1:21:01–1:25:56) unterschiedliche Downs und Receiving. Alles zunächst attribuierte Hypothesen, erst echter PBP-/Participation-Join prüft sie. Unterschieden werden müssen absolute Wochen-Snaps, situative Snap Share (On-field, nicht aus Touches geschätzt), Opportunity-Anteile und beobachtete Fantasy-Produktion je pre-play Game State (TD/Non-TD getrennt). Explizite Erweiterungsfrage: letztere Produktionsaufteilung über zentralen Scorer/Contributions plausibilisieren und mit offiziellem Total abgleichen, nicht aus bloßer Opportunity ableiten; keine pauschale Abwertung oder Entfernung gültiger Garbage-Time-Punkte. PBP-Research bleibt #1780, Prediction-Transfer #1451/#697, Rating-Synthese #1785, neutrale beobachtete Score-Fakten #2065. Keine neue Modell-, Daten- oder Regelimplementierung beschlossen.
- **TD-Abhängigkeit:** #1451/#1785 bestehende TD-Hypothesen, #2065/ADR-125 neutrale TD-/Non-TD-Fakten. McConkey/QJ, Warren, Love, Henry, Tuten und Committee-Backfields zeigen den Unterschied zwischen tatsächlicher Rolle und TD-Effizienz. Non-TD ist kein garantierter Floor; TD-Rolle wertvoll. 
- **Environment/Coaching:** Hosts äußern Hypothese schwacher Offenses plus neuem Coaching Staff als schwieriges Umfeld (55:23–55:53, 1:14:10–1:14:56, 1:24:10–1:25:56). Keine pauschale Abwertung; optional positions-/rollenbezogenen Interaktionseffekt und prognostischen Mehrwert im vorhandenen Research prüfen, zeitlich sauber und ohne Doppelgewichtung.
- Quelle betont Ceiling und Handcuffs für Redraft-Finale (43:48–44:04, 1:26:19–1:28:35, 1:54:10–1:55:22). Nicht auf unseren +45,42-Serienvorsprung, Transaktionssperren, Taxi/Reserve oder 2027-Reload übertragen. Keine AutoSub-, Trade-, Add/Drop- oder Taxi-Ausführung.

**Aktualisiertes vorläufiges Urteil:** Bryant/McMillan/Pickens, Monangai, McBride/Fannin und Hall-Bank unverändert nachvollziehbar; Love-Bank nach Injury-Return vertretbar. McConkey/Meyers enger vertretbarer Call, Rollenwarnung stärker prüfen; Warren-FLEX-Reversal nach Brown-Out wichtigste mögliche Prozesslücke, nicht aufgrund des nachträglichen TDs allein. Review-Status bleibt vorläufig; Podcast-Nachlese eingeordnet, Roberts persönlicher Rückblick und Finalitätsrecheck fehlen. W17-Nachtrag separat; keine neue konkrete Aufstellungsempfehlung oder Entscheidung.

## 9. Owner Review (Robert) – datierter Nachtrag 29.12.2026 (MEZ)

**Provenienz:** Roberts eigener rückblickender Chat-Beitrag nach W16 sowie anschließende Präzisierung zur Unabhängigkeit der KI. Zur Aufnahme ausdrücklich freigegeben. Keine nachträgliche Rekonstruktion seiner damaligen Bauchentscheidungen und keine Zuschreibung der bisherigen Assistentenbewertung an Robert. Persönlicher Review jetzt erhalten; getrennt von W16-Ex-ante, Ergebnis und Assistenten-Review.

| Bereich | Roberts Einschätzung (eigene Aussage paraphrasiert) |
|---|---|
| Gesamt | Grundsätzlich mit Entscheidungen und Aufstellung zufrieden; objektiv keine übermäßig hohe Punktzahl, mehr Punkte wären möglich gewesen. |
| Swift-Trade / Monangai | Zufrieden mit kurzfristigem Swift-Wechsel und Monangais Einsatz. Im selbst gesehenen Spiel wurde Monangai nach eigener Beobachtung vor Swifts TD kurz vor der Endzone gestoppt; theoretisch hätte es auch Monangai statt Swift als TD-Scorer treffen können. Das stützt aus Ownersicht die Vertretbarkeit des Einsatzes und illustriert Ergebnisvarianz. Die konkrete Sequenz ist Eye-Test/Ownerbericht, nicht unabhängig play-by-play verifiziert; keine gesicherte kontrafaktische Punktedifferenz und kein Scoring-Rewrite. |
| Zusammenarbeit | KI sehr/außerordentlich hilfreich, Informationen aus seiner Sicht angemessen berücksichtigt. Im Vergleich zu früher verlässt er sich deutlich stärker auf die KI; eigenes Bauchgefühl kommt weniger zur Geltung, deren langfristigen Effekt sieht er noch offen. |
| Informationsgewichtung | Eigenes Projektionsmodell nicht überbewerten. Stoned Lack als wertvolle ergänzende Informationsquelle wahrgenommen. |
| FLEX | Bei kurzfristigem Ausfall nicht positionsgleich ersetzen, sondern positionsübergreifende Möglichkeiten konsequenter berücksichtigen; Warren als Beispiel einer durchgerutschten Alternative. |
| Ergebnisschwankung | Einzelne schlechte Leistungen, etwa McBride, sind Teil der Ergebnisvarianz; grundsätzliche Zufriedenheit trotz nicht außergewöhnlichem Score. |
| Anti-Anchoring | Robert berichtet, dass die KI bei früher geäußerten Bauchentscheidungen aus seiner Sicht stark seiner Argumentation gefolgt sei bzw. diese sinnvoll darzustellen versucht habe. Er möchte die KI-Einschätzung nicht übermäßig beeinflussen. Das ist explizites Owner-Feedback zum Prozess, kein gemessener historischer Bias-Nachweis. |

**Abgleich mit getrenntem Assistenten-Review:** Owner und Assistent beurteilen Monangais Start als nachvollziehbar und identifizieren den vollständigen FLEX-Reversal nach Brown-Out (Warren) als Verbesserungspunkt. Roberts Zufriedenheit mit dem Swift-Trade wird hier als Owner-Review festgehalten, nicht als neues ausführliches Trade-Portfolio-Urteil. Keine behauptete Owner-Position zu einzelnen weiteren Start/Sit-Entscheidungen, die er nicht selbst genannt hat.

**Freigegebene Prozessfolge:** Freiwilliger Doppelvergleich bei materiell strittigen Entscheidungen: Robert hält eigenes Ersturteil privat fest; Assistent liefert unabhängige fachliche Erstempfehlung öffentlich, bevor Roberts Präferenz offenbart wird; dann Abgleich mit ausdrücklich zulässigem Widerspruch. Bei bereits bekannter Präferenz keine Blindheit vortäuschen, keine unbegründete Gefälligkeitsanpassung. Neue Fakten können transparent begründetes Reversal auslösen. Keine automatische Persistenz oder Ausführung. Kanonische Regel: [MONITORING_AND_WEEKLY_DECISIONS.md](../../_ai/MONITORING_AND_WEEKLY_DECISIONS.md), Abschnitt „Freiwilliger unabhängiger Owner-/Assistenten-Vergleich (Anti-Anchoring)“, Commit `c07407f29aebba6544743d6a3be73d89768f7f3a`. Ab kommenden relevanten Entscheidungsfenstern (u. a. W17) optional anwendbar, keine rückwirkend konstruierte unabhängige W16-Entscheidung.

### Finalitätsrecheck 29.12.2026 nach Owner Review

- NFL-Finality 16/16 Games final (Blob `26e3337780d34f1d748b06a2f272f4c81be97235`); Liga-Matchup Robert/Tim 175,22 : 129,80, +45,42, CompletionState final. Week-Level CompletionState weiterhin unknown, Matchups-Blob `4967a50680d5a223a4bcabc52ffae1e047093018`.
- PWF-Actuals 854/854 unavailable, ActualScoringEvidenceFinalized=false, TargetWeeklyRosterFinalized=false (Blob `d707ae94144ddfa4ff60ffeb9289090caeb255e1`).
- Snap Counts/Player Stats weiterhin 15/16 Games, Finalized=false, NYG@DET fehlt (Blobs `ee030734b261a9e2824d8a6dab372deade1767ca` / `a9ebcf3c20cc6ba766a436799500bdd2e24303a3`).
- **Review-Reife:** Owner-Feedback und Podcast-Nachlese erhalten und dokumentiert. Qualitativer Reviewstand liegt vor; endgültiger statistischer Abschluss und zusammengeführte fachliche Abschlussbewertung bleiben bis zur Daten-Reconciliation offen. Frühere Statuszeilen sind historischer Stand. Keine neuen Modell-/Transaktions-/Strategieänderungen. W17 eigenständiger Entscheidungsprozess.

## 10. Abschluss 30.12.2026 (MEZ) – Reconciliation und gemeinsame Gesamtbewertung

**Review-Reife:** abgeschlossen (ausdrücklich durch Robert freigegeben). **Scoring-/Modellstatus:** `reconciled` für die historische W16-Fantasy-Wertung und die hier überprüfte Modellstichprobe. **Usage-Status:** vollständige Game-Abdeckung 16/16, formale Source-Finalität weiterhin nicht bestätigt (`pending_reconciliation` ausschließlich für diese technische Restunsicherheit/fehlende Detailfelder); Nutzer hat den fachlichen Abschluss mit diesem ausdrücklich ausgewiesenen Vorbehalt freigegeben. Keine nachträgliche Änderung der W16-Ex-ante-Akte oder der vorherigen Reviewepochen. Keine sealed Decision Records, keine Modell-, Daten- oder Transaktionsänderung.

### 10.1 Finalitätsmatrix (30.12., erneuter Readback)

| Gate | Datenpfad / Blob | Befund / Status |
|---|---|---|
| A NFL-Finality | `data-canonical/nfl/game-finality/2026.json` `26e3337780d34f1d748b06a2f272f4c81be97235` | 16/16 REG Games final, unverändert. |
| B Liga | `data-canonical/leagues/nfl-reise/seasons/2026/matchups/week-16.json` `613f661a1d0c4916719132c1bbd3c4c8e7390e52`; `public/data/Matchups.json` `a7c17f44e4a08f91f889447e84d8edb4dc5bcf28`; `public/data/League.json` `01afee8b7825935e4059dfadab325c929035bd46` | Robert 175,22 : Tim 129,80, +45,42; Einzelmatchup final, FinalScoredWeek 16, CurrentWeek 17; App-Wochenebene weiterhin CompletionState unknown, nicht als final umdeuten. Alle sechs kanonischen Team-Scores stimmen mit ihren jeweils 13 Starterpunkten überein. |
| C Derived Actual | `data-derived/player-week-fantasy/nfl-reise/2026/16.json` `cc5b835d49490df9740ccb7f094bb1f27457c2fb` | 854/854 Actual.State=final, ActualScoringEvidenceFinalized=true. TargetRosterProvisional=false, TargetWeeklyRosterFinalized bleibt false. Gleiches Scoring-Profil wie vor Kickoff (41 aktive Settings; SettingsHash `sha256:1495de25c56dd51836665d2643ee066a954c3c8941efb6ce518b83e71f137300`). Join über CanonicalPlayerID und gleiche Woche: **207/207** Liga-PlayerPoints-Einträge aus sechs Rostern, **78/78** gewertete Starter, jeweils exakt gleiche Punkte (Toleranz 0,0001, keine Differenzen). Kein Mismatch/fehlender Join. Kein globaler Nachweis für alle NFL-Spieler über diese Liga-Wertestichprobe hinaus. |
| D Usage | `data-canonical/nfl/snap-counts/2026/16.json` `5a6b106d653108b950f1afac8c5e3d07944279c3`; `data-canonical/nfl/player-stats/2026/16.json` `f28a39318b072d65ea2a2b36e252d47a843a890e` | NYG@DET jetzt enthalten; 16/16 Games je Familie, 1.496 Snap- und 1.102 Stats-Zeilen. Beide `Finalized=false`. Auch W14/W15 beide Familien formal false (Header geprüft). Keine zertifizierte Player-/Play-/Route-Vollständigkeit oder implizite Null-Usage. Ursache separat im App-Kontext untersuchen (Playoff-Zusammenhang ist nur Nutzerhypothese). |

### 10.2 Finaler Score-/Modellabgleich

V4-C/V4-C-PI1-Projektionen im [authentischen Vor-Kickoff-Archiv](https://github.com/Lolindhir/fantasy-app/commit/f4fc76905a1ca681a0f1ccc4a9aab610bed9e867) (PWF-Blob `d707ae94144ddfa4ff60ffeb9289090caeb255e1`) gegen heutigen PWF-Stand über CanonicalPlayerID verglichen: alle 854 Projection-Objekte, Modellmetadaten und Scoring-Profil identisch, 0 Änderungen. 724 verfügbare und 130 insufficient-history-Projektionen. Keine target-week Actuals als Prognoseinputs genutzt. Modell conditional-on-participation; keine Aussage über Availability-optimierte Siegchance oder modellweite Validierung aus einer Woche.

| Kennzahl | Robert | Tim |
|---|---:|---:|
| V4-C auf 13 gewerteten Startern | 186,60 | 201,38 |
| Reconciled Liga-/PWF-Ist | 175,22 | 129,80 |
| Ist minus Projektion | −11,38 | −71,58 |
| Projektionserfüllung | 93,9 % | 64,5 % |
| MAE | 7,10 | 6,54 |
| RMSE | 8,47 | 7,51 |
| 90%-PI-Abdeckung | 10/13 | 13/13 |

Auf tatsächlich gewerteten Spielern Modell-Differenz −14,78, Ist +45,42, Swing +60,20. Der Unterschied ist überwiegend Tims starkem Underperformance-Tag zuzuschreiben; das eigene Ergebnis liegt ebenfalls unter eigener Projektion und RS-PPG. Die externe RotoWire-Vergleichsstichprobe (§3) behält identische Istwerte, aber Scoring-/Provider- und Stichprobenlimits bleiben, keine generalisierte Modellrangfolge. Die historischen Best-Ball-/Alternativrechnungen (§6: 221,12 aktive, 232,22 kontrollierte theoretische Variante, 173,96 statisch nach Modell/Availability) behalten dieselben Punktinputs und historischen Pool-/Eligibility-/Lock-Grenzen; keine neue vollständig zeitgenaue Optimizer-Rekonstruktion. +45,42 ist Hinspielvorsprung, kein endgültiger Seriengewinn.

### 10.3 Usage-Ergänzung NYG@DET (beobachtet, revidierbar)

| Spieler | Off. Snaps / Share | C / T / REC | Rush / Rec YDS; Air YDS | Liga-Ist |
|---|---|---|---|---:|
| Malik Nabers | 47 / 82 % | 1 / 8 / 3 | 2 / 34; 122 | 6,60 |
| Cam Skattebo | 20 / 35 % | 5 / 2 / 2 | 16 / 7; −1 | 4,30 |
| Jahmyr Gibbs (Tim) | 47 / 69 % | 25 / 6 / 4 | 94 / 10; 20 | 24,40 |
| Sam LaPorta (Tim) | 59 / 87 % | 0 / 4 / 3 | 0 / 25; 15 | 5,50 |

Nabers: relevante Einsatz- und Target-Rolle trotz schwacher Umsetzung, kein strukturelles Rollen-Downgrade aus diesem Spiel. Skattebo: 35 % Snaps und 7 Touches gegenüber 19 in W15 bekräftigen Rollen-/Konkurrenz-Recheck; Ursache, Spielphasen und Injury nicht aus Aggregat ableitbar. Gibbs 1 Rush + 1 Rec TD; LaPorta hohe Beteiligung bei begrenzter Production. Jaxson Dart weiterhin keine beobachtete Usage-Zeile in den geprüften Partitionsdaten; nicht als belegte Null-Usage ausgeben. Routes, echte situative On-field-Participation und AutoSub-/Late-Swap-Ausführung weiterhin nicht vollständig rekonstruiert. Keine vorgetäuschte Finalisierung der Usage-Flags.

### 10.4 Zusammengeführte fachliche Abschlussbewertung

- **Strategy Alignment:** gut. Legale kompetitive Aufstellung ohne kurzfristiges strategisches Asset-Opfer; Swift-Wechsel von Robert auch rückblickend ausdrücklich positiv bewertet. 2027-Reload-Ziel unverändert; tatsächliches Serienziel W17 beste legale Aufstellung für Platz 3.
- **Evidence Quality:** gut mit Grenzen. Mehrere externe Quellen, datierte Ex-ante- und Gegenhypothesen, spätere Stoned-Lack-Nachlese und Owner-Eye-Test sauber zeitlich getrennt; eigene Modellprojektion nur Ergänzung, kein dominanter Entscheidungsanker. Usage-/Routes-/Wetter-/Lock-Capture nicht vollständig; externe Rankings nicht als unabhängige Stimmen doppelt zählen.
- **Rule Compliance / Entscheidungsprozess:** Brown-Ausfall erkannt und Slot-/Absicherungslogik grundsätzlich nachvollziehbar. Wichtigster konkreter Verbesserungspunkt: nach einem Ausfall den gesamten legalen RB/WR/TE-FLEX-Boundary-Pool erneut vergleichen; Warren bei Sat-Lock hätte anhand damals erkennbarer Usage mehr Aufmerksamkeit verdient. Nicht aus +17,0 Punkten allein einen sicheren Decision Regret ableiten. McConkey/Meyers bleibt enger, fachlich vertretbarer Call, jüngere Rollenwarnsignale künftig konsequenter gewichten.
- **Decision Quality:** insgesamt nachvollziehbar bis gut. Bryant/McMillan/Pickens und McBride/Fannin plausibel, Monangai-Einsatz auch von Robert durch Eye-Test gestützt (nicht verifizierter Kontrafakt); Love-Bank nach Injury-Return und Hall-Bank vertretbar; keine rückwirkend konstruierten Präferenzen. Warren-Prozesslücke ist ein konkreter Lernpunkt, kein Beweis, dass wir zwingend anders hätten starten müssen.
- **Outcome Quality:** 175,22 und +45,42 guter Serienstand trotz unterdurchschnittlicher absoluter Produktion. Statistische Punktvarianz und Tims schwacher Score nicht als Beweis optimaler eigener Prozessqualität interpretieren. Jüngere WR-/TE-/RB-Rollen als qualifizierte Dynasty-Entwicklungssignale, keine automatischen Value-/Rosteränderungen.
- **Gemeinsame Lernpunkte:** unabhängiger freiwilliger Owner-/Assistenten-Erstvergleich (Anti-Anchoring, beiderseitige Offenlegung nach eigenem Ersturteil); respektvollen fachlichen Widerspruch zulassen; Stoned Lack als qualitative Ergänzung und eigenes Modell sekundär, vollständige FLEX-Reversal-Prüfung. Diese Regeln sind bereits kanonisch verankert; situative Usage/Scoring, TD-/Non-TD und Recent Role Dynamics in #1780/#1451/#697/#1785 dokumentiert. Keine Wiederaufnahme oder Implementierung der Forschung.
- **Handoff:** [W17-Ex-ante](2026-week-17-lineup-ex-ante-decisions.md) bleibt eigenständige offene Akte, nächste W17-Aufstellung erst nach aktueller Quellen-/Availability-/Lock-/Weather- und Gegnerprüfung; noch keine konkrete W17-Empfehlung behaupten. Formale Usage-/Roster-/Week-Finality-Flags im App-Projekt separat read-only diagnostizieren; falls spätere Stats-Korrektur materielles Delta ergibt, als neuen datierten Nachtrag aufnehmen. Kein stiller Override, kein in diesem Review angelegter Reparaturauftrag.

**Abschlussstatus:** W16-Postmortem fachlich abgeschlossen, finales Liga-Scoring und Modellvergleich reconciled; Usage-Detailwerte vollständig spielabgedeckt, jedoch formal revidierbar. Der weitere technische Finalitätsaudit ist nicht Bestandteil des abgeschlossenen Reviews; neue belastbare Korrekturen bleiben nachtragbar. 
