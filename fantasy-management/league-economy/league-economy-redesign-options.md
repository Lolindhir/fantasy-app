# League Economy Redesign – Optionen für die Offseason

> **Aktualitätsvermerk 02.01.2027 – Erweiterung des Reformvorschlags (Robert, nicht ligaweit beschlossen):** Zu CP8.22 kommen die [FA-Draft-/Saison-Tenure-Reform in #1344](https://github.com/Lolindhir/fantasy-app/issues/1344) und das [Franchise-Tag-/Vertragskonzept](salary/salary-dead-cap-concept.md#konzeptstand-02012027--franchise-tag-und-einheitlicher-vertragslebenszyklus). CP8.22-Rechnungen und Manager-Unterlagen vom 26.12. bilden diese Ergänzungen noch nicht ab; ältere widersprechende Details sind historisch, keine aktiven Ligaregeln.

### Neuer Baustein: Franchise-Identität und Championship Windows

Jeder Manager kann in der Offseason optional einen Franchise-Spieler wählen oder den bisherigen wechseln. Verbindlich wird die endgültige Wahl vor der Cap-Prüfung an der Cap Deadline; unverbindliches Umplanen hat keine wirtschaftlichen Folgen. Spieler nach ihrer ersten Rookie-Saison dürfen auch aus laufenden Spezialverträgen in den Franchise Contract wechseln. Der frühere Vertrag endet unwiderruflich. Alle Spezialverträge sind exklusiv; nach Ende grundsätzlich Rückkehr zum Performance-Vertrag.

Der Franchise-Spieler kostet jährlich die Hälfte seines Performance Salary und ist vor Auto-Cuts geschützt, bleibt aber vollständig roster- und mit seinem Actual Salary cap-relevant. Das Tag bleibt ohne feste Laufzeit bestehen. Im Gegenzug wächst eine latente Franchise Debt jährlich mit 50/30/15/5 % ab Jahr vier des vollen Performance Salary und wird nach Auflösung des Tags beim bisherigen Manager wie Dead Cap zur nächsten Deadline fällig. Die freiwillige Cut-Belastung bleibt unabhängig vom Tag-Alter bei 50 % des vollen Performance Salary; die reguläre Dead-Cap-Tenure startet bei verbindlicher Vergabe/Entfernung neu und sammelt während des Tags keine Gutschriften. Trade oder Cut beendet das Tag; NFL-Karriereereignisse allein nicht. Der ligaweite Cap bleibt ausschließlich aus dem Top-150-Performance-Markt berechnet.

Damit wird frühe Talentidentifikation neben Rookie Draft und FA-Draft-Marktchancen zu einer eigenen Managemententscheidung. Langfristige Bindung reduziert die neue jährliche Debt, aber verbraucht den einzigen Franchise-Slot; spätere Auflösung kann erhebliche historische Schuld auslösen. Die gleiche Rate von 5 % ab Jahr vier ist kein kumuliertes Schuldenlimit. Ob die Kombination aus 50-%-Rabatt, Schuld und Auto-Cut-Schutz die angestrebten Teamfenster tatsächlich unterstützt, ohne dauerhafte Dominanz oder unlösbare Deadline-Fälle zu erzeugen, muss gemeinsam mit der FA-Reform gezielt überprüft werden. Detailregeln und offene Vollzugsfragen stehen ausschließlich im verlinkten Detailpapier und der operative Handoff in #1344. Keine neue Modellrechnung, keine Änderung des Nordsterns und keine Implementierung.

> **Aktualitätsvermerk 26.12.2026 (CP8.22, Roberts bestätigte neue Hauptvariante; keine Ligaregel):** Der gemeinsame Cap wird aus den 150 höchsten **reinen Performance Salaries** des ligaweiten Marktes berechnet (Summe / 6, Faktor 1,0), unabhängig von tatsächlichen Rookie-Festverträgen und Floors. Rookie-Maximum 2,0 % des Vorjahres-Caps, 42er Potenzkurve (Exponent 3,5, Ende 0,30 %, undrafted 0,25 %, 65/35), sonstige jüngste CP8.20-Mechaniken unverändert. Alle gehaltenen Spieler inklusive IR werden voll angerechnet. Top 25 ist ein **Budgetmaßstab**, keine Spieleranzahlgrenze. Aktuelle sechs Kader incl. Swift-Trade, Verletzungs-Replay, Kaderstrategien 30/35/40/45 bei gleichem Cap, Quellen und Reproduktion im [CP8.22-Bericht](benchmark/cp8_22/README.md). Robert hält Vollreform bereits 2027 für denkbar, spätestens 2028 als Zielvorstellung; 2027 nur bei gemeinsamem Beschluss, Übergangsprüfung und rechtzeitiger App-Umsetzung. Gestufte Einführung bleibt Option. Modell und Timing getrennt entscheiden. Die folgenden älteren Präferenzen (0,9/3,5 %, Vollreform frühestens 2028) sind insoweit **historisch abgelöst**, nicht rückwirkend umgeschrieben. Gezielter Langzeitvergleich, Marcel-Review, Liga-Votum und offene Detail-/Vollzugsgates stehen aus. Das PDF-Paket vom 25.12. ist historischer CP8.20-Stand und nicht zur Freigabe als aktuelle Hauptvariante geeignet.


> **Status:** Synthese- und Diskussionspapier, Entwurf mit Forschungsempfehlung  
> **Stand:** 24.12.2026
>
> Dieses Dokument soll später als gemeinsame, ligaweit lesbare Entscheidungsgrundlage dienen. Es fasst drei Detaildiskussionen zusammen, ersetzt deren kanonische Konzeptpapiere aber nicht.
>
> **Aktuell ist keine Gesamtvariante beschlossen.** Der Aktualitätsvermerk vom 26.12.2026 und der CP8.22-Bericht enthalten den aktuellen Vorschlag; Abschnitte 1–11 dokumentieren frühere Konzeptdiskussionen und Präferenzen, soweit sie materiell abgelöst sind.

## 1. Was wollen wir eigentlich simulieren?

Die Ausgangsidee hinter Salary, Rookie Contracts und Dead Cap ist eine stärker NFL-artige Franchise-Ökonomie.

"NFL-artig" darf dabei nicht bedeuten, reale NFL-Regeln möglichst wörtlich zu kopieren.

Unsere Liga besitzt:

- nur 6 Teams;
- aktuell 4 Playoffplätze;
- hohe Startertiefe pro Team;
- konzentrierten NFL-Spielerpool;
- eigene Draft-, Salary- und Trade-Mechaniken.

Deshalb muss jede Mechanik beantworten:

> **Welches strategische Verhalten wollen wir erzeugen – und funktioniert dieses Verhalten in unserer Fantasy-Struktur überhaupt?**

Die drei derzeit getrennten Designfragen sind:

1. **Contracts / Dead Cap:** Wie lange und zu welchen Kosten bindet ein Team einen Spieler?
2. **Performance Salary / Criticality:** Welche Produktion soll wie viel Cap kosten?
3. **Team Windows:** Soll die Liga primär Reloads, echte Rebuilds oder einen Hybrid erzeugen?

Diese drei Fragen hängen zusammen, sollten aber nicht in einer einzigen Formel vermischt werden.

---

## 2. Team Windows: Reload, Rebuild oder Hybrid?

Detailpapier:

`fantasy-management/league-economy/team-window-strategy-concept.md`

### Aktueller struktureller Befund

Die Liga besitzt aktuell 6 Teams und 4 Playoffplätze.

Bei symmetrisch gleich starken Teams entsprechen vier von sechs Plätzen zunächst einem Anteil von:

```text
66,7 %
```

Zusätzlich gibt es keine normale In-Season-Trade-Deadline.

Damit besitzt Competitive Bleiben einen hohen Optionswert:

- ein Team kann zunächst um die Playoffs kämpfen;
- erst bei klarer Eliminierung verkaufen;
- Käufer können sehr spät aufrüsten.

Die kleine Liga konzentriert zudem NFL-Talent und begünstigt schnelle Reparaturen.

Gegenläufig wirken die Zwei-Wochen-Playoffs: Sie reduzieren Single-Week-Varianz und geben echter Rosterqualität mehr Gelegenheit, sich durchzusetzen.

### Bestätigtes Preserve-Prinzip: Draftorder + Legacy-Anreize

Die aktuelle Rookie-Draft-Reihenfolge ist ein bewusst gekoppelter Bestandteil der Ligaökonomie:

| Vorjahresplatz | eigener Rookie-Pick |
| ---: | ---: |
| 5. | 1.01 |
| 6. | 1.02 |
| 4. | 1.03 |
| 3. | 1.04 |
| 2. | 1.05 |
| 1. | 1.06 |

Sie soll gleichzeitig Competitive Balance und sportliche Motivation erhalten.

- Platz 5 wird gegenüber Platz 6 mit 1.01 belohnt; ganz unten besteht damit weiterhin ein Anreiz, besser abzuschneiden.
- Platz 3 erhält bewusst einen späteren Pick als Platz 4, weil der Third Place langfristigen Franchise-/Legacy-Wert besitzt.
- Die vom User bestätigte gewünschte All-Time-Erfolgshierarchie lautet: **Championships -> Runner-Ups -> Third Places -> Regular Season Kings**.

Damit tauscht ein besseres Finish teilweise Draftposition gegen dauerhaften historischen Erfolg.

**Folgerung für die Offseason-Diskussion:** Die Rookie-Draft-Reihenfolge wird zunächst nicht als isolierter Rebuild-Hebel behandelt. Ein Paket, das mehr Rebuild-Anreize erzeugen soll, muss zuerst zeigen, dass die bereits vorhandenen Zukunftsanreize aus Picks, Rookie Contracts, Salary/Cap und Trades nicht ausreichen.

Eine technische Abweichung im aktuellen All-Time-Generator wird separat in #810 geprüft; sie ändert die hier dokumentierte beabsichtigte Ligalogik nicht.

### Drei Grundrichtungen

#### A. Reload-first

Die Liga akzeptiert, dass die meisten Teams lange konkurrenzfähig bleiben und dass Teamzyklen eher kurz sind.

#### B. Rebuild-supportive

Die Liga schafft bewusst genügend zukünftigen ökonomischen Vorteil und/oder persistente Verpflichtungen, damit das Opfer kurzfristiger Winning Probability regelmäßig rational sein kann.

#### C. Hybrid

Reload bleibt normal; echter Rebuild wird in bestimmten schlechten Roster-/Cap-Situationen sinnvoll, aber nicht zum Standardzyklus jedes Teams.

### Noch offen

Die Liga muss zuerst entscheiden, **welches strategische Verhalten sie überhaupt will**, bevor Mechaniken allein nach "mehr NFL" bewertet werden.

---

## 3. Rookie Contracts und Dead Cap

Detailpapier:

`fantasy-management/league-economy/salary/salary-dead-cap-concept.md`

### Historische Konzeptbausteine (ursprünglicher Dreijahresentwurf; aktuelle Präferenz siehe Abschnitt 11/CP8.18)

#### Rookie Year 1

Year 1 wird aus zwei Draft-Signalen bestimmt:

```text
65 % Fantasy Rookie Draft
35 % realer NFL Draft
```

Beide Signale verwenden eine fallende Draftkurve.

Das Salary basiert auf dem maßgeblichen Vorjahres-Salary-Cap.

#### Rookie Contract Year 1 bis Year 3

```text
Year 1 = 100 % × Year1Salary
Year 2 = 125 % × Year1Salary
Year 3 = 150 % × Year1Salary
```

Die Faktoren sind nicht kumulativ.

Ab Year 4 greift das normale Drei-Saison-Performance-Salary.

#### Minimum Salary

Das allgemeine Base Minimum steigt mit NFL-Erfahrung von 0,25 % bis 0,50 % des maßgeblichen Vorjahres-Salary-Caps.

#### Dead Cap

Der aktuelle Konzeptstand:

```text
Tenure 0   -> 50 %
Tenure 1   -> 30 %
Tenure 2   -> 15 %
Tenure 3+  -> 5 %
```

Dead Cap ist Retained Salary.

Der abgegebene Salary-Anteil bleibt beim alten Team, der verbleibende Anteil wird zum aktiven Salary des Spielers.

Beim nächsten regulären Salary Check werden alte Dead-Cap-Anteile zurückgesetzt.

### Strategische Wirkung

Dieses Modell erzeugt:

- echten Wert günstiger junger Verträge;
- Transaktionskosten bei kurzfristigen Aufnahmen und Cuts;
- einen Vorteil langfristiger Teamzugehörigkeit beim späteren Cut;
- aber bewusst **keine mehrjährige Dead-Cap-Schuld**.

Damit ist das Modell nicht automatisch ein Rebuild-System.

Es kann Reloads und einen Hybrid sehr gut unterstützen und liefert gleichzeitig mit günstigen Rookie Contracts einen potenziellen Baustein für echte Rebuilds.

---

## 4. Performance Salary und Positional Criticality

Detailpapier:

`fantasy-management/league-economy/salary/salary-system-redesign-concept.md`

### Ausgangsproblem

Das bisherige normale Salary monetarisiert absolute Fantasy-Produktion weitgehend positionsneutral.

Die bisherige Analyse zeigt, dass dies besonders bei Quarterbacks zu Verzerrungen führen kann:

- sehr hohe positionsbedingte Rohpunkte;
- gleichzeitig teilweise gute Ersatzverfügbarkeit;
- hoher Cap-Anteil mittlerer QBs;
- mehrere teure QB-Cuts vor der 2026 Cap Deadline;
- einige dieser QBs wurden danach erst spät oder gar nicht im Free-Agent-Draft genommen.

Gleichzeitig zeigte Brock Purdy als frühe Free-Agent-Draft-Auswahl:

> Elite-QB darf weiterhin teuer und knapp sein.

Die Schlussfolgerung ist deshalb nicht "QB billiger", sondern:

> Salary soll tatsächliche Fantasy-Kritikalität besser erfassen.

### Geklärte Architektur

Positional Criticality soll:

- nicht als feste Positionskonstante gespeichert werden;
- jährlich aus aktuellem Ligaformat und historischen Produktionskurven entstehen;
- FLEX-Nachfrage dynamisch berücksichtigen;
- Elite-Peaks und flache Mid-Tiers unterscheiden;
- auf Veränderungen der NFL-Leistungslandschaft reagieren.

Das Salary Cap bleibt endogen:

```text
Player Salaries
-> Top 120 Salaries
-> Salary Cap
```

### Noch offen

Noch nicht entschieden sind unter anderem:

- exakte Criticality-Funktion;
- Mehrjahresgewichtung;
- Verbindung von absoluter Performance und relativer Criticality;
- Form der Salary-Kurve;
- konkrete Dollar-Abbildung.

---

## 5. Wie die drei Systeme zusammenwirken

Die größte Designwirkung entsteht nicht aus einer einzelnen Regel.

Sie entsteht aus dem Zusammenspiel:

```text
heutige Spielerqualität
+
heutiges Salary
+
zukünftige Salaryentwicklung
+
Rookie-Contract-Surplus
+
Cut-/Dead-Cap-Kosten
+
Persistenz von Verpflichtungen
+
Rookie Picks
+
Playoffzugang
+
Trade-Liquidität
=
tatsächliche Teamstrategie
```

### Beispiel: junger Breakout

Ein junger Spieler kann:

- hohe Produktion liefern;
- noch auf einem günstigen Rookie Contract stehen;
- mehrere Jahre Surplus Value besitzen.

Damit ist er gleichzeitig:

- Win-Now-Spieler;
- langfristiger Building Block;
- wertvolles Trade Asset.

"Jung = Rebuild" wäre deshalb zu simpel.

### Beispiel: teurer Veteran

Ein Veteran kann:

- aktuell hohe Punkte liefern;
- viel Cap binden;
- wenig zukünftige Vertragskontrolle besitzen.

Für einen Finalisten kann er wertvoller sein als für ein eliminiertes Team.

Dadurch entsteht ein echter Markt zwischen Zeithorizonten.

### Beispiel: Dead Cap

Dead Cap kann einen schnellen Cut bestrafen.

Wenn Dead Cap aber am nächsten Salary Check vollständig verschwindet, erzeugt er eher kurzfristige Friktion als mehrjährige Cap Hell.

Ob das gewollt ist, hängt unmittelbar von der Team-Window-Entscheidung ab.

---

## 6. Kohärente Designpakete

Die Offseason-Diskussion sollte möglichst nicht aus 30 isolierten Schaltern bestehen.

Stattdessen sollten wenige komplette Pakete verglichen werden.

Die folgenden Pakete sind **Arbeitsrahmen, keine Beschlussvorlagen**.

### Paket A – Competitive Reload

**Ziel:** Möglichst viele Teams bleiben saisonal relevant; Teamumbauten sind schnell möglich.

Grundrichtung:

- 4/6 Playoffstruktur bleibt Teil der Identität;
- offene späte Trades bleiben;
- aktuelles dreijähriges Rookie-Contract-Konzept;
- Dead Cap bleibt auf einen Salary-Zyklus begrenzt;
- Performance Salary wird über dynamische Criticality verbessert;
- keine zusätzliche Mechanik wird nur eingeführt, um absichtlich mehrjährige Rebuilds zu erzwingen.

Was dieses Paket optimiert:

- hohe jährliche Relevanz;
- schnelle Turnarounds;
- In-Season-Management;
- Cap-Effizienz und Konsolidierung statt absichtlicher langer Schwäche.

Was es akzeptiert:

- klassische Dynasty-Rebuilds bleiben selten;
- Teamstrategien unterscheiden sich in der Offseason möglicherweise weniger stark.

### Paket B – Franchise Cycles

**Ziel:** Klare mehrjährige Win-Now- und Rebuild-Fenster sollen häufiger rational werden.

Dafür müsste die Liga zusätzliche Hebel prüfen, zum Beispiel:

- stärkere Zukunfts-Asset-Surpluses;
- persistentere Contract-/Cap-Verpflichtungen;
- eventuell strukturelle Änderungen an Wettbewerb oder Playoffzugang.

Wichtig:

Keine dieser Mechaniken ist aktuell beschlossen.

Was dieses Paket optimiert:

- langfristige Planung;
- strategisch deutlich verschiedene Teams;
- stärkere Konsequenzen für Roster-/Cap-Entscheidungen;
- höheres Franchise-Gefühl.

Was es akzeptiert:

- höhere Tanking-Anreize;
- längere schlechte Phasen;
- höhere Komplexität;
- größere Gefahr, dass eine kleine Liga in wenige starke und wenige schwache Teams zerfällt.

### Paket C – Controlled Hybrid

**Ziel:** Reload bleibt Standard, aber echter Rebuild wird in klar schlechten Ausgangslagen rational möglich.

Grundrichtung:

- breite Playoffrelevanz grundsätzlich erhalten;
- günstige Rookie-/Young-Player-Verträge als echten Zukunftsvorteil nutzen;
- Salary Criticality soll ineffiziente teure Mittelklasse reduzieren;
- nur begrenzte zusätzliche Persistenz oder Zukunftsprämie, falls empirisch nötig;
- Rebuild soll aus einer schlechten Roster-/Cap-/Asset-Kombination entstehen, nicht aus einer künstlichen Pflichtrotation.

Was dieses Paket optimiert:

- saisonale Relevanz plus strategische Tiefe;
- unterschiedliche Wege ohne regelmäßige absichtliche Bedeutungslosigkeit.

Was es akzeptiert:

- schwieriger zu kalibrieren;
- weniger klare Teamlabels;
- Gefahr eines zu milden Systems, wenn zukünftige Assets nicht genügend Differenz erzeugen.

---

## 7. Gemeinsame Bewertungsfragen für die Liga

Vor einer Entscheidung sollten alle Pakete mit denselben Fragen beurteilt werden:

1. Wie oft wollen wir echte Rebuilds sehen?
2. Wie lange darf ein schlecht geführtes Team realistisch brauchen, um wieder konkurrenzfähig zu sein?
3. Wie wichtig ist uns die Relevanz jedes Teams während der laufenden Saison?
4. Wie stark sollen Rookie Picks und günstige Rookie Contracts sein?
5. Wie stark sollen falsche Veteranen-/Salary-Entscheidungen in Folgejahre nachwirken?
6. Wie früh sollen sich Käufer und Verkäufer unterscheiden?
7. Wie viel Tanking-Risiko akzeptieren wir?
8. Wie viel zusätzliche Komplexität ist für mehr strategische Tiefe vertretbar?
9. Welche Mechaniken fühlen sich tatsächlich sinnvoll NFL-artig an und welche wären in einer 6-Team-Liga nur künstlich?
10. Welche Teile des aktuellen Ligaformats sind selbst verhandelbar und welche sollen als feste Identität bestehen bleiben?

---

## 8. Welche Evidenz noch fehlt

Vor einer finalen Offseason-Abstimmung sind weitere Analysen sinnvoll.

### Team-Window-Evidenz

- historische Playoff-Races;
- Stärke von #4/#5/#6 über die Saison;
- tatsächliche Käufer-/Verkäuferzeitpunkte;
- Geschwindigkeit realer Reloads.

### Contract-/Rookie-Evidenz

- historische Rookie-Klassen unter dem neuen Year-1-Modell;
- erwarteter Surplus Value guter Rookie Contracts;
- Folgen unterschiedlicher Contract-Persistenz.

### Salary-Evidenz

- formale Criticality-Funktion;
- Backtests 2024/2025;
- historische Cap-/Cut-Simulation;
- Robustheit bei veränderten Starter-/FLEX-Einstellungen.

**Externe Ligaformat-Abhängigkeit (noch kein Beschluss):** Der eigenständige [Regelvorschlag Kicker → fünfter FLEX ab 2027](../league-format/kicker-removal-proposal.md) würde die Positionsnachfrage verändern. Salary-/Criticality-Simulationen müssen bei einem späteren Ligabeschluss das tatsächlich dann gültige Starterformat neu einlesen und kalibrieren. Der Vorschlag ist keine vierte Salary-Designkomponente und wird derzeit nicht als beschlossen angenommen.

### Systemweite Simulation

Am Ende sollten nicht nur Einzelregeln, sondern komplette Pakete simuliert werden:

```text
Roster
+ Picks
+ Rookie Contracts
+ Performance Salary
+ Dead Cap
+ Playoffstruktur
+ Tradefreiheit
-> erwartbares Managerverhalten
```

---

## 9. Vorgeschlagener Offseason-Prozess

### Phase 1 – Ziele klären

Zuerst Teamfenster diskutieren:

- Reload-first?
- Rebuild-supportive?
- Hybrid?

Noch keine Detailformel abstimmen.

### Phase 2 – bestehende Detailpapiere prüfen

Danach:

- Rookie Salary / Dead Cap;
- Performance Salary / Criticality.

Prüfen, ob die Mechaniken zum gewünschten Teamfenster passen.

### Phase 3 – komplette Pakete vergleichen

Wenige kohärente Pakete definieren und mit identischen Kriterien bewerten.

### Phase 4 – Backtests und Simulation

Nur die ernsthaften Kandidaten quantitativ testen.

### Phase 5 – Ligabeschluss

Erst danach konkrete Regeln beschließen.

### Phase 6 – technische Umsetzung

Implementierung in App/Generator/Frontend ist ein separates Work Package und folgt dem beschlossenen fachlichen Modell.

---

## 10. Aktueller Gesamtstand

Bereits relativ weit geklärt:

- Rookie Year 1;
- Rookie Contract Year 2/3;
- Minimum Salary;
- Dead-Cap-Grundlogik;
- Performance-Salary-Problemstellung;
- dynamische statt statische Positional Criticality.

Noch fundamental offen:

- exakte Performance-/Criticality-Mathematik;
- gewünschte Team-Window-Ökonomie;
- ob echte Rebuilds überhaupt ein explizites Designziel werden;
- ob dafür zusätzliche persistente Mechaniken nötig sind;
- welche vollständige Kombination die Liga in der Offseason bevorzugt.

Die wichtigste Reihenfolge lautet deshalb:

> **Zuerst entscheiden, welches strategische Verhalten die Liga ermöglichen soll. Danach die Mechaniken darauf kalibrieren.**

Nicht umgekehrt.


---

## 11. Forschungsempfehlung Dezember 2026 (Diskussionsentwurf, nicht beschlossen)

**Aktueller Stand 24.12.2026 nach Roberts Review.** Die gemeinsame Regelspezifikation und Grenzen stehen in [CP8.5](benchmark/2026-12-23-cp8-5-gesamtbewertung-und-regelvorschlag.md), das verständliche [Liga-Papier](2026-12-23-liga-papier-salary-reform.md) ist die Grundlage für die spätere PDF. Issue #1344 ist der operative Handoff. Keine produktive Änderung oder Liga-Ratifizierung.

**Zielgewichtung für diesen Vorschlag (Robert, 24.12.):** Die sechs geschützten Ziele bestehen unverändert. Ein möglichst hoher und lang anhaltender Managementvorteil wie im heutigen System ist nicht das Ziel. Ein geringerer, weiterhin relevanter positiver Skill-Ertrag ist bewusst akzeptabel, wenn er vor allem gute Drafts, Entwicklung, Trades, langfristige Planung und wirtschaftliche Abwägungen honoriert, wöchentliche Waiver-Intensität weniger entscheidend wird und Konkurrenten Chancen behalten. Nicht Zufall oder Ergebnisgleichheit. Dauerhaft gute Manager dürfen weiterhin wiederholt Erfolg haben. Diese Ausarbeitung ist Roberts persönliche Reformpräferenz, keine semantische Änderung des Nordsterns und keine Zustimmung der anderen Manager.

**Bevorzugtes Reformpaket:** 50 optional belegbare reguläre Plätze plus fünf zusätzliche IR-Plätze, kein Taxi, volle Anrechnung aller gehaltenen Spieler, jährlich historisch berechnetes Veteranen-Salary mit Positionskritikalität (keine Ratings/Projektionen), sieben optionale Draftrunden, feste Rookie-Verträge 3/3/3/4/4/5/5 mit 65 % Fantasy-/35 % NFL-Draftsignal, 42er-Kurve bei unverändertem Maximum, Transfer bei Trade, Ende bei Cut und zeitlich begrenzter Rookie-Floor für Performance-Salary (CP8.18), Markt-Cap 0,9 × Summe der Top(20 × Teamzahl) aus dem gemeinsamen Markt / Teamzahl. Cut-Dead-Cap nach überstandenen Deadlines im aktuellen Team (50/30/15/5 %) bei freiwilligem Cut, bis einschließlich der nächsten Cap Deadline; mechanisch notwendige Commissioner-Auto-Cuts sind gebührenfrei; das neue Team zahlt das volle Salary. Zusätzlich bevorzugt Robert jetzt (statt Cut-only als Hauptvorschlag) die **Überzugsschuld als nachgelagerten Hard Cap**. Der idealerweise technisch blockierende Hard Cap lässt sich mit individuellem Salary in Sleeper nicht direkt durchsetzen; deshalb dürfen Transaktionen den Cap überschreiten, lösen aber wirtschaftliche Verpflichtungen aus. Wegtraden beseitigt bereits gebuchte Überzugsschuld nicht. CP8.12 `pen-D` ist die historische Höchststandsmethode; Robert bevorzugt seit 25.12. die Einzelbuchung jedes erneuten marginalen Überzugs zu 100 %, auch unterhalb früherer Peaks; Basis, Drafts, Repricing und Bundles noch spezifizieren. Keine rekursive Schuld, kein 110-%-Puffer, keine reine Saisonend-Umwandlung des Überzugs. An der Deadline vor Rookie Draft: Salaries plus fälliges Cut-Dead-Cap plus gebuchte Überzugsschuld ≤100 %; erst nach erfolgreicher Prüfung Reset und Tenure-Zählung. Bei Verfehlung zunächst jeweils sechstteuersten Spieler ohne neue Schuld cutten, bereits gebuchtes Dead Cap mitrechnen; im Extremfall Verlust des gesamten Kaders und danach regulärer Reset akzeptiert, konkrete Fallback-Reihenfolge siehe Nachtrag. Kein Ligabeschluss.

**Alternativen:** S0-50 als ernsthafte Minimalreform und A-50 mit gleichen neuen Salaries und Cut-Dead-Cap, aber freiem Überzug bis Deadline (CP8.11). Die Kadergröße ist der am besten belegte Hebel. CP8.14 (A-50 ohne Debt vs S0-50): Besitzvorteil Jahre 1–5 12,1 vs 13,8, Jahre 6–10 3,5 vs −0,8; Skill-Ertrag J6–10 12,0 vs 18,2, Kaderbindung 69 % vs 71 %. Der geringere Skill-Ertrag ist für Robert kein Ausschlussgrund. Die volle Reform ist wegen der zusätzlichen strategischen/wirtschaftlichen Qualität bevorzugt; keine belegte Gesamtüberlegenheit oder vollständig simuliertes Gesamtpaket. CP8.12 (A-45-Wochenpilot): kombinierter Aktivitäts-/Qualitätseffekt 10,8 mit vs 10,2 ohne Überzugsschuld; mittlerer saisonaler Höchstüberzug reiner Payroll 1,4 % vs 7,7 %. λ approximiert Folgekosten und die Wochenzustände werden nicht in die Mehrjahrespfade übernommen. Feste Rookie-Verträge sind im Kernel bereits enthalten; ihr isolierter Effekt auf Wechsel nicht nachgewiesen. Keine Titelprognose.

**Fünf Finanzachsen:** Seller Relief volles abgegebenes Gehalt bei Trade, 50–95 % Net Relief bei Cut vor etwaiger Überzugsbuchung; Buyer Burden volles Salary plus ggf. neue Überzugsschuld; Roster Capacity 50, volle Anrechnung, kein zusätzlich geschützter Taxi als Präferenz, IR-/Platzkonfiguration offen; ligaweite Schuld je Team und Zyklus = Cut-Dead-Cap plus separate Überzugsschuld, tatsächlich nicht integriert modelliert; zukünftige Rückzahlung = beide Lasten zählen an der nächsten Cap Deadline vor Reset, tatsächliche Folgekader/Stress-Sanierung noch offen. Keine erfundenen Käufer, Strafen oder Schulderlasse.

**Umsetzbarkeit:** Robert bestätigt die grundsätzliche Machbarkeit der automatisierten Berechnung, Anzeige und Deadline-Prüfung in der App. Keine laufenden Cap-bedingten Rollbacks erlaubter Moves. Noch zu verifizieren: tatsächliches Sleeper-Setup, reproduzierbarer Transaktionsledger, Korrekturen und Hard-Failure-Verfahren. Diese Umsetzung ist noch nicht gebaut oder geprüft.

**Ablauf:** Erst Modell, dann Start getrennt gemeinsam entscheiden. Robert bevorzugt 2027 S0 mit 50 Plätzen, 2028 volle Reform nach Freigabe. Gehaltsliste, Shadow-Cap und laufende Rookie-Jahrgänge vor dem Rookie Draft 2027 transparent machen; keine rückwirkenden Strafen. CP8.6 ist eine statische 2027er Übergangsrechnung, keine 2028er Prognose. Offene Details/Evidenz in CP8.5 und aktueller Handoff in [#1344](https://github.com/Lolindhir/fantasy-app/issues/1344). Begrenzte integrierte Validierung und Kalibrierung, nicht erneute ergebnisoffene Grundlagenforschung. Die Rookie-Draft-Reihenfolge und Legacy-Anreize bleiben unverändert; alle sechs Manager entscheiden über die eigentliche Inkraftsetzung.



### Integrierte Nachprüfung CP8.15 (24.12.2026)

[Bericht und Kalibrierung](benchmark/2026-12-24-cp8-15-integrierte-validierung.md): Erster tatsächlich durchgängiger Woche→Deadline→Folgekader-Test (100 Hauptpfade + 15 Sensitivitäten). Das volle Modell erzielt den gewünschten wirtschaftlichen Druck und weiterhin positive Qualitätseffekte, jedoch mit zu hoher Modelllast: bei 100-%-Überzugsschuld Ø 31,9 gehaltene Spieler, 26,8 % der Rookies nach zwei Jahren im Draft-Team (S0-50: 48,8 Spieler und 85,2 %), 4/25 Pfade scheitern an einer Deadline. Bei drei dieser bereits erreichten Ledgerzustände überschreitet Schuld allein den Cap. Informierte freiwillige FA-Entscheidungen verbessern 100 % auf Ø 34,3 Spieler und 5/5 legale Basisläufe; bei 50 % Ø 35,3, höhere Payroll-Peaks und keine bessere Rookie-Bindung. Keine robuste Gesamtüberlegenheit, kein Titel-/Real-Manager-Forecast; die Aktivitätsrendite sinkt in der Hauptmatrix, die Claim-Zahl nicht (spätes Pen-Fenster nur 3 vollständige gepaarte Seeds). 100 % bleibt Referenz für den nachgelagerten Hard Cap, nicht bestätigt. Offene Abstimmung: gewünschte wirtschaftliche Härte und reale Entwicklungsplätze, Detailberechnung/Hard-Failure-Verfahren. Keine spontane Änderung an Faktor 0,9, Cut-Sätzen oder aktiven Regeln. Die nachfolgenden historischen Daten sind nicht als integriertes Gesamtpaket zu lesen.


### CP8.16 – Nachkalibrierung Entwicklungszeit und Cap (24.12.2026)

Robert bestätigt **50 als Obergrenze, nicht als Sollbelegung**; bezahlbare dreijährige Entwicklung insbesondere von Picks aus Runde 3–5 soll möglich sein, nicht garantiert/erzwungen. Keine zusätzliche Taxi-Schutzregel, keine Änderung des Nordsterns. [Forschungsbericht](benchmark/2026-12-24-cp8-16-rookie-entwicklung-und-cap-kalibrierung.md) dokumentiert 55/55 legale Zehnjahrespfade mit 0,9/0,95/1,0 (100-%-High-Water, Cut-Sätze unverändert) und S0-50, base/patient/mixed. Fixierung der neuen synthetischen Rookie-Staffel beim Eintritt; alter Archivbestand Proxy. Ende drittes Vertragsjahr (nicht CP8.15 „nach drei Jahren“ = Ende Jahr 4): 0,9 base/patient/mixed 57,5/92,6/91,4 % Runde 3–5; S0 base/patient 80,6/91,1 %. Bei 0,95 mixed 91,4 %, bei 1,0 mixed 92,2 %. Ø mixed-Kader 37,6/39,6/41,4, Deadline-Schuld 12,75/10,96/10,09 %; Cap-Cuts pro Liga/Jahr 45,94/42,36/39,94. 0,9 mixed 44,6 % nach Jahr 4 vs S0 patient 83,3 %, kontinuierliche aktive/erste Abgänge getrennt. 0,9 als bevorzugte Diskussionsreferenz, 0,95 kalibrierte Rückfalloption für hohe reale Übergangslast; keine Paket-/Parameteränderung ohne Entscheidung. S0-50 bleibt ernsthafte Alternative; Optionsgewicht ist synthetische Präferenz, keine neue Regel oder validierte reale Managerqualität. Keine vollständige Inseason-Tradesimulation, kein neuer Skill-/Aktivitätstest, kein Beweis optimaler Härte oder der Unmöglichkeit eines Schuld-Hard-Fail. Reale Shadow-Cap-/Übergangsprüfung, Ledger/Hard-Failure-/IR/Sleeper-Details und Ligavotum vor Einführung. Kein weiterer breiter Research-Zyklus für die Vorstellung erforderlich.


### CP8.17 – Historische, durch CP8.18 abgelöste Vertragsvariante

Robert präzisiert: drei Jahre Festpreis sind nicht nur Vorteil guter Drafts, sondern Übergang zur vollständigen Drei-Saisons-Performance-Historie, auch für Fantasy-undrafted Rookies (nicht jede Saison ist eine tatsächlich gespielte Saison). [Gezielter Vergleich](benchmark/2026-12-24-cp8-17-rookie-vertragslaufzeiten.md) (25/25 legale 10y-Pfade, fünf Seeds, 0,9 und CP8.16 mixed): 3/3/3/4/5 mit dreijährigem Festvertrag auch für Fantasy-undrafted ist die neue **Forschungsempfehlung zur Abstimmung**, noch kein geändertes Regelpaket. R4 J4 67,1 statt 44,3 %, R5 J5 51,1 statt 17,2 % durchgehend beim Draft-Team; moderate 3/3/3/4/4 R5 J5 29,4 %. 100/125/150/175/200 % soweit Vertrag läuft, kein Restart bei Cut/Trade oder späterem FA-Add. Frühere Performance-Preise bei ungedrafteten ab NFL-Jahr 2 (Kontrollvariante) dämpfen günstige Breakouts, reduzieren aber den Gesamt-Cut-/Schulden-Druck nicht. In der bevorzugten Variante sind starke ungedraftete Modellspieler im J3 median 1,66 statt 11,33 Mio. Performance-Shadow, R5 im J5 4,07 statt 12,03 Mio.; bewusst spürbarer, zeitlich endlicher Vorteil, potenzielle Konzentration nicht separat geprüft. Roster 38,63 vs 37,63, Cap-Cuts/Liga/Jahr 44,04 vs 45,94, Deadline-Schuld 12,47 vs 12,75 %. Kein Beweis tatsächlicher Draft-/FA-Marktdynamik oder realer Karriereverläufe; begrenzte synthetische Supply, unveränderte Profile. 0,9, volle Anrechnung, 50, Cut-/Penalty unverändert. **Historischer Stand:** durch die nachfolgende CP8.18-Entscheidung überholt, die Ergebnisse bleiben als historische Vergleichsbasis erhalten. Nordstern und Live-Regeln unverändert.


### CP8.18 – Bestätigung der Draft-/Floor-Details (25.12.2026)

**Roberts bestätigte Präferenz (25.12.2026, noch kein Ligabeschluss):** maximal sieben Rookie-Draftrunden (42 nominale Picks bei sechs Teams), jeder Pick darf freiwillig ausgelassen werden; kein Pickzwang, die ursprüngliche Pickposition und Draftreihenfolge bleiben maßgeblich. Die Fantasy-Draft-Gehaltskurve wird von 30 auf 42 Positionen gestreckt, bei unverändertem bisherigen Maximalwert; der NFL-Anteil und das allgemeine Minimum bleiben unverändert. Gedraftete Rookies erhalten je nach Runde 3/3/3/4/4/5/5 Jahre Festvertrag (65 % Fantasy-/35 % NFL-Draftposition); bei Trade bleibt der Vertrag erhalten, beim Cut endet er unwiderruflich. Danach gilt jährliches Performance-Salary, mindestens die ursprünglich für das jeweilige Vertragsjahr vorgesehene Rookie-Staffel, bis zum ursprünglichen Vertragsende. Fantasy-undrafted Rookies (auch ausgelassene/nicht gewählte Spieler) erhalten keinen Festvertrag, sondern sofort Performance-Salary mit NFL-draftbasiertem Floor (100 % NFL-Draftsignal, im Test drei Rookie-Jahre). Nach Ablauf der maßgeblichen Rookie-Phase entfällt der zusätzliche Rookie-Floor vollständig; das allgemeine erfahrungsabhängige Minimum bleibt bestehen. Staffel 100/125/150/175/200 % ist der getestete Vorschlag, nicht erneut separat bestätigt. Kein Neustart durch Cut, Claim oder Trade. Keine Neuberechnung beauftragt: CP8.18 simulierte die alte 30-Pick-Kurve und Pflichtpicks; die Ergebnisse sind nicht als Validierung der gestreckten Kurve oder freiwilliger Picks zu lesen. Exakte Kurvenform und Übergangsfälle vor Umsetzung spezifizieren.


### Abstimmungsprozess und konkrete Roster-Beispiele (25.12.2026)

[Gemeinsame Liga-Bilanz und Reformdiskussion](2026-12-25-liga-bilanz-und-reformdiskussion.md): Robert übernimmt Marcels Vorschlag, zunächst die sechs Manager offen nach Stärken und Verbesserungsbedarf zu fragen und danach die Reformthesen zu challengen. Parallel Hauptpapier und Anlagen vorbereiten; zentraler Bestandteil ist das Vorher-Nachher-Experiment aller sechs tatsächlichen Rosters mit transparentem Stichtag, vielen Spieler- und Transaktionsbeispielen, wirtschaftlichen Handlungsoptionen und Modellalternativen. Marcel kann den Entwurf vorab kritisch prüfen. Die Liga entscheidet zuerst über das Modell, anschließend über den Start. Keine aktive Regeländerung.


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


## Nachtrag 25.12.2026 – CP8.20 / Commissioner-Review

Die breite Forschungsphase ist beendet; die letzten gezielten Validierungen und die deutschsprachigen Diskussionsunterlagen sind im [CP8.20-Forschungsabschluss](benchmark/cp8_20/cp8_20_report.md) konsolidiert. Historische CP7–8.19-Varianten bleiben mit ihren ursprünglichen Annahmen dokumentiert. Maßgeblich für die **Reformpräferenz, nicht aktive Ligaregeln**, ist der jüngste Stand: 50 reguläre Plätze + 5 IR, kein Taxi; volle Salary-Anrechnung inklusive IR; A-T1-Performancepreis; sieben freiwillig nutzbare Runden, Fixlaufzeiten 3/3/3/4/4/5/5, Trade erhält Vertrag, Cut beendet ihn. Robert bestätigt zusätzlich die exakt horizontal auf 42 Picks gestreckte Fantasy-Kurve (3,5 % bis 0,3 % des Vorjahres-Caps, Exponent 3,5) und Gehaltsstaffel 100/125/150/175/200 % des Startpreises. Startbasis 65 % Fantasy-/35 % NFL-Draft-Preis; Fantasy-undrafted sofort Performance mit zeitlich befristetem NFL-Floor. Marktfaktor 0,9. Jede neue, selbst verursachte marginale zusätzliche Überziehung erzeugt Schuld; **nicht** das historische High-Water-Verfahren. Freiwillige Cut-Gebühr 50/30/15/5 % nach 0/1/2/3+ überstandenen Deadlines; Auto-Cut gebührenfrei, wiederholt sechsthöchster Spieler, bei Extremüberzug auch Verlust der verbleibenden fünf möglich. Vollständige gebuchte Schuld an Deadline, danach Reset. Permanenter hypothetischer Cut-Outlook.

Rechnungen: Main `45f541f317016b3e8b0e79173d1e54078c5bc7b3`, 25.12.2026/W15, 206 reale gehaltene Spieler und 894 Marktpreise. Primäre 2027-Stichprobe: Cap 454,257 Mio., 38 hypothetische Auto-Cuts ohne historische Schuld, Dennis +33,242 Mio. Space; Übergangsvarianten separat. Keine 2028-Prognose. Noch nicht endgültig festgelegt: Anwendung auf Altjahrgänge (historische Cuts/Grid), genaue Fallback-Reihenfolge und technisch-operative Stichtage. Die vollständige Reform frühestens 2028; bevorzugt 2027 Kadererweiterung bei heutigem Salary. Entscheidung über Modell und Zeitpunkt getrennt; zuerst Marcel-Review, danach sechs Manager. Kein Merge oder produktiver Regelwechsel ohne Freigabe.
