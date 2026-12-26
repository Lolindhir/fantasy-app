# Fantasy Football Calculator ADP Rankings

Dieser Bereich speichert aktuelle Average-Draft-Position-Rankings von Fantasy Football Calculator für die Mighty-Giants-Analyse.

## Was die Quelle misst

Fantasy Football Calculator berechnet ADP aus menschlichen Picks in Mock Drafts. Computer-Picks werden vor der Berechnung entfernt. Die Quelle beschreibt deshalb beobachtete Draftkosten und deren Streuung – keinen Expertenkonsens, keinen Trade-Marktwert und keine Punkteprojektion.

## Verwendete Formate

| Ranking-ID | API-Format | Teamzahl | Scope | Primäre Rolle |
|---|---:|---:|---|---|
| `redraft-ppr-8-team` | `ppr` | 8 | QB/RB/WR/TE | kleiner Full-PPR-Draftmarkt |
| `redraft-ppr-8-team-kicker` | `ppr` | 8 | K | Kicker-Draftmarkt |
| `redraft-2qb-10-team` | `2qb` | 10 | QB/RB/WR/TE | 2-QB-Draftmarkt und QB-Knappheit |

Fantasy Football Calculator bietet kein einzelnes öffentliches ADP-Format für jede Ligakonfiguration (Teamzahl, Full PPR, feste QB-/TE-/Kicker-Startplätze). Der Bezug auf eine konkrete Liga ist Consumer-Sache.

Die offensiven PPR- und 2-QB-Feeds werden deshalb **nicht gemittelt**:

- `redraft-ppr-8-team` ist der nächstgelegene unterstützte Proxy für kleine Ligen und Full PPR, bildet aber normale 1-QB-Drafts ab.
- `redraft-2qb-10-team` bildet die QB-Knappheit besser ab, verwendet aber zehn Teams und ist kein dokumentierter kombinierter PPR-Feed.
- Zwei feste TE-Startplätze werden von keinem der beiden Feeds modelliert und müssen erst in der Consumer-Analyse berücksichtigt werden.

Das Kicker-Ranking wird **ohne zusätzlichen FFC-Request** aus demselben offiziellen `ppr`, 8-Team, `position=all`-Payload materialisiert, der bereits für `redraft-ppr-8-team` geladen wird. FFC kennzeichnet Kicker dort als `PK`; die normalisierte Kicker-Liste verwendet `K` passend zum internen Player-Modell.

## Ablagestruktur

```text
data-source/market/adp/fantasy-football-calculator/<ranking-id>/
├── latest.json
└── snapshots/YYYY-MM-DD/{ranking.csv,metadata.json}

data-source/providers/fantasy-football-calculator/
├── README.md
├── analysis-metadata.json
├── source-contract.json
├── observation.json
└── <ranking-id>/raw-latest.json

data-source/market/_status/fantasy-football-calculator.json   (Refresh-Heartbeat)
```

`<ranking-id>` ist `redraft-ppr-8-team`, `redraft-ppr-8-team-kicker` oder `redraft-2qb-10-team`. Seit Schema 2 enthalten Snapshots keinen Liga-Kontext (`actual_league_team_count` entfällt); ältere Snapshots bleiben unverändert.

## Speicherregeln

Für jedes Ranking gilt:

- `raw-latest.json` enthält ausschließlich die neueste vollständige offizielle API-Antwort und wird nach jedem erfolgreichen Abruf ersetzt.
- Historische Raw-Payloads werden nicht gespeichert.
- `latest.json` verweist auf den neuesten normalisierten Ranking-Snapshot und dokumentiert zusätzlich den neuesten Raw-Abruf.
- Historisiert werden nur `ranking.csv` und `metadata.json`.
- Wenn sich die normalisierte Rankingliste nicht verändert, wird kein neuer historischer Snapshot angelegt; `raw-latest.json` und die Raw-Freshness in `latest.json` werden trotzdem aktualisiert.
- Mehrere Änderungen am selben Kalendertag ersetzen den Snapshot dieses Tages.
- Das Kicker-Verzeichnis behält denselben vollständigen PPR-Raw-Payload für direkte Provenance, obwohl der Netzwerkabruf nur einmal erfolgt.

## Normalisierte Rankingliste

`ranking.csv` enthält:

