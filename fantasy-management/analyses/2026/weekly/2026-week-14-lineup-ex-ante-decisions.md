# Mighty Giants – Week 14 (2026): Finale Ex-ante-Lineup- und Waiver-Entscheidungen gegen Flo

**Entscheidungstag:** Sonntag, 13.12.2026 (Europe/Berlin, MEZ). Finaler Pregame-Check ca. 18:30 Uhr; danach zwei gezielte Boundary-Rechecks und Nutzerbestätigung. Exakte Minuten der letzten Wechsel und der Persistierung nicht gesichert. **Status:** vom Nutzer bestätigte und im Repository verifizierte Aufstellung; ausdrücklich zur Persistierung freigegeben. Keine nachträgliche Ergebnisoptimierung, kein formaler versiegelter Trade Decision Record.

**Outcome-Firewall:** Diese Akte rekonstruiert ausschließlich die im Gespräch vor dem Sunday-Lock verfügbaren Informationen und die bestätigte Ausführung. Das Thursday-Spiel des Gegners war bereits beendet und ist nur späterer Matchup-Kontext. Keine Sunday-/Monday-Ergebnisse, keine nachträglich aktualisierten Rankings als angebliche Pregame-Evidenz. Die Nutzergrenze für manuelle Eingriffe ist Sonntag 19:00 MEZ, unabhängig von individuellen späteren Locks.

## 1. Liga, Snapshot und Provenienz

NFL Reise, sechs Teams, Full PPR, 13 Starter: 2 QB, 2 RB, 2 WR, 2 TE, 4 RB/WR/TE-FLEX, 1 K. Mighty Giants TeamID 1, Regular Season 6–7, Platz 4; Halbfinale gegen TeamID 3 (Flo), zwei Wochen W14/W15. Flo 10–3, 2787,08 PF; Robert 2416,38 PF. 37 kontrollierte Spieler (30 aktive, 5 Reserve, 2 Taxi), kein bestätigter Add/Drop zwischen W13 und finalem W14-Capture.

| Quelle auf main bzw. historischem Capture | Blob-SHA | Zweck |
|---|---|---|
| public/data/League.json | 4a00bcfc53c79c010c6b8bf711cb3d41fa0d243b | finale 13 Starter, Roster, Settings |
| fantasy-management/generated/operations/managed-roster-signals.json | c622af3fad90c22965206fbb0e40745a05e5b10d | finaler Starterabgleich; Injury-Signale separat nach Aktualität bewerten |
| public/data/DecisionWindows.json | d18d8ac34f852b126de1757a98a4555352645cbe | 13/13, ready, 0 offene Slots, keine erkannten Issues; individuelle Locks |
| data-source/leagues/nfl-reise/seasons/2026/matchups/week-14.json | 9c43bf8caaa6a8b8fb2107eb2c286b8b3896e85c | bei Persistierung auffindbare kanonische Matchup-Partition; keine Sunday-Ergebniswerte für die Entscheidung entnommen |
| public/data/MatchupProjections.json (Sonntagmittag, vor den letzten Wechseln) | 91947702b46d8757830e2449d7da131313e5b70d | sekundärer Modell-/Thursday-Scoring-State, NICHT finale Aufstellungsprojektion |
| public/data/MatchupProjections.json (Donnerstag) | 1b052a883b060d4fb8110c2a7f46cc61c625f608 | ursprünglicher Modellstand |
| fantasy-management/generated/operations/source-freshness.json (Sonntag) | 7356f53fb498a61e007f30fdd8005aa14a43f8d6 | 13.12. 11:15:58 UTC, proceed_degraded |
| data-derived/player-week-fantasy/nfl-reise/2026/14.json (Donnerstag) | e391902e6287d9b5d0d6aa820a30505480c62849 | V4-C/PI1, conditional-on-participation |
| Week 13 Postmortem | [historische Akte](2026-week-13-roster-lineup-postmortem.md) | abgeschlossene W13-Punkte, Usage und vorherige Decision-Quality-Erkenntnisse |

Die drei finalen App-/Operations-Readmodels stimmen hinsichtlich aller Starter überein. Das Feld generated_at im Operations-Readmodel blieb auf 13.12. 04:55:42 UTC; deshalb ist die Übereinstimmung der Starter kein Beweis für gleichzeitige Aktualität aller Injury-Felder. Kanonische Matchup-Partition wurde bei Persistierung nur als vorhandene Quelle identifiziert, keine separate vollständige Starter-/Scoring-Reconciliation behauptet. Keine Sleeper-Mutation durch den Assistenten.

## 2. Bestätigte finale Aufstellung

Exakte Slot-Reihenfolge aus League.json. Modellspalte ist der frühere Donnerstag-Capture, nicht der Entscheidungsmaßstab und nicht eine neu berechnete finale Projektion.

