# CP8.13 Rookie-Vertrag drei Jahre fest und Bindung gedrafteter Rookies

Stand 23.12.2026, Issue #1344. Reine Forschung.

## Regel (Robert, 23.12.2026)

Der Rookie-Vertrag gilt drei Jahre fest (100/125/150 % des Startgehalts). Er geht per Trade mit und bleibt nach einem Cut bestehen; wer den Spieler übernimmt, übernimmt den Vertrag. Startgehalt wie im Konzeptpapier: 65 % Fantasy-Draftposition, 35 % NFL-Draftposition, mit Minimum (`salary/salary-dead-cap-concept.md`).

## Ist das gerechnet? [geprüft im Code]

Ja. Im Kernel (`cp7e_decision_quality.mjs`, Funktion `sign`) bekommt jeder Spieler mit Rookie-Startgehalt in seinen ersten drei NFL-Jahren den Rookie-Vertrag, gleich welches Team ihn verpflichtet; das Startgehalt ist genau die 65/35-Mischung mit Minimum. Das Hauptsystem A bildet also Roberts Regel ab. Die CP8.7-Variante `A-bind` (Vertrag endet beim Wechsel außerhalb des Drafts) liefert in allen fünf Seeds identische Ergebnisse: In der Offseason-Simulation wird ein gecutteter Rookie mit laufendem Vertrag praktisch nie von einem anderen Team verpflichtet. Die in CP8.11 geäußerte Unsicherheit ist damit für die Offseason ausgeräumt. In der Saison (Wochenschicht CP8.7) bleibt die kleine Schätzung: Rookie-Claims des sehr aktiven Teams kosten im Folgejahr mit Rookie-Vertrag 3,1 % statt 3,4 % des Caps.

## Wie lange bleiben gedraftete Rookies bei ihrem Team?

Kennzahl `draftedKeptShare` des Kernels: Anteil der vor mindestens zwei Jahren gedrafteten Spieler, die ununterbrochen beim Draft-Team sind. 5 Seeds (11, 29, 47, 83, 101), 10 Saisons.

| System | gedraftete Rookies nach 2+ Jahren noch beim Draft-Team | je Seed |
|---|---|---|
| S0 heute (30 Plätze) | 53 % | 51 / 58 / 54 / 55 / 48 |
| S0 mit 45 Plätzen | 69 % | 69 / 70 / 69 / 69 / 68 |
| A (Vorschlag, 45 Plätze) | 64 % | 64 / 66 / 64 / 63 / 62 |
| A-bind (Vertrag endet bei Wechsel) | 64 % | identisch mit A |

Befund: Gedraftete Rookies bleiben im Vorschlag deutlich länger (64 statt 53 %, 5/5 Seeds). Der Zuwachs kommt aus den 45 Plätzen; volle Anrechnung und Cap kosten gegenüber reinen 45 Plätzen rund 5 Prozentpunkte, weil manche Teams für den Cap Rookies abgeben (meist per Trade, denn ein Trade beendet die Zählung). Der feste Rookie-Vertrag ändert an dieser Kennzahl im Modell nichts.

Reproduktion: `node cp8_mechanics.mjs SEED 10 VARIANT` für S0, S0-45, A, A-bind.
