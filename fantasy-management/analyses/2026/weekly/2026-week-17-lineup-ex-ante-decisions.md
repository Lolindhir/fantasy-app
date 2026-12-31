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

## 6. Neue Informationsepoche 29.12.2026 (MEZ) – Stoned Lack #621 Nachlese

Nutzertranskript `Eingefügter Text(20261229-114431).txt`, Folge 621, bereitgestellt am 29.12.; genaue Capture-Uhrzeit und Quellenpublikation nicht unabhängig verifiziert. Die Quelle wurde vor dem W16-Monday-Night-Game aufgenommen. Vollständige entscheidungsbezogene Einordnung, Zeitmarken, Quellen-/Daten-Grenzen und aktualisierte W16-Prozessbewertung in [W16-Postmortem §8](2026-week-16-roster-lineup-postmortem.md#8-datierter-nachtrag-29122026-mez--stoned-lack-621-nutzertranskript-und-forschungsableitungen). Für W17 neu verfügbare Evidenz, keine rückwirkende W16-Pregame-Erkenntnis; source take überwiegend Redraft, keine finalen W17-Rankings oder aktuelle NFL-Availability-Verifizierung. Neuer W17-Entscheidungsstand ausdrücklich noch nicht entscheidungsreif.

| Kandidat / Thema | Delta gegenüber Eröffnungsstand | Konsequenz für nächsten legalen Boundary-Vergleich (keine Starter-Empfehlung) |
|---|---|---|
| Warren (1:43:49–1:44:12) | Positives Quellen-Signal, zwei Spiele je 10 TGT, W16 15,3 Punkte ohne TD | Gemeinsamer FLEX-Pool ohne TE-Bias; priorisierte Prüfung gegenüber RB/WR-Alternativen, QB-/Matchup-Check. |
| Jeremiyah Love (1:12:00–1:14:56) | 13 Carries + 3 Receptions, 108 Scrimmage YDS, 13,8 ohne TD; positive Rückkehr-/frühe Opportunity-These, Allgeier-Konkurrenz | Deutlich näher an RB/FLEX-Boundary; Brown/Walker/Monangai/Hall/Skattebo/Sampson und übrige legale Kandidaten zusammen vergleichen, aktuelle Fitness und Rollenverteilung. |
| McConkey (1:47:43–1:50:03) | Johnston jüngere Usage/Coaching laut Quelle stärker, W16 7 vs 6 TGT; KC-Matchup skeptisch. Non-TD McConkey 10,2 vs QJ 9,4, kein reiner Outcome-Bias | Keine automatische FLEX-Setzung; aktualisierte Usage, Gegner, volle Alternative Meyers/Harrison/Nabers/Waddle/Bernard/RB/TE; keine pauschale Dynasty-Abwertung. |
| Hall (1:29:10–1:31:44) | 21 vs 20 Carries Hall/Allen; spätere Rotation als Quellenhypothese, MIN-Matchup vorsichtig | Absolute Carries allein kein Lead-Rollenbeweis; aktuelle Receiving-/Goal-Line-/Game-State-Usage prüfen, kein pauschaler Sit. |
| Sanders / Sampson (1:19:14–1:20:52) | Browns-Offense/QB/Committee-Skepsis der Hosts, Fannin sichere Option laut Quelle | Kompletter QB-Paarvergleich Mahomes/Sanders/Daniels; Sampson 69 % W16 Snaps nicht als zweifelsfreie Lead-Rolle lesen. |
| Bryant, McMillan, Pickens, McBride, Fannin | Vorläufiges Vertrauen überwiegend bestätigt; McBride 9 Targets trotz schwachem Ergebnis; Pickens mit starker Nutzung | Kein mechanisches TD-/Punkte-Recency-Upgrade/Downgrade; aktuelle QB/Matchup/Usage unabhängig prüfen. |
| Monangai / Walker | W16 im Erwartungsrahmen, Walker trotz Offense brauchbar | Weiterhin echte RB-Kandidaten, keine aufgrund Podcast fixierte Slot-Entscheidung. |
| Antonio Williams (51:22–55:53) | Positives W17-FLEX-/2027-Value-Quellensignal, aber begrenzte absolute Targets und Taxi | Dynasty beobachten; aktuell nicht als legaler aktiver Starter behandeln, keine Promotion/Transaktion autorisiert. |
| Tim | Lamb/Javonte Rollen-/Availability-Fragen, Concussion laut Quelle bei Lamb zu prüfen, Caleb nachvollziehbarer W16-Start, KC Concepcion skeptisch, Stevenson weiterhin Start-Kandidat | Offizielle Injury Reports und aktuelle Gegnerbank/Alternativen prüfen; Pickens/Lamb/Javonte gemeinsam DAL-abhängig; keine fixe Korrelation oder formale W17-Wahrscheinlichkeit. Detroit/NYG-Beobachtungen der Folge waren vor Kickoff. |

Ziel unverändert: +45,42 Serienvorsprung im Spiel um Platz 3, beste legale Aufstellung für das Serienergebnis bei unveränderter 2027-Reload-Strategie. Redraft-Ceiling-/Handcuff-Ratschläge der Quelle nicht mechanisch transferieren. Bei ähnlich bewerteten Kandidaten verlässlich belegte Opportunity und Availability bevorzugen, klare Punktevorteile nicht für vermeintlichen Floor aufgeben. Keine neue Modellprojektion oder unabhängige Week-17-ECR in dieser Epoche verifiziert. W16-PWF weiterhin 854 unavailable und Snap-/Stats 15/16; keine abgeleiteten neuen W17-Statistiken. Persönliches Nutzerfeedback zur Vorwoche ausstehend; echte Lock-/Availability-/Weather-/Quellenprüfung vor der nächsten konkreten Empfehlung. Keine bestätigte Starter-/AutoSub-Entscheidung, keine Sleeper-Ausführung.

## 7. Konkrete Week-17-Empfehlung, Stand 31.12.2026 (MEZ, vor Lock BAL@CIN)

**Evidenz:** FantasyPros-Konsens Full PPR (ecrData, 31.12.), Stoned Lack #622 (Nutzertranskript), Sleeper-Live-Roster/-Status (31.12.), Web-Berichte zu Injuries. Hauseigenes Projektionsmodell nicht verwendet. Offizielle Inactives, Freitags-Game-Status und Wetter sind noch offen.

**Empfohlene Starter (Zeiten MEZ):**

| Slot | Spieler (Kickoff) |
|---|---|
| QB | Patrick Mahomes (So 02:00), Shedeur Sanders (So 19:00) |
| RB | Chase Brown (Fr 02:15), Kenneth Walker III (So 02:00) |
| WR | Jakobi Meyers (Sa 22:30), Tetairoa McMillan (So 19:00) |
| TE | Trey McBride (So 22:05), Harold Fannin Jr. (So 19:00) |
| FLEX | George Pickens (So 19:00), Malik Nabers (So 19:00), Jeremiyah Love (So 22:05), Pat Bryant (Mo 02:20) |
| K | Ka'imi Fairbairn (Di 02:15) |

Gegenüber dem Sleeper-Stand vom 31.12. sind die 13 Spieler identisch; nur Meyers und Bryant zwischen WR und FLEX tauschen (vor Sa 22:30).

**AutoSubs (max. 3):** Brown → Skattebo (Lock Fr 02:15), McBride → Tyler Warren (Lock So 19:00), Mahomes → Daniels (Lock Sa 22:30).

**Begründung Grenzfälle:**
- Brown: ohne Injury-Status, volle Trainingswoche, soll spielen (PFT/CBS). Konsens RB26, fast gleich mit Skattebo RB23; hohe Expertenstreuung.
- Sanders statt Daniels: Konsens QB17 vs. QB16, praktisch gleich. Sanders als Starter bestätigt. Ein StonedLack-Host zöge Daniels sogar Mahomes vor; Konsens führt Mahomes klar (QB8).
- Love und Meyers: Konsens FLEX 53/54, StonedLack klar positiv. McConkey (52, „sit“-Tag, StonedLack skeptisch) bleibt Bank. Antonio Williams (50) ist Taxi und nicht ohne Aktivierung startbar.
- McBride: Mittwoch limitiert (Knie), Coach verharmlost; Freitag prüfen.
- Lamb (Gegner) steckt im Concussion-Protokoll. Vorsprung aus W16: 45,42.

**Nachprüfen:** Brown-Inactives (~Fr 00:45), Freitags-Reports (McBride, Love, Bryant, Lamb), Sa Inactives KC/JAX. Keine Sleeper-Ausführung durch Claude.

## 8. Vollständige Neubewertung auf Roberts Nachfrage, 31.12.2026 ca. 16:00 MEZ (vor Lock BAL@CIN)

**Anlass und Prozesskorrektur:** Robert fragte nach der vereinbarten Bauchaufstellung (Anti-Anchoring-Vergleich, [W16-Postmortem §9](2026-week-16-roster-lineup-postmortem.md)), nach Ex-ante, Abstand zu Tim und Quellenbreite. §7 stützte sich numerisch fast nur auf FantasyPros und Stoned Lack, ohne Usage-, Wetter-, Gegner- und Boundary-Vergleich, und erinnerte nicht an Roberts private Erstaufstellung. **Kein blindes Ersturteil:** Die Sleeper-Aufstellung (dieselben 13 Starter) war vor §7 und §8 bekannt, Status `owner_preference_partially_known`. Roberts Bauchaufstellung steht aus und wird separat ergänzt.

**Quellen (Capture 31.12. ca. 15:55–16:05 MEZ, W17, sofern nicht anders PPR):**

| Quelle | Typ / Stand |
|---|---|
| [FantasyPros ECR FLEX/QB](https://www.fantasypros.com/nfl/rankings/ppr-flex.php) | Konsens, 15 bzw. 18 Experten, 31.12. |
| [FantasyPros Primer, Derek Brown](https://www.fantasypros.com/2026/12/the-primer-week-17-edition-2026-fantasy-football/) | Einzelanalyse, exakte Update-Zeit unbekannt |
| [CBS, Dave Richard](https://www.cbssports.com/fantasy/football/news/fantasy-football-rankings-week-17-dave-richards-startsit-calls-prepare-you-for-your-championship-game/) und [CBS Start/Sit QB](https://www.cbssports.com/fantasy/football/news/fantasy-football-2026-week-17-start-em-sit-em/) | Einzelanalysen, Update-Zeit unbekannt |
| Yahoo, Hayden Winks: [RB](https://sports.yahoo.com/fantasy/article/fantasy-football-rankings-hayden-winks-rb-blueprint-for-week-17-215640803.html), [WR](https://sports.yahoo.com/fantasy/article/fantasy-football-rankings-hayden-winks-wr-blueprint-for-week-17-171049485.html) | Einzelranking, RB vom 30.12., Yahoo-Standard Half-PPR |
| RotoWire (Sleeper-API) und ESPN (API) | Punktprojektionen PPR, nicht exakt Ligascoring |
| Stoned Lack #622 | Nutzertranskript, überwiegend Redraft |
| [NFL-Playoff-Szenarien](https://media.nfl.com/football-information/2026/playoff-scenarios/week-17-playoff-scenarios), NWS-Stundenprognosen | Motivation, Wetter |
| Snaps/Targets W11–16 | `data-canonical/nfl` |

Hauseigenes Modell nicht verwendet.

**Boundary-Pool (RotoWire / ESPN / ECR FLEX):**

| Spieler | Projektion | ECR | Usage zuletzt (W15, W16) und Einordnung |
|---|---|---|---|
| Chase Brown | 13,8 / 13,0 | 63 (Streuung 40–92) | W14/15 82 % / 71 % Snaps, W16 inactive; CBS Start, Winks RB21, SL RB20, Primer dämpft wegen Matchup und Perine |
| Jeremiyah Love | 11,2 / 13,2 | 53 | W16 48 % Snaps, 16 Touches; CBS, FTN und SL Start, Winks RB27 |
| Jakobi Meyers | 10,6 / 10,3 | 54 | 84 % / 68 % Snaps, 5 / 4 Targets; Primer „low-end flex“, Winks WR26, CBS und SL positiv; profitiert von Ausfall Thomas (Cameron limitiert) |
| Tyler Warren | 9,9 / 9,9 | 64 | 87 % / 90 % Snaps, je 10 Targets; Primer, CBS und SL klarer Start als TE |
| Ladd McConkey | 12,7 / 10,8 | 52 | 86 % / 79 % Snaps, 4 / 6 Targets; Primer Sit, SL skeptisch, KC sehr stark gegen WR |
| Cam Skattebo | 12,5 / 9,9 | 58 | 59 % / 35 % Snaps, 7 Touches in W16; CBS Sit, SL kein NYG-RB |
| Breece Hall | 9,4 / 12,6 | 85 | 39 % / 60 % Snaps, 23 Touches in W16; Primer RB2/3, Winks RB42 |
| Sanders / Daniels | 17,8 / 16,4 gegen 17,4 / 13,2 | QB17 / QB16 | Primer: Sanders Bounce-back möglich, Daniels sehr schweres Matchup; CBS uneinig; ein SL-Host lieber Daniels |

**Gegner:** Aktuelle Starter in Summe: Robert 189,5 / 188,6, Tim 191,7 / 185,7 (RotoWire / ESPN; Tim noch mit Lamb 18,6 / 19,5, der im Concussion-Protokoll steht). Auf dem Papier ein ausgeglichenes Einzelspiel plus 45,42 Vorsprung. Folge: kein Ceiling-Zwang, bei Gleichstand verlässliches Volumen. Keine Siegchance berechnet.

**Weitere Prüfungen:** Wetter CIN, JAX, CLE, NE unkritisch (Wind bis 7 mph; für CLE eine abweichende Prognose mit Böen 20–25 mph), GB 47 % leichter Regen, Montag erneut prüfen; MIA/TB/CAR/NYJ/SF und Dachstatus nicht einzeln geprüft. Motivation: JAX und KC spielen um Seeding bzw. Playoffs. DEN ist qualifiziert und gewinnt die AFC West bereits bei KC-Niederlage; Schonung nicht gemeldet, vor SNF prüfen (Bryant).

**Ergebnis:** Dieselben 13 Starter wie in §7, Meyers auf WR und Bryant auf FLEX. Konfidenz hoch bei elf Startern, mittel bei Sanders, niedrig (etwa 55:45) bei Meyers gegen Warren. **Gegenhypothese:** Spielt Brian Thomas Jr. doch, Warren statt Meyers (Entscheidung Sa vor 22:30).

**Korrektur der AutoSubs:** Brown → **Hall** statt Skattebo (Lock Fr 02:15). Delta: Skattebo nur 35 % Snaps in W16, CBS Sit, SL-Warnung; in §7 nicht gewichtet. Knappe Absicherungsentscheidung. Unverändert: Mahomes → Daniels (Sa 22:30), McBride → Warren (So 19:00). Startet Warren auf FLEX, dann McBride → Loveland (So 22:05). Nichts davon ist als in Sleeper gesetzt bestätigt.

## 9. Roberts Bauchaufstellung und Abgleich, 31.12.2026 15:52 MEZ

Robert bestätigt im Thread, dass seine aktuelle Sleeper-Aufstellung seine Bauchaufstellung ist: QB Mahomes, Sanders; RB Chase Brown, Walker; WR McMillan, Bryant; TE McBride, Fannin; FLEX Pickens, Nabers, Meyers, Love; K Fairbairn.

**Abgleich:** 13 von 13 Startern identisch mit §8. Einziger Unterschied ist die Slot-Belegung (Assistent: Meyers WR, Bryant FLEX wegen des späteren Kickoffs). Zu AutoSubs liegt kein Owner-Urteil vor. Die Übereinstimmung ist keine unabhängige Bestätigung: Der Assistent kannte die Aufstellung vor seinem Urteil, Robert teilte die Einordnung nach der Empfehlung mit. Gründe und Konfidenz je Spieler hat Robert nicht genannt. Schwächster gemeinsamer Punkt bleibt Meyers gegen Warren.

**Nachtrag 16:06 MEZ:** Auf die Frage nach seinem Grund für Meyers nennt Robert die Stoned-Lack-Einschätzung. Quelle #622 (27:39–28:05): WR25, „gutes Play“, weniger Targets erwartet, aber verlässlich; vor Antonio Williams, Waddle, Harrison und Nico Collins. Gegenläufig in der Fragerunde (1:55:47–1:55:56): Rice und Antonio Williams vor Meyers. Kein direkter Vergleich mit Warren (TE8, „Must“). Die Quelle war in §8 bereits berücksichtigt, Entscheidung unverändert.

## 10. Neues Entscheidungskriterium „stabile Punkte“, 31.12.2026 ca. 16:10 MEZ

**Delta:** Robert nennt ausdrücklich stabile Punkte wegen des Vorsprungs (+45,42) als Ziel. Zusätzlich neue Auswertung der Wochenpunkte 2026 (`data-canonical/nfl/player-stats`, W1–16, näherungsweise nach PPR berechnet, kein offizielles Ligascoring, kleine Stichproben). Der gesamte Boundary-Pool wurde neu geprüft.

| Spieler | Spiele | Schnitt | unter 8 Punkte |
|---|---:|---:|---:|
| Tyler Warren | 13 | 10,9 | 4 |
| Jakobi Meyers, gesamt | 15 | 10,9 | 6 |
| Jakobi Meyers, mit Parker Washington aktiv | 12 | 9,2 | 6 |
| Ladd McConkey | 12 | 10,7 | 5 |
| Jaylen Waddle | 15 | 9,2 | 5 |
| Jeremiyah Love | 7 | 9,6 | 4, überwiegend mit reduzierter Rolle vor bzw. bei der Verletzung |
| Chase Brown | 14 | 13,2 | 2 |

**Reversal:** Warren statt Meyers. Meyers' starke Phase W12–14 (35 Targets) fiel in die Wochen ohne Washington; mit ihm zuletzt 5 und 4 Targets. Warren zuletzt zweimal 10 Targets bei 87 % / 90 % Snaps. Projektionen (Meyers +0,4 bis +0,7) und ECR (54 gegen 64) sprechen weiter knapp für Meyers, der Unterschied ist kleiner als der Vorteil an verlässlichem Volumen. Die Thomas-Bedingung aus §8 entfällt: maßgeblich ist Washington, nicht Thomas. Rückwechsel zu Meyers, falls Washington am Samstag ausfällt.

**Unverändert:** Love (höher projiziert, volle Rückkehrrolle erwartet) und Sanders. Daniels hatte außer dem Verletzungsspiel W13 nur einmal unter 13 Punkte und wirkt konstanter, trifft aber auf das deutlich schwerere Matchup; Sanders hat nur fünf volle Starts. Mit Warren stehen drei Starter im Spiel IND@CLE (gemeinsames Risiko, bewusst akzeptiert).

**Aufstellung:** QB Mahomes, Sanders; RB Brown, Walker; WR McMillan, Nabers; TE McBride, Fannin; FLEX Pickens, Warren, Love, Bryant; K Fairbairn. AutoSubs: Brown → Hall (Fr 02:15), Mahomes → Daniels (Sa 22:30), McBride → Loveland (So 22:05). Empfehlung des Assistenten, noch keine bestätigte Entscheidung oder Sleeper-Ausführung.

## 11. Zwischenstand Robert, 31.12.2026 16:10 MEZ

**Robert:** bevorzugt Warren vor Meyers, sofern Warrens Matchup gute Optionen bietet; endgültige Entscheidung bis Samstag offen (Meyers-Lock 22:30 MEZ). Speicherung und Merge nach `main` freigegeben. In Sleeper steht weiterhin Meyers, keine Ausführung bestätigt.

**Matchup-Prüfung Warren @ CLE:** neutral, nicht besonders leicht. CLE lässt TEs 13,2 PPR-Punkte je Spiel zu (Platz 15 der meisten, Ligaschnitt 13,1), seit W11 nur 10,8 (Platz 22; Schnitt 12,1); eigene Näherungsrechnung aus `data-canonical/nfl/player-stats`. [ESPN](https://www.espn.com/fantasy/football/story/_/id/50919810/facts-feelings-fantasy-advice-week-17) (Suchauszug, nicht im Volltext geprüft) ordnet das Matchup ebenfalls neutral ein. Zum Vergleich WAS gegen WR: 34,1 je Spiel (Platz 11, Schnitt 31,8). Das Matchup spricht also eher für Meyers, die Rolle für Warren: rund 30 % Target Share in den letzten vier Spielen mit Richardson, [NFL.com](https://www.nfl.com/news/nfl-fantasy-2026-start-em-sit-em-tight-ends-for-week-17) „Start of the Week“ (Suchauszug). Status von LB Schwesinger (CLE) in Quellen widersprüchlich, offen.

**Vorläufiges Ergebnis:** Warren knapp vor Meyers wegen Volumen und Stabilitätsziel. **Samstag vor 22:30 prüfen:** Parker Washington (Ausfall spricht für Meyers), Injury-Status Warren und Richardson, McBride.
