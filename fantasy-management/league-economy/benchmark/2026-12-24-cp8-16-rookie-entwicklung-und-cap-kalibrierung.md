# CP8.16 – Rookie-Entwicklung, strategische Freiheit und Cap-Kalibrierung

24.12.2026 · Issue #1344 · Draft PR #1576 · **Research, keine Ligaregel.** Vorheriger Checkpoint CP8.15 bleibt unverändert.

## 1. Bestätigtes Bewertungsziel

Robert bestätigt: 50 reguläre Plätze sind **eine Obergrenze, kein Ziel für die mittlere Belegung**. Ein Team kann bewusst wenige teure Leistungsträger halten oder breiter in günstige Entwicklung investieren. Ein Pick der dritten bis fünften Runde soll drei Vertragsjahre Zeit zur Entwicklung bekommen können, sofern der Manager bereit ist, das Salary und den Platz zu investieren. Kein Taxi-Schutz, keine garantierte Bleibequote, keine künstliche Transaktionsgrenze, kein Zwang, schlechte Picks zu halten. Weniger strukturelle wöchentliche Waiver-Rendite und ein geringerer, weiterhin relevanter Managementvorteil sind erwünscht. Keine semantische Änderung der sechs geschützten Nordstern-Ziele.

## 2. Versuchsdesign und Abgrenzung

55 vollständige Zehnjahrespfade (2027–36; je fünf Seeds 11/29/47/83/101):
- S0-50 mit Top-20-Anrechnung und heutigem Salary, zwei Profile base und patient.
- P0.9/P0.95/P1: jährliche historische Performance-/Criticality-Salary, volle Anrechnung, 50 Plätze, Cut-Dead-Cap 50/30/15/5 nach überstandenen Deadlines, 100 % High-Water-Überzugsschuld, identische verpflichtende Drafts und marginale Schuldkosten im freiwilligen FA-Draft (CP8.15-aware). Je base, patient und mixed. Faktoren 0,9/0,95/1,0, keine andere Sanktions- oder Schuldmechanik variiert.
- Base wie CP8.15-aware (bereits ein kleiner Youth-/Scouting-Term im Jahresnutzen; **nicht** völlig kurzsichtig). Patient hat einen zusätzlich gewichteten Optionswert: 0,4 × (4 − NFL-Jahr) × max(0, wahrgenommener Scoutwert − 0,5 × wahrgenommene aktuelle Leistung), nur Jahr 1–3. Dieser Term wird in der Offseason-Rosterwahl, bei Cap-Cuts (verlorener Optionswert relativ zur Entlastung), Trade-/FA-Wahl und bei Wochen-Swaps berücksichtigt. Keine automatische Sperre oder Gratis-Salary. Mixed multipliziert den zusätzlichen Term mit 0,35/0,35/1/1/1,65/1,65 für die sechs IDs. **Heterogene Entwicklungsvorlieben, keine vollständigen Contender-/Rebuild-Strategien**; Startkaderstärke und feste Profilzuordnung können zusammenhängen. Alle bleiben bei 3 Waiver-Prüfungen; Skill/Intensität/Besitzpersistenz nicht erneut variiert.
- Alle Manager verwenden verrauschte, synthetische Entscheidungssignale; das spätere realisierte NFL-Ergebnis wird nicht für Entscheidungen verwendet. Die Optionsgewichte sind experimentell, nicht an echten Managern kalibriert. Sie können das Halten auch schwacher Talente zu stark begünstigen.
- Für neu simulierte Rookies wird die Mindestbasis bei Eintritt einmal fixiert; 100/125/150 % ohne nachträgliche gleitende Mindestanhebung (auch weiterlaufender Vertrag nach Cut/Trade). Undrafted-Regel im Kernel bleibt; Altarchiv-Vintages weiterhin Proxy. Rookie-Vertragspreise hängen über Vorjahrescap teilweise vom Faktor ab, dadurch ist der Cap-Vergleich endogen, nicht bloß ein konstanter Preis-Freeze. Aware-Base 0,9 reproduziert die CP8.15-Aggregate praktisch exakt.
- Gemeinsame synthetische 30er-Startkader, 1268 NFL-Spieler aus eingefrorenem Archiv 05.10.2026; keine echten sechs Kader, kein IR/Taxi. Tatsächliche modellierte Wochenbewegungen fließen in die nächste Deadline, kein λ. Fünf Pflicht-Rookie-Picks, bis zu fünf freiwillige FA-Picks, drei Wochenprüfungen, 14 synthetische Spielwochen; ausschließlich 1:1-Greedy-Trades vor Deadline, kein echter Inseason-Trade-Markt/keine Pick-Trades/keine reale Zustimmung. Legacy und Draftorder im Vorschlag unverändert; synthetische Index-Reihenfolge wie zuvor. Ende 2036 entstandene Verpflichtungen werden nicht noch 2037 abgerechnet.

