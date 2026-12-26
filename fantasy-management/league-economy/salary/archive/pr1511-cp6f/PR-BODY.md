Refs #1344 (CP6f/CP6g research checkpoint; Issue bleibt offen).

## Umfang
- Ausführbarer, read-only Node-ESM-Prototyp für fünf Salary-/Rookie-/FA-Zyklen mit neutraler Teaminitialisierung und jährlichem Criticality-k1,5-Repricing.
- 6×30er Kader, 13 Starter / Top20-Cap, 4×30er Veteranen-Shadow-Teams aus Post-FA-Free Agents; 3 Seeds × 5 Cap-Faktoren und 9-Jahres-Spotchecks.
- Bericht und strukturierte Ergebnisdatei plus README-Index; ausschließlich Fantasy-Research. Kein Produktivmodell, keine Ligaänderung, keine Workflows.

## Ergebnisse
15/15 interne Fünfjahresläufe sind im eigenständigen Forschungsmodell inklusive aller Shadow-Teams cap-/slot-konform. Median relative Expansionsteam-Stärke: f=.90 89,2 %, .85 86,7 %, .80 91,2 %, .75 90,5 %, .70 91,8 %.

## Entscheidende Grenze / Kreuzvalidierung
Im parallelen CP6g-Explorationsprototyp (30 weitere synthetische Pfade) sind bei 0,75/0,70 **0/6** vierköpfige Expansionen 30er-cap-konform. Hier wird zusätzliche undrafted-Rookie-Versorgung (50/Jahr) und ein vorausschauender 30er-Draft-Planer angenommen. Das ist eine **ungeklärte Modell-Divergenz**, kein Beweis für f=.75 oder .70. Zielsystem vor Migration beibehalten, aber **keine finale Cap-Empfehlung**, bis Player-Pool-/Retirement-/Manager-/Solver-Kalibrierung und identische Inputs erfolgt sind.

## Validierung
- 15 komplette simulierte 5-Jahres-Szenarien + 9-Jahre-Spotchecks (0,80/0,75/0,70) in der verbundenen Research-Ausführung durchgerechnet.
- Nur vier Dateien in fantasy-management/league-economy/salary/{simulation,analyses,README}; keine generierten oder produktiven Daten.
- Separater Node-CLI-/CI- und Peer-Review noch offen; PR darf diese nicht als abgeschlossen ausweisen.

**Keine Closing-Referenz**, da CP6/Issue #1344 weiterhin offen ist.
