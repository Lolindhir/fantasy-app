# CP8.5 Gesamtbewertung und Regelvorschlag Salary 2027 (Forschungsergebnis, keine Ligaregel)

Issue #1344, Research-Branch `research/1344-cp6i-starter-ceiling-20261119`, Stand 24.12.2026 (fachliche Präferenz und Dokumentationsreview; keine neuen Simulationsläufe).

> **Status:** Vorschlag aus der Forschung. Nichts davon ist beschlossen oder technisch aktiv. Der Nordstern (`fantasy-management/league-context/league-philosophy.md`) ist unverändert und noch nicht vollständig ratifiziert. Die bestätigte Rookie-Draft-Reihenfolge und die Legacy-Anreize bleiben unberührt.

Kennzeichnung in diesem Papier:

- **[aktiv]** heute geltende Ligaregel
- **[bestätigt]** bereits bestätigte Konzeptentscheidung (Detailpapiere unter `salary/`)
- **[Robert]** Präferenz aus dem Auftrag vom 23.12.2026
- **[Empfehlung]** Ergebnis dieser Forschung
- **[offen]** Ligaentscheidung, die noch fällt

> **Neuester Validierungsstand:** [CP8.15 integrierte Validierung und Kalibrierung](2026-12-24-cp8-15-integrierte-validierung.md), 115 Läufe; positive Managementwirkung, aber übermäßig hoher Kader-/Rookie-Druck und vier Deadline-Fails in 25 Hauptpfaden der 100-%-Strafvariante. Die Architektur bleibt Präferenz, Kalibrierung nicht final freigegeben. A-50 / CP8.14-Werte unten bleiben historische Benchmarks. 

## 1. Ergebnis in einem Satz

**Roberts bevorzugtes Diskussionspaket (24.12.2026):** A-50-basierte Reform mit jährlichem Performance-Salary, Positionskritikalität, voller Anrechnung, 50 regulären Plätzen plus fünf IR-Plätzen, Faktor 0,9, sieben optional belegbaren Draftrunden mit Rookie-Festverträgen 3/3/3/4/4/5/5 und zeitlich begrenztem Floor (CP8.18), Cut-Dead-Cap 50/30/15/5 % als Aufschlag sowie **transaktionsbasierter Überzugsschuld als nachgelagerter Hard Cap**. Die Schuld zählt gemeinsam mit Cut-Dead-Cap und Salaries an der nächsten Cap Deadline; kein Rückrollen erlaubter Überziehungen allein für den Cap. Der kostenlose Überzug (Cut-only, CP8.11) bleibt echte Vergleichs-/Fallbackvariante, ebenso S0-50 als Minimalreform. Der 110-%-Inseason-Puffer ist verworfen. Jeder erneut verursachte marginale Überzug wird einzeln zu 100 % belastet (Präferenz 25.12.; CP8.12/CP8.18 testeten nur Höchststände), siehe 3.4 und Nachtrag; die Liga entscheidet. **A-50 bezeichnet in der Langzeit-Evidenz weiterhin den Kernel ohne Dead Cap**, nicht das vollständige bevorzugte Paket.

Robert betont: Der heutige hohe Managementertrag muss nicht reproduziert werden. Ein geringerer positiver Skill-Ertrag ist gewünscht, sofern langfristige Qualität honoriert bleibt, bloße wöchentliche Aktivität und fortgeschriebener Besitzvorsprung weniger entscheidend werden und der Wettbewerb offener wird. Das ist eine dokumentierte Präferenz in der Reformbewertung, keine Änderung der sechs geschützten Nordstern-Ziele oder vorweggenommene Ratifizierung. Der frühere Review-Einwand eines geringeren Skill-Ertrags ist daher für sich genommen kein Ausschlussgrund.

## 2. Vergleich der Systeme

Simulation: eingefrorener CP7e-Kernel mit CP8-Erweiterungen, 6 Teams, 10 Jahre, 5 Seeds je Variante (CP8.1, `2026-12-23-cp8-1-mechanics-aggregate.json`), Management-Faktorial 20 Läufe (CP8.2). Kennzahlen des Starterindex bzw. Anteile, nicht Titelwahrscheinlichkeiten. "Startvorsprung" misst den verbleibenden Besitzvorteil in den jeweiligen Zeitfenstern, nicht die Zeit bis zur Aufholbarkeit. "Skill-Effekt" misst den Vorteil eines schwach startenden, besser gemanagten Teams. Ein positiver, aber geringerer Effekt ist nach Roberts Präferenz akzeptabel; nicht zu maximieren. S0-50 hat bei anderem Taxi-Modell im Kernel in J6–10 einen kleineren Besitzvorteil und größeren Skill-Ertrag als A-50. Beide verbessern gegenüber S0 die frühe Angreifbarkeit; für das vollständige bevorzugte Paket ist kein integrierter Langzeitvergleich vorhanden.

| System | Startvorsprung J1-5 | J6-10 | Skill-Effekt J1-5 | J6-10 | Cap-Cuts/Liga/Jahr | Kaderbindung 3+ Jahre | FA-Moves/Liga/Jahr |
|---|---|---|---|---|---|---|---|
| S0 heute (30 Plätze, Top-20 zählen) | 28,5 | 5,7 | 13,5 | 14,2 | 0 | 53 % | 1,5 |
| S0 mit 45 Plätzen | 13,3 | 1,4 | 4,7 | 13,6 | 0 | 68 % | 2,7 |
| A, 40 Plätze | 8,3 | −0,6 | 6,6 | 10,4 | 0,7 | 63 % | 0,5 |
| A, 45 Plätze (bisher) | **12,0** | **1,3** | **6,2** | **10,9** | **3,7** | **67 %** | **1,5** |
| B (A + ein Zyklus Retained Salary) | 11,1 | 0,4 | 4,1 | 11,2 | 4,3 | 67 % | 1,8 |
| **A, 50 Plätze (Kernel-Basis, CP8.14)** | **12,1** | **3,5** | **6,4** | **12,0** | **9,8** | **69 %** | **3,1** |
| S0 mit 50 Plätzen (CP8.14) | 13,8 | −0,8 | 7,8 | 18,2 | 0 | 71 % | 3,9 |
| C (mehrjährig mit Garantien) | 8,8 | 1,8 | 5,9 | 10,0 | 33,8 | 52 % | 6,0 |

A mit 40 gegen A mit 45 Plätzen: Startvorsprung −3,7 (5/5 Seeds), Cap-Cuts −3,0 (5/5), FA-Moves −1,0 (5/5), Kaderbindung −4 Prozentpunkte (5/5), Skill-Effekt ohne klare Richtung.

### Was die Mechaniken einzeln bewirken (CP8.1)

