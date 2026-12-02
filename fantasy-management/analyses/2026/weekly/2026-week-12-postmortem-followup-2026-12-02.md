# Mighty Giants — Week 12: Finalitäts- und Beobachtungsnachtrag (02.12.2026)

**Bezug:** [Postmortem](2026-week-12-roster-lineup-postmortem.md), [Ex-ante](2026-week-12-lineup-ex-ante-decisions.md), #208. Nutzerfreigabe zur Folgeprüfung 02.12.2026. Historische Akten bleiben unverändert. Kein neuer Decision Record.

## 1. Finalitätsbrücke

| Evidenz | Blob / Stand | Befund |
|---|---|---|
| Liga-W12-Matchup | `data-source/leagues/nfl-reise/seasons/2026/matchups/week-12.json` f6117c1c7efe7f8e3f08e9e247c7abcb54a16f76 | unverändert, 129,36 |
| PlayerWeekFantasy | `data-derived/player-week-fantasy/nfl-reise/2026/12.json` dddc13d51673d5806f49b6f186137907d691d271 | ActualScoringEvidenceFinalized=true; 841 final; TargetWeeklyRosterFinalized=false |
| Snap Counts | `data-source/nfl/snap-counts/2026/12.json` 9628863eca79ac53aeb78cc7a64ee756ef70663c | 1.492 Zeilen, 16/16 Games mit Records, Finalized=false |
| NFL-Finality / Best Ball | ursprünglich im Postmortem geprüft | 16/16 NFL-Spiele final; Best Ball 196,32; kein neuer Best-Ball-Methodenwechsel |

Abgleich über CanonicalPlayerID, ausschließlich Actual.State=final, numerische Gleichheit mit Toleranz 0,00001. 37/37 Wochenpool-Zeilen übereinstimmend, keine fehlende oder abweichende Actual-Zeile; alle 13 Starter 129,36. ScoringProfile: 41 Settings, SettingsHash sha256:1495de25c56dd51836665d2643ee066a954c3c8941efb6ce518b83e71f137300 (wie ursprüngliches TWP). Status: Liga- und Derived-Actual-Abgleich bestätigt; Snap-/Weekly-Roster-Finality weiterhin offen. Kein vollständiger harmonisierter Routes-/Targets-/Touch-Nachweis. Projektionen der ursprünglichen Ex-ante-Akte nicht ersetzt.

## 2. Rosterweiter Snap-Readback

Alle Punkte = Liga-Ist = Derived-Ist. Snap-Anteile aus nicht finalisiertem Provider-Snapshot; fehlende Snap-Zeile ist nicht automatisch Null oder Inactive. Kicker separat.

| Spieler (Sleeper-ID) | Ist | Offense Snaps | Share |
|---|---:|---:|---:|
| Mahomes 4046 | 7,16 | 53 | 100 % |
| Daniels 11566 | 8,10 | 58 | 95 % |
| Barkley 4866 | 0,70 | 10 | 17 % |
| Swift 6790 | 29,20 | 37 | 49 % |
| Pickens 8137 | 11,70 | 59 | 77 % |
| Nabers 11632 | 11,70 | 43 | 77 % |
| Loveland 12517 | −0,50 | 7 | 9 % |
| McBride 8130 | 18,70 | 59 | 94 % |
| Skattebo 12481 | 7,30 | 30 | 54 % |
| Brown 9224 | 4,00 | 35 | 59 % |
| Hall 8155 | 2,30 | 19 | 35 % |
| Meyers 5947 | 12,00 | 52 | 88 % |
| Fairbairn 3451 | 17,00 | 0 (14 ST) | 0 % |
| Shough 12545 | 14,22 | 64 | 90 % |
| Monangai 12534 | 15,90 | 27 | 36 % |
| Warren 12518 | 12,30 | 55 | 86 % |
| Harrison 11628 | 16,30 | 52 | 68 % |
| Mitchell 11625 | 15,50 | 35 | 65 % |
| McMillan 12526 | 13,70 | 53 | 87 % |
| Fannin 12506 | 10,90 | 57 | 85 % |
| Waddle 7526 | 10,30 | 47 | 66 % |
| Bryant 12492 | 8,20 | 42 | 59 % |
| Bernard 13274 | 6,80 | 37 | 77 % |
| Sampson 12469 | 6,10 | 39 | 58 % |
| McConkey 11635 | 5,80 | 56 | 77 % |
| Thomas 11631 | 1,70 | 41 | 69 % |
| Bech 12483 | 1,30 | 30 | 55 % |
| Antonio Williams 13301 | 7,20 | 43 | 70 % |
| Chris Bell 13311 | 5,40 | 52 | 71 % |
| Walker 8151 | 0 | fehlt | — |
| Love 13287 | 0 | fehlt | — |
| Nacua 9493 | 0 | fehlt | — |
| Dart 12508 | 0 | fehlt | — |
| Brooks 11583 | 0 | fehlt | — |
| Adams 2133 | 0 | fehlt | — |
| Pierce 8142 | 0 | fehlt | — |
| Stribling 13417 | 0 | fehlt | — |

