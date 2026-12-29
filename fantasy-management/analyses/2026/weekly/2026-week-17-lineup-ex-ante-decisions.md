# Mighty Giants – Week 17 (2026): Ex-ante-Lineup-Akte – initialer Risiko- und Informationsstand

**Eröffnet:** Dienstag, 29.12.2026 (MEZ), nach dem Week-16-Hinspiel, vor dem ersten Week-17-Kickoff; genaue Capture-Uhrzeit für diese Chat-Epoche nicht gesichert. **Status:** offen / vorläufig; **noch keine konkrete Week-17-Aufstellungsempfehlung, keine bestätigte Start/Sit-Entscheidung und keine Sleeper-Ausführung.** Nutzer hat klargestellt, dass die ersten Week-17-Hinweise aus dem Week-16-Postmortem stammen; es gab keine frühere separate Empfehlung. Eröffnung ausdrücklich freigegeben. Kein sealed Decision Record.

## 1. Ausgangslage und Risiko

Spiel um Platz 3, Rückspiel des Zwei-Wochen-Matchups W16+17, Robert vs Tim. [Vorläufiges W16-Postmortem](2026-week-16-roster-lineup-postmortem.md); [W16-Ex-ante](2026-week-16-lineup-ex-ante-decisions.md). W16 175,22 : 129,80 (+45,42), beide 13 gewertete Starter; offizielles Einzelmatchup final, League FinalScoredWeek 16, Week CompletionState noch unknown. W17 offen, 0:0, keine gespielten Starter. Format 6 Teams, Full PPR, 13 Slots (2 QB / 2 RB / 2 WR / 2 TE / 4 RB-WR-TE-FLEX / 1 K), max_subs 3, früh spielender Ersatz laut Settings zulässig; konkrete Paarungsregeln bei Bedarf gegen Sleeper prüfen, keine AutoSubs als eingerichtet unterstellen.

Ziel gemäß aktiver Mighty-Giants-Strategie: beste legale Aufstellung für das Serienergebnis, keine kurzfristigen Asset-Opfer allein wegen Punkten 2026; 2027 Reload bleibt davon getrennt. Tim müsste in W17 mehr als 45,42 Punkte zusätzlich gegenüber Robert erzielen, um die Summe zu übertreffen. Bei beispielhaften 195,36 Punkten von Tim benötigt Robert 149,95 zum Übertreffen (nicht Gleichstand); Tiebreak nicht gesondert geprüft. Keine Siegchance erfunden.

**Vorläufiges Risikobudget (keine endgültige Aufstellungsentscheidung):** Bei ansonsten gleichwertigen legalen Kandidaten verlässlich belegte Rollen, Receiving-/Touch-Volumen und gesicherte Availability bevorzugen. Kein pauschales Floor-Gebot; klare Starter/erwarteten Punktvorteil nicht für künstliche Sicherheit opfern. Gegnerprofil neu aus aktuellen Week-17-Alternativen und News aufbauen, nicht Tims schwaches Hinspiel als Erwartung extrapolieren. Tims Regular-Season-PPG 195,36, Robert 185,88; historische Orientierung, kein W17 Forecast. Recheck nach neuen Inactives, Rollen-/Matchup-Informationen oder Lock-Änderung.

## 2. Initiale Quellenbasis und Abgrenzung

| Quelle | Status / Provenienz |
|---|---|
| `public/data/League.json` | Readback 29.12., Blob `773fd2a566c6c586b98f881fc72ff6bf3fecfe46`, CurrentWeek 17, FinalScoredWeek 16, Settings.leg 16; Roster/Starter siehe unten, importierter Carry-over, keine Week-17-Ausführung. |
| `public/data/Matchups.json` | Blob `3b702477aaf3075a34a5a89a758e832d9ef94943`, W17 open, Matchup-ID `fgm-f96e68bba9530ecc0ca9e554`, first kickoff 01.01.2027 01:15 UTC / 02:15 MEZ; alle individuellen Locks und Schedule-Updates vor Entscheidung erneut prüfen. |
| W16-Postmortem | aktuelle W17-Evidenz, nicht rückwirkende W16-Pregame-Evidenz; Stoned-Lack-Rückblick und Nutzerfeedback noch offen |
| `data-derived/player-week-fantasy/nfl-reise/2026/17.json` | 29.12. nicht vorhanden (404); App `PlayerWeekFantasy.json` und `MatchupProjections.json` noch Week 16. Kein W17-Projektionswert verifiziert, keine Wiederverwendung von W16 als W17 Forecast. |
| Externe Week-17-ECR, einzelne Start/Sit-Analysten, aktuelle Injury Reports, Wetter, Venue, Routes, Teamkontext | noch nicht für konkrete Week-17-Entscheidung recherchiert; `unavailable` im initialen Capture, kein nachträgliches Erfinden. |
| Stoned Lack | Week-16-Pregame und Aftermath in W16-Ex-ante; nächster Rückblick folgt; noch keine Week-17-Ranking-Evidenz. |

## 3. Importierter aktueller Referenzstand (keine Empfehlung)

Das unverändert wiedergefundene Starter-Array entspricht W16. Da League Settings.leg noch 16 ist, ist dies ausdrücklich **kein Nachweis eines bestätigten Week-17-Lineups** und keine Annahme der individuellen Spielberechtigung.

