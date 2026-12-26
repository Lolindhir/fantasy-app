# Mighty Giants — NFL Week 12 (2026): Roster + Lineup Postmortem

**Review:** 01.12.2026 (MEZ), nach Monday Night; ergänzt um Stoned Lack #613, vom Nutzer zur Persistierung freigegeben.  
**Team:** Mighty Giants, TeamID 1, CanonicalLeagueRosterID clr-a8e576139994570d82e9ea2ed3f42b1b. Gegner: Dennis / DennisLACards, TeamID 5.  
**Ergebnis:** 129,36 : 149,68 (−20,32); 6–6, Platz 3, Playoff-Qualifikation gesichert.  
**Format:** 6 Teams, Full PPR, 2 QB / 2 RB / 2 WR / 2 TE / 4 RB-WR-TE-FLEX / 1 K. Playoffs ab Week 14.  
**Status:** `league_scoring_verified__derived_pending`. Retrospektive Analyse, kein versiegelter Decision Record. [Zeitgenössische Ex-ante-Akte](2026-week-12-lineup-ex-ante-decisions.md) bleibt unverändert. Keine Transaktionen, Regel-, Knowledge-, Modell- oder Writer-Änderungen.

## 1. Evidenz und Finalitätsbrücke

| Quelle | Blob-SHA / Stand | Befund |
|---|---|---|
| `data-source/nfl/game-finality/2026.json` | 0731a0d26f9e69637e5ba2bdc2c151184d130c4f | REG W12: 16/16 Games final |
| `data-source/leagues/nfl-reise/seasons/2026/matchups/week-12.json` | f6117c1c7efe7f8e3f08e9e247c7abcb54a16f76 | 13 gewertete Starter, 37 kontrollierte Spieler, 129,36 |
| `data-derived/team-week-performance/nfl-reise/2026/12.json` | 7ac0504d3380030fd3acc610a476922868226d56 | League-scored-week-confirmed; 196,32 Best Ball |
| `data-derived/player-week-fantasy/nfl-reise/2026/12.json` | 5fe991af614f617cbfc91304724f1b9f8a909d84 | ActualScoringEvidenceFinalized=false, 840 unavailable; TargetWeeklyRosterFinalized=false |
| `data-source/nfl/snap-counts/2026/12.json` | f7f5e3eaceebe2f86524fc6c42f31d29e5dfe408 | Finalized=false |
| `data-source/leagues/nfl-reise/seasons/2026/transactions/week-12.json` | 2ed61386ef6bde0f44276238ae835d3965c6864c | Wochen-Transaktionsquelle |
| `fantasy-management/generated/operations/managed-roster-overview.json` | ff248b4a17eef967181d9dbc13c8a37621e13510 | 01.12. 04:47 UTC quellenderiviert; Klassifikationsseed 14.11. |
| [Ex-ante W12](2026-week-12-lineup-ex-ante-decisions.md) | c07836582d6c967370833dd02cf9314f71a76fc3 | Zeitfenster, damalige Optionen, historische externe Rankings und konditionale V4-C-Projektionen |
| App-Ansichten `public/data/Matchups.json`, `WeeklyRecaps.json`, `Standings.json`, `League.json` | ursprünglicher Review 01.12.; damalige Blob-SHAs nicht erneut rekonstruiert | Liga-/Saisonvergleich und nächste Woche |

Externe Evidenz: ursprüngliche Chat-Recherche zu Boxscores, Usage, Verletzungen und Experteneinschätzungen; genaue URLs/Revisionen sind in der hier verfügbaren Zusammenfassung nicht vollständig erhalten. Die unten wiedergegebenen Detailwerte daraus sind daher **nicht erneut unabhängig verifiziert** und keine finalen harmonisierten Usage-Daten. Die historische externe Pregame-Basis ist mit ihren Quellen- und Revisionsgrenzen in der Ex-ante-Akte erhalten. Stoned Lack Folge 613, Week-12-Rückblick, vom Nutzer bereitgestelltes automatisches Transkript (Aufnahme Montag 30.11., vor MNF-Ende); Zeitmarken unten. Keine vollständige Episode-Package-Extraktion oder Übernahme in Knowledge beantragt. Podcast-Kennzahlen und Filmdeutungen sind attribuierte externe Takes, keine unabhängigen Messungen. PPR des Podcasts nicht ungeprüft mit Liga-Scoring gleichsetzen. Die eigentlichen Usage-Grafiken sind nicht Bestandteil des Transkripts.

