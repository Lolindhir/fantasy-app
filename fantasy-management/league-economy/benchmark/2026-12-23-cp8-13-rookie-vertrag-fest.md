# CP8.13 Rookie-Vertrag drei Jahre fest und Bindung gedrafteter Rookies

Stand 23.12.2026, Issue #1344. Reine Forschung.

## Regel (Robert, 23.12.2026)

Der Rookie-Vertrag gilt drei Jahre fest (100/125/150 % des Startgehalts). Er geht per Trade mit und bleibt nach einem Cut bestehen; wer den Spieler übernimmt, übernimmt den Vertrag. Startgehalt wie im Konzeptpapier: 65 % Fantasy-Draftposition, 35 % NFL-Draftposition, mit Minimum (`salary/salary-dead-cap-concept.md`).

## Ist das gerechnet? [geprüft im Code]

Ja. Im Kernel (`cp7e_decision_quality.mjs`, Funktion `sign`) bekommt jeder Spieler mit Rookie-Startgehalt in seinen ersten drei NFL-Jahren den Rookie-Vertrag, gleich welches Team ihn verpflichtet; das Startgehalt ist genau die 65/35-Mischung mit Minimum. Das Hauptsystem A bildet also Roberts Regel ab. Nachprüfung (Zählung im Kernel, Variante A, 10 Saisons): Spieler in ihren ersten drei NFL-Jahren mit Rookie-Startgehalt werden außerhalb des Drafts 6 bis 13 Mal je Seed verpflichtet (Seeds 101, 83, 47, 11, 29: 6, 9, 8, 12, 13), meist günstige Spieler. Die CP8.7-Variante `A-bind` (Vertrag endet beim Wechsel) liefert trotzdem identische Ergebnisse, weil das Modell jeden jungen Spieler ohnehin mit seiner Rookie-Staffel bepreist: Der Weltpreis eines Spielers im zweiten Jahr ist genau 125 % seines Startgehalts, im dritten 150 % [geprüft an den gezählten Fällen]. Der Schalter ändert im Modell also kein Gehalt. **Folge:** Roberts Regel ist abgebildet, die alte Fassung (Vertrag endet beim Cut, danach Leistungsgehalt) dagegen nicht; der Vergleich beider Fassungen ist damit nicht getestet. Wie stark der feste Vertrag Waiver-Rotation fördert, bleibt die Schätzung aus der Wochenschicht. In der Saison (Wochenschicht CP8.7) bleibt die kleine Schätzung: Rookie-Claims des sehr aktiven Teams kosten im Folgejahr mit Rookie-Vertrag 3,1 % statt 3,4 % des Caps.

## Wie lange bleiben gedraftete Rookies bei ihrem Team?

Kennzahl `draftedKeptShare` des Kernels: Anteil der vor mindestens zwei Jahren gedrafteten Spieler, die ununterbrochen beim Draft-Team sind. 5 Seeds (11, 29, 47, 83, 101), 10 Saisons.

| System | gedraftete Rookies nach 2+ Jahren noch beim Draft-Team | je Seed |
|---|---|---|
| S0 heute (30 Plätze) | 53 % | 51 / 58 / 54 / 55 / 48 |
| S0 mit 45 Plätzen | 69 % | 69 / 70 / 69 / 69 / 68 |
| A (Vorschlag, 45 Plätze) | 64 % | 64 / 66 / 64 / 63 / 62 |
| A-bind (Vertrag endet bei Wechsel) | 64 % | identisch mit A |

Befund: Gedraftete Rookies bleiben im Vorschlag deutlich länger (64 statt 53 %, 5/5 Seeds). Der Zuwachs kommt aus den 45 Plätzen; volle Anrechnung und Cap kosten gegenüber reinen 45 Plätzen rund 5 Prozentpunkte; ob das über Trades oder Cuts geschieht, ist nicht getrennt gemessen. Den Unterschied zwischen festem Vertrag und Vertragsende beim Cut kann das Modell nicht zeigen (siehe oben).

Reproduktion: `node cp8_mechanics.mjs SEED 10 VARIANT` für S0, S0-45, A, A-bind.

## Nachtrag: 40 und 50 Plätze (Frage Robert, 23.12.2026)

Gleiche Seeds und Kennzahl, System A mit anderer Kadergröße:

