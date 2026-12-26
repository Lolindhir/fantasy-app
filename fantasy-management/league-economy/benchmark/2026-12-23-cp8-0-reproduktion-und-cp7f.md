# CP8.0 – Reproduktion des Forschungsstands und gemeinsame CP7f-Auswertung

> Stand: 23.12.2026 · **Research, keine Ligaregel** · Owner: [Issue #1344](https://github.com/Lolindhir/fantasy-app/issues/1344).
> Die sechs geschützten Ziele gelten unverändert (`fantasy-management/league-context/league-philosophy.md`).

## 1. Reproduktion

Alle gespeicherten Läufe von CP7d.2 (v2), CP7d.3 (v2), CP7e und CP7f wurden unabhängig lokal neu gerechnet (Node v22.24.0, x86_64). Jedes Skript prüft seine eingefrorenen Eingaben selbst per Git-Blob-SHA. Werkzeug: `cp8_reproduction_check.py`, Bericht: `2026-12-23-cp8-reproduction-report.json`.

| Stufe | Läufe | Ergebnis |
|---|---|---|
| CP7d.2 v2 | 3 | byte-identisch |
| CP7d.3 v2 | 10 | identisch bis auf Gleitkomma-Rundung in der letzten Stelle (relativ < 1e-9) |
| CP7e | 8 | identisch bis auf Rundung; `careerHash` weicht ab |
| CP7f | 7 | identisch bis auf Rundung; `careerHash` weicht ab |

**`careerHash`:** Der Hash läuft über Gleitkomma-Karrierewerte. Schon eine Abweichung in der letzten Binärstelle ändert ihn. Er weicht in allen Jahren aller CP7e/CP7f-Läufe konsistent ab, während alle Kennzahlen bis auf Rundung gleich sind und die laufinternen Paarungsprüfungen (gleiche Karrieren in allen Vergleichsspuren) bestehen. Bewertung: Unterschied der JavaScript-Engine, kein inhaltlicher Unterschied. Für neue Läufe (CP8) wird der Hash über gerundete Werte gebildet.

Keine materielle Abweichung. Der bisherige Forschungsstand ist damit für die Systementscheidung verwendbar.

## 2. CP7f vervollständigt

Es fehlte Seed 29 für Modell C. Er wurde mit unverändertem Skript (`cp7f_start_persistence.mjs`, Blob `56bcdd23…`) gerechnet: `2026-12-23-cp7f-seed29-c.json`. Alle drei Spuren (Kontrolle, Tausch, schwacher Start mit besseren Entscheidungen) sind in allen zehn Jahren cap- und kaderkonform. CP7f umfasst jetzt 2 Seeds × 4 Systeme × 3 Spuren = 24 Zehnjahrespfade.

## 3. Gemeinsame Auswertung (Seeds 11 und 29)

Systeme: **S0** heute (Top-20-Anrechnung, 30 Plätze, Performance-Salary), **A** jährliches Salary ohne Dead Cap, **B** jährliches Salary mit Restgehalt bis zum nächsten Repricing, **C** mehrjährige Veteranenverträge mit Garantien. A/B/C mit voller Salary-Anrechnung und 45 Plätzen. Kennzahl ist der Ex-post-Starterindex der 13 Startplätze, ein **Stärke-Maß, keine Titelwahrscheinlichkeit**. Datei: `2026-12-23-cp8-cp7f-joint.json`.

**Startvorteil** (Indexpunkte, die der stärkste Startkader gegenüber dem schwächsten mehr behält als bei getauschten Kadern):

| System | Jahre 1–3 | Jahre 4–7 | Jahre 8–10 |
|---|---|---|---|
| S0 | 39,9 | 15,3 | 5,0 |
| A | 15,0 | 9,2 | 0,6 |
| B | 16,1 | 7,4 | −0,9 |
| C | 9,9 | 7,1 | 2,4 |

**Ertrag besserer Entscheidungen** (schwacher Start, besseres Management gegen gleich schwachen Start mit Kontrollmanagement):

| System | Jahre 1–3 | Jahre 4–7 | Jahre 8–10 |
|---|---|---|---|
| S0 | 11,5 | 20,2 | 16,0 |
| A | 2,6 | 8,7 | 10,5 |
| B | 1,1 | 6,7 | 10,2 |
| C | 5,0 | 11,8 | 9,3 |

Rang in Jahr 10 (Durchschnitt, 1 = bestes von 6): schwacher Start mit besserem Management S0 1,0 · A 2,0 · B 1,5 · C 1,0; schwacher Start mit Kontrollmanagement S0 2,5 · A 3,0 · B 4,5 · C 3,5.

## 4. Einordnung

- Heute (S0) bleibt ein starker Startkader sehr lange überlegen. Gleichzeitig zahlt sich gutes Management in S0 am stärksten aus, weil billige Bankspieler unter Top-20-Anrechnung fast nichts kosten.
- In A, B und C ist der Startvorteil nach etwa acht Jahren praktisch weg und in den ersten drei Jahren um 60–75 % kleiner. Der Ertrag guter Entscheidungen ist früh kleiner und erreicht später ein ähnliches Niveau (9–11 Punkte).
- B und A unterscheiden sich kaum. Das bestätigt den CP7d-Befund, dass ein einjähriges Restgehalt die Ökonomie nur wenig verändert.
- C dämpft den Startvorteil am stärksten, erzeugt aber deutlich mehr Cuts und FA-Ersatz (Ø 355 Cuts und 74 FA-Zugänge je Zehnjahrespfad gegenüber 236/26 in A).
- Grenzen: nur zwei Seeds; „besseres Management“ ist ein Entscheidungsrauschen-Modell (σ 0,75 statt 3) und noch keine Trennung von Langfrist-Qualität, In-Season-Qualität und Aktivität. Das leistet CP8.