```text
name,Rank,source_rank,position,team,source_player_id,adp,adp_formatted,times_drafted,high,low,stdev,bye,source_format,source_team_count,sample_total_drafts,sample_start_date,sample_end_date
```

Rangsemantik:

- `source_rank` ist die ursprüngliche Position im vollständigen Source-Array.
- `Rank` ist ein eindeutiger normalisierter Rang im jeweiligen Ranking-Scope.
- Offense: QB/RB/WR/TE gemeinsam nach ADP.
- Kicker: ausschließlich Kicker nach ADP.
- Sortierung: `adp` aufsteigend, danach `times_drafted` absteigend und `source_player_id`.

Die vollständige Raw-Antwort kann zusätzlich DEF enthalten. DEF bleibt verlustfrei in `raw-latest.json`, wird aber nicht als aktives Ranking materialisiert. Kicker werden nicht mehr als bloß ausgeschlossene Raw-Einträge behandelt, sondern separat gerankt.

## Sample und Unsicherheit

Die API liefert pro Spieler unter anderem:

- `adp`: durchschnittlicher Overall-Pick
- `times_drafted`: Zahl der beobachteten menschlichen Picks
- `high` und `low`: frühester und spätester beobachteter Pick
- `stdev`: Streuung der Draftposition

Zusätzlich werden aus `meta` gespeichert:

- `total_drafts`
- `start_date` und `end_date`
- `rounds`
- Format und Teamzahl

Die Metadaten klassifizieren die Stichprobe als `high_sample`, `medium_sample`, `low_sample` oder `insufficient_sample`. Ein kleiner Sample bleibt sichtbar und wird nicht als hohe Sicherheit interpretiert. Ein Datensatz mit einem mehr als 45 Tage alten Sample-Ende wird standardmäßig fail-closed abgelehnt.

Beim Kicker-Ranking bleibt `times_drafted` besonders wichtig: eine sichtbare ADP bei sehr wenigen Kicker-Picks ist ein schwächeres Marktsignal als eine ähnlich platzierte ADP mit großer Stichprobe.

## Join-Regeln

Bevorzugte Spielerzuordnung:

1. dauerhaft bestätigtes Mapping von `source_player_id`
2. normalisierter Name plus Position
3. NFL-Team als zusätzliche Plausibilitätsprüfung

Die FFC-Spieler-ID ist eine Quellenkennung und keine Sleeper-ID.

## Direkter Abruf

```bash
python -m tools.external_source.fantasy_football_calculator --skip-unchanged
```

Der Befehl materialisiert die beiden bisherigen offensiven Rankings und das Kicker-Ranking. Das Kicker-Ranking verwendet dabei den bereits geladenen 8-Team-PPR-Payload und erzeugt keinen dritten API-Request.

Prüfmodi:

```bash
python -m tools.external_source.fantasy_football_calculator --dry-run
python -m tools.external_source.fantasy_football_calculator \
  --input ppr-8-team=/path/ppr.json \
  --input 2qb-10-team=/path/2qb.json \
  --dry-run
```

Der Fetcher lädt und validiert beide Source-Formate vollständig, bevor Dateien geschrieben werden. Netzwerk-, JSON-, Source-Identity-, Teamzahl-, Saison-, Sample-Freshness-, ID-, Positions- oder Plausibilitätsfehler beenden den Lauf ohne Veröffentlichung eines unvollständigen Vergleichs.

## Automatische Aktualisierung

Der bestehende GitHub-Actions-Workflow `FM • Ranking • FFC ADP` läuft täglich und kann manuell gestartet werden. Weil der Kicker-Materializer im bestehenden Fetcher hängt und der Workflow den vollständigen Provider-Bereich committed, ist kein zusätzlicher FFC-Workflow und kein zusätzlicher Netzwerkabruf erforderlich.

## Quellenübergreifende Auswertung

ADP ist ein Ranking, misst aber etwas anderes als die vorhandenen Quellen:

- FantasyPros: Expertenkonsens
- FantasyCalc: beobachteter Trade-Marktwert
- Fantasy Football Calculator: beobachtete Mock-Draftkosten

Vergleiche verwenden listenlängenabhängige Perzentile, niemals rohe Rang- oder Wertdifferenzen. Das Kicker-Ranking wird nur gegen andere Kicker-Rankings normalisiert und nicht in offensive Cross-Position-Perzentile gemischt.