- **Kadergröße** ist der stärkste Hebel. Mehr Plätze machen starke Startkader angreifbarer und Kader stabiler. Der 50er-Nachtest (CP8.13/14) zeigt neben mehr Cap-Cuts auch stärkere Bindung später Draftpicks und höhere allgemeine Kaderbindung gegenüber A-45; kein Beweis höherer Gesamtqualität.
- **Volle Anrechnung** macht das Cap erst bindend. Mit Top-20-Anrechnung spielt das Cap im synthetischen Kernel kaum eine Rolle (S0-45: 0 Cap-Cuts); nicht auf die realen Kader/Deadline verallgemeinern.
- **Positionskritikalität** senkt den Startvorsprung (ohne sie 15,2 statt 12,0).
- **Gleitendes Minimum** nach NFL-Erfahrung hilft leicht gegenüber einem flachen Minimum.
- **Dead Cap nach Haltedauer in der Offseason** (B) ändert Startvorsprung und Kaderbindung nicht, fördert aber Trades leicht (CP8.9). In der Saison schafft ein Dead Cap Bindung an neue Entscheidungen (CP8.8/CP8.9).
- **Mehrjährige Verträge mit Garantien** (C) zerstören die Kaderstabilität.
- **Cap-Faktor:** 0,8 verschärft den Cap-Druck und senkt den Skill-Effekt, 1,0 macht den Cap weniger bindend (CP8.14); 0,9 ist ein plausibler Kompromiss, kein nachgewiesenes Optimum.

### Management und Aktivität (CP8.2)

- Gutes Management (Draft, Trades, Kaderplanung) bringt in allen Systemen einen klaren Vorteil. Langfristig ist er unter S0-45 am größten (13,6), unter A etwas kleiner (10,9).
- Mehr Waiver-Aktivität (12 statt 3 Checks pro Saison) bringt +10 bis +13,5 Punkte pro Spiel, gute In-Season-Entscheidungen +7 bis +9. Das System ändert das kaum. Größere Kader senken den Aktivitätsvorteil etwas. Die Waiver-Effekte sind eine Obergrenze, weil das Modell Claims nicht knapp macht.
- Zwei Wochen Abwesenheit kosten rund 1 Punkt pro Spiel in dieser Saison.

### Übergang 2027 mit den echten Kadern (CP8.4)

Stand Woche 15 2026. Unter A mit Faktor 0,9 halten die Teams zusammen 128 % des Caps (heute unter S0 109 %). Fünf von sechs Teams müssten zur Cap Deadline rund 9 bis 12 Spieler abgeben, Just Bill 22 Spieler und läge trotzdem 29 Mio. über dem Cap. Mit Faktor 1,0 wären es 5 bis 6 Cuts (Just Bill 16), ab Faktor 1,2 fast keine. Diese Zahlen sind illustrativ: Die Simulation cuttet mechanisch, echte Teams würden vorher traden.

Nachtest Übergangsfaktor (CP8.5, `2026-12-23-cp8-5-phasein-aggregate.json`): Ein lockerer Start (ein Jahr 1,06 oder Stufen bis 0,9) lässt den Startvorsprung in den ersten fünf Jahren um 6 bis 7 Punkte steigen (4/5 bzw. 5/5 Seeds). Der Druck im ersten Jahr ist genau das, was starke Kader angreifbar macht.

## 3. Regelvorschlag (A-50-basiertes Gesamtpaket; nicht identisch mit Benchmark A)

### 3.1 Kader

- **50 Kaderplätze** [Robert, 23.12.2026, CP8.14; zuvor 45, die Forschung hatte 40 empfohlen]. Heute 30 regulär + 5 IR + 2 Taxi [aktiv, Stand 2026]. Mit 50 Plätzen und Faktor 0,9: Startvorsprung 12,1, Management-Vorteil J6-10 12,0, Kaderbindung 69 %, Cap-Cuts ligaweit rund 10 pro Jahr, Spätrunden-Rookies bleiben länger (CP8.13/CP8.14). Faktoren 0,8, 0,95 und 1,0 geprüft und verworfen (CP8.14). Begründung für den Faktor [Robert, 23.12.2026]: Der Cap reicht für eine volle Startaufstellung (13) plus etwa drei teure Backups zu Marktpreisen (0,9 × Top 20 entspricht etwa den Gehältern der Top 16 je Team); den Rest des Kaders füllt man mit günstigen Spielern.
- Alle gehaltenen Spieler zählen voll, auch IR. 50 reguläre Plätze + fünf zusätzliche IR, kein Taxi (Robert 25.12.2026), kein Füllzwang; Sleeper-Konfiguration vor Einführung verifizieren.
- Sleeper setzt native Kadergrößen durch; die konkrete Konfiguration der 50er-Grenze einschließlich IR/Taxi muss vor Einführung verifiziert werden.

### 3.2 Performance-Salary (nach Festvertragsende, nach Cut oder bei Fantasy-undrafted; zeitlich begrenzter Rookie-Floor)

- Jährlich neu, aus der Leistung der letzten drei Saisons im Ligaformat [bestätigt].
- Leistung wird mit der **Positionskritikalität** gewichtet: Wie wichtig ist der Leistungsrang dieser Position für eine Ligaaufstellung (13 Starter: 2 QB, 2 RB, 2 WR, 2 TE, 4 FLEX, 1 K). Kritikalität wird jährlich aus dem Markt berechnet, nicht statisch [bestätigt, `salary/salary-system-redesign-concept.md` Abschnitte 21 bis 26].
- **Keine Prognosen, keine Player Ratings** als Eingabe [Robert]. Eingaben sind historische tatsächliche Leistung einschließlich Verfügbarkeit (kein Forecast; siehe AvgPotentialGame/AvgGame und Dreijahres-Floor), Positionsränge und NFL-Erfahrung; exakte Formel offen.
- Preisformel (Forschungsstand, exakte Parameter vor einer Umsetzung festzulegen): Signal = Dreijahresleistung × Kritikalität, Preis steigt unter dem Referenzwert unterproportional und darüber linear mit Elite-Aufschlag.
- **Minimum** steigt mit NFL-Erfahrung von 0,25 % auf 0,50 % des Vorjahres-Caps [bestätigt].

### 3.3 Rookie-Verträge

**Roberts bestätigte Präferenz (25.12.2026, noch kein Ligabeschluss):** maximal sieben Rookie-Draftrunden (42 nominale Picks bei sechs Teams), jeder Pick darf freiwillig ausgelassen werden; kein Pickzwang, die ursprüngliche Pickposition und Draftreihenfolge bleiben maßgeblich. Die Fantasy-Draft-Gehaltskurve wird von 30 auf 42 Positionen gestreckt, bei unverändertem bisherigen Maximalwert; der NFL-Anteil und das allgemeine Minimum bleiben unverändert. Gedraftete Rookies erhalten je nach Runde 3/3/3/4/4/5/5 Jahre Festvertrag (65 % Fantasy-/35 % NFL-Draftposition); bei Trade bleibt der Vertrag erhalten, beim Cut endet er unwiderruflich. Danach gilt jährliches Performance-Salary, mindestens die ursprünglich für das jeweilige Vertragsjahr vorgesehene Rookie-Staffel, bis zum ursprünglichen Vertragsende. Fantasy-undrafted Rookies (auch ausgelassene/nicht gewählte Spieler) erhalten keinen Festvertrag, sondern sofort Performance-Salary mit NFL-draftbasiertem Floor (100 % NFL-Draftsignal, im Test drei Rookie-Jahre). Nach Ablauf der maßgeblichen Rookie-Phase entfällt der zusätzliche Rookie-Floor vollständig; das allgemeine erfahrungsabhängige Minimum bleibt bestehen. Staffel 100/125/150/175/200 % ist der getestete Vorschlag, nicht erneut separat bestätigt. Kein Neustart durch Cut, Claim oder Trade. Keine Neuberechnung beauftragt: CP8.18 simulierte die alte 30-Pick-Kurve und Pflichtpicks; die Ergebnisse sind nicht als Validierung der gestreckten Kurve oder freiwilliger Picks zu lesen. Exakte Kurvenform und Übergangsfälle vor Umsetzung spezifizieren.

