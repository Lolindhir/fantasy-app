# CP8.5 Gesamtbewertung und Regelvorschlag Salary 2027 (Forschungsergebnis, keine Ligaregel)

Issue #1344, Research-Branch `research/1344-cp6i-starter-ceiling-20261119`, Stand 23.12.2026.

> **Status:** Vorschlag aus der Forschung. Nichts davon ist beschlossen oder technisch aktiv. Der Nordstern (`fantasy-management/league-context/league-philosophy.md`) ist unverändert und noch nicht vollständig ratifiziert. Die bestätigte Rookie-Draft-Reihenfolge und die Legacy-Anreize bleiben unberührt.

Kennzeichnung in diesem Papier:

- **[aktiv]** heute geltende Ligaregel
- **[bestätigt]** bereits bestätigte Konzeptentscheidung (Detailpapiere unter `salary/`)
- **[Robert]** Präferenz aus dem Auftrag vom 23.12.2026
- **[Empfehlung]** Ergebnis dieser Forschung
- **[offen]** Ligaentscheidung, die noch fällt

## 1. Ergebnis in einem Satz

Empfohlen wird **System A**: jährliches Leistungs-Salary für Veteranen, dreijährige Rookie-Verträge, **volle Anrechnung aller gehaltenen Spieler**, **50 Kaderplätze**, Cap aus dem Markt mit Faktor 0,9, **Dead Cap nach Haltedauer für jeden Cut (50/30/15/5 %), der bis zur nächsten Cap Deadline zählt, der Cap gilt immer bei 100 %, in der Saison ohne Grenze; an der Cap Deadline muss jedes Team mit neuen Gehältern plus echtem Dead Cap unter 100 % liegen, per Trade oder Cut; ein Überzug am Saisonende ist kein Dead Cap, nur die gecutteten Anteile sind es; das neue Team zahlt das volle Gehalt** (Roberts Entscheidungen vom 23.12.2026, CP8.8 bis CP8.12). Alternative: Cap in der Saison mit Strafe, jeder neue Überzug nach einer Transaktion wird zusätzlich Dead Cap (CP8.12); der Puffer 110 % entfällt [Robert, 23.12.2026]. Die einzige ernsthafte Alternative ist das einfachere **S0 mit 45 Plätzen** (heutiges Salary, nur mehr Plätze).

## 2. Vergleich der Systeme

Simulation: eingefrorener CP7e-Kernel mit CP8-Erweiterungen, 6 Teams, 10 Jahre, 5 Seeds je Variante (CP8.1, `2026-12-23-cp8-1-mechanics-aggregate.json`), Management-Faktorial 20 Läufe (CP8.2). Kennzahlen in Punkten pro Spiel bzw. Anteilen. "Startvorsprung" misst, wie lange ein heute überlegener Kader vorn bleibt (kleiner = angreifbarer). "Skill-Effekt" misst den Vorteil eines besser gemanagten Teams (größer = Management zahlt sich mehr aus).

| System | Startvorsprung J1-5 | J6-10 | Skill-Effekt J1-5 | J6-10 | Cap-Cuts/Team/Jahr | Kaderbindung 3+ Jahre | FA-Moves/Team/Jahr |
|---|---|---|---|---|---|---|---|
| S0 heute (30 Plätze, Top-20 zählen) | 28,5 | 5,7 | 13,5 | 14,2 | 0 | 53 % | 1,5 |
| S0 mit 45 Plätzen | 13,3 | 1,4 | 4,7 | 13,6 | 0 | 68 % | 2,7 |
| A, 40 Plätze | 8,3 | −0,6 | 6,6 | 10,4 | 0,7 | 63 % | 0,5 |
| A, 45 Plätze (bisher) | **12,0** | **1,3** | **6,2** | **10,9** | **3,7** | **67 %** | **1,5** |
| B (A + ein Zyklus Retained Salary) | 11,1 | 0,4 | 4,1 | 11,2 | 4,3 | 67 % | 1,8 |
| **A, 50 Plätze (Empfehlung, CP8.14)** | **12,1** | **3,5** | **6,4** | **12,0** | **9,8** | **69 %** | **3,1** |
| S0 mit 50 Plätzen (CP8.14) | 13,8 | −0,8 | 7,8 | 18,2 | 0 | 71 % | 3,9 |
| C (mehrjährig mit Garantien) | 8,8 | 1,8 | 5,9 | 10,0 | 33,8 | 52 % | 6,0 |

