# CP1 — Situative Player Usage: Baseline, Feldvertrag und Replay-Gate
Datum 2026-12-02 | Issue #1780 | rein deskriptive Shared-Data-Forschung, nicht produktiv.

## Fragestellung und Evidenzgrenze
Kann zeitlich aufgelöste RB-Opportunity Rollenveränderungen besser erklären und vorhersagen als Wochenaggregate? Die Stoned-Lack-#613-Beispiele Hall/Allen und Brown/Perine sind gezielt ausgewählte Entwicklungsfälle, keine repräsentative Stichprobe oder unabhängige Prognosevalidierung. Der folgende reale Abgleich verwendet ausschließlich die im Repository gespeicherten PlayerStats und SnapCounts. Er ist kein Original-PBP-Replay und enthält keine rekonstruierte Play-Reihenfolge.

## Reproduzierbare Quellen und Baseline
Jeweils `data-source/nfl/player-stats/2026/<WW>.json` und `data-source/nfl/snap-counts/2026/<WW>.json` (zweistellige Wochen). Alle sechs gelesenen Partitionen beider Familien tragen Finalized=false. Werte sind beobachtete, revidierbare Source-Zahlen, keine neue Finalitätszertifizierung.
| Week | PlayerStats Blob | SnapCounts Blob |
|---|---|---|
| 07 | 536a795b39c21f84a9d32ebd85f11028070d592e | 05164ddb8c8738f70250cd30eeef9e1f9c5061e5 |
| 08 | 8532f63c9c4c87daff4ddd0a5bd0decdc7e0f291 | 1165f420d7164194020d9366f3536375ef166ca8 |
| 09 | f857972bc840c6898bc9669b0dfe15213146c01d | 93983ef431a783c8ae4c7f7ec70754df1beebce2 |
| 10 | ae2967bf217fe9eca39fcc82077ddf6d4390934f | 673e04bf538758bf741c5db73e330eb515e585a5 |
| 11 | 563b5e615d0034b347d0b4e57038faf5545c6bf8 | 8b88b7d7439085090eb45262ab96edb39cd811ab |
| 12 | 7763f921788ee4cc1890d469be5e092413f8ffa2 | 9628863eca79ac53aeb78cc7a64ee756ef70663c |

Filter REG, Team NYJ/CIN; GameID aus Stats.game_id, Position exakt RB für RB-Nenner. Summe von Stats.carries und Stats.targets (beide in allen beobachteten Teamzeilen ganzzahlig); keine Doppelzählung der Receptions. Snap-Join über CanonicalPlayerID und GameID; OffensePct nicht aus Opportunities geschätzt. Denominator = alle beobachteten RB-Zeilen inkl. weiterer RBs, nicht nur das jeweilige Paar. Team-Denominator enthält alle Positionen. Fehlender Spieler bleibt fehlend, nicht Null; nicht finalisierte Snap-Anteile und Stats nicht als bewiesene Vollständigkeit werten.

| Week | Team | RB Carries | RB Targets | Team Carries | Team Targets | Spieler A C/T | Spieler B C/T | A RB Opp Share | A / B Snap Share |
|---|---|---:|---:|---:|---:|---|---|---:|---|
| 7 | NYJ | 18 | 10 | 21 | 29 | Hall fehlt | Allen 17/7 | unbekannt | — / 78% |
| 8 | NYJ | 26 | 2 | 27 | 31 | Hall fehlt | Allen 21/2 | unbekannt | — / 83% |
| 9 | NYJ | 23 | 6 | 25 | 30 | Hall 15/4 | Allen 8/2 | 65,52% | 43% / 59% |
| 10 | NYJ | 19 | 5 | 23 | 40 | Hall 11/4 | Allen 8/1 | 62,50% | 58% / 48% |
| 11 | NYJ | 36 | 4 | 37 | 20 | Hall 20/3 | Allen 16/1 | 57,50% | 63% / 37% |
| 12 | NYJ | 24 | 4 | 29 | 20 | Hall 11/2 | Allen 13/2 | 46,43% | 35% / 61% |
| 7 | CIN | 18 | 5 | 20 | 28 | Brown 11/5 | Perine 4/0 | 69,57% | 75% / 23% |
| 8 | CIN | 16 | 10 | 19 | 47 | Brown 12/9 | Perine 4/1 | 80,77% | 69% / 35% |
| 9 | CIN | 20 | 3 | 24 | 28 | Brown 9/3 | Perine 11/0 | 52,17% | 63% / 40% |
| 10 | CIN | 19 | 13 | 20 | 42 | Brown 10/9 | Perine 6/4 | 59,38% | 73% / 30% |
| 11 | CIN | 12 | 12 | 14 | 40 | Brown 6/8 | Perine 6/4 | 58,33% | 59% / 50% |
| 12 | CIN | 26 | 2 | 34 | 18 | Brown 12/2 | Perine 14/0 | 50,00% | 59% / 49% |

