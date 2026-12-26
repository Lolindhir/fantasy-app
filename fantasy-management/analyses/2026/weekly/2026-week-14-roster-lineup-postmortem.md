# Mighty Giants — NFL Week 14 (2026): Roster + Lineup Postmortem

**Review:** 15.–16.12.2026 (MEZ), nach Monday Night; Stoned Lack #617 ergänzt und Persistierung am 16.12. ausdrücklich von Robert freigegeben.
**Team:** Mighty Giants, TeamID 1, CanonicalLeagueRosterID clr-a8e576139994570d82e9ea2ed3f42b1b; Gegner Flo / Just Bill, TeamID 3.
**Ergebnis:** 185,88 : 244,78 (−58,90), erstes von zwei Halbfinalspielen W14–15. Noch nicht ausgeschieden.
**Format:** 6 Teams, Full PPR, 2 QB / 2 RB / 2 WR / 2 TE / 4 RB-WR-TE-FLEX / 1 K, 30 aktive Plätze, 5 Reserve, 2 Taxi.
**Status:** `league_scoring_verified__player_actuals_reconciled_with_3_missing_zero_records__usage_provisional`. Retrospektive Analyse, kein versiegelter Decision Record. Keine Regel-, Knowledge-, Modell-, Roster- oder Writer-Änderung.

## 1. Quellen, Finalität und Outcome-Firewall

| Quelle (Readback 16.12.) | Blob-SHA | Befund |
|---|---|---|
| data-source/nfl/game-finality/2026.json | 43aa5f71365b7656198c69550f4fd95f2d37e40b | REG W14: 15/15 final |
| data-source/leagues/nfl-reise/seasons/2026/matchups/week-14.json | 264cffcc69c2237144c6d1516cf0a1377e2a3e3b | 37 kontrollierte Spieler, 13 Starter |
| data-derived/team-week-performance/nfl-reise/2026/14.json | f4b0683acdb468d04c48485ed1147ec89591b61b | league-scored-week-confirmed; Potenzial 214,48 |
| data-derived/player-week-fantasy/nfl-reise/2026/14.json | f4e6e689420349563371e344036c7efee950a5b0 | ActualScoringEvidenceFinalized=true, 789 final; TargetWeeklyRosterFinalized=false |
| data-source/nfl/snap-counts/2026/14.json | ed6bf85177063fa76e0e93171953aa177088a834 | Finalized=false |
| data-source/leagues/nfl-reise/seasons/2026/transactions/week-14.json | b05422795f51bd70090550bc3450c77804c54640 | vier abgeschlossene Transaktionen, eine fehlgeschlagene; keine Robert |
| fantasy-management/generated/operations/source-freshness.json | 1ca8b1bfc237745698e19b748f9f2e55f50dfb73 | 16.12., degraded; CBS und FFC stale, proceed_degraded, no-event nicht zulässig |
| [W14 Ex-ante](2026-week-14-lineup-ex-ante-decisions.md) | unveränderte historische Akte | damalige Entscheidungen, externe Pregame-Zeilen, Locks |
| Stoned Lack #617, W14 Review, 14.12.2026 laut Sendung | Nutzertranskript, ca. 2:22 h | qualitative postgame Evidenz bis vor Monday Night; Zeitmarken unten |

Bei der ursprünglichen Analyse waren Derived-Actuals noch nicht verfügbar; beim Persistieren sind 34/37 historische Spieler per CanonicalPlayerID mit finalen Derived-Actuals verknüpft, alle 34 exakt gleich. Die drei fehlenden Derived-Records haben im Liga-Matchup jeweils 0 Punkte (Sleeper IDs 13287, 8130, 8137); keine fehlenden Werte als bewiesene Derived-Null ausgeben. Alle 13 Starter und wesentlichen aktiven Bench-Alternativen stimmen exakt überein. 24 offensive Feldspieler mit positiven OffenseSnaps, Fairbairn mit Snap-Record ohne OffenseSnaps; die übrigen 12 ohne Snap-Record, nicht als gemessene Null ausweisen. Die Scoring-Finality impliziert keine vollständige Usage-Finality.