A mit 40 gegen A mit 45 Plätzen: Startvorsprung −3,7 (5/5 Seeds), Cap-Cuts −3,0 (5/5), FA-Moves −1,0 (5/5), Kaderbindung −4 Prozentpunkte (5/5), Skill-Effekt ohne klare Richtung.

### Was die Mechaniken einzeln bewirken (CP8.1)

- **Kadergröße** ist der stärkste Hebel. Mehr Plätze machen starke Startkader angreifbarer und Kader stabiler. Über 45 hinaus bringt es nichts außer mehr Cap-Cuts.
- **Volle Anrechnung** macht das Cap erst bindend. Mit Top-20-Anrechnung spielt das Cap praktisch keine Rolle (S0-45: 0 Cap-Cuts).
- **Positionskritikalität** senkt den Startvorsprung (ohne sie 15,2 statt 12,0).
- **Gleitendes Minimum** nach NFL-Erfahrung hilft leicht gegenüber einem flachen Minimum.
- **Dead Cap nach Haltedauer in der Offseason** (B) ändert Startvorsprung und Kaderbindung nicht, fördert aber Trades leicht (CP8.9). In der Saison schafft ein Dead Cap Bindung an neue Entscheidungen (CP8.8/CP8.9).
- **Mehrjährige Verträge mit Garantien** (C) zerstören die Kaderstabilität.
- **Cap-Faktor:** 0,8 senkt den Management-Effekt, 1,0 oder höher macht das Cap fast wirkungslos.

### Management und Aktivität (CP8.2)

- Gutes Management (Draft, Trades, Kaderplanung) bringt in allen Systemen einen klaren Vorteil. Langfristig ist er unter S0-45 am größten (13,6), unter A etwas kleiner (10,9).
- Mehr Waiver-Aktivität (12 statt 3 Checks pro Saison) bringt +10 bis +13,5 Punkte pro Spiel, gute In-Season-Entscheidungen +7 bis +9. Das System ändert das kaum. Größere Kader senken den Aktivitätsvorteil etwas. Die Waiver-Effekte sind eine Obergrenze, weil das Modell Claims nicht knapp macht.
- Zwei Wochen Abwesenheit kosten rund 1 Punkt pro Spiel in dieser Saison.

### Übergang 2027 mit den echten Kadern (CP8.4)

Stand Woche 15 2026. Unter A mit Faktor 0,9 halten die Teams zusammen 128 % des Caps (heute unter S0 109 %). Fünf von sechs Teams müssten zur Cap Deadline rund 9 bis 12 Spieler abgeben, Just Bill 22 Spieler und läge trotzdem 29 Mio. über dem Cap. Mit Faktor 1,0 wären es 5 bis 6 Cuts (Just Bill 16), ab Faktor 1,2 fast keine. Diese Zahlen sind illustrativ: Die Simulation cuttet mechanisch, echte Teams würden vorher traden.

Nachtest Übergangsfaktor (CP8.5, `2026-12-23-cp8-5-phasein-aggregate.json`): Ein lockerer Start (ein Jahr 1,06 oder Stufen bis 0,9) lässt den Startvorsprung in den ersten fünf Jahren um 6 bis 7 Punkte steigen (4/5 bzw. 5/5 Seeds). Der Druck im ersten Jahr ist genau das, was starke Kader angreifbar macht.

## 3. Regelvorschlag System A

### 3.1 Kader

- **50 Kaderplätze** [Robert, 23.12.2026, CP8.14; zuvor 45, die Forschung hatte 40 empfohlen]. Heute 30 + 2 Taxi [aktiv]. Mit 50 Plätzen und Faktor 0,9: Startvorsprung 12,1, Management-Vorteil J6-10 12,0, Kaderbindung 69 %, Cap-Cuts ligaweit rund 10 pro Jahr, Spätrunden-Rookies bleiben länger (CP8.13/CP8.14). Faktoren 0,8, 0,95 und 1,0 geprüft und verworfen (CP8.14). Begründung für den Faktor [Robert, 23.12.2026]: Der Cap reicht für eine volle Startaufstellung (13) plus etwa drei teure Backups zu Marktpreisen (0,9 × Top 20 entspricht etwa den Gehältern der Top 16 je Team); den Rest des Kaders füllt man mit günstigen Spielern.
- Alle gehaltenen Spieler zählen, auch IR und Taxi [Empfehlung; offen, siehe 5].
- Sleeper begrenzt die Kadergröße selbst.

