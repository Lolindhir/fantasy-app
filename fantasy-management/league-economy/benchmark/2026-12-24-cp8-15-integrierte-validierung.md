# CP8.15 – Integrierte Mehrjahresvalidierung und Kalibrierung

Stand 24.12.2026 · Research only · Refs #1344 · keine Ligaregel, keine produktive Änderung.
Quellen: CP8.1/CP7e und CP6r eingefroren; aktuelles bevorzugtes Paket nach Review-Commit e6b6df0. Die bisherigen CP8.5/11/12/14-Artefakte bleiben unverändert. Dieses Ergebnis ergänzt, ersetzt aber nicht die historischen Messungen.

## 1. Hauptbefund und Empfehlung

Die Überzugsschuld wirkt als nachgelagerter Cap, und der Skill bleibt positiv. **Die Kombination aus voller Anrechnung, 0,9 Markt-Cap, Cut-Dead-Cap und 100 % neuer Überzugsschuld ist unter den getesteten Modellentscheidungen jedoch zu belastend, um bereits eine fertige Kalibrierung zu behaupten.** Insbesondere weniger Rookie-Bindung und vier nicht bestandene Deadlines sind Warnsignale. Keine globale Aussage über Insolvenz einer echten Liga.

Roberts bevorzugte Architektur bleibt sinnvoll als Diskussionsmodell. Eine Reduktion der Überzugsbelastung auf 50 % ist kein klarer Gewinn: bei informierten Modellmanagern +0,93 tatsächlich gehaltene Spieler, höhere Payroll-Peaks und keine bessere Rookie-Bindung. 100 % als Referenz für einen nachgelagerten Hard Cap beibehalten, nicht final ratifizieren. Der wesentlich größere Hebel ist das vorausschauende Einpreisen der späteren Schulden beim freiwilligen FA-Draft. 50 Plätze sind ein Maximum, keine 50-Spieler-Garantie. Vor verbindlicher Einführung muss Robert/Liga entscheiden, ob die reale Kadergröße von 2027/28 und ausreichende Rookie-Entwicklungszeit durch den Gesamtbudgetdruck oder andere gezielte Maßnahmen besser abgesichert werden sollen. Kein automatischer Wechsel auf 0,95/1,0 oder andere Cut-Sätze ohne Zustimmung; die älteren CP8.14-Faktortests enthielten keine integrierte Schuld.

## 2. Experiment

100 Hauptpfade = fünf Seeds 11/29/47/83/101 × vier Modelle × fünf Lanes (bis zehn Jahre, 2027–36); plus 15 kontrollierte Kalibrierungspfade mit durchschnittlichen Managern. Alle sechs Teams je Welt, gemeinsame synthetische 30er-Anfangskader aus dem 1.268-Spieler-Archiv 05.10.2026; 50 **reguläre** Optionen ohne IR/Taxi für alle (kein exakter S0 mit Taxi, keine echten 2026er Ownership). S0-50 hat alte Top20/Preise, A-50 volles Salary ohne Debt, A-50-cut zusätzliche Cut-Schuld, A-50-pen Schnitt plus 100 % Überzugsschuld. Keine neuen Systemfamilien.