Externe Evidenz aus dem ursprünglichen Review ist nur insoweit belastbar, wie die Quellen tatsächlich im Chat bzw. Ex-ante dokumentiert wurden. Nicht erneut abrufbare Web-Detailwerte, URLs, exakte Routes, Target Shares, medizinische Angaben und Wetterdetails werden hier nicht als unabhängig verifizierte Tatsachen reproduziert. Das direkt vorliegende Nutzertranskript #617 ist eine zusätzliche externe Quelle, kein unabhängiger PBP-Replay; ASR-Fehler, unklare Namen/Zahlen und redaktionelle Meinungen beachten. Die Folge wurde vor dem Monday-Spiel aufgenommen und ist kein vollständiger Review der Jacksonville-/Pittsburgh-Spieler. Formale Podcast-Package-Extraktion und Ablage sind nicht Bestandteil dieser Freigabe. Die Ex-ante-Akte bleibt unverändert.

## 2. Ergebnis und Liga

| Team | Ist | Best Ball | Gap | Effizienz |
|---|---:|---:|---:|---:|
| Marcel | 264,32 | 270,48 | 6,16 | 97,72% |
| Flo | 244,78 | 255,78 | 11,00 | 95,70% |
| Robert | 185,88 | 214,48 | 28,60 | 86,67% |
| Tim | 175,46 | 195,40 | 19,94 | 89,80% |
| Dennis | 173,30 | 238,22 | 64,92 | 72,75% |
| Jan | 170,24 | 195,76 | 25,52 | 86,96% |

Robert erzielt drittbesten Istscore, aber nur viertbestes Best-Ball-Potenzial. Selbst perfekte eigene Auswahl hätte gegen Flos tatsächliche Aufstellung 30,30 Punkte Rückstand gelassen; beiderseitig optimal 41,30. Der Selektionsverlust erklärt 28,60/58,90 = 48,6% des tatsächlichen Rückstands als rein arithmetischen Gegenvergleich, nicht als kausalen Prozessfehler. Saison-Effizienz laut ursprünglichem Weekly-Recap 81,30%. W12–14 Ist: 129,36 / 142,80 / 185,88, erkennbarer Rebound, aber großer Gegner- und Verfügbarkeitsnachteil. W15 muss Robert mehr als 58,90 Punkte auf Flo gutmachen (Gleichstand separat nach Ligaregeln). Die ursprüngliche App-Vorschau 169,55 vs 217,73 für W15 war ein früher, konditionaler Snapshot, keine aktuelle oder kalibrierte Siegchance; die damals angezeigte sehr geringe Win Probability ist kein belastbarer Entscheidungsmesser.

## 3. Finale Starter und getrennte Modelldiagnose

V4-C = gerundeter Donnerstag-Capture aus Ex-ante, nicht aktualisiert für Sonntag-Inactives; conditional-on-participation. Ist = kanonische Ligapunkte. Snap-Zahlen aus vorläufiger W14-Partition.

| Slot | Spieler | V4-C | Ist | Delta | Off. Snaps / Anteil |
|---|---|---:|---:|---:|---|
| QB1 | Patrick Mahomes | 19,11 | 15,92 | −3,19 | 62 / 100% |
| QB2 | Jayden Daniels | 16,05 | 14,66 | −1,39 | 57 / 100% |
| RB1 | Kenneth Walker III | 22,92 | 10,50 | −12,42 | 50 / 81% |
| RB2 | Saquon Barkley | 9,40 | 6,10 | −3,30 | 27 / 59% |
| WR1 | Ladd McConkey | 10,58 | 18,00 | +7,42 | 45 / 78% |
| WR2 | Tetairoa McMillan | 15,04 | 18,10 | +3,06 | 58 / 76% |
| TE1 | Tyler Warren | 10,32 | 6,40 | −3,92 | 73 / 94% |
| TE2 | Harold Fannin Jr. | 11,77 | 16,50 | +4,73 | 61 / 84% |
| FLEX1 | Dylan Sampson | 9,58 | 16,10 | +6,52 | 36 / 49% |
| FLEX2 | Jakobi Meyers | 9,76 | 23,80 | +14,04 | 50 / 78% |
| FLEX3 | Breece Hall | 12,43 | 8,60 | −3,83 | 33 / 45% |
| FLEX4 | Kyle Monangai | 11,61 | 16,20 | +4,59 | 49 / 82% |
| K | Ka'imi Fairbairn | 10,68 | 15,00 | +4,32 | 0 / 0% (Kicker) |
| **Summe** | | **169,25** | **185,88** | **+16,63** | |