| Slot | Spieler (Sleeper-ID) | Matchup | Individueller Lock MEZ | V4-C früherer Capture | Entscheidung |
|---|---|---|---|---:|---|
| QB1 | Patrick Mahomes (4046) | KC @ CIN | So. 19:00 | 19,11 | START |
| QB2 | Jayden Daniels (11566) | WAS vs HOU | So. 19:00 | 16,05 | START nach Injury-Update |
| RB1 | Kenneth Walker III (8151) | KC @ CIN | So. 19:00 | 22,92 | START |
| RB2 | Saquon Barkley (4866) | PHI vs IND | So. 19:00 | 9,40 | START, knapp vor Nabers |
| WR1 | Ladd McConkey (11635) | LAC @ LV | So. 22:05 | 10,58 | START |
| WR2 | Tetairoa McMillan (12526) | CAR vs NO | So. 19:00 | 15,04 | START |
| TE1 | Tyler Warren (12518) | IND @ PHI | So. 19:00 | 10,32 | START, McBride Bye |
| TE2 | Harold Fannin Jr. (12506) | CLE vs ATL | So. 19:00 | 11,77 | START nach Injury-Update |
| FLEX1 | Dylan Sampson (12469) | CLE vs ATL | So. 19:00 | 9,58 | START, Judkins OUT |
| FLEX2 | Jakobi Meyers (5947) | JAX vs PIT | Di. 15.12. 02:15 | 9,76 | START, Washington OUT laut Pregame-Research |
| FLEX3 | Breece Hall (8155) | NYJ vs DEN | So. 19:00 | 12,43 | START statt Brown, knapper Reversal |
| FLEX4 | Kyle Monangai (12534) | CHI @ MIA | So. 19:00 | 11,61 | START, Swift inaktiv laut Pregame-Research |
| K | Ka'imi Fairbairn (3451) | HOU @ WAS | So. 19:00 | 10,68 | HOLD/START |

Früherer V4-C-Capture aufsummiert ca. 169,24 Punkte; keine neue live Matchup-Projektion aus dieser Summe ableiten. Vor allem die Rollenänderungen Sampson/Monangai waren in früheren bedingten Punktwerten nicht ausreichend abgebildet. Starter-Ausführung vom Nutzer bestätigt und danach im Repository erneut gelesen. Kein späteres manuelles Eingreifen geplant.

## 3. Decision-Opportunity-Timeline und Reversals

| Epoche | Damals bekannte Evidenz und Empfehlung | Ausführung/Status |
|---|---|---|
| Do. 10.12., ca. 19:29 | Kein eigener Thursday-Spieler. Alte W13-Aufstellung enthielt McBride/Pickens auf Bye. Daniels Q, Fannin Q, Swift Q, Nabers Q; Shough/Loveland OUT. Vorschlag Warren/Hall/Barkley statt McBride/Pickens/Brown, zunächst Swift/Nabers/Meyers weiter starten. | Vorläufig, kein eigener Lock, keine bestätigte Transaktion. |
| Do. Folgegespräch | Nutzer fordert ausdrücklich externe Evidenz statt V4-C als Grundlage. Externe FLEX-/PPR-Rankings, Usage, Matchup und Injury als tragende Kriterien. | Vorläufige Empfehlung personell gleich, Modell nachrangig. |
| So. 13.12., ca. 12:43 | Beide Stoned-Lack-Transkripte, finale Reports und externe Updates berücksichtigt. Tatsächlicher Mittagskader: Walker/Barkley, McConkey/McMillan, Warren/Fannin, Swift/Nabers/Brown/Hall, Mahomes/Daniels/Fairbairn. Judkins OUT, Daniels/Fannin ohne finale Designation, Swift Q, Washington OUT laut Research. Vorschlag Sampson statt Swift und Meyers statt Nabers. | Noch keine definitive Entscheidung Swift/Hall/Monangai. |
| So. Mittag, Nutzer hinterfragt Swift/Hall | Beide zitierten externen Rankings sehen Swift vor Hall. Korrektur: normal belastbarer Swift vor Hall; aktiver aber limitierter Swift hinter Hall; Swift inaktiv und Monangai Lead Back → Monangai vor Hall. | Konditionale Entscheidung; alle drei spielen um 19:00, daher kein vorzeitiger Optionsverlust. |
| So. ca. 18:30 | Pregame-Research meldet Swift offiziell inaktiv. Monangai steigt in externen Rankings stark. Sampson bleibt wegen Judkins OUT; Meyers wegen Volumen. | Empfehlung gegenüber Mittagsdaten: Swift → Monangai, Hall → Sampson, Nabers → Meyers. Nutzer bestätigt Umsetzung. |
| So. nach ca. 18:30, noch vor persönlichem Cutoff laut Gespräch | Nutzer fragt Brown vs Hall. Zusätzlicher externer Vergleich zeigt leichten Hall-Vorteil trotz Browns Receiving-Rolle. Reversal: **Hall statt Brown**. | Nutzer bestätigt „hall ist drin“. |
| So. letzte Boundary-Runde | Nabers vs Barkley knapp; Bryant, Waddle, Skattebo und weitere Bankspieler erneut verglichen. Keine weitere Empfehlung zur Änderung. | Nutzer bittet um Repo-Verifikation. Alle 13 Starter stimmen in drei Readmodels überein. |
| So. 19:00 | Persönlicher Eingriffsschluss und erster eigener Kickoff. | Alle Entscheidungen abgeschlossen. Kein späterer manueller Recheck als tatsächlich ausgeführt belegt. |
| So. 22:05/22:25; Di. 02:15 | McConkey, potenzielle Bankalternativen Nabers/Skattebo/Bech bzw. Meyers/BTJ/Bernard spielen später. | Keine nach 19:00 verfügbare manuelle Reaktionsoption unter Nutzerconstraint; AutoSubs unconfirmed. |

Keine exakten Minuten für die letzten Nutzerturns oder externen Seiten-Captures nachträglich erfinden. Donnerstag-Urteil, Sonntag-Updates und finaler Reversal sind getrennte Informationsepochen.

## 4. Tragende Stoned-Lack-Evidenz

