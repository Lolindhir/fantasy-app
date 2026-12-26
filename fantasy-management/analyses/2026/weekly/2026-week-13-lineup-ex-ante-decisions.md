# Mighty Giants – Week 13 (2026): Ex-ante-Lineup- und Waiver-Entscheidungen gegen Marcel

**Entscheidungsstand:** Sonntag, 06.12.2026, ca. 12:52 MEZ (Europe/Berlin), vor dem ersten Sunday-Lock um 19:00. Vorläufiger, ausdrücklich vom Nutzer zur Persistierung freigegebener Analyse-Checkpoint; kein versiegelter Decision Record und keine finale Pregame-Freigabe. Frühere Entscheidungen aus dem übermittelten Sunday-Chat und dem aktuellen Gespräch rekonstruiert; genaue Ausführungs-/Quellenabrufminuten nicht vollständig bekannt.
**Liga:** NFL Reise, 6 Teams, Full PPR, 2 QB / 2 RB / 2 WR / 2 TE / 4 RB-WR-TE-FLEX / 1 K, 13 Starter. Mighty Giants TeamID 1, 6–6, Platz 3, gegen Ruhr Valley Packers TeamID 2. Playoffs ab Week 14.
**Outcome-Firewall:** KC@LA bereits abgeschlossen; die Punkte sind nur Sunday-Matchup-State, keine rückwirkende Rechtfertigung der Thursday-Starts. Keine Ergebnisse aus noch ausstehenden Spielen. Keine Sleeper-Mutation durch den Assistenten.

## 1. Snapshot und Provenienz

| Quelle (main, beim Capture abgerufen) | Blob-SHA | Zweck |
|---|---|---|
| public/data/League.json | cc09553ec42807fed6784043eb12be8439da3e8d | aktuelle Starter, Roster, Liga-Settings |
| data-source/leagues/nfl-reise/seasons/2026/matchups/week-13.json | 540d8e07ec01c121273e5ddc1e56869b7cb2a95d | kanonische Sleeper-Starter und bisherige Punkte |
| public/data/Players.json | 16c65b5e61ef626c9f5b367a2aaacae77a65c57f | Injury, historische Usage und Liga-Istpunkte |
| public/data/PlayerWeekFantasy.json | a96b057ee011fe723916fcd2372ab8fd704c524a | aktuelle liga-spezifische Modellprojektionen, nicht ursprünglicher Thursday-Snapshot |
| public/data/MatchupProjections.json | a70a1d10534f77f9508e517aeb66f2b0d71e2978 | Modellstand nach McConkey-Swap |
| public/data/DecisionWindows.json | 489c0204ec17b99040e5e65bd6a186cec3f0a45a | individuelle Locks |
| data-source/nfl/player-availability/espn.json | 950bc8234be8115c9707c2710f61c1e43026de0a | ESPN-Status, u.a. Skattebo OUT |
| fantasy-management/generated/operations/source-freshness.json | c28e8f21d34b181734f270caa9d3a8a78eb8655f | Provider-Readiness |

League und kanonisches Matchup bestätigen dieselben 13 Starter nach dem Wechsel. Alle Uhrzeiten unten aus UTC der Decision Windows nach MEZ umgerechnet. Frühere Chatangaben 18:00 für Sunday Early sind falsch; korrekt 19:00. Keine vollständige unabhängige Neubeschaffung externer Quellrevisionen für diese Akte.

## 2. Bestätigtes Lineup (nach McConkey-Wechsel)

