# Mighty Giants Roster Architecture

Purpose: kanonische Guardrail für die funktionale Roster-Struktur der Mighty Giants. Dieses Dokument ergänzt die allgemeinen Regeln in `FANTASY_MANAGEMENT_RULES.md` um eine verbindliche Zwei-Achsen-Klassifikation, positionsspezifische Coverage und ein bewusst geschütztes Flexibilitätsbudget.

## 1. Grundprinzip

Roster Management darf nicht nur vom harten Liga-Limit und der aktuellen Cut-Line ausgehen. Ein regelkonformes Roster kann trotzdem operativ zu voll sein, wenn nahezu jeder Platz mit einem Spieler belegt ist, der als dauerhafter Hold behandelt wird. Umgekehrt darf Churn-Flexibilität nicht dadurch erzeugt werden, dass eine feste Starterposition strukturell unterbesetzt wird.

Deshalb werden vier Ebenen getrennt:

1. **Welche Funktion hat der Spieler im Team?**
2. **Wie sicher ist sein Rosterplatz?**
3. **Welche positionsspezifische Starter-/Backup-Coverage muss das Roster tragen?**
4. **Wie viel allgemeine operative Churn-Kapazität bleibt danach übrig?**

Ein Prospect ist nicht automatisch geschützt. Ein Starter ist nicht automatisch unantastbar. Ein Streamer ist keine dauerhafte Spielerrolle, sondern die Nutzung bewusst freigehaltener Roster-Kapazität. Ein nominell schwächerer Spieler kann wegen knapper Positions-Coverage wertvoller für die Roster-Struktur sein als ein isoliert höher gerankter Spieler auf einer bereits überversorgten Position.

## 2. Achse A: Roster Role

Verwende für jeden Mighty-Giants-Spieler genau eine primäre funktionale Rolle:

- `core_starter` – Teil des qualitativen Lineup-Kerns; soll regelmäßig starten, wenn gesund und verfügbar.
- `starter_rotation` – regelmäßig startbarer Spieler für feste Spots oder FLEX; nicht zwingend jede Woche gesetzt, aber klar oberhalb reiner Ersatzqualität.
- `backup` – belastbare Absicherung für Starter, Bye Weeks und Verletzungen; darf eigenständigen Markt-/Trade-Wert besitzen.
- `prospect` – primär gehalten wegen zukünftiger Rollen-, Talent- oder Marktwert-Upside; unmittelbare Weekly Utility ist sekundär.
- `specialist` – positionsspezifischer Spezialplatz, aktuell insbesondere Kicker.

`streamer` ist **keine** Roster Role.

Trade Chip, Cap Risk, Injury Insurance, Coverage Reserve oder ähnliche Begriffe können zusätzliche Kontext-Tags sein, ersetzen aber nicht die primäre Rolle.

## 3. Achse B: Roster Security

Verwende separat genau eine aktuelle Sicherheitsstufe:

- `locked` – kein realistischer Add/Drop-/FA-Draft-Fall rechtfertigt einen Cut; nur fundamentale neue Information oder großer Trade-Kontext kann die Einstufung ändern.
- `strong_hold` – klar oberhalb der normalen Cut-/Streamer-Schwelle; ein Abgang benötigt einen materiellen Gegenwert oder eine starke neue Negativentwicklung.
- `hold` – aktuell sinnvoll zu halten, aber bei verändertem Rollen-, Markt-, Verletzungs- oder Roster-Kontext neu bewertbar.
- `conditional` – wertvoll genug für einen Rosterplatz, aber nahe genug an der Opportunity-Cost-Grenze, dass jeder relevante Add, Draft Pick oder Streaming-Bedarf einen direkten Vergleich auslöst.
- `churn` – bewusst austauschbarer Rosterplatz/-spieler; darf ohne Grundsatzänderung für klar bessere Free Agents, kurzfristige Streamer oder Notfallbedarf repurposed werden.

Roster Security ist dynamisch. Sie muss bei materiellen Änderungen neu abgeleitet werden und darf nicht aus einer alten Analyse fortgeschrieben werden.

### Langfristiger Dynasty-Bewertungshorizont (verbindliche Abgrenzung)

**Roster Role** und **Roster Security** bewerten den nachhaltigen Dynasty-Wert und die Kaderfunktion **über die kommenden Saisons** (insbesondere 2027 und Folgejahre). Der Spieltag selbst ist kein primärer Bewertungshorizont.

- Als Grundlage zählen langfristige NFL-Rollenwahrscheinlichkeit, Talent, Alter, NFL-Draftkapital, belastbare mehrwöchige Usage-/Development-Trends, künftige Vertrags- und Teamlage, Markt-/Trade-Wert, langfristige Starter-/Flex-Utility, ligaeigener Replacement-Level und künftige Slot-Opportunity-Cost.
- **Keine automatische Einstufungsänderung** allein wegen Bye Weeks, kurzfristigem Questionable/Out/IR, einem einzelnen schwachen oder starken Spiel oder aktueller Reserve-Belegung. Das sind separate **Weekly-Availability-/Lineup-/Coverage-Fakten**.
- Verletzungen fließen nur bei fundiertem **längerfristigem** Risiko für Genesung, Karriere oder künftigen Workload ein. Nachhaltige Rollen-/Team-/Marktveränderungen können die Langfristwertung dagegen ändern.
- Temporäre QB-/RB-Versicherung schafft keinen automatischen dauerhaften Strong Hold; temporäre Nichtverfügbarkeit macht ein wertvolles Dynasty-Asset nicht zum Churn-Kandidaten. Der Spielerwert muss weiterhin im Kontext der tiefen sechs-Team-Liga geprüft werden.
- Die langfristige Role-/Security-Klassifikation und die verletzungsbereinigte Wochen-Coverage dürfen nicht als Ersatz füreinander gelten.



### 3.0 Comparison Boundary und General Churn strikt trennen

Die **Comparison Boundary** beantwortet eine andere Frage als die Security-Stufe `churn`:

- `boundary_priority` ordnet die Spieler, die bei einem materiellen neuen Zugang zuerst im direkten Opportunity-Cost-Vergleich geprüft werden sollen;
- diese Reihenfolge ist eine **Vergleichsreihenfolge**, keine Cut-Freigabe und keine zusätzliche Security-Stufe;
- ein Spieler mit `hold` darf an der Comparison Boundary stehen, wenn das Roster so asset-dicht ist, dass kein echter `churn`-Spieler existiert;
- `conditional` bedeutet weiterhin, dass jeder relevante Add/Draft-/Streaming-Bedarf einen direkten Vergleich auslöst, aber **nicht**, dass der Platz frei repurposabel ist;
- nur `roster_security = churn` kann allein von der Security-Seite her einen allgemeinen Churn-Slot darstellen; zusätzlich müssen aktiver Rosterstatus, Coverage, Spezialplatz- und sonstige Strukturregeln erfüllt sein;
- Taxi- und Reserve-Spieler können an einer künftigen Retention-/Comparison Boundary relevant sein, zählen im aktuellen Zustand aber nie als allgemeine aktive Churn-Slots.

Damit können folgende Zustände gleichzeitig korrekt sein:

1. **0 allgemeine Churn-Slots**, weil kein aktiver Spieler als `churn` frei repurposabel ist;
2. eine **aktive Comparison Boundary**, zum Beispiel zwei `hold`-/`conditional`-Spieler, gegen die ein Premium-Zugang zuerst verglichen würde.

`boundary_priority` darf deshalb nicht als implizites Downgrade von `hold` zu `conditional` oder `churn` interpretiert werden.

#### Fail-visible bei fehlender Klassifikation

Ein fehlender Role-/Security- oder Boundary-Stand darf nicht still zu einer scheinbar leeren oder sicheren Churn-Boundary führen.