Die Rundung der einzelnen Capture-Werte ergibt 169,25 statt ca. 169,24 im Ex-ante-Text. Keine nachträgliche Projektion aus dem aktuellen Modell einsetzen. Meyers, McConkey, Sampson und Monangai kompensieren u.a. Walker. Ein Wochenaggregate-Fehler nahe null wäre kein Nachweis guter Rollenprojektion: die pre-lock News zu Swift/Judkins wurden im Donnerstag-Modell nicht berücksichtigt.

## 4. Vollständiger historischer Wochenkader (37/37)

Starter siehe Abschnitt 3; Bank/Reserve/Taxi unten. Rosterbereiche aus historischer Ex-ante-Rekonstruktion, kein Rückschluss aus heutiger Post-Waiver-Ownership. Null bedeutet Liga-Scoring, nicht automatisch gespielte Snaps. Verletzungsstatus als damaliger bzw. im ursprünglichen Review berichteter Kontext, nicht als heute verifizierte medizinische Diagnose.

| Bereich | Pos. | Spieler | Ist | Off. Snaps / Anteil | Interpretation / Recheck |
|---|---|---|---:|---|---|
| Bank | QB | Tyler Shough | 0 | – | OUT; QB-Coverage prüfen |
| Bank | RB | Cam Skattebo | 6,20 | 32 / 48% | Tracy-Rückkehr, Receiving-Ceiling |
| Bank | RB | Chase Brown | 21,00 | 60 / 82% | stärkster RB-Rebound; siehe SL |
| Bank | RB | D'Andre Swift | 0 | – | inaktiv; Monangai abhängig von Rückkehr |
| Bank | RB | Jonathon Brooks | 14,90 | 20 / 26% | positiver Rollenhinweis, Hubbard dominiert |
| Bank | TE | Colston Loveland | 0 | – | OUT, Rückkehr beobachten |
| Bank | TE | Trey McBride | 0 | – | Bye, W15 Priorität bei Verfügbarkeit |
| Bank | WR | Adonai Mitchell | 7,10 | 62 / 84% | einziger Catch TD laut SL; schwaches Umfeld |
| Bank | WR | Brian Thomas Jr. | 2,00 | 39 / 61% | weitere Usage-/Rollenprüfung, kein impulsiver Cut |
| Bank | WR | George Pickens | 0 | – | Bye, W15 Priorität bei Verfügbarkeit |
| Bank | WR | Germie Bernard | 5,60 | 51 / 89% | Snaps ohne Punkte; Target-/Marktprüfung |
| Bank | WR | Jack Bech | 7,40 | 23 / 27% | Verfügbarkeit und Rolle prüfen |
| Bank | WR | Jaylen Waddle | 9,70 | 43 / 68% | Bryant derzeit stärkere Starterthese |
| Bank | WR | Malik Nabers | 13,60 | 53 / 80% | schwieriges Seattle-Matchup relativieren |
| Bank | WR | Marvin Harrison Jr. | 8,80 | 63 / 77% | Rollen-/Effizienzrecheck |
| Bank | WR | Pat Bryant | 17,90 | 49 / 78% | zweiter produktiver Spieltag, TD-Risiko |
| Bank | WR | Puka Nacua | 0 | – | verletzt, aktiver Slot nicht gleich spielbereit |
| Reserve | QB | Jaxson Dart | 0 | – | IR; keine unmittelbare Coverage |
| Reserve | RB | Jeremiyah Love | 0 | – | IR; langfristige Asset-These getrennt |
| Reserve | WR | Alec Pierce | 0 | – | IR |
| Reserve | WR | Davante Adams | 0 | – | IR; Rückkehr offen |
| Reserve | WR | De'Zhaun Stribling | 0 | – | IR; SF Target-Konkurrenz bei Rückkehr |
| Taxi | WR | Antonio Williams | 0 | – | verletzt; Daniels-Stack nur perspektivisch |
| Taxi | WR | Chris Bell | 6,10 | 66 / 85% | Snaps als Entwicklungssignal; Promotion nicht kostenlos |

