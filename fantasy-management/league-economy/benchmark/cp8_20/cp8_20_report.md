# CP8.20 – Forschungsabschluss und Diskussionspaket (25.12.2026)

> **Aktualitätsvermerk 26.12.2026 (CP8.22, Roberts bestätigte neue Hauptvariante; keine Ligaregel):** Der gemeinsame Cap wird aus den 150 höchsten **reinen Performance Salaries** des ligaweiten Marktes berechnet (Summe / 6, Faktor 1,0), unabhängig von tatsächlichen Rookie-Festverträgen und Floors. Rookie-Maximum 2,0 % des Vorjahres-Caps, 42er Potenzkurve (Exponent 3,5, Ende 0,30 %, undrafted 0,25 %, 65/35), sonstige jüngste CP8.20-Mechaniken unverändert. Alle gehaltenen Spieler inklusive IR werden voll angerechnet. Top 25 ist ein **Budgetmaßstab**, keine Spieleranzahlgrenze. Aktuelle sechs Kader incl. Swift-Trade, Verletzungs-Replay, Kaderstrategien 30/35/40/45 bei gleichem Cap, Quellen und Reproduktion im [CP8.22-Bericht](../cp8_22/README.md). Robert hält Vollreform bereits 2027 für denkbar, spätestens 2028 als Zielvorstellung; 2027 nur bei gemeinsamem Beschluss, Übergangsprüfung und rechtzeitiger App-Umsetzung. Gestufte Einführung bleibt Option. Modell und Timing getrennt entscheiden. Die folgenden älteren Präferenzen (0,9/3,5 %, Vollreform frühestens 2028) sind insoweit **historisch abgelöst**, nicht rückwirkend umgeschrieben. Gezielter Langzeitvergleich, Marcel-Review, Liga-Votum und offene Detail-/Vollzugsgates stehen aus. Das PDF-Paket vom 25.12. ist historischer CP8.20-Stand und nicht zur Freigabe als aktuelle Hauptvariante geeignet.


**Refs #1344 · Draft PR #1576 · keine produktive Regeländerung.** Auftrag: gezielte letzte Rechenprüfung nach CP8.19, keine breite Modellsuche. Commissioner-Review Robert/Marcel vor gemeinsamer Diskussion mit allen sechs Managern. Regelpräferenzen sind keine beschlossenen Ligaregeln. Nordstern bleibt unverändert. Modellwahl und Einführungszeitpunkt separat abstimmen: 2027 möglichst Kadererweiterung bei heutigem Salary, vollständige Reform frühestens 2028.

## Entscheidungskonsolidierung

| Bereich | Präferenz / Status |
|---|---|
| Kader | 50 reguläre Plätze **maximal**, zusätzlich 5 IR, kein Taxi; alle gehaltenen Spieler inklusive IR zählen vollständig (heute Top 20). S0-50 als ernsthafte Alternative; Detail IR/Taxi für die Zwischenphase noch klären. |
| Performance | Jährliche Preise, 3 Jahre historische Leistung, positionsabhängige Kritikalität, A-T1 Preis-/Floor-Parameter aus CP8.4. |
| Rookie | 7 Runden, freiwilliger Verzicht; Festlaufzeiten 3/3/3/4/4/5/5. Fantasy-Grid 42 Picks, 3,5 % bis 0,3 % Vorjahres-Cap, Exponent 3,5 (Robert ausdrücklich bestätigt am 25.12.); 65 % Fantasy-Preis, 35 % NFL-Draft-Preis. Staffel 100/125/150/175/200 % des Startpreises ausdrücklich bestätigt. |
| Vertrag | Trade erhält Festvertrag, jeder Cut beendet ihn unwiderruflich. Danach Performance mit ursprünglichem zeitlich befristetem Floor, nach Ablauf normales Performance-Salary. Fantasy-undrafted sofort Performance plus NFL-Floor; 3-Jahres-Floor als Modellparameter. |
| Cap | 0,9 × Summe teuerste 120 Spieler / sechs. Kein festes Budget in Dollar. |
| Überzug | Separate Schuld pro neu verursachter zusätzlicher Überziehung, auch unter früherem Höchststand. Keine Erstattung bei Entlastung, keine Rekursion, kein High-Water-Ansatz. Keine Schuld durch mechanische Zwangs-Cuts oder reines Repricing. |
| Cuts/Deadline | Freiwillige Cuts 50/30/15/5 % je 0/1/2/3+ überstandene Deadlines im aktuellen Team, ohne Rabatt beim neuen Besitzer; Auto-Cuts ohne Zusatz-Dead-Cap. Wiederholt sechsthöchster Spieler nach Salary; auch die fünf teuersten sind im Extremfall nicht absolut geschützt. Vollständige fällige Schuld in der Last berücksichtigen, Reset erst nach Abwicklung. |
| App | Permanenter Outlook mit hypothetischer Cut-Liste, Nettoentlastung, Restlast und Frühwarnung; keine manuelle Buchhaltung für Manager. |

