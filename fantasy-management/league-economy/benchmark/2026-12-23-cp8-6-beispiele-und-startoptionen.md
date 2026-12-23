# CP8.6 Beispiele aus den heutigen Kadern und Startoptionen (Forschungsstand, keine Ligaregel)

Issue #1344. Datenstand `main` 4c5afcf19, Saison 2026 nach Woche 15 (vorläufig). Rechnung: `cp8_transition.py`, Ergebnis `2026-12-23-cp8-4-transition-snapshot-week15.json` (Felder `players`, `teams`, `trades`). Gehälter in Mio., Saison 2027. "Heute" = geltende Regel (S0), "neu" = System A mit rückwirkenden Rookie-Verträgen (T1). Das Cap 2027 ist unter beiden Regeln fast gleich (heute 440,3, neu 449,9).

**Zwei getrennte Schritte [Robert, 23.12.2026]:** Erstens legt sich die Liga auf das neue Modell fest. Zweitens entscheidet sie, wann und wie umgestellt wird. Die Beispiele zeigen das neue Modell so, als gälte es sofort.

## 1. Wie sich Gehälter einzelner Spieler ändern

### Junge Top-Spieler werden teurer

| Spieler | Team | heute | neu | Änderung |
|---|---|---|---|---|
| Jahmyr Gibbs (RB) | TimpaBay | 66,5 | 84,2 | +17,7 |
| Ja'Marr Chase (WR) | Mammoth | 53,3 | 71,9 | +18,5 |
| Jaxon Smith-Njigba (WR) | Ruhr Valley | 54,0 | 72,5 | +18,5 |
| Bijan Robinson (RB) | Just Bill | 51,8 | 68,2 | +16,4 |
| Josh Allen (QB) | Ruhr Valley | 69,8 | 83,8 | +14,0 |
| Christian McCaffrey (RB) | Just Bill | 43,6 | 57,5 | +13,9 |
| Puka Nacua (WR) | Mighty Giants | 45,1 | 56,4 | +11,3 |
| Trey McBride (TE) | Mighty Giants | 35,2 | 47,5 | +12,3 |

Grund: Das neue Salary bewertet, wie knapp ein Leistungsrang auf seiner Position ist. Ein Top-RB oder Top-WR ist schwerer zu ersetzen als ein Top-QB aus der Mitte, und Spitzenleistung kostet überproportional.

### Mittlere QBs werden günstiger

| Spieler | Team | heute | neu | Änderung |
|---|---|---|---|---|
| Jalen Hurts | Mammoth | 36,1 | 25,5 | −10,7 |
| Trevor Lawrence | Mammoth | 34,7 | 24,7 | −10,0 |
| Jayden Daniels | Mighty Giants | 34,1 | 24,4 | −9,7 |
| Justin Herbert | DennisLACards | 33,8 | 24,2 | −9,6 |
| Matthew Stafford | TimpaBay | 34,2 | 24,4 | −9,8 |
| Baker Mayfield | Ruhr Valley | 36,2 | 27,2 | −9,0 |

Grund: Heute bekommt jeder QB wegen seiner hohen Rohpunkte viel Gehalt. Neu zählt, dass es viele ähnlich gute QBs gibt.

### Junge Spieler mit Rookie-Vertrag

| Spieler | Team | NFL-Jahr 2027 | heute | neu mit Rookie-Vertrag | neu ohne Rookie-Vertrag |
|---|---|---|---|---|---|
| Jeremiyah Love (RB) | Mighty Giants | 2 | 2,2 | 17,2 | 3,2 |
| Tyler Shough (QB) | Mighty Giants | 3 | 16,9 | 5,6 | 14,4 |
| Harold Fannin Jr. (TE) | Mighty Giants | 3 | 12,9 | 4,4 | 16,0 |
| Tetairoa McMillan (WR) | Mighty Giants | 3 | 20,2 | 14,2 | 19,2 |
| Ashton Jeanty (RB) | DennisLACards | 3 | 20,9 | 21,9 | 18,8 |
| Carnell Tate (WR) | TimpaBay | 2 | 9,9 | 18,2 | 9,6 |

Der Rookie-Vertrag richtet sich nach Draftposition (Fantasy und NFL), nicht nach der Leistung. Spät gedraftete Breakouts bleiben drei Jahre günstig, früh gedraftete Spieler wie Tate (Pick 1.01) und Love (Pick 1.02) sind von Anfang an teurer. Love kostet heute 2,2 Mio., weil er als Rookie noch kaum Punkte hat; mit Rookie-Vertrag wären es 17,2 Mio., ohne 3,2 Mio. (Korrektur 23.12.2026: die Zeile hatte die Werte vertauscht).

