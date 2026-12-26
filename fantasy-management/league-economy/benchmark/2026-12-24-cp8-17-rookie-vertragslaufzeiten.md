# CP8.17 – Draftrundenabhängige Rookie-Verträge und ungedraftete Talente

24.12.2026 · Issue #1344 · Draft PR #1576 · **Research, keine beschlossene Regeländerung.** CP8.16 bleibt unverändert.

## 1. Fragestellung

Nach CP8.16 und der historischen Kurzprüfung der Rookie-Drafts 2025/26 (nur zwei Jahrgänge; tatsächliche Fantasy-Aufstellungen erfassen nicht alles NFL-Potenzial) schlägt Robert längere günstige Entwicklungsfenster insbesondere für spät gedraftete Talente vor. Erstrunden-Picks bleiben wegen hoher Einstiegspreise und dreijähriger Performance-Historie bei drei Jahren. Robert betont, dass auch **nicht im Fantasy-Draft gewählte Rookies** erst nach drei NFL-Saisons eine vollständige dreijährige Datenhistorie besitzen können; ein früherer Wechsel auf Performance-Salary kann den Entwicklungsanreiz schwächen. Drei abgeschlossene NFL-Saisons sind dabei nicht zwingend drei gespielte Saisons mit guter Stichprobe.

Unverändert: Obergrenze 50, jede Salary voll, 0,9 Markt-Cap, Cut-Dead-Cap 50/30/15/5, 100 % High-Water-Penalty, dieselbe 65/35 Fantasy-/NFL-Draft-Einstiegspreisformel und Minimum (Fantasy-undrafted Komponente 0,25 %, NFL-Signal separat). Keine Taxi-Schutzregel, keine Transaktionslimits. Kein Regelbeschluss; keine Nordsternänderung.

## 2. Gepaarte Varianten

| ID | R1/R2/R3/R4/R5 | Nicht Fantasy-gedraftet | Status |
|---|---|---|---|
| B33333-U3 | 3/3/3/3/3 | 3 Jahre | CP8.16 Referenz |
| L33344-U3 | 3/3/3/4/4 | 3 Jahre | Moderate Verlängerung |
| L33345-U3 | 3/3/3/4/5 | 3 Jahre | Roberts präzisierte Hypothese |
| B33333-U1 | 3/3/3/3/3 | 1 Jahr, dann Performance | Isolierte Kontrollvariante |
| L33345-U1 | 3/3/3/4/5 | 1 Jahr, dann Performance | Isolierte Kontrollvariante zum langen Paket |

25 Zehnjahrespfade (2027–36) mit fünf Seeds 11/29/47/83/101 und demselben CP8.16 mixed-Profil. Jahr 1–5 = 100/125/150/175/200 % des Startgehalts soweit Vertrag läuft; für neu simulierte Rookies bei Eintritt fixierte Mindestbasis. Fantasy-Undrafted-Vertrag beginnt genauso im ersten NFL-Jahr, nicht neu beim Waiver-Add: U3 Jahr 1–3 fest, U1 Jahr 1 fest und Performance ab NFL-Jahr 2. Gedrafteter Vertrag folgt Spieler bei Cut/Trade, weder neue Laufzeit noch neuer Einstiegspreis. Historische Start-Vintages bleiben der unveränderte CP8.16-Proxy. Verträge nach nominalem NFL-Jahr; Verletzungs-/Tolling-Verfahren nicht modelliert.

Core-Performance-Preis als **Shadow** auch bei aktiver Feststaffel berechnet, nicht angewendet. Exakt bestehende perf3-Funktion: bei einer Historie [0,0,x] und neuer Spitzenleistung x>0 werden die früheren Nullen mit dem 50%-Floor aufgefüllt; Resultat ist 2x/3 (vor Criticality und Preisfunktion), nicht x/3. Das erlaubt frühe Performance-Preise, beseitigt aber die Unsicherheit geringer tatsächlich gespielter Saisons nicht. Keine Zukunftsdaten in Salary. Vertragslänge ändert nicht den eingefrorenen Optionswert (Jahre 1–3), keine zusätzliche künstliche Haltepräferenz in 4/5. Marktkosten können den Folgecap endogen verändern.