Offizielle Liga-Istpunkte sind maßgeblich; der nicht finalisierte PlayerWeekFantasy-Actual ist kein zweiter bestätigter Istwert. Vollständiger Cross-Source-Actual-/Snap-/Route-Abgleich bleibt offen. AutoSub-Paarungen nicht unabhängig belegt; alle 13 geplanten Starter wurden tatsächlich gewertet.

## 2. Ergebnis und Liga

| Manager | Ist | Best Ball | Gap | Effizienz | Bilanz nach W12 | PF Saison |
|---|---:|---:|---:|---:|---|---:|
| Tim | 260,62 | 306,84 | 46,22 | 84,94 % | 6–6 | 2369,94 |
| Flo | 253,16 | 260,96 | 7,80 | 97,01 % | 10–2 | 2621,16 |
| Marcel | 191,54 | 216,82 | 25,28 | 88,34 % | 6–6 | 2173,96 |
| Jan | 163,76 | 230,88 | 67,12 | 70,93 % | 4–8 | 2296,52 |
| Dennis | 149,68 | 227,88 | 78,20 | 65,68 % | 4–8 | 1915,72 |
| Mighty Giants | 129,36 | 196,32 | 66,96 | 65,89 % | 6–6 | 2273,58 |

Mighty Giants hat den niedrigsten Istscore und das niedrigste Best-Ball-Potenzial der Woche, aber nicht die niedrigste Effizienz (Dennis). Eigene schlechteste Woche in Ist, Potenzial und Effizienz laut bisherigem Saisonreview. W1–11 im Mittel ca. 194,93 Ist / 235,88 Potenzial (historischer Chatvergleich); W12 ist sowohl Produktions- als auch Aufstellungsproblem. Vier Playoff-Plätze; Jan und Dennis können bei nur noch einem Regular-Season-Spieltag 6 Siege nicht erreichen. Seeding bleibt offen.

## 3. Starter und Modell-Diagnose

Konditionale V4-C-Werte aus Ex-ante-Akte, keine unbedingten Erwartungswerte und keine alleinige Entscheidungsautorität.

| Slot | Spieler | V4-C | Ist | Ist minus V4-C |
|---|---|---:|---:|---:|
| QB1 | Patrick Mahomes | 20,45 | 7,16 | −13,29 |
| QB2 | Jayden Daniels | 19,54 | 8,10 | −11,44 |
| RB1 | Saquon Barkley | 9,22 | 0,70 | −8,52 |
| RB2 | D'Andre Swift | 16,37 | 29,20 | +12,83 |
| WR1 | George Pickens | 16,39 | 11,70 | −4,69 |
| WR2 | Malik Nabers | 15,64 | 11,70 | −3,94 |
| TE1 | Colston Loveland | 10,12 | −0,50 | −10,62 |
| TE2 | Trey McBride | 16,88 | 18,70 | +1,82 |
| FLEX1 | Cam Skattebo | 14,02 | 7,30 | −6,72 |
| FLEX2 | Chase Brown | 14,38 | 4,00 | −10,38 |
| FLEX3 | Breece Hall | 13,88 | 2,30 | −11,58 |
| FLEX4 | Jakobi Meyers | 9,40 | 12,00 | +2,60 |
| K | Ka'imi Fairbairn | 10,46 | 17,00 | +6,54 |

Zwei QBs zusammen 15,26; fünf gestartete RBs 43,50, davon Swift 29,20. Die übrigen vier RBs zusammen 14,30. Verletzungen bei Barkley, Loveland und Skattebo; Weather-/Team-Offense-Risiko bei QB. Keine pauschale Modellschuld: In-Game-Verletzung, echte Rollenveränderung, ungünstige Realisierung und bedingte Projektion auseinanderhalten.

## 4. Gesamter Wochenkader (Outcome, nicht heutige Startberechtigung)

Neben den 13 Startern:

| Spieler | Bereich im Review | Ist | Einordnung |
|---|---|---:|---|
| Tyler Shough | Bank | 14,22 | ernsthafte QB-Alternative; nicht allein nach einem besseren Outcome befördern |
| Kyle Monangai | Bank | 15,90 | zwei TD; Swift weiterhin richtig gestartet, Konkurrenz beobachten |
| Tyler Warren | Bank | 12,30 | 9 Targets/6 für 63 laut ursprünglichem Usage-Review; bessere TE-Alternative im Rückblick |
| Marvin Harrison Jr. | Bank | 16,30 | mehr Spielzeit, aber nur 4 Targets laut Podcast; kein automatischer Starter |
| Adonai Mitchell | Bank | 15,50 | 3/65/TD auf 4 Targets laut Review; wiederkehrende Deep-Usage, hohe Varianz |
| Tetairoa McMillan | Bank | 13,70 | 6/77 auf 6 Targets laut Review; weiterhin wichtiger Starterkandidat |
| Harold Fannin Jr. | Bank | 10,90 | 6/52 auf 7 Targets laut Review; TE-Coverage und QB-Wechsel relevant |
| Jaylen Waddle | Bank | 10,30 | Rolle weiter prüfen, früher Lock |
| Pat Bryant | Bank | 8,20 | Entwicklungsasset, kein klarer Grenzfall-Start |
| Germie Bernard | Bank | 6,80 | Entwicklungs-/Retention-Prüfung |
| Dylan Sampson | Bank | 6,10 | Receiving-Floor, ineffiziente Offense/Committee begrenzen Ceiling |
| Ladd McConkey | Bank | 5,80 | QB-/Offense-Risiko bestätigt, Dynasty-Wert getrennt |
| Brian Thomas Jr. | Bank | 1,70 | 1/7 auf 2 Targets laut Review; Rollen-/Retention-Risiko |
| Jack Bech | Bank | 1,30 | geringe eigenständige Opportunity, Bowers-/QB-Kontext |
| Kenneth Walker III | Bank | 0 | nicht verfügbar |
| Jeremiyah Love | Bank | 0 | nicht verfügbar; Rückkehr unbestätigt |
| Puka Nacua | Bank | 0 | IR-Verletzung, damals aktiver Fantasy-Kader; Rückkehr nicht unterstellen |
| Jaxson Dart | Reserve | 0 | keine aktuelle Weekly Utility; Dynasty separat |
| Jonathon Brooks | Reserve | 0 | Reha-/Stash-Pfad |
| Davante Adams | Reserve | 0 | Availability beobachten |
| Alec Pierce | Reserve | 0 | Availability / Bye W13 |
| De'Zhaun Stribling | Reserve | 0 | Entwicklungs-/Reserve-Pfad |
| Antonio Williams | Taxi | 7,20 | Stash gesichert; keine frei verfügbare aktive Alternative |
| Chris Bell | Taxi | 5,40 | Stash gesichert |

Rosterbereiche aus Ex-ante/Overview, Punkte aus Wochenmatchup; nicht als minutengenauer historischer Eligibility-Snapshot ausgeben. Kein vollständiger harmonisierter Usage-Nachweis für alle 37 Spieler verfügbar; fehlende Werte bleiben offen. Dynasty-Labels sind qualitative Review-Einschätzungen, keine neue kanonische Klassifikation.

## 5. Best Ball, Outcome Regret und tatsächliche Entscheidungsfenster

Publiziertes theoretisches Wochenmaximum: **196,32**, Gap **66,96**, Effizienz **65,8924 %**. Best Ball des Produkts kann grundsätzlich auch Reserve/Taxi umfassen; in diesem Fall benötigt die folgende Rekonstruktion keine solchen Spieler. Slot-Rearrangements vorausgesetzt.

| Ex-post Austausch | Delta | Entscheidungsfenster |
|---|---:|---|
| Mahomes → Shough | +7,06 | vor Mahomes-Lock Freitag |
| Barkley → Monangai | +15,20 | vor früherem Thanksgiving-Lock |
| Loveland → Warren | +12,80 | vor Thanksgiving-Lock |
| Hall → Harrison | +14,00 | Sonntag vor früherem Lock |
| Brown → Mitchell | +11,50 | Sonntag vor früherem Lock |
| Skattebo → McMillan | +6,40 | Sonntag vor früherem Lock |
| Summe | +66,96 | kein einzelner Late-Swap-Plan |

