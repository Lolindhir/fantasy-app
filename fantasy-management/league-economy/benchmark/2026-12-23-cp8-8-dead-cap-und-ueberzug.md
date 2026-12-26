# CP8.8 Dead Cap in der Saison und Überzug ins Folgejahr

Issue #1344, Stand 23.12.2026. Reine Forschung, keine Ligaregel.

## Anlass

Robert (23.12.2026): Eine Entscheidung für einen Spieler soll binden und nicht jede Woche revidiert werden können. Dafür soll es einen Dead Cap geben. Gleichzeitig soll man in der Saison über den Cap gehen dürfen; der Überzug wird automatisch auf das nächste Jahr angerechnet. Nachverfolgt werden muss nur ein sehr hoher Überzug. Wie mit Teams umgegangen wird, die den Überzug jedes Jahr weiterschieben, ist eine spätere Frage.

## Methode

- `cp8_8_softcap_dead.mjs`: dieselbe Wochenschicht und dieselben Kader wie CP8.7 (System A, 5 Seeds, 10 Saisons, Mittel über alle sechs Fokusteams).
- Pro Cut in der Saison entsteht ein Dead Cap von D × Gehalt (optional mindestens F × Cap). Trades erzeugen keinen Dead Cap.
- Regeln:
  - `deadline`, `hard`: wie CP8.7 (kein Check in der Saison bzw. jeder Claim unter dem Cap)
  - `ov-D` (Überzug): Über den Cap gehen ist erlaubt. Der Dead Cap zählt zur Summe des laufenden Jahres. Was am Saisonende über dem Cap liegt, wird im Folgejahr angerechnet.
  - `full-D`: Der Dead Cap wird immer im Folgejahr angerechnet, dazu der Überzug der Gehälter.
  - `-max10`: Zusätzlich darf ein Claim die Summe aus Gehältern und Dead Cap nicht über 110 % des Caps heben.
- In den Überzug-Regeln rechnen die Manager die Folgejahr-Belastung ein. Umrechnung: λ = Punkte pro Spiel je Gehaltseinheit der gehaltenen Spieler. Ein Claim muss den gestrichenen Spieler um 0,5 Punkte je Restwoche plus 14 × λ × (Zuwachs der Folgejahr-Belastung) übertreffen.
- Die Folgen im nächsten Jahr werden **nicht simuliert**, sondern grob als λ × Belastung Punkte pro Spiel abgeschätzt („netto“).
- **Schnelle Revision:** Ein Spieler, der in derselben Saison geholt und wieder abgegeben wird.

## Ergebnisse (aktives gegen passives Team)

| Regel | Vorsprung aktiv | Aktivitätsvorteil | Claims aktiv | Schnelle Revisionen | Folgejahr-Belastung aktiv | Liga im Mittel | Aktivitätsvorteil netto |
|---|---|---|---|---|---|---|---|
| Cap nur an der Deadline | +18,1 | +22,6 | 24,0 | 0,6 | 0 | 0 | +22,6 |
| Cap ganzjährig (CP8.7) | +9,4 | +10,0 | 23,6 | **4,3** | 0 | 0 | +10,0 |
| Überzug ohne Dead Cap | +9,7 | +12,2 | 23,4 | 1,8 | 17,8 % | 13,1 % | −37,4 |
| Überzug + 50 % Dead Cap | +9,3 | +11,2 | 20,8 | 0,8 | 17,3 % | 14,1 % | −33,0 |
| Überzug + 100 % Dead Cap | +9,4 | +11,0 | 15,1 | 0,1 | 17,0 % | 14,9 % | −29,9 |
| **Überzug + 50 % Dead Cap + max. 110 %** | +9,6 | +11,1 | 16,8 | 0,5 | 9,4 % | 9,0 % | **−5,5** |
| Dead Cap immer ins Folgejahr, 50 % | +9,3 | +11,2 | 20,5 | 0,8 | 17,6 % | 14,5 % | −32,1 |
| dasselbe mit Mindestbetrag 0,5 % Cap | +9,3 | +10,9 | 17,7 | 0,2 | 17,4 % | 15,4 % | −28,9 |
| dasselbe mit max. 110 % | +9,6 | +11,1 | 16,4 | 0,5 | 9,5 % | 9,3 % | −3,8 |