Gemeinsame 30er-Startroster aus Archiv 05.10.2026 (1268 Spieler), 30 draftbare + 30 Fantasy-undrafted simulierte NFL-Rookies pro Jahr, davon ausgewählte gem-Parameter. **Begrenzte künstliche Supply und konstante Talentbasis mit Saisonnoise, kein realistischer verzögerter Durchbruch-/NFL-Karriereverlauf**; alle 30 draftbaren werden gewählt, keine Entscheidung, statt später Picks einen UDFA aus demselben Pool zu draften. Keine Pick-Trades, kein Inseason-Trade-Markt, nur Greedy 1:1 vor Deadline und drei Wochenprüfungen, 14 synthetische Spiele, keine IR-/Taxi, keine echten Managerprofile. Nicht repräsentativ für tatsächliche NFL- und Fantasy-Undrafted-Population. Keine erneute isolierte Skill-/Persistenzprüfung. Alle Preise und Spielerkarrieren werden unabhängig von späterer realisierter Leistung für die jeweilige Bewertung festgelegt.

## 3. Ergebnisse

Durchgehend beim ursprünglichen Draft-Team (keine Wiederaufnahme nach erstem Cut/Trade), Nenner alle beobachteten Picks inkl. NFL-Ausgänge. J3 ist Ende des 3. Vertrags-/NFL-Jahres. J4 bzw. J5/6 sind Ende entsprechender NFL-Saison, unabhängig vom Vertragsende. Fünf Seeds, R4/R5 je 240 Beobachtungen J3, 210 J4, 180 J5, 150 J6.

| Variante | R4 J3 | R4 J4 | R5 J3 | R5 J4 | R5 J5 | R5 J6 |
|---|---:|---:|---:|---:|---:|---:|
| B33333-U3 | 90,4% | 44,3% | 86,3% | 41,0% | 17,2% | 8,0% |
| L33344-U3 | 91,3% | 70,0% | 87,1% | 63,8% | 29,4% | 12,0% |
| L33345-U3 | 90,4% | 67,1% | 88,3% | 68,1% | 51,1% | 18,7% |
| B33333-U1 | 88,8% | 36,7% | 86,7% | 42,9% | 18,9% | 8,0% |
| L33345-U1 | 90,8% | 73,3% | 88,3% | 64,8% | 42,2% | 20,7% |

L33345-U3 vs Referenz Runde 4/J4 +22,86 pp (5/5 positiv, first five years +20 pp 5/5) und Runde 5/J5 +33,89 pp (5/5 über 10y, 5/5 späte fünf Jahre, früh nur 3/5 positiv mit einziger J5-Kohorte). L33345 vs L33344 bei R5/J5 +21,67 pp (5/5 insgesamt, 5/5 spät, früh 3/5). Verlängerung bietet messbar mehr Entwicklungsfenster und längere Bindung guter Spieler, kein Beweis, dass jeder gehaltene Pick sinnvoll ist. Nach Ablauf deutlicher Abfall. R1–3 Laufzeiten gleich; endogene Nebenwirkungen, keine feste Schutzquote.

| Variante | Ø Kader | Cap-Cuts Liga/Jahr | Wochen-Cuts Liga/Jahr | Deadline-Schuld / Cap | Ø PPG |
|---|---:|---:|---:|---:|---:|
| B33333-U3 | 37,63 | 45,94 | 17,20 | 12,75% | 157,73 |
| L33344-U3 | 38,46 | 45,60 | 17,00 | 12,60% | 157,94 |
| L33345-U3 | 38,63 | 44,04 | 17,28 | 12,47% | 157,93 |
| B33333-U1 | 37,26 | 47,26 | 17,02 | 12,98% | 158,15 |
| L33345-U1 | 38,41 | 45,66 | 17,46 | 12,81% | 157,44 |