**Review-Gates:** genaue Anwendung auf Altjahrgänge (2025/26/27, historische Cuts, alter/neuer Grid), Cut-Fallback-Feinreihenfolge und Gleichstände, Tenure-Stichtag, Reversal/Providerkorrektur, Zeitpunkt und Reihenfolge von Preisveröffentlichung, Draft und Deadline, tatsächlicher Sleeper-Vollzug. Keine rückwirkenden Schulden in den Szenarien. 2027-Klasse und neue NFL-Saison noch nicht bekannt. 2028-Zahlen sind Sensitivität, kein Forecast. Die primäre Rechenvariante ist **keine Festlegung des Übergangsrechts**.

## Eingefrorene Evidenz

Main `45f541f317016b3e8b0e79173d1e54078c5bc7b3`, Stand 25.12.26, Woche 16, gewertete Woche 15. Unter `workspace_input.json` kompakte, reproduzierbare Projektion der im Main gespeicherten Primärquellen; zentrale Blob-SHAs in sourceRefs. Alle 206 gehaltenen Spieler sind eindeutig identifiziert, einschließlich Reserve und ehemaligem Taxi; 894 Marktspieler, 305 unbekannte NFL-Erfahrungsjahre nur im Markt. Preise dieser Spieler zwischen niedrigem und hohem allgemeinen Minimum modelliert; kein willkürliches Nulljahr. In allen zwölf Varianten stimmen beide realen Top120-Cap-Grenzen exakt überein. Historische Daten: League.json, TeamCapOutlook.json, Transactions.json, historische Drafts/Transactions 2024–26, data-derived/player-valuation/nfl-reise/2026/week-15.json und 2024/25 week-17.json, data-canonical/nfl/draft/2010–26.json, data-canonical/nfl/rosters/2026.json. CP8.11 tatsächliche Cut-Stichprobe: 121, 116 mit neuem Preis gematcht (114 exakt, 2 Grenzen), 5 fehlen.

## Ergebnis

Heute Cap 428,891 Mio.; S0 2027 vorläufig 440,284 Mio.; A-T1 mit neuen Vertragspreisen und eingefrorenen vollständigen Saisons 2023–25 (2026) 440,294 Mio. Primäre 2027 Schattenrechnung 454,257 Mio., Daten 2024–26 bis W15; Altjahrgänge neu 42er Grid, Alt-Cuts beenden Fixvertrag (Annahme). Ohne fiktiven rückwirkenden Schuldsaldo:

| Team | Ist 2026 Cap Space | Ist voll | S0 2027 Space | Neu 2027 voll | Neu 2027 Space | Auto-Cuts |
|---|---:|---:|---:|---:|---:|---:|
| Mighty Giants | -11,57 | 496,92 | -46,76 | 643,46 | -189,21 | 8 |
| Ruhr Valley Packers | -14,74 | 485,44 | -25,55 | 577,18 | -122,92 | 6 |
| Just Bill | -111,42 | 590,68 | -133,64 | 700,19 | -245,94 | 9 |
| Mammoth Marauders | -55,42 | 528,53 | -47,66 | 615,78 | -161,53 | 8 |
| DennisLACards | 100,59 | 334,56 | 79,69 | 421,02 | 33,24 | 0 |
| TimpaBay | -32,89 | 500,02 | -53,48 | 609,12 | -154,86 | 7 |

Mio. Salary; Ist umfasst nur Top20 für Cap Space. 38 hypothetische Auto-Cuts, ca. 910,8 Mio. freigesetzte Payroll. Kein reales Handeln, keine automatische Wiedereinstellung und kein Manager-Ranking. Fünf unabhängige einseitige Moves zu Dennis illustrieren freien Cap; sie sind nicht gemeinsam finanzierbar und keine Angebote. S0-50 verändert bei identischem Kader weder Preis noch Cap.

Alle 42 Pick-Preise, Ausgangs- und Folgekader, simulierte Cut-Listen inklusive Reihenfolge und Nettoentlastung, freiwillige Cuts, Echt-Trade-Repricing, Cut-Historien-Repricing und alternative Preiswelten in `model_results.json.gz`. 12 Szenarien: Jahre 2026/27/28 × 42er retro mit historischen Cuts / 42er retro ohne historische Cuts / altes 30er Grid retro mit Cuts / keine Altverträge. 2027 Cap je 454,257 / 453,756 / 451,797 / 443,752; eingefrorene 2028-Primärsensitivität 453,265 Mio., ohne 2027-Klasse.

