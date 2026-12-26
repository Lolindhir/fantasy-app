# CP8.19 – Reale Kader, Deadline-Outlook und Dead Cap bei Zwangs-Cuts (25.12.2026)

**Forschung, nicht ratifiziert.** Robert erwägt, ausschließlich vom Commissioner erzwungene Auto-Cuts an der Cap Deadline von zusätzlichem Cut-Dead-Cap auszunehmen. Aktive Regeln unverändert. Drei isolierte Varianten: reguläre Sätze 50/30/15/5 %, halbe reguläre Sätze (Sensitivität), keine zusätzliche Cut-Schuld bei echten Auto-Cuts. Bereits bestehende Schuld bleibt in allen Varianten voll anrechenbar; freiwillige Cuts bleiben unverändert.

## Inputs, Methode und Grenzen

- Main 45f541f317016b3e8b0e79173d1e54078c5bc7b3, 25.12.2026, Woche 16, letzte gewertete Woche 15. League.json SHA caa01f69a557e3ea16c5515c3a93e76af79b2032, TeamCapOutlook.json SHA 3eca872c6a17282152c58c23dbeb1677a3bf4b82 (206 aktuelle Spieler, inklusive IR/Taxi, keine doppelten Einträge). Spielerzuordnung via kanonische Draft-/Transaktions-/NFL-Roster-Refs und valuation week15 (SHA 8ef2ea8a1e080bb4de02ad9e702d1948b7149358). 6/6 published current und projected Top20-Summen **und vollständige Auto-Cut-ID-Reihenfolgen** reproduziert.
- Tenure: jüngster abgeschlossener Zugang via Draft oder Transaktion in 2024–26, 206/206 zugeordnet. 2026 Deadline 30.06. gemäß Metadaten, 2025 30.06. als CP8.11-Modellannahme; Deadline-Outlook **als ob heute**, nicht überstandene künftige Deadline zählen. Keine echten neuen Schulden.
- Drei Preiswelten: heutige veröffentlichte Salaries/Cap 428,89 Mio. (S0 und Full-Salary); vorläufige SalaryProjected/Cap 440,28 Mio. (S0 und Full-Salary); ältere CP8.4 A-T1-Preise und eingefrorener Markt-Cap 449,93 Mio. auf heutigen Kadern (alle 206 per normalisiertem Namen und S0-Preisabweichung <=2 zum früheren Snapshot reconciliert). A-T1 repräsentiert **nicht** das bevorzugte CP8.18-Profil mit 42er-Kurve/individuellen Laufzeiten/Floor, daher isolierter Schuldtest bei konstanten Preisen, kein finaler Liga-Outlook 2028.
- Schuldszenarien: null; CP8.11 historisches Post-Deadline-Cut-What-if Stand 23.12. (alter Salary, nicht real entstandene Schuld); zusätzlich 10 bzw. 25 % des Caps als synthetische Überzugsschuld, keine Rekonstruktion historischer neuer Überzugsformel; isoliert 105 % des Caps bereits gebuchte Schuld als Extremtest.
- Auto-Cut immer aktuell sechstteuerster Spieler; falls fünf verbleiben und nicht legal, absteigend höchste Salary als vorgeschlagene Fallback-Reihenfolge. Recalculate nach jedem Cut inkl. neuem Dead Cap. Full-Salary inkl. IR. Kein Käufer, Trade, freiwilliger Cut oder echte Annahme eines Angebots; Verkäufer-Brutto/Netto, Käufer nicht anwendbar, Roster/Restschuld/Resetbedarf pro Cut in Ergebnissen; kein neues Buy-/Trade-/Repricing-Event. Schuldreset nach vollständiger Abwicklung dokumentierter Reformvorschlag, keine aktive Sanktion. 105%-Stress muss alle Kader leeren und dennoch rechnerische Restschuld erkennen. Kein Forecast oder Nachweis von tatsächlichem Verhalten.

## Aktueller Outlook

| Team | Spieler | Aktuell Top20 | Heute alle | Projected Top20 | Projected alle | A-T1 ältere Reformpreise |
|---|---:|---:|---:|---:|---:|---:|
| Mighty Giants | 37 | 440,5 | 496,9 | 487,0 | 580,8 | 588,4 |
| Ruhr Valley Packers | 32 | 443,6 | 485,4 | 465,8 | 530,1 | 572,1 |
| Just Bill | 35 | 540,3 | 590,7 | 573,9 | 648,2 | 690,7 |
| Mammoth Marauders | 34 | 484,3 | 528,5 | 487,9 | 568,8 | 603,9 |
| DennisLACards | 33 | 328,3 | 334,6 | 360,6 | 404,7 | 401,1 |
| TimpaBay | 35 | 461,8 | 500,0 | 493,8 | 556,2 | 591,5 |