**Definition:** durchgängiger Besitz im ursprünglichen Draft-Team, erste Abgangsart (Cut-Grund/Trade/NFL-Ausstieg), kein neuer Guthabenpunkt bei Wiederaufnahme. Jahr 1 = Ende Draftsaison, Jahr 3 = Ende letzter Vertragssaison, Jahr 4 = Ende erster Nachvertragssaison. CP8.15 „nach drei Jahren“ meinte Y−Draftjahr=3 (hier Jahr 4), nicht Jahr 3. Beides ausweisen; NFL-Ausstiege im Nenner enthalten, aktive Spieler separat im Aggregat. Bei Runde 3–5 je Gruppe 720 Jahr-3-Beobachtungen (5 Seeds × 8 Kohorten × 6 Teams × 3 Picks). Keine unabhängigen Beobachtungen unterstellen; gepaarte Seed-Vergleiche. Nur gespielte/legal begonnene Saisons; hier alle Pfade vollständig.

## 3. Hauptergebnisse

| System | Profil | Ø Kader | 50 (Endstand) | Rd 3–5 im Draft-Team J3 | Rd 3–5 J4 | Cap-Cuts Liga/Jahr | Deadline-Schuld / Cap |
|---|---|---:|---:|---:|---:|---:|---:|
| S0-50 | base | 48.80 | 81.3% | 80.6% | 75.4% | 4.34 | 0% |
| S0-50 | patient | 48.85 | 83.3% | 91.1% | 83.3% | 3.64 | 0% |
| 0.90 | base | 34.34 | 0.7% | 57.5% | 28.9% | 50.36 | 14.26% |
| 0.90 | patient | 37.00 | 1.0% | 92.6% | 42.1% | 47.50 | 13.36% |
| 0.90 | mixed | 37.63 | 4.3% | 91.4% | 44.6% | 45.94 | 12.75% |
| 0.95 | base | 37.75 | 5.0% | 67.2% | 40.0% | 46.18 | 12.78% |
| 0.95 | patient | 39.40 | 6.0% | 94.4% | 48.3% | 44.90 | 11.39% |
| 0.95 | mixed | 39.65 | 9.0% | 91.4% | 52.5% | 42.36 | 10.96% |
| 1.00 | base | 41.27 | 19.3% | 73.6% | 48.7% | 39.58 | 10.44% |
| 1.00 | patient | 42.04 | 13.7% | 94.9% | 54.9% | 39.58 | 10.03% |
| 1.00 | mixed | 41.43 | 16.0% | 92.2% | 54.9% | 39.94 | 10.09% |

Alle 55/55 Pfade vollständig mit legalen Deadlines, anders als in der CP8.15-Hauptmatrix. **Der deterministische Hard-Failure-Fall (Schuld allein > Cap) bleibt möglich.** Keine Garantie, dass reale Manager stets abrechnen können. Informierte FA-Wahl und Geduld sind Agentannahmen, keine zusätzlichen Ligaregeln.

### Nach Draftrunde: Ende des dritten Vertragsjahres