Weitere RB-Opportunities: NYJ W7 Davis 1/3, W8 Davis 5/0; CIN W7 Brooks 3/0, W10 Brooks 3/0; übrige beobachtete RBs dieser Teams/Wochen null C/T. Snap Shares können zusammen >100% betragen (mehrere RB auf dem Feld); nicht normalisieren. Hall W9–12: Anteil stetig rückläufig 65,52→46,43 Prozent, obwohl Snaps zunächst stiegen. Absolutes Volumen 19→15→23→13 nicht monoton. Brown W8→W9 deutlicher Bruch, W10–11 partielle Erholung; W12 gleicher RB-Opp-Anteil wie Perine. Brown W12 100% der beobachteten RB-Targets (2/2), aber nur 2/18=11,11% aller Team-Targets; hohe Positionsshare bei niedrigem absolutem Volumen ist keine dominante Receiving-Rolle. Brown 14/52=26,92% aller Team-Opportunities, Hall 13/49=26,53%. In beiden Fällen reicht eine einzelne Quote nicht. Week 12 Hall 2 Targets/0 Receptions, Allen 2 Targets/1 Reception; Brown 2 Targets/1 Reception, Perine 0. Die frühere Aussage "keine Targets" für Hall aus Podcast/Postmortem muss als Source-Konflikt korrigiert werden (keine rückwirkende Änderung der historischen Akte). Hall 11/23 Rushing, Allen 13/54; Brown 12/27 und Perine 14/64. Kein Nachweis aus Wochenaggregaten für die behauptete Rotation nach Führung, Zeitpunkt der einzelnen Carries, Red-Zone-Rolle, Fitness oder Coaching-Intention.