### Bankspieler zählen

Heute zählen nur die 20 teuersten Spieler eines Teams, die übrigen 13 bis 17 sind gratis. Neu zählt jeder gehaltene Spieler. Wer einen breiten Kader hält, trägt dessen Preis.

### Ein Trade-Beispiel

McCaffrey zu Just Bill: Heute steigt die Cap-Belastung von Just Bill um 32 Mio., weil dafür ein anderer Spieler aus den Top 20 fällt. Neu steigt sie um die vollen 50 Mio. Wer Stars sammelt, zahlt ihren Preis.

## 2. Was das für die Teams bedeutet

Anteil des Caps 2027, den die heutigen Kader belegen. Über 100 % heißt: An der Cap Deadline müsste das Team abgeben oder traden. Die Zahl der Abgaben ist eine mechanische Schätzung (die Rechnung gibt die Spieler mit dem kleinsten Leistungsverlust pro gesparter Mio. ab, mindestens 13 bleiben); echte Teams würden vorher traden.

| Team | heute | neu, Cap-Faktor 0,9 | neu, 1,0 | neu, 1,1 |
|---|---|---|---|---|
| Mighty Giants | 111 % | 131 % (10 Abgaben) | 118 % (6) | 107 % (3) |
| Ruhr Valley Packers | 106 % | 129 % (12) | 116 % (6) | 106 % (2) |
| Just Bill | 130 % | 154 % (22, danach noch 29 Mio. über) | 138 % (16) | 126 % (9) |
| Mammoth Marauders | 111 % | 134 % (11) | 121 % (5) | 110 % (3) |
| Team DennisLACards | 82 % | 89 % (0) | 80 % (0) | 73 % (0) |
| Team TimpaBay | 112 % | 132 % (9) | 118 % (5) | 108 % (2) |

Wichtig: Schon nach der heutigen Regel liegen fünf Teams über dem für 2027 erwarteten Cap. Ein Teil der Anpassung fällt also ohnehin an. Das neue System verschärft sie, weil alle Spieler zählen.

## 3. Startoptionen (zweiter Schritt, Ligaentscheidung)

| Option | 2027 | 2028 | Abgaben 2027 (Summe aller Teams, Schätzung) | Hinweis aus der Simulation |
|---|---|---|---|---|
| a) sofort | neues System, Faktor 0,9 | neues System | rund 64 | Starke Kader am schnellsten angreifbar |
| b) sofort, lockeres Cap | neues System, Faktor 1,0 oder 1,1 | Faktor 0,9 | 1,0: rund 38 / 1,1: rund 19 | Lockerer Start hält starke Kader rund 7 Punkte länger vorn (J1-5) |
| c) erst Plätze | heutiges Salary, 45 Plätze | neues System | wie nach heutiger Regel, rund 28 | S0 mit 45 Plätzen: Vorsprung starker Kader 13,3 statt 28,5 |
| d) erst Plätze, volle Anrechnung | heutiges Salary, 45 Plätze, alle zählen | neues System | 0,9: rund 44 / 1,1: rund 10 | Heutige Preise mit voller Anrechnung sind im Modell nicht besser als c) (Vorsprung 18,2) |
| e) Vorbereitungsjahr | unverändert | neues System | wie nach heutiger Regel, rund 28 | entspricht einem sehr lockeren Start |

Die Abgaben für 2028 lassen sich heute nicht seriös beziffern (Saison 2027, Rookies und Trades fehlen). Als Größenordnung gilt die Spalte "neu" oben, wenn die Kader unverändert blieben. Die Simulation bildet nicht ab, dass Teams sich auf eine angekündigte Regel vorbereiten.

**Empfehlung für den zweiten Schritt:** Option c) (2027 heutiges Salary mit 45 Plätzen, neues System voll ab 2028), passend zu Roberts Präferenz. Sie ist in Sleeper sofort umsetzbar, verursacht 2027 keine zusätzlichen Abgaben und nimmt schon einen großen Teil des Vorsprungs starker Kader weg. Wer schneller umstellen will, sollte b) mit Faktor 1,1 wählen statt a). Von d) rate ich ab: Sie bringt Abgaben ohne messbaren Vorteil gegenüber c).

Simulationswerte: `2026-12-23-cp8-6-startoptionen-aggregate.json` (5 Seeds, 10 Jahre, gleicher Kernel wie CP8.1; Rohdaten `2026-12-23-cp8-6-startoptionen-runs.tar.gz`). Es sind Dauerzustände der jeweiligen Regel, kein simulierter Wechsel im Jahr 2028.