35,06 Punkte des theoretischen Gaps waren am Sonntag durch die frühen Locks nicht mehr erreichbar; 31,90 lagen im noch disponiblen Bereich. Ex-post-Sunday-Maximum bei unveränderten frühen Startern: 161,26 (+11,58 gegenüber Dennis). Das ist ein Outcome-Gegenfaktum, keine Aussage, dass diese Kombination ex ante offensichtlich war.

| Zeit (MEZ, soweit belegt) | Verfügbare Alternativen / damalige Evidenz | Prozessurteil |
|---|---|---|
| 26.11. morgens, vor Thanksgiving-Locks | Swift, Loveland, Barkley, Pickens gewählt; Monangai, Warren, Fannin, Waddle, Bryant, Bernard als damalige Alternativen; Meyers noch FA | Swift/Pickens vertretbar; Loveland als hoch gerankter TE trotz späterer In-Game-Verletzung vertretbar; Barkley trotz externer Skepsis und V4-C 9,22 kritischer Grenzfall, Receiving-Rolle und wiederkehrendes Verletzungsrisiko hätten explizit stärker gewichtet werden können |
| 27.11. 02:20 Mahomes-Lock | Mahomes vs späterer Shough, starke externe QB-Ranks; tatsächliche Regenleistung noch unbekannt | Start vertretbar; prüfen, welche belastbare Wetterprognose damals vorhanden war, nicht nachträglich erfinden |
| 29.11. vor 12:00 Waiver | Washington OUT, Meyers/Cameron/Shipley als Kandidaten; nur Meyers-Claim blieb gesetzt | Win-now gegen McGowan als Dynasty-Stash vertretbar; keine rückwirkende Alternative für frühe Locks |
| 29.11. 12:23 bestätigt, vor 19:00 | Meyers für McGowan, danach knapper Wechsel für McMillan; Brown/Hall/Skattebo sowie Fannin/Mitchell/Harrison/Warren im Pool | zu starker Fokus auf letzten FLEX statt erneute kritische Gesamtabwägung aller offenen FLEX-Slots |
| 29.11. 19:00 und spätere individuelle Locks | Daniels/Shough, McBride/Fannin als bedingte Ersatzpfade; frühere Backup-Locks beachten | Daniels ex ante guter Matchup-Call; keine nachgewiesene AutoSub-Zuordnung; spätere Verletzung nicht durch AutoSub absicherbar |

Sonntag bereits erzielt: 48,26 (5 Starter), Dennis 35,60 (4). Modell-Endscore vor/nach Meyers-Wechsel 167,65 → 162,46, Gegner 147,20; Modell-WinProbability 73 → 68 %. Die subjektive 55:45-Neigung für Meyers ist keine kalibrierte Wahrscheinlichkeit. Tatsächlich kostete Meyers statt McMillan 1,70 Punkte, allein kein anderer Matchup-Ausgang. Meyers mit acht Targets erfüllt die Opportunity-These; McMillan ebenfalls produktiv. Waiver-Entscheidung und Startentscheidung getrennt. Cameron/Shipley nicht erhalten und nicht als eigene damalige Starter behandeln. Keine bestätigte weitere Transaktion.

**Kernlernen:** Das Problem war nicht primär der Meyers-Reversal, sondern ein zu wenig hinterfragtes Rollenprofil mehrerer vermeintlich gesetzter RB/FLEX-Starter. Bei erneuter Entscheidung mit ausschließlich damaligem Wissen sind Swift, Loveland, Pickens, McBride, Fairbairn sowie Daniels gut vertretbar; Barkley und die gemeinsame FLEX-Boundary verdienen stärkere Prüfung, ohne rückwirkend alle schlechten Outcomes zu Fehlern zu erklären. 

## 6. Externe qualitative Auswertung und Stoned Lack #613

### Chase Brown — strukturelles Warnsignal (1:22:56–1:28:00)