| Slot | Spieler (Sleeper-ID) | Gegner | Lock MEZ | Modellpunkte Capture | Status |
|---|---|---|---|---:|---|
| QB1 | Patrick Mahomes (4046) | @ LA | Fr. 04.12. 02:15 | 19,37 | gelockt, 15,2 Punkte |
| QB2 | Jayden Daniels (11566) | @ TEN | So. 19:00 | 18,37 | START |
| RB1 | Kenneth Walker III (8151) | @ LA | Fr. 02:15 | 23,64 | gelockt, 19,0 Punkte |
| RB2 | D'Andre Swift (6790) | vs JAX | So. 19:00 | 17,42 | START |
| WR1 | Jakobi Meyers (5947) | @ CHI | So. 19:00 | 9,64 | START, finaler Availability-Check |
| WR2 | Tetairoa McMillan (12526) | @ MIN | So. 22:25 | 14,56 | START |
| TE1 | Trey McBride (8130) | vs PHI | So. 22:05 | 17,07 | START |
| TE2 | Harold Fannin Jr. (12506) | vs CIN | So. 19:00 | 12,01 | START, finaler Availability-Check |
| FLEX1 | Malik Nabers (11632) | vs SF | So. 19:00 | 15,42 | START unter Workload-Vorbehalt |
| FLEX2 | Chase Brown (9224) | @ CLE | So. 19:00 | 13,42 | START, Rolle beobachten |
| FLEX3 | Ladd McConkey (11635) | @ TB | So. 19:00 | 10,15 | START, für Barkley |
| FLEX4 | George Pickens (8137) | @ SEA | Di. 08.12. 02:15 | 15,80 | START |
| K | Ka'imi Fairbairn (3451) | @ PIT | Mo. 07.12. 02:20 | 11,15 | START, Wetter beobachten |

Modellwerte sind Teilnahme-bedingt; weder externe Prognosen noch ursprüngliche Vor-Lock-Snapshots der bereits gelockten Spieler. Aktuelle Aufstellung ist bestätigt, nicht alle künftigen Starter endgültig entschieden.

## 3. Decision-Opportunity-Timeline und Reversal

| Epoche | Evidenz / Kontext | Empfehlung / bestätigte Ausführung |
|---|---|---|
| Do. 03.12. / Fr. 04.12. | frühere Week-13-Analyse nur indirekt referenziert; genaue damalige Quellzeilen und Entscheidungsepoche nicht vorliegend | Mahomes und Walker tatsächlich gestartet; damalige Begründung nicht aus späteren 15,2/19,0 Punkten rekonstruieren |
| So. ca. 11:00, vor 12:00-Waiver | Fannin laut Chat Concussion Protocol bestanden; Barkley ohne Injury Designation; Nabers Q/DNP; Herbert laut Chat freigegeben; Meyers ohne Repo-Designation; 37 kontrollierte Spieler | Hold statt erzwungenem Waiver; Nabers, Brown und Barkley vorerst starten; McConkey erste Alternative. Ursprünglicher Lineup-Vorschlag: Nabers WR, McMillan FLEX, Pickens FLEX. |
| So. zwischen ca. 11:30 und 12:52, nach Waiver | Nutzer meldet angepasste Aufstellung; Repo bestätigt McMillan WR, Nabers FLEX, Pickens FLEX. Noch Barkley FLEX. | Slot-Tausch dokumentiert, kein personeller Wechsel bis dahin. |
| So. vor 12:52, vertiefte Sunday-Analyse | Barkleys anhaltende Beschwerden und fehlende Receiving-Opportunity laut Chat-Recherche; Herbert-Rückkehr stärkt McConkey; gemeinsamer FLEX-Pool neu geprüft; Wetter in Tampa günstiger laut Chat | **Reversal: McConkey statt Barkley.** Brown bleibt, Nabers unter Fitnessvorbehalt, Meyers bleibt. Nutzer bestätigt Umsetzung; beide Repo-Datenprodukte bestätigen sie. Qualitative Konfidenz mittel, kein kalibrierter Wahrscheinlichkeitswert. |
| So. 12:52 Capture | 34,2:19,4; alle 11 Sunday-/Monday-Starter je Team noch offen | keine weiteren Wechsel bestätigt; kein neuer Add/Drop in dieser Akte belegt |
| So. 17:30–19:00 (offen) | Inactives, Workload, Wetter und Breaking News noch ausstehend | vollständiger Recheck des betroffenen Boundary-Pools; neue Epoche separat ergänzen |
| So. 21:05/21:25 UTC (22:05/22:25 MEZ) und spätere Locks | abhängig von tatsächlich noch frei beweglichen Spielern | keine garantierte Late-Swap-Option nach 19:00 behaupten; insbesondere McConkey früh gelockt |

