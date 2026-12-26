# CP8.21–CP8.22 – Neue Hauptvariante: leistungsbasierter Top-25-Cap (26.12.2026)

**Status:** Am 26.12.2026 von Robert ausdrücklich als neue bevorzugte Reformvariante für die gemeinsame Diskussion mit Marcel und den sechs Managern bestätigt. Forschungsentscheidung, **keine geltende Ligaregel, keine Ratifizierung, keine Implementierungs- oder Mergefreigabe.** [Issue #1344](https://github.com/Lolindhir/fantasy-app/issues/1344) · [Draft PR #1576](https://github.com/Lolindhir/fantasy-app/pull/1576). Ersetzt hinsichtlich Cap-Basis, Rookie-Maximum und Timing-Präferenz die CP8.20-Hauptvariante vom 25.12.; deren Daten, PDFs und alternative Annahmen bleiben historische Evidenz.

## 1. Was wir ermöglichen wollen – Erklärung für die Manager

Unsere sechs Teams teilen sich wirtschaftlich einen Markt von 150 hochwertigen Spielern. Jedes Team erhält das durchschnittliche Leistungsgehalt von 25 dieser Spieler als gemeinsames, frei einsetzbares Budget. **Das ist keine Anzahlgrenze und kein Anspruch auf 25 bestimmte Stars.** Ein Team kann das Budget auf 25 teure Spieler konzentrieren und damit einen starken Championship Run versuchen. Es kann ebenso ungefähr 20 hochwertige Spieler halten, weitere Kaderplätze für Nachwuchs und Backups nutzen und Budget für Verletzungsersatz, Trades, Dead Cap und zukünftige Entscheidungen freihalten. Ein gut zusammengestellter 30–35er-Kader ist eine plausible Strategie; 40–45 Spieler sind bei bewussten Trade-offs und günstiger Spielerentwicklung ebenfalls möglich. 50 reguläre Plätze sind ein Maximum, keine Garantie der Finanzierbarkeit.

Das Ziel ist nicht, kleine Kader zu erzwingen, sondern dauerhaft kostenlose Konzentration wertvoller Spieler zu verhindern. Gutes Draften und Entwickeln soll wirtschaftlich belohnt werden. Manager müssen nicht manuell rechnen. Die App zeigt Performance- und tatsächliche Gehälter, Vertragslaufzeit, Cap Space, Schulden, Draft-Gehälter und den permanenten Deadline-Outlook.

## 2. Bestätigtes Profil und technische Abgrenzung

| Thema | Neue Hauptvariante |
|---|---|
| Marktindex | 150 höchste **reine** Performance Salaries aller Marktspieler (vor Rookie-Festpreis, Rookie-Floor und allgemeinen Minimum-Aufschlägen), Summe / 6 = gemeinsamer Cap; Faktor exakt 1,0. Keine Kicker-Ausnahme. |
| Performance Salary | Historie, Positionskritikalität und A-T1-Kurve wie CP8.20. Normaler abrechenbarer Performance-Preis einschließlich allgemeiner Mindestregel separat. |
| Tatsächliches Salary | Festvertrag: vereinbarte jährliche Vertragsstufe; Cut oder Fantasy-undrafted: Performance-Preis mindestens noch gültiger Rookie-Floor; nach ursprünglicher Vertragslaufzeit nur Performance-Preis. Die allgemeine Minimum-Regel bleibt zu beachten. Alle gehaltenen Spieler inklusive IR zählen vollständig. |
| Rookie | Maximum **2,0 %** des maßgeblichen Vorjahres-Caps, nicht 3,5 %. Aktuelle Referenz: 42 Picks, 65 % Fantasy-/35 % NFL-Draftposition, Potenzexponent 3,5, Ende 0,30 %, undrafted 0,25 %. Fantasy-undrafted unmittelbar Performance mit NFL-Floor (kein Fixvertrag). Die potenzförmige Kurve ist die präferierte Testform, Runde-für-Runde-Staffel nur mögliche spätere Vergleichsoption, keine neue breite Suche. |
| Verträge | 7 freiwillige Runden, Fixdauer 3/3/3/4/4/5/5, Startpreis-Staffel 100/125/150/175/200 %; Trade erhält, Cut beendet unwiderruflich. Originalzeitraum begrenzt Floor; historische Rookie-Dollaranker unverändert für eingefrorene Tests. |
| Kader | 50 regulär + 5 IR, kein Taxi; voller Salary-Verbrauch. |
| Überziehung und Cut | Jeder neu verursachte marginale zusätzliche Überzug privat gebucht, auch unter früherem Höchststand. Freiwilliger Cut 50/30/15/5 % nach 0/1/2/3+ überstandenen Cap Deadlines. Fee-freier mechanischer Auto-Cut, zunächst jeweils sechsthöchstes Salary; finaler Extremfall auch restliche fünf. Vollständige gebuchte Schuld an Deadline, danach Reset. Permanenter hypothetischer Cut-Outlook. |
| Einführung | Robert hält aufgrund der stimmigeren Übergangszahlen **bereits 2027 für denkbar**, spätestens 2028 als persönliche Zielvorstellung; 2027 nur bei gemeinsamem Beschluss, belastbarer Übergangsprüfung und rechtzeitig umsetzbarer App. 2027 nur Kadererweiterung bei heutigem Salary / Vollreform 2028 bleibt eine ernsthafte gestufte Option. Modellwahl und Zeitpunkt getrennt abstimmen. |

**Einseitige Kopplung:** Performance erzeugt den Cap; der Vorjahres-Cap bestimmt die neuen Rookie-Dollarpreise. Rookie-Festpreise beeinflussen nicht mehr den Markt-Cap. Die allgemeine Altersminimum-Regel ist ebenfalls nicht Teil des reinen Performance-Marktindex. In W15 sind für die oberen 150 die reinen und minimumergänzten Performance-Preise exakt gleich; die Berechnung prüft das. Ein etablierter Spieler (J4) mit P=0 kostet bei konstantem Cap 0,40 %, ein beidseitig undrafted ohne Performance im ursprünglichen 3-Jahres-Floor 0,25/0,3125/0,375 %. Dadurch bleibt letzterer günstiger (bei 428,89 Mio.: 1,07/1,34/1,61 vs 1,72 Mio.). Bei stark fallenden historischen Cap-Ankern kann die gewünschte Reihenfolge verletzt werden; exakter dynamischer Underfloor-Schutz ist offen und darf den Performance-Anstieg guter undrafted Spieler nicht deckeln.

## 3. Warum die 2-%-Kurve?

Die bisherigen 3,5 % waren NFL-inspiriert, aber ungeeignet als verpflichtende Größenordnung für die Fantasy-Liga: Draftkapital selbst ist schon knapp, aktive Rookies waren vorher im ersten Jahr kostenlos. Eine höhere Draftposition soll einen Preisaufschlag haben, aber ihr Entwicklungserfolg muss über mehrere Jahre einen möglichen Vertragsvorteil erzeugen. Das Senken des Maximums auf 2 % bei gleichbleibendem unteren Ende lässt späte Picks günstig. Eine lineare 2-%-Kurve ist nicht automatisch günstiger: sie verteuert vor allem mittlere/späte Picks.

| Beispiel (Startgehalt in Mio., tatsächliche historische Draftpositionen und Cap-Anker) | 3,5 % | 2 % |
|---|---:|---:|
| Carnell Tate | 14,65 | 8,39 |
| Jeremiyah Love | 14,11 | 8,10 |
| Ashton Jeanty | 14,50 | 8,30 |
| Colston Loveland | 12,07 | 7,01 |
| Omarion Hampton | 12,91 | 7,46 |
| Tyler Warren | 8,84 | 5,29 |
| Chris Bell | 4,21 | 2,84 |
| Antonio Williams | 4,72 | 3,11 |
| Jaxson Dart | 5,34 | 3,44 |
| Jacory Croskey-Merritt | 1,40 | 1,34 |

Love über drei Jahre: 14,11/17,64/21,17 = 52,92 Mio. gegen 8,10/10,13/12,15 = 30,38 Mio. 2027 Schattenpreis Love 10,13 vs Performance 3,17 (Risiko); Jeanty 12,45 vs 18,80, Dart 5,15 vs 10,80 (wirtschaftlicher Vorteil). Keine NFL-Prognose; keine Aussage über zukünftige Karriere. 30 tatsächliche Picks 2026 plus 12 hypothetische späte NFL-undrafted Picks kosten je Team im ersten Jahr 34,17 Mio. bei 3,5 %, 27,85 bei 2,70 %, 24,06 bei 2,22 %, 22,32 bei 2 %, 21,53 bei 1,90 %. Lineare 2-%-Kurve: 35,06 Mio. (identischer Anchor, reale fünf Runden bzw. Modellannahme R6/7). Die früheren Sensitivitäten 0,9/0,95/1,0 und 2,70/2,22/1,90 % waren Vorstufen, keine alternativen aktuellen Regeln. Vollständige 42er Kurve und 2026–28 Varianten in curve_results.json.gz.

## 4. Gleiches Budget, unterschiedliche Kaderstrategie

12 Nicht-Kicker-Starter + 5 hochwertige Backups = 17 teure Leistungsträger, 1 Kicker. Rookies aus mehreren Jahrgängen statt nur günstiger Jahr-1-Preise. Für den repräsentativen 35er: 3 R1 (J1/2/3), 5 R2/3, 8 R4–7/undrafted aus mehreren Jahrgängen, 1 weiterer etablierter Backup. Bei 30: 2/5/5/0; 40: 3/5/10/4; 45: 3/5/10/9. Positionen und Vertragsalter modelliert, nicht vorgeschrieben. 17 etablierte Nicht-Kicker (Top102 mit J4+ ohne laufenden Rookie-Floor) 452,27 Mio.; Kicker 12,25 Mio.; beobachteter Mittelwert 40 etablierter gehaltene Reservespieler außerhalb der Top120: 6,80 Mio. Rookie-Rundenmittel aus 2025/26, R6/7 = NFL-undrafted Annahme. Einerseits steigt mit höherem Cap der Rookie-Anchor; andererseits können große Kader durch günstige erfolgreich entwickelte Starter günstiger als diese standardisierte Rechnung werden.

| Kadergröße | Budget für 17 Leistungsträger beim **gleichen** 2027-Top25-Cap 540,80 | Ø pro Spieler | vs 35er |
|---|---:|---:|---:|
| 30 | 463,65 | 27,27 | +31,46 |
| 35 | 432,19 | 25,42 | 0 |
| 40 | 403,46 | 23,73 | −28,73 |
| 45 | 369,44 | 21,73 | −62,75 |

Bei modelliertem Kern von 452,27 Mio. wären 30 machbar (+11,38), 35 brauchen 20,08 günstigeren Kern, 40 48,81, 45 82,83. Das ist die eigentliche strategische Opferrechnung; kein Anspruch auf vollständigen 50er-Kader und keine separaten Quoten/Budgets. Die frühere 567,02-Mio.-Illustration (Top20 Performance ×1,15) gab für 30/35/40/45 Kernbudget 486,71/454,06/424,92/390,91 Mio.; sie ist **nicht** der neue Cap. Beispiel rein wirtschaftlich: Breece Hall 16,92 → Derrick Henry 42,30 (+25,38), Jakobi Meyers 14,08 → DeVonta Smith 21,77 (+7,69), also rund 33,07 Mio. für zwei Upgrades; um mehr Entwicklung zu finanzieren Tee Higgins 31,91 → Jaylen Waddle 12,05 (−19,86), Smith → Meyers (−7,69). Keine Empfehlungen oder tatsächliche Trade-Zustimmung.

## 5. Realer Wochen-Replay 2026: Ist ein 25-Star-Kader dominant?

Quelle: Main 45f541f317016b3e8b0e79173d1e54078c5bc7b3, abgeschlossene Wochen 1–15; canonical Snap-counts, Wochenroster, Verletzungsberichte, NFL-Schedule, PlayerWeekFantasy Actual/Projection, alle Blob-SHAs/kompakte Eingabe in weekly_inputs.json.gz. Vor-2026-Performance aus 2023–25; perspektivische Rookie-Verträge mit 2 %. W1 NFL-Roster-Evidenz (ACT/INA/RES/DEV/EXE), bekannte retired/ohne NFL-Roster ausgeschlossen; keine Auswahl nach späterer Verletzung oder Punkten. Ein beobachteter Snap/Score belegt Teilnahme, Bye aus Spielplan und positiver Teamzuordnung inkl. gleicher Nachbarwoche; ansonsten Out mit Verletzungsangabe, RES/R01 getrennt (keine Diagnose), übrige/unklare Absenz getrennt. Kicker über Special Teams. 2 QB, 2 RB, 2 WR, 2 TE, 4 FLEX RB/WR/TE, 1 K. Seed 1344, je 500 unabhängige zulässige Zufallsportfolios (insgesamt 2500); kein gemeinsam realisierbarer sechs-Team-Draft. 25er 99–100 % Cap verbraucht; 30/35er 94–97 % bzw. 35er vorsichtig 92–95 %. Elite aus Top150 bzw. Top120; Tiefe von außerhalb Top150 mit vorab definierten Positionsquoten und 9-Mio.-Preisgrenze, gewichtete Stichprobe nach Ex-ante-Performance/Rookie, nicht nach späteren Ergebnissen. 2026 Cap 529,124 Mio. / Top20 482,881 Mio. (2027 540,803 vs 493,057 Mio.). 

| Strategie | Ø Cap Space Mio. | Ø Spieler tatsächlich einsetzbar/Woche | Wochen mit Nicht-K-Lücke je 15 | Kader mit ≥1 Nicht-K-Lücke | Wochen mit beliebiger Lücke | Bestball P/W | projektion* P/W |
|---|---:|---:|---:|---:|---:|---:|---:|
| 25 Elite / 1 K | 2,58 | 19,10 | 0,826 | 53,0 % | 1,888 | 208,82 | 184,73 |
| 25 Elite / 2 K | 2,56 | 19,32 | 1,690 | 71,6 % | 1,732 | 207,57 | 183,18 |
| 20 Elite + 10 | 23,61 | 21,52 | 1,024 | 49,6 % | 1,202 | 205,47 | 180,77 |
| 20 Elite + 15 | 23,95 | 24,36 | 0,880 | 42,4 % | 1,066 | 208,50 | 179,60 |
| 20 Elite + 15, mehr Reserve | 34,44 | 24,26 | 0,950 | 44,6 % | 1,156 | 206,69 | 177,93 |

*Bestball nachträglich optimal, Projektion wählt unter tatsächlich Teilnehmenden (Teilnahme-Orakel). Keine tatsächliche Manager- oder Championship-Simulation. 25/1K hat pro Woche im Mittel 5,90 nicht einsetzbare Spieler (1,17 Out-Verletzungsberichte, 1,48 RES/R01, 1,60 Bye, 1,40 sonstige, 0,25 unbekannt). Die 25/2K-Positionierung hat 4 statt 5 QB, nicht allein kausale Wirkung eines zweiten Kickers; nur 7 K in den Top150. 25er hat konkurrenzfähige Punkte, aber keine eindeutige Dominanz. Wochen 10/11: 10,8/19,2 % 25/1K Nicht-K-Lücke gegen 5,8/6,8 % 35er. Beispiel Week10 (527,96 Mio.): 4/5 QB, 2/6 RB, 4/9 WR, 2/4 TE, 1/1 K spielten; trotz 13 Aktiver zwei FLEX leer. Die aggregierte Stichprobe ist sensitiv auf Positionen, Marktverfügbarkeit, unbekannte Ausfallgründe und eine einzige Saison.

**Cap-Raum:** 8-Mio.-Ersatzspieler ohne Cut: 25er (2,58 Space) → −5,42 zusätzlicher Überzug/Schuld; 35er (23,95) → +15,95. Freiwilliger Cut eines 10-Mio.-Spielers mit 50 % Gebühr gibt netto 5 Mio.; nach 8-Mio.-Ersatz verbleibt −0,42 bzw. +20,95. Kein historischer Schuldvorgang, kein tatsächliches Angebot. Konkrete reguläre Slots 25/30/35 <=50, keine IR-Verschiebungen oder laufende Transaktionen nachgespielt.

## 6. Aktuelle sechs Kader (26.12., W16 / W15 abgeschlossen)

Aktuelle League.json Blob 444f1402cf2b93dd304fcdf31c3275dcf158bd29; TeamCapOutlook.json c25d3c2130ef04c3d4e3f997742ba39f5be58331; W15-Preissnapshot CP8.20 (894 Marktspieler, 206 eindeutige gehaltene Spieler, alle Gehälter und 6/6 veröffentlichte heutige und projizierte Top20-Summen exakt abgeglichen). Swift-Trade Mighty Giants → Ruhr Valley Packers enthalten. Regulär/IR inklusive ehemaliger Taxi-Spieler. Alte 2026 Cap 428,891 Mio.; neue 529,124. Legacy 2027 projected 440,284; neue 540,803. 2027 ist eingefrorene Schattenrechnung; 2028 nur eingefrorene Alterung/Vertragsablauf (keine NFL-Ergebnisse 2027).

| Team | Regulär/IR | heute Space | neue 2026 Payroll | 2026 Space | 2026 Cuts | legacy 2027 Space | neue 2027 Payroll | 2027 Space | 2027 Cuts |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Mighty Giants | 31/5 | +1,92 | 519,17 | +9,95 | 0 | −32,67 | 587,90 | −47,10 | 2 |
| Ruhr Valley Packers | 29/4 | −27,83 | 565,09 | −35,97 | 1 | −40,70 | 591,96 | −51,16 | 3 |
| Just Bill | 31/4 | −111,42 | 650,09 | −120,96 | 5 | −133,64 | 685,46 | −144,66 | 5 |
| Mammoth Marauders | 32/2 | −55,42 | 552,76 | −23,64 | 1 | −47,66 | 583,41 | −42,61 | 2 |
| DennisLACards | 30/3 | +100,59 | 343,03 | +186,10 | 0 | +79,69 | 387,99 | +152,82 | 0 |
| TimpaBay | 30/5 | −32,89 | 534,92 | −5,79 | 1 | −53,48 | 571,79 | −30,99 | 1 |

Mio. Alle gehaltenen Spieler einschließlich IR; keine historische Schuld fiktiv zugewiesen. 2026: 8 hypothetische Auto-Cuts statt 34 (ursprüngliches Modell). 2027: 13 statt 38 ursprünglicher Reform, statt 23 bei reinem Performance-Top20/2 %. Zusätzliche 10 % Cap-Schuld: 23 statt 13. 2027 Top150-Besitz 22/23/22/24/18/20, 21 im Markt; kein harter Mengen-Cap.

| Team | 2027 hypothetische Auto-Cuts in Reihenfolge (Mio.) | Space nach Reset |
|---|---|---:|
| Mighty Giants | Saquon Barkley 29,48; Kenneth Walker III 28,50 | 10,88 |
| Ruhr Valley Packers | Nico Collins 26,81; D'Andre Swift 24,25; Jameson Williams 22,64 | 22,55 |
| Just Bill | Chuba Hubbard 39,36; Dak Prescott 38,99; Brock Bowers 32,45; Lamar Jackson 29,07; Chris Olave 25,14 | 20,35 |
| Mammoth Marauders | George Kittle 30,03; Jalen Hurts 25,46 | 12,87 |
| DennisLACards | – | 152,82 |
| TimpaBay | Tee Higgins 31,91 | 0,92 |

2026 entsprechende Cutliste: Packers A.J. Brown; Just Bill James Cook, Dak Prescott, Keenan Allen, DJ Moore, Chris Olave; Mammoth George Kittle; TimpaBay Matthew Stafford; Giants/Dennis keine. **Keine Handlungsempfehlung oder tatsächliche Cut-Vorhersage.** Vollständige Spielerlisten und alle 2026/27/28 Cap-Outlooks im Ergebnisarchiv.

Dennis könnte im rein hypothetischen 2027-Markt nach Abwicklung Barkley (29,48), Hurts (25,46), Higgins (31,91) für 86,85 Mio. aufnehmen und rund 65,97 Mio. Space behalten; 30 reguläre Plätze +3 =33 <=50, ohne neue Überzugsschuld, sofern verfügbar, freiwillig gewählt und Draft/FA-Regeln erlauben. Andere Manager können konkurrieren; keine garantierte Reihenfolge oder Käuferzustimmung. Gute wirtschaftliche Planung schützt Assets, gibt Optionen, nicht einen Anspruch auf konkrete Spieler.

## 7. Bewertung, Grenzen und nächste Schritte

- Nordstern 1/2: langfristige Chancen und belohntes Management – Rookie Vertragsvorteile und unterschiedliche wirtschaftliche Strategien plausibler, aber Langzeit-Aufholbarkeit offen. 3/4: dauerhafte Konzentration muss angreifbar bleiben; 13 Auto-Cuts trotz mehr Budget, zusätzlicher Cap-Schuld-Stress wirksam. 5: aktive strategische Wahl zwischen Gegenwart/Tiefe/Nachwuchs. 6: klare Erklärung, automatisierbare App-Beträge, unveränderte Deadline-Kontrolle. Kein Beweis langfristiger Titelverteilung oder quantifizierter Vollzugsaufwand.
- Fünf Finanzachsen: (1) Auto-Cuts fee-free, Nettoentlastung = Gehalt, keine Trade-Entlastung unterstellt; freiwilliges Beispiel netto 5 Mio. (2) Käuferbeispiel Dennis 86,85 Mio./+3 Slots/keine neue Schuld, keine tatsächlichen Käufer oder Angebote. (3) Reale 206 Spieler, Regular/IR belegt; 50+5 Kapazität kein Garantieanspruch, Replay nur unabhängige feste Kader. (4) Startschuld im Freeze 0, mechanische Cuts keine neue; +10 % gedateter hypothetischer Schuldschock; keine ligaweite dynamische Schuldkonzentration oder echte Transaktionssequenz untersucht. (5) Deadline begleicht vollständige gebuchte Schuld und danach Reset; kein Folgejahr-Refinanzierungsmodell, keine Prognose zukünftiger Cap-/Dead-Cap-Beträge. Extreme alle Spieler verlieren/Restschuld und Reset bleiben dokumentierter CP8.20-Hard-Failure. Keine neuen Sanktionen.
- Gezielter Langzeitvergleich Top20/25/30, 2 %-Kurve und neue **reine** Performance-Cap-Basis, konstante exogene Welten, volle Salary-Anrechnung + 50/5, realistische Draft-/FA-/Trade- und marginale Schuld-/Cut-Regeln; 5/10 Jahre, Managementvorteil, Startbesitz-Persistenz, Kader-/Top150-Konzentration, Starter- und FA-Qualität, Hard-Failure, Rookie-Überleben, Käuferliquidität und Schulden; Vergleich bisheriger CP8.16 nicht als neuer Nachweis verwenden. Nicht jetzt breite alternative Modellforschung starten.
- Offene Details vor Ligabeschluss: Übergangsverträge (retro/neue Jahrgänge, historische Cuts und Grid, Anker), Underfloor bei sinkendem Cap, exakte Extremfall-Reihenfolge/Gleichstände, technische atomare Stichtage und Vollzug, Modell und Einführung separat. 2027 als mögliche Einführung erst nach belastbarer Prüfung, Marcel-Kritik und Votum der sechs Manager; 2028 gestufte Option. Kein produktiver Edit, kein Merge.
- **PDF-Status:** Das bisherige 50-seitige Paket vom 25.12. ist historischer CP8.20-Stand mit 0,9/3,5 %, nicht mehr als aktuelle Hauptvariante freigeben. Dieses neue Dokument ist die verbindliche Forschungsfortschreibung; eine aktualisierte Manager-PDF-Fassung nach gezielter Langzeitprüfung und Entscheidungsgates bleibt offen. Keine Drive-Freigabeänderung.

## 8. Reproduktion

In diesem Ordner (Python 3, Standardbibliothek; ältere CP8.20-Daten/Script im Nachbarordner; keine Netzwerkabhängigkeit):

```sh
python cp8_21_curve_sensitivity.py > curve_results.json
python cp8_21_weekly_replay.py
python cp8_22_live_top25.py
python cp8_22_reference_rosters.py > reference_rosters.json
```

Die JSON-Ergebnisse der ersten drei Skripte wurden gegen die zuvor im Chat berechneten Resultate strukturell auf Gleichheit geprüft; archiviert komprimiert (gzip, mtime=0) als curve_results.json.gz, weekly_result.json.gz, cp8_22_live_top25.json.gz. reference_rosters.json enthält beide gleichbudgetierten Beispielwelten. weekly_inputs.json.gz enthält kompakte echte Wochenfakten und Git-Blob-Referenzen. Die älteren CP8.20-Ergebnisse bleiben unverändert. Keine Simulationsannahmen werden nachträglich als aktive Regeln umgedeutet.