Podcast-Analyse W1–11, 28 RB mit mindestens 100 Carries: YPC Rang 23, Rushing TD Rang 27, Success Rate 47 % (Rang 20), Yards before Contact 1,58 (Rang 24). Under center: RYOE/Attempt −0,91, Stuff Rate über 56 %, YPC 3,37. Zahlen nur laut Hosts; keine eigene Reproduktion. Film-/Scheme-Hypothese: schwaches Blocking, weniger Räume für Browns Shiftiness, Perines physischer Stil möglicherweise besser passend. Auch Perine löst das Teamproblem nicht nachweislich. Cincinnati ist weniger auf Browns Volumen angewiesen, günstige Run-Defense allein garantiert keine sichere Fantasy-Rolle. Week 12: 4,00 Punkte (12/27 rushing, 1/3 receiving laut früherem Review). Dynasty HOLD / Weekly nicht gesetzt; projected salary aus dem vorherigen Chat (~29,71 Mio.) vor ökonomischer Entscheidung neu verifizieren. Perine als Insurance prüfen. Schwierige Matchups könnten Receiving fördern, nicht als gesicherte Regel übernehmen.

### Breece Hall — Backfield-These revidieren (19:00–21:03; 1:28:48–1:33:19; 1:38:07–1:38:37)

Luck nimmt seine erwartete 70:30-Dominanz zurück. Frühe Red-Zone-Arbeit für Hall; ab Halbzeit mehr Allen, möglicherweise durch 20:6-Führung, Schonung, Hot Hand oder Drive-Rotation. Keine bestätigte Verletzungserklärung. Hall ohne Reception; frühere Review-Werte 11/23 rushing, Allen 13/54 plus Receiving, Snap-Anteile ca. 35/61 %. Die Ursachen der Verteilung sind offen. Hall braucht Receiving, um schwache Rushing-Effizienz auszugleichen. Hosts verteidigen dennoch ex-ante Hall vor Stevenson; analog ist unser Start nicht allein wegen 2,30 falsch. Ab jetzt dominante Rolle nicht unterstellen; Bye W13, danach tatsächliche Usage beobachten.

### Barkley, Swift, Monangai, Skattebo, Nabers (41:25–41:42; 47:14–50:44; 2:01:52–2:04:29)

- Barkley: 0,70, erneuter Stinger laut früherem Review; Rolle/Receiving schon ex ante fraglich (Stoned Lack RB24 vs andere RB13, V4-C 9,22). Wiederkehrende Verletzung und In-Game-Early-Exit-Risiko getrennt von Inactive-Wahrscheinlichkeit. Shipley als mögliche Versicherung, Status/Ownership erst verifizieren.
- Swift: 29,20, laut Review 9/65/TD rushing, 7/97 receiving. Stoned Lack warnt trotz Produktion vor geringerer Opportunity. Monangai 15,90 (8/15/2 TD laut Review) ist relevante Konkurrenz, aber Touchdown-Varianz nicht als neue sichere Lead-Rolle behandeln.
- Giants: zwei Special-Teams-TD und nur 22 McCarthy-Passversuche laut Hosts; geringes Gesamtvolumen relativiert Nabers (11,70). Ungewöhnliches Playcalling gegen IND trotz günstiger Run-Defense, Skattebos Verletzung im vierten Viertel. Tracy mögliche Rückkehr, Receiving-Usage und Backfield-Konkurrenz prüfen. Wadenverletzung aus früherem Review, Schwere/Rückkehr offen. Kein pauschales Abwerten von Nabers.

### QB und TE (50:52–54:03; 1:08:19–1:09:41; 1:14:12–1:15:40; 1:34:12–1:35:14; 1:48:33–1:48:57; 1:58:03–1:58:12)

- Daniels: schlechte Washington-Offense gegen Arizona, aber beide Hosts halten das Matchup weiterhin für richtig zu targeten. 8,10 ist kein ausreichender Beleg für falschen Start. Shough 14,22 als realistische Alternative künftig stärker prüfen.
- Mahomes: Regen-/Weather-Game gegen BUF als Streichergebnis der Hosts. Keine fundamentale Abwertung allein anhand 7,16; vor jedem Lock belastbare Wetter-/Venue-Information.
- McBride: 18,70, bleibt zentraler Starter unabhängig vom QB. Loveland −0,50 aufgrund früher Verletzung; Podcast spricht von mehreren Wochen Ausfall, genaue Diagnose/Return nicht unabhängig bestätigt. Frühere Einschätzung 4–6 Wochen nur Szenario.
- Fannin: Watson-Ausfall, Shedeur Sanders könnte kurze/mittlere Targets begünstigen (auch KC Concepcion). Hypothese, kein garantiertes Usage-Plus. Warren könnte mit Richardson profitieren; W13 Bye. Bei Nacua (MCL), Love und weiteren Verletzten offizielle Rückkehrmeldungen neu prüfen; Podcast nennt mögliches Donnerstagstraining für Love (1:37:08), keine Aktivierung bestätigt.
- Fairbairn: 17,00, starker Outcome; kein alleiniger Anlass für Kicker-Wechsel.