25 positive Spieler, 12 Null-Punkte-Spieler (zwei Byes, zehn verletzungs-/availabilitybezogene Fälle laut historischem Kontext). 24 positive offensive Feldspieler plus Kicker. Bell ist ein Taxi-Asset, kein automatisch disponibler Bench-Starter; historischer Best Ball benötigt keine hypothetische Promotion oder Reserve-Aktivierung. Keine in W14 ausgeführte eigene Transaktion; vier abgeschlossene fremde Transaktionen und ein fehlgeschlagener Claim. Die ursprüngliche Rosteranalyse fand keine zwingende Kicker-Änderung und priorisierte QB-Coverage sowie die Marginal-Slot-Kandidaten Meyers, Bernard und Brooks; aktuelle Markt-/Salary-/Churn-Bewertung bleibt getrennte Aufgabe.

## 5. Hindsight-Maximum und Decision-Opportunity-Matrix

| Illustrativer Tausch (Slot-Reorganisation möglich) | Ist | Alternative | Ex-post-Gewinn |
|---|---:|---:|---:|
| Hall → Brown | 8,60 | 21,00 | 12,40 |
| Barkley → Bryant | 6,10 | 17,90 | 11,80 |
| Walker → Brooks | 10,50 | 14,90 | 4,40 |
| Summe | | | 28,60 |

Alle drei Alternativen waren aktive gehaltene Spieler. Der theoretische Best Ball von 214,48 ist damit ohne Reserve-/Taxi-Promotion erreichbar; feste RB/WR/TE-Slots werden dabei gemeinsam neu zugeordnet. Dies ist ein Ex-post-Oracle, keine Empfehlung, die vor Kickoff bekannt war.

| Epoche / Lock MEZ | Entscheidung / Alternativen | Damalige Evidenz und Bewertung |
|---|---|---|
| Do. 10.12., ~19:29, kein eigener Thursday-Lock | Vorläufige W14-Aufstellung nach W13, McBride/Pickens Bye | Externe Evidenz auf Nutzerwunsch primär; Modell nur Diagnose. Keine irreversible eigene Aktion. |
| So. 13.12., ~12:43 | Judkins OUT: Sampson; Meyers statt Nabers; Swift/Monangai/Hall noch offen | Sampson Receiving und Meyers W13 15 Targets; gute Prozesse, noch keine vollständige Inactive-Evidenz. |
| So. ~18:30, alle drei RB 19:00 | Swift inaktiv → Monangai; Sampson START | Gezielte finale News; Monangai/Swift-Hierarchie explizit konditional, Sanders-Committee-Risiko bekannt. |
| So. vor 19:00 (Minuten unbekannt) | Hall statt Brown | Footballguys 13,27 vs 12,43, Fortified Fantasy 12,3 vs 10,8, Fantasy Trade Target 11,9 vs 15,2; FantasyPros Hall vor Brown, SL Brown-Receiving und Hall/Allen-Problem. Enges Reversal (subjektiv 55:45), kein eindeutiger Konsens. |
| So. vor 19:00 | Barkley statt Nabers; Bryant/Skattebo/Waddle Bench | Barkley/Nabers: Footballguys 11,32 vs 12,76, DK FLEX40 vs 42, SL Barkley favorisiert; Seattle-Matchup und späterer Lock Nabers. Bryant-Volatilität; Sampson bevorzugt. |
| So. 19:00 persönlicher Cutoff | 13 Starter bestätigt; Walker, beide QB und TE Pflichtslots | Shough OUT/Dart IR, McBride Bye/Loveland OUT. Keine eigene verfügbare QB-/TE-Alternative; mögliche FA-Optionen separat, kein Add bestätigt. |
| So. 22:05/22:25; Di. 02:15 | Späte Spieler wie McConkey/Meyers, Bench Nabers/BTJ | Kein belegter späterer manueller Eingriff, Nutzergrenze 19:00. AutoSubs nicht unabhängig bestätigt, keine hypothetische späte Reaktion als versäumte Aktion werten. |

**Same-information re-decision:** Brown vor Hall mit leichtem Lean, nicht als sichere ex-ante Erkenntnis. Die bereits beobachtete Hall/Allen-Rotation und Browns Receiving-Pfad hätten bei nur marginalem Rankingvorteil Hall stärker gewichtet werden können. Barkley vs Nabers: leichter Lean Nabers bei stärkerem Gewicht auf Receiving und Offense-Risiko, damaliger Barkley-Call trotzdem vertretbar; Bryant-Overperformance war nicht hinreichend sicher vorhersehbar. Bryant statt Sampson hätte nur 1,80 Punkte gewonnen; Sampson-Call bleibt gut begründet. Walker statt Brooks war vorab klar vertretbar, Hindsight-Verlust primär Outcome Regret. Swift→Monangai und Judkins→Sampson sind positive Beispiele für die Aktualisierung nach konkreten Rollenöffnungen. Meyers-Start war durch Target-Volumen begründet und bestätigt. Kein pauschales Abwerten der gesamten Entscheidungskette aufgrund der Niederlage.