| Profil | R1 | R2 | R3 | R4 | R5 |
|---|---:|---:|---:|---:|---:|
| S0-50 base | 92.1% | 92.1% | 88.8% | 79.6% | 73.3% |
| S0-50 patient | 97.5% | 97.9% | 95.8% | 95.0% | 82.5% |
| 0.90 base | 23.3% | 41.3% | 55.8% | 57.9% | 58.8% |
| 0.90 patient | 90.0% | 98.3% | 96.7% | 92.9% | 88.3% |
| 0.90 mixed | 85.0% | 94.2% | 97.5% | 90.4% | 86.3% |

Bei 0,9 mixed: Runde 3–5 Jahr 1/2/3/4 = 99,7/96,7/91,4/44,6 %. In Jahr 3 unter 720 Beobachtungen: 658 durchgehend gehalten, 51 erster wöchentlicher Cut, 7 erster Trade, 4 erster NFL-Ausstieg, kein erster Cap-Cut. Base: 414 gehalten, 149 erster Wochen-Cut, 136 erster Cap-Cut, 18 erster Trade, 3 NFL-Ausstieg. Patient: 667 gehalten, 37 erster Wochen-Cut, 12 erster Trade, 4 NFL-Ausstieg. Tatsächlicher Gesamtwechsel bleibt hoch (~17 Wochen-Cuts/Liga/Jahr, 46–50 Cap-Cuts bei 0,9); **kein Nachweis, dass die wöchentliche Aktivität abnimmt.** Wöchentlicher Ersatz eines gedrafteten Rookies innerhalb der drei Vertragsjahre (unabhängig vom aktuellen Besitzer) sinkt von 4,30/Liga/Jahr base auf 0,86 patient und 1,34 mixed. Ursprünglich gedraftete, kontinuierlich gehaltene Vertragsrookies beanspruchen 12,1 % des gehaltenen Salary bei base, 18,4 % patient und 18,1 % mixed. Spürbare Opportunitätskosten, nicht kostenlos.

Nach Vertragsende sinkt die Quote unter der Vollreform stark; das passt zu Neubewertung und nicht dauerhaft kostenlosen Vorteilen, kann aber auch übermäßigen Budgetdruck zeigen. S0-50 hat sogar stärkere Kontinuität nach Vertrag und bei gepaarten patient-Profilen keine robust schlechtere Jahr-3-Bindung (0,9 patient minus S0 patient +1,5 pp insgesamt, nur 3/5 positiv, früh −6,3 pp); keine Behauptung, die Vollreform sei allein für Bindung notwendig.

### Ist die Geduld selektiv?

Ein unabhängiger Karriere-Replay rekonstruiert eingefrorene Spielerkarrieren ohne Managerwahl und Preisabhängigkeit (alle 550 Jahres-Hashes identisch). Innerhalb jeder Runde 3–5 und Kohorte werden die sechs gedrafteten Spieler nach realisierten Drittsaisonpunkten gereiht (oberste/mittlere/unterste zwei, bei Gleichstand ID). Vergleich der kontinuierlichen Jahr-3-Bindung (240 je Drittel, fünf Seeds); Ex-post-Diagnose, keine prospektive Talentbewertung:

| Profil | Oberes Drittel | Mittleres Drittel | Unteres Drittel |
|---|---:|---:|---:|
| S0-50 patient | 95.4% | 91.7% | 86.3% |
| 0.90 base | 67.5% | 58.3% | 46.7% |
| 0.90 patient | 97.1% | 95.0% | 85.8% |
| 0.90 mixed | 96.3% | 95.8% | 82.1% |
| 0.95 mixed | 97.5% | 95.4% | 81.3% |
| 1.00 mixed | 96.3% | 96.3% | 84.2% |

Es gibt Selektion, aber die Optionspräferenz hält auch viele Spieler im unteren Drittel. Sie kauft Entwicklungszeit; kein Beweis, dass Warten individuell optimal ist oder reale Scoutinggenauigkeit bekannt ist. Potenzial und Optionswert bleiben synthetisch.

### Gepaarte Robustheit und Strategie