Alle 25/25 legal; keine Garantie gegen CP8.15-Hard-Failure. L33345-U3 reduziert Cap-Cuts −1,90 (4/5 Seeds insgesamt, 5/5 früh), bei ähnlicher Last. PPG-Differenzen <2, kein Titel-/Skill-Beweis. U1 senkt die Last nicht: +1,32/+1,62 Cap-Cuts gegenüber entsprechender U3-Version (je 5/5 über 10y; früh nicht robust), Deadline-Last leicht höher. ~17 Wochen-Cuts pro Liga/Jahr weitgehend unverändert. Ø pro Team gehaltene Fantasy-Undrafted im Jahr 1–3 1,49/1,57/1,60/1,45/1,53; Wochen-Swaps mit neuem UDFA im Jahr 1–3 (Liga/Jahr) 2,18/2,42/2,48/2,24/2,36. Kein belastbarer Nachweis großen UDFA-Verdrängungsdrucks bei U3 in dieser begrenzten Supply, keine Aussage zum tatsächlichen FA-Markt.

### Preisdiagnose: ungedraftete und späte Spieler

Median gemessener Preise in Mio. aller aktiven generierten Spieler der jeweiligen Gruppe; Leistungsgruppe: modellierter realisierter Index der letzten NFL-Saison ≥10. Kein Fantasy-Starterstatus oder tatsächlicher NFL-Forecast, keine beobachteten Spielerpreise. Shadow basiert auf drei historischen, ggf. nullgefüllten Saisons, tatsächlich zu zahlender Preis bei U1 ab J2. Gleiche UDFA-Population in den Paaren.

| Gruppe | n | Festpreis L33345-U3 | Performance-Shadow | Anteil gehalten (irgendein Team) |
|---|---:|---:|---:|---:|
| UDFA J2, Index ≥10 | 30 | 1,39 | 8,34 | 73,3% |
| UDFA J3, Index ≥10 | 28 | 1,66 | 11,33 | 92,9% |
| UDFA J2, alle | 1349 | 1,39 | 2,12 | 12,8% |
| UDFA J3, alle | 1197 | 1,67 | 2,66 | 14,6% |
| R4 J4, Index ≥10 | 76 | 4,48 | 13,87 | 90,8% |
| R5 J5, Index ≥10 | 27 | 4,07 | 12,03 | 88,9% |

Bei L33345-U1 bleiben im selben UDFA-Leistungssegment J2 66,7 %, J3 67,9 % bei irgendeinem Team (nicht kontinuierlicher Besitz, kleine wiederholte Seed-/Kohortenstichprobe). Die preisliche Wirkung früher Performance-Bewertung ist erheblich (J3 ~11,33 statt ~1,66 Mio.). Sie dämpft günstige frühe Breakouts, erweist sich hier jedoch nicht als wirtschaftlich notwendige Maßnahme. 5-Jahresverträge schaffen ihrerseits einen erheblichen Werttransfer zugunsten guter Spätdrafts (R5 J5 ~4,07 statt ~12,03 Mio. im betrachteten starken Segment); mögliches Mehr an Besitzvorteil nicht separat getestet. Relative Stärke des Draft-Markts gegenüber FA entsteht in L33345-U3 durch zusätzliche feste Jahre für 4/5, nicht durch Entzug des dreijährigen Übergangs für UDFAs. Reale Draft-Pick-Werte, Trade-Liquidität, NFL-Sampling und potenzielle Arbitrage offen.

## 4. Fünf Finanzachsen und Nordstern

L33345-U3 im gleichen Seed-/Jahresuniversum: Ø Cap 428,26 Mio.; Gross Cut 12,25 Mio., Cut Debt 2,46 Mio., Net Relief 9,80 Mio.; Trade Net Seller Relief/Buyer Burden beide 30,89 Mio. pro synthetischem 1:1-Bundle. Kein Trade tilgt bereits gebuchte Schuld, kein Rabatt für Käufer. 50 reguläre Plätze, 13er-Deadline-Coverage; IR/Taxi und realer Vollzug nicht modelliert. Ende Cut-/Pen-Schuld je Cap 0,80/7,21 %, zur nächsten Deadline inkl. Sanierung 12,47 % (Referenz 0,87/7,24/12,75 %). Bedingung 100 % vor Reset, kein Erlass; 2037 nicht abgerechnet. Echte Angebote/Zustimmung, inseason Buyer-Burden, Vintagekonzentration echter Schulden, Operatorzeit unbekannt. Alle Alternativen im Aggregat separat, identische Rechnungsidentitäten.