### 3.2 Veteranen-Salary (ab Vertragsjahr 4 bzw. für alle Nicht-Rookie-Verträge)

- Jährlich neu, aus der Leistung der letzten drei Saisons im Ligaformat [bestätigt].
- Leistung wird mit der **Positionskritikalität** gewichtet: Wie wichtig ist der Leistungsrang dieser Position für eine Ligaaufstellung (13 Starter: 2 QB, 2 RB, 2 WR, 2 TE, 4 FLEX, 1 K). Kritikalität wird jährlich aus dem Markt berechnet, nicht statisch [bestätigt, `salary/salary-system-redesign-concept.md` Abschnitte 21 bis 26].
- **Keine Prognosen, keine Player Ratings** als Eingabe [Robert]. Eingaben sind nur gespielte Punkte, Positionsränge und NFL-Erfahrung.
- Preisformel (Forschungsstand, exakte Parameter vor einer Umsetzung festzulegen): Signal = Dreijahresleistung × Kritikalität, Preis steigt unter dem Referenzwert unterproportional und darüber linear mit Elite-Aufschlag.
- **Minimum** steigt mit NFL-Erfahrung von 0,25 % auf 0,50 % des Vorjahres-Caps [bestätigt].

### 3.3 Rookie-Verträge

- Jahr 1 aus 65 % Fantasy-Rookie-Draft und 35 % NFL-Draft auf Basis des Vorjahres-Caps [bestätigt].
- Jahr 2 = 125 %, Jahr 3 = 150 % des Jahr-1-Gehalts, ab Jahr 4 Veteranen-Salary [bestätigt].
- **Übergang:** Rookies der Jahrgänge 2025 und 2026 bekommen rückwirkend einen Rookie-Vertrag, als wären sie unter dem neuen System gedraftet (Variante T1) [Empfehlung]. Das verhindert, dass ein später Breakout sofort voll bezahlt wird (Beispiele 2027: Fannin 4,4 statt 16,0 Mio., Shough 5,6 statt 14,4 Mio.); frühe Picks werden dagegen teurer (Love 17,2 statt 3,2 Mio.; Korrektur 23.12.2026).
- Ein Rookie-Vertrag gilt drei Jahre fest, egal wo der Spieler ist: Er geht per Trade mit und bleibt auch nach einem Cut bestehen; wer den Spieler danach verpflichtet, übernimmt den Rookie-Vertrag [Robert, 23.12.2026; ersetzt die CP8.7-Fassung, nach der der Vertrag beim Cut endete]. Das Startgehalt richtet sich wie im Konzeptpapier nach Fantasy-Draftposition (65 %) und NFL-Draftposition (35 %) mit Minimum; auch ein in der Liga nicht gedrafteter Rookie bekommt so einen Rookie-Vertrag (beidseitig undrafted: 0,25 % des Vorjahres-Caps), siehe `salary/salary-dead-cap-concept.md` [Robert, 23.12.2026: Regel steht]. Der Dead Cap eines gecutteten Rookies richtet sich nach dem Rookie-Gehalt. Die Offseason-Simulation (System A) rechnet bereits so: Der Rookie-Vertrag geht mit dem Spieler mit, auch nach einem Cut; die Variante mit Vertragsende ist im Modell nicht unterscheidbar, weil es junge Spieler immer mit der Rookie-Staffel bepreist; der Vergleich ist also nicht getestet (CP8.13). Gedraftete Rookies bleiben nach zwei Jahren zu 64 % beim Draft-Team (heute 53 %). Für die Saison schätzt die Wochenschicht aus CP8.7: Die rund 8,5 Rookie-Claims des sehr aktiven Teams pro Saison kosten im Folgejahr mit Rookie-Vertrag 3,1 % statt 3,4 % des Caps. Waiver-Rotation von Rookies wird damit etwas günstiger, im Mittel um rund 0,3 % des Caps; einzelne Breakouts eines gecutteten Draft-Rookies können mehr ausmachen [Schätzung, nicht direkt simuliert].
- Die Rookie-Draft-Reihenfolge bleibt wie bestätigt (5. → 1.01, 6. → 1.02, 4. → 1.03, 3. → 1.04, 2. → 1.05, 1. → 1.06) [bestätigt, nicht Teil dieser Forschung].

