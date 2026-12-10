# Mighty Giants — NFL Week 13 (2026): Roster + Lineup Postmortem

**Review:** 08.12.2026 (MEZ), nach Monday Night; Persistierungsfreigabe und Finalitäts-/Quellenabgleich 10.12.2026.  
**Team:** Robert / Mighty Giants, TeamID 1, CanonicalLeagueRosterID clr-a8e576139994570d82e9ea2ed3f42b1b; Gegner Marcel, TeamID 2.  
**Ergebnis:** 142,80 : 193,84 (−51,04); Regular Season 6–7, Seed 4, Halbfinale gegen Flo.  
**Format:** 6 Teams, Full PPR, 2 QB / 2 RB / 2 WR / 2 TE / 4 RB-WR-TE-FLEX / 1 K, 30 aktive Plätze einschließlich Bank, 5 Reserve, 2 Taxi.  
**Status:** `league_scoring_verified__player_actuals_reconciled__usage_provisional`. Retrospektive Analyse, kein versiegelter Decision Record. Keine Kader-, Knowledge-, Regel-, Modell- oder Writer-Änderung.

## 1. Evidenz, Finalität und Reconciliation

| Quelle (main, 10.12.) | Blob-SHA | Befund |
|---|---|---|
| data-source/nfl/game-finality/2026.json | e76c962ee83a582ee9088111426fdb95abf2a200 | REG W13: 14/14 final |
| data-source/leagues/nfl-reise/seasons/2026/matchups/week-13.json | 9a7b3a1950c2abdf4ae9090a737f50047dc55c93 | 37 kontrollierte Spieler, 13 Starter, Summe 142,80 |
| data-derived/team-week-performance/nfl-reise/2026/13.json | 62fd73c0a35ccaa54ba84cea80309e610ed5d122 | league-scored-week-confirmed; Potenzial 195,20 |
| data-derived/player-week-fantasy/nfl-reise/2026/13.json | 0eee3adea643a59b3506d47d5d270d5ecf39edcb | ActualScoringEvidenceFinalized=true, 742 final; TargetWeeklyRosterFinalized=false |
| data-source/nfl/snap-counts/2026/13.json | 1993d5a0977cb21d868d3efcb0e258dbcd08f282 | 1309 Records, Finalized=false |
| public/data/League.json | 6138dd0eadea787c0741ff592075426114f1a52b | CurrentWeek=14, FinalScoredWeek=13; finales Seeding und Bracket |
| public/data/Matchups.json | 67bab392d5523368ffd8de0c81f7af4f92b123a1 | Week 13 final |
| data-source/leagues/nfl-reise/seasons/2026/transactions/week-13.json | 65e14ad7fc1cac9c783b5fffa9851ac41be82855 | vier abgeschlossene Waiver, keiner für Robert |
| fantasy-management/generated/operations/managed-roster-signals.json | 8598fbe824d4c5ad1e64a208c4852ea458801823 | Namensauflösung beim 10.12.-Abgleich; historische Rosterbereiche aus Ex-ante |
| fantasy-management/generated/operations/source-freshness.json | 9508e2575d853a984f85d27e78051e832f8ded95 | 4 fresh, CBS/FFC stale; proceed_degraded |

Die am 08.12. noch offene formale Finalisierung ist erledigt. Seattle–Dallas endete 36:10 (siehe [E1]). Join der 37 historischen Sleeper-PlayerPoints auf CanonicalPlayerID: 32 Derived-Actuals vorhanden, alle 32 exakt gleich, keine Abweichung. Fünf Bye-Spieler ohne Derived-Record (Hall, Mitchell, Bech, Warren, Pierce) haben im offiziellen Matchup jeweils null Punkte; nicht als fehlgeschlagene Scoring-Reconciliation zählen. Alle 13 Starter stimmen exakt überein. Snap-Coverage für 21 Feldspieler mit offensiven Snaps plus Fairbairn; fehlende Snaps nicht als bestätigte Null interpretieren. Die Source-Snap-Partition und TargetWeeklyRoster bleiben formal nicht finalisiert. Routes/High-Value-Touches sind nicht vollständig harmonisiert. Official league points haben Vorrang vor provider-eigenem FPTS.