Alle Werte Mio. $. Heutiger S0-Ausblick: 13 Auto-Cuts, vorläufiger S0-Projected 17. Vollanrechnung bei aktuellen Preisen: 28 normale vs 18 gebührenfreie Auto-Cuts, bei vorläufigen Preisen 40 vs 26, jeweils ohne Schuld. Keine echten Obliegenheiten aus Forschungsrechnung.

## A-T1, Auto-Cut-Gebühr isoliert

| Team | Null Schuld, normal | Null Schuld, frei | Historisches Cut-What-if, normal | Historisches Cut-What-if, frei |
|---|---:|---:|---:|---:|
| Mighty Giants | 8 | 6 | 12 | 8 |
| Ruhr Valley Packers | 9 | 6 | 21 | 12 |
| Just Bill | 17 | 9 | 27 | 11 |
| Mammoth Marauders | 13 | 7 | 15 | 8 |
| DennisLACards | 0 | 0 | 0 | 0 |
| TimpaBay | 9 | 6 | 11 | 7 |
| **Summe** | **56** | **34** | **86** | **46** |

| A-T1 Szenario | Regulär | Halbe Gebühr | Keine Gebühr | Teams, letzte fünf betroffen (regulär / halb / frei) |
|---|---:|---:|---:|---:|
| keine bestehende Schuld | 56 | 42 | 34 | 0 / 0 / 0 |
| CP8.11 Cut-What-if | 86 | 58 | 46 | 0 / 0 / 0 |
| dito + 10 % Cap-Schuld | 119 | 86 | 65 | 2 / 0 / 0 |
| dito + 25 % Cap-Schuld | 165 | 138 | 103 | 5 / 2 / 0 |
| Schuld allein 105 % Cap | 206 | 206 | 206 | 6 / 6 / 6 |

Ohne bestehende Schuld: 325,2 Mio. zusätzliche Auto-Cut-Schuld bei regulärer Gebühr, 136,6 Mio. bei halber. Mit historischer Cut-Schuld: 440,1 bzw. 171,3 Mio. Zusätzliche Gebühr führt zu einer Cut-Kaskade, selbst ohne davor entstandene Überzugsschuld. In 105%-Stress bleiben je Team mit Ausnahme der Auto-Cut-Gebühr noch 22,50 Mio. Restüberhang (5 % Cap); alle Spieler verloren, regulärer Reset danach gemäß Präferenz, kein Rückgabeautomatismus. Alle Modellfälle numerisch bis zum Cut-Endpunkt geprüft.

### Beispiel Mighty Giants, ohne bestehende Schuld, A-T1

588,43 Mio. vs Cap 449,93 Mio. Die ersten sechs erzwungenen Cuts: Saquon Barkley, Kenneth Walker III, Davante Adams, Jayden Daniels, D'Andre Swift, Malik Nabers. Ohne zusätzliche Cut-Schuld bleibt 432,29 Mio. Payroll (17,64 Mio. unter Cap). Regulär führen dieselben sechs Cuts noch nicht zur Compliance; zusätzlich Jeremiyah Love und Colston Loveland. Nach acht Cuts verbleiben 443,59 Mio. Belastung inklusive 45,66 Mio. neuem Dead Cap. Das ist ein illustratives eingefrorenes Roster, keine Cut-Empfehlung.

## Schlupfloch und Empfehlung zur Diskussion

Fee-Free ist kein kostenloses Umschichten: bestehende Schulden bleiben, erzwungene Spielerwahl (Rang 6) ist nicht gestaltbar *innerhalb* der Auto-Cut-Sequenz; außerhalb können Manager die Reihenfolge durch vorherige legitime Moves beeinflussen. Gecuttete Rookies verlieren wie sonst den Fixvertrag, Preis-Floor bleibt, kein Rückgaberecht. Trotzdem entsteht ein **echter Warteanreiz**: Wer exakt die automatisch entfernten Spieler freiwillig vor derselben Deadline cutten würde, vermeidet durch Abwarten deren Cut-Kosten. Bei 34 gebührenfreien Cuts in A-T1/Nullschulden wären dies theoretisch 238,3 Mio. zusätzliche Cut-Schuld im Vergleich derselben Spieler bei freiwilligen Cuts und gleicher Tenure, nicht frei verfügbares Folgejahrgeld (Reset). Historisches Schuld-Szenario 294,1 Mio. über 46 Cuts. Daher Ausnahme ausschließlich für tatsächlich mechanisch nötige Commissioner-Cuts am verbindlichen Termin; keine frei wählbare gebührenfreie Entlassung, keine Rückerstattung früherer Schulden. Bewusster Trade-off: die höhere Strafe verhindert Warteanreiz, führt aber zu mehr Zwangsverlusten. Halbgebühr reduziert Kaskade, beseitigt Warteanreiz nicht. Vorschlag: echte Auto-Cuts ohne zusätzliche Cut-Gebühr als bevorzugte Diskussionsoption, bei voller Sichtbarkeit und bewusst akzeptiertem Warteanreiz; keine neue Regel ohne Robert/Marcel/Liga. Kein Nachweis realer Strategiereaktion.