Der Reversal ist nicht allein durch einen kleinen Modellvorsprung begründet: McConkey (10,15) vs. Barkley (8,36), Differenz +1,79. Hauptthese ist das geringere Workload-/In-Game-Exit-Risiko bei gleichzeitig stabilerem PPR-Receiving-Volumen nach QB-Rückkehr. Gegenhypothese: Barkley erhält trotz Beschwerden normale Touches/TD-Opportunity, während McConkeys Offense trotz Herbert unzuverlässig bleibt.

## 4. Gemeinsamer Starter-Boundary-Pool – vergleichbare Usage

Letzte drei Einsätze bis Week 12 (nicht notwendigerweise aufeinanderfolgende Wochen); Werte aus Players.json, Snaps in Prozent; Carries/Targets über die drei Spiele in Reihenfolge **neu nach alt**. Snap-Anteile und Volumen sind keine Route Participation oder High-Value-Usage. Modell Capture aus PlayerWeekFantasy.

| Spieler | Wochen neu→alt | PPR Ø | Snap % | Carries | Targets | Modell | Urteil |
|---|---|---:|---|---|---|---:|---|
| Pickens | 12/11/10 | 26,33 | 77/75/89 | 0/1/0 | 9/10/18 | 15,80 | START, hohe Ceiling |
| Swift | 12/11/9 | 14,73 | 49/46/72 | 9/13/12 | 8/2/1 | 17,42 | START, Receiving vor Monangai |
| McMillan | 12/11/10 | 13,10 | 87/83/80 | 0/0/0 | 6/9/7 | 14,56 | START, stabile Rolle |
| Nabers | 12/11/10 | 12,53 | 77/76/80 | 0/0/0 | 6/12/7 | 15,42 | START wenn belastbar; Q/Heel |
| Brown | 12/11/10 | 13,63 | 59/59/73 | 12/6/10 | 2/8/9 | 13,42 | START knapp; Perine-Risiko |
| McConkey | 12/11/8 | 13,03 | 77/78/90 | 0/0/0 | 6/8/6 | 10,15 | START statt Barkley |
| Meyers | 12/11/10 | 10,30 | 88/83/81 | 0/0/1 | 8/10/6 | 9,64 | START, stabile Targets |
| Barkley | 12/11/9 | 7,47 | 17/64/59 | 5/17/13 | 0/0/1 | 8,36 | BENCH, begrenzter Receiving-Floor/Workload |
| Waddle | 12/11/9 | 7,53 | 66/53/19 | 0/0/0 | 8/6/1 | 8,82 | erste freie WR-Alternative; Wetter |
| Monangai | 12/11/4 | 15,23 | 36/38/54 | 8/8/30 | 2/1/1 | 11,85 | BENCH; Week 12 zwei TD, JAX-Run-Defense, Swift-Exposure |
| Pat Bryant | 12/11/9 | 10,00 | 59/55/68 | 0/0/0 | 7/4/5 | 8,37 | BENCH |
| Sampson | 12/10/9 | 7,20 | 58/51/64 | 3/4/8 | 5/6/6 | 9,59 | BENCH; Receiving aber geringer Rushing-Anteil |
| Harrison Jr. | 12/9/7 | 9,30 | 68/46/21 | 0/0/0 | 4/3/4 | 6,95 | BENCH, Q/Hamstring |
| Brian Thomas Jr. | 12/11/10 | 5,47 | 69/51/48 | 0/0/0 | 2/3/4 | 5,74 | BENCH |
| Germie Bernard | 12/11/10 | 5,93 | 77/94/95 | 0/0/1 | 2/10/3 | 8,93 | BENCH, volatile Targets |
| Jonathon Brooks | 2/1 (n=2) | 4,65 | 30/19 | 5/4 | 1/2 | 4,37 | BENCH, Rückkehr-Rolle unklar |
| Skattebo | 12/11/10 | 13,43 | 54/84/89 | 13/14/18 | 1/7/4 | 13,52 | OUT, nicht startbar |