- Gleiche exogene Karriere-Fingerprints innerhalb Seed/Jahr für alle vollständigen gemeinsamen Saisons. Keine Vorhersageeingabe ins Salary. CP8.1/CP6r Dynamic Criticality ist historisch gefrorene Kurvenform, nicht jährlich neu aus echten NFL-Wochen geschätzt; Rookie-Modell inklusive dynamischem Minimum aus Kernel. Cap vor neuem Draft eingefroren (Markt bestehender Spieler), nicht nach jeder Buchung. S0 hat Null-Rookie-Preis wie Kernel; kein realer 2027er Salary-Forecast.
- Jahresablauf: Preise neu, NFL-Exit/Repair, 1:1 synthetische Trades vor Cuts, fällige Schuld im Deadline-Check, erst nach Erfolg Reset/Tenure++ und Draft/FA. Kein Erwerb nach fehlgeschlagener Deadline. Keine Sanktion erfunden. Initiale Tenure 0 (synthetische, nicht historische Ownership-Vintage). Karriereende bei null/abgelaufenem Vertrag kann ohne hohe Cut-Schuld erfolgen; exakter NFL-Exit-Regelfall offen.
- Draft 5 je Team, bestätigte Sonderreihenfolge aus Vorjahres-Wochenindex als Placement-Proxy; FA-Draft bis 5 freiwillige Adds, keine Salary-hard-block nach Deadline, Salary- und Nutzenheuristik. In der Hauptmatrix bewertet dieser FA-Draft zwar Payroll, aber nicht zusätzlich den Überzugspreis (eine bewusst offengelegte Modellschwäche). Kalibrierung testet separat die Einpreisung. Pflicht-Rookie-Draft samt ggf. Kapazitätscut als ein Bundle; Overages für ihn im Hauptmodell mitberechnet, nicht als Ligaentscheidung.
- Wochen 14 mit synthetischen Injury/Bye und realisiertem Verlauf; nächste realisierte Leistung nur zur Erzeugung von Wochenpunkten, nicht als Scout-Signal. Tatsächliche Claims/Add/Drop aktualisieren denselben Roster-/Tenure-/Salary- und Debt-Zustand. Auswahl aus Top40 nach öffentlichem laufendem Signal+synthetischem Fehler; pos-gleiche Drops, höchstens ein Add oder Swap je Check; alle Teams optimieren Aufstellung. Drei (4/8/12) vs zwölf Checks, hohe Qualität σ0,75 vs durchschnittlich 3. Langfristige Draft/Roster-Qualität und wöchentliche Qualität zusammen variiert; Aktivität separat. Fokus Team5; Swap Team0/5 Anfangsbesitz, rest gleich. Keine komplexen Inseason-Trades, menschlicher Consent, Picks als Tradegegenwert oder echte Waiver-Gebote; Deadline-1:1-Tradeheuristik wie CP7e. Wöchentliche Entscheidungskosten 0,08 Index/Mio. Salary und 0,20 Index/Mio. neu ausgelöster Schuld; synthetische Annahme. Keine λ-Näherung für **tatsächliche Folgekader**.
- Buchung: Cut-Satz 50/30/15/5 nach voriger bestandener Deadline im Team, Cut-Aufschlag, voller Käuferpreis. Während Saison E=max(0,Payroll+CutDebt-Cap), H vorheriger höchster E, neue Schuld max(0,E-H) × Satz; Pen-Schuld selbst nicht in E, keine Rekursion, H bleibt nach entlastendem Trade; alte Schuld bleibt bis nächster bestandener Deadline. Kein 110%-Puffer. Neubepreisung und Offseason-Cuts werden erst beim aktuellen Deadline-Check geprüft; keine neue Pen-Schuld durch automatisches Repricing oder Sanierung vor dem Check. Diese Epochengrenze ist eine Testkonvention, keine ratifizierte Regel. Keine gleichzeitige High-Water/Marginal-Überzug-Behauptung.

## 3. Grundwelten (durchschnittliches Management)

Mittel über gespielte Saisons (nicht vollständig gepaarte Jahre bei A-50-pen, 47 statt 50; vier vollständig gepaarte Seeds liefern fast dieselben Größenordnungen). Cuts/Trades pro **Liga und Saison**, Debt je Team in % des jeweiligen Caps. Wochenpunkte (nicht CP8.14 ex-post Starterindex).

| Kennzahl | S0-50 | A-50 | A-50-cut | A-50-pen |
| --- | ---: | ---: | ---: | ---: |
| Volle 10y-Pfade (von 5) | 5 | 5 | 5 | 4 |
| Tatsächliche Kadergröße | 48,8 | 43,5 | 37,0 | 31,9 |
| Ø tatsächliche synthetische Wochenpunkte | 157,3 | 160,7 | 162,7 | 161,6 |
| Cap-Cuts vor Deadline | 4,3 | 45,4 | 53,1 | 61,9 |
| Kapazitätscuts | 16,2 | 0,1 | 0 | 0 |
| Wöchentliche Cuts | 18,0 | 17,8 | 17,2 | 17,4 |
| Trades (1:1 Proxy) | 2,1 | 0,5 | 0,5 | 3,6 |
| Mittlerer saisonaler Höchstüberzug Payroll | 2,5 % | 25,5 % | 18,4 % | 11,4 % |
| Cut-Dead-Cap am Saisonende | 0 | 0 | 0,8 % | 1,0 % |
| Überzugsschuld am Saisonende | 0 | 0 | 0 | 11,8 % |
| Schuld bei Deadline inkl. Sanierungs-Cuts | 0 | 0 | 8,5 % | 20,8 % |
| Draft-Kohorte nach 1 Jahr im Draft-Team | 90,1 % | 72,6 % | 69,1 % | 49,5 % |
| nach 2 Jahren | 85,2 % | 60,6 % | 47,7 % | 26,8 % |
| nach 3 Jahren | 77,3 % | 41,4 % | 23,5 % | 14,2 % |