**Current-information re-decision:** Brown vor Hall deutlich; Barkley vorerst aus Starterkern, Bryant ernsthafte FLEX-Option. Keine rückwirkende Änderung des Ex-ante-Konfidenzwerts. Für W15 aktuelle Injury-/Ownership-/Matchup-Evidenz neu prüfen; hier keine finale Aufstellung oder Transaktion.

## 6. Externe qualitative Ergänzung — Stoned Lack #617

Zeitmarken beziehen sich auf das bereitgestellte ASR-Transkript, nicht auf unabhängig gesicherte Audio-Captures. Punktwerte der Liga bleiben maßgeblich; redraft/ROS-Takes sind nicht automatisch Dynasty-Empfehlungen.

### 6.1 Cleveland: Dylan Sampson und Raheim Sanders (1:22:44–1:25:36)

| Drive | Sampson Opportunities | Sanders Opportunities |
|---|---:|---:|
| 1 | 4 | 1 |
| 2 | 4 | 4 |
| 3 | 3 | 2 |
| Summe | 11 | 7 |

Sampson 61,1% der genannten 18 Opportunities dieses Duos in den ersten drei Drives. Laut Hosts nach 24:6-Führung nur noch drei Touches für Sampson; Sanders profitierte stark von später Lead Protection. Sampson als Passing-Down-/Receiving-Option; Sanders laut Podcast ohne Targets. Judkins-Rückkehr reduziert beide Volumina; eigener Receiving-Pfad macht Sampson dennoch interessanter als reinen Handcuff. Dies sind konkrete **zu testende** PBP-Hypothesen, keine aus eigener Play-Timeline bestätigten Befunde. Opportunity = Carries + Targets, nicht Reception doppelt zählen; frühe Drives sind nicht per Definition kompetitive Spielsituationen. Vollständige Rollenstabilität über mehrere Spiele offen.

### 6.2 Cincinnati: Chase Brown (1:34:17–1:37:08)

SL nennt 17 Carries/80 Yards/1 TD, 5 Targets/4 Receptions/30 Yards, 21 PPR-Punkte, dominante Rolle bei lange offenem Spiel. Der eigene Snap-Readback 82% vs 64% W13 unterstützt die Wochenrollen-These. Brown/Perine-Game-Script-Hypothese: Brown könnte in engen Spielen besonders wertvoll sein, die Rolle in klaren Führungen ist nicht automatisch gleich. Hosts Top-20-/Top-15-Lean gegen Carolina, danach Indianapolis. Neue Wochen-Evidenz und bereits bekannte Receiving-Evidenz trennen. Kein universeller Beweis einer dauerhaften Workhorse-Rolle.

### 6.3 Jets: Breece Hall und Braelon Allen (1:37:11–1:40:29)

SL nennt 11 vs 16 Carries, Hall 7 Targets, Drive-by-Drive-Rotation auch bei engem Spielstand. Bereits vor Bye sichtbarer Wechsel laut Podcast. Eigener Snap-Readback Hall 45% stützt Committee-Befund; 7 Targets sind ein positives Gegensignal. Schwache Offense und limitierte Gesamt-Opportunity reduzieren Ceiling. Mitchell laut SL nur ein Catch (TD), trotz hohem Snap-Anteil. Dynasty-Hold nicht automatisch Start, keine Drops aus Redraft-Frust ableiten.

### 6.4 Philadelphia und Giants (44:29–51:55)

Barkley: aus Sicht der Hosts sehr problematisches Umfeld, Philadelphia laut Podcast ohne Punkt gegen Indianapolis, kommende Gegner Seattle/Houston/San Francisco. Redraft-Drop-These ausdrücklich nicht auf Dynasty übertragen; Salary/Retention separat prüfen. Tanking-Vermutung ist unbestätigte Meinung, keine Tatsache. Nabers: Seattle-Performance relativieren; SL nennt 7 Targets, keine sichere Übernahme abweichender früherer Target-Angaben. Skattebo/Tracy 12:15 Opportunities laut Podcast; Tracy kann einen erheblichen Anteil der RB-Targets übernehmen. Skattebo Hold, Ceiling/Receptions beobachten.