- Jeder aktuell gehaltene Spieler ohne vollständige Role-/Security-Klassifikation erzeugt mindestens `needs_classification`/Quality-Warning.
- Ist ein unklassifizierter Spieler aktiv und nach Position, Markt-/Usage-Signal oder Roster-Kontext plausibel boundary-relevant, muss der Churn-/Boundary-Output zusätzlich als `review_required` bzw. nicht entscheidungsreif behandelt werden.
- Eine Transaktionsentscheidung darf aus einem solchen unvollständigen Output **nicht** ableiten, dass keine Comparison Boundary existiert oder dass zwei Churn-Slots verfügbar sind.
- Neue Roster-Zugänge, Aktivierungen aus Reserve/IR, Taxi-Änderungen und materielle Usage-/Role-Änderungen sind Reclassification-Trigger; bis zur Neubewertung bleibt der fehlende Stand sichtbar statt durch einen Default ersetzt zu werden.

### 3.1 Zusatzdimension: `contingent_rb_upside`

Für Running Backs wird neben primärer Roster Role und Roster Security eine eigene kontextuelle Upside-Dimension geführt. Sie ersetzt **keine** der beiden Hauptachsen und macht einen Spieler nicht automatisch zum Hold.

`contingent_rb_upside` beschreibt, wie stark sich der erwartete Fantasy- und Asset-Wert eines RBs erhöht, wenn vor ihm liegende Backfield-Konkurrenz ausfällt oder wegfällt. Verwende mindestens die Stufen `high`, `medium`, `low`, `none` oder `unknown`.

Die Einstufung muss gemeinsam aus folgenden Faktoren abgeleitet werden:

- eigenständiges Talentprofil und NFL-Draftkapital;
- Alter und Dynasty-/Trade-Liquidität;
- aktuelle eigenständige Weekly Role ohne Verletzung vor ihm;
- tatsächliche Position in der aktuellen Backfield-Hierarchie;
- Wahrscheinlichkeit, bei Ausfall des Starters einen **materiellen** statt nur nominellen Workload zu übernehmen;
- erwartbare Carry-, Receiving-, Third-Down- und Goal-Line-Beteiligung im Contingency-Szenario;
- Qualität und Fantasy-Freundlichkeit der Offense;
- verbleibende Konkurrenz im Backfield;
- aktueller Marktwert unabhängig vom Injury-Szenario.

Zusätzlich wird `contingency_relation` ausgewiesen:

- `own_starter` – der Spieler sichert einen bereits von Mighty Giants gehaltenen RB direkt ab;
- `other_roster_starter` – der Spieler hängt primär an einem Starter, den ein anderer Fantasy-Manager hält;
- `none` – kein klarer einzelner Starterbezug;
- `unknown` – Hierarchie oder Ownership ist nicht sicher genug aufgelöst.

Eigener Handcuff und fremder Handcuff erfüllen strategisch nicht dieselbe Funktion:

- `own_starter` ist primär ein Hedge gegen eigenen Downside und reduziert Roster-Varianz;
- `other_roster_starter` ist stärker eine asymmetrische Option: Fällt der fremde Starter aus, kann zusätzlicher Starterwert entstehen, ohne dass gleichzeitig ein eigener Starter verloren geht.

Deshalb gilt **kein pauschales Own-Handcuff-Prinzip**. Ein fremder Premium-Contingency-RB darf für einen tiefen Contender wertvoller sein als ein marginaler eigener Handcuff. Umgekehrt kann ein eigener Handcuff besonders wertvoll sein, wenn der abgesicherte Starter zentral für die Championship-Wahrscheinlichkeit ist und der Backup einen klaren Workhorse-/High-Value-Touch-Pfad besitzt.

Für Cut-/Add-/Waiver-Entscheidungen wird nicht `Prospect vs. Handcuff` als Kategorienvergleich verwendet. Verglichen wird der erwartete Gesamtwert pro Rosterplatz aus:

1. eigenständigem aktuellen Wert;
2. langfristigem Prospect-/Asset-Wert;
3. `contingent_rb_upside`;
4. Portfolio-Effekt der `contingency_relation`;
5. tatsächlicher Opportunity Cost gegen den aktuellen Mighty-Giants-Boundary-Spieler.

Ein junger RB mit eigenständiger Rolle **und** hohem `contingent_rb_upside` ist ein Dual-Path-Asset und soll gegenüber einem reinen Handcuff oder einem reinen langfristigen Stash entsprechend höher bewertet werden.

### 3.2 Transaktions-Provenance und Reacquisition-Evidenz

Historische Spielerbewegungen dürfen nur nach ihrer tatsächlichen Transaktionsart als Evidenz für Waiver-Nachfrage oder spätere Reacquisition interpretiert werden.

Vor Aussagen wie „der Spieler wäre nach einem Cut sofort weg“, „der Markt hat ihn direkt aufgenommen“ oder „wir hätten ihn nicht zurückbekommen“ muss die Bewegung in `public/data/Transactions.json` aufgelöst werden.

Dabei gilt:

- **Trade-Abgang**: Ein direkter Trade zu einem anderen Manager ist **keine** Evidenz dafür, dass derselbe Spieler nach einem Cut geclaimt worden wäre oder dass Reacquisition über Waiver unmöglich gewesen wäre. Er belegt nur, dass ein konkreter Gegenpart bereit war, im Trade-Kontext Gegenwert zu geben.
- **Cut/Drop + späterer Add/Claim durch einen anderen Manager**: Das ist echte Evidenz für Reacquisition-Risiko und Waiver-Nachfrage.
- **Cut/Drop ohne späteren Add**: Das kann – nach ausreichend beobachteter Zeit und Waiver-Gelegenheit – Evidenz für geringere Nachfrage sein, ist aber kein automatischer Beweis für fehlenden Marktwert.
- **Unklare oder unvollständige Provenance**: Die Schlussfolgerung bleibt `unknown`; aktuelle Ownership allein darf die historische Bewegungsart nicht ersetzen.

Aktueller Ownership-State kommt weiterhin aus `League.json`; Transaktionshistorie dient der **Provenance**, nicht als Ersatz für Current State.

### 3.3 In-Season Usage Freshness nach Saisonstart

Sobald reale NFL-Spiele der aktuellen Saison gespielt wurden, dürfen alte Preseason-, Camp-, Snapchart- oder nominelle Depth-Chart-Annahmen nicht ungeprüft als aktuelle Rollenwahrheit fortgeschrieben werden.

Für aktuelle Roster-, Cut-, Waiver- und Player-Evaluation gilt folgende Evidenz-Priorität, sofern die Quellen ausreichend belastbar und zeitlich vergleichbar sind:

1. aktuelle offizielle Transactions, Injury-/Inactive-Informationen und tatsächlich beobachtete Regular-Season-Usage;
2. aktuelle Game-Usage wie Snaps, Routes, Carries, Targets, Third-Down-/Two-Minute-/Goal-Line-Arbeit und Special-Teams-Einsatz;
3. aktuelle offizielle Team-Depth-Charts und belastbare aktuelle Rollenberichte;
4. aktuelle nominale Sleeper-Depth-Chart-Signale;
5. ältere Preseason-/Camp-Snapcharts und gespeicherte historische Rollenannahmen.

Ein alter Snapchart bleibt Kontext, aber **kein Current-State-Beweis**, wenn seitdem ein Regular-Season-Spiel, eine relevante Transaktion, eine Verletzungsänderung oder eine materielle Rollenänderung stattgefunden hat. Vor einer aktuellen Empfehlung muss er dann revalidiert oder ausdrücklich als stale markiert werden.

Ein einzelnes Spiel bleibt eine kleine Stichprobe. Deshalb darf Week-1-Usage nicht automatisch als dauerhafte Saisonrolle behandelt werden. Sie ist aber für die **aktuelle** Rollenverteilung regelmäßig stärker als eine ältere Preseason-Annahme, insbesondere wenn die Nutzung klar verteilt war oder mit aktuellem Team-/Beat-Kontext übereinstimmt.

Wenn neue Usage-Evidenz einen Grenzspieler materiell verändert, muss der relevante Vergleichspool vollständig neu bewertet werden. Nicht nur der gerade diskutierte Spieler darf wegen neuer Snap-/Route-/Touch-Information verschoben werden.