Externe Evidenz vom ursprünglichen Chat wurde beim Persistieren gezielt neu geprüft; direkte Quellen unten. Nicht unabhängig wieder abrufbare Detailangaben werden nicht zu bestätigten Fakten aufgewertet. RotoWire ist nur über Suchauszüge zugänglich; keine vollständige Extraktion. Keine rückwirkende Änderung der [Ex-ante-Akte](2026-week-13-lineup-ex-ante-decisions.md) oder des [Ausführungsnachtrags](2026-week-13-lineup-ex-ante-execution-addendum-2026-12-07.md).

## 2. Ergebnis und Liga

| Manager | Ist | Best Ball | Gap | Effizienz | Bilanz nach W13 | Saison-PF |
|---|---:|---:|---:|---:|---|---:|
| Jan | 214,46 | 240,98 | 26,52 | 88,99 % | 5–8 | 2510,98 |
| Marcel | 193,84 | 218,24 | 24,40 | 88,82 % | 7–6 | 2367,80 |
| Dennis | 173,62 | 197,82 | 24,20 | 87,77 % | 5–8 | 2089,34 |
| Tim | 169,72 | 209,22 | 39,50 | 81,12 % | 6–7 | 2539,66 |
| Flo | 165,92 | 211,20 | 45,28 | 78,56 % | 10–3 | 2787,08 |
| Robert | 142,80 | 195,20 | 52,40 | 73,16 % | 6–7 | 2416,38 |

Robert hat den niedrigsten Istscore, das niedrigste Best-Ball-Potenzial und die niedrigste Effizienz der Woche. 195,20 hätte gegen Marcels tatsächliche 193,84 knapp gereicht (+1,36), wäre im Vergleich zu den anderen Ist-Scores Platz 2, nicht im Best-Ball-Vergleich (dort Platz 6). Bei beiderseitig optimaler Aufstellung gewinnt Marcel mit 23,04. Best Ball ist ein theoretisches Ceiling über historische kontrollierte Spieler, keine Aussage über automatische Best-Ball-Liga oder damalige Entscheidungsqualität.

W9–13 Ist: 200,04 / 221,08 / 190,52 / 129,36 / 142,80. Zwei Niederlagen zum Regular-Season-Ende, W12–13 im Mittel 136,08; W12 Potenzial 196,32 (vorheriges Postmortem), W13 195,20. Sowohl reduzierte verfügbare Produktion als auch Selektionsverluste; nicht allein Aufstellungsproblem.

## 3. Starter, Usage und Modell-Diagnose

Konditionale V4-C-Werte aus dem Sunday-Capture (06.12. ca. 12:52 MEZ), keine Original-Thursday-Prognose für bereits gelockte Spieler; keine unbedingten Erwartungswerte. Snap-Anteile aus der oben genannten vorläufigen Partition, auf ganze Prozent gerundet.

| Slot | Spieler | Capture | Ist | Delta | Off. Snaps / Anteil |
|---|---|---:|---:|---:|---:|
| QB1 | Patrick Mahomes | 19,37 | 15,20 | −4,17 | 76 / 100% |
| QB2 | Jayden Daniels | 18,37 | 0,40 | −17,97 | 9 / 17% |
| RB1 | Kenneth Walker III | 23,64 | 19,00 | −4,64 | 47 / 62% |
| RB2 | D'Andre Swift | 17,42 | 3,50 | −13,92 | 30 / 47% |
| WR1 | Jakobi Meyers | 9,64 | 17,30 | +7,66 | 61 / 92% |
| WR2 | Tetairoa McMillan | 14,56 | 22,40 | +7,84 | 51 / 88% |
| TE1 | Trey McBride | 17,07 | 13,40 | −3,67 | 61 / 87% |
| TE2 | Harold Fannin Jr. | 12,01 | 11,10 | −0,91 | 47 / 82% |
| FLEX1 | Malik Nabers | 15,42 | 4,70 | −10,72 | 42 / 67% |
| FLEX2 | Chase Brown | 13,42 | 10,30 | −3,12 | 48 / 64% |
| FLEX3 | Ladd McConkey | 10,15 | 17,20 | +7,05 | 42 / 78% |
| FLEX4 | George Pickens | 15,80 | 5,30 | −10,50 | 41 / 73% |
| K | Ka'imi Fairbairn | 11,15 | 3,00 | −8,15 | n/a |