### 3.4 Salary Cap

- Cap = Summe der Gehälter der besten (20 × Teamzahl) Spieler im Markt × 0,9 / Teamzahl [Empfehlung für den Faktor; die Herleitung aus dem Markt ist bestätigt].
- **Start [Robert, 23.12.2026]:** Zuerst legt sich die Liga auf das Modell fest, den Start entscheidet sie danach getrennt. Robert bevorzugt den vollen Start 2028. Optionen, Übergangslast je Team und Spielerbeispiele: `2026-12-23-cp8-6-beispiele-und-startoptionen.md`. Empfehlung dort: 2027 heutiges Salary mit 50 Plätzen, neues System voll ab 2028 [Empfehlung; offen].
- Rookie-Übergang: alle Rookies seit 2025 bekommen beim Start rückwirkend Rookie-Verträge, als wären sie unter dem neuen System gedraftet.
- **Cap in der Saison, Stand 23.12.2026 [Robert, CP8.11]:** Der Cap ist immer 100 %. In der Saison gibt es keine Grenze, ein Team darf beliebig darüber gehen. Ein Überzug am Saisonende ist **kein Dead Cap**: Er lässt sich bis zur Cap Deadline noch abbauen, per Trade (kostet nichts) oder per Cut (erzeugt echten Dead Cap nach Haltedauer). Dead Cap ist nur, was wirklich tot ist: der Anteil am Gehalt eines gecutteten Spielers. An der Cap Deadline muss jedes Team mit neuen Gehältern plus Dead Cap unter 100 % liegen. Robert: Rein theoretisch kann ein Team 150 % über dem Cap stehen, viel cutten und trotzdem ungefähr gleich stark wie die anderen dastehen; der Preis ist der Dead Cap der nötigen Cuts. In der Simulation ist das Regel `trim-D` (Überzug an der Deadline per Cut abgebaut, Dead Cap nach Haltedauer): Aktivitätsvorteil rund 10, schnelle Revisionen 2,8, aktive Teams am Saisonende höchstens rund 8 % über dem Cap, Netto rund −9 (λ-Näherung). Die Regel `ov-D` aus der früheren Fassung (Überzug selbst als Schuld) ist damit ersetzt. **Alternative [Robert, 23.12.2026, CP8.12]:** Strafe in der Saison: Steigt Gehalt plus Dead Cap nach einer Transaktion über den bisher höchsten Überzug, wird der neue Teil zusätzlich Dead Cap (Regel `pen-D`: höchster Überzug 1,4 % statt 7,7 %, Aktivitätsvorteil 10,8 statt 10,2, Strafe im Schnitt 1,8 % des Caps). Der Puffer 110 % entfällt als Alternative.
- **Frühere Alternative, verworfen [Robert, 23.12.2026]: Puffer 110 % [CP8.7–CP8.9]:** Ab der Cap Deadline darf ein Team über den Cap gehen, aber Gehälter plus Dead Cap dürfen 110 % des Caps nicht übersteigen. An der nächsten Cap Deadline muss jedes Team wieder unter 100 % liegen (neue Gehälter plus Dead Cap). Es gibt keine Überzugsschuld. Begründung: Nur an der Deadline geprüft liefen 5,8 von 6 Teams in der Saison über den Cap. 150 % ist praktisch keine Grenze (kein Team kommt über rund 118 %); dann stehen aktive Teams am Saisonende rund 18 % über dem Cap und müssen das an der Deadline abbauen. Mit 110 % sind es rund 9 % [Robert, 23.12.2026: 110 %]. Die Grenze ändert den Aktivitätsvorteil in der Saison nicht (rund 12 Punkte pro Spiel mit und ohne Grenze, den halbiert der Dead Cap); sie begrenzt Verschuldung und Star-Mieten für die Playoffs (Spieler in der Saison holen, an der Deadline cutten; nach Roberts Zählweise kostet das 50 % Dead Cap). Alternative für die Liga: keine Grenze, jeder trägt sein Risiko selbst.
- **Nur für die Alternative 110 %, Drafts nach der Deadline [frühere Fassung; mit der 100-%-Regel entfällt die Treppe]:** Die Cap Deadline (100 %) liegt wie heute vor dem Rookie Draft. Ab dem Rookie Draft gilt der 110-%-Puffer, Rookie Draft und Free Agent Draft eingeschlossen; wer vor dem ersten Spiel darüber liegt, muss mit Cut (Dead Cap) oder Trade darunter. Robert dachte an eine Treppe 100/110/125 %; empfohlen ist sie ohne die 125-%-Stufe, weil diese nur Raum schafft, der an der nächsten Deadline abgebaut werden muss [Empfehlung]. Die Simulation bildet die Draft-Reihenfolge nicht einzeln ab [Annahme].
- **Nur für die Alternative, über 110 %:** Gehälter sind fürs Jahr fest, über den Puffer kommt ein Team nur durch einen eigenen Pick-up oder Trade. Ein solcher Move ist ungültig und wird vom Commissioner rückgängig gemacht. Keine Frist und keine Luxussteuer ("jedes Prozent darüber kostet doppelt"), weil beides Schulden ins nächste Jahr schiebt.
- Die App zeigt je Team Gehälter, Dead Cap und Raum. Sleeper kennt keinen Cap; mit der 100-%-Regel zeigt die App den Überzug und prüft die Cap Deadline, eine Prüfung nach Waivern entfällt (nur bei der Alternative 110 % prüft er die Grenze).