## CP2 — vorgeschlagene, noch nicht validierte Forschungsdefinitionen
An bestehende #1077 Competitive-Opportunity-Semantik anlehnen, aber "eligible scrimmage opportunity" und "competitive game state" nicht vermischen. Source = unveränderte akzeptierte Originalbytes; separat diagnostische offiziellsimilar Carries/Targets aus PlayerStats, Differenzen explizit ausweisen, nicht erzwingen. Keine neuen produktiven Metric-IDs oder Formeln.
- Spielzugidentität: game_id + play_id, kanonischer GameID/Team-Join, numerische PlayID-Sortierung erst nach Audit. Drive = GameID + posteam + geprüfte drive-ID; fehlende oder inkonsistente Clock/Drive-Werte separat. Pre-play qtr, game_seconds_remaining, half_seconds_remaining, score_differential, wp (offensive win probability), yardline_100, down, ydstogo, goal_to_go auf Population/Nullability und tatsächliche Pre-play-Semantik prüfen. Post-score/WPA dürfen nicht zur Kategorisierung des vorherigen Plays verwendet werden. Keine implizite Reihenfolge aus Clock allein; OT separat prüfen.
- Population: play_type run/pass, bekannte two_point_attempt=0, Ausschluss von no_play/penalty-only, kneel, spike; Sack kein Target; unbekannte relevante Flags separat. Nicht jede penalty=1 annulliert den Play. Gültige Strafen und offizielle Annullierung durch Source-Flags plus Originaldesc und Boxscore-Differenzen auditieren. QB scrambles separat, keine synthetischen RB-Carries.
- Carry = eligible rush_attempt mit Rusher-ID; Target = eligible pass_attempt, sack=0, spike=0 und Receiver-ID, auch incomplete; Reception ist Ergebnis, nicht zweite Opportunity. Unbekannte Receiver-ID nicht automatisch Throwaway oder kein Target; klassifizierbare absichtliche Throwaways getrennt. Spielerjoin via SourceIDs.GSIS/kanonische Identität und Spielwoche/Team/Position aus PlayerStats bzw. historisch gültiger Source; keine Namens-Fuzzy-Joins. Vier ausgewählte IDs (siehe unten). Unbekannte Positionen und nicht zuordenbare Plays getrennt zählen, nicht still aus Nenner löschen.
- Baseline A: C, T, C+T, RB- bzw. Team-Anteile, Snap Share, absolute Volumen, getrennte Targets/Carries. Keine Gleichsetzung mit Routes.
- Kandidat B: dieselben Zähler/Nenner je Pre-play-Führung/Gleichstand/Rückstand, Q1–Q4/OT, Red Zone (yardline_100<=20), Goal Line (<=5), Third/Fourth Down, Two Minute (je Halbzeit <=120s). Kleine Nenner und Überschneidungen transparent; nicht als unabhängige Beobachtungen addieren.
- Kandidat C: "competitive-state share" Sensitivität: abs(score_differential)<=8, <=16; WP-Band 0.1–0.9 bzw. 0.2–0.8; zusätzlich Score/Clock-Alternative (ab Q4 abs(score_differential)>16 ausschließen, außerhalb Q4 nicht). Vor Auswertung festgelegt als Hypothesen, keine richtige Garbage-Time-Definition behaupten. WP-Coverage/Modelldrift auditieren. Unbekannte Context Rows nicht als nichtkompetitiv einordnen; Nenner und Missing-Counts je Variante.
- Kandidat D: pro Drive beobachtete Opportunities und Wechselmuster, Anteil Drives mit mindestens einer Opportunity (nicht On-field Drive Participation). Für echte Drive Participation müssen unabhängig On-field PlayerIDs/Snap-by-Snap Participation und deren Coverage vorliegen.
- High Value: getrennte Goal-Line Carries, Red-Zone Targets, Third/Fourth-Down Targets, Two-Minute Targets; keine zusammengesetzten Fantasiewichte vor Validierung.
- Output pro Spieler/Game/Segment: C,T,Receptions als Outcome, Team-/RB-Denominator, observed/unknown/excluded, Coverage und Source-Hash; visuelle Timeline nur aus echten Plays, inklusive Team/Drive, Pre-play Clock/Score, Opportunity-Typ, nicht aus Wochenstats interpolieren. Label "observed source rows" bis unabhängige Completeness verifiziert.

Identitäten: Hall GSIS 00-0038120 / NFLP-41d3db03060f98b629b5; Allen 00-0039794 / NFLP-cd9001a883c8120e1895; Brown 00-0038597 / NFLP-47281a0fdddeb30277b6; Perine 00-0033526 / NFLP-28061de6c2af12f5fb54. W12 Stats bestätigen IDs, keine PBP-Zuordnung behauptet.

## CP3 — Replay und Validierungsgate
2026 Originalmanifest Blob d083006342d661121357804ce6c385ca3bd8cfc2, SnapshotRevision 18, Release asset ID 823245350. GitHub-Asset-Metadaten stimmen mit Manifest überein: 12.545.296 Bytes, SHA256 25c39b2855bc4f8e7af500bbca424bbb5284941f94456c9ec81c56e0d478ffeb. Manifest meldet 31.236 Zeilen, 179 GameIDs, 372 Spalten, 0 nicht gematchte Game-Zeilen; SourceCompletenessCertified=false. Diese Zahlen wurden hier nur aus dem akzeptierten Manifest gelesen, nicht am GZIP unabhängig verifiziert. `tools/derived_data_lib/nfl_pbp_accepted_season.py` prüft Hash/Größe, streamt Original-CSV und projiziert benötigte Produktionsfelder; die aktuelle kompakte Projektion garantiert keine Score-/WP-/Half-Clock-Spalten. Keine Modifikation des Produktionsreaders für Forschung. `tools/nfl_game_detail_preview.py` unterstützt lokalen Originalasset-Pfad und erwarteten Hash.

