# CP8.18 – Sieben Draftrunden, Rookie-Floor und ganzjährige Cap-Relevanz (25.12.2026)

**Forschung, nicht ratifiziert.** Robert bevorzugt Draft-Exklusivität für Festverträge, einen beim Rookie-Draft bekannten Mindestpreis für alle Rookies, Performance-Repricing nach Cut oder bei Fantasy-undrafted, 3/3/3/4/4/5/5 Jahre für sieben Runden und eine ganzjährig spürbare Cap-Grenze. 50 ist Obergrenze, kein Soll. Keine Änderung der sechs Ziele oder aktiver Regeln.

## Testdesign und Entscheidungen

Je fünf gekoppelte Seeds (11,29,47,83,101), 2027–36, sechs Modellmanager, gleiche 90er-Rookie-Welt pro Jahr (30 bevorzugte Kandidaten + 60 weitere, alle 90 draftbar). Gemeinsames historisches 2026er Preis-/Spielerarchiv, synthetische Kader/Karrieren, 0,9 Markt-Cap, 50 Full-Salary, Cut-Dead-Cap wie CP8.17. 100-%-Überzugsbuchung nach neuem Höchststand außer N7free.

- C5: bisherige 5 Runden 3/3/3/4/5, drei Jahre Festpreis auch für Fantasy-undrafted, Vertrag über Cut hinweg.
- N5: gleiche Runden/Laufzeiten, neue Floor-/Cut-Semantik.
- N7: 7 Runden 3/3/3/4/4/5/5, neue Semantik.
- N7free: N7 ohne Überzugsbuchung, jährliche Deadline und Cut-Schuld bleiben.
- mixed: je 3 Waiveraktionen/Team/Saison bei unterschiedlicher Geduld; mixedActive: nur Team5 12 statt 3, sonst identisch; C5/N7/N7free jeweils Zusatzpfade.

Festgehalt für Draftspieler 65 % Fantasy-/35 % NFL-Draftkurve; Trade erhält Vintage, jeder Cut beendet Festpreis unwiderruflich. Cut-Dead-Cap aus altem Gehalt; freier Spieler bekommt max(Performance, ursprünglicher Jahresstaffel-Floor). Fantasy-undrafted Startpreis 100 % NFL-Draftkurve, kein Fixgehalt. Ungeklärte Testannahmen: Floor mit 25 Prozentpunkten jährlich bis ursprüngliches Vertragsende bzw. drei NFL-Jahre für Fantasy-undrafted; danach normale Performance (kein lebenslanger Floor). Originale 30-Pick-Preiskurve und Minimum bleiben unverändert (Pick 31–42 jeweils am Fantasy-Mindestwert 0,3 %, NFL-Anteil unterscheidet weiter). Performancepreis vor Saison aus vorhandener Historie, kein wöchentliches Repricing. Alle sieben Picks obligatorisch im Modell, keine Picks als Trade-Assets. Altverträge synthetisch unverändert.

## Ergebnis

35/35 vollständige legale Zehnjahrespfade (350 Liga-, 2100 Teamjahre). Audit: 25955 Cut-Gleichungen, 226 beidseitige Salary-Transfers, 1890 Carry-Abgleiche, 53220 Festpreis-, 38230 Floor-, 49523 Performance-Zeilen, 2171 Vertragsabbrüche; gemeinsame Career-Hashes pro Seed/Jahr. Keine unabhängige CI oder reale Sleeper-Prüfung.

| Mixed, 5 Seeds × 10 Jahre | C5 | N5 | N7 | N7free |
|---|---:|---:|---:|---:|
| Ø Endkader pro Team | 40,12 | 38,92 | 43,55 | 44,27 |
| Endkader = 50 (%) | 11,0 | 7,3 | 22,7 | 26,7 |
| Cap-Cuts pro Liga/Jahr | 43,32 | 46,48 | 49,12 | 51,92 |
| Capacity-Cuts pro Liga/Jahr | 0,42 | 0,32 | 2,06 | 2,58 |
| Ø saisonale Payroll oberhalb Cap, Peak (%) | 6,18 | 6,69 | 6,58 | 17,25 |
| Deadline-Schuld (% Cap) | 11,47 | 12,70 | 12,87 | 7,78 |
| ungedraftete NFL-Jahr 1–3 im Kader/Team | 3,38 | 3,13 | 2,00 | 1,94 |
| gedraftete R4+ NFL-Jahr 4–5 im Kader/Team | 1,49 | 1,44 | 2,76 | 2,61 |