### 3.5 Dead Cap für jeden Cut, nach Haltedauer

- Jeder Cut, in der Saison wie in der Offseason, kostet Dead Cap nach Haltedauer im Team: 50 % des aktuellen Gehalts im ersten Jahr, 30 % im zweiten, 15 % im dritten, 5 % ab dem vierten (Staffel aus `salary/salary-dead-cap-concept.md`) [Robert, Empfehlung, CP8.9]. **Haltedauer = Zahl der Cap Deadlines, die der Spieler im Team überstanden hat [Robert, 23.12.2026]:** Wer in der Saison geholt und an der nächsten Deadline gecuttet wird, kostet 50 %; ein in der Offseason vor der Deadline geholter Spieler zählt nach dieser Deadline als ein Jahr (30 %). Das weicht vom Konzeptpapier ab, das nach League Seasons zählt (dort 30 % für den Cut an der nächsten Deadline). In der Simulation ändert die Zählweise fast nichts (Aktivitätsvorteil 12,4 statt 12,3, Netto −4,7 wie zuvor; CP8.9 Nachtrag), sie ist eine Regel- und Fairnessfrage. Trades erzeugen keinen Dead Cap und beenden die Haltedauer.
- Der Dead Cap zählt bis einschließlich zur nächsten Cap Deadline und verfällt danach. Ein Cut in der Saison zählt also noch bei der nächsten Prüfung mit; ohne das steigen die schnellen Revisionen von 0,8 auf 2,0 bis 2,5 (CP8.9) [Empfehlung].
- Wirkung in der Saison: Schnelle Revisionen (Spieler in derselben Saison geholt und wieder abgegeben) sinken beim aktiven Team von 4,3 (ganzjähriger Cap ohne Dead Cap) auf rund 0,9. Lange gehaltene Spieler bleiben billig abzugeben (Dead Cap im Mittel rund 2 % des Caps statt 6 bis 8 % bei pauschal 50 %).
- Wirkung in der Offseason: Trades im Kern fast verdoppelt (0,27 auf 0,51 pro Jahr, 4/5 Seeds), sonst neutral (CP8.1 Variante B). Damit er wirkt, schließt die Prüfung an der Deadline den Dead Cap der Cuts seit Veröffentlichung der neuen Gehälter ein (CP8.3).
- Option: Mindestbetrag je Cut (0,5 % des Caps), bindet auch billige Spieler stärker [offen].

### 3.6 Was der Vorschlag ausdrücklich nicht enthält

- Keine Begrenzung von Transaktionen oder Waiver-Checks [Robert].
- Keine Sanktion und kein automatischer Cut bei Verstoß (siehe 5).
- Kein Überzug, der über die nächste Cap Deadline hinaus weitergeschoben wird; damit entfällt die Frage nach dauerhaftem Verschleppen.
- Keine Änderung an Draft-Reihenfolge oder Legacy-Anreizen.

## 4. Alternativen