### Receiver: Jacksonville und FLEX-Rollen (12:03–13:10; 1:28:05–1:28:48; 1:39:09–1:45:46; 1:52:39–1:53:03; 2:04:48–2:05:21)

- Meyers: 12,00, 6/60 auf 8 Targets laut Review; Hosts sehen ihn als klaren Start. Gute Role-These, kein Grund, den Add allein wegen McMillan-Bankpunkten zu bereuen.
- Josh Cameron: 5/58 auf 6 Targets, 10,8 Podcast-PPR, laut Luck 17 Expected Fantasy Points / WR20 und Red-Zone-Target; am ehesten Washingtons Rolle. Stärkster Podcast-Waiver-Pickup. Eigenständige Upside und Meyers-Floor sind nicht zwingend Gegensätze. Washington-Rückkehr könnte den Pfad wieder verengen; keine automatische dauerhafte Beförderung.
- Brian Thomas Jr.: nur 2 Targets trotz Washington-Verletzung, 1,70 Ist. Stony sieht Perspektive erst bei NFL-Teamwechsel; harte Meinung, keine bestätigte Zukunftstatsache. Frühere Markt-/Salary-Notiz (~13,03 Mio. projected) vor Entscheidung neu belegen. Aktive Retention-/Trade-Prüfung statt blinder Namensschutz; Cameron-Vergleich mit Dynasty-Markt und Kosten, nicht sofort droppen.
- Mitchell: 15,50, wiederkehrende tiefe Targets von Geno Smith, von Hosts als stark volatile FLEX-Option gesehen. Eigenständige Weekly-Upside, Floor nicht überschätzen; Week-13-Bye.
- Harrison: 16,30, im ursprünglichen Review ca. 67 % Snaps/58 % Routes, aber nur vier Targets und Konkurrenz mit Tank Dell/Nico Collins laut Podcast. Vorsichtige Aufwertung statt Rückkehr in sichere Starterrotation.
- McMillan: 13,70, trotz vorherigem Trainingsthema brauchbare Rolle. Waddle, McConkey, Bech, Bryant, Bernard weiter auf tatsächlich belegte Opportunity und Retention bewerten. McConkey/Bech: schlechte Offense bzw. QB-Kontext, keine dauerhafte Dynasty-Abwertung nur durch Week 12. Antonio Williams ist laut Podcast Waiver-Kandidat, bei uns bereits Taxi; kein Add nötig.

## 7. Roster und Week-13-Follow-up

30/30 aktiv, 5/5 Reserve, 2/2 Taxi (locked). Overview-Klassifikation 14.11., review_required; 0 bestätigte allgemeine Churn-Slots bei Ziel 2; Mitchell, Bech, Bryant bislang unklassifiziert. Meyers, Bernard und Thomas als potenzielle Boundary-Fälle aus Review, keine festgelegten Cuts. Kein kurzfristiger Add ohne realen Drop-/Retention-/Salary-/Trade-/Coverage-Vergleich. Week 13 Byes BAL/IND/LV/NYJ: u.a. Hall, Mitchell, Warren, Bech, Pierce. Loveland verletzt; McBride/Fannin als verfügbare TE-Basis prüfen, zusätzliche TE-Coverage nach Status. RB-Health besonders kritisch. Waiver laut bisheriger Ligaansicht Mittwoch 02.12. 12:00 MEZ; vor Aktion revalidieren.

Vorläufige Recherchepriorität aus #613 (kein verifizierter Liga-FA-Pool oder Claim-Ranking):