Die zwei Nutzertranskripte wurden in diesem Chat bereitgestellt: „Überdosis Week 14“ (Donnerstag) und „The Aftermath“ (Samstag). Original-Audio/Video-URL und exakter Veröffentlichungszeitpunkt nicht verfügbar; ASR-Namen teils fehlerhaft, nur eindeutige Zuordnungen verwenden. Podcast-Takes paraphrasiert, nicht das vollständige Transkript gespeichert. Evidenzstatus **pre_lock_captured** für im Gespräch verfügbare Transkriptpassagen; keine unabhängige Validierung sämtlicher dort zitierten Statistiken.

| Folge / Zeit | Spieler | Take und Konsequenz |
|---|---|---|
| Überdosis 26:16–27:24 | Daniels | skeptisch wegen Gesundheit, Houston-Defense und reduziertem Rushing; Lack QB13. Gegenhypothese zu Start, keine verfügbare eigene QB-Alternative. |
| Überdosis 30:20–30:59, 33:13–33:42 | Mahomes/Walker | Mahomes Low-End QB1, Walker klar führender KC-RB. |
| Überdosis 33:42–35:40 | Brown | Beide Hosts FLEX-Befürworter; 48:26 Snaps und 31:13 Routes gegen Perine, Receiving als PPR-Rettung gegen starke Run Defense. Kein Beleg, dass Brown besser als Hall sein muss. |
| Überdosis 40:35–41:49 | McMillan | vier der letzten fünf Spiele Top-24-WR; Pass Protection und TE-Target-Verteilung als Risiken. |
| Überdosis 48:27–49:55 | Fannin/Sampson | Fannin bevorzugtes Sanders-Target; Sampson Must-Start-Szenario bei Judkins-Ausfall; ursprünglich RB37 bei unklarer Verfügbarkeit von Judkins. |
| Überdosis 51:27–53:50 | McConkey | mindestens sechs Targets in besprochenem Stretch, gutes Raiders-Matchup, WR11 seit W11 laut Podcast. |
| Überdosis 1:07:00–1:09:03 | Nabers/Skattebo | Seattle schwieriges Matchup, Giants-Backfield meiden; Nabers zunächst ungefähr WR15, Skattebo RB29 nur provisorisch. |
| Überdosis 1:16:36–1:17:34 | Fairbairn | positive Playoff-Kicker-Einschätzung, keine Notwendigkeit für Wechsel. |
| Überdosis 1:20:30–1:21:05 | Swift/Monangai | ungefähr 50:50 Committee bei beiden fit, Swift PPR-Vorteil; Monangai RB30, bei positivem Game Script mehr Rushing möglich. |
| Überdosis 1:30:44–1:34:09 | Bryant/Waddle | Bryant WR29; Denver-Rotation und unbeständige Usage, nicht dem letzten Blow-up hinterherlaufen. |
| Überdosis 1:34:15–1:35:53 | Hall | RB28, Allen übernahm zweite Halbzeit vor Bye, Ursache unklar; wenig Vertrauen, dennoch vor einigen schlechteren RBs. |
| Überdosis 1:48:08–1:49:27 | Barkley | Drive-by-drive Ball-Opportunities bis Beginn Q3 dominierend, später Rotation; beide empfehlen Start vs Colts trotz anhaltendem Gesundheitsrisiko. |
| Überdosis 1:52:12–1:52:53 | Meyers | 15 Targets, 9 Catches, 83 Yards, 17,3 Punkte W13; trotz PIT-Defense klare Startempfehlung über Volumen. |
| Aftermath 16:31–17:21 | Washington/JAX | Washington zu diesem Zeitpunkt noch fraglich; späte Absicherungsproblematik. Später im Gespräch als OUT berichtet, nicht aus diesem Podcast ableiten. |
| Aftermath 18:53–20:40 | Waddle/Bryant/Nabers | Waddle WR37 hinter Bryant; Nabers auf WR22 gesenkt wegen Seattle und gesunkener Production. |
| Aftermath 29:29–30:45 | Sampson | RB21 ohne Judkins; Sanders-Rotation möglich, kein garantiertes Workhorse-Usage. |
| Aftermath 31:57–32:05; 39:30–39:47 | Swift | wegen Q und Schonungs-/Committee-Risiko deutlich gesenkt, RB24 vs PFF RB16; weiter vor Hall RB28. |
| Aftermath 32:14–38:26 | Wetter | CIN 80 % Regen, Wind 11/Böen 26 km/h; CLE 66 %, 23/45; MIA 61 %, 31/55, Gewitter möglich. Regen allein nicht übergewichten; Podcast nutzt Fantasy Forecasts und KI-Interpretation, keine unabhängige meteorologische Primärquelle. |

## 5. Externe Pregame-Evidenz: Quellenzeilen und Grenzen

Die folgenden punktuellen Werte wurden im ursprünglichen Pregame-Gespräch genannt. Sie wurden **für diese Persistierung nicht neu im Internet abgerufen**. Die ursprünglichen URLs, Analysten-Identitäten, exakten Capture-Minuten und Seitenrevisionen sind teilweise nicht mehr verfügbar. Daher Status **pre_lock_referenced_unarchived** für die externen Zeilen (konkrete Gesprächswerte erhalten, Original-Snapshot nicht unabhängig archiviert); kein erfundener Link, keine Rekonstruktion aus post-lock aktualisierten Rankings. Unbekannte URL/Update-Zeit explizit unbekannt, sofern nicht unten angegeben. PPR nur dort als solches ausweisen, wo im Gespräch benannt; andere Positionsränge nicht blind mit PPR-Projektionen kombinieren. FantasyPros via LeagueLogs zählt nicht als zweite unabhängige Stimme. Kein vollständiger harmonisierter Expertenkonsens.

