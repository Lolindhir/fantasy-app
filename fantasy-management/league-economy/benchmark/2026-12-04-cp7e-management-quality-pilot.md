# CP7e – Kontrollierter Pilot zur Managementqualität

> 04.12.2026 · Issue #1344 · Draft PR #1576 · **Research-only, kein Liga-Regelbeschluss.** Fortsetzung von [CP7d.3](2026-11-28-cp7d3-saturation-comparison.md). Die vom Nutzer am 04.12. bestätigte Scope-Grenze ist im Issue festgehalten: Salary nach festen historischen Performance-Regeln, keine Player Ratings oder individuellen Zukunftsprognosen als Salary-Inputs. #1785 und #1451 bleiben unabhängige Programme. Keine Änderung produktiver Modelle, Writer, Liga-/Sleeper-Regeln oder Merge. Nordstern bleibt geschützt.

## 1. Fragestellung und vorläufiges Experiment

Prüfe, ob ein Manager mit weniger künstlichen Einschätzungs-/Entscheidungsfehlern im selben Regelpaket und bei identischer exogener Spielerentwicklung ein höheres sportliches Potenzial erarbeitet. Ziel 2 (gutes Management muss belohnt werden) ist eigenständig, nicht aus kleinerer Endspread ableitbar. Kein Test tatsächlicher sechs Personen; keine Modellierung realer NFL-Prognosequalität.

[Rechenkern](cp7e_decision_quality.mjs) Blob 86b83786ac1d059e2c8215effda87ee66332479d, abgeleitet vom CP7d.3-V2-Kern. Eingefrorene CP6r-, CSV- und Cut-Probe-Blobs beim Node-Start per Git-Blob-SHA geprüft. Reproduktionsbeispiel: `node fantasy-management/league-economy/benchmark/cp7e_decision_quality.mjs 11 5 30 45 S0,A,B,C 5 joint`. Control: focus -1 und skill control. Der V8-Rechenkern wurde tatsächlich ausgeführt, unabhängiger Node-CLI/CI-Lauf noch offen.

Design:
- Seeds 11/29, fünf modellierte Jahre 2027–31, gleiche 30er-Startroster pro Seed in allen Lanes und Gegenläufen. S0 30 regulär+bis2 Taxi, Reformpakete A/B/C 45 regulär. Historischer Salary-Proxy und alle Vertrags-, Cap-, Deadline-/FA-Kontrollregeln wie CP7d.3-V2, insbesondere keine zusätzliche Preisprognose oder neue Score-Quelle.
- Alle Agenten gleicher Strategieparameter reload, unabhängig von Skill. Ein Kontrolllauf je Modell und Seed mit zusätzlichem normalverteilten Signalfehler sigma=3 Indexpunkte für alle sechs Manager. Joint-Treatment reduziert ausschließlich für den Fokusmanager beide Fehlerkanäle auf sigma=0,75, andere fünf Agenten unverändert. Normale Ziehung deterministisch aus Seed/Team-ID/Player-ID/Jahr/Kanal; gleicher standardisierter Fehler in gepaarten Welten.
- Draftkanal: vorhandener synthetischer Scout-Wert plus Fehler; keine Einsicht in talent oder realisierte zukünftige Entwicklung. Rosterkanal: zusätzliche Fehler relativ zu den vorhandenen bekannten/scout-Werten; positiv/fehlend bleibt als Coverage-Kriterium im Entscheidungssystem erhalten. Separate gecachte Entscheidungssicht, tatsächliche Salary/Cap/Eligibility, Marktpreise und h-Vektor werden nicht direkt manipuliert. Fehler wirken auf Bewertungsfunktion (Starterpotenzial, Bench, Youth), Capacity-Trim, Cut-Loss, FA-Shortlist und Trade-Utility. Gemeinsame wahrheitsbasierte Deckungsreparatur, mechanische Cap-Kontrolle und Prioritätsregeln unverändert. Die künstlichen Signale sind **kein eigenständiges Player Rating oder Projection-Modell**. Niedrigere Fehler relativ zum bestehenden Proxy sind ein eng definierter Skill-Faktor, nicht universelle Managerqualität oder explizit bessere Vorhersage zukünftiger Fantasy-Punkte.
- Fokus Team0 (stärkster Startindex 208,51/208,67) oder Team5 (schwächster 162,09/160,56) separat. Je vier Regelpakete × zwei Seeds × drei Läufe (control, focus0 joint, focus5 joint) = 24 Hauptpfade; Seed11/Team5 vier Regelpakete × zwei einzelne Kanäle (draft only, roster only) = 8 Ablationspfade. 32 überlappende Pfade, 960 Teamjahre, 16 primäre gepaarte 5y-Kontraste, je Modell **nur vier** (zwei Seeds, zwei Foki); nicht unabhängig. Ablation je Modell eine Welt, kein additiver Effekt vorausgesetzt.
- Auswertung nach jeder FA-Phase: eigenes Roster wird in einer separaten Kopie der Welt eine Saison exogen weiterentwickelt. Ex-post optimaler 13-Slot-Index auf realisierten Saisonwerten (nicht der gewählte Manager-Lineup), feste Positionsanforderungen, unbesetzte Slots zählen 0, Taxi ausgeschlossen, keine wöchentlichen Ausfälle/Bye/Locks. Diese nächste Saison ist **nur Outcome**, nicht Input für irgendwelche Entscheidungen oder Preise. Letztes Outcome liegt damit in modellierter Saison 2032. Jährlicher careerHash auf Player-ID/active/year/realized/talent vor dem nächsten Draft bestätigt dieselben exogenen Karrierepfade unabhängig von Besitz, Salary, Draftorder und Skill. Draftpositionen und damit feste Rookie-Preise und Folgeverläufe der Liga können endogen abweichen; Salary-Regeln bleiben konstant. Hash ist ein Diagnosefingerprint, kein kryptographischer Beweis.
- Die Vergleichsgröße ist jeweiliges Treatment minus identischer Fokusmanager im Kontrolllauf (nicht bloß stärkeres vs schwächeres Team), zusätzlich relativer Abstand zur mittleren Konkurrenz und Rang. Der Gegenlauf beinhaltet endogene Reaktionen der Gegner. Kein Titel-/Championshipbeweis; Index erster Platz ist nur Bestball-Proxy.