FLEX-Portfolio: Pickens als klarer Ceiling-Anker; Nabers mit hohem Ceiling, aber erhöhtem Availability-/Exit-Risiko; Brown mit mittelstabilem Volumen und Konkurrenz; McConkey als PPR-Option mit QB-Rückkehr und geringerer berichteter Wetterexposition. Der Wechsel vermeidet, Nabers und Barkley gleichzeitig mit zwei materiellen gesundheitlichen Risiken aufzustellen. Waddle/Monangai bleiben Alternativen, nicht bloß anhand des Drei-Spiele-Ø auswählen. Meyers und McMillan als feste WR sind Teil desselben legalen Skill-Pools. Kein vollständig quantifizierter Floor/Median/Ceiling-Vergleich, keine harmonisierten Routes, Red-Zone-/Goal-Line-Touches oder Team-Target-Shares. Konfidenz entsprechend begrenzt.

Pflichtpositionen: Daniels ohne spielberechtigten eigenen QB-Ersatz (Dart IR, Shough OUT). McBride und Fannin die beiden verfügbaren TE (Warren Bye, Loveland OUT). Fairbairn halten. Fannin in letzten drei Einsätzen 10,9/16,1/12,2, Snaps 85/87/84%, Targets 7/9/2 (W12/10/9). McBride 18,7/14,8/8,7 und 9/14/5 Targets (W12/11/10).

## 5. Externe Pregame-Evidenz und Grenzen

Die Sunday-Chats enthielten nach eigener Darstellung die nachfolgenden Rechercheergebnisse. Sie wurden **für diese Persistierung nicht erneut direkt gegen die Originalseiten verifiziert**; die ursprünglichen URLs/Revisionen und exakten Abrufminuten sind teilweise nicht verfügbar. Chat-notierte punktuelle Zeilen werden als Gesprächsevidenz erhalten, nicht als unabhängig gesicherte Original-Snapshots. Evidenzstatus grundsätzlich `pre_lock_referenced_unarchived` für Sunday-Spieler; keine Verwendung als Thursday-Evidenz. Wo die Angabe nicht belastbar auflösbar ist, ist die Originalquelle `unavailable`. Keine erfundenen Links oder neuen Ränge.