**Übergang:** Vor Start abzustimmen (2025/26/27-Jahrgänge, historische Cap-Anker, alte Draftkurve, keine rückwirkenden Strafen). Historische Drei-Jahres-/30-Pick-Beispiele aus CP8.4 bleiben unverändert.

- Die Rookie-Draft-Reihenfolge bleibt wie bestätigt (5. → 1.01, 6. → 1.02, 4. → 1.03, 3. → 1.04, 2. → 1.05, 1. → 1.06) [bestätigt, nicht Teil dieser Forschung].

### 3.4 Salary Cap und nachgelagerter Hard Cap (Präferenz 24.12.2026)

- Cap = Summe der Gehälter der teuersten (20 × Teamzahl) Spieler im relevanten Markt × 0,9 / Teamzahl. Gemeinsamer jährlicher eingefrorener Referenzmarkt, genaues Repricing, Draft-Gehälter und Stichtage vor Einführung festlegen. Das Preisniveau entspricht in der 2027er Referenz näherungsweise 13 Startern plus drei teuren Backups, nicht einer Garantie.
- **Start:** Modell und Zeitplan getrennt; Robert bevorzugt voll ab 2028, Empfehlung 2027 S0 mit 50 Plätzen und unverbindlicher Schattenabrechnung. CP8.6 ist eine statische 2027er Analyse, ohne neu integrierte Schulden. Keine rückwirkenden Strafen; Übergang siehe 3.3.
- **[Robert, 24.12.2026]** Ein dauerhaft einzuhaltender Hard Cap wäre die ideale Lösung, sofern Sleeper ihn nativ zuverlässig blockieren könnte. Da das für unsere individuellen Salary-Regeln nicht gegeben ist und keine laufenden manuellen Rollbacks erwünscht sind, ist die Überzugsbelastung der bevorzugte nachgelagerte Vollzug. Eigene Transaktionen dürfen eine Überschreitung verursachen, der neu verursachte Überzug wird aber als zusätzliche, bis zur nächsten Cap Deadline gebundene Schuld berechnet. Sie bleibt auch nach einem entlastenden Trade bestehen. Kein 110-%-Puffer, keine reine Saisonend-Überzugsschuld und keine rekursive Belastung durch die Überzugsschuld selbst. Cut-Dead-Cap und Überzugsschuld getrennt ausweisen; Überzug ist kein Cut.
- **Getestete CP8.12-Regel `pen-D` (Referenz, noch keine abschließend freigegebene Formel):** Nach jedem abgeschlossenen Claim/Drop-Bundle E = max(0, Salaries + Cut-Dead-Cap − Cap); H = bisher höchster E-Wert im aktuellen Zyklus; zusätzlich gebuchte Überzugsschuld P = max(0, E − H), danach H = max(H,E). Überzugsschuld ist nicht Teil dieser Bemessungsbasis. Beim Rückgang bleibt gebuchte Schuld bestehen, eine Rückkehr unter den bisherigen Höchststand löst in dieser Variante keine neue Schuld aus. Seit Roberts Präzisierung am 25.12.2026 bevorzugt: jeden erneuten marginalen Überzug belasten, auch unter einem früheren Peak; siehe Nachtrag. Höchststand bleibt historischer Vergleich. Ebenso offen: Bemessung bereits bestehender Schuld, Transaktions-/Draft-Bundles, Repricing, Start/Reset des Zyklus und Rückabwicklung fehlerhafter Ereignisse. CP8.12 rechnet Claims, nicht echte Inseason-Trade-Bundles.
- Beispiel bei unverändertem Cap: 90 % Payroll → 150 % ohne Cut-Dead-Cap, einmalig 50 % Überzugsschuld → Verkauf auf 100 % lässt Schuld von 50 % bestehen. Deadline-Konformität verlangt dann höchstens 50 % Payroll (falls keine weiteren Verpflichtungen). Es gibt keinen garantierten Rückkaufschutz; vorab vereinbarte Spielermieten als getrennte Ligaentscheidung behandeln. Budgetstress bei sehr hoher Schuld (alle Entlastungen ausgeschöpft) explizit prüfen, keine automatische Sanktion oder Schuldenerlass erfinden.
- **Alternative Cut-only (CP8.11, `trimd-D`):** freier Überzug bis Deadline, nur tatsächliche Cuts erzeugen Dead Cap. Überzug per Trade oder Cut abbauen; nach Wegtraden ohne Cuts kein verbleibender Überzugspreis. Historische Puffer-/Saisonend-Schuldenvarianten CP8.7–8.10 bleiben als Evidenz erhalten, nicht mehr aktueller Vorschlag.
- **CP8.12-Wochenschicht:** `pen-D` gegenüber `trimd-D`: 1,4 % statt 7,7 % mittlerer saisonaler Höchstüberzug der reinen Payroll des Fokusmanagers, kombinierter high-high/avg-low Effekt 10,8 statt 10,2 Punkte pro Spiel, im Mittel 1,8 % Cap Überzugsschuld. Diese A-45-Wochenwerte sind keine tatsächliche Folgejahres-Sanierung; λ-Näherung auf separaten jährlichen Starts, keine integrierten Trades oder Fortschreibung der Schulden. Die Richtung der gewünschten Abschreckung ist plausibel, kein Beweis für Gesamtpaket oder isolierten Aktivitätseffekt.
- **Deadline:** Salaries plus fälliges Cut-Dead-Cap plus gebuchte Überzugsschuld ≤100 %. Compliance vor Reset; erst nach bestandener Prüfung läuft die fällige Schuld aus und wird die überstandene Deadline gezählt. Drafts folgen nach der Deadline; genauer Kosten-/Buchungsbeginn, Reprice und Transaktionsschluss definieren. Keine Neuverschuldung zum vermeintlichen Tilgen fälliger Last. Bei Nichtbestehen zunächst jeweils sechsthöchsten Salary cutten bis Compliance inklusive bereits gebuchtem Cut-Dead-Cap; echte Zwangs-Cuts sind gebührenfrei (CP8.19, bestätigt von Robert). Im Extremfall auch Verlust der letzten fünf akzeptiert, anschließend Reset; Fallback-Reihenfolge siehe Nachtrag.
- **Vollzug (Robert, 24.12.2026):** Kein grundsätzlicher technischer Blocker. Automatische App-Berechnung und Anzeige der Transaktionen/Schulden sowie Deadline-Check sind nach Einschätzung des Nutzers machbar. Eine verifizierbare, idempotente und chronologisch geordnete Transaktionsbuchung mit Korrekturpfad und Test des tatsächlichen Sleeper-Setups ist Voraussetzung vor Aktivierung. Keine Cap-bedingte Rückabwicklung erlaubter Deals; Ausnahme tatsächliche Fehler/ungültige Moves. Dies ist eine technische Einschätzung, kein implementierter oder getesteter Mechanismus.