Kohorten: exakte Jahresabstände am Saisonende, alle entsprechend beobachtbaren Draft-Kohorten, NFL-Exit bleibt im Nenner; gleichjähriger Cut und individueller Re-Add zum gleichen Team kann vom Jahrgangsmarker nicht unterschieden werden. Keine exakte 24-Monats-Tageshistorie. Schlechtere Bindung betrifft das gesamte Draft-Team, nicht nur Erst- oder Spätrunde. Die günstigen Rookies haben keinen garantierten Kaderplatz.

## 4. Management und Besitzvorteil (gepaarte vollständige Fünfjahresfenster)

Skill = Unterschied der Fokus-Team-Punktedifferenz zur Konkurrenz bei gleicher Checkzahl, aktiv = bei gleicher Qualität; Startpremium = gemittelte Punkterangdifferenz nach Besitz-Swap. Je Fenster nur Seeds, in denen alle fünf Lanes das volle Fenster spielen (A-50-pen J6–10 n=3 statt 5, **Survivorship Bias**, kein Robustheitsnachweis).

| Modell | Besitz J1–5 / J6–10 | Skill bei 3 Checks J1–5 / J6–10 | Mehraktivität bei hoher Qualität J1–5 / J6–10 | Mehraktivität bei Ø Qualität J1–5 / J6–10 |
| --- | ---: | ---: | ---: | ---: |
| S0-50 | +14,07 / −1,72 | +18,67 / +24,46 | +1,78 / +8,40 | +1,40 / +10,00 |
| A-50 | +16,48 / +6,12 | +15,60 / +23,14 | +5,01 / +1,35 | +1,80 / +6,18 |
| A-50-cut | +11,38 / +3,49 | +11,92 / +15,83 | +6,34 / −0,77 | +6,10 / +8,32 |
| A-50-pen | +9,75 / +0,52 | +12,37 / +12,83 | +1,25 / −2,95 | +4,79 / −6,16 |

In allen fünf frühen Pen-Seeds positiver Skill; spät 2/3 für geringe Aktivität, 3/3 für hohe. Qualitativ gewünschte Richtung, reduzierte Aktivitätsrendite, aber **keine** robuste Aussage für alle fünf späten Seeds. Es finden trotz Cut-/Overage praktisch immer 3 bzw. 12 Adds statt, wie vom Modell maximal möglich; ein geringerer sportlicher Vorteil ist nicht gleich weniger administrativer Fleiß oder weniger Spielerrotation. Skill-Proxies umfassen gemeinsame Draft/Roster/Wochenqualität, keine vollständigen realen Managementstile; kein Titelbeweis. Die vorab vereinbarte 2-Punkte-Schwelle war für 13er-Starterindex, hier Wochen-PPG; nur als qualitative Orientierung verwenden, nicht ungeprüft statistisch übertragen.

Legalität über 25 Pfade je Modell: S0-50 25/25, A-50 25/25, A-50-cut 25/25, A-50-pen **21/25**. Vollständig beobachtete 10-Jahresfenster nicht durch kurze Fail-Pfade auffüllen. Alle vier Fälle: Seed47 base 2034, swap 2033, active 2036; Seed83 active 2033. Beispiel Seed47/base/Team2 2034: Cap 436,680 Mio., mitgebracht 5,139 Mio. Cut- und 212,014 Mio. Überzugsschuld; nach Greedy-Sanierungs-Cuts 437,943 Mio. Schuld allein, 13 Spieler, Gesamtbelastung 460,079 Mio. (Restüberhang 23,400 Mio.). **Im erreichten Ledgerzustand reicht kein weiterer Cut/Trade**, auch Null Payroll wäre über Cap; kein Beweis, dass zuvor jede andere Sanierungsstrategie mathematisch unlösbar war. Keine automatische Tilgung/Streichung oder Sanktion simuliert.

## 5. Kalibrierung (je 5 Basispfade, eine begrenzte Nachschärfung)

