Refs #1344

## Forschungsgegenstand
CP6i bewertet den Kandidaten **maximal 40 reguläre Spieler ohne Pflicht zur Vollbelegung**, **vollständige Salary-Anrechnung aller gehaltenen Spieler** und **Top120-Salarysumme / sechs Teams ohne 0,90-Abschlag**. Fokus ist das maximal finanzierbare Einzelteam-Starterpotenzial und die Opportunitätskosten sportlich brauchbarer Reserven.

## Umfang
- Datiertes Fachpapier mit Input-SHAs, Hypothesen, zwei getrennten Preiswelten, 13er-Relaxationsgrenzen und 20/30/35/40-Sensitivitäten.
- Machine-readable gerundete Metriken und spielerbezogene 13er-Beispiele.
- Read-only Node-Research-Rechner (keine Runtime-/Frontend-/Workflow-Anbindung).
- Salary-README-Verweis.

## Ergebnisse (provisorisch)
- 2026 Ist-Salary bei Cap-Faktor 1,00: **475.170.701 $**; erreichter Starterindex **274,670** bei 474,170 Mio. $ Starterkosten, 13er-Relaxations-Obergrenze **275,257**.
- Historischer Oktober Criticality-/Rookie-/Gleitminimum-Preisproxy: Cap **489,862 Mio. $**; erreichter 13er-Index **268,199**, Obergrenze **269,135**.
- 40er-Preisproxy mit preisminimaler Bank: erreichter Starterindex **266,700**, Bankkosten 31,182 Mio. $, durchschnittlicher Bankindex 2,64. Qualitätsanforderungen machen die Bank deutlich teurer.

## Validierung und Grenzen
- Quell-Blob-SHAs fixiert; 2026er Cap und Top120-Marktwert gegengeprüft.
- Report-/JSON-/README-Dateien auf Branch per GitHub SHA/Link geprüft.
- Node `--check`, Blob-Byteidentität via Git-Hash und synthetischer Ausführungstest (beide Preiswelten, 13 Kader-/Bankvarianten) bestanden.
- Rechnerlogik an realen Repository-Inputs separat explorativ geprüft; **kein unabhängiger Node-CLI-Durchlauf mit den vollständigen produktiven Originaldateien über die GitHub-Verbindung**, keine CI-/Reviewer-Abnahme behauptet.
- **Keine globalen MILP-Maxima, keine sechs gleichzeitig optimierten Manager, keine validierten Fünfjahres-Prognosen.** Preisproxy 05.10. und 2026er Index vom 19.11. sind ausdrücklich unterschiedliche As-of-Welten.
- **Nicht modelliert:** IR-/Taxi-Cap-Semantik, Dead-Cap/C-add, Cap-Vorgriff, Buyer-/Trade-Akzeptanz, Tilgung, echtes Injury-/Retirement-/Rookie-2027+-Material.
- **Keine Änderungen** an aktiven Regeln, public/data, data-source, Frontend oder Workflows.

## Review-Gates
1. Reproduzierbare Real-Input-CLI-Ausführung und Ergebnisdiff gegen gespeicherte Zahlen.
2. Audit der gesetzlichen Definitions- und Zeitachsen-Inputs sowie der 13er-Relaxationsgrenzen.
3. Anschließend CP6i fortsetzen: globaler Full-Roster-Constraint-Solver, sechs Manager und H5-Dominanz über fünf Zyklen; **kein** Cap-Faktor-/Liga-Beschluss aus diesem PR ableiten.

**Draft** bis zur unabhängigen numerischen/CI-Abnahme.