| Quelle / Produkt | Zeitpunkt laut Gespräch | Festgehaltene Aussage | Bedeutung / Einschränkung |
|---|---|---|---|
| FantasyPros Week 13 Player Grades | 05.12. laut Chat | Daniels QB3 A; Nabers WR7 A; McMillan WR19 B+; Meyers WR22 B+; Waddle WR27 B; McConkey WR28 B; Brown RB22 B−; Barkley B−, Rang nicht angegeben | Rang innerhalb Position, keine direkt vergleichbare FLEX-Punkteskala; Revision nicht erneut bestätigt |
| Giants offizieller Injury Report | Fr. 04.12. laut Chat | Nabers Q/Heel, drei DNP; Skattebo OUT | Nabers nicht automatisch normal belastbar |
| Dan Duggan / The Athletic | Sa. laut Chat | kein zusätzlicher WR aus Practice Squad aktiviert, positives Nabers-Signal | indirektes Indiz, kein Clearance-/Workload-Beleg |
| DraftSharks | Sunday-Chat | Nabers WR9 | unterstützt Ceiling, nicht Fitness |
| Brooks Kubena / The Athletic | Sunday-Chat | Barkley berichtet fortbestehende Beschwerden, diese Saison nicht vollständig fit | entscheidender neuer Workload-Kontext; Originalwortlaut nicht archiviert |
| Derek Brown / FantasyPros | Sunday-Chat | Barkley nicht als klassischer Workhorse; Arizona-Run-Defense verbessert | gleiche Plattform wie Grades, keine unabhängige zusätzliche Stimme |
| Patrick Daugherty / NBC Sports | Sunday-Chat | Barkley RB21; McConkey WR36 | dokumentiert Analystendivergenz, nicht einhelliger McConkey-Call |
| NFL Network | Sa. 05.12. laut Chat | Herbert Concussion Protocol bestanden, erwarteter Start | stärkt McConkeys QB-Kontext |
| FFToday | Sunday-Chat | McConkey Grenzfall, Chargers-Offense inkonsistent | Gegenhypothese zum Swap |
| NBC Sports Start/Sit | Fr. 04.12. laut Chat | Brown-Rollenrisiko durch Perine; CLE als mögliche Gelegenheit; Waddle skeptisch | kein unkritischer Brown-Start |
| Jaguars Injury Report / Teamkontext | Fr./Sa. laut Chat | Meyers voll trainiert, Washington und Strange OUT | zusätzliche Target-Opportunity; final bestätigen |
| Fantasy Six Pack | Sunday-Chat | Meyers WR18 | ergänzt FP, genaue Quellenabhängigkeit nicht bestimmt |
| NFL Fantasy | Sunday-Chat | Monangai Sit, schwieriges JAX-Rushing-Matchup | Swift Receiving bevorzugt |
| Browns Teamnews | Sa. laut Chat | Fannin Concussion Protocol bestanden | stabilisiert TE-Coverage |
| Yahoo / Sports Illustrated | Do./Sunday-Chat | Fairbairn K1 bzw. Spitzengruppe | Kicker halten; Syndizierung/Ranking-Unabhängigkeit nicht verifiziert |

Offizielle Sleeper-AutoSub-Hilfe: https://support.sleeper.com/en/articles/9731991-how-does-player-autosubs-work (im Chat referenziert, Originalrevision nicht separat gesichert). Keine Aussage, dass jede frühere Chat-Quellenangabe tatsächlich unabhängig verifiziert wurde. Externe CBS-Webartikel sind von stale CBS-Rest-of-Season-Repo-Daten zu unterscheiden. Ebenso FFC-Weekly-Webrankings vs. FFC-ADP und FantasyCalc-Dynasty-Marktwerte.

### Wetter-/Venue-Kontext (aus Sunday-Chat, Originalforecast nicht archiviert)

| Spiel / Lock MEZ | Betroffene Kandidaten | Berichtete Exposure / Unsicherheit |
|---|---|---|
| WAS @ TEN 19:00 | Daniels | Gewitter, Böen ca. 47 km/h; Wetter-/Delay-Recheck |
| CIN @ CLE 19:00 | Brown, Fannin, Sampson | Regen, Böen ca. 39 km/h |
| JAX @ CHI 19:00 | Meyers, Swift, Monangai, BTJ | Regen, Böen ca. 32 km/h |
| SF @ NYG 19:00 | Nabers | geringes Wetterrisiko laut Chat |
| LAC @ TB 19:00 | McConkey | geringe Niederschlags-/Windexposition laut Chat |
| MIA @ DEN 22:05 | Waddle, Bryant | möglicher Schnee |
| PHI @ ARI 22:05 | Barkley, McBride | bewegliches Dach, Status unbestätigt |
| CAR @ MIN 22:25 | McMillan, Brooks | Indoor |
| HOU @ PIT Mo. 02:20 | Fairbairn, Harrison, Bernard | Regen, Böen ca. 50 km/h; besonderes Kicking-Risiko |
| DAL @ SEA Di. 02:15 | Pickens | kein gesicherter stündlicher Forecast in dieser Akte |