- 0,9 patient vs base: +35,14 pp Spätrundenbindung (5/5 positiv; erste fünf Jahre +43,33 pp 5/5), +2,66 Kaderplätze (5/5). Kein kausaler Regelvorteil, sondern Machbarkeit bedingt durch Agentpräferenz.
- 0,95 vs 0,9, base: +9,72 pp (5/5 positiv; früh +20 pp 5/5), +3,41 Plätze. Patient: +1,81 pp (3/5, früh 3/5); mixed: effektiv 0 pp, nicht robust. 1,0 vs 0,95 patient und mixed ähnlich geringe zusätzliche Vertragsbindung.
- 0,9 mixed: Team-Endkader Ø 35,8/35,3/37,1/36,8/38,1/42,7 (einzelne Endzustände 23–50). Mehr Entwicklungspräferenz = breiterer Kader in dieser Konstruktion; Identität und Ausgangskader konfundiert, keine realen Managerbewertung. 1,0 mixed Ø 41,4, volle 50 in 16 % der Endstände. 0,9 ermöglicht eine sinnvolle Bandbreite, ohne 50 zur Sollgröße zu machen.
- Realisierte Ø Wochen-PPG (mixed) 157,73/158,08/158,03 für 0,9/0,95/1,0. Unterschiede unter 2 Indexpunkten; keine Skill- oder Titelprognose. Mittlere Team-Max-Min-Wochenscore-Spanne 30,22/31,61/33,37 vs S0 patient 31,68. Deskriptiv, kein Dominanz-/Persistenzbeweis; CP8.15-Skill-/Aktivitätsdaten bleiben im dortigen Scope.

## 4. Fünf Finanzachsen (gleiche gepaarte Seed-/Jahr-Welten)

| Mixed | 0.90 | 0.95 | 1.00 |
|---|---:|---:|---:|
| Ø Markt-Cap (Mio.) | 429.09 | 454.24 | 479.60 |
| Brutto-Cut-Salary (Mio./Event) | 12.39 | 12.14 | 11.97 |
| Cut-Dead-Cap (Mio./Event) | 2.49 | 2.32 | 2.13 |
| Nettoentlastung Cut (Mio./Event) | 9.90 | 9.81 | 9.84 |
| Nettoentlastung Seller = Käuferlast (Mio./Bundle) | 32.88 | 29.61 | 29.00 |
| Saisonaler Payroll-Peak / Cap (Überschuss %) | 6.82% | 6.18% | 5.90% |
| Ende Cut-Schuld/Cap | 0.87% | 0.75% | 0.65% |
| Ende Pen-Schuld/Cap | 7.24% | 6.55% | 6.18% |
| Deadline-Gesamtschuld/Cap inkl. Sanierungs-Cuts | 12.75% | 10.96% | 10.09% |

Seller Relief und Buyer Burden sind gepaarte Full-Salary-Identitäten für komplette synthetische 1:1-Bundles; Trades löschen bestehende Schuld nicht. S0-Teilzählung unterscheidet sich, separat im Aggregat. Roster geprüft (13er-Coverage zur Deadline, max. 50, IR/Taxi nicht modelliert). Schulden je Team/Zyklus, fällige Schuld inkl. Sanierung wird aus Payroll-Spielraum vor Reset getilgt, keine Refinanzierung. Reale Käuferzustimmung, Liquidität, Verwaltungskosten, reale Vintage-Konzentration/2027er Salary und hypothetische Inseason-Käuferpeaks unbeobachtet. 2037-Settlement unbeobachtet. Trotz 55 legaler Pfade bleiben 150%→Verkauf und >200%-Peak-Stress aus CP8.15 relevant, kein stiller Erlass oder Sanktion.

## 5. Bewertung und Empfehlung