### 6.5 Chicago (36:32–39:43; 2:17:13–2:17:45)

Monangai profitierte von Swifts Ausfall (Podcast nennt 22:2 Touches gegenüber Salvon Ahmed, unklare ASR-Details; nicht unabhängig harmonisiert). Eigener Snap-Readback 82%. Wenn Swift gesund zurückkehrt, deutlich andere Rolle; Hosts sehen Monangai dann hinter anderen ROS-RBs. Loveland bleibt Injury-Recheck. Kein automatischer Transfer des Week-14-Usage-Sprungs auf W15.

### 6.6 Denver: Bryant und Waddle (2:00:22–2:04:40; 2:08:48–2:10:05)

Bryant W13–14 laut Podcast 24,7 PPR pro Spiel, 14 Targets insgesamt, rund 36% Punkte aus TDs (Liga W14 17,90; W13-Wert im historischen Review). Hosts halten Entwicklung für grundsätzlich real, bleiben skeptisch gegenüber niedriger Passing-Produktion und Konkurrenz; RJ Harvey als eigenständigere Rolle bevorzugt. Bryant hochattraktiver Redraft-Waiver, Waddle aus Redraft-Sicht wenig relevant. Eigener Dynasty-Kontext: Bryant vor Waddle für aktuelle Starterrelevanz, nicht automatisch höherer Trade-/Dynasty-Wert; künftige Klassifikation erst nach separater Approval und Marktprüfung.

### 6.7 QB und weitere eigene Spieler

- Daniels (52:05–56:23): Washington-Passing-Volumen schwach, 79 Passing Yards laut SL, Hosts vermuten gesundheitliche Einschränkungen. W15 Atlanta, spätere Matchups schwieriger. Keine medizinische Diagnose aus Podcast; Dynasty-Wert separat.
- Mahomes/Walker (2:04:40–2:05:47): enttäuschendes KC-Spiel; Walker 81% Snaps, deshalb kein Beleg für strukturellen Rollenverlust. Mahomes Injury-Recheck und verfügbare QB-Coverage essenziell.
- Fannin (1:22:36–1:23:15): produktiver Bestandteil Cleveland, eigenes 84% Snap-Signal. Warren (2:19:42–2:20:12): relevante TE-Option, Otton als Redraft-Ceiling-Alternative diskutiert; McBride-Rückkehr und zwei Pflicht-TEs berücksichtigen.
- McConkey (21:26–22:18, 1:58:18–1:59:16): positiver Rebound, einer der wenigen vertrauenswürdigen Chargers; 2027-Draft-These redraft, keine neue Dynasty-Rankzahl.
- McMillan/Brooks (56:32–59:53, 2:14:20–2:14:37): produktives Carolina-Umfeld, Brooks positive Teilrolle hinter dominantem Hubbard. McMillan weiter klarer Starter.
- Stribling (1:10:14–1:10:36): mögliche zusätzliche SF-Konkurrenz, keine bestätigte Rückkehr. Adams (1:20:44–1:21:40): Hosts wünschen Rückkehr; keine belastbare Injury-Prognose.
- Meyers, Thomas, Bernard: Monday-Night-Review fehlt in #617. Liga-Ist und Snap-Readback nutzen, nicht imaginierte Podcast-Takes. Meyers weiterhin kurzfristig wertvoll; BTJ/Bernard Rollenprüfung.

## 7. QB- und Waiver-Forschungsprioritäten (historische Review-Perspektive)

Mahomes-Verfügbarkeitsrisiko, Shough OUT und Dart IR sowie Daniels' schwache Passing-Produktion bedeuten nicht nur Backup-Bedarf, sondern möglicherweise Upgrade-Bedarf. Die am Sonntag verfügbaren Optionen Darnold, Mariota, J.J. McCarthy und Shedeur Sanders waren noch keine eindeutig besseren damaligen Starter. Für W15 neue Information nötig.

