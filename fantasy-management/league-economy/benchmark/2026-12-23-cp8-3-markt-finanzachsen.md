# CP8.3 Markt, fünf Finanzachsen, Dead-Cap-Reihenfolge und Durchsetzbarkeit (Forschungsstand, keine Ligaregel)

Issue #1344, Research-Branch. Grundlage: CP8.1-Läufe (`benchmark/2026-12-23-cp8-1-mechanics-aggregate.json`), echte Trades 2025/2026 im CP8.4-Snapshot (`benchmark/2026-12-23-cp8-4-transition-snapshot-week15.json`, Feld `trades`), Dead-Cap-Konzept (`salary/salary-dead-cap-concept.md`, Abschnitte 5 und 6) und der eingefrorene CP7e-Kernel.

## 1. Fünf Finanzachsen je System

| Achse | S0 heute | A jährlich, kein Dead Cap | B jährlich, ein Zyklus Retained Salary | C mehrjährig mit Garantien |
|---|---|---|---|---|
| Seller Relief | nur wenn der abgegebene Spieler in den Top-20 zählt | volles Gehalt, 1:1 | volles Gehalt beim Trade; beim Cut nur der nicht zurückbehaltene Teil | nur außerhalb garantierter Jahre |
| Buyer Burden | oft null (Bankspieler zählt nicht) | volles Gehalt | volles Gehalt | volles Gehalt plus Folgejahre |
| Roster Eligibility | 30 Slots, Cap praktisch nur für Top-20 | Slots und Cap binden beide | wie A | wie A, zusätzlich Bindung durch Garantien |
| Ligaweite Schuld | keine | keine | klein: im Mittel rund 28 Mio. pro Jahr ligaweit, etwa 1 % der Cap-Summe (CP8.1) | groß: 34 Cap-Cuts pro Jahr, Kader schrumpfen auf rund 34 Spieler (CP8.1) |
| Spätere Rückzahlung | keine | keine | endet am nächsten Salary Check (Reset) | über mehrere Jahre |

**Geprüft an echten Trades:** Bei den 12 Spieler-Trades 2025 und 2026 bewegt sich unter A jedes Gehalt 1:1 mit dem Spieler. Unter S0 wird es oft nur teilweise oder gar nicht angerechnet. Beispiele (Gehälter 2027, Stand Woche 15): McCaffrey zu Just Bill +32 Mio. unter S0, +50 Mio. unter A. Fannin zu Mighty Giants +1,3 Mio. unter S0 bei 7,1 Mio. Gehalt, unter A 1,7 Mio. voll. Das ist die Hauptwirkung von voller Anrechnung auf den Markt: Wer Stars sammelt, trägt deren Preis wirklich.

Die Stichprobe ist klein (12 Trades, davon 10 in 2026). Aussagen über das Trade-Verhalten unter A sind deshalb Modell-Aussagen (CP7e/CP8.1-Händler), keine Beobachtung.

## 2. Wird ein begrenzter Dead Cap durch die Reihenfolge Reset vor Compliance neutralisiert?

Das Konzept sagt: Cuts vor der Cap Deadline zahlen noch in den laufenden Cap ein, und die Deadline resettet alle Dead Caps. Ob das wirkt, hängt allein an der Reihenfolge am Stichtag:

- **Compliance vor Reset** (so im Modell B umgesetzt: Dead Cap eines Compliance-Cuts zählt im geprüften Jahr): Ein Cut spart nur den nicht zurückbehaltenen Teil. Der Dead Cap wirkt.
- **Reset vor Compliance:** Alle Dead Caps aus Cuts vor der Deadline sind bei der Prüfung schon gelöscht. Weil der Cap sonst nirgends geprüft wird, kostet ein Cut dann nichts. Der Dead Cap ist wirkungslos.

Auch mit der wirksamen Reihenfolge ist B in der Simulation praktisch gleich A (CP8.1: Start-Vorteil 11,1 zu 12,0, Skill-Effekt gleich, Kaderstabilität gleich). Grund: Teams cutten bevorzugt Spieler mit langer Zugehörigkeit (kleiner zurückbehaltener Anteil) oder günstige Spieler. Der Dead Cap bringt also Regelaufwand (Ledger, Tenure, Floor-Sonderfall, Mehrfach-Cuts), aber keine messbare Wirkung.

**Empfehlung:** Kein Dead Cap (System A). Falls die Liga ihn trotzdem will, muss die Regel ausdrücklich festlegen: Compliance wird am Stichtag mit den neuen Gehältern **und** den Dead Caps aller Cuts seit Veröffentlichung der neuen Gehälter geprüft, erst danach wird resettet. Sonst ist er wirkungslos.

## 3. Tanking und Draft-Reihenfolge

Die bestätigte Rookie-Draft-Reihenfolge und die Legacy-Anreize bleiben unverändert (nicht Teil dieser Forschung). Unter A senkt Tanking das eigene Gehaltsniveau nicht direkt: Gehälter folgen der Spielerleistung, nicht dem Teamergebnis. Rookie-Verträge (100/125/150 %) machen hohe Picks teurer als späte. Ein zusätzlicher Tanking-Anreiz durch das Salary-System ist im Modell nicht erkennbar. Das ist eine Modell-Aussage.

## 4. Harte Fehlfälle und Durchsetzbarkeit in Sleeper

| Fall | Was passiert | Sleeper | App / Commissioner |
|---|---|---|---|
| Kader über Slot-Limit | Sleeper verhindert weitere Adds | ja, nativ (Roster-Größe, Taxi, IR) | keine Zusatzarbeit |
| Team über Cap am Stichtag | Team muss cutten oder traden | nein, Sleeper kennt keinen Cap | App zeigt Anrechnung und Raum je Team (TeamCapOutlook-Muster), Commissioner prüft |
| Team kann Cap nur mit Starter-Abgabe erreichen | Trade nötig (heute im Übergang: Just Bill unter A mit Faktor 0,9) | – | Übergangsfaktor vermeidet den Fall (siehe CP8.4) |
| Free-Agent-Add während der Saison über Cap | hängt davon ab, ob der Cap in der Saison geprüft wird | nein | **offene Ligaentscheidung**; heute nur Stichtag |
| Dead Cap, mehrjährige Verträge | Ledger je Spieler und Team nötig | nein | nur mit zusätzlicher App-Logik; A braucht keinen Ledger außer Rookie-Vertragsjahr |

Was bei einem Verstoß passiert (Sanktion, Zwangs-Cut), lege ich nicht fest. Das ist eine Ligaentscheidung und gehört in die Regel-Spezifikation als offener Punkt.

## Ergebnis für die Systemwahl

- A ist am einfachsten durchzusetzen: Sleeper regelt die Slots, die App rechnet einen Wert je Team (volle Summe gegen Cap).
- B bringt Aufwand ohne messbare Wirkung. C schadet der Kaderstabilität deutlich.