Namensauflösung über historischen Wochenpool und den Overview, nicht aus fehlenden Snaps ableiten. Die Tabelle unterscheidet keine mutmaßlichen Gründe für Abwesenheit. Harrison 68 % statt der zuvor extern geschätzten ca. 67 %; die Provider können verschiedene Nenner/Revisionen verwenden. Hall 35 %, Brown 59 %, Swift 49 %: Anlass zu Rollenprüfung, aber kein Beweis von strukturellem Verlust allein aus einer Woche. Thomas 69 % bei geringer Produktion: Einsatzzeit nicht mit Target-Opportunity verwechseln.

## 3. Beobachtungs- und Klassifikationsreview

Basis: `fantasy-management/generated/operations/managed-roster-overview.json` Blob 0820970a968bc74321cbef3d8b527f582f9ebefb (02.12. 04:47 UTC quellenderiviert), Classification Seed 14.11.; Snapshot vor dem heutigen Waiver-Fenster, kein Nachweis späterer Adds/Drops. State-Seed 4db2bd37b86b28e8c0718321f2c79c246209324a. 30 aktive / 5 Reserve / 2 Taxi; drei unklassifiziert; 0 bestätigte allgemeine Churn-Slots bei Ziel 2; review_required. Dynamischer Target-Selector managed-roster-health deckt die eigenen Spieler mit role-opportunity, injury-status, market-movement, redraft-adp-movement und season-projection-movement ab. Kein doppeltes Target anlegen; fehlende qualitative Shards sind nicht mit fehlender Monitoring-Konfiguration gleichzusetzen. Der Header bleibt unverändert.

| Spieler | bestehende Rolle/Security | Neubewertung / Recheck-Trigger |
|---|---|---|
| Brown | starter_rotation / strong_hold | Weekly-Starterstatus neu prüfen; 4–6 Wochen Carries/Targets, Perine-Rotation und Receiving-Usage; Dynasty-Hold nicht automatisch auflösen |
| Hall | core_starter / locked | nach Bye Allen-Competition und Receiving-Rolle prüfen; Weekly-Rolle ≠ langfristiger Kernstatus |
| Barkley | starter_rotation / strong_hold | offizielle Practice/Return-Information, wiederkehrende Beschwerden und aktive Workload; Insurance-Optionen |
| Thomas | prospect / hold | priorisierte Retention-/Trade-Grenze; Zielanteil trotz Washington-Ausfall, Markt/Liquidität, Salary/Projected Salary und Replacement prüfen |
| Mitchell | unclassified | Kandidat für Rotation/Backup; Deep-Target- und Route-Stabilität, Markt und langfristige Rolle prüfen; nicht allein nach TD einstufen |
| Harrison | starter_rotation / strong_hold | Target Share, Route Participation, Dell/Collins; TD nicht übergewichten |
| Fannin | starter_rotation / strong_hold | QB-Wechsel-Hypothese mit Targets/Routes und tatsächlicher TE-Coverage prüfen |
| Bech, Bryant | unclassified | vollständige Retention-/Churn-Boundary gemeinsam mit Mitchell prüfen |
| Meyers, Bernard | backup / conditional; prospect / conditional | vorhandene Boundary, Win-now-Utility und Prospect-Upside getrennt bewerten |
| Cameron | nicht im eigenen 04:47-Overview; aktueller Besitz offen | Washington-Rückkehr, eigenständige Rolle/Red-Zone-Targets, Markt und positiver FA-Gate vor Watch-Aufnahme; kein automatisch bestätigtes Add oder Target |