### Validierung

- 894/894 aktuelle und vorläufige Salary-v1-Preise (±2 Dollar), beide Caps exakt. Sechs Team-Top20-Summen sowie Auto-Cut-ID-Reihenfolgen aktuell und projected exakt.
- Endpunkte und strikt fallende 42er Pick-Kurve; maximaler alter Prozentsatz unverändert.
- Normierter Cap 100: 90→120→105→115→115→90→110. Einzelbuchung 20+10+10=40 statt historisch 20 High-Water. Kein doppeltes Buchen eines unveränderten Zustands.
- 105 % Schuld: alle sechs Roster können bis 0 dezimiert werden, verbleibende Restlast 5 % Cap vor Reset; mechanischer Cut ohne Gebühr.
- Identische JSON-Ausgabe zweier vollständiger Durchläufe. Keine exakte historische Ledger-Rekonstruktion, keine Verhaltenssimulation oder Vorhersage.
- CP7–8.19 bleiben mit damaligen Voraussetzungen gültig (u.a. High-Water, 30er Grid, teils verpflichtende Picks, 50 ohne extra IR, unterschiedlich bepreiste Auto-Cuts). Insbesondere CP8.15/18 dürfen nicht als Langzeitnachweis der kompletten finalen Regelkombination gelesen werden.

## Reproduktion

Vom Repository-Root aus, Python 3; Rechnungen nutzen nur Standardbibliothek. PDF: reportlab, pypdf, DejaVu Sans. Alle deutschsprachigen Texte und Vektorgrafiken des 50-seitigen PDF-Pakets liegen vollständig in `render_salary_reform.py`. PDFs sind separat im Commissioner-Review bereitgestellt, nicht Teil produktiver App-Daten.

```bash
cd fantasy-management/league-economy/benchmark/cp8_20
python cp8_20_real_model.py workspace_input.json /tmp/cp8_20-results.json ../2026-12-23-cp8-11-deadcap-whatif-2026.json
gzip -dc model_results.json.gz | cmp - /tmp/cp8_20-results.json
python render_salary_reform.py /tmp/cp8_20-results.json /tmp/salary-reform-pdf
```

- SHA256 Eingang: e8ba598dd933185e558ae123ebbfab920b4a51f6ca21be0328c84174e5c2b106
- SHA256 Ergebnis entpackt: 2ed85ee9169e10a52d4ce8a5eff923b3db11cd260fd7e70b33f772e9b4f997b2
- SHA256 Ergebnis gzip: ca0a7f5b70903599d828521711336a0800ba62dae8432af30bcab6396f85059f

Nächster Schritt: Marcel erhält Hauptpapier sowie Anlagen A–E zur kritischen Prüfung. Erst danach gemeinsame Diskussion aller sechs Manager, getrennte Abstimmungen über Regelmodell und Einführung. Kein Merge ohne Freigabe und keine Änderung des Nordsterns oder produktiver Regeln.


## Redaktionelle Revision 2 – Manager-Leseweg (25.12.2026)

Nach Roberts Review wurde ausschließlich die Vermittlung überarbeitet: 2 Seiten Einstieg (Problem, sechs Ziele, Vorschlag, Entscheidungspfad); 14 Seiten Anlage A mit je geltender Regel, Reformpräferenz, Motivation, konkreten realen Spielern/Kadern, Folgen und Nachteilen; Anlage B (16 S.), C (6 S.) und D (6 S.) inhaltlich exakt unverändert; die bisherige technische A wurde als E (6 S.) erhalten. Formeln stehen außerhalb des Manager-Lesewegs. Insgesamt 50 S., alle Dokumente separat und gesammelt. Beispiele u.a. Marvin Harrison Jr. (21. Gehalt), TreVeyon Henderson (IR), McBride/Henry, Dart/Love, Swift-Cut/realer W9-Trade, Dennis Käuferrolle und konkret geordneter Mighty-Giants-Outlook. Dieselbe eingefrorene CP8.20-Datenbasis und dieselben offenen Review-Gates; keinerlei Regel-/Daten-/Rechenänderung. PDF-Seitensummen, Layout, Vollständigkeit und B–D Textgleichheit geprüft. Die aktualisierten Dokumente stehen privat in Roberts vorhandenen Drive-Ordner; keine Freigabe erteilt. Die alte PDF-Fassung bleibt via vorherigem Git-Commit reproduzierbar.