### 3.5 Dead Cap für jeden Cut, nach Haltedauer

- Jeder freiwillige Cut, in der Saison wie in der Offseason, kostet Dead Cap nach Haltedauer im Team: 50 % des zum Cut maßgeblichen Gehalts bei 0 überstandenen Cap Deadlines im aktuellen Team, 30 % bei 1, 15 % bei 2, 5 % bei 3+ (Staffel aus `salary/salary-dead-cap-concept.md`) [Robert, Empfehlung, CP8.9]. **Haltedauer = Zahl der Cap Deadlines, die der Spieler im Team überstanden hat [Robert, 23.12.2026]:** Wer in der Saison geholt und an der nächsten Deadline gecuttet wird, kostet 50 %; ein in der Offseason vor der Deadline geholter Spieler zählt nach dieser Deadline als ein Jahr (30 %). Das weicht vom Konzeptpapier ab, das nach League Seasons zählt (dort 30 % für den Cut an der nächsten Deadline). In der Simulation ändert die Zählweise fast nichts (Aktivitätsvorteil 12,4 statt 12,3, Netto −4,7 wie zuvor; CP8.9 Nachtrag), sie ist eine Regel- und Fairnessfrage. Trades erzeugen keinen Dead Cap und beenden die Haltedauer.
- Der Cut-Dead-Cap zählt bis einschließlich zur nächsten Cap Deadline und verfällt erst nach bestandener Prüfung. Ein Cut in der Saison zählt also noch bei der nächsten Prüfung mit; ohne das steigen die schnellen Revisionen von 0,8 auf 2,0 bis 2,5 (CP8.9) [Empfehlung].
- Wirkung in der Saison: Schnelle Revisionen (Spieler in derselben Saison geholt und wieder abgegeben) sinken beim aktiven Team von 4,3 (ganzjähriger Cap ohne Dead Cap) auf rund 0,9. Lange gehaltene Spieler bleiben billig abzugeben (Dead Cap im Mittel rund 2 % des Caps statt 6 bis 8 % bei pauschal 50 %).
- Wirkung in der Offseason: Trades im Kern fast verdoppelt (0,27 auf 0,51 pro Jahr, 4/5 Seeds), sonst neutral (CP8.1 Variante B). Damit er wirkt, schließt die Prüfung an der Deadline den Dead Cap der Cuts seit Veröffentlichung der neuen Gehälter ein (CP8.3).
- Historischer Kandidat: Mindestbetrag je Cut (0,5 % des Caps). Nicht Bestandteil des aktuellen Vorschlags; zunächst günstige Rookie-Rotation beobachten, keine neue Mindeststrafe ohne Entscheidung.

### 3.6 Was der Vorschlag ausdrücklich nicht enthält

- Keine Begrenzung von Transaktionen oder Waiver-Checks [Robert].
- Keine zusätzliche Sanktion oder automatischer Cut für verfehlte Deadline beschlossen (siehe 5); die transaktionsbedingte Überzugsschuld ist davon getrennt.
- Kein Überzug, der über die nächste Cap Deadline hinaus weitergeschoben wird; damit entfällt die Frage nach dauerhaftem Verschleppen.
- Keine Änderung an Draft-Reihenfolge oder Legacy-Anreizen.

## 4. Alternativen

1. **S0 mit 50 Plätzen (CP8.14):** heutiges Salary/Top-20, mehr Plätze. Ernsthafte Minimalreform: Startvorsprung in J1–5 13,8 statt 12,1, J6–10 −0,8 statt 3,5; Skill in J6–10 18,2 statt 12,0, Kaderbindung 71 statt 69 %. A-50 ohne Debt ist also nicht nachweislich überlegen. Robert akzeptiert bewusst einen kleineren positiven Skill-Effekt, wenn wirtschaftliche Handlungsrelevanz und langfristige Chancen verbessert werden. Der zusätzliche Zweck der Reform sind volle Opportunitätskosten und feste Rookie-Verträge, nicht Maximierung des Skill-Indikators.
2. **A-50 mit Cut-Dead-Cap ohne Überzugsschuld (CP8.11):** gleiche Regeln außer Überzugsbelastung; leichter, aber temporäre Star-Akquisition mit anschließender Abgabe per Trade kann ohne Überzugskosten gelingen. Integrierter Vergleich offen.

40 Plätze, andere Cap-Faktoren, 110-%-Puffer und C-Mehrjahresgarantien bleiben historische Sensitivitäten und keine bevorzugten Alternativen. Aufschlag beim Cut ist Roberts bestätigte Präferenz, kein Rabatt für den Käufer (ältere Variante B/Retained Salary ist nicht gleich der Reform).

## 5. Offene Ligaentscheidungen

1. Vollständiges bevorzugtes Paket mit 50 Slots und maximaler 100-%-Deadline vs Minimalreform oder Cut-only. Die Höhe und Dauer des positiven Managementertrags soll nicht maximiert werden; keine Abschaffung von Skill, keine Ergebnisgleichheit. Geschützter Nordstern unverändert; gemeinsame Ratifizierung getrennt offen.
2. Erneuter marginaler Überzug statt Höchststand ist Roberts Präferenz; Basis, Drafts, Zeitpunkt der Neubepreisung, Ereignisse und Rundung noch spezifizieren. CP8.12 ist historische Vergleichsreferenz.
3. Start und Übergang: CP8.6, Empfehlung c) S0-50 ab 2027, vollständige Reform frühestens 2028 nach Liga-/Vollzugsfreigabe. Gehaltsliste, historische Cap-Anker laufender Rookies und keine rückwirkende Strafe vor Rookie Draft 2027 klären.
4. Deadline-Verfahren bei Nichtkonformität: keine Sanktion oder Zwangscuts erfinden. Tatsächlicher Sleeper-/App-Test inkl. IR/Taxi-Konfiguration, Eventhistorie, Korrekturen und Kostenanzeige.
5. Genaue Performance-/Criticality-/Minimum-/Rookie-Parameter, Definition des maßgeblichen Markts, Salary-Freeze, Cut-Basis, Re-Acquisition, Karriereende und Leih-/Rücktauschfrage.
6. Ein begrenzter integrierter Validierungsblock (S0-50 / A-50 ohne Schuld / A-50 Cut-only / A-50 mit Überzugsschuld, gleiche Slots, Preise je Variante, exogene Karriere und Kalender). Details und Akzeptanzkriterien in Issue #1344; keine neue grundlegende Suchphase. Keine Aussage über die vollständige Reform als bereits simuliert.

## 6. Unsicherheiten