Matchup-Capture nach Swap 189,21 : 182,39 (bereits gelockte Spieler mit Ist; 57% modellierte, nicht kalibrierte Siegchance). Ist 142,80 : 193,84; eigener Abstand zum Capture −46,41, Gegner +11,45. Zwei gestartete QBs zusammen 15,60. Daniels' In-Game-Exit nicht als reine Prognosefehlkalibrierung behandeln. Der Capture dient als Diagnose einer einzelnen Woche, nicht als Modellvalidierung.

## 4. Gesamter Wochenkader — übrige 24 Spieler

Rosterbereiche und Bye/Out-Kontext aus eingefrorener Ex-ante-Akte, nicht heutige administrative Eligibility. Null ist offizieller Wochenwert; „—“ bei Snaps bedeutet fehlender Record.

| Spieler | Bereich W13 | Ist | Off. Snaps / Anteil | Einordnung |
|---|---|---:|---:|---|
| Pat Bryant | Bank | 31,50 | 46 / 61% | Breakout; künftig gemeinsamer Starter-Pool |
| Saquon Barkley | Bank | 23,80 | 20 / 38% | effiziente 2-TD-Woche trotz limitierter Einsatzzeit |
| Jaylen Waddle | Bank | 10,60 | 32 / 43% | Konkurrenz und Rolle prüfen |
| Dylan Sampson | Bank | 10,10 | 18 / 32% | TD-abhängig; Entwicklungs-/Receiving-Pfad |
| Chris Bell | Taxi | 9,90 | 37 / 74% | positives Entwicklungssignal, keine automatische Promotion |
| Marvin Harrison Jr. | Bank | 8,80 | 33 / 52% | Rückkehr/Workload, langfristiger Wert getrennt |
| Kyle Monangai | Bank | 7,80 | 24 / 38% | Committee, relevante Absicherung |
| Jonathon Brooks | Bank | 2,80 | 9 / 16% | Reha-/Entwicklungspfad, wenig Weekly Utility |
| Germie Bernard | Bank | 1,30 | 44 / 72% | Snaps ohne entsprechende Produktion |
| Brian Thomas Jr. | Bank | 0,00 | 37 / 56% | akuter Rollen- und Retention-Review |
| Breece Hall | Bank / Bye | 0,00 | — | nächste Woche wieder Kandidat |
| Adonai Mitchell | Bank / Bye | 0,00 | — | Deep-Usage nach Bye neu prüfen |
| Jack Bech | Bank / Bye | 0,00 | — | Entwicklung/Retention offen |
| Tyler Warren | Bank / Bye | 0,00 | — | TE-Coverage W14 |
| Cam Skattebo | Bank / Out | 0,00 | — | Rückkehr nicht unterstellen |
| Colston Loveland | Bank / Out | 0,00 | — | TE3 im damaligen ECR, aktueller Knee-Status prüfen |
| Tyler Shough | Bank / Out | 0,00 | — | QB-Coverage fehlt; Dynasty separat |
| Puka Nacua | Bank / IR | 0,00 | — | Kernasset, aktiver Slot mangels Reserveplatz |
| Jaxson Dart | Reserve | 0,00 | — | IR, langfristiger QB-Wert |
| Jeremiyah Love | Reserve | 0,00 | — | IR, Entwicklungsasset |
| Alec Pierce | Reserve / Bye | 0,00 | — | IR/Bye, Rückkehr beobachten |
| Davante Adams | Reserve | 0,00 | — | keine sichere kurzfristige Rückkehr |
| De'Zhaun Stribling | Reserve | 0,00 | — | Entwicklungs-/Reserve-Pfad |
| Antonio Williams | Taxi / Out | 0,00 | — | verletzter Entwicklungsstash |

Die Summe aller 37 Wochenpunkte ist keine legal aufstellbare Team-Punktzahl. Taxi-Promotion erfordert legalen Platz und rechtzeitige Aktivierung; kein rückwirkendes Startrecht. Roster-Security nicht neu kanonisiert; Bewertungen sind datierte Interpretation.

## 5. Best Ball und getrennte Decision-/Outcome-/Execution-Qualität