## 2. Hauptergebnisse

[Aggregat mit allen Kontrasten, Jahres- und Finanzkennzahlen](2026-12-04-cp7e-aggregate.json), Blob 52fd71c4f404f4aa0d5f04d5ee75e3541bb8fc2f.

| Regelpaket | Ø Delta über 5 Jahre | Delta im Jahr 5 | Positive Paare /4 | Positive Fokusjahre /20 | Ø Delta gegenüber Konkurrenz | Rang1 Kontrolle→Treatment /20 |
|---|---:|---:|---:|---:|---:|---:|
| S0 | +11,12 | +17,60 | 4/4 | 18/20 | +9,07 | 6→8 |
| A | +1,38 | +0,87 | 1/4 | 9/20 | -0,04 | 7→8 |
| B | +3,74 | +6,16 | 4/4 | 14/20 | +2,74 | 7→8 |
| C | +4,70 | +6,71 | 4/4 | 14/20 | +3,94 | 7→7 |

S0 belohnt in dieser Stichprobe die geringeren Signalfehler stärker als Reformpakete. A hat nur 1/4 positive 5y-Kontraste und nahezu null relativen Mittelwert. B/C zeigen 4/4 positive 5y-Kontraste bei kleineren Effektgrößen als S0. Das ist ein ernstes Warnsignal für Ziel 2, **kein Nachweis** genereller Überlegenheit S0: verschiedene Salary-/Roster-/Contract-/Enforcement-Pakete, begrenzter Handlungsraum, ein Skill-Konstrukt, zwei Seeds, kein empirisch kalibrierter Manager. Aktuelle Regelvarianten besitzen unterschiedliche Rookie-Preise und Top20/Full-Salary-Opportunity-Kosten. Nicht aus dem Paketkontrast auf eine isolierte Ursache schließen.

| Regelpaket | Starker Start, Ø 5y | Schwacher Start, Ø 5y | Starker Start, Jahr5 | Schwacher Start, Jahr5 |
|---|---:|---:|---:|---:|
| S0 | +5,06 | +17,19 | +8,25 | +26,95 |
| A | -1,09 | +3,86 | -4,54 | +6,27 |
| B | +3,83 | +3,64 | +5,35 | +6,98 |
| C | +2,55 | +6,85 | -1,32 | +14,75 |

Ein schwacher Ausgangskader profitiert bei S0 im Durchschnitt der zwei Welten stärker; A bei Seed11/Team5 +10,04 im Fünfjahresmittel, Seed29/Team5 -2,33. Endrang S0 Team5 Seed11 5→3, Seed29 6→2; A 6→3 und 2→5; B 5→4 und 6→3; C 6→2 und 6→5. Kein eindeutiger Aufholbarkeitsnachweis: CP7f muss Startvorteil und nachfolgende Skill-Änderung getrennt prüfen, auf längeren Horizont und mehr Seeds.