- Alle Simulationsmanager folgen derselben Logik. Echte Manager handeln anders; einzelne gepaarte Unterschiede sind unter den Modellannahmen stabil, nicht sämtliche Richtungsaussagen über die tatsächliche Liga.
- Fünf Seeds je Variante. Vorab definierte Wesentlichkeitsschwelle 2 Starterindexpunkte; Robustheit verlangt 4/5 Seeds mit gleichem Vorzeichen in beiden Zeitfenstern. Kein statistischer Beweis aus fünf Seeds.
- Waiver-Claims sind im Modell nicht knapp; Aktivitätsvorteil ist möglicherweise überschätzt. CP8.12 vermischt Qualitäts- und Intensitätseffekt; unabhängige 2×2-Profile und echte Folgekader-Auswertung ausstehend.
- Der reale Übergang 2027 ist statisch gerechnet (CP8.4; mechanische Cuts ohne vollständige Schulden). Die Wochenläufe schreiben Kader und Schuld nicht in die folgenden Jahreswelten fort; λ ist eine Näherung. Der Langzeit-Kernel A-50 führt kein Cut-Dead-Cap, keine Überzugsschuld und blockiert einzelne FA-Akquisitionen bei Überschreitung; sein Draft-/Deadline-Ablauf stimmt nicht vollständig mit dem bevorzugten Vorschlag überein. A-50 ist nicht das ganze Paket.
- Spielerstatus in der Offseason (z. B. "Inactive") wurde für den Übergang ignoriert, alle gehaltenen Spieler zählen.
- Trade-Verhalten unter voller Anrechnung ist Modellverhalten; echte Daten gibt es nur für 12 Trades.
- Die Kicker-Bewertung ist statisch geprüft (Kicker 1,3 bis 1,9 % des Markts), nicht dynamisch.

## 7. Evidenz für das spätere Liga-Papier

| Aussage | Beleg |
|---|---|
| Kadergröße ist der stärkste Hebel | `2026-12-23-cp8-1-mechanik-isolation.md`, Tabelle Abschnitt 2 |
| Management zahlt sich in allen Systemen aus | `2026-12-23-cp8-2-management-faktorial.md` |
| Cap nur an der Deadline ist wirkungslos | `2026-12-23-cp8-7-cap-ganzjaehrig-und-rookie-bindung.md` |
| Dead Cap in der Saison schafft Bindung, Überzug braucht eine Obergrenze | `2026-12-23-cp8-8-dead-cap-und-ueberzug.md` |
| Dead Cap nach Haltedauer, Puffer 150 % gegen 110 %, Dead Cap in der Offseason fördert Trades leicht | `2026-12-23-cp8-9-dead-cap-haltedauer-und-150.md` |
| Dead Cap im Offseason-Modell nur mit Prüfung vor dem Reset wirksam | `2026-12-23-cp8-3-markt-finanzachsen.md`, Abschnitt 2 |
| Volle Anrechnung bewegt Gehalt 1:1 mit dem Spieler | `2026-12-23-cp8-3-markt-finanzachsen.md`, Abschnitt 1 (echte Trades) |
| Übergangslast je Team, Gewinner und Verlierer | `2026-12-23-cp8-4-uebergang-2027.md` |
| Lockerer Übergang hält starke Kader vorn | `2026-12-23-cp8-5-phasein-aggregate.json` |
| Reproduktion des früheren Stands | `2026-12-23-cp8-0-reproduktion-und-cp7f.md` |

Alle Läufe sind mit `cp8_mechanics.mjs`, `cp8_management.mjs` und `cp8_transition.py` aus diesem Ordner reproduzierbar; Rohdaten liegen als `.tar.gz` daneben.

## 8. Fünf Finanzachsen (Pflichtangabe, AGENTS.md)

Für die bevorzugte Reform (konzeptionell, noch kein integrierter Benchmark):

- **Seller Relief:** Trade verschiebt volles Gehalt, keine Erlöschung bereits entstandener Schuld. Cut reduziert um 50–95 % des Salary (bei 50–5 % Cut-Dead-Cap); zusätzlich kann eine Überzugsbuchung entstehen, sofern ihre noch offene Berechnungsbasis das vorsieht.
- **Buyer Burden:** vollständiges Gehalt des Spielers und ggf. neu verursachte Überzugsschuld; kein Käuferdiscount. Nettoeffekt je vollständig abgewickeltem Bundle.
- **Roster Capacity:** 50 optional belegbare Plätze, alle gehaltenen Spieler zählen; IR-/Taxi-Zählweise und native Plattformkonfiguration noch nicht bestätigt.
- **League-wide Debt:** Summe Cut-Dead-Cap und separat gebuchte Überzugsschuld pro Team/Abrechnungszyklus; Trade kann Salary verlagern und beim Käufer zusätzliche Last auslösen, löscht aber keine bestehende Schuld. Reale Gesamtsumme/Vintage-Konzentration des bevorzugten Pakets nicht beobachtet/modelliert.
- **Future Repayment:** Beide Konten zählen beim verbindlichen Deadline-Check zusammen mit neuen Salaries; Reset nach erfolgreicher Compliance. Hard-Failure prüfen, falls fällige Schuld allein oder zusammen mit unverzichtbarer Aufstellung nicht tragbar ist. Keine neue Refinanzierung, kein stiller Erlass oder erfundene Sanktion. Tatsächliche Folgekader, Zahlungsfähigkeit und Commissioner-Aufwand noch nicht integriert getestet.

CP8.11 ist das statische What-if mit echten 2026er Cuts (heutige Preise), CP8.12 die separate Wochen-/λ-Näherung, CP8.14 der Langzeittest ohne Debt. Historische Forschungsartefakte unverändert, sämtliche Resultate entsprechend ihrem tatsächlichen Modellscope verwenden.


### CP8.16 – Nachkalibrierung Entwicklungszeit und Cap (24.12.2026)

Robert bestätigt **50 als Obergrenze, nicht als Sollbelegung**; bezahlbare dreijährige Entwicklung insbesondere von Picks aus Runde 3–5 soll möglich sein, nicht garantiert/erzwungen. Keine zusätzliche Taxi-Schutzregel, keine Änderung des Nordsterns. [Forschungsbericht](2026-12-24-cp8-16-rookie-entwicklung-und-cap-kalibrierung.md) dokumentiert 55/55 legale Zehnjahrespfade mit 0,9/0,95/1,0 (100-%-High-Water, Cut-Sätze unverändert) und S0-50, base/patient/mixed. Fixierung der neuen synthetischen Rookie-Staffel beim Eintritt; alter Archivbestand Proxy. Ende drittes Vertragsjahr (nicht CP8.15 „nach drei Jahren“ = Ende Jahr 4): 0,9 base/patient/mixed 57,5/92,6/91,4 % Runde 3–5; S0 base/patient 80,6/91,1 %. Bei 0,95 mixed 91,4 %, bei 1,0 mixed 92,2 %. Ø mixed-Kader 37,6/39,6/41,4, Deadline-Schuld 12,75/10,96/10,09 %; Cap-Cuts pro Liga/Jahr 45,94/42,36/39,94. 0,9 mixed 44,6 % nach Jahr 4 vs S0 patient 83,3 %, kontinuierliche aktive/erste Abgänge getrennt. 0,9 als bevorzugte Diskussionsreferenz, 0,95 kalibrierte Rückfalloption für hohe reale Übergangslast; keine Paket-/Parameteränderung ohne Entscheidung. S0-50 bleibt ernsthafte Alternative; Optionsgewicht ist synthetische Präferenz, keine neue Regel oder validierte reale Managerqualität. Keine vollständige Inseason-Tradesimulation, kein neuer Skill-/Aktivitätstest, kein Beweis optimaler Härte oder der Unmöglichkeit eines Schuld-Hard-Fail. Reale Shadow-Cap-/Übergangsprüfung, Ledger/Hard-Failure-/IR/Sleeper-Details und Ligavotum vor Einführung. Kein weiterer breiter Research-Zyklus für die Vorstellung erforderlich.