Sechs Ziele: (1) Entwicklungsraum und Funktionsfähigkeit im Modell, reale Erholung nicht bewiesen; (2) stärkere Belohnung geduldiger Spätdrafts, früherer Skill-Ertrag nicht neu geschätzt; (3) persistenterer günstiger Besitz jetzt bewusst in R4/R5, nach Vertragsende Neubewertung; Risiko der mittelfristigen Vorteilskonzentration nicht ausgeschlossen; (4) jede Salary zählt, wirtschaftlicher Preis bleibt, Breakout-Verträge bewusst diskontiert; (5) Draft und Ergänzungsmarkt bleiben unterschiedliche strategische Wege; (6) kalender-/jahrgangsbasierter Vertrag+staffel einfach berechenbar, Sleeper/App-Verbindlichkeit und Hard-Failure-Verfahren noch offen. Geschützter Nordstern unverändert.

## 5. Empfehlung

**3/3/3/4/5 mit drei Jahren auch für Fantasy-undrafted Rookies** ist die bevorzugte neue Forschungsoption (nicht ratifiziert und vor Änderung des Hauptvorschlags Robert zur Entscheidung vorlegen). Erstrunden bleiben drei Jahre. U3 bewahrt bewusst den Übergang zur vollständigen Drei-Saisons-Historie; kein erkennbarer modellierter Bedarf für U1. Der fünfjährige Wert guter R5-Picks bietet echte Belohnung, die aber auch länger günstige Star-Verträge schaffen kann. 3/3/3/4/4 ist die moderate Alternative, wenn das zu viel Bindung ist. 0,9, volle Anrechnung, 50, Cut-/Pen-Sätze unverändert. Kein längerer Schutz allein durch späteren FA-Add oder Vertragstransfer. Kein weiterer breiter Suchzyklus nötig; Entscheidung mit Robert, dann Liga-Papier/PDF. Vor Einführung weiterhin echte sechs-Team-Übergangsgehaltsliste, Übergangsvintages (keine bislang festgelegte Rückwirkung), genaue Salary-/Minimum-/Undrafted- und Deadline-/Ledger-Spezifikation, IR/Sleeper/Hard-Failure und Ligavotum.

## 6. Reproduktion und Audit

Node v24.24.0, frozen blobs per cp8_mechanics.read; CP8.16-Referenz exakt bei Ø Kader, PPG, Spread, Cap Cuts, Wochen-Cuts, Deadline-Schuld und Payroll-Peak. 250 Jahreszustände, gepaarte Seed/Jahr-Karrierehashes identisch; 1.500 Team-Deadline-, 1.350 Team-Carry-, 16.374 Full-Salary-Cut-, 191 Trade-Identitäten, 20.488 ursprüngliche feste Rookie-Salary-Prüfungen, 36.930 Festpreis-Marktsnapshots mit Node-Invarianten (inkl. Besitzer-Vertragsende), 30.210 Performance-Preis-Checks nach Vertragsende. Seed11 L33345-U3 byte-identisch reproduziert. Keine unabhängige Peer/CI/Produktivprüfung. Alle Rohdaten reproduzierbar, compact aggregate und Quellen gespeichert.

```bash
mkdir -p runs
for m in B33333-U3 L33344-U3 L33345-U3 B33333-U1 L33345-U1; do
  for s in 11 29 47 83 101; do node cp8_17_rookie_terms.mjs "$s" 10 "$m" mixed > "runs/$s-$m.json"; done
done
python cp8_17_aggregate.py runs > 2026-12-24-cp8-17-aggregate.json
```
