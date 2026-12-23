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
