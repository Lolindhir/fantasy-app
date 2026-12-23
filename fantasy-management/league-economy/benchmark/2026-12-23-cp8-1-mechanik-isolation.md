# CP8.1 – Mechanik-Isolation (Issue #1344)

Stand: 23.12.2026 · Forschungsstand, keine Ligaregel · Skript `cp8_mechanics.mjs`, Auswertung `cp8_mechanics_aggregate.py`

## Frage

Welche einzelne Stellschraube erzeugt die Wirkung, die frühere Checkpoints dem Gesamtsystem „A/B/C" zugeschrieben haben?
Gemessen wird gegen die Ziele aus dem Nordstern: Ist ein Startvorteil angreifbar, lohnt sich besseres Management dauerhaft, bleiben Kader stabil.

## Methode

- Eingefrorener CP7e-Entscheidungskern und CP6r-Kern, per Git-Blob-SHA geladen und über eindeutige Anker in **eine** konfigurierbare Regel überführt (17 Varianten).
- Je Variante und Seed drei gepaarte Welten wie in CP7f: Kontrolle (alle Teams durchschnittlich), Tausch (Startkader des stärksten und schwächsten Teams getauscht), Skill (schwächstes Startteam trifft bessere Draft- und Kaderentscheidungen).
- 10 Jahre, Seeds 11, 29, 47, 83, 101 (vorab im Execution Contract festgelegt). Gepaarte Karrieren über `careerHash` je Jahr geprüft.
- Reproduktion: Variante `A` reproduziert CP7f Seed 11 System A in allen zehn Jahren exakt (Startprämie und Skill-Delta).
- Robust heißt: gleiches Vorzeichen gegenüber `A` in mindestens 4 von 5 Seeds. Unter 2 Indexpunkten gilt als gleichwertig.
- Salary verwendet keine Predictions und keine Player Ratings (nur abgeschlossene Leistung, Position, Draftposition).

Kennzahlen: **Startprämie** = Vorteil, der allein vom besseren Startkader kommt (Indexpunkte im Startindex der 13 Starter, Mittel aus beiden Richtungen). **Skill-Delta** = Gewinn des schwächsten Teams durch bessere Entscheidungen. Blöcke Jahr 1–5 und 6–10.

## Ergebnis (Mittel über 5 Seeds, alle 255 Welten legal)

| Variante | Startprämie J1–5 | J6–10 | Skill J1–5 | J6–10 | Cap-Cuts/Jahr | Kapazitäts-Cuts | FA | Kader Ø | Anteil 3+ Jahre im Team |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| S0 heute (30 Plätze, Top 20) | 28,5 | 5,7 | 13,5 | 14,2 | 0 | 29,2 | 1,5 | 30 | 53 % |
| S0 mit voller Anrechnung | 28,6 | 6,2 | 13,5 | 14,6 | 0 | 29,1 | 1,6 | 30 | 53 % |
| **S0 mit 45 Plätzen** | 13,3 | 1,4 | 4,7 | 13,6 | 0 | 23,8 | 2,7 | 45 | 68 % |
| **A** (dynamisch, voll, 45) | 12,0 | 1,3 | 6,2 | 10,9 | 3,7 | 18,2 | 1,5 | 44 | 67 % |
| A mit 30 Plätzen | 20,7 | 3,4 | 10,8 | 12,4 | 0 | 28,0 | 0 | 30 | 51 % |
| A mit 40 Plätzen | 8,3 | −0,6 | 6,6 | 10,4 | 0,7 | 24,3 | 0,5 | 40 | 63 % |
| A mit 50 Plätzen | 12,1 | 3,5 | 6,4 | 12,0 | 9,8 | 10,0 | 3,1 | 46 | 69 % |
| A, Top 20 angerechnet | 11,4 | 0,7 | 5,0 | 12,3 | 0 | 23,0 | 1,1 | 45 | 67 % |
| A, Top 30 angerechnet | 10,0 | 0,6 | 5,0 | 14,6 | 1,0 | 21,4 | 1,5 | 45 | 67 % |
| A, Cap-Faktor 1,0 | 15,0 | 2,1 | 3,5 | 11,2 | 1,1 | 21,4 | 1,0 | 45 | 67 % |
| A, Cap-Faktor 0,8 | 7,6 | 2,0 | 5,0 | 8,6 | 8,6 | 12,8 | 2,6 | 42 | 66 % |
| A ohne Positionskritikalität | 15,2 | 2,1 | 6,9 | 10,8 | 2,5 | 19,5 | 1,5 | 44 | 67 % |
| A mit flachem Minimum | 11,3 | 0,0 | 5,8 | 9,9 | 3,3 | 18,7 | 1,7 | 44 | 67 % |
| A + Rookie-Garantien | 11,0 | 0,5 | 6,2 | 14,4 | 4,1 | 18,2 | 1,9 | 44 | 67 % |
| B (Dead Cap ein Zyklus) | 11,1 | 0,4 | 4,1 | 11,2 | 4,3 | 17,8 | 1,8 | 44 | 67 % |
| C (Mehrjahresverträge + Garantien) | 8,8 | 1,8 | 5,9 | 10,0 | 33,8 | 1,6 | 6,0 | 34 | 52 % |
| C ohne Garantien | 8,4 | 1,5 | 4,7 | 6,2 | 19,3 | 7,8 | 5,2 | 40 | 63 % |

