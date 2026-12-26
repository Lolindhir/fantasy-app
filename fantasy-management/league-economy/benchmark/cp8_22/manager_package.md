# CP8.22 – Manager-Diskussionspaket, Revision 26.12.2026

Robert bestätigte die verständliche dreistufige Herleitung. Neue Hauptvariante: performancebasierter Top150-Marktindex / 6, Faktor 1,0, Rookie-Maximum 2 %, 42er Potenzkurve, volle Anrechnung 50+5. Keine aktive Regel.

- I: Spielergehälter, Positional Criticality, Rookie-Festverträge.
- II: Kadererweiterung, volle Salary-Anrechnung, gemeinsamer Cap, erst dann sieben Rookie-Runden.
- III: ganzjährige Verantwortung, marginale Überzüge, Cut-Dead-Cap, fee-free Auto-Cuts, Outlook und Einführung.

Alle Zahlen aus eingefrorener CP8.22-Evidenz, 206 tatsächliche Spieler, 2026/27 Schattenrechnung; ältere Langzeitstudien ausdrücklich historisch. Gezielter Langzeitvergleich Top20/25/30 bleibt offen. Übergangsverträge und dynamischer Underfloor nicht beschlossen. Management- und Implementierungsaufwand getrennt; keine Freigabe- oder Produktivänderung.

## Gezielte redaktionelle Nachschärfung (26.12.2026)

Robert bestätigte den Aufbau und beauftragte ausschließlich Hauptpapier und Anlage A: mehr Herleitung im Hauptpapier, 2 % des Vorjahres-Caps mit absoluten Mio.-Beispielen (10,82 bei 540,80; 8,58 bei tatsächlichem 2026-Anker), Top25 als Budgetmaßstab ohne Faktor-/Altvarianten-Exkurs, und Zusammenhang zwischen vollem Kaderpricing und ganzjähriger Disziplin. Heute wirkt die Durchsetzung am jährlichen Stichtag; danach ist erneutes Überziehen ohne neue Schuld möglich. Freier Cap Space wie bei DennisLACards bietet daher nur begrenzten finanziellen Vorteil beim weiteren Zugriff auf Spieler. Die vorgeschlagene marginale Überzugsschuld schafft einen ganzjährigen Unterschied ohne hartes Add-Verbot. Kein neuer Regelparameter, keine neue Simulation. B–E bleiben byte-identisch als Einzel-PDFs; ebenfalls vollständige visuelle und Textgleichheit in der reproduzierten Gesamtdatei.

## Kompakte Einstiegsseite und vereinheitlichte Darstellung (26.12.2026)

Hauptpapier: neues einseitiges textuelles Kurzbriefing vor den vier inhaltlich unveränderten Seiten, mit Regelpaket, Zielsetzung und gemeinsamer Entscheidung. Anlagen B–E: überholte Rookie-Maxima und Cap-Faktoren aus der managerorientierten Darstellung entfernt; historische Evidenz weiterhin als solche dokumentiert und in den ursprünglichen CP-Berichten reproduzierbar. Der Potenzexponent 3,5 ist Teil der weiterhin gültigen Gehaltskurve, keine Prozentangabe. Anlage A bleibt exakt unverändert. Kein neuer Regelparameter; keine neue Simulation.

## Lesereihenfolge (26.12.2026)

Hauptpapier: zuerst Ist-Stand und Nordstern, danach die kompakte Reformübersicht, anschließend die drei Herleitungsschritte. Nur Seiten 1 und 2 getauscht, Seitennummern angepasst; sämtliche Inhalte und Anlagen unverändert.

## Reproduktion

Im CP8.22-Verzeichnis, Python 3, reportlab, pypdf, DejaVu Sans/Serif (Linux):

```sh
python render_manager_package.py . output/pdf
```

Die PDFs werden erzeugt, nicht als binäre Kopie im Forschungsbranch gespeichert. Text, Diagramme und Tabellen im Renderer; Inputs in demselben Verzeichnis. Dokumentierte Versionen der tatsächlich gelieferten Dateien (PDF-Erzeugungsmetadaten können die Hashes bei Reproduktion ändern):

| Datei | Seiten | Bytes | SHA256 |
|---|---:|---:|---|
| 00_Salary-Reform_2027-2028_Gesamtpaket.pdf | 59 | 556522 | c0ba0efb0c6258c9306e7913d7e539c1f10f0a34da3c61f7447b354f4308de4d |
| 01_Hauptpapier_Salary-Reform.pdf | 5 | 79994 | 59a0d47812e1c059ed871093d166004261f247e4e5082a9576801d2f9f2e93ca |
| 02_Anlage_A_Regelentwurf.pdf | 14 | 102090 | 0fa84d53063b4587e31247feb0d8b1ccb2ad270a0b79a101c79fee5313d6f96e |
| 03_Anlage_B_Sechs_Kader.pdf | 21 | 134997 | 3961ed33695b01d89703bb27b4dc8a5acab96f867d5f293b31d7f71235a5b891 |
| 04_Anlage_C_Strategiebeispiele.pdf | 6 | 80076 | a77ad79218223c2fcef72c341defc5c06c7add51bf8e20c2a966f3619a11e035 |
| 05_Anlage_D_Forschungsbericht.pdf | 7 | 82473 | 98080ea39dcaac01e5badf4adfce5cee584524309e4ded81b45505d5339034a7 |
| 06_Anlage_E_Technische_Regelspezifikation.pdf | 6 | 80600 | 607a3bc2925dfddd26c63551a532ddd9095d0164c94f995c3112326b073e24b7 |

Validiert: 59 Gesamtseiten, sechs Einzelmodule. Anlage A byte-identisch zur vorherigen Fassung, bisherige Hauptpapierseiten inhaltlich unverändert. Unveränderte historische Modelle mit originalen Annahmen bleiben im Forschungsarchiv. Keine Änderung an Ligaregeln oder Freigaben.