**0,9 als Diskussionsreferenz beibehalten, 0,95 als kalibrierte Rückfalloption; keine automatische Parameteränderung.** Das bestätigte Entwicklungsziel ist im Modell bei 0,9 erreichbar, wenn Manager bereit sind, dem Potenzial einen Wert zu geben: mixed 91,4 % gehalten, ca. 38 Spieler und volle wirtschaftliche Kosten. Mehr Großzügigkeit reduziert vor allem Last und verlängert Bindung nach Vertrag; kaum zusätzliche Vertragsbindung bei patient/mixed. 0,95 gewinnt +9,7 pp Base-Bindung, senkt Deadline-Schuld und bietet zwei weitere mixed-Kaderplätze, also sinnvoller Fallback, wenn echte Übergangsdaten/Hard-Failure-Prüfung zeigen, dass 0,9 zu eng ist. 1,0 nicht nötig für das bestätigte Entwicklungsziel, aber nachsichtiger zu base-Agenten. 0,9 nicht als Optimum bewiesen. 46 Cap-Cuts/Jahr bei mixed/0,9 (~7,7/Team) und reale Hard-Failure-Regelung bleiben relevante Nachteile.

Sechs Ziele: (1) Entwicklungsraum und 55 legale Pfade, echte Turnaround-/Titelchancen nicht bewiesen; (2) Entwicklungsinvestition kauft Zeit, Qualität hier nicht neu isoliert, statischer Scout; (3) Neubewertung nach Vertrag macht Besitzvorteil angreifbar, frühere CP8.15-Persistenzwerte nur bedingt übertragbar; (4) volle Salary und Cut-/Pen-Schuld spürbar, Schuld allein kann Hard-Failure auslösen; (5) heterogene Bindung/Kader zeigen Machbarkeit, kein vollständiger Rebuild-/Trade-Markt; (6) Rechenbarkeit und automatische App-Anzeige plausibel, tatsächliche Sleeper-Konfiguration, Korrekturledger, Hard-Failure-Protokoll und Commissioner-Aufwand noch zu prüfen. Keine Nordstern-, Live-Regel-, Modell- oder Produktivcode-Änderung.

Empfehlung zur Diskussion: vollständiges Paket bei 0,9 mit S0-50 als ernsthafter einfacherer Alternative (hohe Bindung, geringere Schuld, weniger wirtschaftliche Differenzierung), 0,95 als Sensitivität/Fallback statt viertem System. Keine weitere breite synthetische Suche vor Vorstellung notwendig. Vor Inkraftsetzung reale sechs-Team-Shadow-Cap-/Übergangsgehaltsliste und schuldfreie Anfangsledger, genaue Rookie-Minimum-/Undrafted-Definition, atomarer Transaktionsledger/Überzugsstichtag, Behandlung Pflichtdraft, Hard-Failure-Verfahren, IR/Sleeper-Setup, gemeinsamer Starttermin und Ligavotum. Liga-Papier trennt synthetische Ergebnisse von Historie und Regelwahl.

## 6. Reproduktion und Audit
Node v24.24.0, eingefrorene Source-Hashes per cp8_mechanics.read geprüft; CP8.15 unverändert. 550 Jahreszustände, 3.300 Team-Deadline-Prüfungen, 2.970 Team-Carry-Vergleiche, 28.995 Full-Salary-Cut- und 431 Full-Salary-Trade-Identitäten, 32.773 fixe neue Rookie-Salary-Prüfungen, 550 unabhängige Karriere-Replay-Vergleiche. Seed11 0,9 patient byte-identisch reproduziert. Keine unabhängige Peer-Review, CI oder produktiver Integrationstest. Raw-Ausgaben lokal erzeugt, kompakte Ergebnisse und Quellen persistiert; Raw reproduzierbar.

Aus dem Benchmark-Ordner:
```bash
mkdir -p runs
for m in S0 P0.9 P0.95 P1; do
  for p in base patient; do
    for s in 11 29 47 83 101; do node cp8_16_rookie_calibration.mjs "$s" 10 "$m" "$p" > "runs/$s-$m-$p.json"; done
  done
done
for m in P0.9 P0.95 P1; do
  for s in 11 29 47 83 101; do node cp8_16_rookie_calibration.mjs "$s" 10 "$m" mixed > "runs/$s-$m-mixed.json"; done
done
node cp8_16_career_audit.mjs > careers.json
python cp8_16_aggregate.py runs careers.json 2026-12-24-cp8-16-seed-digest.json > 2026-12-24-cp8-16-aggregate.json
```