Keine neuen endgültigen Role-/Security-Klassifikationen oder Baselines: kurzfristiger Review liefert noch nicht den vollständigen aktuellen Markt-/Salary-/Coverage- und Ownership-Nachweis für einen kanonischen Seed-Wechsel. Insbesondere keine Herabstufung eines Dynasty-Core-Assets allein aus Week 12. Der bestehende Churn-Bedarf wird nicht künstlich durch neue Labels „gelöst“. Konkrete Recheck-Thesen sind datiert in diesem Review, nicht als verifizierte Material-State-Baselines gespeichert. Nächster Schritt: tatsächliche aktuelle Waiver-Ownership, aktuelle Market-/Salary-Inputs und vollständige Boundary-Alternativen prüfen; erst dann klassifizieren bzw. ggf. ein eigenständiges Watch-Target für bestätigten FA mit Baseline vorschlagen.

### Ergänzender Markt-/Ownership-Abgleich am 02.12.2026

Nach dem ersten Review wurden die folgenden aktuellen Repository-Inputs gelesen: Canonical `rosters.json` bb951d6124d8db5b0a387c8582d796cb512084c6 (alle 6 Rosters inkl. Reserve/Taxi), `transactions/week-13.json` fe51488c7066f6687ef680d6bfaa4f7768ef205c (leer), `managed-roster-signals.json` 9d1f3b9caffbea1d43ab3429b0441fb4312731e6. Eigener 37er-Pool stimmt mit aktueller Canonical Ownership überein. Das FA-Board 95995c2a4aeb7d667d719665adc08208d95ce705 meldet quality=ok, keine aktive FA-Draft-Zuordnung und Josh Cameron (Sleeper 13394) als available, Active-Slot-Kosten 1, keine Reserve-/Taxi-Eligibility; auch in Canonical Ownership kein Besitzer. Das ist der bestätigte Repository-Snapshot, kein Beweis eines aktuellen Sleeper-Liveabrufs; vor tatsächlicher Transaktion revalidieren. Der frühere offene Ownership-Punkt im Abschnitt 3 ist damit für diesen Snapshot geklärt.

Markt-Snapshots vom 02.12., FantasyPros (04:47 UTC) `data-source/market/expert-consensus/fantasypros/dynasty-superflex-ppr/snapshots/2026-12-02/ranking.csv` 9d5c8695e9277f146bc04b3ae107a85c022f77f9; FantasyCalc (Raw 04:47 UTC) `data-source/market/market-value/fantasycalc/dynasty-superflex-ppr-8-team/snapshots/2026-12-02/ranking.csv` 61e5412acc789f6cc5dbd12722acbd5b28d94897. Letzteres ist ein 8-Team-Superflex-Proxy, kein eigener 6-Team-Tradepreis. Keine neue Live-API-Aktualisierung ausgelöst; reine Prüfung/Beobachtung, kein verbindlicher Trade- oder Waiver-Preis.