| Ex-post Austausch (Slot-Rearrangements erlaubt) | Delta |
|---|---:|
| Bryant statt Pickens | +26,20 |
| Barkley statt Swift | +20,30 |
| Waddle statt Nabers | +5,90 |
| Summe | +52,40 |

Optimale Starter: Mahomes, Daniels, Barkley, Walker, Bryant, McMillan, McBride, Fannin, Meyers, McConkey, Waddle, Brown, Fairbairn. Keine Reserve-/Taxi-Aktivierung nötig. Alle drei Änderungen wären vor dem jeweils früheren Kickoff bei entsprechender Slot-Anordnung möglich gewesen; kein behaupteter Late-Swap nach dem Lock. Daniels bleibt mangels punktender eigener QB-Alternative im Best Ball. Keine einzelne Änderung hätte die Niederlage gedreht; selbst die zwei größten zusammen nur 46,50.

**Outcome-Firewall:** Donnerstag-Starts haben keine rekonstruierbare originale Decision-Epoche. Letzte dokumentierte Sunday-Entscheidung 12:52 MEZ. Der geplante 17:30–19:00-Recheck fand laut Ausführungsnachtrag nicht statt. Nicht unterstellen, die ursprüngliche Nabers-Workload-Bedingung sei erfüllt. AutoSub-Paarungen nicht nachgewiesen; In-Game-Ausfall nicht durch gewöhnlichen Inactive-Sub heilbar. Neue spätere Information nicht auf den Vormittag zurückprojizieren.

- **McConkey statt Barkley:** isoliert −6,60 Outcome Regret. McConkey 6/112, Barkley 13 Läufe/100 Yards/2 TD bei 38% Snaps [E2, E3]. Die damalige Workload-Sorge war plausibel; McConkey profitierte von Receiving, Barkley realisierte hohe Effizienz und TD-Varianz. Kein eindeutiger Decision Regret. Beide hätten im optimalen Team Platz gehabt. Der Wechsel war nach damaliger Evidenz vertretbar.
- **Swift:** 12 Läufe/35 Yards, 1 Target ohne Catch; Monangai 12 Läufe/55 Yards plus 1/13 [E4]. Beide 13 Opportunities. Das Committee war schon bekannt, Swift-Projektion 17,42 war angesichts dieser Unsicherheit zu selbstsicher interpretiert. Prozessverbesserung: auch vermeintlich gesetzte RBs mit allen legalen Skill-Kandidaten vergleichen; keine zwingende Barkley-Präferenz aus seinem späteren Ergebnis ableiten.
- **Nabers:** 67% Snaps statt 77% im vorherigen Einsatz; 4,7 Punkte. Die vorbestehende Heel-/Workload-Sorge war relevant. Verpasster finaler Recheck ist ein konkreter Execution-Mangel. Kein neu belegtes, vor Lock eindeutiges Einsatzlimit; deshalb kein quantifizierbarer vermeidbarer Decision Regret. Waddle hätte ex post +5,90 gebracht. Spätere Inactives sind kein Beleg für Vormittagswissen.
- **Bryant/Pickens:** Bryant vorab Capture 8,37, letzte drei Einsätze im Mittel 10,00, Pickens 15,80 bzw. 26,33 PPR mit 37 Targets; Bankentscheidung gut begründbar. Bryant im Vorfeld nicht automatisch über Pickens. Dallas 10 Team-Punkte, Pickens 3/23 auf 5 Targets [E1]. Der neue Bryant-Workload ist für die Zukunft relevant, nicht als rückwirkender Startbeweis.
- **Meyers, McMillan, McConkey:** richtige qualitative Rollen-/Receiving-Thesen, positive Outcomes. Fannin nach damaligem Concussion-Kontext plausibler zweiter TE. Brown/Swift und Nabers nicht automatisch wegen Positionsetikett oder Name schützen.
- **Waiver-Hold:** Week-13-Transaktionspartition bestätigt keine Robert-Transaktion. QB-Coverage-Risiko bestand schon vor Daniels' Verletzung. Einen zusätzlichen QB zu halten hätte den In-Game-Exit nicht verhindert; hätte aber vor dem nächsten Spiel Flexibilität geschaffen. Der fehlende freie Slot und Asset-Opportunitätskosten bleiben echte Gegenargumente; nicht pauschal einen damaligen Drop als offensichtlich richtig deklarieren.