| Variante (alle 50 / 0,9 / Cut-Dead-Cap) | Full | Ø Kader | Pen-Schuld / Cap | Deadline-Schuld / Cap | Ø Payroll-Höchstüberzug | Rookie nach 3 Jahren |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 100 %, Hauptmatrix | 4/5 | 31,89 | 11,77 % | 20,80 % | 11,42 % | 14,17 % |
| Pflichtdraft-Peak ausgenommen, 100 % darüber | 5/5 | 32,19 | 10,77 % | 19,78 % | 11,64 % | 13,14 % |
| 100 %, freiwilliger FA-Draft preist eigene Zusatzschuld mit 0,20 Index/Mio. ein | 5/5 | 34,34 | 7,53 % | 14,26 % | 7,09 % | 26,00 % |
| 50 %, identischer informierter freiwilliger FA-Draft | 5/5 | 35,27 | 5,53 % | 12,92 % | 10,55 % | 23,90 % |

Ausnahme bedeutet: verpflichtender Draft erhöht den H-Wert, aber erzeugt selbst keinen Pen-Zuschlag; keine nachträgliche doppelte Berechnung. Keine beschlossene Ausnahme. Die wesentliche Verbesserung tritt durch bewusstere Entscheidungen ein. Halbierung der Belastung liefert im Modell nur ca. +1 Platz und keine bessere beobachtete Rookie-Bindung. 100 % als Referenz bleibt begründbar, doch die volle Architektur mit 50er-Obergrenze ist **nicht** als optimale Spielökonomie validiert. Kalibrierung nur Basisprofile, kein 2×2-Nachtest für informierte Agents. 100/50 ist kein exakter Hard Cap, die Schuld ist wirtschaftliche Abschreckung.

## 6. Finanzachsen, Stress, sechs Zielbewertungen

1. **Seller:** voller Salary-Transfer bei voller Anrechnung; bei Cut Nettoentlastung Salary minus Cut-Dead-Cap (50–95 %), bestehende Pen bleibt. Bei S0 Top-20 ist die marginale Entlastung anders.
2. **Buyer:** voller Salary-Transfer, ggf. eigener neuer Pen-Peak bei Inseason-Trade (arithmetisch, nicht als endogener Inseason-Trade simuliert); alle 1:1-Offseason-Bundles synthetisch akzeptiert, keine realen Angebote. Ohne Buyer nur eigene Cuts; fehlende Käufer können echte Hard-Fails erzeugen, wie im Greedy-Settlement sichtbar.
3. **Roster:** 50 reguläre Plätze, Positionen und 13er-Coverage geprüft; keine reale IR-/Taxi-Eligibility; 50 voll belegt nicht garantiert.
4. **Debt:** separate Cut-/Pen-Schuld je Team und Jahr, keine Weitergabe alter Schuld; Summe über Teams im Jahresaudit; je Settlement finite, nichtnegative, kein Reset vor Compliance. Keine reale ligweite Verschuldungsprognose.
5. **Repayment:** tatsächlich mit neuen Salaries und neuen Sanierungs-Cuts verrechnet, kein λ-Ersatz. Unbedingter 100%-Check; keine Finanzierung fälliger Schuld durch neue Schuld. Vier realisierte Modell-Hard-Fails, Schuld allein > Cap in 3/4 erreichten Zuständen (Prüfung: finale Dead im Fail > jeweiliger Cap, nicht Aussage über initiale Fälligkeit). 2036-Saisonende-Schuld nur ausgewiesen, letzte Deadline 2037 nicht simuliert.

Deterministischer Freeze-Stress (Cap 100, keine Cut-Schuld): Payroll 90→110→90 erzeugt bei voller H-Strafe 10 Schuld; 90→150→90 erzeugt 50; erneuter Anstieg bis unter den Höchststand keine Zusatzschuld, bei 155 weitere 5. 210 erzeugt 110 Schuld, selbst Null Payroll nicht ausreichend. Bei 50 %-Strafe nur 5/25/55; dadurch geringere Abschreckung. Trade aus 150 auf 100 verschiebt Salary zu Buyer, Pen 50 bleibt; ohne Buyer und nur 50%-Cuts aus 150 benötigt ein Team 100 Nettoentlastung (200 Bruttosalary wäre nötig), selbst Liquidation voller Payroll reichte nicht. Keine Sanktion/Deckel ohne Ligabeschluss. Inseason-Trade/Buyer-Stress rein arithmetisch; kein Trade-Markt-Realismusbeweis. Erneuter marginaler Anstieg statt High-Water (100→110→105→110) würde 10+5 statt 10 kosten; nicht simuliert, offen.