| Rang | Kandidat | Prüfgrund |
|---:|---|---|
| 1 | Josh Cameron | Opportunity, Upside, Washington-Ausfall |
| 2 | Will Shipley | Barkley-Insurance / ARI |
| 3 | Samaje Perine | Brown-Insurance und Rollenverschiebung |
| 4 | Tyrone Tracy Jr. | Rückkehr / Skattebo |
| 5 | Devin Singletary | Giants RB-Coverage |
| 6 | Anthony Richardson | Rushing-Upside für Playoffs, W13 Bye |
| 7 | Greg Dulcich | TE-Coverage |
| 8 | Jaylen Wright | Injury-Contingency |
| 9 | Justice Hill | Receiving/FLEX, W13 Bye |
| 10 | Malachi Fields | Giants WR-Opportunity |

Die Hosts diskutieren außerdem Ameer Abdullah, Joe Milton, Cam Ward, Mendoza, Brandon Strange, Hunter Henry, Eli Raridon und Nate Boerkircher. Keine Besitz-/Startberechtigungsbehauptung. Kandidaten erst gegen echten FA-Pool, aktuelle Injuries, Salary/Dead Cap, Roster-Funktion und Drop-Kosten abgleichen. Keine pauschalen Redraft-Drop-Empfehlungen auf Dynasty übertragen.

## 8. Prozess- und Datenideen (Vorschläge, nicht beschlossen)

1. Vor jedem Lock gesamte noch offene Starter-/FLEX-Boundary neu prüfen, nicht nur letzten FLEX. Expliziter RB/WR/TE-Vergleich unter Pflichtslots und Kickoff-Constraints; klarer Reversal-Grund.
2. Rollenstabilität (letzte 4–6 Wochen) und wiederkehrendes Injury-/Workload-Risiko separat prüfen; aus einem In-Game-Exit keinen Ex-ante-Fehler ableiten. Friday DNP/Questionable als Signal für Backup-Recherche, nicht automatisches Sit.
3. Weather-/Venue-Check vor Lock mit nachweisbarem damaligem Forecast; RotoWire Box Score/Usage Breakdown als mögliche wiederkehrende externe Quelle evaluieren.
4. **Play-by-Play Usage Timeline** (Stoned Lack 43:27–45:52, 54:03–56:31, 1:04:02–1:04:28, 1:18:20–1:18:55, 1:28:48–1:33:19, 1:53:03–1:53:48, 1:59:02–1:59:29). Drive-Grenzen, Spielstand, Quarter, Down, Red Zone, Carries, Targets und Receptions separat; nullifizierte Plays als eigene Kategorie statt als gültige Produktion. Erkennen, ob Backfield 50:50 durch Drive-Rotation, situative Rolle oder Garbage Time entsteht. Hall/Allen und Brown/Perine als anschauliche Fälle. Bestehende gemeinsame PBP-Daten zuerst auf Feld-/Coverage-/Finality- und Identitätsqualität prüfen; keine parallele Source. Competitive Opportunity/Target Share, Red-Zone/High-Value Opportunity Share, Two-Minute Usage, Drive Participation und Führung/Rückstand als potenzielle Kennzahlen; Garbage-Time-Schwelle und Nenner müssen vor empirischem Test definiert werden. Keine Modellintegration ohne Reproduzierbarkeit/Validierung und Freigabe. Consumer-neutrale Forschung wäre getrennt unter root research zu routen. Diese Ideen sind noch keine beauftragten Implementierungs- oder Hypothesentest-Pakete.

**Schlussfolgerung:** Die Niederlage kombiniert schlechte Gesamtproduktion, frühe Locks/In-Game-Verletzungen und nicht ausgeschöpftes FLEX-Potenzial. Brown/Hall sind die zentralen strukturellen Warnfälle, nicht der knappe Meyers-McMillan-Wechsel. Podcast-Evidenz erhöht die Recherchepriorität von Cameron und Shipley, korrigiert die Hall-/Brown-Rollenannahme und relativiert Mahomes/Daniels sowie Harrison. Künftige Aufstellungen sollten diese Signale mit aktualisierter externer Evidenz und legalem Kaderkontext verbinden, nicht bloß V4-C oder die letzten Fantasy-Punkte extrapolieren.