## 6. Positions- und Dynasty-Bewertung

### QB

Mahomes bleibt Kernstarter; die 15,2 Punkte sind keine strukturelle Abwertung. Daniels fiel früh aus (9 Snaps); MRI am 07.12. unauffällig, Coach erwartete Training und Einsatz, Mittwoch 09.12. nur Limited Participation [E5]. Kein garantierter Start. Shough weiter Shoulder/Out, Dart IR [E6, Ex-ante]. W13 kein spielbarer dritter QB. Langfristig attraktiver Room, kurzfristig erhebliche Coverage-Lücke: im 2QB-Format nicht einfach durch zusätzliche FLEX besetzbar. Gesundheit, Rollen- und Marktwert getrennt bewerten.

### RB

- Walker: 62% Snap Share, 19 Punkte, positive Workload-Woche; weiterhin Konkurrenz beobachten, keine dauerhafte Monopolrolle aus einem Spiel.
- Barkley: 38% Snaps und 100 Rushing Yards/2 TD [E2]; aktuell nicht als normaler Workhorse behandeln, aber Upside klar relevant. Hall nach Bye ebenfalls in den gemeinsamen Starter-Pool.
- Brown: 4/26 Rushing, 4/37 Receiving (10,3); Receiving rettet Floor, Rushing-Volumen gering [E7]. Perine-Split weiter beobachten, nicht automatisch vor Hall/Barkley.
- Swift/Monangai: gleicher Opportunity-Count, Committee intakt. Monangai 7,8 ohne TD; Swift schwacher Outcome trotz 47% Snaps. Monangai als eigenständige und Contingency-Option beurteilen.
- Sampson: 10,1, überwiegend TD-getrieben; geringe Snaps (32%). Receiving-/Entwicklungspfad attraktiv, kein stabiler Starter. Brooks mit 2 Rushes und 2 Receptions für zusammen 8 Yards [E8], noch geringe Utility. Skattebo und Love nicht gesund rechnen; langfristige Asset-Werte separat erhalten.

### WR

**Pat Bryant:** wichtigstes positives Signal. 8/8 für 115 Yards, zwei TD, NFL Draft 2025 R3/Pick 74 [E2, E9]; 61% Snaps und 14 Routes laut NFL Pro. 8 Targets auf 14 Routes ist außergewöhnliche Effizienz/Target-Dichte, keine nachhaltige Baseline; 12 von 31,5 Punkten aus TD. Erhöhte Weekly- und Retention-Relevanz, aber Waddle/Sutton und weitere Routen-/Target-Entwicklung prüfen. PlayerProfiler und Fantasy Life betrachten Denver ebenfalls als Usage-Thema [E10]. Kein automatischer Start nach einem Ausreißer.

**Jacksonville:** Meyers 9/83 auf 15 Targets, 137 Air Yards, 92% interne Snaps. Cameron 2/15 auf 6 Targets, 94% Snaps/88% Routes laut RotoWire-Auszug; Thomas 0/0 auf 3 Targets, 56% Snaps/55% Routes [E4, E11]. Interne Snap-Zahl Thomas 37 vs. extern 36, gerundeter Anteil identisch; Quellen/Denominatoren nicht künstlich harmonisieren. Meyers mit belastbarem kurzfristigem Volumen, Cameron mit positivem Rookie-Opportunity-Signal trotz 3,5 Punkten, Thomas mit ernstem strukturellen Warnsignal statt reinem Outcome-Pech. Rückkehr anderer Receiver/TE kann Verteilung ändern. Thomas wegen Alter/Talent/Restmarktwert nicht ohne vollständige Retention-/Trade-Opportunity-Prüfung droppen.

**McMillan:** 5/94, TD und erfolgreiche Two-Point Reception, 10 Targets; 88% Snaps [E8]. Stabile, wachsende Rolle, kein bloßer Stash. **McConkey:** 6/112, 78% Snaps [E3]; der OC-Wechsel McDaniel → Shane Day vom 07.12. ist offiziell [E12]. QB-Kontext verbessert, Wirkung neuer Play-Calling-Rolle noch offen. **Waddle:** 10,6 trotz 41 Team-Punkten, 43% Snaps; Konkurrenz und Rollenentwicklung vor Start prüfen. **Harrison:** 8,8, 52% Snaps, schrittweise Rückkehr; keine abrupte Dynasty-Abwertung. **Pickens:** 5,3 im schwachen Dallas-Spiel [E1], frühere Rolle schützt vor überhasteter Abwertung; W14 Bye. **Nabers:** gesundheitliches/kurzfristiges Risiko, keine grundsätzliche Talentabwertung.