| Nordstern | CP8.15 Bewertung |
| --- | --- |
| Langfristige Chancen | Besitzprämie im bevorzugten Modell sinkt, aber Hard-Fails/Rookieverlust gefährden Erholung; keine bestätigte Überlegenheit S0-50. |
| Gutes Management | weiterhin deutlich positiver Qualitätseffekt; bewusste Dämpfung akzeptabel. Späte Stichprobe des Pen-Modells nur n=3. |
| Keine zementierte Dominanz | qualitativ unterstützt, S0-50 bleibt ernsthafte Alternative; keine Titelwahrscheinlichkeiten. |
| Wirtschaftliche Konsequenzen | klar erfüllt im Modell; potenziell zu stark in Kombination, unbedingt Hard-Failure-Verfahren klären. |
| Strategische Freiheit | freie Trades/Aktivität konzeptionell erhalten; kurzfristige Star-Miete teuer, tatsächliche strategische Trade-/Rebuild-Liquidität nicht komplett modelliert. Rookie-Bindung unter Ziel. |
| Vollzug | Ledger-Arithmetik nachvollziehbar, automatisierter App-Check prinzipiell möglich. Sleeper-Konfiguration, atomare IDs/Replay/Rollback und reale Commissioner-Zeit noch nicht verifiziert. |

## 7. Reproduktion und Validierung

Node v24.24.0, kein CI. Source-Blob-SHA der eingefrorenen Inputs (siehe Aggregate). Vollständige 100+15 Ausführungen (111 vollständig 10y), vier modellbedingte Abbrüche gespeichert; 1.142 Jahreszustände inkl. Fail, 6.852 Team-Deadline-Prüfungen, 6.162 Überleitungsvergleiche, 68.433 Full-Salary-Cut- und 1.336 Full-Salary-Trade-Identitäten in nachgelagertem Python-Audit. Karriere-Fingerprints über vergleichbare Pfade gleich. Ownership/Slots/Deadline in Kernel geprüft. Zwei Seed-11-Nachläufe (Draft-Ausnahme und informierter FA-Draft) mit der final gespeicherten Sensitivitätsquelle byte-identisch reproduziert. Keine unabhängige Peer-Review oder produktiver Integrationstest. Kompakte Seed-/Jahresdaten und Aggregate im gleichen Ordner; vollständige Run-Ausgaben per Code reproduzierbar.

Aus diesem Ordner (Ordner runs/sensitivity/aware/aware50 anlegen):

```bash
node cp8_15_integrated.mjs 11 10 A-50-pen base > runs/11_A-50-pen_base.json
node cp8_15_draft_sensitivity.mjs 11 10 A-50-pen base > sensitivity/11.json
node cp8_15_draft_sensitivity.mjs 11 10 A-50-pen-aware base > aware/11.json
node cp8_15_draft_sensitivity.mjs 11 10 A-50-pen-aware50 base > aware50/11.json
python cp8_15_aggregate.py
python cp8_15_audit.py
```

Hauptmatrix für Seeds 11/29/47/83/101, Systeme S0-50/A-50/A-50-cut/A-50-pen, Profile base/swap/skill/active/both; Kalibrierung alle fünf Seeds, base. Nur bis der jeweilige Deadline-Check fehlschlägt. Kein neuer CI-Workflow. Raw-Ausgaben der Hauptmatrix und Sensitivitäten sind lokal erzeugt; im Repo wird der kompakte Audit und die reproduzierbare Quelle gespeichert.

**Nächster Schritt:** keine weitere große Modellsuche. Robert anhand dieser Kalibrierung entscheiden lassen: Overages nach H-Wert vs erneute marginale Belastung; gewünschte tatsächliche Kader-/Rookie-Bindung und Budgethärte; Hard-Failure-Verfahren; 2027/28-Übergang und validiertes IR/Sleeper-Setup. Statische echte sechs-Team-Übergangsdaten CP8.4/6/11 bleiben relevant, aber das neue Pen-Ledger wurde nicht gegen echte Teams historisch nachgespielt. Liga-Papier transparent aktualisieren und keine vollständige empirische Bestätigung behaupten.