## 4. Positionsspezifische Coverage-Guardrail

### 4.1 Starter-Minimum immer dynamisch ableiten

Vor jeder Roster-, Cut-, Waiver-, FA-Draft- oder Lineup-Entscheidung werden die festen Starteranforderungen aus dem aktuellen `League.json -> RosterSize` neu abgeleitet.

Für jede Position gilt:

- `fixed_starter_requirement` = Anzahl der festen Starter-Slots dieser Position in `RosterSize`;
- FLEX-Slots werden separat mit ihrer tatsächlichen Eligibility behandelt;
- Kicker und andere Spezialpositionen werden separat betrachtet;
- keine früher dokumentierte Starterzahl wird als dauerhaft kanonisch fortgeschrieben.

Das harte Minimum ist nur die Unterkante. Ein Roster mit exakt so vielen Spielern wie feste Starterplätze ist strukturell fragil, sobald Injury oder Bye auftreten.

### 4.2 Coverage Floor und Preferred Coverage

Für Positionen mit festen Starterplätzen wird zusätzlich zur Starterzahl eine aktuelle Coverage-Zone bestimmt:

- `coverage_floor` – niedrigste vertretbare aktive Positionsabdeckung, unter die Mighty Giants ohne bewusst geplanten Stream-/Notfallpfad nicht gehen sollen;
- `preferred_coverage` – aktuell gewünschte Positionsabdeckung, wenn der zusätzliche Spieler gegenüber seiner Roster-Opportunity-Cost sinnvoll ist.

Diese Werte sind **keine statischen Liga-Konstanten**. Sie werden aus folgenden Faktoren abgeleitet:

- Anzahl fester Starterplätze;
- FLEX-Einfluss und Positions-Elastizität;
- aktueller Free-Agent-Replacement-Level der Position;
- Qualität der vorhandenen Backups;
- Injury- und Bye-Risiko mehrerer gleichzeitiger Ausfälle;
- wie teuer ein kurzfristiger Streamer realistisch verfügbar wäre;
- Dynasty-/Trade-Wert der Coverage-Spieler;
- Gesamt-Roster-Druck und verfügbare Churn-Kapazität.

Ein Coverage-Spieler ist nicht automatisch `strong_hold`. Seine Positionsfunktion ist ein zusätzlicher Opportunity-Cost-Faktor, der zusammen mit Qualität, Marktwert und Replacement Level bewertet wird.

### 4.3 QB-/TE-artige knappe Pflichtpositionen

Bei Positionen mit mehreren festen Starterplätzen und begrenzter interner Substituierbarkeit ist Backup-Coverage besonders wichtig.

Wenn das Entfernen eines Spielers dazu führen würde, dass bereits eine normale Kombination aus Injury + Bye oder zwei parallelen Ausfällen mehrere externe Streamer erzwingt, muss dieser zusätzliche strukturelle Preis ausdrücklich in die Cut-/Trade-Entscheidung eingehen.

Ein Spieler darf nicht allein deshalb zum Churn-Spieler werden, weil er isoliert schwächer bewertet ist, wenn sein Abgang die Position unter den aktuellen `coverage_floor` drücken würde.

### 4.3.1 Zusätzliche QB-Coverage: tatsächlicher Einsatzpfad statt nomineller QB-Zahl

Gerade in einer kleinen Liga mit mehreren festen QB-Startern ist zusätzliche Absicherung relevant, aber **nicht jeder weitere gehaltene QB ist dauerhaft wertvolle Coverage**. Für einen marginalen QB-Backup werden vor jeder Hold-/Cut-/Waiver- oder Trade-Entscheidung fünf getrennte Fragen beantwortet:

1. **Aktuell einsetzbare Rotation:** Wie viele der kontrollierten QBs sind derzeit gesund, aktiv und mit einer realistischen NFL-Rolle spielbar? Reserve/IR-Spieler zählen als kontrollierte Zukunfts-Assets, nicht als aktuell startfähige Notfallabsicherung.
2. **Realistischer Startpfad bis zum Saisonende:** In welchen konkreten verbleibenden Wochen könnte der zusätzliche QB wegen Byes, zusammenfallender Verletzungen, längerer Ausfälle oder eines echten Leistungs-/Rollenanstiegs in einen der tatsächlich benötigten QB-Slots rücken? Die reine Möglichkeit einer weiteren Verletzung ist kein garantierter Einsatz; unsichere Fälle werden qualitativ statt mit erfundenen Wahrscheinlichkeiten bewertet.
3. **Marginaler aktueller Saisonwert:** Wie viel zusätzlichen Expected-Weekly-Value oder Ausfallschutz bietet dieser QB gegenüber der bereits verfügbaren Rotation **und** einem tatsächlich verfügbaren Ersatz aus dem aktuellen Liga-Free-Agent-Pool? Ein höheres kurzfristiges Ranking bringt ohne wahrscheinliche Lineup-Nutzung kaum direkten Gewinnwert.
4. **Zukunfts- und Asset-Pfad:** Gibt es einen glaubhaften Entwicklungsweg zu einem künftigen Mighty-Giants-Starter bzw. hochwertigerer Coverage oder eine realistisch verwertbare Trade-Chance? Externe Dynasty-Ranks und Marktwerte allein beweisen weder künftige eigene Nutzung noch Nachfrage in der konkreten Sechserliga.
5. **Roster-Opportunity-Cost:** Rechtfertigen aktuelle Insurance plus erwarteter Zukunfts-/Trade-Optionswert den aktiven Platz gegenüber der tatsächlichen Comparison Boundary, anderen Positionen, Salary/Cap und dem notwendigen Churn-Budget?

**Vorausschauende, strategieabhängige QB-Coverage:** Neben der aktuellen einsatzfähigen QB-Abdeckung die nächsten relevanten Waiver-/Add-, Lineup- und gegebenenfalls Roster-/Cap-Entscheidungsfenster betrachten. Bei plausibler drohender Unterdeckung durch Injury/Bye, gefährdete NFL-Job-Security oder schließende Erwerbsfenster frühzeitig tatsächliche Fantasy-FA-Alternativen, Eintritts-/Rückkehrszenarien, Eligibility, Fristen und den vollständigen Slot-/Asset-Preis prüfen. Keine zukünftige Verfügbarkeit als gesichert verbuchen und keinen festen QB-Bestand daraus ableiten. Zwischen kurzfristiger Einsatzversicherung und langfristiger QB-Optionalität unterscheiden. Das Strategy Alignment Gate bestimmt den Nutzenhorizont: kurzfristige Zusatzpunkte allein rechtfertigen keine langfristig schlechtere Transaktion, wenn die aktive Strategie diesen Nutzen ausschließt. Bestehende Coverage Floors, legaler Lineup-Pfad, Roster-Schutz und Freigabegrenzen bleiben maßgeblich; bei Konflikt den Zielkonflikt offenlegen und eine regelkonforme Alternative prüfen. Frühzeitige Recherche ist keine automatische Add-/Drop-Empfehlung.

Eine durch gleichzeitige IR- und Verletzungsunsicherheit begründete zusätzliche **temporäre** QB-Absicherung ist kein automatischer langfristiger Hold. Wenn ein Kern-QB zurückkehrt, ein Verletzungsrisiko materiell sinkt, kritische Bye-Überlappungen vorbei sind, sich NFL-Starterrollen ändern oder ein besserer Add den Platz beansprucht, erfolgt ein neuer Vergleich. Auch die spätere Rückkehr eines IR-QBs wird als Retention-/Coverage-Trigger geplant, nicht vorweg als heutige aktive Verfügbarkeit verbucht.