| Kandidat | Review-These | SL-Zeit |
|---|---|---|
| Anthony Richardson | Top-Research; laut Hosts QB4 PPG W12–14 (nur 2 Spiele), ca. 5 Punkte/Game Rushing, TEN/CIN/CLE; Interception-/Job-Security-Risiko | 1:46:18–1:52:43; 2:06:11 |
| Shedeur Sanders | 30/33, 235 Yards, 1 Pass-TD, 4 Rushes/23 Yards laut SL; kontrollierte Offense, begrenztes Passing-Ceiling, möglicher Fannin-Stack | 1:22:44–1:28:38 |
| Baker Mayfield | Luck optimistisch, Stone skeptisch; NO/ATL, mögliche Outlier-Produktion | 1:00:01–1:07:16 |
| Bryce Young | interessanter CIN-Game-Script-Kandidat, spätere Matchups begrenzen | 56:32–59:53; Q&A |
| Sam Darnold | fünf TDs laut SL, nicht nachhaltig ohne Volumen; abwerten | 2:18:39–2:19:34 |
| Justin Herbert / J.J. McCarthy | eher W16 bzw. W17, divergierende Host-Meinungen | 1:56:34–2:00:22; 2:06:11–2:06:46 |

Vorläufige Research-Reihenfolge Richardson, Sanders, Mayfield, Young, Darnold, Herbert, McCarthy; keine verifizierte Waiver-Ownership-Liste für den 16.12. nach dem Waiver-Lauf, keine finale Add/Drop-Empfehlung. Dynasty-Wert, Salary/Cap, Job Security, Liga-Ersatzniveau und Drop-Kosten separat. QB–Fannin-Korrelation ist eine zu messende Hypothese, kein empirisch etablierter Vorteil. Zwei RB/TE-Passfänger desselben QB können sowohl gemeinsame Offense-Effekte als auch Target-/TD-Konkurrenz haben.

Weitere Research-Kandidaten aus Waiver-Segment 2:06:54–2:10:05: Ted Hurst (Ceiling, möglicher Dynasty-Pfad), Cade Otton (Godwin-Abhängigkeit, TE-Überangebot im eigenen Kader beachten), RJ Harvey falls tatsächlich frei, Bhayshul Tuten nur bei geklärter Verfügbarkeit. Raheim Sanders, Jaylen Wright und Kaytron Allen niedrigere Priorität (Game Script/Committee), Quentin Johnston schwierigere Matchups. Kein Kicker-Wechsel aus W14 erkennbar. Redraft-Empfehlungen, Bench zu leeren oder Gegner zu blockieren, nicht ohne Dynasty-/Salary-/Churn-Prüfung anwenden.

## 8. Priorisierte W15-Rechecks und Prozesslehren

- QB zuerst: Mahomes/Daniels/Shough/Dart, tatsächliche Fantasy-FA-Ownership, aktuelle externe Rankings und mögliche Add/Drop-Grenze. Nicht aus dem Review eine heute noch verfügbare Option behaupten.
- Skill-Boundary neu optimieren: Walker, McMillan, McConkey, McBride, Pickens (soweit fit) zunächst hohe Priorität; Brown/Meyers/Fannin/Bryant aufgewertet; Nabers/Warren/Hall/Barkley gemeinsam mit allen Alternativen vergleichen. Swift/Monangai sowie Judkins/Sampson konditional; Brooks, Skattebo, Waddle, Harrison weitere Alternativen. Kein garantierter Start aufgrund von Namen oder einer einzelnen starken Woche.
- Marginale Assets und protected churn: ursprünglicher Roster-Snapshot 17/10 startable Skill Pool, kein pauschaler Cut. Aktuelle Roster- und Marktinformationen neu lesen; kein State-/Seed-Update.
- Reversal-Guardrail als Vorschlag: kleine Rangdifferenz gegen mehrwöchige Rollen-Evidenz und Gegenhypothesen abwägen; Zeit/Quelle/Unsicherheit erfassen. Nicht als neue verbindliche Regel beschlossen.
- Opportunity-Provenance trennen: verletzungsbedingt geöffnete Rolle vs. erarbeitete dauerhafte Rolle. Sampson und Monangai exemplarisch.
- Playoff-Rückstand: obere gemeinsame Score-Verteilung statt reine Medianmaximierung untersuchen; Stack-/Gegnerkorrelation nur mit empirischer Evidenz und persönlichem Sunday-Cutoff. Keine ungeprüfte Siegchance oder automatische Risikoheuristik.
- Quellenkalibrierung: Ex-ante, outcome, aktuelle Rollen-Evidenz, Modellqualität und Analystenqualität getrennt; CBS/FFC degraded berücksichtigen.