**Bell:** 9,9 und 74% Snaps sind positives Taxi-Signal, aber keine kostenlose Promotion. **Bernard:** 72% Snaps, geringe Produktion; Relevanz über wiederkehrende Routes/Targets und NFL-Rolle prüfen. **Mitchell/Bech:** Bye, kein neues Week-13-Spielsignal. **Williams/Stribling/Pierce/Adams/Nacua:** Verletzungs-/Reserve-Pfade; keine Rückkehr garantieren. Nacua bleibt Kernasset, frühere Erwartung frühestens W15 muss anhand aktueller Clearance erneut verifiziert werden.

### TE

Im damaligen FantasyPros-Snapshot McBride TE2, Loveland TE3, Warren TE4, Fannin TE5 (Dynasty-Superflex-PPR, nicht aktuelle Wochenrangliste). Vier attraktive Assets, aber W14 Availability entscheidend. McBride 13,4, 87% Snaps; Bye W14. Fannin 5/61 auf berichteten 9 Targets, 82% Snaps [E7]; gute kurzfristige Utility. Warren nach Bye zweiter Kandidat; Loveland Knee/Questionable am Persistierungstag [E6]. Kein automatischer TE-Add solange zwei gesunde Starter plus vertretbare Coverage belegbar sind.

### K

Fairbairn: 37-Yard-FG, 56-Yard-Fehlversuch, ein XP [E13]; League-Scoring 3+1−1=3. Erfolgreicher 56-Yarder statt Miss hätte +6 gebracht. Wetter-/Team-Offense-Kontext relevant, ein Miss allein kein Wechselgrund; kein finaler Kicker-Streaming-Vergleich durchgeführt.

## 7. Playoff- und Waiver-Konsequenzen (historische Empfehlung 08.12.)

Finales Seeding am 10.12. bestätigt: Flo 1 (10–3, 214,39 PPG), Marcel 2 (7–6), Tim 3 (6–7), Robert 4 (6–7, 185,88 PPG), Jan 5 (5–8), Dennis 6 (5–8). WinnersBracket Flo–Robert und Marcel–Tim; Halbfinale Weeks 14–15, Finale 16–17 laut damaligem Format. Flo ist favorisiert, kein deterministischer Ausgang. W4 Robert 221,84 : Flo 191,88. Verfügbarkeit in W15 kann die Ausgangslage ändern.

Am 08.12. waren 30/30 aktiv, 5/5 Reserve, 2/2 Taxi belegt; Waiver-Priorisierung für den damaligen nächsten Lauf 09.12. 12:00 MEZ:
1. QB-Coverage zuerst: Sam Darnold, J.J. McCarthy, Marcus Mariota; weitere überprüfte Fantasy-FA-Namen Rattler, Richardson, DeVito sind nicht automatisch spielbare NFL-Starter. Darnold gegen Dallas 137 Passing Yards bei 14 Attempts [E1], somit kein garantierter hoher Floor. Mariota direkte Daniels-Contingency; McCarthy möglicher längerfristiger Pfad.
2. TE-Coverage abhängig von Loveland: AJ Barner (zwei Goal-Line-Rushing-TDs im MNF [E1]) und Gunnar Helm. TD-Varianz nicht als neue sichere Wochenrolle behandeln.
3. Cameron als Dynasty-Entwicklungsoption; nicht vor notwendiger QB-Coverage priorisieren.

Die Kandidaten waren im FA-Board vom 08.12. als available geprüft; kein unveränderter Live-Status am 10.12. unterstellt. Jeder damalige Zugang kostete einen aktiven Slot. Overview vom 08.12. hatte 3 unklassifizierte aktive Spieler (Mitchell, Bech, Bryant), 0 bestätigte allgemeine Churn-Slots, review_required. Vor einem Add/Drop die aktuelle Ownership, Availability, gemeinsame Comparison Boundary, SalaryProjected/Cap, Coverage und Opportunity Cost neu prüfen. Keine endgültige Drop-Freigabe oder neue Waiver-Akte hier.

