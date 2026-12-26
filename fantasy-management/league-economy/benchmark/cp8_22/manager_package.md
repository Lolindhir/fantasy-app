# CP8.22 – Manager-Diskussionspaket, Revision 26.12.2026

Robert bestätigte die verständliche dreistufige Herleitung. Neue Hauptvariante: performancebasierter Top150-Marktindex / 6, Faktor 1,0, Rookie-Maximum 2 %, 42er Potenzkurve, volle Anrechnung 50+5. Keine aktive Regel.

- I: Spielergehälter, Positional Criticality, Rookie-Festverträge.
- II: Kadererweiterung, volle Salary-Anrechnung, gemeinsamer Cap, erst dann sieben Rookie-Runden.
- III: ganzjährige Verantwortung, marginale Überzüge, Cut-Dead-Cap, fee-free Auto-Cuts, Outlook und Einführung.

Alle Zahlen aus eingefrorener CP8.22-Evidenz, 206 tatsächliche Spieler, 2026/27 Schattenrechnung; ältere Langzeitstudien ausdrücklich historisch. Gezielter Langzeitvergleich Top20/25/30 bleibt offen. Übergangsverträge und dynamischer Underfloor nicht beschlossen. Management- und Implementierungsaufwand getrennt; keine Freigabe- oder Produktivänderung.

## Gezielte redaktionelle Nachschärfung (26.12.2026)

Robert bestätigte den Aufbau und beauftragte ausschließlich Hauptpapier und Anlage A: mehr Herleitung im Hauptpapier, 2 % des Vorjahres-Caps mit absoluten Mio.-Beispielen (10,82 bei 540,80; 8,58 bei tatsächlichem 2026-Anker), Top25 als Budgetmaßstab ohne Faktor-/Altvarianten-Exkurs, und Zusammenhang zwischen vollem Kaderpricing und ganzjähriger Disziplin. Heute wirkt die Durchsetzung am jährlichen Stichtag; danach ist erneutes Überziehen ohne neue Schuld möglich. Freier Cap Space wie bei DennisLACards bietet daher nur begrenzten finanziellen Vorteil beim weiteren Zugriff auf Spieler. Die vorgeschlagene marginale Überzugsschuld schafft einen ganzjährigen Unterschied ohne hartes Add-Verbot. Kein neuer Regelparameter, keine neue Simulation. B–E bleiben byte-identisch als Einzel-PDFs; ebenfalls vollständige visuelle und Textgleichheit in der reproduzierten Gesamtdatei.

## Reproduktion

Im CP8.22-Verzeichnis, Python 3, reportlab, pypdf, DejaVu Sans/Serif (Linux):

```sh
python render_manager_package.py . output/pdf
```

Die PDFs werden erzeugt, nicht als binäre Kopie im Forschungsbranch gespeichert. Text, Diagramme und Tabellen im Renderer; Inputs in demselben Verzeichnis. Dokumentierte Versionen der tatsächlich gelieferten Dateien (PDF-Erzeugungsmetadaten können die Hashes bei Reproduktion ändern):

| Datei | Seiten | Bytes | SHA256 |
|---|---:|---:|---|
| 00_Salary-Reform_2027-2028_Gesamtpaket.pdf | 58 | 554646 | 78f8c1936cf56e9abfd20c2bf489f9eb866f4c3aab9fe02efd5a0db3fb112d44 |
| 01_Hauptpapier_Salary-Reform.pdf | 4 | 77172 | 498ba41444dbe6207db0450b1e07b2f61ecaa563d7fe70a4a4092494176f8303 |
| 02_Anlage_A_Regelentwurf.pdf | 14 | 102090 | 0fa84d53063b4587e31247feb0d8b1ccb2ad270a0b79a101c79fee5313d6f96e |
| 03_Anlage_B_Sechs_Kader.pdf | 21 | 135026 | f93bc38b601bd43688b2557847894e3a0ed8a7164ece161d59af1bb2f7f8dedc |
| 04_Anlage_C_Strategiebeispiele.pdf | 6 | 80484 | 214687006f4356da480684d9217e0f7fa2d86246c4c8bfe9b3c26e4605ec278c |
| 05_Anlage_D_Forschungsbericht.pdf | 7 | 82587 | 9a4d6146c23bfea539719591c3ab2423dcfe27fd5d5a3126d1b5407991d71cf8 |
| 06_Anlage_E_Technische_Regelspezifikation.pdf | 6 | 80995 | 188dc4adb33c9c519ad2038a6780d03208667980228669d1693d9eeb2b8c5a2c |

Validiert: 58 Gesamtseiten, sechs Einzelmodule; alle 206 Namen in Anlage B extrahiert, visuelle Rasterprüfung sämtlicher Seiten in Einzelmodulen, Tabellenumbrüche korrigiert, Deckblatt-/Footer-Datum einheitlich. Drive-Dateien an bestehenden IDs aktualisiert; keine Freigaben verändert.

Nachschärfung: weiterhin 58 Seiten, nur 00/01/02 ersetzt. Alle Seiten von Hauptpapier und A visuell geprüft; alte 3,5-%-/0,9-Faktor-Verweise dort entfernt; B–E Einzeldateien exakt unverändert, gleiche Datei-IDs in Drive.