Keine exakten Forecast-Ausgabezeiten, offiziellen lokalen Forecast-URLs oder stündlichen Fenster gesichert; alle Angaben sind unbestätigte Pregame-Gesprächsevidenz, keine beobachteten Spielbedingungen. Kein fixer Wetter-Punkteabschlag. Vollständiger Venue-/Weather-Check vor Locks noch offen.

## 6. Matchup, Roster und Risikobudget

| Zustand | Mighty Giants | Ruhr Valley Packers |
|---|---:|---:|
| bisherige Punkte (je 2 abgeschlossene Starter) | 34,2 | 19,4 |
| Modell vor McConkey-Swap, im Chat beobachtet | 187,42 | 182,39 |
| Modell nach Swap, Capture | 189,21 | 182,39 |
| modellierte Siegchance vor / nach Swap | 56% / 57% | 44% / 43% |

Nicht kalibrierte Modellwerte, keine sichere Favoritenaussage. Marcel hat Allen und Mayfield; Charbonnet und Corum (13,0); JSN und Jameson Williams; Kelce (6,4) und Likely; Collins, Metcalf, Watson (Q/Concussion) und Odunze; Reichard. Hohe Upside durch Allen/JSN/Collins; JSN und Charbonnet als späte SEA-Spieler. Gegnerische Bench-/Reparaturmöglichkeiten nicht vollständig auditiert. Führung von 14,8 Punkten rechtfertigt keine pauschale Floor-Strategie. Gemeinsame Matchup-Exposure beachten: Swift/Meyers vs. Odunze im selben Spiel; Pickens vs. JSN/Charbonnet Monday; Nabers/Likely gleicher Angriff, Fairbairn/Collins/Metcalf in HOU@PIT. Keine künstliche Korrelationskorrektur.

37 kontrollierte Spieler: 30 aktiv, 5 Reserve, 2 Taxi. Aktive Bank nach Swap: Barkley, Waddle, Monangai, Bryant, Sampson, Harrison Jr. (Q), Thomas Jr., Bernard, Brooks, Hall (Bye), Mitchell (Bye), Bech (Bye), Warren (Bye), Skattebo (OUT), Loveland (OUT), Shough (OUT), Nacua (IR, bereits gelockt). Reserve: Dart, Jeremiyah Love, Alec Pierce, De'Zhaun Stribling, Davante Adams (alle IR); Taxi Chris Bell und Antonio Williams (OUT). Keine unbestätigte Aktivierung/Taxi-Promotion als legalen Sofortwechsel annehmen.

## 7. Waiver und Playoff-Absicherung

Sunday 12:00 MEZ Waiver, Priority 4 vor Lauf laut Chat. Aktueller League-Snapshot nennt nächsten Lauf Mittwoch 09.12. 12:00 MEZ. Vorläufige Empfehlung HOLD wegen 30/30 aktiv, 5/5 Reserve, 2/2 Taxi und fehlendem überzeugendem Cut. Kein neuer Add/Drop in dieser Akte unabhängig anhand Transaction-Historie verifiziert.

| Target (laut früherem Chat frei) | Salary laut Chat | These / Gegenargument |
|---|---:|---|
| Sam Darnold | 23,3 Mio. $ | bevorzugter kurzfristiger QB3; teuer, nur Coverage hinter Mahomes/Daniels |
| Josh Cameron | 0 $ | Dynasty-Upside, zunehmende Rolle; zusätzliche JAX-Exposure |
| AJ Barner | 4,5 Mio. $ | TE-Coverage; zuletzt 100% Snaps/6 Targets laut Chat |
| J.J. McCarthy | 7,0 Mio. $ | günstigere QB-Absicherung; unsichere langfristige Starterrolle |
| Gunnar Helm | 1,8 Mio. $ | günstiger TE-Streamer; akute Notwendigkeit nach Fannin-Freigabe entfallen |