## 3. Ablation: Draft vs. übrige Kaderentscheidung

Seed11/Team5, jeweils identischer Control als Bezug, Ø über fünf Jahre:
| Modell | Nur Draft | Nur Roster | Beide |
|---|---:|---:|---:|
| S0 | +4,31 | +7,84 | +15,47 |
| A | +6,40 | +2,39 | +10,04 |
| B | +2,42 | -2,18 | +2,51 |
| C | +7,40 | +3,58 | +10,41 |

Nicht-additive Interaktion, z.B. B Roster allein negativ; kleine Stichprobe. Rookie-Vertragsbasis und konkrete Erwerbs-/Cut-/FA-Entscheidungen wirken gemeinsam. Keine Behauptung, dass Dead Cap isoliert Skill belohnt/bestraft oder dass ein bestimmtes Salary-Modell die beobachtete Differenz kausal erklärt. Noch keine Variation der Aktivität, Trade-Verhandlungsfähigkeit, Informationsbudget, Gehaltsplanung oder expliziter strategischer Kompetenz. Draft-Rookie-Salary-Regel, Full-Salary vs Top20 und zusätzliche FA-Cap-Prüfung sollten als getrennte Sensitivitäten untersucht werden, insbesondere bevor das Regelpaket finalisiert wird.

## 4. Invarianten und fünf Finanzachsen

32/32 vollständige Pfade, 960 Teamjahre, 160 gleiche jährliche Karriere-Fingerprints innerhalb der Paare und 32 identische Initialzustandsvergleiche (inklusive Control-Selbstchecks). 211 Trade-Buchungen, 3649 Abgangsbuchungen mit before/after, 779 FA-Buchungen erneut anhand gespeicherter JSONs geprüft. Jede modellierte Deadline legal; Ownership eindeutig, Slot-Zählung und positive Ausgangs-Lineup-Deckung, Reform-FA-Gate cap-konform; Seller relief und Buyer burden differenzgenau, Full-Salary-Trade-Erhaltung, keine neu erzeugte Trade-Schuld, Cut-/FA-Buchung korrekt. Ex-post tatsächliche Starterdeckung kann infolge synthetischer NFL-Exits kleiner als 13 sein; leere Slots zählen null. S0 post-FA Over-Cap ist nach Testregel zulässig. Keine unabhängige CI, kein vollständiger Vintage-Audit, keine real akzeptierten Trades oder Commissioner-Minuten. Future obligations und frozen headroom im Run-Ledger keine garantierte reale Rückzahlung; paired rows enthalten Cap-Last/Dead Cap/Future Debt des Fokusmanagers. Alle fünf Finanzachsen bleiben explizit im Research-Contract.

## 5. Bewertung und Handoff

- Ziel 1: schwächere Startkader profitieren häufig, S0 in diesem Pilot am stärksten; keine allgemeine Aufholgarantie.
- Ziel 2: S0 deutlich stärkstes Signal; B/C konsistenter als A, aber nur enger künstlicher Skill-Proxy und kleine Stichprobe.
- Ziel 3: weder automatische Dominanz noch Überwindung eines dauerhaft zementierten Vorteils nachgewiesen; CP7f separat.
- Ziel 4: Full-Salary/Dead-Cap-Konsequenzen bleiben im Budget, dürfen gute Spielereinschätzungen nicht pauschal entwerten.
- Ziel 5: eine gemeinsame Strategie isoliert Skill, misst aber gerade **nicht** die Vielfalt legitimer Managerstrategien.
- Ziel 6: modellierte Compliance vollständig, praktische Durchsetzbarkeit weiterhin offen.

**CP7e Pilot geliefert.** Keine Empfehlung zur sofortigen Regelentscheidung. Vor CP8: mehr Seeds/Managerpositionen und 10y/45–50er Slot-Sensitivität mit vergleichbaren Starts; getrennte Skill-Kanäle (Draft, talent/bench, finanzielle Planung/Trade-/Aktivitätsfähigkeit) und Strategie getrennt variieren, tatsächliche historische Kalibrierung soweit möglich; Test der Salary-Preis-/Rookie-/Cap-Faktoren auf Skill-Ertrag. CP7f als nächstes separates Paket untersucht persistente Startdominanz und Aufholbarkeit: identischer einmaliger Startvorteil bei später gleichen Fähigkeiten sowie schwacher Start bei stärkerem Management; nicht Titelgleichheit erzwingen. Diese Zusatztests bleiben offen, kein unautorisierter Wechsel in Player-Rating-/Projection-Forschung. Keine produktive Änderung, keine Ratifizierung.