## Attribution und Nutzung

Fantasy Football Calculator erlaubt die Nutzung der ADP-REST-API für persönliche und kommerzielle Zwecke, bittet um Attribution und weist darauf hin, dass die Daten nur einmal täglich aktualisiert werden. Bei nutzerseitiger Darstellung der Daten soll Fantasy Football Calculator sichtbar als Quelle genannt werden.

## Source Quality und aktuelle Observation

FFC trennt seit #613 den technischen Provider-Refresh von der Nutzbarkeit der einzelnen Rankings.

`source-contract.json` definiert pro Dataset:
- `minimum_usable_rows` als harte fachliche Untergrenze;
- `expected_minimum_rows` als erwartete Coverage;
- optionale phasenabhängige Erwartungen.

`observation.json` wird bei jedem technisch erfolgreichen Provider-Abruf neu geschrieben und enthält den kanonisch aufgelösten NFL Season Context sowie den aktuellen Zustand jedes FFC-Datasets. Mögliche Coverage-Zustände sind:
- `usable` — erfüllt die aktuelle Erwartung;
- `reduced_coverage` — unter Erwartung, aber oberhalb der absoluten Nutzbarkeitsgrenze;
- `insufficient_coverage` — unter der absoluten Nutzbarkeitsgrenze und deshalb nicht aktuell publizierbar.

Ein `insufficient_coverage`-Dataset ersetzt seinen letzten guten Ranking-Snapshot nicht. Zusätzlich trennt die Observation `sample_age_status` (current/stale) und `max_sample_age_days` (unverändert standardmäßig 45 Tage) von der Coverage. `publishable` ist nur bei nutzbarer Coverage und aktuellem Sample true. Ein technisch valider, aber alter Sample aktualisiert ausschließlich die Qualitätsbeobachtung, nicht den Ranking-Pointer, Raw-Latest oder die historische Ranking-Evidenz. Andere technisch valide und nutzbare FFC-Datasets werden unabhängig weiter publiziert. Technisch ungültige Antworten verhindern weiterhin die gesamte Veröffentlichung. Der bestehende Dry-Run meldet beide Qualitätsdimensionen ohne Writes und behält bei alten Samples Exit 1; der normale Refresh meldet bei technisch validen Antworten Erfolg und publiziert die Observation. Der gemeinsame Source-Quality-Validator prüft die beobachteten Fakten vor dem ersten Write und berechnet bei den Consumern das effektive Sample-Alter aus dem Enddatum zum expliziten UTC-As-of; auch ohne neuen Abruf bleibt ein Sample nicht dauerhaft aktuell. Legacy-Observations mit belegten Sample-Daten verwenden die unveränderte Standardgrenze von 45 Tagen.

Fantasy Operations liest die aktuelle Observation zusätzlich zum Last-Good-Pointer; Managed Roster, Player Signals und Movement schließen ausdrücklich nicht publizierbare Rankings als aktuelle Inputs aus. Das Freshness-Gate verlangt für die beiden aktiven offensiven FFC-Datasets eine aktuelle, zum technischen Success-Heartbeat passende Observation. Der bestehende Refresh-Heartbeat bindet die im selben Lauf aktualisierte Observation per SHA-256 und Observation-Zeitstempel. Fehlende, unveränderte oder nicht zum Heartbeat passende Evidenz kann keinen frischen Qualitätsstatus erzeugen. Ein frischer Heartbeat bei unbrauchbaren Daten wird als `unusable` (technischer `refresh_status=fresh`) ausgewiesen; die bestehende saisonale Relevanz-/Readiness-Policy bleibt unverändert. Der derzeit inaktive Kicker-Consumer wird nicht aktiviert. Alte Observations ohne Altersfelder bleiben im bisherigen Coverage-Vertrag lesbar.

Der Season Context wird aus dem kanonischen NFL Schedule abgeleitet. Für PPR und 2QB bleibt die absolute Mindest-Usability bei 50 Offense-Rows. Vor Beginn der Regular Season liegt die erwartete Population bei 80; in der Regular Season bei 50. Diese phasenabhängige Erwartung lockert technische Payload-Validierung nicht auf.