| Quelle / Produkt / W14 | Epoche laut Chat | Punktuelle Aussage | Relevanz |
|---|---|---|---|
| FantasyPros Most Accurate Experts, RB | Do., 09.12. Stand berichtet | Barkley RB19, Hall RB22, Brown RB28/29 je Chat-Ansicht | Hall/Barkley vor Brown; Ränge variieren nach Ansicht |
| Footballguys PPR, RB/FLEX | Do. und So. | Swift RB16, Hall RB21, Brown RB23; Sonntags-Update Monangai 17,19 / RB8 in FLEX-Ansicht, Sampson 13,41 / RB20, Hall 13,27, Brown 12,43 | Monangai-Aufwertung; separate RB-Ansicht nicht synchron, RB8 nicht als allgemeiner Konsens |
| DraftKings Week 14 Sunday update | So. ca. 18:30 | Monangai RB15, Hall RB20; Barkley FLEX40, Nabers FLEX42 in späterem Vergleich | Monangai und Barkley knapp bevorzugt |
| FantasyPros ECR via LeagueLogs | So. | Sampson RB20; Meyers FLEX37, Nabers FLEX42, Hall FLEX48 | sekundäre Wiedergabe desselben ECR |
| Fantasy Overdrive / PropSims | So. | Sampson RB16 / RB18 | zusätzliche Unterstützung, Unabhängigkeit nicht vollständig überprüft |
| Footballguys PPR FLEX, letzte Boundary-Runde | So. nach Hall/Brown-Reversal | Meyers 14,84 (FLEX28), McConkey 14,01 (34), Sampson 13,41 (39), Hall 13,27 (40), Nabers 12,76 (44), Brown 12,43 (48), Bryant 11,77 (54), Barkley 11,32 (61), Waddle 10,45 (71) | enges Barkley/Nabers-Gegenargument; unterschiedliche frühere FG-Revisionen (Meyers 14,64 bzw. 14,86), nicht mitteln |
| Fortified Fantasy PPR / Fantasy Trade Target | letzte Hall/Brown-Runde | Hall 12,3 vs Brown 10,8 / Hall 11,9 vs Brown 15,2 | echte Divergenz; Quelle/Methodik nicht vollständig rekonstruierbar |
| RotoWire Start/Sit | letzte Hall/Brown-Runde | Hall Start, Brown Sit | zusätzliche qualitative Unterstützung für Hall |
| PropSims | letzte Hall/Brown-Runde | Hall in 53,2 % der Simulationen besser laut Chat | nahe Gleichstand; keine eigene validierte Wahrscheinlichkeit |
| Fantasy Life Usage | letzte Hall/Brown-Runde | Hall 53 % Laufanteil, 10,7 FPPG seit Rückkehr; Brown 39 %, 6,0 FPPG seit W11, Goal-Line-Anteil an Perine verloren | unterschiedliche Zeitfenster; nicht als harmonisierter Vergleich behandeln |
| Fantasy Footballers Target Trends | Do./So. | Brown 69 Targets, laut Chat RB2 nach Saison-Targets; Meyers 15 W13-Targets | Receiving-/Usage-Evidenz, nicht reine Rangzahl |
| FantasyPros Derek Brown / CBS | So. | Hall seit W9 16,8 Touches / 79,6 Total Yards laut Chat, Allen-Konkurrenz; CBS Start; Sampson konkurriert möglicherweise mit Raheim Sanders bei Early Downs | Gegenhypothese zu sicheren Lead-Back-Annahmen |
| NBC / FantasyPros | So. | Barkley RB20 / RB19 | divergiert zu Footballguys; berücksichtigt Matchup und Ceiling |
| Yahoo / Stoned Lack | So. | Mahomes QB9, Daniels QB14 (SL QB13), Sanders QB17 (SL QB11), Darnold QB20 (SL Sit) | kein klarer QB-Upgrade-Konsens |
| 4for4 | So. | Warren TE7, Fannin TE8 | verfügbare TE-Pflichtstarter |
| FantasyPros Kicker | So. | Fairbairn K1 | HOLD |
| Offizielle NFL-/Team-Injury-Reports, laut Pregame-Chat | Fr./Sa./So. | Judkins OUT, Swift Q nach drei Limited-Einheiten, dann Inactive; Daniels/Fannin ohne finale Designation, Meyers Full/no designation, Washington OUT; Nabers no designation aber Freitag DNP; Skattebo Rückkehr, Tracy aktiviert | direkte Rollen-/Availability-Relevanz; nicht jede offizielle Inactive-Liste vollständig abrufbar |