Auf einer Umgebung mit Checkout und authentifiziertem Releasezugriff (oder lokal bereitgestelltem identischen Asset):
```bash
gh release download nfl-pbp-source-2026-25c39b2855bc --repo Lolindhir/fantasy-app --pattern play_by_play_2026.csv.gz --dir /tmp/pbp-1780
sha256sum /tmp/pbp-1780/play_by_play_2026.csv.gz
python3 tools/nfl_game_detail_preview.py --season 2026 --game-id 2026_12_NYJ_MIA --pbp-csv-gz /tmp/pbp-1780/play_by_play_2026.csv.gz --expected-sha256 25c39b2855bc4f8e7af500bbca424bbb5284941f94456c9ec81c56e0d478ffeb --summary
python3 tools/nfl_game_detail_preview.py --season 2026 --game-id 2026_12_NO_CIN --pbp-csv-gz /tmp/pbp-1780/play_by_play_2026.csv.gz --expected-sha256 25c39b2855bc4f8e7af500bbca424bbb5284941f94456c9ec81c56e0d478ffeb --summary
```
Diese vorhandene Preview allein ist nicht das neue Player-Timeline-Audit. Danach read-only Originalheader prüfen, Feld-Audit und Player-Opportunity-Rekonstruktion als separate Research-CLI implementieren; Validierung auch auf abweichenden Penalty-/OT-/Throwaway-Fällen. Team-/RB-Zähler gegen oben dokumentierten PlayerStats-Stand abgleichen; Abweichungen per Play-Kategorie, nicht ungeprüft entfernen. Positive/negative Kontrollen: nach festem Kriterium aus gleichen Wochen eindeutige Lead-RB-Rolle (>=75% beobachtete RB-Opps) und Spiel mit klarer Führung/Blowout (anhand Pre-play Score/Clock), Auswahl erst mit verfügbarem Original. Hall/Allen und Brown/Perine Hypothesen nicht nachträglich als bestätigt deklarieren.

## CP4 — vorläufiger Validierungsplan (noch nicht ausgeführt)
Population 2024–2025 REG RB-Team-Games mit beobachteten PlayerStats und PBP, danach W1–12 2026 als zusätzliche retrospektive Transferdiagnostik, W7–12 bekannte Fälle explizit Entwicklung, kein unabhängiger Test. 2024 Entwicklungs-/Definitionsteil, 2025 zeitlich vorgelagerte Training-/spätere Test-Cutoffs mit innerhalb des jeweiligen Cutoffs verfügbaren Daten (keine endgültigen Source-Revisionen als historisch verfügbare Pre-lock-Evidenz ausgeben). Freeze der Definitions-/Modellwahl vor künftigen 2026 Games als optionaler echter prospektiver Test. Ziel: nächste tatsächlich gespielte Teamwoche (Bye überspringen, Spieler-Teamwechsel/Injury-/Inactive separat, nicht als role=0 imputieren), tatsächliche C/T/Share; all-player Availability separat von participation-conditional Rollenprognose. Baselines letztes Spiel, rollierende 3/5 Spiele ratio-of-sums, einfache Modelle mit Snap-Share und Teamvolumen; Vergleich um situative/Drive-Features erweitert, gleiche Population, Missingness, Training/Inference-Features und Splits. MAE/Bias für C,T,Share und optional Rollenwechsel-Klassifikation; gruppierte Unsicherheit (Team/Spieler/Week), Mindestnenner, Coverage, Ablation, Sensitivität und negative Resultate. Keine Modellaktivierung oder Fantasy-Empfehlung. Finalisierung der Methodik nach Feld-Audit, vor empirischem Test, mit separatem datiertem Protokoll.

## Blocker und nächster Schritt
Container-DNS-Auflösung für github.com und api.github.com fehlgeschlagen (curl exit 6); GitHub-Connector liefert JSON-/UTF8-Text, keine binären Release-GZIPs. Release-Metadaten sind lesbar, Originalbytes wurden nicht geladen. Keine echte Timeline, keine Feld-Nullability, keine PBP-Regression/Backtest verifiziert. Kein neuer Workflow, kein neuer Fetcher, kein zweiter Store, kein produktiver Contract/Writer oder V4-C geändert. Nächster konkreter Checkpoint: lokales identisches Releaseasset bzw. Checkout mit Zugriff bereitstellen, obige Preview plus feldgenauen Research-Replay und Tests durchführen. Rückbau dieses Checkpoints: ausschließlich Forschungsreport revertieren.
