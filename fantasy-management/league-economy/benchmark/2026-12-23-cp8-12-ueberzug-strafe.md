# CP8.12 Überzug in der Saison sofort als Dead Cap (Roberts Strafvariante)

Stand 23.12.2026, Issue #1344. Reine Forschung, keine Liga-Regel, Papier noch nicht geändert.

## Frage (Robert, 23.12.2026 abends)

Statt Puffer 110 %: Der Cap gilt die ganze Saison. Wer nach einer Transaktion über dem Cap liegt, bekommt den neuen Überzug zusätzlich als Dead Cap (er zählt dann doppelt, als Strafe). Er darf drüber bleiben oder höher gehen; jeder weitere Schritt nach oben kostet wieder. Derselbe Überzug wird nicht zweimal berechnet.

## Umsetzung im Modell

- `cp8_12_overage_penalty.mjs` (Kopie von `cp8_9_tenure_dead.mjs`, das unverändert bleibt).
- `trimd-D`: aktueller Vorschlag. Cap 100 %, in der Saison ohne Grenze, Dead Cap nach Haltedauer (Deadlines im Team), an der Deadline müssen Gehälter plus Dead Cap unter 100 % (genähert als Folgejahr-Last 1,5 x Überzug).
- `pen-D`: wie `trimd-D`, zusätzlich Strafe: Steigt Gehalt plus Dead Cap aus Cuts über den bisher höchsten Überzug der Saison, wird der neue Teil als Dead Cap gebucht (Höchststand, kein Doppelzählen).
- Variante A, Seeds 11, 29, 47, 83, 101, 10 Saisons. Aktives Team (high-high) gegen passives (avg-low). Folgejahr nur über λ genähert, Manager planen kurzsichtig [Annahme].

## Ergebnis (Mittel über 5 Seeds, aktives Team)

| Regel | Vorteil aktiv (Pkt/Spiel) | netto | schnelle Revisionen | Claims | höchster Überzug | Dead Cap Cuts | Strafe | Last an der Deadline |
|---|---|---|---|---|---|---|---|---|
| nur Deadline (heute) | 22,6 | 22,6 | 0,56 | 24,0 | 86,8 % | 0 | 0 | 0 |
| ov-D (frühere Fassung) | 12,1 | −37,9 | 0,93 | 22,1 | 18,4 % | 1,7 % | 0 | 18,1 % |
| trim-D (CP8.9) | 10,2 | −8,7 | 2,75 | 23,3 | 8,4 % | 2,1 % | 0 | 10,1 % |
| trimd-D (aktueller Vorschlag) | 10,2 | −9,7 | 1,10 | 21,3 | 7,7 % | 1,6 % | 0 | 10,5 % |
| **pen-D (Strafe)** | **10,8** | **+9,8** | 1,39 | 20,5 | **1,4 %** | 1,5 % | 1,8 % | 4,0 % |

## Befund

1. Die Strafe wirkt wie ein weicher harter Cap: Aktive Teams bleiben fast genau am Cap (höchstens 1,4 % statt 7,7 % drüber). Gezahlt wird im Schnitt 1,8 % des Caps Strafe.
2. Der Vorteil durch Aktivität in der Saison ändert sich kaum (10,8 statt 10,2). Er bleibt halb so groß wie heute (22,6).
3. Netto steht das aktive Team mit Strafe besser da (+9,8 statt −9,7), weil die kurzsichtigen Modellmanager sich nicht mehr hoch verschulden. Echte Manager würden das auch ohne Strafe weniger tun; der Unterschied ist darum vor allem ein Modelleffekt [Annahme].
4. Schnelle Revisionen bleiben niedrig (1,4 gegen 1,1).
5. Durchsetzung: Die App kann die Strafe aus den Transaktionen (Zeitpunkt) und den Gehältern berechnen. Kein Rückgängigmachen, keine Prüfung durch den Commissioner. Dafür muss die App den Cap-Stand nach jeder Transaktion führen [Annahme: technisch machbar, nicht gebaut].

## Bewertung

Gegenüber Puffer 110 % ist die Strafe einfacher durchzusetzen (keine ungültigen Moves) und gegenüber dem freien Überzug bindet sie den Cap auch in der Saison. Die Hauptziele (angreifbare Kader, Kaderbindung, halbierter Waiver-Vorteil) erreicht der Vorschlag mit und ohne Strafe; die Strafe entscheidet vor allem über Star-Mieten für die Playoffs und darüber, ob der Cap in der Saison spürbar ist. Empfehlung: Strafvariante ersetzt den Puffer 110 % als Alternative oder wird Hauptregel, wenn die Liga den Cap in der Saison spüren will.

Reproduktion: `CP812_RULES=deadline,trim-D,trimd-D,pen-D,ov-D node cp8_12_overage_penalty.mjs SEED 10 A`. Aggregat: `2026-12-23-cp8-12-overage-penalty-aggregate.json`. `trim-D`, `ov-D` und `deadline` reproduzieren CP8.9.