Belastung in Prozent des Caps. Vorsprung und Vorteile in Punkten pro Spiel. Netto-Werte je Seed: Überzug + 50 % + max. 110 % −7,9 bis −3,1; ohne Obergrenze −24,5 bis −37,8.

## Was das heißt

1. **Der Dead Cap schafft Bindung.** Mit ganzjährigem Cap ohne Dead Cap tauscht ein aktives Team 4,3 Spieler pro Saison schnell wieder aus. Das ist die billige Rotation, die Robert stört. Mit 50 % Dead Cap sind es 0,5 bis 0,8, mit 100 % fast keine. Auch die Zahl der Claims sinkt (24 auf 15 bis 21).
2. **Der Puffer funktioniert, braucht aber eine Obergrenze.** Ohne Obergrenze schiebt die Liga im Mittel 13 bis 15 % des Caps ins nächste Jahr, aktive Teams rund 17 %. Das müsste im nächsten Jahr an der Cap Deadline abgebaut werden. Mit einer Obergrenze von 110 % sind es rund 9 %.
3. **Aktivität ist dann nicht mehr gratis.** Der Vorsprung des aktiven Teams in der Saison bleibt bei rund +11 wie mit hartem Cap. Rechnet man die Belastung im Folgejahr ab, liegt er ohne Obergrenze deutlich im Minus und mit 110 % Obergrenze leicht im Minus (5/5 Seeds). Wer viel bewegt, bezahlt im Folgejahr dafür.
4. **Ob der Dead Cap nur beim Überzug oder immer ins Folgejahr zählt, macht kaum einen Unterschied.** Die einfachere Variante reicht: Der Dead Cap zählt zur Summe, angerechnet wird nur der Überzug.
5. Ein Mindestbetrag je Cut (0,5 % des Caps) bindet auch billige Spieler wie Rookies stärker (0,2 statt 0,8 schnelle Revisionen), kostet aber eine weitere Regel.

## Regelvorschlag

- Ab der Cap Deadline gilt: Wer einen Spieler cuttet, behält **50 % seines Gehalts als Dead Cap** bis zur Veröffentlichung der neuen Gehälter. Trades erzeugen keinen Dead Cap.
- In der Saison darf ein Team über den Cap gehen, aber Gehälter plus Dead Cap dürfen **110 % des Caps** nicht übersteigen.
- Was bei Veröffentlichung der neuen Gehälter über 100 % liegt, wird im nächsten Jahr als **Überzug** angerechnet und verringert dort den Raum.
- Cuts vor der Cap Deadline (mit den neuen Gehältern) bleiben frei, damit der jährliche Neuanfang möglich bleibt. Das entspricht dem getesteten System A.
- Die App zeigt je Team Gehälter, Dead Cap, Überzug und Raum. Sleeper kennt keinen Cap, der Commissioner prüft nur die 110 %-Grenze.

## Grenzen

- Das nächste Jahr wird nicht simuliert. Die Netto-Werte sind eine grobe Abschätzung über einen Durchschnittspreis. Wie oft Teams den Überzug Jahr für Jahr weiterschieben, ist offen (Robert: spätere Frage).
- Die Simulationsmanager planen kurzsichtig und überschätzen verrauschte Gewinne. Echte Manager würden sich vermutlich weniger verschulden; die Belastung ist eher eine Obergrenze.
- Cuts vor der Deadline mit Dead Cap sind in diesem Format nicht getestet; frühere Dead-Cap-Varianten im Offseason-Modell (CP8.3) zeigten keine messbare Wirkung.

## Fünf Finanzachsen (AGENTS.md)

Seller Relief: Trade volles Gehalt, Cut in der Saison 50 %. Buyer Burden: volles Gehalt. Roster Capacity: 45 Plätze, Cap mit Puffer bis 110 %. Ligaweite Schuld: im Modell rund 9 % des Caps je Team. Spätere Rückzahlung: Überzug im nächsten Jahr.

## Evidenz

- `cp8_8_softcap_dead.mjs`, `2026-12-23-cp8-8-softcap-dead-aggregate.json`, `2026-12-23-cp8-8-softcap-dead-runs.tar.gz`
- Reproduktion: `node cp8_8_softcap_dead.mjs SEED 10 A` für SEED 11, 29, 47, 83, 101. Die Regeln `deadline` und `hard` reproduzieren CP8.7 exakt.