Cameron: laut vorigem Chat Week 10/11/12 Snap Share 33/39/68%, Targets 3/7/6, Punkte 15,7/7,4/10,8; FantasyCalc 439→1145 in 30 Tagen (+706, ca. +161%). 8-Team-Superflex-Dynasty-Proxy, nicht exakt unsere Liga; Snapshot nicht in dieser Akte erneut ausgelesen. Bech als Vergleichskandidat, zuletzt ebenfalls Marktwertsteigerung; Brooks nach Rückkehr halten, Bryant/Sampson/Mitchell halten, Shough nicht für kurzfristigen Ersatz opfern, BTJ nicht als marginalen Waiver-Drop behandeln. Roster-Security-Klassifikation nicht vollständig zugänglich; keine Änderung dieser Klassifikation. Keine Salary-/Dead-Cap-Rechnung oder endgültige Cut-Freigabe.

Week 14: McBride/Pickens Bye, Hall/Warren zurück; Loveland unsicher, Shough OUT und Dart IR laut aktuellem Kontext. QB3 priorisieren, danach TE-Coverage, danach Cameron als Entwicklungsoption. RB kein unmittelbarer Add-Bedarf. Fairbairn halten; Cam Little (Saison 11,36, letzte 3 laut Chat 15,7) und Jake Bates (9,18/7,3) als geprüfte Alternativen, keine bestätigte Kicker-Transaktion. Zahlen und FA-Ownership dieser früheren Waiver-/Kicker-Recherche sind Gesprächsevidenz, nicht neu verifiziert.

## 8. AutoSubs und Late-Swap

Liga-Settings: max_subs=3, sub_start_time_eligibility=0, sub_lock_if_starter_active=0, bench_lock=1. Nach im Chat referenzierter Sleeper-Semantik nur inaktiver Starter, nicht aktive Workload-Einschränkung/In-Game-Exit; beide Partner einer Paarung locken grundsätzlich zum früheren Kickoff. Tatsächliche Nutzer-AutoSubs nicht in den abgerufenen Daten belegt.

| vorgeschlagene Paarung nach Swap | Lock MEZ | Status |
|---|---|---|
| Nabers (FLEX) → Waddle | 19:00 | unconfirmed |
| Brown (FLEX) → Barkley | 19:00 | unconfirmed, Barkley selbst Workload-Risiko |
| Meyers (WR) → Monangai (RB) | 19:00 | unconfirmed; **nicht direkt slot-kompatibel**; nur mit vorheriger legaler WR/FLEX-Umordnung und Prüfung, sonst geeigneter WR (z.B. BTJ) |

Der ursprünglich diskutierte Nabers→McConkey-Pfad ist überholt, da McConkey nun Starter ist. Keine garantierte Möglichkeit, einen nach 19:00 inaktiv gemeldeten Starter mit einem bereits gelockten Bankspieler zu ersetzen, außer einer rechtzeitig korrekt eingerichteten AutoSub-Paarung gemäß tatsächlicher Liga-/Sleeper-Semantik. Pickens auf FLEX hält Slot-Spielraum offen, erzeugt aber ohne legalen ungelockten Ersatz keine echte Late-Swap-Option.

## 9. Data Quality, Finality und technische Abgrenzung

