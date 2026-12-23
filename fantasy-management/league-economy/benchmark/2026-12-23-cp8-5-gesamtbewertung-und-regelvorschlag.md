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

Empfohlen wird **System A**: jährliches Leistungs-Salary für Veteranen, dreijährige Rookie-Verträge, **volle Anrechnung aller gehaltenen Spieler**, **45 Kaderplätze**, Cap aus dem Markt mit Faktor 0,9, **50 % Dead Cap für Cuts in der Saison mit Überzug ins Folgejahr bis höchstens 110 % des Caps** (Roberts Richtung vom 23.12.2026, CP8.8). Die einzige ernsthafte Alternative ist das einfachere **S0 mit 45 Plätzen** (heutiges Salary, nur mehr Plätze).

## 2. Vergleich der Systeme

Simulation: eingefrorener CP7e-Kernel mit CP8-Erweiterungen, 6 Teams, 10 Jahre, 5 Seeds je Variante (CP8.1, `2026-12-23-cp8-1-mechanics-aggregate.json`), Management-Faktorial 20 Läufe (CP8.2). Kennzahlen in Punkten pro Spiel bzw. Anteilen. "Startvorsprung" misst, wie lange ein heute überlegener Kader vorn bleibt (kleiner = angreifbarer). "Skill-Effekt" misst den Vorteil eines besser gemanagten Teams (größer = Management zahlt sich mehr aus).

| System | Startvorsprung J1-5 | J6-10 | Skill-Effekt J1-5 | J6-10 | Cap-Cuts/Team/Jahr | Kaderbindung 3+ Jahre | FA-Moves/Team/Jahr |
|---|---|---|---|---|---|---|---|
| S0 heute (30 Plätze, Top-20 zählen) | 28,5 | 5,7 | 13,5 | 14,2 | 0 | 53 % | 1,5 |
| S0 mit 45 Plätzen | 13,3 | 1,4 | 4,7 | 13,6 | 0 | 68 % | 2,7 |
| A, 40 Plätze | 8,3 | −0,6 | 6,6 | 10,4 | 0,7 | 63 % | 0,5 |
| **A, 45 Plätze** | **12,0** | **1,3** | **6,2** | **10,9** | **3,7** | **67 %** | **1,5** |
| B (A + ein Zyklus Retained Salary) | 11,1 | 0,4 | 4,1 | 11,2 | 4,3 | 67 % | 1,8 |
| C (mehrjährig mit Garantien) | 8,8 | 1,8 | 5,9 | 10,0 | 33,8 | 52 % | 6,0 |

A mit 40 gegen A mit 45 Plätzen: Startvorsprung −3,7 (5/5 Seeds), Cap-Cuts −3,0 (5/5), FA-Moves −1,0 (5/5), Kaderbindung −4 Prozentpunkte (5/5), Skill-Effekt ohne klare Richtung.

### Was die Mechaniken einzeln bewirken (CP8.1)

- **Kadergröße** ist der stärkste Hebel. Mehr Plätze machen starke Startkader angreifbarer und Kader stabiler. Über 45 hinaus bringt es nichts außer mehr Cap-Cuts.
- **Volle Anrechnung** macht das Cap erst bindend. Mit Top-20-Anrechnung spielt das Cap praktisch keine Rolle (S0-45: 0 Cap-Cuts).
- **Positionskritikalität** senkt den Startvorsprung (ohne sie 15,2 statt 12,0).
- **Gleitendes Minimum** nach NFL-Erfahrung hilft leicht gegenüber einem flachen Minimum.
- **Dead Cap** (B) ist in der Wirkung gleich A, bringt aber Regelaufwand (CP8.3).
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

- **45 Kaderplätze** [Robert, 23.12.2026; die Forschung hatte 40 empfohlen, siehe Tabelle]. Heute 30 + 2 Taxi [aktiv].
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
- **Übergang:** Rookies der Jahrgänge 2025 und 2026 bekommen rückwirkend einen Rookie-Vertrag, als wären sie unter dem neuen System gedraftet (Variante T1) [Empfehlung]. Das verhindert, dass ein Breakout im zweiten Jahr sofort voll bezahlt wird (Beispiel Jeremiyah Love 2027: 2,2 Mio. statt 17,2 Mio.).
- Ein Rookie-Vertrag entsteht nur durch den Rookie Draft und geht per Trade mit. Wird der Spieler gecuttet, endet er; wer ihn danach verpflichtet, zahlt das normale Gehalt [Empfehlung mit geringem Gewicht, CP8.7].
- Die Rookie-Draft-Reihenfolge bleibt wie bestätigt (5. → 1.01, 6. → 1.02, 4. → 1.03, 3. → 1.04, 2. → 1.05, 1. → 1.06) [bestätigt, nicht Teil dieser Forschung].

### 3.4 Salary Cap

- Cap = Summe der Gehälter der besten (20 × Teamzahl) Spieler im Markt × 0,9 / Teamzahl [Empfehlung für den Faktor; die Herleitung aus dem Markt ist bestätigt].
- **Start [Robert, 23.12.2026]:** Zuerst legt sich die Liga auf das Modell fest, den Start entscheidet sie danach getrennt. Robert bevorzugt den vollen Start 2028. Optionen, Übergangslast je Team und Spielerbeispiele: `2026-12-23-cp8-6-beispiele-und-startoptionen.md`. Empfehlung dort: 2027 heutiges Salary mit 45 Plätzen, neues System voll ab 2028 [Empfehlung; offen].
- Rookie-Übergang: alle Rookies seit 2025 bekommen beim Start rückwirkend Rookie-Verträge, als wären sie unter dem neuen System gedraftet.
- **Cap in der Saison [Robert, Empfehlung, CP8.7/CP8.8]:** Ab der Cap Deadline darf ein Team über den Cap gehen, aber Gehälter plus Dead Cap dürfen 110 % des Caps nicht übersteigen. Was bei Veröffentlichung der neuen Gehälter über 100 % liegt, wird im nächsten Jahr als Überzug angerechnet. Begründung: Nur an der Deadline geprüft liefen 5,8 von 6 Teams in der Saison über den Cap; ohne Obergrenze schiebt die Liga 13 bis 15 % des Caps ins Folgejahr, mit 110 % rund 9 %.
- Die App zeigt je Team Gehälter, Dead Cap, Überzug und Raum. Sleeper kennt keinen Cap; der Commissioner prüft die 110 %-Grenze.