N7 vs N5: Ø +4,64 Kaderplätze (5/5 Seeds), +2,64 Cap-Cuts/Liga/Jahr (4/5), zusätzliche Deadline-Schuld +0,17 Prozentpunkte (2/5). N7 vollständige Kader nur 68/300 Teamjahre. N7 vs C5 ergibt mehr Platz für längerfristige Draftspieler, aber nicht pauschal höhere Bleibequoten der bereits bisherigen Runden.

### Durchgehender Besitz durch ursprüngliches Draftteam

Ende jeweiliges Vertragsjahr, Trades/Cuts zählen als Exit, kein Wiedereinstieg. R4 J4 C5 69,5 / N5 69,0 / N7 66,2 %; R5 J4 N7 63,8 %, R5 J5 C5 41,7 / N5 38,9 / N7 30,0 % (N7 R5 Vertrag endet bereits J4). N7 R6 J5 50,6 %, R7 J5 37,8 % (je 180 Beobachtungen). Späte Picks stellen zusätzliche langfristige Entwicklungsoptionen bereit, nicht eine Garantie. Modell-N7 R6/R7 im gehaltenen J5 Medianpreise 2,86/2,71 Mio. vs Performance-Schatten 6,29/5,21 Mio.; unterschiedliche Medianmengen, keine individuelle Ersparnis. Fantasy-undrafted J2/J3 mit Vorjahresindex >=10: Median 8,10/10,85 Mio. vs Floor 1,60/2,01 Mio. (alle, 55/53 aktive Spielerjahre), illustriert gewünschte Breakout-Neubepreisung.

N7: 418 Festvertrags-Cuts, davon 316 (75,6 %) sofort teurer; Median Erhöhung unter den 316 +1,75 Mio., keiner billiger innerhalb der ursprünglich geplanten Laufzeit. 0 dauerhaft unkündbare Verträge.

### Waiver/Überzug

Aktivitätsdifferenz (relative wöchentliche Best-Ball-Starterpunkte Team5 gegenüber anderen fünf, gepaart 12 vs 3 Waiveraktionen): C5 +6,07 (4/5 Seeds); N7 +0,78 (4/5); N7free +4,62 (5/5). N7 erster Fünfjahreszeitraum −0,74, zweiter +2,30. Teilnahme/Aktivität nicht gleich Kompetenz, keine robuste Skill- oder Titelrangfolge. Tatsächliche Adds sind hier durch Profil erzwungen (3 bzw. 12), keine autonome Frequenzreaktion messbar. N7 aktiv Deadline-Schuld +2,67 Punkte, Cap-Cuts +4,18 pro Liga/Jahr. N7 vs N7free: Payroll-Peak −10,66 Prozentpunkte in 5/5 Seeds, Deadline-Schuld +5,09 pp in 5/5; disziplinierender Preis für Überziehen. Dies belegt nicht, dass gezieltes Waiver-Horten zum Offseason-Verkauf verschwindet: nur greedy 1:1 Cap-Entlastungstrades vor Deadline, keine Inseason-Trades, Picks, Angebote, Reservierung strategischer Assets oder freiwillige Aktivitätsentscheidung. Waiver→Trade-Fälle sehr selten (C5/N7 je 5, N7free 1 in je 50 Ligajahren); kein belastbarer Verhaltenstest.

## Einordnung und nächste Entscheidung

