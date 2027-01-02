# Salary- und Dead-Cap-Konzept

> **Aktualitätsvermerk 02.01.2027:** Die [Franchise-Tag-/Vertrags-Erweiterung](#konzeptstand-02012027--franchise-tag-und-einheitlicher-vertragslebenszyklus) und der heutige FA-Draft-/Saison-Tenure-Konzeptstand in [Issue #1344](https://github.com/Lolindhir/fantasy-app/issues/1344) ergänzen CP8.22 und ersetzen widersprechende ältere Vertrags-/Tenure-Varianten. Keine aktive Ligaregel.

> **Aktualitätsvermerk 26.12.2026 (CP8.22, Roberts bestätigte neue Hauptvariante; keine Ligaregel):** Maximaler Rookie-Startpreis 2,0 % des **Vorjahres-Caps** (Performance-Top150 / sechs, Faktor 1,0); 42er Potenzkurve Exponent 3,5, Ende 0,30 %, undrafted 0,25 %, 65/35. Vertragsdauer 3/3/3/4/4/5/5, Staffel 100/125/150/175/200 %, bei Trade bleibt Festvertrag, Cut beendet ihn. Fantasy-undrafted bzw. nach Cut Performance-Preis mindestens noch gültiger Rookie-Floor, danach normale Performance. Festverträge beeinflussen den ligaweiten Cap nicht direkt. Allgemeines Minimum getrennt; bei beidseitig undrafted ohne Performance günstiger als etablierter P=0-FA (J4) bleiben, sinkender Cap/Anker-Schutz noch offen. CP8.20-Cut-/Schuldregeln unverändert. Frühere 3,5-%-, Floor- und Garantievarianten bleiben historische Konzepte. [Aktueller Forschungsstand](../benchmark/cp8_22/README.md).


> **Status:** Diskussionsentwurf – noch keine beschlossene Ligaregel
>
> Dieses Dokument hält den aktuellen Stand der Diskussion fest und soll als gemeinsames Konzeptpapier für die Liga dienen. Es ist bewusst menschenlesbar formuliert und wird bei materiellen Änderungen der Idee fortgeschrieben.

> **Aktualitätsvermerk 24.12.2026 (Issue #1344):** Die nachfolgenden ursprünglichen Konzeptdetails dokumentieren auch frühere, inzwischen für das bevorzugte Reformpaket abgelöste Varianten. Für die aktuelle Paketbewertung gilt [CP8.5, §§3.3–3.5](../benchmark/2026-12-23-cp8-5-gesamtbewertung-und-regelvorschlag.md) in Verbindung mit [Synthese §11](../league-economy-redesign-options.md#11-forschungsempfehlung-dezember-2026-diskussionsentwurf-nicht-beschlossen). Die 65/35-Draftkurve und feste 100/125/150-%-Staffel bleiben Grundlage; Vertragsrest läuft auch nach Cut oder Trade weiter, keine neue dreijährige Laufzeit. Beim Cut bleibt der 50/30/15/5-%-Anteil (0/1/2/3+ überstandene Cap Deadlines im aktuellen Team) bis zur bestandenen nächsten Cap Deadline beim bisherigen Team; beim Käufer gilt **volles Salary**, kein Retained-Salary-Rabatt. Der neue bevorzugte nachgelagerte Hard Cap führt separat Überzugsschuld; CP8.12-Höchststandsregel ist Referenz, Detailformel noch offen. Die untenstehenden alten Retained-Salary-, Saison-Tenure- und Reset-Beispiele sind historische Konzeptvarianten und gelten nicht für das neue Vorschlagspaket. Keine Änderung einer aktiven Regel.

## Konzeptstand 02.01.2027 – Franchise Tag und einheitlicher Vertragslebenszyklus

**Status:** Roberts bestätigte Reformpräferenz zur Diskussion mit der Liga, nicht ratifiziert, nicht implementiert und noch nicht empirisch kalibriert. Ergänzt CP8.22 und die [FA-Draft-/Saison-Tenure-Erweiterung vom 02.01.2027 in Issue #1344](https://github.com/Lolindhir/fantasy-app/issues/1344); ältere Beispiele bleiben historische Evidenz.

### Gemeinsame Vertragsbasis

- Jeder Spieler hat einen jährlich ermittelten, vertragsunabhängigen Performance Salary, eine managerbezogene Saison-Tenure und ein tatsächlich cap-wirksames Actual Salary. Vertragstypen: Performance, Rookie, Free Agent (FA-Draft-Festvertrag) und Franchise. Der ligaweite Cap entsteht weiterhin aus der Summe der höchsten 150 reinen Performance Salaries / sechs Teams × 1,0 (allgemein 25 × Teamzahl); kein Spezialvertrag, Floor oder Franchise-Rabatt beeinflusst diese Basis. Alle gehaltenen Spieler zählen mit ihrem Actual Salary.
- Spezialverträge sind exklusiv, nicht stapelbar. Bei Ende oder Auflösung eines Spezialvertrags erfolgt der Rückgang in den regulären Performance-Vertrag (allgemeine Mindest-/Floor-Regeln separat). Ein beendeter Spezialvertrag wird niemals reaktiviert. Ein neuer Spezialvertrag erfordert einen neuen gültigen Auslöser (z. B. FA Draft oder erneutes Franchise Tag); Konvertierung Rookie/FA → Franchise beendet den vorherigen Vertrag zuerst unwiderruflich. Normale Trades erhalten Rookie-/FA-Festverträge samt Restlaufzeit und setzen die managerbezogene Tenure zurück; Cut beendet diese Verträge. Franchise ist die nachstehende Ausnahme.
- Die heutige FA-Reform verwendet das volle Performance Salary als Bemessungsgrundlage für freiwillige Cut-Kosten und vollständig absolvierte Saisons statt überstandener Cap Deadlines als Tenure-Einheit; Detailstichtag und FA-Vertragsjahr ohne Tenure-Gutschrift siehe Issue #1344. Diese neuere Präferenz ersetzt die älteren Tenure-Varianten unten.

### Franchise Contract

Je Manager optional genau ein Franchise Tag für einen eigenen, in Sleeper gehaltenen Spieler; alle Spieler außer Rookies in ihrer ersten Saison sind zulässig, auch Spieler mit laufendem Rookie- oder FA-Vertrag. Keine automatische Laufzeitgrenze. Actual Salary = 50 % des jährlich neu bestimmten Performance Salary, kein Festschreiben eines historischen Preises. Bei Konvertierung wird nicht der alte Festpreis halbiert. Ein heute sehr billiger Rookie kann somit sogar teurer werden; dafür baut der Manager früh die Franchise-Tenure auf.

Zwei getrennte Zeitachsen:

| Franchise-Jahr | Actual Salary / Performance Salary | Neue Franchise Debt / Performance Salary | Freiwilliger Cut / Performance Salary |
| --- | ---: | ---: | ---: |
| 1 | 50 % | 50 % | 50 % |
| 2 | 50 % | 30 % | 50 % |
| 3 | 50 % | 15 % | 50 % |
| 4+ | 50 % | 5 % | 50 % |

Die Cut-Basis folgt der jüngsten allgemeinen Regel (50 % des vollen Performance Salary = 100 % des halbierten Franchise Salary; nicht 50 % des halbierten Salary). Diese Auslegung folgt Roberts ursprünglicher Gleichsetzung und dem aktuellen FA-Konzept. Die reguläre Dead-Cap-Tenure wird bei verbindlicher Vergabe und Ende auf null gesetzt, während der aktiven Franchise-Bindung nicht angerechnet; nach Ende startet die normale Saison-Anrechnung neu. Historische tatsächliche Teamzugehörigkeit bleibt davon getrennt.

Die Franchise Debt wächst jährlich um den jeweiligen Prozentsatz des vollen Performance Salary. Bereits gebuchte Beträge bleiben erhalten, auch wenn Performance sinkt; 5 % ab Jahr vier begrenzen die jährliche Zunahme, nicht den kumulierten Gesamtbetrag. Solange das Tag aktiv ist, bleibt die kumulierte Debt latent und belastet den laufenden Cap nicht. Bei Vertragsauflösung wird sie in voller historisch gebuchter Höhe als separate fällige Verpflichtung des bisherigen Managers wie Dead Cap zur nächsten Cap Deadline berücksichtigt. Keine Übertragung an den Käufer, kein Erlass bei niedrigem aktuellem Salary, keine neue frei erfundene Ratenregel. Freiwilliger Cut erzeugt zusätzlich den oben genannten Cut-Dead-Cap; Trade dagegen keine Cut-Gebühr.

### Offseason, Buchung und Vollzug

- Vom Ende der Liga-Saison bis vor der Cap Deadline ist die Auswahl frei veränderbar (einschließlich Verzicht). Die Planungswahl ist unverbindlich; keine Buchung, kein vorzeitiger Vertragsverlust, kein Tenure-Reset allein durch Vorschau. Erst die endgültige Wahl unmittelbar vor bzw. im verbindlichen Deadline-Ablauf wird wirksam, vor der Cap-Prüfung. Bei identischem bisherigen Spieler und fortbestehender ununterbrochener Bindung läuft der Zyklus unverändert weiter; ein tatsächlich beendeter Vertrag kann nicht durch Wiederwahl rückwirkend wiederhergestellt werden.
- Einmal je verbindlichem Franchise-Jahr an der Cap Deadline buchen, auch im ersten Jahr; bei Fortführung nächste Stufe, bei neuem Tag Jahr 1. Keine zusätzliche Buchung beim vorläufigen Vergeben. Bei Wechsel/Entfernung alte bis dahin gebuchte Debt für dieselbe bevorstehende Deadline fällig stellen, reguläres Salary wiederherstellen (kein alter Spezialvertrag); ggf. neues Tag mit eigener Jahr-1-Debt beginnen. Dieselbe Debt darf nicht zweimal fällig oder gebucht werden. Reihenfolge von Festlegung, Repricing, Cap-Prüfung und Settlement technisch atomar und reproduzierbar spezifizieren; bereits fällige alte Schulden werden nicht durch einen neuen Tag erlassen.
- Während der Saison keine frei wählbare Verschiebung. Trade oder freiwilliger Cut beendet das Franchise Tag automatisch, stellt die latente Debt beim abgebenden Manager zur nächsten Deadline fällig; neuer Manager erhält reguläres Performance Salary. Kein automatischer Neu-Tag in der Saison. NFL-Retirement, Verletzung, Teamlosigkeit und andere NFL-Statusänderungen sind keine Vertragsereignisse: maßgeblich ist Sleeper-Rosterzugehörigkeit, Salary folgt dem allgemeinen Bewertungsmodell.
- Verbindlicher Franchise-Spieler ist von der Auto-Cut-Auswahl ausgeschlossen, selbst wenn er durch das halbierte Salary der sechstteuerste Spieler wäre. Er zählt weiterhin voll in die Rostergrenze und mit Actual Salary in die Cap-Prüfung. Die normale Auto-Cut-Reihenfolge unter Wahrung dieses Schutzes und die Behandlung der Extremfälle, in denen nach allen zulässigen Cuts noch eine Unterdeckung besteht, müssen vor Implementierung geklärt werden; kein stiller Erlass, keine erfundene Ausnahme vom Schutz. Bestehende gebührenfreie Auto-Cut-Regel für andere Spieler bleibt erhalten.
- Anzeige in der Offseason/Kaderkonsolidierung als Franchise-Tag-Planung: bisheriger/final geplanter Spieler, Vertragsjahr, Performance/Actual Salary, jährliche neue und kumulierte latente Debt, bei Wechsel fällige Debt, reguläre Cut-Kosten, Deadline-Outlook inkl. Schutz. Keine UI- oder Runtime-Implementierung mit diesem Entwurf.

### Beispiel und Validierungsgates

Hypothetischer Performance-Verlauf 10 / 20 / 40 / 60 / 60 Mio.: frühes Tag → Actual Salary 5 / 10 / 20 / 30 / 30, jährliche Debt 5 / 6 / 6 / 3 / 3, insgesamt 23 Mio. Debt bei 95 Mio. nomineller Ersparnis. Tag erst in Jahr 4 → 60 Mio. Ersparnis und 48 Mio. Debt (30 + 18). Ohne Cuts und bisherige Spezialverträge: Netto-Lebenszyklusvorteil 72 vs. 12 Mio. bei vollständiger späterer Abrechnung. Frühes Erkennen wird belohnt, bindet aber den einzigen Slot; kein realer Salary-Forecast.

Der Zweck ist langfristige Franchise-Identität, Talentidentifikation und bewusstes Championship-Window-Management. Gegenprüfung am geschützten Nordstern: dauerhafte 50-%-Rabatte und Auto-Cut-Schutz können starke Kader zementieren oder den FA-Markt verknappen; latente Schuld kann trotz fallender Rate für manche Teams untragbar werden. Strategische Freiheit und Managementreward stehen gegen Chancengleichheit, wirtschaftliche Gegenkräfte und Vollzugsaufwand. Vor Ligabeschluss gezielt gemeinsam mit der FA-Reform prüfen (keine neue breite Grundlagenforschung): alle sechs Ziele, fünf Finanzachsen (Seller Relief, Buyer Burden, Roster Capacity, League Debt, Repayment Feasibility), insbesondere Debt-Fälligkeit/Extremfall, Marktliquidität, Talentkonzentration und frühes Tagging vs. Win-now. Keine dieser Achsen neu modelliert; Käufer, tatsächliche Angebote, Kaderkapazität, Schuldtragfähigkeit, Operatoraufwand und spätere Preise nicht beobachtet/modelliert. Offene Details sind Rundung bzw. Umgang mit Mindest-/Rookie-Floors (unveränderte separate Mechanik), präziser Deadline-/Trade-/Cut-Buchungsablauf, Schutzreihenfolge und Hard-Failure. Kein Backtest, kein neuer Ligabeschluss und keine App-Aktivierung.

## Ziel

Das Salary-System und ein mögliches Dead-Cap-System sollen sich wie ein zusammenhängendes Vertragsmodell anfühlen.

Die Grundidee:

- ein Spieler besitzt innerhalb eines Salary-Zyklus ein festes aktuelles Salary;
- bei einem Cut verschwindet dieses Salary nicht vollständig;
- ein Teil des Salaries bleibt als Dead Cap beim abgebenden Team;
- der verbleibende Teil wird zum Salary, das ein neues Team für den Spieler übernehmen würde;
- beim nächsten regulären Salary Check beginnt ein neuer Salary-Zyklus.

Dead Cap ist damit nicht nur eine abstrakte Cut-Strafe, sondern kann als **weiterbezahlter Anteil eines bestehenden Spielervertrags** verstanden werden.

---

## 1. Gemeinsamer Drei-Jahres-Horizont

Sowohl das Salary-Modell als auch die vorgeschlagene Dead-Cap-Logik orientieren sich an einem Drei-Jahres-Horizont.

### Veteranen-Salary

Das Salary eines etablierten Spielers berechnet sich aus den Ergebnissen seiner letzten drei abgeschlossenen Saisons.

### Rookie Year 1: Draft-basiertes Salary als geklärte Konzeptentscheidung

Bei einem Rookie existiert noch keine abgeschlossene NFL-Leistungshistorie. Sein Year-1-Salary wird deshalb vollständig aus zwei Draft-Signalen abgeleitet:

- seiner Draft Position im Rookie Draft unserer Fantasy-Liga;
- seiner realen NFL Draft Position, bereinigt auf den für Fantasy relevanten QB/RB/WR/TE-Pool.

Der Fantasy-Draft ist das primäre ligainterne Marktsignal. Der NFL Draft bleibt ein starkes externes Korrektiv.

Die Gewichtung lautet:

```text
Year1Pct
= 65 % × FantasyDraftPct
+ 35 % × NflDraftPct
```

Das resultierende Year-1-Salary wird aus dem maßgeblichen Vorjahres-Salary-Cap berechnet:

```text
Year1Salary
= Vorjahres-Salary-Cap × Year1Pct
```

Anschließend wird nach der allgemeinen Salary-Rundungsregel auf volle Dollar kaufmännisch gerundet.

#### Kurve je Draft-Signal

Für einen regulär gedrafteten Spieler wird jedes der beiden Draft-Signale mit derselben fallenden Kurve bewertet:

```text
DraftPct(r, N)
= 0,30 %
+ (3,50 % - 0,30 %)
  × (1 - (r - 1) / (N - 1))^3,5
```

Dabei gilt:

- `r` = Rang des Spielers im jeweiligen Draft-Pool;
- `N` = konkrete Größe dieses Draft-Pools;
- Rang 1 ergibt **3,50 %**;
- der letzte reguläre Rang ergibt **0,30 %**;
- der Exponent **3,5** sorgt dafür, dass frühes Draft Capital deutlich stärker differenziert wird als spätes Draft Capital.

Ist ein Spieler in einem der beiden Signale **undrafted**, erhält genau diese Komponente **0,25 %**.

Damit kann ein Spieler beispielsweise in der Fantasy-Liga undrafted sein, aber über hohes reales NFL Draft Capital weiterhin ein relevantes Year-1-Salary erhalten. Die 65/35-Gewichtung dämpft diesen Effekt bewusst, verhindert ihn aber nicht künstlich.

#### Dynamische Fantasy-Draft-Poolgröße

`N_Fantasy` entspricht der konkreten Größe des jeweiligen Rookie Drafts.

Für 2026 gilt:

```text
N_Fantasy = 30
```

Die Regel ist nicht dauerhaft auf 30 festgeschrieben. Ändert sich künftig die Zahl der regulären Rookie-Draft-Slots, ändert sich auch `N_Fantasy`.

#### Dynamische NFL-Draft-Poolgröße

Für das NFL-Signal werden ausschließlich im realen NFL Draft ausgewählte Spieler der Positionen

- QB,
- RB,
- WR,
- TE

berücksichtigt.

Diese Spieler werden nach ihrem echten NFL Overall Pick sortiert und innerhalb dieses gefilterten Pools neu durchnummeriert. Die Salary-Kurve verwendet diesen **bereinigten NFL-Rang**, nicht unmittelbar den rohen NFL Overall Pick.

`N_NFL` ist deshalb die konkrete Zahl der in diesem NFL Draft ausgewählten QB/RB/WR/TE.

Für 2026 enthält der kanonische NFL Draft **80** solche Spieler:

```text
N_NFL = 80
```

Die Zahl 80 ist keine dauerhafte Konstante. Für jedes Draftjahr wird `N_NFL` aus dem realen Draft dieses Jahres neu bestimmt.

#### Verhältnis zum Year-1-Minimum

Das Draft-basierte Year-1-Modell liefert bereits das **vollständige Year-1-Salary inklusive des garantierten Year-1-Minimums**.

Das allgemeine Year-1-Minimum von **0,25 % des maßgeblichen Vorjahres-Salary-Caps** wird deshalb nicht noch einmal addiert.

Das ist notwendig, damit insbesondere gilt:

```text
Fantasy undrafted = 0,25 %
NFL undrafted     = 0,25 %

65 % × 0,25 % + 35 % × 0,25 %
= 0,25 %
```

Ein in beiden Signalen undrafted Rookie landet damit exakt beim garantierten Year-1-Minimum und nicht künstlich bei einem doppelten Base Salary.

### Rookie Contract: Year 1 bis Year 3 als geklärte Konzeptentscheidung

Das in Year 1 berechnete Draft-Salary bildet den **festen Dollar-Ausgangswert des dreijährigen Rookie Contracts**.

Die Contract-Eskalation lautet:

```text
Year 1 = 100 % × Year1Salary
Year 2 = 125 % × Year1Salary
Year 3 = 150 % × Year1Salary
```

Die Steigerungen sind ausdrücklich **nicht kumulativ**. Year 3 wird also nicht aus dem bereits erhöhten Year-2-Salary berechnet, sondern immer wieder aus demselben festen Year-1-Dollarvertrag.

Beispiel:

```text
Year 1: $10,0 Mio.
Year 2: $12,5 Mio.
Year 3: $15,0 Mio.
```

Damit gilt als direkte rechnerische Folge für den dreijährigen Rookie Contract:

```text
Gesamtkosten Year 1–3
= 3,75 × Year1Salary
```

Year 2 und Year 3 werden **nicht** anhand eines späteren Salary Caps, neuer Draftwerte oder der bis dahin erzielten NFL-Performance neu bepreist. Die festgelegten Faktoren 1,25 und 1,50 beziehen sich ausschließlich auf den bei Vertragsbeginn bestimmten Year-1-Dollarwert.

Die bereits bestehende allgemeine Minimum-Salary-Regel bleibt davon unberührt und weiterhin als ligaweite Untergrenze gültig; diese Contract-Regel verändert ausschließlich die Berechnungsbasis der Rookie-Salary-Eskalation.

### Übergang zum Performance-Salary ab Year 4

Der Rookie Contract endet nach Year 3.

Zu Beginn von **Year 4** liegen drei abgeschlossene NFL-Saisons vor. Ab diesem Zeitpunkt entfällt die Draft-/Rookie-Contract-Logik vollständig und das Salary wird erstmals nach dem normalen Drei-Saison-Performance-Modell aus den drei abgeschlossenen Seasons Year 1 bis Year 3 berechnet.

Damit gilt strukturell:

- **Year 1:** Draft-basiertes Rookie-Salary;
- **Year 2:** 125 % des festen Year-1-Salary;
- **Year 3:** 150 % des festen Year-1-Salary;
- **ab Year 4:** normales Performance-Salary aus drei abgeschlossenen NFL-Saisons.


---

## 2. Team Tenure für Dead Cap: geklärte Konzeptentscheidung

Die Dead-Cap-Höhe richtet sich nach der **ununterbrochenen Teamzugehörigkeit in League Seasons**.

Die Tenure wird bewusst einfach berechnet:

```text
Team Tenure
= aktuelle League Season − Acquisition Season
```

Dabei ist die `Acquisition Season` die League Season, in der die **aktuelle ununterbrochene Zugehörigkeit** zu diesem Fantasy-Team begonnen hat.

Die Staffel lautet:

| Team Tenure | Dead Cap beim Cut |
| ---: | ---: |
| 0 | 50 % |
| 1 | 30 % |
| 2 | 15 % |
| 3 oder mehr | 5 % |

### Beispiele

Ein Spieler wird in **Week 1 der Saison 2026** aufgenommen:

- in League Season 2026: Tenure **0**
- in League Season 2027: Tenure **1**
- in League Season 2028: Tenure **2**
- ab League Season 2029: Tenure **3+**

Ein Spieler wird erst in **Week 16 der Saison 2026** aufgenommen. Für die Dead-Cap-Staffel gilt trotzdem dieselbe Season-Logik:

- in League Season 2026: Tenure **0**
- in League Season 2027: Tenure **1**

Es wird bewusst **nicht** nach gehaltenen Wochen oder Spielen unterschieden.

### Offseason-Aufnahmen

Wird ein Spieler in der Offseason der League Season 2027 vor der Cap Deadline aufgenommen, gilt:

```text
2027 − 2027 = 0
```

Das bloße Passieren der Cap Deadline innerhalb derselben League Season erzeugt deshalb kein zusätzliches Tenure-Jahr.

### Unterbrechung und Re-Acquisition

Ein Cut oder Teamwechsel beendet die bisherige ununterbrochene Zugehörigkeit.

Kehrt der Spieler später zum selben Team zurück, beginnt eine neue Acquisition Season. Die frühere Teamhistorie wird für die Dead-Cap-Staffel nicht weitergezählt.

Damit misst die Staffel bewusst keine exakte Vertragsdauer in Tagen, sondern grobe Dynasty-Teamzugehörigkeit über aufeinanderfolgende League Seasons.

---

## 3. Dead Cap als Retained Salary

Der zentrale Konzeptgedanke lautet:

> **Dead Cap ist der Anteil des aktuellen Salaries, den ein früheres Team nach einem Cut bis zum nächsten Salary Check weiterbezahlt.**

Beispiel:

Ein Spieler besitzt ein aktuelles Salary von **20**.

Team A hat ihn noch keine abgeschlossene Saison gehalten und cuttet ihn deshalb mit **50 % Dead Cap**.

Dann gilt:

- Team A behält **10 Dead Cap**;
- der Spieler besitzt danach für ein neu aufnehmendes Team ein Salary von **10**;
- die gesamte ligaweite Salary-Belastung dieses Spielers bleibt **20**.

Das neue Team übernimmt also nur den noch nicht von früheren Teams getragenen Anteil des laufenden Vertrags.

---

## 4. Konzeptinvariante

Solange das für den Spieler geltende erfahrungsabhängige Minimum Salary nicht greift, gilt innerhalb eines laufenden Salary-Zyklus:

```text
aktuelles Salary des Spielers
+ Summe aller noch aktiven Dead-Cap-Anteile früherer Teams
= Salary des Spielers beim letzten Salary Check
```

Beispiel:

```text
Salary beim Salary Check: 20

Team A Dead Cap:       10
aktuelles Salary:      10
-------------------------
Gesamt:                20
```

Diese Invariante folgt aus der Retained-Salary-Logik und der vollständigen Salary-Reduktion: Kein Salary entsteht künstlich oder verschwindet. Der bestehende Vertrag wird lediglich zwischen dem aktuellen und früheren Teams verteilt.

**Ausnahme:** Würde die vollständige Salary-Reduktion das aktive Salary unter das für diesen Salary-Zyklus und den Spieler geltende erfahrungsabhängige Minimum Salary drücken, bleibt das aktive Salary auf diesem Floor. Der Dead Cap wird dadurch nicht nachträglich gekürzt. In diesem Floor-Fall darf die Summe aus aktivem Salary und Dead Caps deshalb oberhalb des ursprünglichen Salaries liegen.

---

## 5. Laufzeit des Dead Caps: geklärte Konzeptentscheidung

Dead Cap gilt ausschließlich innerhalb des Salary-Zyklus, in dem der jeweilige Cut stattfindet.

> **Die reguläre Salary-Überprüfung / Cap Deadline beendet den bisherigen Salary-Zyklus und resettet sämtliche bis dahin aktiven Dead-Cap-Anteile.**

Am Stichtag:

1. werden alle Dead-Cap-Anteile des alten Salary-Zyklus vollständig aufgelöst;
2. endet der bisherige aktive Salary-Anteil des Spielers;
3. wird das neue Salary anhand der dann geltenden Salary-Berechnung neu bestimmt;
4. beginnt ein neuer Salary-Zyklus ohne finanzielle Altlasten aus dem vorherigen Zyklus.

Dead Cap wird damit **nicht über mehrere Salary-Jahre fortgeschrieben**.

Die Salary-Überprüfung / Cap Deadline ist also nicht nur ein neuer Bewertungszeitpunkt für den Spieler, sondern zugleich ein harter Vertrags- und Dead-Cap-Reset.

---

## 6. Beispiel eines normalen Cuts

Ausgangslage:

- aktuelles Salary: **40**
- Spieler seit einer abgeschlossenen Saison beim Team
- Dead-Cap-Satz: **30 %**

Berechnung:

```text
40 × 30 % = 12 Dead Cap
```

Nach dem Cut:

- altes Team: **12 Dead Cap**
- Salary für ein neu aufnehmendes Team: **28**
- gesamte Salary-Belastung: weiterhin **40**

---

## 7. Beispiel eines langjährig gehaltenen Spielers

Ausgangslage:

- aktuelles Salary: **40**
- Spieler seit mindestens drei abgeschlossenen, ununterbrochenen Saisons beim Team
- Dead-Cap-Satz: **5 %**

Berechnung:

```text
40 × 5 % = 2 Dead Cap
```

Nach dem Cut:

- altes Team: **2 Dead Cap**
- Salary für ein neu aufnehmendes Team: **38**
- gesamte Salary-Belastung: weiterhin **40**

Ein langfristig gehaltener Vertrag lässt sich damit wesentlich sauberer beenden als ein kurzfristig aufgenommener Spieler.

---

## 8. Repeated Cuts: geklärte Konzeptentscheidung

Mehrere Cuts desselben Spielers innerhalb eines Salary-Zyklus sind **erlaubt**.

Jeder einzelne Cut erzeugt einen eigenen Dead-Cap-/Retained-Salary-Anteil. Dieser Anteil wird immer aus dem **zu diesem Zeitpunkt aktiven Salary** des Spielers berechnet.

Dadurch kann das aktive Salary eines Spielers nach mehreren Cuts weiter sinken. Das ist kein Salary-Verlust: Frühere Teams tragen die Differenz weiterhin als Dead Cap.

### Beispiel mit mehreren Teams

Ausgangslage:

- Salary beim Salary Check: **20**

Team A cuttet bei 0 abgeschlossenen Saisons:

- Team A übernimmt **10 Dead Cap**;
- aktives Salary sinkt auf **10**.

Team B nimmt den Spieler für 10 auf und cuttet ebenfalls bei 0 abgeschlossenen Saisons:

- Team B übernimmt zusätzlich **5 Dead Cap**;
- aktives Salary sinkt auf **5**.

Danach gilt:

```text
Team A Dead Cap: 10
Team B Dead Cap:  5
aktives Salary:   5
-------------------
Gesamt:           20
```

Die ursprüngliche Salary-Belastung bleibt vollständig erhalten. Sie wird lediglich auf mehrere Teams und den aktuellen Vertrag verteilt.

### Dasselbe Team kann mehrere Dead-Cap-Anteile besitzen

Auch eine spätere Wiederaufnahme durch dasselbe Team setzt diese Logik nicht zurück.

Beispiel:

- Salary beim Salary Check: **20**
- Team A cuttet den Spieler bei 50 % → **10 Dead Cap**, **10 aktives Salary**
- Team A nimmt ihn später für 10 wieder auf
- Team A cuttet ihn erneut bei 50 % des nun aktiven Salaries → weitere **5 Dead Cap**, **5 aktives Salary**

Team A trägt danach für denselben Spieler zwei getrennte Dead-Cap-Anteile:

```text
Team A Dead Cap aus Cut 1: 10
Team A Dead Cap aus Cut 2:  5
aktives Salary:              5
------------------------------
Gesamt:                     20
```

Ein Team kann somit innerhalb desselben Salary-Zyklus mehrere Dead-Cap-Anteile desselben Spielers gleichzeitig tragen.

### Keine zusätzliche Anti-Washing-Regel

Eine spezielle Regel gegen sogenanntes „Contract Washing“ ist nach aktuellem Konzeptstand nicht vorgesehen.

Der Grund:

Jede weitere Reduktion des aktiven Salaries wird durch eine reale zusätzliche Dead-Cap-Belastung des cuttenden Teams finanziert. Ein niedrigeres aktives Salary entsteht daher nicht kostenlos.

Ohne einen eingreifenden Salary-Floor ergibt sich bei wiederholten 50-%-Cuts beispielsweise:

```text
20 → 10 → 5 → 2,5 → 1,25 → ...
```

Sobald das für den Spieler in diesem Salary-Zyklus geltende erfahrungsabhängige Minimum Salary erreicht ist, sinkt das aktive Salary nicht weiter.

Während das aktive Salary sinkt, wächst die Summe der Dead-Cap-Anteile entsprechend an.

Solange das anwendbare erfahrungsabhängige Minimum Salary nicht greift, bleibt die zentrale Invariante erhalten:

```text
aktuelles Salary
+ Summe aller aktiven Dead-Cap-Anteile
= Salary beim letzten Salary Check
```

Greift der Salary-Floor, bleibt das aktive Salary stattdessen auf dem Minimum und die Gesamtbelastung darf entsprechend höher liegen.

Eine absichtliche Absprache mehrerer Teams zum Verschieben von Cap wäre gegebenenfalls eine allgemeine Fair-Play-/Collusion-Frage, aber kein Grund, die normale Vertragslogik technisch zu verändern.

## 9. Vollständige Salary-Reduktion: geklärte Konzeptentscheidung

Der bei einem Cut entstehende Dead Cap wird **vollständig vom zu diesem Zeitpunkt aktiven Salary des Spielers abgezogen**.

Beispiel:

- aktives Salary vor dem Cut: **20**
- Dead-Cap-Satz: **50 %**
- neuer Dead Cap: **10**
- verbleibendes aktives Salary: **10**

Damit gilt:

```text
Dead Cap:       10
aktives Salary: 10
-----------------
Gesamt:         20
```

Der Cut verteilt damit den bestehenden Vertrag zwischen dem cuttenden Team und dem verbleibenden aktiven Salary. Es entsteht keine zusätzliche ligaweite Cap-Belastung.

### Keine teilweise Reduktion

Eine zuvor diskutierte Variante hätte das aktive Salary nur um einen Teil des Dead Caps reduziert.

Beispiel:

- Salary: **20**
- Dead Cap: **10**
- aktives Salary würde nur auf **15** sinken

Dann entstünde:

```text
Dead Cap:       10
aktives Salary: 15
-----------------
Gesamt:         25
```

Diese Variante wird im aktuellen Konzept **nicht weiterverfolgt**, weil dadurch zusätzliches Salary entstehen würde. Dead Cap wäre dann nicht mehr nur Retained Salary, sondern gleichzeitig eine zusätzliche Cut-Strafe.

Wenn die Liga später bewusst eine zusätzliche Cut-Strafe einführen möchte, soll diese als **eigene Mechanik** diskutiert werden. Die Salary-Reduktion selbst bleibt vollständig und transparent.

### Konsequenz für die Vertragslogik

Bei jedem Cut gilt:

```text
neuer Dead Cap
= aktuelles Salary vor dem Cut × Dead-Cap-Satz

neues aktives Salary
= max(anwendbares Minimum Salary, aktuelles Salary vor dem Cut − neuer Dead Cap)
```

Solange das anwendbare Minimum Salary nicht greift, bleibt damit die zentrale Invariante innerhalb des Salary-Zyklus erhalten:

```text
aktuelles Salary
+ Summe aller aktiven Dead-Cap-Anteile
= Salary beim letzten Salary Check
```

Greift der Salary-Floor, wird das aktive Salary nicht weiter abgesenkt; der berechnete Dead Cap bleibt bestehen.

## 10. Kein mehrjähriger Dead Cap: geklärte Konzeptentscheidung

Dead-Cap-Anteile werden nicht über den nächsten regulären Salary Check / die Cap Deadline hinaus übertragen.

Die zuvor diskutierte Mehrjahresvariante wird im aktuellen Konzept nicht weiterverfolgt.

Der Hauptgrund ist die jährliche Neubewertung des Spielers: Ein alter Dead-Cap-Anteil soll nicht mit einem neu berechneten Salary vermischt werden, das aufgrund gestiegener oder gesunkener Leistung einen völlig anderen Wert haben kann.

Beispiel:

- alter Salary-Zyklus: Spieler-Salary **30**, davon **15 Dead Cap**
- neuer Salary Check: neu berechnetes Salary **12**

Mit einem mehrjährigen Dead Cap wäre unklar, ob die alten 15 unverändert weiterlaufen, begrenzt, proportional reduziert oder mit dem neuen Salary verrechnet werden müssten.

Durch den Reset ist die Behandlung eindeutig:

```text
vor Salary Check / Cap Deadline:
15 Dead Cap + 15 aktives Salary = 30

am Reset:
alte Dead Caps = 0
alter aktiver Salary-Anteil = 0

neuer Salary-Zyklus:
neu berechnetes Salary = 12
```

### Strategischer Effekt vor der Cap Deadline

Die Regel soll bewusst dazu führen, dass Cuts **vor** der Cap Deadline noch in den laufenden Cap einzahlen.

Ein Manager, der mehrere teure oder nicht mehr gewünschte Spieler bis kurz vor die Deadline hält, kann sie deshalb nicht kostenlos aus dem Kader entfernen. Jeder Cut erzeugt bis zum Reset Dead Cap.

Dadurch entstehen zwei echte Handlungsalternativen:

- früher cutten und den Dead Cap im laufenden Zyklus tragen;
- rechtzeitig aktiv versuchen, den Spieler zu traden und so einen Cut samt Dead Cap möglichst zu vermeiden.

Das erhöht den Wert von aktivem Roster- und Trade-Management vor der Cap Deadline.

Als konkretes Diskussionsbeispiel wurde Flo genannt: Unter diesem Modell hätte er in der aktuellen Saison voraussichtlich entweder mehr Spieler cutten und die entsprechende Dead-Cap-Belastung tragen oder früher versuchen müssen, diese Spieler aktiv zu traden.

## 11. Erfahrungsabhängiges Minimum Salary mit gleitender Performance-Anrechnung: geklärte Konzeptentscheidung

Salary und Dead Cap werden in **vollen Dollarbeträgen ohne Dezimalstellen** geführt.

### Rundung

Prozentuale Dead-Cap- und Minimum-Salary-Berechnungen werden kaufmännisch auf den nächsten vollen Dollar gerundet.

Bei exakt 50 Cent wird auf den nächsten vollen Dollar aufgerundet.

### Staffel nach NFL-Erfahrung

Das Minimum Salary richtet sich nach `Player.Year` und damit nach der NFL-Erfahrung des Spielers. Die Fantasy-Team-Tenure spielt für die Höhe des Minimum Salaries keine Rolle; sie wird ausschließlich für die Dead-Cap-Staffel verwendet.

| Player.Year | Minimum Salary |
| ---: | ---: |
| 1 | 0,25 % des maßgeblichen Vorjahres-Salary-Caps |
| 2 | 0,30 % |
| 3 | 0,35 % |
| 4 | 0,40 % |
| 5–7 | 0,45 % |
| 8+ | 0,50 % |

Damit steigt das Base Minimum in gleichmäßigen Schritten von 0,25 % auf 0,50 % des maßgeblichen Salary Caps.

### Maßgebliche Cap-Basis: Vorjahres-Salary-Cap

Das Minimum Salary eines Salary-Zyklus wird aus dem **kanonisch berechneten Salary Cap des vorherigen Salary-Zyklus** abgeleitet.

Die Berechnungsrichtung lautet:

```text
Salary Cap des Vorjahres
→ Minimum Salaries des aktuellen Zyklus
→ aktuelle Player Salaries
→ aktuelles Salary Cap
```

Dadurch entsteht innerhalb desselben Salary-Zyklus keine Zirkularität zwischen Minimum Salary und Salary Cap. Das aktuelle Salary Cap wird weiterhin erst aus den bereits feststehenden aktuellen Player Salaries berechnet.

Beispiel bei einem Vorjahres-Cap von **$434.255.984**:

| Player.Year | Anteil | Base Minimum Salary |
| ---: | ---: | ---: |
| 1 | 0,25 % | $1.085.640 |
| 2 | 0,30 % | $1.302.768 |
| 3 | 0,35 % | $1.519.896 |
| 4 | 0,40 % | $1.737.024 |
| 5–7 | 0,45 % | $1.954.152 |
| 8+ | 0,50 % | $2.171.280 |

### Gleitendes 50-%-Minimum statt voller Addition (Konzeptentscheidung vom 11.10.2026)

Das bisherige vollständig additive Base Salary (`Salary = Minimum + Performance Salary`) wird durch ein **einfaches gleitendes Minimum** ersetzt. Ein reiner Floor (`max(P, M)`) wäre zwar billig, würde aber viele Spieler mit niedriger, aber unterschiedlicher Performance auf exakt denselben Betrag setzen. Die neue Regel bewahrt diese Differenzierung, ohne hochpreisige Spieler pauschal zu verteuern.

Für Spieler **außerhalb des dreijährigen Rookie Contracts (ab `Player.Year = 4`)** gilt:

```text
P = normales leistungsbasiertes Salary aus der separat definierten
    Performance-/Criticality-/Dollar-Kurve, noch OHNE Minimum
M = erfahrungsabhängiges Minimum nach Player.Year aus dem Vorjahres-Cap

Player Salary = max(P, M + 0,50 × P)
```

Die finale Berechnung wird nach der oben festgelegten kaufmännischen Rundungsregel auf ganze Dollar gerundet. `M` ist zuvor bereits auf ganze Dollar gerundet; `P` stammt aus der normalen Salary-Skalierung. Die Regel ändert **nicht** die Performance-/Criticality-Kurve selbst.

Konsequenzen:

- **P = 0:** Salary entspricht genau dem erfahrungsabhängigen Minimum `M`.
- **0 < P < 2 × M:** Salary entspricht `M + 0,50 × P`; unterschiedliche positive Leistungen erhalten unterschiedliche Salaries.
- **P >= 2 × M:** Salary entspricht wieder exakt `P`; insbesondere bei hochpreisigen Spielern gibt es keinen zusätzlichen Erfahrungsaufschlag.
- Mehr NFL-Erfahrung erhöht die garantierte Untergrenze, aber erzeugt **keinen permanenten Aufschlag auf Elite-Salaries**.
- Es gibt **keinen künstlichen Veteranen-Discount** und keine besondere Salary-Regel, um die in einer Sechs-Team-Dynasty-Liga natürliche Nachfrage nach jungen Core-Spielern künstlich auszugleichen. NFL-Mechanismen dienen als Orientierung, nicht als Selbstzweck.

Einfaches Beispiel mit `M = 2 Mio.`:

| Normales Performance-Salary `P` | Gleitendes Gesamt-Salary |
| ---: | ---: |
| 0 Mio. | 2,0 Mio. |
| 1 Mio. | 2,5 Mio. |
| 3 Mio. | 3,5 Mio. |
| 4 Mio. | 4,0 Mio. |
| 20 Mio. | 20,0 Mio. |

### Verhältnis zum Rookie-/Young-Player-Modell

Die dreijährigen Rookie Contracts bleiben unverändert und sind **ausdrücklich von der gleitenden Performance-Formel ausgenommen**:

- **Year 1:** Die 65/35-Draft-Formel liefert bereits das vollständige Year-1-Salary, inklusive des Minimums von 0,25 %. Keine zusätzliche Minimum- oder 50-%-Komponente.
- **Year 2 und Year 3:** Festes Salary von 125 % bzw. 150 % des ursprünglichen Year-1-Dollarvertrags (nicht kumulativ); weiterhin gilt die allgemeine jeweilige Mindestgehaltsuntergrenze. Keine Performance-Neubewertung und kein gleitender Zuschlag.
- **Ab Year 4:** Der Rookie Contract endet. Das dann reguläre Drei-Jahres-Performance-Salary wird erstmals mit `max(P, M + 0,50 × P)` berechnet; für Year 4 gilt `M = 0,40 %` des maßgeblichen Vorjahres-Caps.

**Explizites Undrafted-Prüfbeispiel:** Ist ein Rookie sowohl im Fantasy Draft als auch im realen NFL Draft undrafted, beträgt sein Year-1-Salary genau **0,25 %** des maßgeblichen Vorjahres-Caps. Bei zum Vergleich konstant gehaltenem Cap kostet derselbe Spieler nach der festen Rookie-Staffel **0,3125 %** in Year 2 und **0,375 %** in Year 3. Ein Spieler in **Year 4 mit drei abgeschlossenen Saisons und `P = 0`** erhält dagegen **0,40 %**. Damit bleibt der beidseitig undrafted Rookie bei derselben Cap-Basis in allen drei Vertragsjahren günstiger. Bei tatsächlichen Cap-Änderungen sind die historischen Dollaranker und die jeweils gültigen Year-2-/Year-3-Floors zu berücksichtigen.

### Quantitativer Abgleich und Status

Auf der vorhandenen, datierten Simulation vom **05.10.2026** (1.268 Spieler; Liga-Scoring, neues Criticality-Arbeitsmodell, `k = 1,5`, unveränderte Rookie Contracts) wurde die neue Formel als zusätzliche **Konzept-Sensitivität** durchgerechnet:

- Baseline mit damals produktiver Formel: Cap **432,6 Mio.**.
- Redesign mit Rookie Contracts, **ohne** Base Minimum: Cap **440,9 Mio.**.
- Dasselbe Redesign mit **gleitendem 50-%-Minimum**: Cap **440,9 Mio.**; das Minimum verteuert die damaligen Top 120 nicht zusätzlich.
- Historisches Hauptszenario mit **voll additivem** Base Minimum: Cap **478,9 Mio.**. Dieses Szenario dokumentiert die verworfene ältere Mindestgehaltsvariante, **nicht** den hier bestätigten Konzeptstand.
- Bei den **325** Spielern außerhalb der Rookie Contracts mit positivem Performance-Salary unter 5 Mio. entstehen im gleitenden 50-%-Modell **321 unterschiedliche Salaries** (reiner `max(P, M)`-Floor: **106**). Spieler mit `P = 0` liegen weiterhin exakt beim Erfahrungsminimum.

Diese Resultate beziehen sich auf den Snapshot vom 05.10.2026 und ersetzen weder eine neue vollständige reproduzierbare Gesamt-/Dead-Cap-Simulation noch den später erforderlichen Ligabeschluss. Die damals gespeicherten JSON-/CSV-/Markdown-Berichte bleiben als **historische** Versuchsstände unverändert. Das aktuell gültige App-Salary-System bleibt ebenfalls unverändert.

### Dead-Cap-Floor innerhalb eines Salary-Zyklus

Das beim Salary Check festgelegte erfahrungsabhängige Minimum bleibt während des laufenden Salary-Zyklus die Untergrenze des aktiven Salaries.

Bei einem Cut gilt:

```text
neuer Dead Cap
= aktuelles Salary vor dem Cut × Dead-Cap-Satz

neues aktives Salary
= max(anwendbares Minimum Salary, aktuelles Salary vor dem Cut − neuer Dead Cap)
```

Der Dead Cap wird nicht nachträglich reduziert, nur weil der Floor greift.

Dadurch darf im Floor-Fall gelten:

```text
aktives Salary + Summe aller Dead Caps
> Salary vor dem ersten Cut
```

Das ist eine bewusste Ausnahme von der sonst geltenden Retained-Salary-Invariante: Das zusätzliche Salary entsteht ausschließlich durch den garantierten Minimum Contract.

### Retroaktive Reproduzierbarkeit

Salary und Salary Cap werden historisch nach den jeweils aktuell gültigen Regeln reproduzierbar berechnet.

Wenn eine Salary-Regel rückwirkend geändert und die Historie neu berechnet wird, wird deshalb auch das kanonische Salary Cap der betroffenen Vorjahre mit den neuen Regeln neu bestimmt.

Die Minimum-Salary-Kette wird anschließend ebenfalls neu berechnet:

```text
historischer Vorjahres-Cap
→ Minimum des Folgejahres
→ Salary des Folgejahres
→ Cap des Folgejahres
→ nächstes Minimum
→ ...
```

Eine Regeländerung wirkt damit konsistent auf spätere Minimum Salaries, obwohl deren Basis jeweils das Vorjahres-Cap ist.

Für die erste Saison, ab der dieses Minimum-Salary-System angewendet wird, wird technisch ein definierter historischer Anchor beziehungsweise Startwert benötigt. Die Wahl und technische Speicherung dieses Anchors ist eine Implementierungsfrage und ändert die fachliche Regel nicht.

---

## 12. Team-Tenure-Regel: Zusammenfassung

Für die Dead-Cap-Staffel gilt:

```text
Team Tenure = aktuelle League Season − Acquisition Season
```

- dieselbe League Season = Jahr 0;
- nächste League Season = Jahr 1;
- danach Jahr 2 und Jahr 3+;
- Week 1 und Week 16 derselben Acquisition Season werden gleich behandelt;
- eine Offseason-Aufnahme vor der Cap Deadline zählt weiterhin als Jahr 0, wenn sie bereits der aktuellen League Season zugeordnet ist;
- Cut oder Teamwechsel unterbricht die Zugehörigkeit;
- eine spätere Re-Acquisition startet mit einer neuen Acquisition Season wieder bei Jahr 0.

---

## 13. Aktueller Konzeptstand

### Grundannahmen

- Salary basiert grundsätzlich auf einem Drei-Jahres-Horizont.
- Rookies erhalten in Year 1 ein vollständig Draft-basiertes Salary.
- Year 2 beträgt 125 % und Year 3 150 % des festen Year-1-Dollarvertrags; die Steigerungen sind nicht kumulativ und verwenden keine Performance-Neubewertung.
- Ab Year 4 endet der Rookie Contract und es gilt erstmals das vollständige Drei-Saison-Performance-Modell.
- Team Tenure wird als `aktuelle League Season − Acquisition Season` der ununterbrochenen Teamzugehörigkeit berechnet.
- Die Dead-Cap-Staffel lautet **50 % / 30 % / 15 % / 5 %** für Tenure 0 / 1 / 2 / 3+.
- Dead Cap bezieht sich auf das aktuelle Salary.
- Dead Cap gilt bis zum nächsten regulären Salary Check.

### Geklärte Rookie-Year-1-Entscheidungen

- Year 1 verwendet zwei Draft-Signale: Fantasy Rookie Draft und realen NFL Draft.
- Die Gewichtung lautet **65 % Fantasy Draft / 35 % NFL Draft**.
- Beide Signale verwenden dieselbe Kurve von **3,50 %** auf **0,30 %** mit Exponent **3,5**.
- Undrafted in einem Signal entspricht **0,25 %** für diese Komponente.
- `N_Fantasy` ist die konkrete Größe des jeweiligen Fantasy Rookie Drafts; 2026 gilt **30**.
- `N_NFL` ist die konkrete Zahl der im realen NFL Draft ausgewählten **QB/RB/WR/TE**; 2026 gilt **80**.
- NFL-Spieler werden innerhalb dieses Positionspools nach Overall Pick neu gerankt; dieser bereinigte Rang fließt in die Kurve ein.
- Das resultierende Year-1-Salary basiert auf dem maßgeblichen Vorjahres-Salary-Cap.
- Die Draft-basierte Year-1-Formel enthält das garantierte Year-1-Minimum bereits. Das 0,25-%-Minimum wird nicht zusätzlich addiert.
- Ein in der Fantasy-Liga undrafted Rookie darf aufgrund starken NFL Draft Capitals teurer als ein spät gedrafteter Fantasy-Rookie sein. Die 65/35-Gewichtung begrenzt den Einfluss des NFL-Signals, ohne eine künstliche Reihenfolge zu erzwingen.

### Geklärte Rookie-Contract-Entscheidungen für Year 2 und Year 3

- Das bei Vertragsbeginn bestimmte Year-1-Salary ist der feste Dollar-Ausgangswert für den gesamten dreijährigen Rookie Contract.
- Year 2 = **125 % des Year-1-Salary**.
- Year 3 = **150 % des Year-1-Salary**.
- Die Steigerungen sind **nicht kumulativ**; beide Faktoren werden direkt auf Year 1 angewendet.
- Year 2 und Year 3 werden nicht anhand späterer Salary Caps, neuer Draftwerte oder NFL-Performance neu bepreist.
- Die rechnerischen Gesamtkosten des dreijährigen Rookie Contracts betragen **3,75 × Year1Salary**.
- Die bestehende allgemeine Minimum-Salary-Regel bleibt davon unberührt.
- Ab Year 4 endet der Rookie Contract; das Salary basiert dann vollständig auf den drei abgeschlossenen NFL-Saisons Year 1 bis Year 3.


### Rookie-Pick-Salary-Outlook und Live-Draft-Kosten

Aus der Year-1-Formel folgt eine wichtige Unterscheidung zwischen dem **Salary eines Draftpicks als Prognose** und dem **exakten Salary eines konkreten Spielers am aktuell offenen Pick**.

Ein zukünftiger oder noch nicht ausgeübter Rookie Pick besitzt nicht automatisch einen einzigen festen Salary-Wert. Für eine konkrete Fantasy-Draftposition ist zwar die Fantasy-Komponente der Year-1-Formel bekannt, das NFL-Draft-Signal des später ausgewählten Spielers kann aber noch unbekannt sein.

#### Pick Salary Envelope vor dem Pick

Für einen bekannten Fantasy-Pick kann deshalb zunächst ein **Salary-Korridor / Salary Envelope** berechnet werden.

Dabei bleibt der Fantasy-Rang fest und unterschiedliche plausible NFL-Draft-Ränge werden eingesetzt. Das ermöglicht zum Beispiel:

- mechanische Min-/Max- oder Referenzwerte für einen Pick;
- Beispielkosten für verschiedene NFL-Draft-Capital-Stufen;
- nach dem realen NFL Draft eine klassenbezogene Range aus den tatsächlich relevanten Rookie-Kandidaten.

Diese Range ist eine Prognosehilfe und kein neuer fixer Contract-Wert des Picks.

Ein historisch kalibriertes **Expected Salary pro Pick** kann später zusätzlich modelliert werden. Dafür sollen jedoch erst mehrere ausreichend vergleichbare Rookie Drafts vorliegen. Kleine Samples dürfen nicht in eine scheinpräzise feste Pick-Salary-Tabelle umgewandelt werden.

#### Exakter Live Player Contract im laufenden Rookie Draft

Sobald ein Fantasy-Pick konkret **on the clock** ist und der reale NFL Draft bereits bekannt ist, kann für jeden noch verfügbaren Rookie der Vertrag exakt berechnet werden, den er bei Auswahl mit genau diesem Pick erhalten würde.

Für einen offenen Fantasy-Pick mit Rang `r_fantasy` und einen Kandidaten mit bekanntem bereinigten NFL-Rang `r_nfl` gilt:

```text
LiveYear1Pct
= 65 % × FantasyDraftPct(r_fantasy, N_Fantasy)
+ 35 % × NflDraftPct(r_nfl, N_NFL)

LiveYear1Salary
= maßgeblicher Vorjahres-Salary-Cap × LiveYear1Pct

LiveYear2Salary
= 1,25 × LiveYear1Salary

LiveYear3Salary
= 1,50 × LiveYear1Salary

Live3YTotal
= 3,75 × LiveYear1Salary
```

Für einen im realen NFL Draft undrafted Kandidaten gilt weiterhin die definierte NFL-Komponente von 0,25 %.

Der gleiche Spieler kann dadurch mit jedem späteren Fantasy-Pick günstiger werden, weil sich seine Fantasy-Draft-Komponente verändert, während sein NFL-Draft-Signal unverändert bleibt.

#### Vorgesehene Contract View

Eine spätere Draft-UI soll Salary möglichst nicht nur als isolierten Year-1-Wert darstellen. Die entscheidungsrelevante Standardansicht ist:

- **Year 1**
- **Year 2**
- **Year 3**
- **3Y Total**

Optional kann zusätzlich sichtbar gemacht werden, wie stark der Contract eines Spielers durch sein Fallen im Fantasy Draft günstiger geworden ist, zum Beispiel als **Salary Drop / Contract Savings** gegenüber einer früheren Draftposition.

Diese Live-Berechnung ist deterministisch. Sie ist von einer probabilistischen Pre-Draft-Prognose oder einem späteren historischen Expected-Salary-Modell klar zu trennen.

### Geklärte allgemeine Konzeptentscheidungen

- Dead Cap wird vollständig vom aktiven Salary des Spielers abgezogen.
- Das frühere Team übernimmt diesen Anteil als Retained Salary.
- Das neue Team zahlt nur den verbleibenden aktiven Salary-Anteil.
- Innerhalb eines Salary-Zyklus bleibt die ursprüngliche Gesamtbelastung erhalten, solange das anwendbare Minimum Salary nicht greift.
- Salary und Dead Cap werden in ganzen Dollarbeträgen ohne Dezimalstellen geführt.
- Das Minimum Salary ist eine erfahrungsabhängige Untergrenze nach `Player.Year`, die bei geringen normalen Performance-Salaries gleitend angerechnet wird.
- Die Staffel beträgt **0,25 % / 0,30 % / 0,35 % / 0,40 % / 0,45 % / 0,50 %** des maßgeblichen Vorjahres-Salary-Caps für Year 1 / 2 / 3 / 4 / 5–7 / 8+.
- Für normale Performance-Verträge ab Year 4 gilt `Salary = max(P, M + 0,50 × P)`; das frühere vollständig additive Base Salary ist überholt. Rookie-Verträge Year 1–3 bleiben ausgenommen.
- Das Minimum eines Zyklus basiert auf dem kanonisch berechneten Salary Cap des vorherigen Zyklus.
- Greift der Floor nach einem Cut, darf aktives Salary plus Dead Caps oberhalb des ursprünglichen Salaries liegen.
- Die reguläre Salary-Überprüfung / Cap Deadline resettet sämtliche alten Dead-Cap-Anteile.
- Dead Cap wird nicht über mehrere Salary-Zyklen fortgeführt.
- Das Salary wird danach unabhängig vom alten Zyklus neu berechnet.

### Geklärte Richtung für Draft-Pick-Kosten

- Ein Rookie Pick erhält vor seiner Ausübung **keinen künstlich exakten festen Salary-Wert**.
- Für bekannte Draftpositionen kann ein **Pick Salary Envelope** aus der festen Fantasy-Komponente und verschiedenen plausiblen NFL-Draft-Rängen berechnet werden.
- Im laufenden Rookie Draft kann für jeden verfügbaren Spieler der **exakte Contract bei Auswahl mit dem aktuell offenen Pick** live berechnet werden.
- Die Standard-Contract-Sicht soll Year 1, Year 2, Year 3 und 3Y Total umfassen.
- Ein historisch modelliertes Expected Salary pro Pick bleibt ein möglicher späterer Ausbau und muss empirisch kalibriert werden, bevor daraus enge Ranges oder Heuristiken abgeleitet werden.

### Technische Anschlussfrage

- Für die erste historische Saison des neuen Minimum-Salary-Systems muss ein reproduzierbarer Anchor-/Startwert für das Vorjahres-Cap festgelegt werden. Das ist eine Umsetzungsfrage, keine offene Grundsatzentscheidung des Salary-Modells.


---

## 14. Pflege dieses Dokuments

Dieses Dokument ist ein **lebendes Konzeptpapier**.

Bei weiteren materiellen Diskussionen zum Salary-/Dead-Cap-Modell soll:

1. der aktuelle Konzeptstand hier fortgeschrieben werden;
2. klar zwischen beschlossenen Regeln, bevorzugten Varianten und offenen Fragen unterschieden werden;
3. eine offene Frage erst dann aus dem offenen Bereich entfernt werden, wenn die Liga dazu tatsächlich eine Entscheidung getroffen hat;
4. keine technische Implementierung automatisch als Ligabeschluss interpretiert werden;
5. das Dokument weiterhin so formuliert bleiben, dass es direkt mit Ligamitgliedern geteilt werden kann.

Die spätere technische Umsetzung in der App ist ein eigener Schritt und nicht Teil dieses Konzeptdokuments.