### 3.5 Dead Cap für Cuts in der Saison

- Wer ab der Cap Deadline einen Spieler cuttet, behält 50 % seines Gehalts als Dead Cap bis zur Veröffentlichung der neuen Gehälter [Robert, Empfehlung, CP8.8]. Trades erzeugen keinen Dead Cap.
- Wirkung: Schnelle Revisionen (Spieler in derselben Saison geholt und wieder abgegeben) sinken beim aktiven Team von 4,3 (ganzjähriger Cap ohne Dead Cap) auf 0,5 bis 0,8. Wer viel bewegt, bezahlt im Folgejahr.
- Cuts vor der Cap Deadline (mit den neuen Gehältern) bleiben frei, damit der jährliche Neuanfang möglich bleibt [Empfehlung]. Ein Dead Cap im Offseason-Modell wirkte nicht messbar (CP8.3).
- Option: Mindestbetrag je Cut (0,5 % des Caps), bindet auch billige Spieler stärker [offen].

### 3.6 Was der Vorschlag ausdrücklich nicht enthält

- Keine Begrenzung von Transaktionen oder Waiver-Checks [Robert].
- Keine Sanktion und kein automatischer Cut bei Verstoß (siehe 5).
- Keine Regel für Teams, die den Überzug Jahr für Jahr weiterschieben [Robert: spätere Frage].
- Keine Änderung an Draft-Reihenfolge oder Legacy-Anreizen.

## 4. Alternativen

1. **S0 mit 45 Plätzen:** heutiges Salary und Top-20-Anrechnung, nur mehr Plätze. Sehr einfach, starke Kader werden fast so angreifbar wie unter A mit 45 Plätzen, Management zahlt sich langfristig sogar etwas mehr aus. Aber das Cap bindet praktisch nicht, Bankspieler sind gratis, Rookie-Verträge und Kritikalität spielen keine Rolle. Das widerspricht der Präferenz für volle Anrechnung und Rookie-Verträge.
2. **A mit 40 Plätzen:** starke Startkader noch angreifbarer (−3,7), weniger Cap-Cuts und FA-Moves, dafür 4 Prozentpunkte weniger Kaderbindung.

B (Dead Cap über mehrjährige Rest-Gehälter) und C (mehrjährige Verträge) werden nicht empfohlen. Der Dead Cap in 3.5 ist einfacher: ein Jahr, 50 %, nur für Cuts in der Saison.

## 5. Offene Ligaentscheidungen

1. Kadergröße: Robert hat 45 gewählt (23.12.2026); die Liga bestätigt im Gesamtpaket.
2. Start und Übergang (zweiter Schritt): Optionen a) bis e) in CP8.6, Empfehlung c), Robert bevorzugt 2028.
3. Was passiert, wenn ein Team an der Cap Deadline über dem Cap liegt (Sanktion, Frist, Zwangs-Cut durch den Commissioner). Wird hier bewusst nicht vorgeschlagen.
4. Was bei Überschreiten der 110 %-Grenze passiert (rückgängig machen, Frist) und was mit Teams passiert, die den Überzug jedes Jahr weiterschieben.
5. Zählen IR- und Taxi-Spieler voll? Empfehlung ja, damit es keine Lücke gibt.
6. Exakte Preisparameter (Kurve, Elite-Aufschlag) vor der Umsetzung, mit einer Gehaltsliste für 2027 zur Prüfung durch die Liga.
7. Ratifizierung des Nordsterns ist getrennt davon offen.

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
| Dead Cap im Offseason-Modell wirkt nicht messbar | `2026-12-23-cp8-3-markt-finanzachsen.md`, Abschnitt 2 |
| Volle Anrechnung bewegt Gehalt 1:1 mit dem Spieler | `2026-12-23-cp8-3-markt-finanzachsen.md`, Abschnitt 1 (echte Trades) |
| Übergangslast je Team, Gewinner und Verlierer | `2026-12-23-cp8-4-uebergang-2027.md` |
| Lockerer Übergang hält starke Kader vorn | `2026-12-23-cp8-5-phasein-aggregate.json` |
| Reproduktion des früheren Stands | `2026-12-23-cp8-0-reproduktion-und-cp7f.md` |

Alle Läufe sind mit `cp8_mechanics.mjs`, `cp8_management.mjs` und `cp8_transition.py` aus diesem Ordner reproduzierbar; Rohdaten liegen als `.tar.gz` daneben.

## 8. Fünf Finanzachsen (Pflichtangabe, AGENTS.md)

Für A mit Dead Cap und Überzug: Seller Relief = volles Gehalt beim Trade und vor der Cap Deadline, 50 % bei einem Cut in der Saison; Buyer Burden = volles Gehalt; Roster Capacity = 45 Plätze und Cap mit Puffer bis 110 %; ligaweite Schuld = im Modell rund 9 % des Caps je Team; spätere Rückzahlung = Überzug im nächsten Jahr. Vergleich aller Systeme in `2026-12-23-cp8-3-markt-finanzachsen.md`, Abschnitt 1.