1. **S0 mit 50 Plätzen (CP8.14):** heutiges Salary und Top-20-Anrechnung, nur mehr Plätze. Sehr einfach, starke Kader werden fast so angreifbar wie unter A mit 50 Plätzen (13,8 gegen 12,1), Management zahlt sich langfristig deutlich mehr aus (18,2 gegen 12,0). Aber das Cap bindet praktisch nicht, Bankspieler sind gratis, Rookie-Verträge und Kritikalität spielen keine Rolle. Das widerspricht der Präferenz für volle Anrechnung und Rookie-Verträge.
2. **A mit 40 Plätzen:** starke Startkader noch angreifbarer (−3,7), weniger Cap-Cuts und FA-Moves, dafür 4 Prozentpunkte weniger Kaderbindung.

C (mehrjährige Verträge) wird nicht empfohlen. Der Dead Cap in 3.5 übernimmt die Staffel von B, ist aber einfacher: Er ist ein Aufschlag beim abgebenden Team, das neue Team zahlt das normale Gehalt. Das Konzept in `salary/salary-dead-cap-concept.md` sieht stattdessen vor, dass das neue Team nur den nicht zurückbehaltenen Rest zahlt (Retained Salary). Das braucht ein Gehalt je Spieler und Cut, einen Sonderfall für das Mindestgehalt und mehrfache Cuts. In der Saison ist nur der Aufschlag gerechnet [Empfehlung: Aufschlag; offen].

## 5. Offene Ligaentscheidungen

1. Kadergröße: Robert hat 45 gewählt (23.12.2026); die Liga bestätigt im Gesamtpaket.
2. Start und Übergang (zweiter Schritt): Optionen a) bis e) in CP8.6, Empfehlung c), Robert bevorzugt 2028.
3. Was passiert, wenn ein Team an der Cap Deadline über dem Cap liegt (Sanktion, Frist, Zwangs-Cut durch den Commissioner). Wird hier bewusst nicht vorgeschlagen.
4. Cap in der Saison: Robert: 100 %, in der Saison ohne Grenze, an der Deadline unter 100 % per Trade oder Cut; Überzug ist kein Dead Cap (CP8.11); Alternative Strafe für jeden neuen Überzug (CP8.12), Puffer 110 % entfällt. Mit der 100-%-Regel ist keine Treppe nach den Drafts nötig (Robert, 23.12.2026).
5. Zählen IR- und Taxi-Spieler voll? Empfehlung ja, damit es keine Lücke gibt.
6. Dead Cap als Aufschlag: entschieden [Robert, 23.12.2026: neues Team zahlt das volle Gehalt, um es einfach zu halten].
7. Exakte Preisparameter (Kurve, Elite-Aufschlag) vor der Umsetzung, mit einer Gehaltsliste für 2027 zur Prüfung durch die Liga.
8. Ratifizierung des Nordsterns ist getrennt davon offen.

## 6. Unsicherheiten

- Alle Simulationsmanager folgen derselben Logik. Echte Manager handeln anders; die Richtung der Effekte ist belastbar (meist 4/5 oder 5/5 Seeds), die genaue Größe nicht.
- Fünf Seeds je Variante. Kleine Unterschiede (unter etwa 1 Punkt) sind nicht von Zufall zu trennen.
- Waiver-Claims sind im Modell nicht knapp; der Aktivitätsvorteil ist eine Obergrenze.
- Der echte Übergang 2027 ist nur statisch gerechnet (CP8.4); die Simulation startet mit cap-tauglichen Kadern.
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

Für A mit Dead Cap nach Haltedauer und Puffer: Seller Relief = volles Gehalt beim Trade, bei einem Cut 50 bis 95 % je nach Haltedauer; Buyer Burden = volles Gehalt; Roster Capacity = 45 Plätze, Cap 100 %, in der Saison ohne harte Grenze; ligaweite Schuld = nur Dead Cap aus Cuts (der Überzug am Saisonende, im Modell höchstens rund 8 %, wird bis zur Deadline per Trade oder Cut abgebaut); spätere Rückzahlung = der Dead Cap zählt an der nächsten Cap Deadline, danach nicht mehr. Was die Cuts der Saison 2026 nach dieser Regel gekostet hätten: `2026-12-23-cp8-11-deadcap-whatif-2026.md`. Bei der Alternative 110 %: keine Überzugsschuld, Dead Cap rund 2 % des Caps je aktivem Team. Vergleich aller Systeme in `2026-12-23-cp8-3-markt-finanzachsen.md`, Abschnitt 1.