### CP8.17 – Historische, durch CP8.18 abgelöste Vertragsvariante

Robert präzisiert: drei Jahre Festpreis sind nicht nur Vorteil guter Drafts, sondern Übergang zur vollständigen Drei-Saisons-Performance-Historie, auch für Fantasy-undrafted Rookies (nicht jede Saison ist eine tatsächlich gespielte Saison). [Gezielter Vergleich](2026-12-24-cp8-17-rookie-vertragslaufzeiten.md) (25/25 legale 10y-Pfade, fünf Seeds, 0,9 und CP8.16 mixed): 3/3/3/4/5 mit dreijährigem Festvertrag auch für Fantasy-undrafted ist die neue **Forschungsempfehlung zur Abstimmung**, noch kein geändertes Regelpaket. R4 J4 67,1 statt 44,3 %, R5 J5 51,1 statt 17,2 % durchgehend beim Draft-Team; moderate 3/3/3/4/4 R5 J5 29,4 %. 100/125/150/175/200 % soweit Vertrag läuft, kein Restart bei Cut/Trade oder späterem FA-Add. Frühere Performance-Preise bei ungedrafteten ab NFL-Jahr 2 (Kontrollvariante) dämpfen günstige Breakouts, reduzieren aber den Gesamt-Cut-/Schulden-Druck nicht. In der bevorzugten Variante sind starke ungedraftete Modellspieler im J3 median 1,66 statt 11,33 Mio. Performance-Shadow, R5 im J5 4,07 statt 12,03 Mio.; bewusst spürbarer, zeitlich endlicher Vorteil, potenzielle Konzentration nicht separat geprüft. Roster 38,63 vs 37,63, Cap-Cuts/Liga/Jahr 44,04 vs 45,94, Deadline-Schuld 12,47 vs 12,75 %. Kein Beweis tatsächlicher Draft-/FA-Marktdynamik oder realer Karriereverläufe; begrenzte synthetische Supply, unveränderte Profile. 0,9, volle Anrechnung, 50, Cut-/Penalty unverändert. **Historischer Stand:** durch die nachfolgende CP8.18-Entscheidung überholt, die Ergebnisse bleiben als historische Vergleichsbasis erhalten. Nordstern und Live-Regeln unverändert.


<details>
<summary>Historischer CP8.5-Regelstand vor CP8.18 (nicht mehr bevorzugt)</summary>

- Jahr 1 aus 65 % Fantasy-Rookie-Draft und 35 % NFL-Draft auf Basis des Vorjahres-Caps [bestätigt].
- Jahr 2 = 125 %, Jahr 3 = 150 % des Jahr-1-Gehalts, ab Jahr 4 Veteranen-Salary [bestätigt].
- **Übergang:** Bei Start 2027: T1-Schattenverträge für die noch laufenden Jahrgänge 2025/2026. Bei bevorzugtem Start 2028: 2025 ist bereits Jahr 4, nur 2026 (Jahr 3) und 2027 (Jahr 2) haben Restlaufzeit. Maßgeblichen historischen Cap-Anker und Preisbasis der Übergangskohorten festlegen; CP8.4 ist eine vereinfachte 2027er Modellrechnung, keine exakte rückwirkende Vertragsrekonstruktion [Empfehlung]. Das verhindert, dass ein später Breakout sofort voll bezahlt wird (Beispiele 2027: Fannin 4,4 statt 16,0 Mio., Shough 5,6 statt 14,4 Mio.); frühe Picks werden dagegen teurer (Love 17,2 statt 3,2 Mio.; Korrektur 23.12.2026).
- Ein Rookie-Vertrag gilt drei Jahre fest, egal wo der Spieler ist: Er geht per Trade mit und bleibt auch nach einem Cut bestehen; wer den Spieler danach verpflichtet, übernimmt den Rookie-Vertrag [Robert, 23.12.2026; ersetzt die CP8.7-Fassung, nach der der Vertrag beim Cut endete]. Das Startgehalt richtet sich wie im Konzeptpapier nach Fantasy-Draftposition (65 %) und NFL-Draftposition (35 %) mit Minimum; auch ein in der Liga nicht gedrafteter Rookie bekommt so einen Rookie-Vertrag (beidseitig undrafted: 0,25 % des Vorjahres-Caps), siehe `salary/salary-dead-cap-concept.md` [Robert, 23.12.2026: Regel steht]. Der Dead Cap eines gecutteten Rookies richtet sich nach dem Rookie-Gehalt. Die Offseason-Simulation (System A) rechnet bereits so: Der Rookie-Vertrag geht mit dem Spieler mit, auch nach einem Cut; die Variante mit Vertragsende ist im Modell nicht unterscheidbar, weil es junge Spieler immer mit der Rookie-Staffel bepreist; der Vergleich ist also nicht getestet (CP8.13). Die berichtete Bleibequote ausgewählter mindestens zwei Jahre alter Draftkohorten liegt bei ca. 64 % beim Draft-Team (S0 53 %); keine einheitliche 24-Monats-Kohortenüberlebensquote. Runde 1 kann bei 50 Plätzen häufiger betroffen sein, Runden 4–5 bleiben länger (CP8.13). Festpreis-Mindestanpassung und exakte Kohortenmetriken offen. Für die Saison schätzt die Wochenschicht aus CP8.7: Die rund 8,5 Rookie-Claims des sehr aktiven Teams pro Saison kosten im Folgejahr mit Rookie-Vertrag 3,1 % statt 3,4 % des Caps. Waiver-Rotation von Rookies wird damit etwas günstiger, im Mittel um rund 0,3 % des Caps; einzelne Breakouts eines gecutteten Draft-Rookies können mehr ausmachen [Schätzung, nicht direkt simuliert].

</details>


### CP8.18 – Bestätigung der Draft-/Floor-Details (25.12.2026)