| System | gedraftete Rookies nach 2+ Jahren beim Draft-Team | je Seed | Startvorsprung J1-5 | Cap-Cuts relativ zu A-45 |
|---|---|---|---|---|
| A, 40 Plätze | 62 % | 64 / 63 / 61 / 60 / 61 | 8,3 | 0,2-fach |
| A, 45 Plätze | 64 % | 64 / 66 / 64 / 63 / 62 | 12,0 | 1 |
| A, 50 Plätze | 64 % | 63 / 65 / 67 / 63 / 63 | 12,1 | 2,6-fach |

Befund: 50 Plätze halten gedraftete Rookies nicht länger als 45 (gleich im Mittel, je Seed gemischt 2 zu 3). Der Startvorsprung bleibt gleich, aber die Cap-Cuts steigen deutlich, weil mehr gehaltene Spieler voll zählen. Das bestätigt CP8.1: Über 45 Plätze hinaus bringt die Kadergröße im neuen System nur mehr Cap-Druck.

## Nachtrag 2: Warum 50 Plätze nicht helfen (Frage Robert, 23.12.2026)

Abgänge gedrafteter Rookies vom Draft-Team, Summe über 5 Seeds und 10 Saisons (1.500 gedraftete Rookies je System), Skript `cp8_13_rookie_exits.mjs`:

| System | Cut wegen vollem Kader | Cut wegen Cap | Trade | NFL-Abgang |
|---|---|---|---|---|
| nur 45 Plätze, heutiges Salary | 606 | 0 | 0 | 18 |
| A, 45 Plätze | 548 | 68 | 6 | 20 |
| A, 50 Plätze | 317 | 243 | 7 | 22 |

- Mit 50 Plätzen sinken die Cuts wegen vollem Kader stark, dafür steigen die Cap-Cuts fast im selben Maß. Grund: Der Cap ergibt sich aus den 20 besten Spielern je Team im Markt und wächst nicht mit der Kadergröße. Mehr Plätze heißen also mehr Gehalt unter demselben Cap.
- Cap-Cuts treffen vor allem Erstrunden-Rookies (45 Plätze: 44 von 68; 50 Plätze: 114 von 243), deren Rookie-Vertrag teuer ist, meist im zweiten Jahr. Günstige Spätrunden-Rookies gehen fast nur wegen vollem Kader.
- Das Minimum ist also nicht der Engpass. Bei 45 Plätzen ist es der Kaderplatz, bei 50 der Cap.

Gegenprobe mit höherem Cap (Faktor 1,0 statt 0,9):

| System | Rookies nach 2+ Jahren beim Draft-Team | Startvorsprung J1-5 | Cap-Cuts Liga/Jahr |
|---|---|---|---|
| A, 45, Faktor 0,9 | 64 % | 12,0 | 3,4 |
| A, 45, Faktor 1,0 | 67 % | 15,0 | 1,0 |
| A, 50, Faktor 0,9 | 64 % | 12,1 | 8,9 |
| A, 50, Faktor 1,0 | 67 % | 17,9 | 4,0 |

Ein höherer Cap hält Rookies etwas länger (+3 Prozentpunkte), lässt starke Kader aber länger vorn (Startvorsprung 15 bzw. 18 statt 12). Das ist ein Zielkonflikt zwischen Rookie-Bindung und Angreifbarkeit (Nordstern-Ziele 1 und 3). Variante `A-50-f1.0` wurde für diesen Nachtrag mit `{...A-50, factor:1}` gerechnet.

Je Draftrunde (Cuts wegen vollem Kader plus Cap-Cuts, je Runde 300 gedraftete Rookies; Runden 4 und 5 zusammen 600):

| Runde | A, 45 Plätze | A, 50 Plätze |
|---|---|---|
| 1 | 150 | 168 |
| 2 | 148 | 140 |
| 3 | 138 | 116 |
| 4 und 5 | 180 | 136 |

Korrektur der Einordnung (nach Rückfrage Robert): 50 Plätze halten Spätrunden-Rookies deutlich länger (Lotterie-Effekt), nur Erstrunden-Rookies gehen häufiger, weil ihr teurer Vertrag unter demselben Cap enger wird; im Gesamtwert gleicht sich das aus. Die Angreifbarkeit starker Kader hängt am Cap-Faktor, nicht an 45 oder 50 Plätzen (12,0 gegen 12,1). Entscheidung 45 oder 50 liegt bei Robert.