Im Chat explizit genannte URLs zu ergänzender Recherche (Originalstände nicht archiviert):
- [Fantasy Footballers Target Trends W14](https://www.thefantasyfootballers.com/analysis/fantasy-football-target-trends-for-week-14-fantasy-football/)
- [Fantasy Footballers Targets Per Route Run W14](https://www.thefantasyfootballers.com/analysis/targets-per-route-run-report-week-14-fantasy-football-4/)
- [FantasyPros Beyond the Waiver Wire W14](https://www.fantasypros.com/2026/12/beyond-the-waiver-wire-fantasy-football-moves-to-make-week-14-advice/)
- [Footballguys Risers and Fallers W14](https://www.footballguys.com/article/2026-risers-and-fallers-week14)

Keine Garantie, dass diese Seiten noch die ursprünglichen Inhalte zeigen. Genaue URLs anderer im Chat zitierter Seiten nicht in dieser Akte verfügbar. Die damalige Recherche wurde im Chat behauptet und punktuell referenziert; diese Akte ist keine erneute Verifikation der Originalseiten. Insbesondere keine vorgeblich live bestätigten Inactives aus bloßer Repo-Designation ableiten.

## 6. Gemeinsamer Skill-Boundary-Pool und Usage

W13-Istwerte aus abgeschlossenem Postmortem. Vergleichbare W13-Offense-Snaps (Anzahl/Share) und ausgewählte Opportunities, wo im damaligen Gespräch belegt. Fehlende Routes/Targets/Carries/Goal-Line-Zahlen nicht extrapolieren. W14-V4-C ist früherer Donnerstag-Capture, nur sekundärer Gegencheck. Qualitative Urteile beziehen sich auf finale Epoche.

| Spieler | W13 PPR | W13 Snaps / % | W13 Opportunity / Kontext | V4-C W14 | Final |
|---|---:|---|---|---:|---|
| Walker | 19,0 | 47 / 62 | führender RB laut SL | 22,92 | START, hohe Konfidenz |
| Barkley | 23,8 | 20 / 38 | 13 Carries/100 Yards/2 TD, 14 Touches laut Chat; frühe Drive-Opportunities | 9,40 | START, knapp vor Nabers |
| McMillan | 22,4 | 51 / 88 | 10 Targets, 5 Catches, 94 Yards | 15,04 | START |
| McConkey | 17,2 | 42 / 78 | 6 Catches, 112 Yards; Herbert zurück | 10,58 | START |
| Fannin | 11,1 | 47 / 82 | 9 Targets, 5 Catches, 61 Yards | 11,77 | START, keine verfügbare TE-Alternative |
| Warren | Bye | – | Rückkehr aus Bye | 10,32 | START |
| Sampson | 10,1 | 18 / 32 | fünf Touches; zuvor 5/6/6 Targets W12/10/9 | 9,58 | START, Rollenänderung |
| Meyers | 17,3 | 61 / 92 | 15 Targets, 9/83, 137 Air Yards laut W13-Akte | 9,76 | START, Volumen |
| Hall | Bye | – | vor Bye Allen-Split; laut Chat seit W9 16,8 Touches | 12,43 | START, knapper Reversal |
| Monangai | 7,8 | 24 / 38 | W13 13 Opportunities laut Postmortem, 8/8/30 Carries W12/11/4 | 11,61 | START, Swift OUT |
| Brown | 10,3 | 48 / 64 | 4 Carries/26, 4 Catches/37; 5 Targets, 31 Routes laut SL | 13,37 | BENCH, erste RB-Alternative |
| Nabers | 4,7 | 42 / 67 | 6 Targets, 2/27; vorher 77 % W12, Freitag DNP | 14,56 | BENCH, knapp vor/gegen Barkley diskutiert |
| Bryant | 31,5 | 46 / 61 | 8/8, 115 Yards, 2 TD; 14 Routes laut W13-Akte (nicht reconciled) | 10,69 | BENCH, Breakout nicht extrapolieren |
| Waddle | 10,6 | 32 / 43 | 5/44, 12 Rush Yards; rückläufige Rolle | 8,87 | BENCH |
| Skattebo | OUT | – | Rückkehr, Tracy-Konkurrenz, Seattle | 13,52 | BENCH |
| Adonai Mitchell | Bye | – | volatile Rolle, Denver | 9,70 | BENCH |
| Harrison Jr. | 8,8 | 33 / 52 | 6 Targets, 4/48 | 7,25 | BENCH |
| Brian Thomas Jr. | 0,0 | 37 / 56 | 3 Targets, 0 Catches, 55 % Routes laut W13-Akte | 5,40 | BENCH |
| Bernard | 1,3 | 44 / 72 | volatile Targets | 8,07 | BENCH |
| Bech | Bye | – | keine belastbare aktuelle hohe Usage | 6,64 | BENCH |
| Brooks | 2,8 | 9 / 16 | 2 Rush/2 Rec, 8 Total Yards | 4,01 | BENCH |
| Swift | 3,5 | 30 / 47 | W13 13 Opportunities laut Postmortem; vorher Receiving | 15,97 | OUT, nicht startbar |

Alle 37 kontrollierten Spieler abgedeckt: die 22 Skill-Spieler oben plus Mahomes/Daniels/Fairbairn (START), McBride/Pickens (Bye), Shough/Loveland (OUT), Nacua (IR im aktiven Roster), Dart/Love/Adams/Pierce/Stribling (Reserve IR), Chris Bell/Antonio Williams (Taxi, Williams OUT). Keine Taxi-Aktivierung oder Reserve-Umordnung empfohlen. 10 Skill-Starter, 11 prinzipielle weitere aktive Skill-Kandidaten vor Swift-Ausschluss; kein zusätzlicher verfügbarer TE3/TE4 im FLEX-Pool. Keine vollständige harmonisierte Mehrwochen-Route-/High-Value-Opportunity-Tabelle; die Evidenz begrenzt die Konfidenz. Historische W13-Snaps formal noch nicht finalisiert.

## 7. Finale enge Entscheidungen: Begründung und Gegenhypothesen

### A. Monangai statt Swift / Hall
Swift in der letzten Pregame-Recherche als inaktiv gemeldet. Zuvor nominal vor Hall (FG RB16 vs RB21, SL RB24 vs RB28), deshalb kein pauschales Injury-Overrule bei normaler Workload. Bei Ausfall steigt Monangai wegen erwarteter führender Rolle, sehr schwacher Miami-Defense und positivem Game Script. DraftKings RB15 vs Hall RB20; FG FLEX-Ansicht 17,19 PPR, genaue Ranghöhe uneinheitlich. Risiko: andere RBs übernehmen Receiving/Goal-Line, Wetter oder Spielverlauf begrenzt Teamproduktion. Hohe relative Konfidenz, kein garantierter Bellcow.

### B. Sampson statt eines etablierten FLEX-Kandidaten
Judkins OUT war neue, materiell veränderte Availability gegenüber Donnerstag. SL von RB37 auf RB21, externe Spanne ungefähr RB16–21 im Chat. Vorher Receiving-Rolle, jetzt zusätzliche Touches erwartet; Atlanta attraktives RB-Matchup. Gegenhypothese: Raheim Sanders übernimmt Early Downs und Goal-Line; Sampson bleibt primär Receiving Back. Wind/Regen können kurze Pässe und Laufspiel begünstigen, aber auch gesamte Offense schwächen. Sampson vor Bryant (qualitative Tendenz 70:30, keine statistische Wahrscheinlichkeit). Nicht aus V4-C 9,58 ableiten.

### C. Meyers statt Nabers
Meyers W13 15 Targets / 92 % Snaps, laut Samstag-Report keine Designation, Washington OUT. Nabers W13 67 % Snaps / 6 Targets / 4,7 Punkte, Freitag DNP trotz fehlender finaler Designation, Seattle-Matchup. SL senkte Nabers auf WR22. Meyers spielt sogar später (Monday), ist also nicht allein wegen früheren Locks sicherer; entscheidend sind relative Health-/Workload-Evidenz und Volumen. Gegenhypothese: Washington-Ausfall führt nicht erneut zu dominantem Meyers-Volumen, PIT und Wetter bremsen; Nabers ist tatsächlich voll belastbar und setzt Talent/Target-Share um. Keine gesicherte späte Ersatzpaarung.

### D. Reversal: Hall statt Brown
Ursprünglich Brown als PPR-FLEX bevorzugt (SL: Passing-Down-/Route-Vorteil gegenüber Perine, KC Run Defense könnte Dump-offs erzeugen). Nutzer fragt nach Begründung; erneuter externer Vergleich spricht leicht für Hall: FG 13,27 vs 12,43, FantasyPros RB22 vs RB28/29, RotoWire Start/Sit, Fantasy Life Rushing-/Goal-Line-Kontext; einzelne Quellen klar für Brown. Hall hat Allen-Konkurrenz und schwieriges Denver-Matchup. Brown zuletzt schwache Rushing-/Goal-Line-Rolle, dafür besseres Offense-Umfeld und Receiving. CIN-Regen vs geringeres DEN@NYJ-Wetterrisiko als Nebenfaktor. **Hall 55:45** als subjektive Entscheidungstendenz, nicht kalibrierte Sieg-/Outperformance-Wahrscheinlichkeit. Gegenhypothese: Brown erhält mehrere Receptions/TD in kompetitivem Spiel und Hall verliert erneut eine Hälfte an Allen. Nutzer bestätigt Wechsel, finaler Readmodel-Abgleich erfolgreich. Das Reversal korrigiert die vorher zu hohe Entscheidungssicherheit für Brown, ohne spätere Ergebnisse zu verwenden.

### E. Barkley knapp vor Nabers
FG FLEX-PPR favorisiert Nabers (12,76 vs 11,32), DraftKings knapp Barkley (FLEX40 vs 42), SL Barkley klarer Start wegen Drive-Usage/Colts, Nabers runtergestuft. Barkley früh, weniger Wetterrisiko, keine finale Designation; eigene Workload-/In-Game-Exit-Risiken bleiben trotz starkem W13. Nabers höheres PPR-Volumen, aber Ferse/Finger, Freitag DNP und später Lock nach persönlicher Eingriffsgrenze. **Barkley 55:45** qualitativ, nicht kalibriert. Gegenhypothese: Nabers voll fit und hoher Target Share, Barkley verliert Touches. Kein allgemeiner Grundsatz, dass frühe gesunde Spieler automatisch besser sind; Vergleich gilt dieser Epoche.

### F. Weitere Alternativen
Bryant vs Sampson: 30:70, Breakout und steigende Snap Share, aber 8/8 plus 2 TD nicht nachhaltig als Erwartung; Denver-Rotation. Waddle vs McConkey 25:75 (WR-Rolle/Herbert/gutes Indoor-Matchup). Skattebo vs Monangai 20:80 (Seattle und Rückkehr). Mitchell vs Meyers 15:85, Harrison/BTJ vs Meyers je 10:90, Bernard vs McMillan, Bech vs McConkey und Brooks vs Monangai jeweils 5:95 laut letzter Chat-Synthese. Diese Zahlen sind qualitative Präferenzetiketten, keine validierten Wahrscheinlichkeiten; die Paarungen sind illustrative Alternativen, kein mathematisch vollständiger Optimierungsnachweis. Gemeinsamer Pool wurde in mehreren Runden betrachtet; die engsten Alternativen bleiben Brown und Nabers, dann Bryant. Keine weitere Änderung empfohlen oder bestätigt.

## 8. FLEX-Portfolio und Gegner-Risikobudget

Finale FLEX-Gruppe Sampson/Meyers/Hall/Monangai: zwei kurzfristige Rollenaufwertungen durch Ausfälle (Sampson, Monangai), ein ausgeprägtes Receiving-Volumen (Meyers), ein etablierter aber geteilter RB (Hall). Risiken: Ersatz-Backfield-Rotation, Hall/Allen-Split, Meyers späte Verfügbarkeit und PIT-Defense. RB-lastiges Portfolio (fünf RB, drei WR insgesamt) nicht automatisch vorteilhaft, aber aktuelle Opportunity-Fälle rechtfertigen es. Keine exakten Korrelationen geschätzt. Sampson und Fannin teilen CLE-Offense/Wetter; Mahomes und Walker teilen KC, Barkley/Warren dasselbe IND@PHI-Spiel. Keine gesicherte negative oder positive Punktkorrelation behaupten.

Gegnerkontext: Flo war in der Regular Season klar stärker. Donnerstag-Capture 159,78 vs 206,54 modelliert, Robert zwei Bye-Starter; Sonntagmittag 182,17 vs 194,99 modelliert, Flo hatte einen abgeschlossenen QB mit 6,54 Punkten, Robert 0 abgeschlossene Starter. Flo laut Modellreadmodel noch ein OUT-Starter (ID 11604), potenzielle Reparatur möglich; zwölf offene Slots vs unsere dreizehn. Opponent-Bench-Pool nicht vollständig qualitativ und extern reevaluiert, daher keine belastbare finale Siegchance. Die Modellwerte 12 %/38 % sind historische unkalibrierte W14-Orientierung, nicht die Siegchance für zweiwöchiges Halbfinale und nicht entscheidungstragend. Aus 6,54 Punkten eines Spielers folgt kein gesicherter Vorsprung. Default belastbares Volumen mit Ceiling, keine künstliche Maximierung der Varianz oder Verzicht auf erwarteten Vorteil.

## 9. Wetter, Venue und persönliche Eingriffsgrenze

Prognosen im Sunday-Mittagschat (nicht beobachtetes späteres Wetter); ursprüngliche Provider-URLs, Modell-Ausgabezeiten und vollständige Stundenverläufe fehlen. Eigener Gesprächszeitpunkt ca. 12:43 MEZ, finaler Recheck ca. 18:30 ohne dokumentierte neue numerische Wetterwerte. Externe Wetterzeilen Status pre_lock_referenced_unarchived. Podcast-Samstagwerte als getrennte Epoche in Abschnitt 4. Keine pauschalen Wetterabschläge.

| Spiel / Kickoff MEZ | Sonntagmittag °C / Regen % / Wind-Böen km/h laut Chat | Entscheidung |
|---|---|---|
| CHI @ MIA 19:00, Outdoor | 27 / 46 / 34–51 | Wind/Gewitterrisiko, potenzielle Unterbrechung; Monangai wegen Rolle dennoch START |
| ATL @ CLE 19:00, Outdoor | 9 / 89 / 23–37 | Sampson/Fannin kurze Opportunities, keine sichere positive Wetterwirkung |
| KC @ CIN 19:00, Outdoor | 9 / 96 / 11–24 | Regen, weniger Wind; Mahomes/Walker halten, Brown/Hall enger Tiebreaker |
| DEN @ NYJ 19:00, Outdoor | 12 / 0 / 13 | geringes berichtetes Risiko, Hall/Bryant/Waddle |
| IND @ PHI 19:00, Outdoor | 12 / 0 / 16 | Barkley/Warren |
| HOU @ WAS 19:00, Outdoor | 13 / 0 / 14 | Daniels/Fairbairn/Harrison |
| NO @ CAR 19:00, Outdoor | 14 / 52 / 8 | McMillan halten |
| LAC @ LV 22:05, Indoor | keine relevante Exposure erwartet | McConkey |
| NYG @ SEA 22:25, Outdoor | 8 / 88 / 13–24 | zusätzliches Nabers-/Skattebo-Risiko |
| PIT @ JAX Di. 02:15, Outdoor | 20 / 61 / 19–32 | Meyers Volumen überwiegt; längerer Prognosehorizont |
| LAR @ SF 22:25 | kein dokumentierter numerischer Forecast | keine realistische verfügbare eigene Starteralternative, IR-Gruppe |

Geringe prognostizierte Niederschlagswahrscheinlichkeit ist keine bestätigte Wetterfreiheit; offizielle lokale Warnungen, vollständige Stundenwerte und Roof-Status nicht für alle Spiele nachweisbar. Kein späteres tatsächliches Wetter in diese Akte übernehmen.

## 10. AutoSubs, Waiver und Pflichtpositionen

Settings aus finaler League.json: max_subs=3, sub_start_time_eligibility=0, sub_lock_if_starter_active=0, bench_lock=1. Offizielle Sleeper-Mechanik im Gespräch referenziert, Originaldokumentations-URL/Revision nicht erhalten. AutoSub nur bei nach Regel triggernder Inaktivität, nicht bei active-but-limited oder In-Game-Exit. Tatsächlich eingerichtete Paarungen **unconfirmed** (keine AutoSub-Felder im gelesenen Teamobjekt). Daher keine garantierte Absicherung unterstellen. Mögliche Prüfpfade vor 19:00: McConkey (WR) → legaler WR-Bench wie Nabers oder Bech; Meyers (FLEX) → legaler Bankspieler wie Brown/Bryant bei bestätigter früherer Timing-Eligibility bzw. späterer WR BTJ/Bernard. Das sind keine nachträglich als ausgeführt behaupteten Vorschläge; Eligibility, Trigger, mögliche frühere Paarungslocks und Doppelbelegung in Sleeper prüfen. Späterer Ersatz ist unter Nutzervorgabe ohne vorab eingerichtete AutoSubs nicht manuell verfügbar. Daniels/Fannin ohne gesicherten positionskompatiblen eigenen Ersatz.

Waiver: Donnerstag geprüfte QB-Alternativen Darnold, Geno Smith, Mariota; TE Barner/Helm/Mayer; Sunday-FA-Board bestätigte Darnold, Mariota, J.J. McCarthy, Shedeur Sanders, Barner und Mayer als verfügbar. Aktiver Kader voll; kurzfristiger QB/TE-Ersatz hätte Drop-/Slot-Kosten. Keine Transaktion empfohlen nach Clearance von Daniels/Fannin, kein belegter Add/Drop durch Nutzer. Nächster regulärer Waiver laut Sunday-Repo 16.12. 12:00 MEZ. Kein behaupteter kurzfristiger FA-Zugriff zwischen Waivern. Shough OUT, Dart IR; QB-Coverage für W15 erneut prüfen, TE McBride nach Bye, Loveland-Status offen. Fairbairn HOLD. Keine langfristigen Retention-/Salary-/Roster-Klassifikationsänderungen.

## 11. Datenqualität und Prozessgrenzen

- Source-Freshness 13.12. 11:15:58 UTC degraded: CBS Sports und Fantasy Football Calculator stale, proceed_degraded; betroffene Signal-Familien Redraft ADP/Season Projection. Externe manuelle W14-Recherche als getrennte Evidenz, keine stale ROS-Daten als frische Weekly-Projektionen behandeln.
- Sonntagmittag Hybrid-Optimizer weiterhin mit Nacua IR und Shough OUT sowie unsicherem Skattebo in der theoretischen Optimalgruppe. Teilnahme-bedingte Modelle sind keine Availability-/Eligibility-Wahrheit. Keine technische Korrektur in dieser Akte.
- Pregame-Quellenarchive unvollständig; insbesondere exakte Original-URLs, Revisionsstände, Capture-Zeiten, vollständige offizielle Inactives und harmonisierte Route-/High-Value-Opportunity-Tabellen fehlen. Die qualitative Board-Tendenz ist kein statistisch validierter Konsens. Keine Originalquellen bei Persistierung nach dem möglichen Lock neu recherchiert.
- Finale Starterausführung technisch verifiziert, tatsächliche NFL-Teilnahme und AutoSubs nicht garantiert. Das persönliche 19:00-Eingriffsende ist ein materieller Parameter. Vorschlag für spätere explizite Regelpräzisierung: individuelle Manager-Interventionsgrenze getrennt von Plattform-Lock erfassen; bestehender Late-Swap-Workflow deckt Teile bereits ab. Keine Regeländerung ohne separate Freigabe.
- A NFL-Finality: Thursday abgeschlossen laut damaliger Matchup-Evidenz, Sunday/Monday nicht als final vorausgesetzt. B Liga-Matchup: vorläufig, finale Starter verifiziert, keine abschließende Punkte-Reconciliation. C Derived PlayerWeekFantasy: historischer bedingter Projection-Capture; keine aktuellen Sunday-Istwerte. D Usage: W13 und ältere Fakten, fehlende Route-/Snap-Finality dokumentiert.

## 12. Hypothesen und Prüfpunkte für das Postmortem

- Monangai: tatsächliche Carries/Targets/Routes, Goal-Line und Passing-Down-Anteile ohne Swift, Auswirkungen von Miami-Wetter und Spielverlauf. Test der Lead-Back-These statt bloßer TD-Ergebnisbewertung.
- Sampson: Touch-/Route-/Target-Aufteilung mit Raheim Sanders ohne Judkins, High-Value-Opportunities, CLE-Scoring. War die höhere erwartete Rolle sachlich gerechtfertigt?
- Hall/Brown: isolierter legaler Swap und tatsächlicher Outcome-Regret; getrennt Decision-Regret anhand damaliger externer Divergenz, Receiving/Rushing/Goal-Line und Availability. Reversal nicht anhand des späteren Punktesiegers automatisch für richtig/falsch erklären.
- Barkley/Nabers: tatsächliche Teilnahme, Workload, frühe/späte Inactives, Target/Touch-Verteilung und Verletzung während des Spiels. Prüfen, ob ein vor 19:00 realistischer AutoSub-Pfad bestanden hätte, ohne ihn rückwirkend zu unterstellen.
- Meyers: Target-/Route-Share ohne Washington, tatsächliche PIT-Defense-/Wetterwirkung, Risiko später Verfügbarkeit. Bryant/Waddle und BTJ als reale Alternativen vergleichen, nicht nur den Sieger aus späteren Punkten wählen.
- Alle 37 kontrollierten Spieler inkl. Taxi/Reserve erfassen. Snap/Route/Opportunity-Evidenz mit Finality und Ligaabrechnung abgleichen. Modellgüte separat von externen Quellen und Decision Quality bewerten. Full-Week-Best-Ball als Oracle, nicht als damals realisierbare Empfehlung; Execution Quality getrennt.
- Playoff-Halbfinale über W14+W15: Zwischenstand und gegnerische Remaining-Slots neu auswerten, keine W14-Ergebnisse in diese Ex-ante-Akte zurückschreiben. Neue Entscheidungsepochen separat dokumentieren.

**Abschluss:** Nutzer bestätigte die finale Aufstellung inklusive Hall statt Brown. 13/13 Starter in drei Readmodels bestätigt, ready, 0 offene Slots, 0 erkannte Lineup-Issues. Diese Akte dokumentiert den vor Kickoff besprochenen Entscheidungsstand; spätere Ergebnisse gehören ausschließlich in das Postmortem bzw. eine getrennte spätere Epoche.