**Roberts bestätigte Präferenz (25.12.2026, noch kein Ligabeschluss):** maximal sieben Rookie-Draftrunden (42 nominale Picks bei sechs Teams), jeder Pick darf freiwillig ausgelassen werden; kein Pickzwang, die ursprüngliche Pickposition und Draftreihenfolge bleiben maßgeblich. Die Fantasy-Draft-Gehaltskurve wird von 30 auf 42 Positionen gestreckt, bei unverändertem bisherigen Maximalwert; der NFL-Anteil und das allgemeine Minimum bleiben unverändert. Gedraftete Rookies erhalten je nach Runde 3/3/3/4/4/5/5 Jahre Festvertrag (65 % Fantasy-/35 % NFL-Draftposition); bei Trade bleibt der Vertrag erhalten, beim Cut endet er unwiderruflich. Danach gilt jährliches Performance-Salary, mindestens die ursprünglich für das jeweilige Vertragsjahr vorgesehene Rookie-Staffel, bis zum ursprünglichen Vertragsende. Fantasy-undrafted Rookies (auch ausgelassene/nicht gewählte Spieler) erhalten keinen Festvertrag, sondern sofort Performance-Salary mit NFL-draftbasiertem Floor (100 % NFL-Draftsignal, im Test drei Rookie-Jahre). Nach Ablauf der maßgeblichen Rookie-Phase entfällt der zusätzliche Rookie-Floor vollständig; das allgemeine erfahrungsabhängige Minimum bleibt bestehen. Staffel 100/125/150/175/200 % ist der getestete Vorschlag, nicht erneut separat bestätigt. Kein Neustart durch Cut, Claim oder Trade. Keine Neuberechnung beauftragt: CP8.18 simulierte die alte 30-Pick-Kurve und Pflichtpicks; die Ergebnisse sind nicht als Validierung der gestreckten Kurve oder freiwilliger Picks zu lesen. Exakte Kurvenform und Übergangsfälle vor Umsetzung spezifizieren.


### Präzisierung Robert (25.12.2026) – Kader, wiederholte Überziehung, Vollzug und einfache Nutzung

**Roberts bestätigte Reformpräferenz, kein Ligabeschluss.**
- 50 reguläre Kaderplätze als Obergrenze, **zusätzlich fünf IR-Plätze**, keine Taxi-Plätze. IR-Berechtigung wie bisher; alle tatsächlich gehaltenen Spieler inklusive IR zählen vollständig zum Salary. Native Sleeper-Konfiguration vor Inkraftsetzung prüfen. Historische 50er-Benchmarks ohne gesonderte IR-Kapazität nicht als Simulation von 50+5 ausgeben.
- Jede eigene abgeschlossene Transaktion, die den Cap-Überzug neu erhöht, erzeugt **100 % des zusätzlich verursachten Überzugs als neue Überzugsschuld**, auch unter einem früheren Höchststand. Keine Wiederbelastung eines unverändert bestehenden Überzugs, keine Negativbuchung bei Rückgang. Formulierung der bevorzugten Interpretation: E(vor/nach) = max(0, voll anrechenbares Salary + anrechenbarer Cut-Dead-Cap − Cap); neue Schuld = max(0, E(nach) − E(vor)). Die Überzugsschuld selbst erzeugt keine rekursive Überzugsschuld. Bundles netto als abgeschlossene Transaktion prüfen; genaue Basis, Jahreswechsel/Repricing, Draftbuchung und technische Ereignisse vor Umsetzung klären. Beispiel: Cap 100, Belastung 90→120→105→115: Überzugsschuld +20, +0, +10 = 30 statt 20 bei Höchststand. Die bisherige CP8.12/CP8.18-Höchststandsmethode bleibt historische Vergleichsvariante; neue Formel wurde hier nicht simuliert.
- An der **Cap Deadline** (Robert bezeichnete sie im Gespräch als Trade Deadline; gemeint ist der bestehende verbindliche Salary-Abrechnungstermin) muss inkl. Cut-Dead-Cap und gebuchter Überzugsschuld ≤100 % erreicht sein. Korrigiert durch den nachfolgenden Deadline-Outlook-Nachtrag: zunächst jeweils sechsthöchsten Salary cutten (fünf teuerste zunächst geschützt). Bereits gebuchte Cut-Dead-Cap-Schuld mitrechnen; mechanisch notwendige Zwangs-Cuts nach der späteren CP8.19-Entscheidung selbst gebührenfrei. Erst nach bestandener Deadline Schuldreset. Der frühere offene Hard-Failure-Sonderfall wird im nachfolgenden Deadline-Outlook-Nachtrag präzisiert: vollständiger Kaderverlust akzeptiert, regulärer Reset danach. Robert hält das Übergangsvertragsprinzip grundsätzlich für geklärt; historische Jahrgänge und konkrete Stichtage für Beispielpreise transparent spezifizieren.
- **Managerperspektive:** Kein laufender manueller Rechenaufwand, keine Pflicht, sofort bei Überzug zu reagieren. App zeigt Salary je Spieler, Roster-Payroll, Cap-Raum, Cut-Dead-Cap, Überzugsschuld und voraussichtlichen Deadline-Bedarf. Beim Rookie-Draft die Fantasy-Gehaltskomponente für jede der 42 nominalen Pickpositionen sowie die NFL-Komponente je Rookie anzeigen; damit lässt sich vor der Auswahl das Startgehalt und die gesamte Staffel direkt berechnen und anzeigen (kein Raten oder Rechentabelle). Bei Transaktionen soll die App die marginale Cap-/Schuldwirkung anzeigen; Sleeper bleibt Transaktionsquelle. Gewollte Verhaltensänderung: Salary bei Entscheidungen das ganze Jahr beachten, statt nach einmaliger Compliance nur sportlich zu optimieren und am Saisonende zu sanieren. Keine künstliche Verpflichtung zur täglichen/wöchentlichen Waiver-Optimierung, keine manuelle Buchhaltung.
- PDF stellt diese einfache praktische Bedienlogik vor die mathematischen Details. Neue reale Beispielrechnungen müssen wiederholten Überzug, Abbau/erneuten Aufbau und Deadline-Zwangscut inklusive möglicher Hard-Failure-Lage sowie 50+5 IR ausweisen. Keine neue breite Modellsuche; gezielter neuer Buchungs-/Belastungs-Gegencheck erforderlich. Keine Berechnung, produktive Regeländerung oder Ratifizierung in diesem Dokumentationsschritt.


### Deadline-Ausblick und Extremfall (Robert, 25.12.2026)

**Roberts bestätigte Reformpräferenz, noch kein Ligabeschluss.** Die App soll jederzeit den hypothetischen Vollzug einer Cap Deadline mit dem aktuellen Datenstand anzeigen: "Wenn heute die Cap Deadline wäre, welche Spieler müssten abgegeben werden?" Den bestehenden `auto-cut-v1`-Ansatz (Main: `tools/derived_data_lib/models/auto_cut/v1.py`, aktuelle sechsthöchste Salary-Position entfernen, bis Cap eingehalten oder weniger als sechs Spieler verbleiben; reine Projektion, kein persistierter Cut) übernehmen und um volle Salary-Anrechnung inklusive IR, Cut-Dead-Cap nach Tenure, bereits gebuchte Überzugsschuld, Nettocap-Entlastung, verbleibende Restschuld und neue jährliche Reset-Logik erweitern.