| Slot | Robert, importierter Starter | Tim, importierter Starter |
|---|---|---|
| QB | Patrick Mahomes | Jordan Love |
| QB | Shedeur Sanders | Caleb Williams |
| RB | Kyle Monangai | Jahmyr Gibbs |
| RB | Kenneth Walker III | Javonte Williams |
| WR | Tetairoa McMillan | CeeDee Lamb |
| WR | Pat Bryant | Tee Higgins |
| TE | Trey McBride | Sam LaPorta |
| TE | Harold Fannin Jr. | Juwan Johnson |
| FLEX | George Pickens | Josh Jacobs |
| FLEX | Malik Nabers | KC Concepcion |
| FLEX | Ladd McConkey | Rhamondre Stevenson |
| FLEX | Cam Skattebo | Elic Ayomanor |
| K | Ka'imi Fairbairn | Evan McPherson |

Robert: 36 kontrollierte Spieler (29 regulär, 5 Reserve, 2 Taxi laut importierten Arrays). Aktive Bank im selben Snapshot: Jayden Daniels, Breece Hall, Chase Brown, Dylan Sampson, Jeremiyah Love, Saquon Barkley, Jonathon Brooks, Marvin Harrison Jr., Jakobi Meyers, Jaylen Waddle, Brian Thomas Jr., Germie Bernard, Adonai Mitchell, Puka Nacua, Tyler Warren, Colston Loveland. Reserve: Jaxson Dart, Tyler Shough, De'Zhaun Stribling, Davante Adams, Alec Pierce. Taxi: Antonio Williams, Chris Bell. Aktuell importierte Zugehörigkeit ist keine bestätigte NFL-Availability; keine Taxi-Aktivierung oder Transaktion geplant. Gegnerbank nicht als vollständig geprüft behaupten.

## 4. Erste Prüffragen (aus W16, keine Week-17-Rankings)

| Kandidaten / Thema | Ausgangsevidenz | Vor einer Entscheidung prüfen |
|---|---|---|
| Mahomes / Sanders / Daniels | W16 14,84 / 14,68 / 13,42; Sanders ex ante eng bevorzugt | frische QB-Availability, Matchups, Rollen/Passvolumen, unabhängige QB-Projektionen; gesamtes QB-Paar, mögliche Replacements |
| Bryant / McMillan / Pickens | W16 11/15/15 Targets, hoher Stellenwert; Bryant seit W13 409 Receiving Yards, 5 TD | fortgesetztes Volumen und Konkurrenz, W17-Opponent, Team-Situation; keine TD-Serie extrapolieren |
| McConkey / Meyers / Harrison / Nabers / Waddle / Bernard | W16 McConkey 6 TGT vs Meyers 4 + TD; Harrison 8 TGT/72 % Snaps, Nabers 8 TGT, Waddle 8 | aktuelle Passrolle, QB- und Teamkontext, Game Script, gemeinsam mit RB/TE-FLEX-Kandidaten vergleichen |
| McBride / Fannin / Warren / Loveland | W16 McBride 9, Fannin 8, Warren 10 Targets; Warren 90 % Snaps, zwei Wochen je 10 TGT | keine pauschale TE3-Bank; Warren im gemeinsamen FLEX-Board, QB-/Matchup-Fit, Floor/Ceiling |
| Walker / Monangai / Skattebo / Brown / Hall / Love / Sampson | W16 Walker 23, Monangai 15, Skattebo 7, Hall 23, Love 16 Touches; Brown inactive, Sampson 69 % Snaps | Brown-Ankle-Status, Skattebo-Rolle, Hall/Allen, Love-Snap-Count, Sampson/Judkins, Red-Zone/Receiving; aktuelle Konkurrenz/Matchups |
| Barkley / Nacua / Reserve | W16 nicht verfügbar; Nacua season-ending injury | Verfügbarkeits- und Fantasy-Eligibility-Gate, keine pauschale Rückkehr; keine IR-/Taxi-Aktivierung ohne separate Abwägung |
| Fairbairn | W16 4 Punkte, 1/3 FG, 2 PAT | Weather/Venue, Job Security, Team-Scoring und Stream-Option nur wenn realistisch und strategisch vertretbar |
| Gegner/Portfolio/AutoSubs | Tim -45,42 in der Serie, tatsächliche späte Ersatzpfade noch unbekannt | gesamtes Gegner-Lineup und Bench, Rollen-/Injury-Risiko, gemeinsame Abhängigkeiten, Lock-Zeiten; max 3 AutoSubs; keine Bestätigung ohne Readback |

## 5. Nächste Entscheidungsepoche

Vor erster konkreter Aufstellungsempfehlung: W17-Schedule mit individuellen Kickoff-/Lock-Zeiten; Week-17-Projektionen des eigenen Modells (falls verfügbar, sekundär), Zeitstempel unabhängiger Rankings/Projektionen, tatsächlich aktuelle Injury- und Practice-Reports, vergleichbare Usage für Boundary-Pool, Wetter/Venue/Team-Motivation, Gegner und reale Alternativen. Week-16-Podcast-Rückblick und Roberts Feedback als neue datierte Evidenz, nicht pauschal als Week-17-Rankings ausgeben. Keine nachträgliche Überschreibung dieses Stands. Bei materieller neuer Info vollständigen betroffenen Pool erneut prüfen. Entscheidung und Ausführung separat.

**Status:** Eröffnungsstand vorläufig und nicht entscheidungsreif. Nächste konkrete Week-17-Empfehlung wird als neuer datierter Nachtrag angelegt, nicht in diesem Initialstand erfunden.