Umgekehrt bleibt eine zusätzliche Absicherung trotz geringer normaler Startwahrscheinlichkeit sinnvoll, wenn ein realer Injury-/Bye-Ausfall sonst die feste QB-Coverage unter den Floor drückt und der externe Ersatz unzureichend ist. Es gibt **keine starre QB4-/QB5-Cut-Regel**: maßgeblich sind aktuelle Verfügbarkeit, Startpfad und der tatsächliche Slotpreis. Eine kurzfristige QB-Rangdifferenz rechtfertigt insbesondere keinen erzwungenen Swap, wenn beide Kandidaten voraussichtlich nur auf der Bank sitzen und der abgegebene Spieler glaubhaften längerfristigen Wert besitzt.

### 4.4 Gemeinsamer FLEX-/Skill-Pool

RB, WR, TE und andere aktuell FLEX-eligible Positionen dürfen nicht nur getrennt nach Positionszahl bewertet werden.

Zusätzlich wird ein gemeinsamer `startable_skill_pool` betrachtet:

- `required_skill_lineup_slots` = feste Starter-Slots der FLEX-eligible Skill-Positionen plus aktuelle FLEX-Slots;
- `startable_skill_pool` = Mighty-Giants-Spieler dieser Positionen, die nach aktueller Bewertung als `core_starter` oder `starter_rotation` tatsächlich realistisch startbar sind;
- `skill_pool_margin` = `startable_skill_pool` minus `required_skill_lineup_slots`.

Backups und Prospects werden separat ausgewiesen und dürfen die Startable-Marge nicht künstlich aufblasen.

Wenn der Skill-Pool komfortabel über dem Bedarf liegt, darf das untere RB-/WR-/TE-Ende stärker nach Upside, Marktwert und Churnability optimiert werden. Wenn die Marge klein wird, steigt der Wert belastbarer Backups.

### 4.5 Kicker als Spezialfall

Der Default bleibt genau ein gehaltener Kicker.

- Der notwendige Kicker-Platz ist ein eigener Spezialplatz und zählt nicht als allgemeiner Churn-Slot.
- Der gehaltene Kicker kann `specialist | churn` sein.
- Ein zweiter Kicker wird nur temporär über einen allgemeinen Churn-Slot gehalten, wenn der Weekly-Kontext dies rechtfertigt.

### 4.6 Coverage vor Churn

Die strukturelle Reihenfolge lautet künftig:

1. feste Starteranforderungen aus `RosterSize` ableiten;
2. positionsspezifischen `coverage_floor` und `preferred_coverage` bestimmen;
3. gemeinsamen FLEX-/Skill-Pool und seine Startable-Marge prüfen;
4. Taxi nach aktueller Pre-Lock-/Locked-Mechanik optimieren;
5. erst danach allgemeine Churn-Slots und Churn-Boundary bestimmen.

Ein Platz kann nur dann als allgemeiner Churn-Slot gezählt werden, wenn seine Repurposierung die relevante Positions-Coverage nicht unter den aktuellen Floor drückt.

## 5. Allgemeine Churn-Slot-Guardrail

Die Mighty Giants halten standardmäßig **zwei allgemeine aktive Churn-Slots** als operatives Flexibilitätsbudget frei.

Diese zwei Slots:

- müssen nicht leer sein;
- dürfen mit Upside-Spielern oder kurzfristigen Holds besetzt sein;
- müssen aber so besetzt sein, dass bei einem klaren Add-/Streaming-Bedarf zwei aktive Plätze ohne Opfer eines `locked`-, `strong_hold`- oder normalen `hold`-Kerns repurposed werden können;
- dürfen nicht nur theoretisch frei sein, wenn ihr Verlust eine Position unter den aktuellen Coverage Floor drückt;
- werden nach jeder relevanten Roster-Änderung neu zugewiesen.

Die Guardrail ist ein **Soft Cap für dauerhaft gebundene aktive Plätze**. Ein Roster, das das harte Liga-Limit einhält, aber keine zwei realistisch repurposable aktive Plätze mehr besitzt, gilt als operativ roster-clogged.

## 6. Was nicht als allgemeiner Churn-Slot zählt

Folgende Kapazität erfüllt die Zwei-Slot-Guardrail **nicht**:

- Taxi-Slots, weil sie ein separates Rookie-Entwicklungsbudget sind und nicht als frei verfügbare Weekly-Streaming-Kapazität behandelt werden dürfen;
- Reserve-/IR-Slots, weil ihre Nutzbarkeit von aktueller Eligibility abhängt und nicht dauerhaft planbar ist;
- der verpflichtende Kicker-Platz, auch wenn der gehaltene Kicker selbst `specialist | churn` sein kann;
- ein scheinbar austauschbarer Spieler, dessen Entfernung die Position unter den aktuellen `coverage_floor` drücken würde.

Taxi- und Reserve-/IR-Slots können trotzdem **temporäre Stash Capacity** bereitstellen. Diese Stash Capacity ist strikt von allgemeiner Churn-Kapazität zu unterscheiden:

- `stash_capacity_now` bezeichnet aktuell regelkonform nutzbare Taxi-/Reserve-Kapazität für einen konkret eligible Spieler;
- sie kann die unmittelbare aktive Slot-Belastung eines Zugangs reduzieren oder auf null setzen;
- sie erhöht **nicht** die Zahl der allgemeinen Churn-Slots und ersetzt keine Weekly-Streaming-Flexibilität;
- sie darf nur angesetzt werden, wenn Eligibility und freier/repurposabler Sonderplatz **jetzt** nach den aktuellen Liga-/Spielerdaten tatsächlich bestehen;
- fällt die Eligibility später weg oder wird ein Sonderplatz anderweitig benötigt, entsteht zu diesem späteren Zeitpunkt eine neue Retention-/Opportunity-Cost-Entscheidung.

Vor dem Taxi-Lock ist die **aktuelle Zuordnung** eines Rookies zu Taxi oder aktiver Bank austauschbar und deshalb kein Bewertungsargument. Trotzdem ersetzt die Taxi-Kapazität keinen allgemeinen Churn-Slot: Nach der jeweils optimalen virtuellen Taxi-Zuweisung müssen weiterhin zwei **aktive, positionsoffene** Plätze realistisch repurposable bleiben.

Der Kicker darf also ohne große Bindung ausgetauscht werden. Sein notwendiger Lineup-Platz ersetzt aber keinen der zwei allgemeinen, positionsoffenen Churn-Slots.

Wenn zur Bye-Überbrückung temporär ein zweiter Kicker gehalten wird, verbraucht dieser zusätzliche Kicker einen allgemeinen Churn-Slot.

## 7. Temporärer Drei-Slot-Modus

Der Standard bleibt zwei allgemeine Churn-Slots.

Ein temporärer Zielwert von **drei** ist sinnvoll, wenn aktuelle In-Season-Bedingungen mehrere parallele kurzfristige Moves plausibel machen, zum Beispiel:

- starke Bye-Week-Konzentration;
- mehrere Verletzungen auf derselben knappen Position;
- gleichzeitiger QB- und Kicker-Streaming-Bedarf;
- außergewöhnlich aktiver Waiver-/Breakout-Zeitraum;
- Playoff-/Late-Season-Situationen, in denen kurzfristige Weekly Utility deutlich mehr wert ist als ein marginaler Prospect-Stash.

Der dritte Slot wird nicht pauschal dauerhaft erzwungen. Seine Opportunity Cost gegen den schwächsten Prospect/Hold muss positiv sein und darf die Coverage Floors nicht verletzen.

## 8. Transaktions-Guardrail

### 8.1 Free-Agent-Draft Availability Gate (fail-closed)

Für den Free-Agent Draft werden **Discovery** und **Availability** strikt getrennt.

Preboards, Monitoring-/Watchlists, externe Rankings/ADPs, FantasyCalc-/ECR-Signale, Free-Agent-Movement-Discovery, News und In-Draft-Cuts dürfen Kandidaten **finden und priorisieren**, sind aber keine kanonische Quelle dafür, ob ein Spieler tatsächlich noch verfügbar ist.

Ein Spieler darf für einen laufenden Free-Agent Draft nur dann den Status `available` erhalten und in einer verfügbaren Shortlist oder Pick-Empfehlung erscheinen, wenn beide Prüfungen positiv abgeschlossen sind:

1. **Ownership-Check gegen aktuelles `public/data/League.json`:** Die PlayerID steht bei **keinem** Team in `Roster`, `Taxi` oder `Reserve`.
2. **Draftstatus-Check gegen aktuelles `public/data/Drafts.json`:** Die PlayerID ist im aktuellen Free-Agent-Draft nicht bereits mit `Status: Picked` einem früheren Pick zugeordnet.

Die Prüfung ist **fail-closed**:

- fehlt eine der beiden kanonischen Quellen, ist sie erkennbar veraltet, unvollständig oder lässt sich die PlayerID nicht eindeutig auflösen, lautet der Availability-Status `unknown` und **nicht** `available`;
- `unknown`-Spieler dürfen nicht als freie Optionen, Value-Falls oder Pick-Empfehlungen dargestellt werden, bis die Unsicherheit aufgelöst ist;
- externe Ranking-, ADP-, Marktwert-, Depth-Chart- oder Monitoring-Daten dürfen Ownership niemals überschreiben oder implizieren;
- ein Spieler, der in `League.json` rostered/taxi/reserve ist, bleibt unabhängig von externen Free-Agent-Listen **nicht verfügbar**;
- ein Spieler, der noch nicht im League-Roster materialisiert ist, aber im laufenden `Drafts.json` bereits gepickt wurde, bleibt ebenfalls **nicht verfügbar**;
- ein `not found`/fehlender Treffer in einer trunkierten, paginierten, gekürzten, ausschnittsweisen oder anderweitig nicht vollständig ausgewerteten Tool-/Dateiausgabe ist **kein** positiver Nachweis für Abwesenheit und darf niemals `available` begründen;
- die negative Ownership-Aussage „bei keinem Team vorhanden“ muss aus einem vollständig ausgewerteten strukturierten League-State, einem kanonischen vollständigen Ownership-Index oder einem gleichwertig vollständigen Readmodel stammen. Ist diese vollständige Negativprüfung nicht möglich, bleibt der Status `unknown`.

Vor **jedem eigenen FA-Draft-Pick** und nach jedem materiellen gegnerischen Pick/Cut muss die relevante Shortlist erneut gegen beide kanonischen Quellen validiert werden. Bei dynamischen Drafts darf ein früher im Chat bestätigter Availability-Status nicht ungeprüft fortgeschrieben werden.

#### Mandatory Stash Sweep vor Pick oder PASS

Vor jeder eigenen FA-Draft-Pick-Empfehlung und insbesondere vor jeder Empfehlung `PASS` muss die Discovery mindestens in getrennten Pools erfolgen:

1. **Active BPA / normaler Optionswert:** validiert verfügbare aktive Spieler unabhängig von Position und Need, einschließlich klar gefallener Markt-/Dynasty-Assets;
2. **Reserve-/IR-Stashes:** validiert verfügbare Spieler, die **jetzt** nach aktuellen Liga- und Player-Regeln Reserve-/IR-eligible sind;
3. **Taxi-Stashes vor dem Lock:** solange Taxi noch frei befüllbar ist, validiert verfügbare aktuell Taxi-eligible Spieler als eigenen Entwicklungs-/Capacity-Pool;
4. **sonstige aktuell erlaubte Sonder-Capacity:** nur wenn die Liga einen weiteren realen, aktuell nutzbaren Sonderplatz oder eine entsprechende Eligibility kennt.

Die Pools werden erst **nach** bestandener Availability-Prüfung gemeinsam nach Mighty-Giants-Optionswert, `active_slot_cost_now`, Markt-/Trade-Wert, Injury-/Rollen-Upside, Informationsgewinn, Coverage, künftigem Aktivierungs-/Retention-Risiko und Opportunity Cost gerankt.

Ein IR-/Reserve-/Taxi-Status erzeugt keinen automatischen Pick-Vorrang. Der Zweck des Mandatory Stash Sweep ist Discovery-Vollständigkeit: Ein kapazitätsneutral oder -schonend kontrollierbares Asset darf nicht allein deshalb unsichtbar bleiben, weil normale aktive BPA-Listen oder Need-Boards zuerst betrachtet wurden.

Erst nach bestandener Availability-Prüfung und vollständigem Stash Sweep wird die eigentliche Mighty-Giants-Opportunity-Cost gegen Rosterstruktur, Coverage, Taxi/Reserve, Churn-Slots und nächsten Cut bewertet.

### 8.2 Materialisierte vs. effektiv kontrollierte Roster-Kapazität

Während eines laufenden Drafts darf die Roster-Kapazität nicht ausschließlich aus dem bereits in `League.json` materialisierten Sleeper-State abgeleitet werden. Bereits fest gepickte Spieler gehören wirtschaftlich und operativ schon zum kontrollierten Mighty-Giants-Bestand, auch wenn Sleeper sie erst später in `Roster`, `Taxi` oder `Reserve` einträgt.

Für Capacity-, Cut-, Churn- und Opportunity-Cost-Rechnungen werden deshalb mindestens folgende Größen getrennt:

- `materialized_roster_count` = Anzahl unterschiedlicher Mighty-Giants-PlayerIDs, die im aktuellen `League.json` bereits in `Roster`, `Taxi` oder `Reserve` materialisiert sind;
- `pending_controlled_draft_count` = Anzahl unterschiedlicher PlayerIDs, die Mighty Giants im aktuellen Draft bereits mit `Status: Picked` kontrolliert, die aber noch in keinem eigenen `League.json`-Rosterbereich materialisiert sind;
- `effective_controlled_roster_count` = Vereinigungsmenge aus materialisierten Mighty-Giants-Spielern und bereits gepickten, noch nicht materialisierten eigenen Draftzugängen; jede PlayerID wird genau einmal gezählt;
- `effective_active_roster_count` = der nach gültiger Taxi-/Reserve-Behandlung tatsächlich aktive Teil dieser effektiven Kontrollmenge, der gegen das harte aktive Roster-Limit läuft.

Für jeden betrachteten Zugang wird zusätzlich `active_slot_cost_now` ausgewiesen:

- `0` = der Spieler kann **jetzt** regelkonform über vorhandene/repurposable Sonder-Capacity kontrolliert werden, ohne die aktive Roster-Belegung zu erhöhen, oder die konkrete Draft-/Liga-Mechanik materialisiert ihn noch nicht aktiv und erzwingt aktuell keinen aktiven Platz;
- `1` = der Zugang erhöht die aktuell wirksame aktive Roster-Belegung um einen Platz;
- `unknown` = aktuelle Eligibility, Sonderplatz-Kapazität, Materialisierungsmechanik oder relevante League-Daten sind nicht eindeutig genug für eine sichere Aussage.

`active_slot_cost_now=0` bedeutet **nicht**, dass der Spieler dauerhaft kostenlos ist. Sobald Reserve-/Taxi-Eligibility endet, ein Sonderplatz anderweitig benötigt wird, Materialisierung einen aktiven Platz erzwingt oder ein Lock/Deadline greift, muss `retention_cost_later` neu bewertet werden.

Dabei gilt:

- `League.json` bleibt kanonisch für den bereits materialisierten Roster-State und die aktuell ausgewiesene harte Roster-/Starter-Struktur;
- `Drafts.json` ergänzt für die Kapazitätsrechnung nur bereits **eigene** `Status: Picked`-Zugänge, solange diese noch nicht in `League.json` materialisiert sind;
- sobald eine gepickte PlayerID in einem eigenen `League.json`-Rosterbereich erscheint, darf sie nicht zusätzlich als pending Draftzugang gezählt werden;
- ein pending Draftzugang wird nicht automatisch als aktiver Platz behandelt, wenn er nach den aktuell gültigen Regeln realistisch Taxi- oder Reserve-eligible ist; vor dem Taxi-Lock gehört er aber zwingend in den gemeinsam optimierten Taxi-eligible Pool und darf nicht aus der Rechnung verschwinden;
- Reserve entlastet aktive Kapazität nur bei tatsächlich gültiger aktueller Eligibility; hypothetische spätere IR-/Reserve-Nutzbarkeit darf keinen freien Platz vortäuschen;
- wenn `League.json` und der relevante aktuelle Draft-State nicht gemeinsam ausreichend frisch oder eindeutig auflösbar sind, ist die exakte effektive Kapazität `unknown`; die Analyse darf dann keine sichere Zahl freier Slots oder notwendiger Cuts behaupten.