- **Reihenfolge:** Zunächst den jeweils sechstteuersten verbleibenden Spieler cutten, damit die fünf teuersten zunächst geschützt werden (nicht mit dem teuersten beginnen). Wenn nach allen anderen Spielern weiterhin keine Compliance möglich ist, ist nach Roberts Extremfallbeschreibung auch der Verlust des gesamten Kaders legitim. Operationalisierte Interpretation für Review: dann verbleibende fünf ebenfalls nach Salary absteigend cutten, bis die Compliance erreicht ist oder kein Spieler mehr verbleibt; diese konkrete Fallback-Reihenfolge ist noch mit Robert/Marcel abzugleichen, da das bisherige AutoCut-Modell bei fünf stoppt.
- **Reset:** Fällige Cut-Dead-Cap-/Überzugsschulden im hypothetischen/realen Deadline-Vollzug vollständig berücksichtigen und erst nach Abwicklung zurücksetzen. Selbst wenn alle Spieler entfernt wurden und die fällige Schuld rechnerisch noch oberhalb des Caps liegt, endet der Zyklus anschließend mit dem regulären Reset; keine endlose oder zusätzliche Mehrjahresschuld. Das ist der extreme akzeptierte Kaderverlust, kein Erlass vor Durchsetzung und kein automatisch zurückkehrender Spieler. Exakte Reset-/Buchungsreihenfolge und Zeitpunkt des Repricing vor Implementation prüfen.
- **Kontinuierlicher Outlook:** App zeigt für jedes Team den aktuellen/richtungsweisenden Deadline-Wert, hypothetische Cut-Liste (Reihenfolge, Gehalt, Cut-Dead-Cap, Nettoentlastung), verbleibenden Kader, Restüberhang und erreichbare maximale Entlastung durch legale Cuts. Sichtbar hervorheben, wenn die ersten fünf gefährdet sind oder selbst die Abgabe des ganzen Kaders rechnerisch nicht zur Compliance reicht. Keine behauptete statistische Ausfallwahrscheinlichkeit, sondern Stress-/Machbarkeitsindikator mit Datenstichtag und Annahmen; Neubereisung/Trade-Szenarien getrennt anzeigen.
- **Frühwarnung statt zusätzlicher Regelfesseln:** Alle Manager sehen die Konsequenzen und können selbst vorab traden, weniger verpflichten oder cutten. Commissioner Robert und Marcel sollen den Outlook im Ligaüberblick nutzen und bei drohendem Extremfall frühzeitig das Gespräch suchen. Keine automatische Sperre oder sofortige Sanktion in der Saison, keine Garantie der Sanierung durch andere Manager.
- **PDF:** Diese einfache Nutzung und Warnlogik ist Hauptbestandteil, nicht nur technische Anlage. Beispiel für normalen Kaderumbau, fünf zunächst geschützte Spieler und Extremfall (Schuld allein > Cap) mit Zahlen, Reset/Repricing und klarer Trennung von heutiger hypothetischer Prognose und tatsächlicher zukünftiger Deadline. Keine neue Modellrechnung oder produktive Implementierung durch diesen Dokumentationsschritt.


### CP8.19 – Entscheidung Robert: keine Zusatzgebühr bei Zwangs-Cuts; ganzjähriger Cap als Fairnessmechanismus (25.12.2026)

Robert akzeptiert bewusst die in CP8.19 untersuchte gebührenfreie Variante einschließlich des dokumentierten Warteanreizes. **Nur mechanisch notwendige Commissioner-Auto-Cuts an der verbindlichen Cap Deadline lösen weder zusätzliches Cut-Dead-Cap noch separate Überzugsschuld aus.** Alle vorher gebuchten Schulden bleiben bis zur Abrechnung voll anrechenbar; keine frei wählbare gebührenfreie Abgabe, kein Erlass vor Abwicklung, kein automatisches Rückgaberecht. Freiwillige Cuts behalten 50/30/15/5 %, Trades ohne Cut-Gebühr, Rookie-Festvertrag endet auch beim Zwangs-Cut, zeitlich begrenzter ursprünglicher Floor bleibt. Die erzwungene Abgabe selbst ist die Sanktion; Reihenfolge (zunächst jeweiliger sechsthöchster Spieler), Fallback und Reset wie im Deadline-Outlook beschrieben. Das alte Autocut-Modell und frühere Forschungsmethoden bleiben historische Evidenz.

**Zentrale Erklärung für Marcel und Liga: DennisLACards und der gemeinsame Markt.** CP8.19 bei aktuellen Gehältern (25.12., W15 vollständig): Dennis 334,6 Mio. Full-Salary gegenüber 428,89 Mio. Cap, rund 94,3 Mio. Spielraum; Mighty Giants 496,9 Mio. (rund 68 Mio. über Cap). Beim älteren A-T1-Preistest (nicht finales Reformgehalt) Dennis 401,1/449,93 Mio., keine Auto-Cuts; fünf andere Teams müssen ohne vorhandene Schuld bei mechanischen gebührenfreien Cuts insgesamt 34 Spieler abgeben. Ein nur jährlich wirksamer Cap erlaubt zunächst bessere Saisonchancen durch Überziehung; nach Ausgleich gelangen freigesetzte Spieler auf den gemeinsamen Markt. Auch zuvor überziehende Teams können nach dem Reset wieder bis zur gleichen Cap-Grenze wirtschaften. Die Budgetdisziplin vor der Deadline wird dadurch weniger belohnt als unter einem ganzjährig wirtschaftlich relevanten Cap. Nicht behaupten, dass Dennis gar keinen Vorteil hat: Handlungsspielraum, potenzielle Käuferposition bei Trades, vorhandene Spielerqualität, Waiver-/Draft-Zugang können sich unterscheiden; kein garantierter sportlicher Vorteil, kein Vorrang beim Zugriff. Es werden gleiche finanzielle Obergrenzen geschaffen, keine gleichwertigen Kader.

**Anschauliches normiertes Beispiel (nicht realer Roster):** Cap 100, diszipliniertes Team 90, Überzieher 120. Ohne gebuchte Überzugsschuld muss der Überzieher vor Reset mindestens 20 Salary abgeben, mit zuvor verursachter 20er Überzugsschuld mindestens 40 (vereinfachter kontinuierlicher Salary, keine freiwilligen Cut-Schulden; tatsächliche Spieler unteilbar). Nach Reset hat er wieder Budget, aber mindestens 20 mehr Salary an bestehenden Spielern verloren; freigewordene Spieler stehen am gemeinsamen Markt offen, keine automatische Rückkehr. Ruhiges Wirtschaften schützt Assets und schafft Verhandlungsspielraum über die ganze Saison; Überziehen bleibt als bewusste sportliche Wette möglich, der Preis verschwindet aber nicht durch spätere Trades. Auch Fee-Free-Auto-Cuts heben vorher gebuchte Überzugsschuld nicht auf. Kein Übertragsvorteil im Folgejahr und kein künstliches Rebuild-/Marktprivileg. Diese Gegenüberstellung ist ein Pflichtbeispiel im PDF; mit finaler Preislogik und realen Rosters erneut konkretisieren. Keine neue Modellrechnung oder Produktivänderung durch diesen Nachtrag; Robert-Präferenz, kein Ligabeschluss.