N7 als bevorzugte Diskussionsvariante weiterführen: 50 freiwillige Kapazität, sieben Runden schaffen mehr geschützte Entwicklungsgelegenheiten; freier Markt ohne Fixvertrag ist Leistungspreisen ausgesetzt, Cut schafft keinen Rabatt. Überzugsmodell in synthetischen Pfaden wirksam, aber teurer im Deadline-Ledger. N7 vergrößert den durchschnittlichen Kader; Cap-Cuts bleiben erheblicher Druck (~8,2/Team/Jahr, ungleich verteilt). Kurzfristige Aktivität hat kleineres Modell-Delta, Managementqualität nicht isoliert geprüft. Kein empirischer Beweis, dass 7 Runden gegenüber 5 generell besser oder Puffer 0,9 optimal ist. Vor Liga-Papier: die nachfolgend bestätigten Entscheidungen umsetzen; Staffel 175/200 % J4/5 bleibt Testannahme; Übergangs-/Ledger-/Sleeper-/Hard-Failure-Gates bleiben. Keine breite Modellsuche nötig, sofern Robert keine Sensitivität wünscht.

## Reproduktion

Vom benchmark-Verzeichnis mit bestehenden CP8.17-Inputs (gleiche lokal referenzierten frozen archives):

```sh
mkdir -p runs
for seed in 11 29 47 83 101; do
  for model in C5 N5 N7 N7free; do
    node cp8_18_draft_floor.mjs "$seed" 10 "$model" mixed > "runs/$model-mixed-$seed.json"
  done
  for model in C5 N7 N7free; do
    node cp8_18_draft_floor.mjs "$seed" 10 "$model" mixedActive > "runs/$model-mixedActive-$seed.json"
  done
done
python cp8_18_aggregate.py runs > 2026-12-25-cp8-18-aggregate.json
```

[Auswertung](2026-12-25-cp8-18-aggregate.json) · [Simulator](cp8_18_draft_floor.mjs) · [Aggregator](cp8_18_aggregate.py).


### CP8.18 – Bestätigung der Draft-/Floor-Details (25.12.2026)

**Roberts bestätigte Präferenz (25.12.2026, noch kein Ligabeschluss):** maximal sieben Rookie-Draftrunden (42 nominale Picks bei sechs Teams), jeder Pick darf freiwillig ausgelassen werden; kein Pickzwang, die ursprüngliche Pickposition und Draftreihenfolge bleiben maßgeblich. Die Fantasy-Draft-Gehaltskurve wird von 30 auf 42 Positionen gestreckt, bei unverändertem bisherigen Maximalwert; der NFL-Anteil und das allgemeine Minimum bleiben unverändert. Gedraftete Rookies erhalten je nach Runde 3/3/3/4/4/5/5 Jahre Festvertrag (65 % Fantasy-/35 % NFL-Draftposition); bei Trade bleibt der Vertrag erhalten, beim Cut endet er unwiderruflich. Danach gilt jährliches Performance-Salary, mindestens die ursprünglich für das jeweilige Vertragsjahr vorgesehene Rookie-Staffel, bis zum ursprünglichen Vertragsende. Fantasy-undrafted Rookies (auch ausgelassene/nicht gewählte Spieler) erhalten keinen Festvertrag, sondern sofort Performance-Salary mit NFL-draftbasiertem Floor (100 % NFL-Draftsignal, im Test drei Rookie-Jahre). Nach Ablauf der maßgeblichen Rookie-Phase entfällt der zusätzliche Rookie-Floor vollständig; das allgemeine erfahrungsabhängige Minimum bleibt bestehen. Staffel 100/125/150/175/200 % ist der getestete Vorschlag, nicht erneut separat bestätigt. Kein Neustart durch Cut, Claim oder Trade. Keine Neuberechnung beauftragt: CP8.18 simulierte die alte 30-Pick-Kurve und Pflichtpicks; die Ergebnisse sind nicht als Validierung der gestreckten Kurve oder freiwilliger Picks zu lesen. Exakte Kurvenform und Übergangsfälle vor Umsetzung spezifizieren.