| Spieler | FP Pos-Rank | FC Wert | FC 30d Δ | Salary / Projected (Mio., gerundet) |
|---|---:|---:|---:|---:|
| Hall | RB10 | 3.202 | −250 | 26,53 / 19,61 |
| Brown | RB13 | 2.726 | −432 | 22,96 / 28,58 |
| Barkley | RB18 | 2.160 | −743 | 35,62 / 27,01 |
| Fannin | TE5 | 3.456 | +670 | 7,54 / 11,90 |
| Harrison | WR37 | 1.979 | −25 | 8,14 / 9,63 |
| Thomas | WR43 | 1.583 | −221 | 13,60 / 12,79 |
| Meyers | WR50 | 1.448 | +124 | 18,24 / 15,30 |
| Mitchell | WR49 | 1.320 | +135 | 1,96 / 4,42 |
| Bernard | WR55 | 1.595 | −412 | 0 / 3,29 |
| Bryant | WR58 | 1.231 | +15 | 1,14 / 3,29 |
| Bech | WR87 | 1.075 | +631 | 0,45 / 1,34 |
| Cameron | WR105 | 1.108 | +452 | nicht aus eigenem Roster-Signal ablesbar |

Interpretation: Brown ist im zukünftigen Salary teurer als Hall; die früheren ungefähren Salary-Angaben im ursprünglichen Review sind historische Werte. Thomas ist am Markt weiterhin wertvoller als Cameron; insbesondere ein Drop ohne Trade-Check würde Asset-Wert riskieren. Meyers bietet aktuelle Win-now-Utility, hat aber höhere projizierte Salary als Thomas; die jungen günstigen Mitchell/Bryant/Bech benötigen einen gemeinsamen Retention-Vergleich, nicht pauschale Promotion oder Cuts aufgrund einer Woche. Bechs 30-Tage-Trend trotz schwachem aktuellem Outcome verdient Ursachenprüfung. Roster-Classification bleibt bewusst unverändert: dies ist ein gezieltes Boundary-Review, kein vollständiger aktueller Role-/Security-Audit einschließlich Vertrag, Depth-Chart, Mehrwochen-Usage, Injury- und Coverage-Alternativen.

**Cameron-Watch-Vorschlag:** `josh-cameron-2026`, Player-ID 13394, Profile role-opportunity und market-movement (Priorität medium), Recheck bei Washington-Rückkehr und nach zwei weiteren Jacksonville-Spielen. RotoWire [Week 12](https://www.rotowire.com/football/article/nfl-box-score-breakdown-week-12-recap-usage-stats-149449) berichtet in zugänglichen Suchauszügen 23 Routes (72 %), 6 Targets (20 %) und 5/58, Thomas ebenfalls 23 Routes, aber nur 2 Targets. [DraftSharks](https://www.draftsharks.com/fantasy-football-news/84588/josh-cameron-leads-jacksonville-in-slot-snaps-and-is-worth-a-waiver-add) bestätigt die gestiegene Slot-Rolle bei Washingtons Ausfall, mit abweichender Snap-Zählung (40 vs RotoWire 39). [DraftKings Network 01.12.](https://dknetwork.draftkings.com/2026/12/01/is-josh-cameron-a-week-13-fantasy-football-sleeper-if-parker-washington-sits/) stützt den bedingten Einsatzpfad. [RotoBaller 02.12.](https://www.rotoballer.com/player-news/parker-washington-not-expected-to-practice-wednesday-but-is-feeling-better/2010206) zitiert den Coach zur Woche-zu-Woche-Verletzung; tatsächliche Practice/Return nicht unabhängig offiziell bestätigt. Beobachtung auch bei rückläufigem Trending sinnvoll, solange eigenständige Rolle ungeklärt; Exit bei nachhaltig verlorener Opportunity und fehlender liga-spezifischer Retention-Relevanz. Keine automatisch übertragene Redraft-Add-Empfehlung. Spezifische Watch-Konfiguration/Erstbaseline erst als eigener genehmigter, validierter State-Schritt; noch keine dauerhafte Watch aktiviert.

## 4. Forschungs- und Prozess-Handoff

#1780 verfolgt situative PBP-Usage als Shared-Data-Forschung, nicht als neuer Fantasy-Operations-Source-Store. #204 bleibt Consumer-Kontext. Weather-Check / manuelle Quellenprüfung separat über #206. Keine Änderung der bestehenden FLEX-Regeln, V4-C, Source-/Derived-Writer, Monitoring-Automation, Roster-State oder Ex-ante-Akte.