Die harte aktive Kapazität wird damit weiterhin aus der Liga-Struktur abgeleitet, die **Belegung** dieser Kapazität aber aus dem effektiv kontrollierten Bestand nach deduplizierter Draft-Ergänzung und gültiger Taxi-/Reserve-Zuweisung. Bereits gepickte, noch nicht materialisierte Spieler dürfen eine Cut-Line daher genauso auslösen wie bereits materialisierte Zugänge.

### 8.3 Roster- und Opportunity-Cost-Prüfung

Bei Roster-Zugängen werden **Akquisezeitpunkt** und **Retention-Zeitpunkt** ausdrücklich getrennt. Ein Spieler muss beim Erwerb nicht bereits beweisen, dass er einen später dauerhaft gebundenen Rosterplatz verdient, wenn die Akquise selbst noch keine entsprechende irreversible Roster-Entscheidung erzwingt.

#### Acquisition Stage

Vor jedem Add, Waiver Claim, Free-Agent-Draft-Pick oder ähnlichen Zugang wird zuerst `acquisition_cost_now` bestimmt. Dazu zählen alle **unmittelbaren irreversiblen** Kosten des Erwerbs, insbesondere:

- ein sofort notwendiger Cut/Drop oder Verlust eines bereits kontrollierten Assets;
- ein sofortiger Cap-/Salary-Effekt;
- ein Taxi-/Reserve-/Eligibility-Verlust oder eine andere sofort bindende Roster-Restriktion;
- das Verbrauchen eines knappen Transaktionsmittels, wenn dadurch eine realistische bessere Alternative verloren geht;
- beim Draft-Pick die Opportunity Cost gegenüber anderen validiert verfügbaren Kandidaten sowie gegenüber einem realistisch verfügbaren Trade-/Pick-Verwertungsweg.

Wenn ein FA-Draft-Pick **sonst verfällt**, nach Prüfung realistischer Trade-/Alternativnutzung kein besserer unmittelbarer Einsatz vorhanden ist und die Auswahl eines Spielers **keinen sofortigen Cut, Cap-Nachteil, Taxi-Verlust oder anderen irreversiblen Roster-Preis** erzwingt, gilt:

- ein Spieler mit **positivem Optionswert** darf gepickt werden, auch wenn er die spätere permanente Churn-/Retention-Boundary aktuell noch nicht schlägt;
- positiver Optionswert kann aus künftiger Rollen-/Injury-Upside, Markt-/Trade-Wert, zusätzlicher Informationsgewinn-Zeit oder der Chance entstehen, bis zum tatsächlichen Roster-Lock einen heutigen Boundary-Spieler noch zu überholen;
- der Vergleich lautet in dieser Stufe nicht zwingend `neuer Spieler vs. sofortiger Cut`, sondern `bestes verfügbares kontrollierbares Asset vs. Pick verfallen lassen / beste unmittelbare Alternative`;
- dies ist **kein** pauschales `always pick`: Spieler ohne positiven erwarteten Optionswert, klar schlechtere Kandidaten oder ein besser verwertbarer Trade-/Pick-Pfad dürfen weiterhin zu Pass/Trade führen.

Ein so gepickter Spieler erhöht gemäß Abschnitt 8.2 sofort `pending_controlled_draft_count` bzw. `effective_controlled_roster_count`. Die spätere Rosterbelastung wird also nicht ignoriert; nur der Zeitpunkt der irreversiblen Cut-/Retention-Entscheidung wird korrekt aufgeschoben, wenn die Liga dies zulässt.

#### PASS-last Gate im Free-Agent Draft

Ein eigener FA-Draft-Pick darf erst als `PASS` empfohlen werden, wenn die folgenden Pfade in dieser Reihenfolge geprüft und dokumentiert wurden:

1. **Trade-/Pick-Verwertung:** Gibt es einen realistischen unmittelbar verfügbaren Trade-, Swap- oder Future-Pick-Pfad mit positivem Wert?
2. **Normaler positiver Optionswert:** Gibt es nach vollständigem Availability-Gate einen aktiven Spieler, dessen kontrollierbarer erwarteter Optionswert den Pick-Verfall übersteigt?
3. **Kapazitätsschonender Stash:** Gibt es nach dem Mandatory Stash Sweep einen aktuell Reserve-/IR-/Taxi-eligible Spieler mit positivem erwarteten Optionswert und geringerem `active_slot_cost_now`?
4. **Sonstige unmittelbare Alternative:** Gibt es eine andere regelkonforme Verwendung des Picks mit höherem erwarteten Wert?

Nur wenn **kein** dieser Pfade positiv ist oder alle positiven Pfade durch höhere unmittelbare irreversible Kosten überkompensiert werden, ist `PASS` die bevorzugte Empfehlung.

Roster-Clogging oder eine spätere Retention-Boundary allein rechtfertigen keinen PASS, solange ein positiver aktuell kontrollierbarer Stash-/Asset-Wert ohne entsprechende unmittelbare irreversible aktive Slot-Kosten verfügbar ist. Umgekehrt rechtfertigt ein leerer Reserve-/Taxi-Slot keinen Pick eines negativen oder praktisch wertlosen Assets.

#### Retention Stage

Sobald Materialisierung, Roster-Limit, Taxi-Lock, Deadline oder eine andere Liga-Restriktion das weitere Halten tatsächlich an einen gebundenen aktiven Platz, einen Cut oder einen anderen irreversiblen Preis koppelt, wird `retention_cost_later` fällig. Spätestens dann erfolgt die volle Roster-/Opportunity-Cost-Prüfung:

1. aktuelle Starterstruktur und harte aktive Kapazität dynamisch aus `League.json` ableiten;
2. `materialized_roster_count`, `pending_controlled_draft_count`, `effective_controlled_roster_count` und daraus nach gültiger Taxi-/Reserve-Behandlung `effective_active_roster_count` bestimmen;
3. aktuellen `coverage_floor` / `preferred_coverage` je relevante Position bestimmen;
4. gemeinsamen `startable_skill_pool` und seine Marge gegen die benötigten Skill-Lineup-Slots prüfen;
5. Taxi/Reserve separat nach aktueller Eligibility und aktueller Saisonphase behandeln;
6. solange der Taxi-Lock noch nicht erfolgt ist, alle Taxi-eligible Rookies einschließlich noch nicht materialisierter eigener Draft-Picks gemeinsam ranken und die Taxi-Slots für die Rosterrechnung virtuell optimal zuweisen, statt die aktuelle Sleeper-Platzierung als fest anzunehmen;
7. Rolle und Security des eingehenden Spielers bestimmen;
8. den aktuell schwächsten realistisch repurposable aktiven Platz bestimmen, der keine Coverage-Grenze verletzt;
9. prüfen, wie viele allgemeine Churn-Slots nach der Transaktion verbleiben;
10. wenn ein Churn-Slot in einen dauerhaften Hold umgewandelt wird, den **neuen** Churn-Boundary-Spieler explizit benennen;
11. den Move bzw. weiteren Hold ablehnen, traden oder verschieben, wenn der Zugang nur dadurch dauerhaft gehalten werden könnte, dass Coverage oder operative Flexibilität ohne ausreichenden Mehrwert geopfert wird.

Wenn die Acquisition Stage bereits unmittelbar einen Cut oder eine andere Retention-Konsequenz erzwingt, fallen Acquisition Stage und Retention Stage zusammen und die volle Prüfung gilt **sofort**.

Für den Free-Agent Draft gilt deshalb differenziert:

- ein später Pick **muss nicht genutzt werden**, wenn die Akquise selbst bereits negative unmittelbare Opportunity Cost erzeugt oder kein validiert verfügbarer Spieler nach vollständigem PASS-last Gate positiven Optionswert gegenüber Pass/Trade/Alternativen besitzt;
- ein später Pick soll aber **nicht allein deshalb verfallen**, weil der beste Kandidat heute noch nicht die spätere permanente Cut-/Retention-Boundary schlägt, wenn diese Retention-Entscheidung regelkonform erst später anfällt und die heutige Akquise keinen entsprechenden irreversiblen Preis verursacht.

### 8.4 Folgejahres-Retention- und Salary-Guardrail

Bei finalen Cut-/Keep-, Roster-Limit- und FA-Draft-Opportunity-Cost-Entscheidungen wird nicht nur eine aktuelle `cut_line`, sondern zusätzlich eine **Retention-Line** für den nächsten relevanten Cap-/Roster-Zyklus bewertet.

Für jeden Spieler an oder nahe dieser Grenze müssen mindestens folgende Dimensionen gemeinsam betrachtet werden:

1. **Current-season Mighty-Giants utility:** Wie wahrscheinlich ist es, dass der Spieler in der aktuellen Saison tatsächlich einen festen Starter-, FLEX-, Coverage- oder wertvollen Injury-Insurance-Beitrag für Mighty Giants liefert?
2. **Dynasty-/Trade-Asset-Wert:** Welchen langfristigen Markt-, Trade- und Replacement-Wert verliert Mighty Giants bei einem Abgang?
3. **Folgejahres-Salary-Risiko:** Wie hoch ist das aktuelle `SalaryProjected` relativ zum dann relevanten League-Cap und zur erwartbaren Teamrolle? Die Berechnung des League-Caps und `SalaryRelevantTeamSize` wird aus den aktuellen League-/App-Daten übernommen und nicht aus einer alten Annahme fortgeschrieben.
4. **Cap-adjustierte Alternative:** Welchen Spieler oder Rosterplatz könnte Mighty Giants stattdessen mit geringerem Salary-Risiko halten, insbesondere einen Rookie/Prospect mit noch unvollständiger Salary-Historie?
5. **Retention-Horizon:** Ist der Spieler bei unverändertem Rollen-/Marktbild realistisch auch im nächsten Cap-Zyklus ein sinnvoller und finanzierbarer Hold, oder wird sein Rosterplatz sehr wahrscheinlich ohnehin wieder freigesetzt?
6. **Exit-Option:** Besteht vor einem Cut ein realistischer Trade-, Package- oder späterer Cut-Pfad, mit dem aktueller Produktions-/Asset-Wert noch genutzt werden kann?

Die Retention-Line kann deshalb von einer reinen Redraft-, Dynasty- oder Marktwert-Reihenfolge abweichen. Insbesondere darf ein etablierter Veteran trotz höherem aktuellen Redraft-Rank unter einen günstigeren jungen Asset-Hold fallen, wenn seine **marginale** Mighty-Giants-Lineup-Utility klein, sein Folgejahres-Salary-Risiko hoch, seine langfristige Retention-Wahrscheinlichkeit niedrig und die Alternative als Prospect-Asset attraktiver ist.

Gleichzeitig gilt ausdrücklich:

- Salary bleibt ein Cap-/Roster-Management-Signal und **kein** primäres Talent-, Qualitäts- oder Player-Rank-Signal;
- ein Salary- oder `SalaryProjected`-Wert von `0` bei Rookies/Young Players kann aus fehlender Dreijahreshistorie entstehen und ist kein automatischer Surplus-Value-Beweis;
- ein produktiver Veteran wird nicht allein wegen eines hypothetisch hohen Folgejahres-Salary früh geopfert, wenn er aktuell materiell zur Championship-Wahrscheinlichkeit beiträgt oder noch sinnvollen Trade-Wert besitzt;
- bei einem möglichen „jetzt cutten vs. später cutten“-Fall muss der Nutzen des zusätzlichen aktuellen Jahres gegen den Verlust des günstigen Alternativ-Assets und gegen die Exit-Option abgewogen werden;
- bei sehr tiefen Mighty-Giants-Positionsgruppen zählt nicht die generische Startbarkeit des Veteranen, sondern seine **wahrscheinliche tatsächliche Nutzung im Mighty-Giants-Lineup**;
- Coverage Floors, Taxi-Regeln und notwendige Spezialplätze dürfen durch Salary-Optimierung nicht stillschweigend verletzt werden.

Kernfrage der Retention-Line:

**Welcher Spieler liefert Mighty Giants über den aktuellen und nächsten Cap-/Roster-Zyklus den höheren erwarteten Teamwert pro gebundenem Rosterplatz und Cap-Risiko, nachdem aktuelle Weekly Utility, Asset-Liquidität, Coverage, Upside und Exit-Option gemeinsam berücksichtigt wurden?**

## 9. Notfall- und Timing-Ausnahme

Eine kurzfristige Unterschreitung des Zwei-Slot-Ziels oder einer Preferred-Coverage-Zone ist erlaubt, wenn Draft-/Waiver-/Transaction-Timing oder ein echter Notfall dies sinnvoll macht.

Dann muss die Analyse ausdrücklich festhalten:

- warum Coverage oder Flexibilität vorübergehend unterschritten wird;
- welcher Spieler oder Slot der nächste Churn-/Coverage-Boundary-Kandidat ist;
- welcher Stream-/Waiver-Pfad die Position im Bedarfsfall absichert;
- wann bzw. durch welchen Trigger die Zielstruktur wiederhergestellt werden soll.

Eine temporäre Ausnahme darf nicht stillschweigend zum neuen Normalzustand werden.

## 10. Taxi-Verhältnis und Lock

Taxi bleibt ein separates Rookie-Entwicklungsbudget mit zwei unterschiedlichen Phasen.

### Vor dem ersten Ligaspiel / vor dem Taxi-Lock

Bis zum ersten Ligaspiel können die Mighty Giants die Taxi-Belegung noch verändern. Für diese Pre-Lock-Phase gilt:

- alle aktuell Taxi-eligible Rookies können zwischen aktivem Roster/Bank und Taxi neu zugeordnet werden;
- die aktuelle Sleeper-Platzierung eines Rookies auf Taxi oder Bank besitzt **keinen Schutz- oder Bewertungswert**;
- alle Taxi-eligible Rookies werden als ein gemeinsamer Prospect-Pool gerankt;
- Cut-/Keep-/FA-Draft-Analysen entscheiden zuerst, welche Rookie-Assets insgesamt gehalten werden sollen;
- danach werden die verfügbaren Taxi-Slots **virtuell** den zwei sinnvollsten Entwicklungs-Stashes zugewiesen;
- die virtuelle Taxi-Auswahl muss berücksichtigen, ob ein Rookie für die aktive Positions-Coverage oder frühe Weekly Utility gebraucht wird;
- Roster-, Coverage- und Churn-Rechnungen sollen in dieser Phase mit dieser optimalen virtuellen Taxi-Zuweisung arbeiten, nicht mit einer zufälligen aktuellen Taxi-Belegung;
- die zwei virtuellen Taxi-Spieler sind Entwicklungs-Stashes und zählen weiterhin nicht als die zwei allgemeinen aktiven Churn-Slots.

### Taxi-Entscheidung vor dem Lock

Unmittelbar vor dem ersten Ligaspiel muss eine explizite Taxi-Entscheidung getroffen werden:

1. alle dann Taxi-eligible Rookies mit aktuellen Rollen-, Injury-, Markt-, Draftkapital- und Opportunity-Daten neu ranken;
2. für jeden ernsthaften Taxi-Kandidaten zusätzlich `retention_confidence` und `post_taxi_churn_risk` bewerten: Wie wahrscheinlich ist es, dass der Spieler nach Ende seiner Taxi-Eligibility einen aktiven Rosterplatz gegenüber der dann erwartbaren Churn-/Retention-Boundary tatsächlich rechtfertigt?
3. die zwei besten Spieler auswählen, deren kurzfristige Lineup-/Coverage-Utility am ehesten verzichtbar ist und deren Entwicklungs-/Upside-Wert durch Taxi am sinnvollsten konserviert wird; hohe erwartete Production/Upside erzeugt dabei keinen automatischen Vorrang, wenn geringe `retention_confidence` bzw. hohes `post_taxi_churn_risk` erwarten lassen, dass der Spieler nach Taxi sehr wahrscheinlich wieder freigesetzt würde;
4. bei ähnlich attraktiven Entwicklungsprofilen darf ein Prospect mit etwas niedrigerer kurzfristiger Production Projection vorgezogen werden, wenn seine langfristige Retention-Wahrscheinlichkeit, Asset-Liquidität oder Chance auf einen dauerhaft gerechtfertigten aktiven Rosterplatz deutlich höher ist;
5. prüfen, welche Rookies wegen erwarteter früher Weekly Utility oder Positions-Coverage besser aktiv bleiben sollten;
6. erst danach die finale Taxi-Belegung festlegen.

`retention_confidence` und `post_taxi_churn_risk` sind dynamische Entscheidungsdimensionen und keine permanente Spielerklassifikation. Sie müssen aus aktuellem Rollenpfad, Draftkapital, Markt-/Trade-Wert, erwartbarer Konkurrenz, Salary-/Roster-Kontext und der absehbaren Mighty-Giants-Retention-Boundary neu abgeleitet werden. Die Taxi-Regel ergänzt die allgemeine Retention-Line aus Abschnitt 8.4; sie ersetzt sie nicht und macht kurzfristige Production Projection weiterhin zu einem relevanten, aber nicht allein ausreichenden Taxi-Signal.

### Nach dem Taxi-Lock

Nach Beginn des ersten Ligaspiels sind die zwei Taxi-Slots für die weitere Saison **nicht mehr frei austauschbar**. Ab diesem Zeitpunkt:

- wird die tatsächliche Taxi-Zuordnung zu einer realen Roster-Restriktion;
- darf eine Analyse nicht mehr stillschweigend einen anderen Rookie in einen Taxi-Slot umsortieren;
- müssen spätere Änderungen nach den dann geltenden Liga-/Sleeper-Mechaniken bewertet werden statt nach der Pre-Lock-Flexibilität.

Taxi ersetzt in keiner Phase allgemeine aktive Churn-Kapazität.

## 11. Anwendung auf Analysen

Roster Audits, Cut-Analysen, FA-Boards und Weekly Waiver/Lineup Decisions sollen künftig mindestens ausweisen:

- `roster_role` je relevanter Mighty-Giants-Spieler;
- `roster_security` je relevanter Mighty-Giants-Spieler;
- bei relevanten RB-Grenzfällen `contingent_rb_upside` und `contingency_relation` sowie den getrennten eigenständigen und Injury-Contingency-Pfad;
- bei Aussagen über frühere Cuts, Reacquisition oder gegnerische Nachfrage die in `Transactions.json` aufgelöste Transaktions-Provenance; Trade-Transfers dürfen nicht als Waiver-Evidenz gezählt werden;
- nach Saisonstart bei Rollenentscheidungen die Freshness der verwendeten Usage-/Snap-/Depth-Chart-Evidenz; ältere Preseason-/Snapcharts dürfen aktuelle Regular-Season-Usage nicht ungeprüft überstimmen;
- aktuelle harte aktive Kapazität;
- `materialized_roster_count`, `pending_controlled_draft_count`, `effective_controlled_roster_count` und `effective_active_roster_count` inklusive der verwendeten aktuellen `League.json`-/`Drafts.json`-Stände;
- dynamisch abgeleitete feste Starteranforderungen je Position;
- aktuellen `coverage_floor` und `preferred_coverage` je relevante feste Position;
- bei marginalen QB-Backups: aktuell spielbare vs. IR-/Reserve-Coverage, realistische Einsatzszenarien bis Saisonende, separaten Insurance-/Dynasty-/Trade-Wert, aktiven Slotpreis und konkrete Recheck-Trigger;
- aktuellen `startable_skill_pool`, `required_skill_lineup_slots` und `skill_pool_margin`;
- aktuelle Taxi-Phase: `pre_lock` oder `locked`;
- bei `pre_lock`: den gemeinsam bewerteten Taxi-eligible Rookie-Pool einschließlich noch nicht materialisierter eigener Draft-Picks und die aktuell optimale **virtuelle** Taxi-Zuweisung;
- bei einer materiellen Taxi-Entscheidung vor dem Lock für die ernsthaften Kandidaten: `retention_confidence`, `post_taxi_churn_risk` und die Begründung, wie erwartete Production/Upside gegen die Wahrscheinlichkeit eines später dauerhaft gerechtfertigten aktiven Rosterplatzes abgewogen wurde;
- bei `locked`: die tatsächliche bindende Taxi-Zuweisung;
- aktuelle Anzahl **echter allgemeiner Churn-Slots**; ein Slot zählt nur, wenn der Spieler als `churn` klassifiziert und strukturell tatsächlich repurposable ist;
- aktuelle **Comparison Boundary** mit `boundary_priority`, getrennt von der Zahl allgemeiner Churn-Slots; `hold` und `conditional` dürfen dort sichtbar sein, ohne als Churn gezählt zu werden;
- bei unklassifizierten aktiven Spielern den `needs_classification`-/`review_required`-Status und dessen Auswirkung auf die Entscheidungsreife der Boundary;
- ob Coverage- und Zwei-Slot-Guardrails eingehalten werden;
- bei Free-Agent-Draft-Boards: `availability_status` (`available`, `unavailable`, `unknown`) und die für die Verfügbarkeitsprüfung verwendeten `League.json`-/`Drafts.json`-Stände; `available` benötigt einen vollständigen positiven Availability-Nachweis und darf nicht aus einem fehlenden Treffer in einer trunkierten/unvollständigen Ausgabe abgeleitet werden;
- bei Free-Agent-Draft-Boards: getrennt ausweisen, welche Kandidaten aus Active-BPA-, Reserve/IR-Stash- und – vor Lock – Taxi-Stash-Discovery stammen; kein Pick/PASS ohne Mandatory Stash Sweep;
- bei relevanten Zugängen `active_slot_cost_now` (`0`, `1`, `unknown`) und die dafür verwendete aktuelle Reserve-/Taxi-/Materialisierungsannahme nennen;
- aktuelle `stash_capacity_now` getrennt von allgemeinen Churn-Slots ausweisen, wenn Sonder-Capacity die Entscheidung materiell beeinflusst;
- bei Free-Agent-Draft-Pick-Empfehlungen: getrennt `acquisition_cost_now` und – falls erst später bindend – den erwarteten `retention_cost_later` samt Trigger nennen; ein deferred Retention-Risiko darf nicht als heutiger sofortiger Cut ausgegeben werden;
- bei einer Empfehlung `PASS`: dokumentieren, dass Trade-/Pick-Verwertung, normaler positiver Optionswert, kapazitätsschonende Reserve/IR-/Taxi-Stashes und sonstige unmittelbare Alternativen geprüft wurden und keinen positiven Pfad ergeben haben;
- bei finalen Cut-/Keep- und FA-Draft-Opportunity-Cost-Entscheidungen für alle Grenzfälle: aktuelles `SalaryProjected`, erwartete Mighty-Giants-Lineup-/Coverage-Utility, Dynasty-/Trade-Asset-Wert, `retention_risk` und realistische Exit-Option;
- bei Salary-relevanten Entscheidungen den aktuellen League-Cap-/`SalaryRelevantTeamSize`-Kontext ausweisen und Salary klar von Spielerqualität trennen;
- welcher Spieler bei einem geplanten Zugang zum neuen Coverage-, Churn- oder Retention-Boundary-Spieler würde.

Aktuelle Spielerzuordnungen und konkrete Coverage-, Salary- und Retention-Bewertungen gehören in datierte Analysen unter `fantasy-management/analyses/` und nicht als permanente Wahrheit in dieses Dokument.