# CP8.22 – Manager-Diskussionspaket, Revision 26.12.2026

Robert bestätigte die verständliche dreistufige Herleitung. Neue Hauptvariante: performancebasierter Top150-Marktindex / 6, Faktor 1,0, Rookie-Maximum 2 %, 42er Potenzkurve, volle Anrechnung 50+5. Keine aktive Regel.

- I: Spielergehälter, Positional Criticality, Rookie-Festverträge.
- II: Kadererweiterung, volle Salary-Anrechnung, gemeinsamer Cap, erst dann sieben Rookie-Runden.
- III: ganzjährige Verantwortung, marginale Überzüge, Cut-Dead-Cap, fee-free Auto-Cuts, Outlook und Einführung.

Alle Zahlen aus eingefrorener CP8.22-Evidenz, 206 tatsächliche Spieler, 2026/27 Schattenrechnung; ältere Langzeitstudien ausdrücklich historisch. Gezielter Langzeitvergleich Top20/25/30 bleibt offen. Übergangsverträge und dynamischer Underfloor nicht beschlossen. Management- und Implementierungsaufwand getrennt; keine Freigabe- oder Produktivänderung.

## Reproduktion

Im CP8.22-Verzeichnis, Python 3, reportlab, pypdf, DejaVu Sans/Serif (Linux):

```sh
python render_manager_package.py . output/pdf
```

Die PDFs werden erzeugt, nicht als binäre Kopie im Forschungsbranch gespeichert. Text, Diagramme und Tabellen im Renderer; Inputs in demselben Verzeichnis. Dokumentierte Versionen der tatsächlich gelieferten Dateien (PDF-Erzeugungsmetadaten können die Hashes bei Reproduktion ändern):

| Datei | Seiten | Bytes | SHA256 |
|---|---:|---:|---|
| 00_Salary-Reform_2027-2028_Gesamtpaket.pdf | 58 | 552372 | 1f5167bc4a8fc1fd5d1b1bcb758879ce8f246333e70acaed361b4d854e3c11ab |
| 01_Hauptpapier_Salary-Reform.pdf | 4 | 75501 | 643b5239ed13dc415e28f2e3f4755410bc754022dc0fc10eb00b22086efc6651 |
| 02_Anlage_A_Regelentwurf.pdf | 14 | 101487 | 2ceb85f7ff9b8cb26168c26f250421e562a746733644810f581677301476b9a8 |
| 03_Anlage_B_Sechs_Kader.pdf | 21 | 135026 | f93bc38b601bd43688b2557847894e3a0ed8a7164ece161d59af1bb2f7f8dedc |
| 04_Anlage_C_Strategiebeispiele.pdf | 6 | 80484 | 214687006f4356da480684d9217e0f7fa2d86246c4c8bfe9b3c26e4605ec278c |
| 05_Anlage_D_Forschungsbericht.pdf | 7 | 82587 | 9a4d6146c23bfea539719591c3ab2423dcfe27fd5d5a3126d1b5407991d71cf8 |
| 06_Anlage_E_Technische_Regelspezifikation.pdf | 6 | 80995 | 188dc4adb33c9c519ad2038a6780d03208667980228669d1693d9eeb2b8c5a2c |

Validiert: 58 Gesamtseiten, sechs Einzelmodule; alle 206 Namen in Anlage B extrahiert, visuelle Rasterprüfung sämtlicher Seiten in Einzelmodulen, Tabellenumbrüche korrigiert, Deckblatt-/Footer-Datum einheitlich. Drive-Dateien an bestehenden IDs aktualisiert; keine Freigaben verändert.
