# Empirischer Deep Dive: Fantasy-Produktion mit und ohne Touchdown-Punkte

**Datum:** 29.12.2026 · **Status:** explorative Research-Evidenz, keine unabhängige Modellabnahme  
**Bezug:** #1451 (Forecast Research), #1785 (Player Rating), #2065 (PlayerPerformance, ADR-125, PP3.4)  
**Untersuchter Repository-Stand:** [876eb3f2fcc76eabd3a8dd8fdacec95e29bb1246](https://github.com/Lolindhir/fantasy-app/tree/876eb3f2fcc76eabd3a8dd8fdacec95e29bb1246). Dieser Bericht archiviert die tatsächlich im Chat ausgeführte read-only Analyse; kein neuer Replay in diesem Archivierungsschritt. Transiente Analyseberechnung im Connector/V8, kein persistierter Runner und kein vollständiges Input-Manifest mit allen Blob-SHAs verfügbar. Der gepinnte Git-Baum und die folgenden Methoden/Populationen sind Rekonstruktionsanker, aber kein Nachweis eines unabhängigen Replays.

## 1. Fragestellung und Kurzfazit

- Wie viel Fantasy-Produktion entfällt auf direkte Touchdown-Scoring-Punkte? Wie verändern sich Positionsrankings, wenn man diese Punkte abzieht?
- Welche Komponenten sind zeitlich stabiler; reagieren außergewöhnlich hohe/niedrige TD-Anteile in der Folgesaison mit Regression zur Mitte?
- Hilft die Aufschlüsselung als Feature für Prognosen der vollständigen Fantasy-Punkte?

**Ergebnis:** Non-TD PPG ist in den untersuchten Saisonübergängen bei allen vier Positionen etwas stabiler als Total PPG und insbesondere bei RB/WR/TE wesentlich stabiler als TD PPG. Extrem hohe/niedrige TD-Anteile nähern sich im Folgesaisonmittel an. Das ist eine wertvolle deskriptive Zusatzperspektive, kein Nachweis von Glück, Talent oder einem tatsächlichen Floor. Simple getrennte Feature-Modelle verbessern die MAE gegenüber identisch kalibrierten Total-Modellen im gepoolten Test nur geringfügig (0,6–1,8 %, je Horizont). Keine Änderung am produktiven Forecast-, Salary-, Ranking- oder Rating-Modell empfohlen allein aufgrund dieses Befunds.

## 2. Source, Methode, Coverage

- Scoring: `data-canonical/leagues/nfl-reise/seasons/2026/league.json` (ScoringSettings); 2024/25/26 Settings sind identisch; für ältere Jahre als festes 2026-Vergleichsprofil rückgerechnet, nicht historische Existenz einer Fantasy-Liga behauptet. PWF-Vergleichs-SettingsHash: `sha256:1495de25c56dd51836665d2643ee066a954c3c8941efb6ce518b83e71f137300`.
- Kanonische Partitionen: `data-canonical/nfl/player-stats/<season>/<week>.json`, `snap-counts`, `special-teams-fumble-events`; `data-canonical/nfl/game-finality/<season>.json`. Alle REG-Wochen mit finalen NFL-Spielen, vorhandener Stat-/Snap-Teamabdeckung, historischen finalisierten Partitionen; 2026 nur W1–15. W16 final laut Game-Finality, aber kombinierte Stat-/Snap-Abdeckung hat Lücken NYG und DET; ausgeschlossen (nicht Null). 2016–19 historische Franchise-Aliase OAK→LV, 2016 SD→LAC gemäß kanonischem NFL-Teamvertrag (nfl-source-data.yaml).
- Identität: CanonicalPlayerID, Redirects einschließlich ReviewedMergeReceipts gemäß gepinntem `data-canonical/nfl/identities/redirects.json`; Position aus contemporaneous Stat-Record, sonst Snap-Record; ausschließlich QB/RB/WR/TE, keine K/IDP/DST-Populationsbewertung. Saisonaggregate für eindeutige Spieler-Position; 56 Player-Season-Position-Gruppen mit mehrdeutiger Saisonposition aus diesem Teil ausgeschlossen. Keine Name-only-Joins.
- Research-Ausführung: aktive Gewichte und STAT_MAP aus `tools/historical_fantasy_scoring.py` ausgelesen; der individuelle Scorer einschließlich ST-Fumble-Events in einem temporären JS-Replay nachgebildet. Keine neue produktive Scoring-Logik. Team-Defense-Keys ausgeschlossen, offensives FF/FUM_REC nicht angerechnet wie im zentralen Scorer. Snap-only mit belegten OffenseSnaps ohne Stat-Zeile als 0 (bekannte Null), nicht als fehlende Spiele. Qualifikation: OffenseSnaps > 0 oder nichtnuller Gesamt-Score (auch negativer und ST-only Score); 10 score-bearing Zeilen ohne zugeordneten Snap-Record. Kein Ergebnis für unaufgelöste widersprüchliche Evidenz; keine Duplicates/ambiguous ST records in der betrachteten Population festgestellt. Kein vollständiger Replay des neuen PlayerPerformance-Evidence-Adapters.
- TD Points = Summe der sechs aktiven direkt TD-bezogenen individuellen Beiträge (pass_td, rush_td, rec_td, fum_rec_td, def_td, st_td). 4 Punkte Passing; 6 Punkte übrige TD-Arten unter diesem Profil. Non-TD = Total minus TD; Yardage, Receptions, Turnover-Abzüge, 2pt conversions bleiben erhalten. Keine direkte TD-Bonus-Kategorie im verwendeten Profil aktiv; für andere Profile sind zentral gemappte Beiträge maßgeblich. TD Share = TD / Total nur wenn Total > 0, kein Clamping. Rates auf identischer Spielmenge, keine Requalifikation nach TD-Abzug. Rundung der Wochenpunkte auf Cent (hier feste Gewichte); Aggregationen mit ungerundeten daraus berechneten Raten.
- Kontrollrechnung: W1/W8/W15 in jedem der Jahre 2024–26, nur gemeinsame CanonicalPlayerIDs mit finalem PWF Actual: 3.318 von 3.318 gleiche Gesamtpunkte (Toleranz 0,001), keine Differenz. Nicht vollständige Scoring-Parität aller Wochen oder aller PlayerPerformance-Views.

| Saison | REG-Wochen | Fantasy-relevante Spielerwochen |
|---|---:|---:|
| 2016 | 17 | 5.804 |
| 2017 | 17 | 5.866 |
| 2018 | 17 | 5.876 |
| 2019 | 17 | 5.838 |
| 2020 | 17 | 6.107 |
| 2021 | 18 | 6.496 |
| 2022 | 18 | 6.430 |
| 2023 | 18 | 6.491 |
| 2024 | 18 | 6.488 |
| 2025 | 18 | 6.464 |
| 2026 (W1–15) | 15 | 5.371 |
| **Gesamt** | **190** | **67.231** |

QB 6.932; RB 15.813; WR 27.490; TE 16.996. 7.793 bekannte Snap-only-Spielerwochen; 6.670 eindeutige Spieler-Saison-Profile. Keine Aussage über Vollständigkeit von NFL-Kader-Opportunity-Nennern allein aus diesen Snap-/Stats-Daten.

## 3. Deskriptive historische Produktion (2016–25)

Jede Saison je Position Top 24 nach Total PPG, mindestens 8 qualifizierte Spiele, jeweils 240 Player-Seasons pro Position. TD-Anteil = aggregierte TD-Punkte / aggregierte Gesamtpunkte über die Gruppe; PPG-Säulen = gleich gewichteter Durchschnitt der Spieler-Saison-Raten (nicht dieselbe Gewichtung). Rankings auf ungerundeten Raten.

| POS | Total PPG | Non-TD PPG | TD PPG | TD-Anteil | Anteil Top 24 auch Non-TD Top 24 | mittlere absolute Rangverschiebung |
|---|---:|---:|---:|---:|---:|---:|
| QB | 18,54 | 10,75 | 7,79 | 42,1 % | 94,2 % | 3,3 |
| RB | 16,10 | 11,93 | 4,17 | 25,8 % | 89,2 % | 3,6 |
| WR | 16,38 | 13,24 | 3,14 | 19,1 % | 87,1 % | 3,8 |
| TE | 10,36 | 8,33 | 2,02 | 19,5 % | 91,7 % | 2,8 |

Tatsächliche Wochenvariation innerhalb dieser Top-24-Saisons (arithmetisches Mittel der spieler-/saisoninternen Populations-Standardabweichungen; kein prognostischer Floor):

| POS | Spielerwochen | Anteil ohne TD-Punkte | PPG in TD-freien Spielen | PPG in TD-Spielen | SD Total | SD Non-TD | SD TD |
|---|---:|---:|---:|---:|---:|---:|---:|
| QB | 3533 | 13,0 % | 7,75 | 20,28 | 7,03 | 3,44 | 4,74 |
| RB | 3518 | 49,8 % | 10,19 | 22,00 | 7,90 | 4,93 | 4,58 |
| WR | 3592 | 58,1 % | 11,43 | 23,24 | 8,36 | 6,02 | 3,92 |
| TE | 3487 | 71,4 % | 7,39 | 17,78 | 6,40 | 4,57 | 3,15 |

Non-TD PPG über sämtliche qualifizierten Spiele ist ausdrücklich nicht dasselbe wie PPG nur in Spielen ohne TD (bedingte Stichprobe).

## 4. Persistenz und Regression zur Mitte

Paare 2016→2017 bis 2024→2025, mindestens 8 fantasy-relevante Spiele in beiden Saisons, gleichbleibende Position. Pearson r, gepoolte Positionspaare ohne Kausalinterpretation.

| POS | Paare | Total→Total | Non-TD→Non-TD | TD→TD | Non-TD→Total | TD→Total | TD Share→Share |
|---|---:|---:|---:|---:|---:|---:|---:|
| QB | 230 | .438 | .450 | .399 | .427 | .395 | .202 |
| RB | 569 | .706 | .719 | .514 | .704 | .588 | .180 |
| WR | 1026 | .781 | .791 | .527 | .782 | .616 | .052 |
| TE | 647 | .786 | .797 | .529 | .789 | .604 | .193 |

2.472 Paare. Share-Korrelation nur bei positivem Total in beiden Saisons. Die Verbesserung der Stabilität von Non-TD gegenüber Total ist klein; beide Teilkomponenten besitzen Signal. Die Korrelationen sind nicht direkt ein Forecast-Fehlermaß. Insbesondere WR-Share ist in dieser bedingten Stichprobe sehr wenig persistent.

Extreme: pro Ausgangssaison 2016–24 je Position unter den Top 24 (>=8 Spiele) jeweils sechs niedrigste/höchste TD-Anteile, dann nur nachfolgende Saisons mit >=8 Spielen. Anteil hier ungewichteter Mittelwert der Player-Season-Anteile.

| POS | Low n | Low Share vorher→nachher | High n | High Share vorher→nachher |
|---|---:|---|---:|---|
| QB | 41 | 36,1→40,1 % | 48 | 46,9→43,0 % |
| RB | 46 | 17,0→21,6 % | 50 | 34,6→24,7 % |
| WR | 51 | 12,5→15,8 % | 50 | 26,4→18,7 % |
| TE | 43 | 9,4→15,4 % | 51 | 30,3→19,7 % |

| POS | Gruppe | Total PPG vorher→nachher | Non-TD PPG vorher→nachher | TD PPG vorher→nachher |
|---|---|---|---|---|
| QB | low | 17,47→17,84 | 11,16→10,58 | 6,31→7,26 |
| QB | high | 20,42→18,51 | 10,82→10,47 | 9,60→8,05 |
| RB | low | 15,22→14,31 | 12,61→11,06 | 2,61→3,25 |
| RB | high | 16,87→13,90 | 11,06→10,23 | 5,81→3,67 |
| WR | low | 15,81→14,35 | 13,82→11,99 | 1,99→2,36 |
| WR | high | 16,89→15,22 | 12,44→12,33 | 4,45→2,89 |
| TE | low | 10,02→9,30 | 9,04→7,78 | 0,98→1,52 |
| TE | high | 9,80→7,84 | 6,84→6,16 | 2,96→1,68 |

Extreme Auswahl erzeugt erwartbare Regression zur Mitte; kein Nachweis individueller TD-Über-/Unterperformance. Niedriger TD-Share garantiert keine Steigerung der Gesamtpunkte (in drei der vier Low-Gruppen gingen diese im Mittel zurück).

### Illustrative historische Fälle (gezielt nach Komponentenveränderung gewählt; keine repräsentative Stichprobe)

| Spieler | Saisonübergang | Total PPG vorher→nachher | Non-TD PPG vorher→nachher | TD PPG vorher→nachher |
|---|---|---|---|---|
| Aaron Rodgers | 2019→20 | 17,65→24,27 | 10,77→11,14 | 6,88→13,13 |
| Austin Ekeler | 2020→21 | 16,53→21,49 | 14,73→13,99 | 1,80→7,50 |
| Christian McCaffrey | 2022→23 | 20,96→24,46 | 16,14→16,58 | 4,82→7,88 |
| Davante Adams | 2020→21 | 25,60→21,52 | 17,89→17,39 | 7,71→4,13 |
| Tyreek Hill | 2020→21 | 21,93→17,44 | 15,13→14,26 | 6,80→3,18 |
| Trey McBride | 2024→25 | 15,61→18,58 | 14,11→14,70 | 1,50→3,88 |
| Jake Ferguson | 2024→25 | 7,46→11,06 | 7,46→8,24 | 0,00→2,82 |
| Jimmy Graham | 2017→18 | 10,69→8,16 | 6,94→7,41 | 3,75→0,75 |

## 5. 2026 W1–15: reale Rangverschiebungen (Research-Ranking)

Mindestens 8 qualifizierte Spiele; 31 QB, 78 RB, 151 WR, 101 TE. Rang in dieser Population je Position nach Total PPG bzw. Non-TD PPG; keine produktive Ranking-/Salary-Definition, nicht die endgültige Saison 2026.

| POS | Spieler | Spiele | PPG | Non-TD PPG | TD Share | Rang Total→Non-TD |
|---|---|---:|---:|---:|---:|---|
| QB | Josh Allen | 14 | 24,43 | 12,43 | 49,1 % | 1→3 |
| QB | Brock Purdy | 13 | 23,27 | 12,50 | 46,3 % | 2→2 |
| QB | Caleb Williams | 11 | 20,69 | 12,51 | 39,6 % | 6→1 |
| QB | Jayden Daniels | 12 | 16,16 | 10,83 | 33,0 % | 16→9 |
| QB | Deshaun Watson | 10 | 16,07 | 11,67 | 27,4 % | 17→4 |
| QB | Jacoby Brissett | 13 | 14,54 | 9,46 | 34,9 % | 23→18 |
| RB | Jahmyr Gibbs | 13 | 29,47 | 19,78 | 32,9 % | 1→1 |
| RB | Chuba Hubbard | 14 | 23,54 | 15,39 | 34,6 % | 2→2 |
| RB | Kenneth Walker III | 11 | 22,79 | 15,15 | 33,5 % | 3→3 |
| RB | Christian McCaffrey | 14 | 22,35 | 15,06 | 32,6 % | 4→5 |
| RB | Bijan Robinson | 14 | 18,94 | 15,08 | 20,4 % | 5→4 |
| RB | Ashton Jeanty | 14 | 16,17 | 13,60 | 15,9 % | 11→6 |
| RB | Jaylen Warren | 14 | 13,31 | 12,03 | 9,7 % | 19→10 |
| RB | Chase Brown | 14 | 13,19 | 11,48 | 13,0 % | 20→12 |
| RB | Dylan Sampson | 8 | 9,95 | 9,20 | 7,5 % | 34→25 |
| RB | D'Andre Swift | 13 | 16,53 | 10,53 | 36,3 % | 10→15 |
| RB | Derrick Henry | 14 | 15,14 | 9,14 | 39,6 % | 15→26 |
| RB | Kyle Monangai | 9 | 12,66 | 7,99 | 36,9 % | 21→32 |
| WR | Jaxon Smith-Njigba | 14 | 25,34 | 18,91 | 25,4 % | 1→1 |
| WR | CeeDee Lamb | 14 | 21,26 | 16,97 | 20,2 % | 2→2 |
| WR | Ja'Marr Chase | 14 | 19,69 | 16,26 | 17,4 % | 3→3 |
| WR | Chris Olave | 14 | 16,81 | 15,10 | 10,2 % | 10→4 |
| WR | Justin Jefferson | 13 | 16,64 | 13,87 | 16,6 % | 11→6 |
| WR | Michael Wilson | 9 | 13,41 | 12,08 | 9,9 % | 24→17 |
| WR | Christian Watson | 14 | 18,20 | 13,49 | 25,9 % | 5→11 |
| TE | Brock Bowers | 10 | 17,83 | 14,23 | 20,2 % | 1→1 |
| TE | Trey McBride | 14 | 16,54 | 13,54 | 18,1 % | 2→2 |
| TE | Isaiah Likely | 14 | 14,81 | 10,95 | 26,0 % | 3→3 |
| TE | Harold Fannin Jr. | 14 | 12,52 | 10,38 | 17,1 % | 6→5 |
| TE | Michael Mayer | 14 | 8,20 | 7,34 | 10,5 % | 20→12 |
| TE | Pat Freiermuth | 14 | 9,43 | 6,43 | 31,8 % | 10→20 |

Deskriptive Hinweise, keine alleinige Trade-Empfehlung: Gibbs/Smith-Njigba bleiben auch ohne TDs Spitzenproduzenten; Jeanty, Warren, Olave, Daniels und Sampson zeigen ein stärkeres relatives Non-TD-Profil. TD-starke Rollen (z. B. Henry) bleiben wertvoll, kein pauschaler Abzug im Rating.

### Opportunity-Nenner: zusätzliche 2026-Teiluntersuchung

Weekly Rosters allein enthalten bei auf Bye fehlenden Zeilen keine ausreichende Evidenz für einen sicheren Nenner. Deshalb zusätzlich bestehendes `data-derived/nfl-player-availability/2026.json` als Bye-/Kaderstatus-Witness (nicht PlayerPerformance), geprüft gegen finale Spiel-IDs/Team. 362 Profile (361 mit >=8 Spielen plus Puka Nacua als gezielte Ausnahme); 356 mit in dieser Diagnostic-Regel vollständig bestimmtem Nenner, 6 unbekannt. Opportunity: finales gültiges Spiel, belegte Teilnahme oder ACT/INA/RES/PUP; explizite Bye/Cancelled-Evidenz ausgeschlossen; dokumentierte Non-Roster-Fälle DEV/CUT/RET mit Played=false und not-on-active-roster ausgeschlossen, sonst unbekannt. Keine eigenständige Rekonstruktion des gesamten Availability-Vertrags oder aller historischen Opportunity-Nenner.

| Spieler | Fantasy-Spiele | Opportunities | Non-TD PPG | Non-TD Potential PPG |
|---|---:|---:|---:|---:|
| Ashton Jeanty | 14 | 14 | 13,60 | 13,60 |
| Puka Nacua | 7 | 14 | 20,51 | 10,26 |
| Brock Bowers | 10 | 14 | 14,23 | 10,16 |
| D'Andre Swift | 13 | 14 | 10,53 | 9,78 |
| Dylan Sampson | 8 | 14 | 9,20 | 5,26 |
| Kyle Monangai | 9 | 14 | 7,99 | 5,14 |

## 6. Explorative Forecast-Tests

Ziel immer Total Points inklusive TDs; keine Änderung produktiver Modelle. Je Position lineare OLS-Modelle mit Intercept; geschätzt auf allen früheren Zieljahren, rolling expanding window, Testjahre 2022–25. (A) rohe historische Total PPG als unkalibrierte Vergleichsbaseline; (B) OLS Total PPG allein; (C) OLS Non-TD PPG allein; (D) OLS mit getrennten Non-TD PPG und TD PPG als Features zur Vorhersage des Total-Ziels. D ist **kein** separat geschätztes TD-Outcome-Modell oder gemeinsame Verteilungsprognose. Kein Tuning gegen den formell eingefrorenen #1451 Holdout; historischer explorativer Zeit-Split ist kein neuer unabhängiger prospektiver Holdout.

- Saisonprognose: vorherige abgeschlossene Saison → folgende abgeschlossene Saison, >=8 qualifizierte Spiele in beiden, gleiche Position. Frühestes Zieljahr 2017.
- Halbsaison: W1–9 → W10–Ende, mindestens 4 qualifizierte Spiele in beiden Teilen; innerhalb gleicher Saison/Position. Frühestes Zieljahr 2016.
- Nächstes qualifiziertes Spiel: bisherige Saisonwerte aus mindestens 4 früheren qualifizierten Spielen; tatsächlicher Score des nächsten qualifizierten Spiels (bedingt auf beobachtete Fantasy-Relevanz, nicht nächste Kalenderwoche und keine p(play)-Prognose). Frühestes Zieljahr 2016. Trainingssaisons früher als jeweiliges Testjahr. Keine Target-Week-Features.

MAE (Punkte; kleiner besser; Rundung auf 3 Dezimalstellen):

| Horizont | POS | Test n | A Raw | B Total | C Non-TD | D Separated |
|---|---|---:|---:|---:|---:|---:|
| Folgesaison | QB | 109 | 3,180 | 2,765 | 2,726 | 2,742 |
| Folgesaison | RB | 254 | 3,223 | 3,142 | 3,116 | 3,121 |
| Folgesaison | WR | 478 | 2,775 | 2,688 | 2,656 | 2,665 |
| Folgesaison | TE | 310 | 1,910 | 1,891 | 1,913 | 1,897 |
| Zweite Saisonhälfte | QB | 114 | 3,581 | 3,274 | 3,359 | 3,304 |
| Zweite Saisonhälfte | RB | 325 | 3,048 | 2,947 | 2,831 | 2,835 |
| Zweite Saisonhälfte | WR | 571 | 2,747 | 2,704 | 2,700 | 2,682 |
| Zweite Saisonhälfte | TE | 362 | 1,856 | 1,820 | 1,777 | 1,769 |
| Nächstes Spiel | QB | 1544 | 6,219 | 6,177 | 6,263 | 6,180 |
| Nächstes Spiel | RB | 3876 | 4,816 | 4,927 | 4,863 | 4,873 |
| Nächstes Spiel | WR | 7056 | 4,478 | 4,560 | 4,553 | 4,544 |
| Nächstes Spiel | TE | 4454 | 3,113 | 3,229 | 3,208 | 3,204 |

RMSE B→D, pro Horizont/Position:
- Folgesaison: QB 3,308→3,320; RB 3,908→3,879; WR 3,336→3,304; TE 2,427→2,422.
- Zweite Hälfte: QB 4,273→4,299; RB 3,641→3,559; WR 3,464→3,461; TE 2,497→2,447.
- Nächstes Spiel: QB 7,794→7,791; RB 6,516→6,457; WR 6,207→6,189; TE 4,720→4,674.

Bias (Prediction minus Actual), B→D:
- Folgesaison: QB +0,337→+0,361; RB +0,241→+0,231; WR +0,543→+0,547; TE +0,095→+0,143.
- Zweite Hälfte: QB +0,240→+0,241; RB +0,173→+0,110; WR +0,106→+0,112; TE −0,051→−0,037.
- Nächstes Spiel: QB −0,246→−0,251; RB +0,208→+0,153; WR +0,051→+0,049; TE −0,150→−0,102.

Gepoolt, Fall-gewichtete MAE und Differenz D minus B. 1.500 Player-ID-geclusterte Bootstrap-Replikationen, deterministischer Seed 1234567 (32-bit LCG), Resampling fester gepaarter Out-of-sample-Absolutfehler, nicht erneutes Modellfit je Resample; approximative 95%-Perzentilintervalle, keine zusätzliche Saisonclusterung.

| Horizont | n | Player-Cluster | B MAE | D MAE | Δ MAE | 95%-Intervall Δ | Verbesserung |
|---|---:|---:|---:|---:|---:|---|---:|
| Folgesaison | 1151 | 502 | 2,581 | 2,566 | −0,015 | [−0,030; 0,000] | 0,6 % |
| Zweite Hälfte | 1372 | 634 | 2,576 | 2,529 | −0,047 | [−0,069; −0,023] | 1,8 % |
| Nächstes Spiel | 16930 | 813 | 4,441 | 4,416 | −0,025 | [−0,034; −0,016] | 0,6 % |

Positionsbezogene Δ MAE (95%-Intervall):

| POS | Folgesaison | Zweite Hälfte | Nächstes Spiel |
|---|---|---|---|
| QB | −.023 [−.082,.031] | +.030 [−.002,.061] | +.002 [−.008,.012] |
| RB | −.021 [−.055,.009] | −.112 [−.178,−.047] | −.053 [−.075,−.033] |
| WR | −.023 [−.040,−.004] | −.022 [−.054,.010] | −.016 [−.028,−.004] |
| TE | +.006 [−.026,.037] | −.051 [−.083,−.020] | −.025 [−.044,−.005] |

Ergänzend Korrelation der gleichen Komponenten W1–9 vs W10–Ende (2016–25, >=4 Spiele pro Hälfte): QB n=289 Total .525 / Non-TD .493 / TD .466; RB n=787 .750/.775/.511; WR n=1374 .782/.801/.470; TE n=853 .810/.832/.428.

**Interpretation:** leichte Verbesserungen gegenüber B, vor allem RB/TE im Halbsaisonhorizont. Kein dominantes Modell: C teils besser als D, und die unkalibrierte Baseline A weist bei RB/WR/TE in der nächsten-Spiel-MAE geringeren Fehler als B und D auf (andere Loss-Funktion als OLS-Training). Kein Vergleich gegen produktives V4-C, keine Intervall-/Joint-Calibration oder Team-/Matchup-Validierung. Kein Signifikanz-/Überlegenheitsanspruch jenseits der beschriebenen explorativen Stichprobe.

## 7. Empfehlungen und Grenzen

1. **Observed facts (#2065 PP3.4):** TD Points, Non-TD Points, beide PPG und Potential PPG, TD Share additiv und zentral aus scorer Contributions; gleiche qualifizierte Spiel-/Opportunity-Mengen, bekannte/fehlende Evidenz differenzieren; vorhandene Score-/Ranking-/Salary-/Participation-Semantik nicht ändern. Kein neues Produkt/Scorer. Die aktuelle V2-Freigabe/Sequenz und Gates in #2065 sind maßgeblich.
2. **Player Rating (#1785):** deskriptive TD-Abhängigkeit, TD-freie Produktion, positionsbezogene Ränge und historische Verteilung als Kandidaten für CP2-B / Form/Floor/Ceiling-Analyse; Non-TD PPG ist kein tatsächlicher Floor, kein Talentmaß und keine automatische TD-Strafe. Rollensicherheit, Red-Zone-/Goal-Line-Usage und Opportunity-Quality gesondert untersuchen. Nicht mehrfach dieselben Signale in Grades gewichten.
3. **Projection Research (#1451/#697):** später echten vollständigen Zielscore gegen produktive Baseline plus naive Benchmarks testen, insbesondere getrennte TD-/Non-TD-Outcome-Modelle, ggf. rollen-/opportunitybezogene TD-Erwartung und Shrinkage. QB Passing- und Rushing-TDs ggf. separat. `TD-normalized PPG` (beobachtete Non-TD PPG + modellbasierte erwartbare TD PPG) ist eine optionale noch unvalidierte Hypothese, kein Fakt und kein beschlossener Rating-/Salary-Input; Kontext, Verteilung/Kovarianz und einmalige Availability-Komposition prüfen. Bestehende Roadmap, Holdout-/Restart-Gates und Modell-Owner unverändert.
4. App/Management: spätere Player Overview mit Total/Non-TD PPG, Potential PPG, Positionsrankings und TD Share; ergänzendes Signal bei Trades/Buy-Low/Sell-High, keine isolierte Handlungsempfehlung. Keine UI-Freigabe durch diesen Bericht.

**Limitationen:** Retrospektive, möglicherweise revidierte Source-Facts sind kein belegter damaliger Vor-Kickoff-Informationsstand. Bedingung auf ausreichende Teilnahme in beiden Zeitfenstern unterrepräsentiert Karriereende, Verletzung, Nonparticipation und Rollenverlust. QB-Statistik enthält auch kurze Einsätze. Historische Opportunity-PPG-Rekonstruktion aller elf Jahre, vollständiger PWF-/PlayerPerformance-Adapter-Replay, versionierter CLI-Runner und vollumfängliche Quellen-/Coverage-Manifeste fehlen; die Stichproben-Parität ist kein vollständiger Product-Gate. Keine Red-Zone-/Goal-Line-Features, Alters-, Team- oder Rollenadjustierung, kein nachgewiesener kausaler Effekt. Bootstrap konditional auf vorhandene Testfälle/fits; keine verschachtelte Modellfit- oder Jahrgangsunsicherheit. 2026 ist unvollständig (W16 ausgeschlossen) und nicht in den abgeschlossenen Saison-/Forecast-Holdouts. Keine neue produktive Umsetzung, dauerhafte Modellentscheidung, Vertragsänderung, Workflow, Writer oder Consumer-Aktivierung autorisiert oder ausgeführt.