Reproduktion: `python cp8_19_auto_cut_outlook.py 2026-12-25-cp8-19-roster-input.json > 2026-12-25-cp8-19-auto-cut-results.json`. Eingefrorene Eingaben enthalten alle Spielerzeilen/aktuellen veröffentlichten Outlooks, Ausgaben alle Cut-Sequenzen und Restschulden. Kein produktiver App-Outlook implementiert. Finale 42-Pick-/Performance-Preise, Übergänge und gezielte Einzelüberzugs-/50+5-Validierung bleiben erforderlich.


### CP8.19 – Entscheidung Robert: keine Zusatzgebühr bei Zwangs-Cuts; ganzjähriger Cap als Fairnessmechanismus (25.12.2026)

Robert akzeptiert bewusst die in CP8.19 untersuchte gebührenfreie Variante einschließlich des dokumentierten Warteanreizes. **Nur mechanisch notwendige Commissioner-Auto-Cuts an der verbindlichen Cap Deadline lösen weder zusätzliches Cut-Dead-Cap noch separate Überzugsschuld aus.** Alle vorher gebuchten Schulden bleiben bis zur Abrechnung voll anrechenbar; keine frei wählbare gebührenfreie Abgabe, kein Erlass vor Abwicklung, kein automatisches Rückgaberecht. Freiwillige Cuts behalten 50/30/15/5 %, Trades ohne Cut-Gebühr, Rookie-Festvertrag endet auch beim Zwangs-Cut, zeitlich begrenzter ursprünglicher Floor bleibt. Die erzwungene Abgabe selbst ist die Sanktion; Reihenfolge (zunächst jeweiliger sechsthöchster Spieler), Fallback und Reset wie im Deadline-Outlook beschrieben. Das alte Autocut-Modell und frühere Forschungsmethoden bleiben historische Evidenz.

**Zentrale Erklärung für Marcel und Liga: DennisLACards und der gemeinsame Markt.** CP8.19 bei aktuellen Gehältern (25.12., W15 vollständig): Dennis 334,6 Mio. Full-Salary gegenüber 428,89 Mio. Cap, rund 94,3 Mio. Spielraum; Mighty Giants 496,9 Mio. (rund 68 Mio. über Cap). Beim älteren A-T1-Preistest (nicht finales Reformgehalt) Dennis 401,1/449,93 Mio., keine Auto-Cuts; fünf andere Teams müssen ohne vorhandene Schuld bei mechanischen gebührenfreien Cuts insgesamt 34 Spieler abgeben. Ein nur jährlich wirksamer Cap erlaubt zunächst bessere Saisonchancen durch Überziehung; nach Ausgleich gelangen freigesetzte Spieler auf den gemeinsamen Markt. Auch zuvor überziehende Teams können nach dem Reset wieder bis zur gleichen Cap-Grenze wirtschaften. Die Budgetdisziplin vor der Deadline wird dadurch weniger belohnt als unter einem ganzjährig wirtschaftlich relevanten Cap. Nicht behaupten, dass Dennis gar keinen Vorteil hat: Handlungsspielraum, potenzielle Käuferposition bei Trades, vorhandene Spielerqualität, Waiver-/Draft-Zugang können sich unterscheiden; kein garantierter sportlicher Vorteil, kein Vorrang beim Zugriff. Es werden gleiche finanzielle Obergrenzen geschaffen, keine gleichwertigen Kader.

**Anschauliches normiertes Beispiel (nicht realer Roster):** Cap 100, diszipliniertes Team 90, Überzieher 120. Ohne gebuchte Überzugsschuld muss der Überzieher vor Reset mindestens 20 Salary abgeben, mit zuvor verursachter 20er Überzugsschuld mindestens 40 (vereinfachter kontinuierlicher Salary, keine freiwilligen Cut-Schulden; tatsächliche Spieler unteilbar). Nach Reset hat er wieder Budget, aber mindestens 20 mehr Salary an bestehenden Spielern verloren; freigewordene Spieler stehen am gemeinsamen Markt offen, keine automatische Rückkehr. Ruhiges Wirtschaften schützt Assets und schafft Verhandlungsspielraum über die ganze Saison; Überziehen bleibt als bewusste sportliche Wette möglich, der Preis verschwindet aber nicht durch spätere Trades. Auch Fee-Free-Auto-Cuts heben vorher gebuchte Überzugsschuld nicht auf. Kein Übertragsvorteil im Folgejahr und kein künstliches Rebuild-/Marktprivileg. Diese Gegenüberstellung ist ein Pflichtbeispiel im PDF; mit finaler Preislogik und realen Rosters erneut konkretisieren. Keine neue Modellrechnung oder Produktivänderung durch diesen Nachtrag; Robert-Präferenz, kein Ligabeschluss.