Vorläufiger W14-Starterpool aus dem Review, keine heutige Aufstellung: Mahomes/Daniels bei Freigabe; Walker/Hall/Barkley; McMillan/McConkey/Meyers/Bryant; Fannin/Warren; Brown/Swift/Waddle/Nabers/Harrison als weitere Skill-Kandidaten; Fairbairn. McBride/Pickens Bye. Die am 08.12. formulierte Empfehlung ist historisch und nicht als aktuelle Transaktionsanweisung zu lesen.

## 8. Lessons learned / offene Prüfungen

- Gemeinsamen RB/WR/TE-Pool inklusive vermeintlicher Pflichtstarter vergleichen; feste Positionsminima und Lock-Epochen beachten. Keine getrennten künstlichen Starter- und FLEX-Qualitätsgrenzen.
- Coverage bei nur zwei gesunden QBs vor Playoffs explizit mit Slotkosten und realistischen Verletzungsszenarien abwägen. Historisches Hold-Outcome rechtfertigt nicht automatisch eine dauerhafte QB4-Regel.
- Target-/Route-Share und tatsächliche Opportunities vor Fantasy-Ausreißern bewerten. Bryant, Meyers/Cameron/Thomas als Beispiele; TD-Anteil, QB-Wechsel, Rückkehr konkurrierender Spieler beachten.
- Konditionale Starter (Nabers) benötigen finalen Freigabepunkt; ausgebliebenen Recheck als Execution- und nicht automatisch als Decision-Fehler behandeln.
- V4-C als ein Signal unter mehreren; Expected Fantasy Points, Routes und High-Value Opportunities als mögliche ergänzende Evidenz. Kein neuer Modell-/Source-Vertrag ohne separate Prüfung/Freigabe. RotoWire bereits als manuelle Quelle dokumentiert; PlayerProfiler als zusätzlicher Kandidat, nicht automatisch als Feed übernehmen.

Qualitative ursprüngliche Bewertung (1–5, subjektiv): Ergebnis 1, Aufstellungsergebnis 2, Ex-ante-Qualität 3, kurzfristige Verfügbarkeit 2, langfristige Entwicklung 4. Kein berechneter Score. Fazit: Verfügbarkeits- und Selektionsproblem bei weiterhin attraktiver langfristiger Talentbasis. W13 zeigt, dass selbst optimales Management bei optimalem Gegner nicht gereicht hätte. Die Playoff-Priorität ist kurzfristig Coverage und Auswahl der zehn Skill-Starter, nicht ein panischer Umbau der Dynasty-Assets.

## 9. Externe Quellen (erneut geprüft am 10.12.)

Beobachtungen werden als paraphrasierte, attribuierte Evidenz verwendet, nicht als Rohdatenarchiv. Quellen nach dem ursprünglichen Review ausschließlich als nachträgliche Verifikation oder explizit datierter Update-Kontext, nie als Pregame-Evidenz.