Robuste Unterschiede gegenüber A (≥ 4 von 5 Seeds):

- **Kadergröße ist der stärkste Hebel.** 30 statt 45 Plätze erhöht die Startprämie in Jahr 1–5 um 8,7 Punkte (5/5) und senkt die Kaderbindung um 16 Prozentpunkte (5/5). Heute (S0) gegen S0 mit 45 Plätzen: Startprämie halbiert sich, ohne dass die Salary-Formel geändert wird.
- **Die neue Salary-Formel selbst bringt wenig zusätzlich.** S0 mit 45 Plätzen liegt bei Startprämie (+1,3; 4/5) und Skill (+2,6; 4/5) nahe bei A bzw. leicht besser. Der Unterschied liegt unter der Gleichwertigkeitsschwelle von 2 Punkten bei der Startprämie.
- **Aber nur volle Anrechnung macht das Cap überhaupt bindend.** Mit 45 Plätzen und Top-20-Anrechnung gibt es praktisch keine Cap-Cuts mehr (0,02 pro Jahr). Das Cap wäre dann nur noch Formsache.
- **Cap-Faktor:** 0,8 senkt die Startprämie (−4,4; 5/5), aber auch den Skill-Effekt (−2,4; 4/5) und verdoppelt die Cap-Cuts. 1,0 erhöht die Startprämie (+3,0; 5/5). Ein engeres Cap macht die Liga zufälliger, nicht gerechter.
- **Positionskritikalität** senkt die Startprämie leicht (ohne sie +3,2; 4/5).
- **40 Plätze** senken die Startprämie gegenüber 45 (−3,7; 5/5) bei gleichem Skill-Effekt, aber mit 4 Prozentpunkten weniger Kaderbindung (5/5). 50 Plätze bringen gegenüber 45 nichts außer mehr Cap-Cuts.
- **Mehrjahresverträge (C)** senken die Startprämie (4/5), zerstören aber die Kaderstabilität: 34 Cap-Cuts pro Jahr, Kader schrumpfen auf 34 Spieler, Kaderbindung −15 Prozentpunkte (5/5). Das widerspricht dem Ziel großer stabiler Kader.
- **Dead Cap (B) und Rookie-Garantien** ändern nichts robust. Sie sind im Modell neutral.
- **Flaches Minimum** ist minimal schlechter für Skill (4/5), aber unter der Schwelle.

## Kicker-FLEX

Der eingefrorene Kern legt genau einen Kicker im Startkader fest (Startkaderwahl, Reparatur, Bewertung). Eine Kicker-FLEX-Simulation bräuchte tiefe Kernänderungen. Statischer Check stattdessen: Kicker machen im Top-120-Markt heute 1,3 % (3 Spieler) und im dynamischen Modell 1,9 % (4 Spieler) der Gehaltssumme aus. Die Frage ist für das Salary-System **nicht material**.

## Grenzen

- IR ist nicht modelliert; Trades sind im Kontrollkern selten (Ø unter 1 pro Jahr). CP8.3 prüft Markt und Strategien gesondert.
- Fünf Seeds; Einzelseeds streuen stark (Startprämie A J1–5 zwischen 3,7 und 17,6). Nur Effekte mit Vorzeichenkonsistenz werden als robust berichtet.
- Startprämie und Skill sind Indexpunkte des realisierten Startindex, nicht Titelwahrscheinlichkeit.

## Folgerung für die Systemwahl (vorläufig)

1. Die Kadergröße (40–45) erklärt den größten Teil des gewünschten Effekts. Sie ist die wichtigste Einzelentscheidung.
2. Zwischen „heutige Salary-Formel mit 45 Plätzen" und „System A" ist der Wettbewerbseffekt nahezu gleich. Der Unterschied ist, ob das Cap bindet. Das ist eine **normative Frage**: Soll ökonomische Planung (Cap) ein echter Wettbewerbsfaktor bleiben?
3. Mehrjahresverträge (C) erfüllen das Stabilitätsziel nicht und scheiden als Hauptempfehlung aus.
4. Dead Cap bringt im Modell keinen messbaren Nutzen; bei gleicher Wirkung gewinnt das einfachere System ohne Dead Cap.

Rohdaten: `2026-12-23-cp8-1-mechanics-runs.tar.gz` (85 Läufe), Aggregat mit Werten je Seed und Vorzeichenzählung: `2026-12-23-cp8-1-mechanics-aggregate.json`.