## 9. Drive-by-Drive-Forschung — bestehendes Issue #1780, kein neues Projekt

Die in #617 sichtbare situative Opportunity-Methode ist keine neue Architekturidee. Bereits nach W12 wurden Hall/Allen und Brown/Perine im [Issue #1780](https://github.com/Lolindhir/fantasy-app/issues/1780) als Testfälle spezifiziert; [CP1](../../../../research/nfl-games/2026/2026-12-02-situative-player-usage-cp1.md) ist via PR #1783 auf main archiviert. CP1 verglich echte Wochenaggregate W7–12 (Hall W9–12 65,52→46,43% RB-Opportunity; Brown W7–12 69,57→50,00%) und definierte Feld-/Coverage-/Identity-Gates, Kontrollfälle und vorläufiges lag-only Validierungsprotokoll. Kein Original-PBP-Replay, keine echte Drive-Timeline, kein Backtest. Der dokumentierte Blocker ist Zugriff auf binäre GZIP-Releasebytes; Connector kann diese nicht ausgeben.

Die technische Vorarbeit [#1077](https://github.com/Lolindhir/fantasy-app/issues/1077) ist abgeschlossen: Original-PBP-Archiv und Shared GameDetails v2 produktiv. Neues Manifest am 16.12.: Revision 35, 36.228 Zeilen, 208 beobachtete GameIDs, 372 Spalten, 14.545.233 Bytes, SHA256 544cbcabea9210ebb5c9a7c93f0c1193fd6dd334f406ec564094173d59414e93. SourceCompletenessCertified=false; UpstreamFullGameCompletenessVerified=false. Mehr archivierte Daten sind kein Nachweis vollständiger Plays oder gelösten Zugriffs.

**W14-Anwendungsfälle für das bestehende Forschungsprojekt (Vorschlag, kein Scope- oder Implementierungsentscheid):**
- CLE Sampson/Sanders: erste Drives 11:7 laut Podcast, spätes Lead-Protection-Volumen, Passing-Down-Rolle; Score/Clock/WP-Sensitivität.
- NYJ Hall/Allen: driveweise Rotation bei engem Spielstand und mehrwöchiger Trend, Receiving-Share als Gegensignal.
- CIN Brown/Perine: Wiederanstieg der kompetitiven Opportunity gegenüber W12.
- Kontrollfälle Monangai (injury-opened), Brooks/Hubbard (Blowout/Teilrolle), Skattebo/Tracy (Receiving-Konkurrenz).

Bestehender nächster Schritt #1780: lesbarer, SHA-gepinnter Originalasset-Replay mit Feld-/Coverage-/ID-Audit, Abgleich zu Boxscores, keine Schätzung fehlender Plays; erst danach chronologische Timelines und Mehrwochenvalidierung. Competitive Game State ≠ Competitive Scrimmage; Drive Opportunity ≠ On-field Drive Participation. High-Value-Usage (Red Zone/Goal Line, Targets, Two Minute) als getrennte Komponenten; keine willkürliche Gewichtung oder harte Garbage-Time-Schwelle. Consumer-Synthese in #1785, möglicher Fantasy-Operations-Consumer #204, Prognosevalidierung abgestimmt mit #1451/#697. Keine neue Source, kein Produktionsmodell, kein Workflow oder Writer aus diesem Review.

## 10. Schlussfolgerung

W14 war ein klarer sportlicher Rückstand, aber keine allein durch Start/Sit verursachte Niederlage. Brown/Hall ist der wichtigste plausible Decision-Regret-Fall; Barkley/Nabers enger Grenzfall, Bryant/Brooks vor allem neue Rollen-/Outcome-Evidenz. Sampson und Monangai wurden sinnvoll aus konkreten Injury-Updates gestartet. Die Podcast-Ergänzung erhöht vor allem die Relevanz der situativen Usage-Hypothesen und der QB-Research. Langfristige Dynasty-Entscheidungen benötigen neue Markt-/Salary-/Roster-Evidenz. Keine Transaktion, neue Regel, Modelländerung oder Aktivierung von Monitoring aus dieser Akte.