- **E1** [Pro-Football-Reference DAL@SEA, 07.12.](https://www.pro-football-reference.com/boxscores/202612070sea.htm); [AP/CBS Spielbericht](https://www.cbssports.com/nfl/gametracker/recap/NFL_20261207_DAL%40SEA/); [Reuters, 08.12.](https://www.reuters.com/sports/nfl/led-by-zach-charbonnet-seahawks-run-208-yards-rout-cowboys--flm-2026-12-08/) — Endstand, Pickens/Darnold/Barner.
- **E2** [NFL Pro Week 13](https://pro.nfl.com/games/game/ab37feaa-4feb-11f1-abca-2c54536568a9) — Barkley und Bryant; Suchauszug, keine vollständige Route-Tabelle.
- **E3** [NFL McConkey Game Log](https://www.nfl.com/players/ladd-mcconkey/stats/logs/) — W13 Receiving.
- **E4** [PFR JAX@CHI](https://www.pro-football-reference.com/boxscores/202612060chi.htm), [FantasyData JAX@CHI](https://fantasydata.com/nfl/boxscore/19636-jacksonville-jaguars-vs-chicago-bears-week-13-2026) — RB-/WR-Boxscore.
- **E5** [NFL.com Daniels MRI, 07.12.](https://fantasy-www.nfl.com/news/commanders-qb-jayden-daniels-gets-good-news-on-mri-will-practice-this-week), [AP 09.12.](https://www.sportsnet.ca/nfl/article/commanders-qb-jayden-daniels-returns-to-limited-practice-after-ankle-injury/) — Mittwoch Limited als späteres Update.
- **E6** [FantasyData Week 14 Injury Report](https://fantasydata.com/nfl/injuries) — dynamische Seite, Stand beim Zugriff 10.12.; Shough/Loveland/Daniels.
- **E7** [offizieller Bengals/Browns Boxscore](https://www.bengals.com/game-day/2026/regular-season/week-13-browns/box-score) — Brown/Fannin/Sampson.
- **E8** [PFR CAR@MIN](https://www.pro-football-reference.com/boxscores/202612060min.htm) — McMillan/Brooks.
- **E9** [offizieller Broncos-Bericht, 06.12.](https://www.denverbroncos.com/news/he-s-a-gamer-wr-pat-bryant-posts-115-receiving-yards-2-touchdowns-in-career-best-performance-vs-dolphins); [PFR Bryant](https://www.pro-football-reference.com/players/B/BryaPa00.htm); [NFL Game Log](https://www.nfl.com/players/pat-bryant/stats/logs/) — Breakout und Draftkapital.
- **E10** [PlayerProfiler Usage Report, 07.12.](https://www.playerprofiler.com/article/week-thirteen-fantasy-football-usage-report/); [Fantasy Life / Hartitz & McFarland, 07.12.](https://podcasts.apple.com/au/podcast/nfl-week-13-sunday-recap-with-dwain-mcfarland/id6793703258?i=1000806156825) — Artikel-/Episodenbeschreibung, kein vollständiges Podcast-Transkript ausgewertet.
- **E11** [RotoWire Week 13 Usage Breakdown](https://www.rotowire.com/football/article/nfl-box-score-breakdown-week-13-recap-usage-stats-150430), [PropSims Usage Risers](https://propsims.com/articles/fantasy/2026-week-13-usage-risers-waiver-wire/) — Suchauszüge bestätigen JAX-Routes, Targets und Usage. RotoWire-Vollseite nicht abrufbar. Mehrere Snaps-Quellen können dieselben upstream Daten nutzen, keine künstliche unabhängige Stimmenzählung.
- **E12** [offizielle Chargers OC-Mitteilung, 07.12.](https://www.chargers.com/news/mike-mcdaniel-offensive-coordinator-shane-day) — Coaching-Wechsel.
- **E13** [PFR HOU@PIT](https://www.pro-football-reference.com/boxscores/202612060pit.htm), [FootballDB Boxscore](https://www.footballdb.com/games/boxscore/houston-texans-vs-pittsburgh-steelers-2026120612) — Kicking.
- Weitere gesichtete Wochenüberblicke: [PFF Sunday Takeaways](https://www.pff.com/news/nfl-week-13-recap-immediate-fantasy-football-takeaways-from-sundays-games), [NFL What We Learned](https://fantasy-www.nfl.com/news/2026-nfl-season-week-13-what-we-learned-from-sunday-s-games), [Fantasy Six Pack Injury Fallout](https://fantasysixpack.net/2026-fantasy-football-week-13-recap-and-injury-fallout/). Keine vollständige unabhängige Einzelspieler-Originalquellenprüfung für alle 37 Spieler oder vollständige Route-Reconciliation behauptet. Nicht erneut bestätigte Detailzahlen des ursprünglichen Chats (z.B. exakte frühere Yards/Target, Wetterwerte, einzelne Verletzungs-/Return-Timelines) nicht als belastbare neue Fakten übernommen.

**Abschluss:** Liga- und Scoring-Finalität vollständig bestätigt, alle vorhandenen eigenen PlayerWeekFantasy-Actuals exakt reconciled, vollständige Week-13-Rosterabdeckung in diesem Review. Snap-/Route-Finalität und einzelne externe Detailprüfungen bleiben begrenzt. Keine Änderungen an Ex-ante, Regeln oder aktiven Liga-Daten.