- CBS Sports und Fantasy Football Calculator stale, jeweils letzter erfolgreicher Heartbeat 22.11.2026 05:22 MEZ. Source-Freshness am 06.12. 10:46 MEZ: 4 fresh, 2 stale; proceed_degraded, CBS blockiert uneingeschränkte No-Event-Conclusion. FantasyCalc, FantasyPros, FFToday, Sleeper Trending aktuell. Keine stale ROS-/ADP-Werte als aktuelle Week-13-Projektionen behandeln.
- Cam Skattebo: Players.json Injured=true, Designation=Out, Description=Calf, NFL-Roster-Status Active; ESPN 4696981 OUT seit 04.12. 21:21 UTC. Nutzer meldet fehlende Out-Anzeige in App. Hybrid-Optimizer führt ihn dennoch in OptimalRemainingPlayerIDs; Nacua nicht mehr enthalten. Conditional-on-participation ist keine realisierbare Lineup-Empfehlung. Keine manuelle Sonderkorrektur, technische Arbeit separat im Fantasy App Projekt.
- FM-Daily-Workflow-Monitoring healthy trotz stale Quellen; letzter erfolgreicher Push-Run 47634724199 ohne Provider-Jobs. Root Cause und tatsächliche Alert-Lücke noch nicht bestätigt, Logs der Scheduler-Läufe nicht zugänglich im vorherigen Chat.

| Evidence Gate | Stand |
|---|---|
| A NFL-Finality | Thursday KC@LA abgeschlossen, übrige Week-13-Spiele noch ausstehend; Decision Windows/Schedule-Kontext, keine vollständige unabhängige Finality-Audit |
| B Liga-Matchup | kanonisches week-13.json, 34,2:19,4, 2 Starter je Team abgeschlossen; partial, keine Week-Finality |
| C Derived PlayerWeekFantasy | Week 13, Scoring-Fingerprint sha256:1495de25c56dd51836665d2643ee066a954c3c8941efb6ce518b83e71f137300; Capture-Projections vorhanden, Actuals nicht vollständig gegen Liga reconciled |
| D Usage | historische Week-12-und-früher GameHistory, keine vollständige aktuelle Week-13-Snap/Route-Finality |

## 10. Offene Pregame-Epochen und Postmortem-Hypothesen

Vor 19:00: Nabers Inactives und tatsächliche Workload-Erwartung; Meyers und Fannin bestätigen; Brown/Perine-Role-News; Wetter-/Delay-Risiko und AutoSub-Paarungen samt Eligibility prüfen. Wird Nabers aktiv, aber deutlich limitiert erwartet, den gesamten legalen Boundary-Pool neu vergleichen und manuell statt nur via AutoSub entscheiden. Danach nur tatsächlich verbleibende legale Ersatzoptionen betrachten. Fairbairn vor dem späten Spiel erneut auf Wetter prüfen. Späte Checks und jede weitere Nutzerausführung in neuer datierter Epoche ergänzen, nicht alten Decision-State überschreiben.

Postmortem:
- McConkey vs Barkley: Punkte, Snap-/Route-/Target-/Touch-Volumen, QB-Kontext, eventuelle In-Game-Verletzung und actual workload. Test der Gegenhypothese normaler Barkley-Workload/TDs vs instabile Chargers-Offense. Nicht Outcome-Regret mit Decision-Regret gleichsetzen.
- Nabers: damals verfügbare Clearance-/Workload-Information vs tatsächliche Snaps und Targets; AutoSub-Trigger separat.
- Brown: tatsächlicher Split mit Perine, Targets, High-Value-Touches und Game Script. Waddle/Monangai/weitere Alternativen nur innerhalb damaliger legaler Epoche vergleichen.
- Meyers/BTJ/Cameron: tatsächliche Target-/Route-Verteilung und Opportunity durch Ausfälle; Cameron-Dynasty-These nicht allein anhand eines Spiels evaluieren.
- Swift/Monangai: Receiving vs Goal-Line/TD-Varianz; Fannin-Verfügbarkeit und TE-Coverage Week 14; Fairbairn Wetter-/Kicking-Kontext.
- Week-Finality und vollständige Usage-Reconciliation abwarten, dann Modellkalibrierung, externe Quellenqualität, Decision Quality und Outcome getrennt bewerten. Kein Full-Week-Best-Ball als damals realisierbare Aufstellung.

**Capture-Ende:** vorläufig, vor Sunday-Inactives; spätere Entscheidungen und Outcomes sind ausdrücklich nicht Bestandteil dieses Checkpoints.
