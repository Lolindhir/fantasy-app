# Fantasy Operations Source Freshness Gate

## Zweck

Das Source Freshness Gate trennt drei Fragen, die nicht vermischt werden dürfen:

1. **Wurde eine überwachte Fantasy-Operations-Quelle im aktuellen Morgenzyklus technisch erfolgreich geprüft?**
2. **Hat sich ihr Inhalt gegenüber dem letzten gespeicherten Stand verändert?**
3. **Sind die aktuell beobachteten Daten fachlich nutzbar?**

Ein erfolgreicher Abruf mit unverändertem Inhalt ist technisch frisch. `--skip-unchanged` darf deshalb niemals als Fehler- oder Stale-Signal interpretiert werden. Für FFC muss zusätzlich die aktuelle, exakt zum Heartbeat passende Qualitätsbeobachtung nutzbar sein.

## Verträge

Konfiguration:

`fantasy-management/automation/source-freshness-gate.json`

Erfolgs-Heartbeats der überwachten Morgenquellen:

`data-source/market/_status/*.json`

Deterministischer Output:

`fantasy-management/generated/operations/source-freshness.json`

Builder und Schema:

- `fantasy-management/_ai/scripts/write_source_refresh_heartbeat.py`
- `fantasy-management/_ai/scripts/build_source_freshness_gate.py`
- `fantasy-management/_ai/schemas/source-freshness-gate.schema.json`

## Refresh-Bestätigung

FantasyPros, FantasyCalc, Fantasy Football Calculator, FFToday, CBS Sports und Sleeper Trending liefern für den 07:00-Monitoring-Zyklus eine explizite erfolgreiche Refresh-Bestätigung. Der Heartbeat enthält mindestens:

- Source-ID;
- Workflow-ID/Name;
- `status = success`;
- tatsächlichen `checked_at`-Zeitpunkt;
- Europe/Berlin-Datum;
- Triggerart;
- `content_changed`;
- die vom Workflow verantworteten Source-Pfade.

Der Heartbeat wird erst nach erfolgreichem Fetch geschrieben. Scheitert ein Fetch, bleibt der letzte erfolgreiche Heartbeat unverändert. Das Freshness Gate darf daraus nur ableiten, dass der aktuelle Zyklus **nicht erfolgreich bestätigt** ist; ohne expliziten neuen Failure-Heartbeat darf es keinen konkreten technischen Fehlergrund erfinden.

`content_changed = false` bedeutet ausdrücklich nicht `stale`. Es bedeutet: Die Quelle wurde erfolgreich neu geprüft, aber der normalisierte Inhalt war unverändert.

## App-Quellen und Cross-Context-Grenze

`public/data/Players.json`, `public/data/League.json` und die weiteren unter `public/data/` veröffentlichten App-Datensätze sind kanonische App-Inputs. Fantasy Management konsumiert sie read-only und darf auf veröffentlichte Änderungen reagieren. **Players und League sind bewusst keine Quellen im Fantasy-Operations-Freshness-Gate.**

Die Workflows `APP • Data • Players` und `APP • Pipeline • League Live` schreiben keine Fantasy-Management-Heartbeats. Ihre Generierung, Schedules und Veröffentlichung dürfen nicht von Fantasy-Management-Skripten, -Dateien oder -Runtime-State abhängen. Der League-App-Workflow behält ausschließlich seinen regulären Zehn-Minuten-Refresh und den manuellen App-Start; ein zusätzlicher Fantasy-Management-spezifischer 06:35-Refresh existiert nicht.

`public/data/Timestamps.json` bleibt App-Provenienz dafür, wann sich einzelne generierte App-Datensätze zuletzt inhaltlich verändert haben. Diese Zeitstempel sind kein Fantasy-Operations-Freshness-Gate und dürfen das Monitoring nicht als paralleler App-Health-Vertrag blockieren. Fantasy Operations verwendet den jeweils aktuell auf `main` veröffentlichten App-Stand als Input.

Falls künftig eine zusätzliche Fetch-Erfolgs- oder Freshness-Prüfung für App-Daten im Fantasy-Management-Kontext gewünscht wird, muss sie auf der Consumer-Seite unabhängig von der App-Produktionspipeline umgesetzt werden. Änderungen an App-Generatoren, App-Workflows, deren Scheduling oder Veröffentlichung benötigen eine ausdrückliche Freigabe der konkreten Cross-Context-Änderung.

## Morgenzyklus

Für die im Gate konfigurierten Heartbeat-Quellen gilt im 07:00-Monitoring-Zyklus:

- der erfolgreiche Heartbeat muss zum aktuellen Europe/Berlin-Kalendertag gehören;
- er muss nach dem für die Quelle konfigurierten lokalen Mindestzeitpunkt liegen;
- der Heartbeat darf nicht älter als das konfigurierte Maximalalter sein.

Für die externen Ranking-/Projection-/Activity-Quellen beginnt das relevante Fenster ab 05:00 Europe/Berlin.

Damit zählt beispielsweise ein erfolgreicher unveränderter 05:32-FantasyCalc-Refresh als frisch, ein Heartbeat vom Vorabend oder vom Vortag aber nicht.

## Gate-Status

Jede konfigurierte Quelle erhält genau einen Status:

- `fresh`: aktuelle erfolgreiche Refresh-Bestätigung und, soweit konfiguriert, nutzbare aktuelle Qualitätsbeobachtung liegen vor;
- `stale`: ein vorhandener bestätigter Stand erfüllt das aktuelle Zeitfenster/Maximalalter nicht;
- `missing`: erforderlicher Heartbeat fehlt;
- `failed`: ein expliziter nicht erfolgreicher Heartbeat liegt vor, falls ein Workflow dies künftig schreibt;
- `invalid`: Heartbeat oder erforderliche Qualitätsbeobachtung ist strukturell, zeitlich oder durch fehlende eindeutige Bindung nicht vertrauenswürdig;
- `unusable`: der Refresh ist technisch frisch, aber mindestens ein für diesen Gate-Eintrag konfiguriertes Dataset ist fachlich nicht nutzbar.

Der Gesamtstatus ist:

- `ok`: alle erwarteten Quellen sind `fresh`;
- `degraded`: mindestens eine nicht-blockierende Quelle ist nicht frisch;
- `blocked`: mindestens eine als Blocking Input konfigurierte Quelle ist nicht frisch.

Im aktuellen Produktionsvertrag sind alle sechs überwachten Fantasy-Operations-Quellen nicht-blockierend. Ein fehlender oder veralteter externer Source-Heartbeat führt deshalb zu `degraded`, kann aber weiterhin `no_event_conclusion_allowed = false` setzen. App-Daten wie League und Players werden nicht über diesen Mechanismus zu Blocking Inputs erklärt.

## Monitoring-Verhalten

`source-freshness.json -> monitoring` ist vor jeder Interpretation von `free-agent-movement-events.json` zu lesen.

### `decision = proceed`

Normales Monitoring ist zulässig. `event_count = 0` darf als belastbarer No-Event-Befund für die abgedeckten deterministischen Signalfamilien behandelt werden.

### `decision = proceed_degraded`

Monitoring darf nur für die weiterhin frisch unterstützten Bereiche laufen. Die in `affected_signal_families` genannten Bereiche sind ausdrücklich eingeschränkt.

Insbesondere gilt:

> Wenn `no_event_conclusion_allowed = false`, darf `free-agent-movement-events.json -> event_count = 0` nicht als „keine relevante Veränderung“ interpretiert werden.

Der korrekte Befund ist dann: kein Event aus dem aktuell materialisierten Stand, aber die Vollständigkeit des aktuellen Source-Zyklus ist nicht bestätigt.

### `decision = block`

Der Builder unterstützt weiterhin Blocking Inputs für zukünftige ausdrücklich konfigurierte Quellen. Existiert ein solcher nicht frischer Blocking Input, ist normales Daily Monitoring zu unterlassen und ausschließlich die blockierende Datenqualitäts-/Freshness-Ursache sichtbar zu machen.

League und Players gehören nicht zu diesen blockierenden Freshness-Grundlagen; ihre veröffentlichten App-Datensätze bleiben read-only konsumierte Inputs.

## Konsolidierte Morgen-Pipeline

Seit #947 gibt es genau einen zentralen Scheduler-Target `fm-daily` um 05:20 Europe/Berlin. Die sechs Provider-Jobs laufen parallel und der Materializer folgt auch bei Teilfehlern. Ein Source- oder Heartbeat-only-Push erzeugt keinen zweiten Materializer-Lauf. Relevante andere Inputs und Materialisierungsänderungen können weiterhin den bestehenden Push-Pfad auslösen; die genaue Entscheidung gehört dem versionierten Trigger-Resolver.

Der frühere separate 06:45-Catch-up ist entfallen. `morning_cycle.refresh_target_time` dokumentiert den bestehenden Scheduler-Termin; der Legacy-Wert `catch_up_time` ist für neue Reports null. Er ist kein Ausführungs- oder Readiness-Trigger. Der Scheduler behält seine bestehenden Retry- und manuellen Recovery-Pfade; Push-Erfolg allein erfüllt den täglichen Provider-Slot nicht.

Für den 07:00-Consumer gilt ausschließlich der tatsächlich veröffentlichte kanonische Operations-State. Der Consumer liest `source-freshness.json` und beachtet `decision`, `no_event_conclusion_allowed`, `blocking_source_ids`, nicht frische Quellen und `affected_signal_families`; aus einer Uhrzeit allein darf keine Readiness abgeleitet werden.

## Materialisierungs-Observability

`FM • Pipeline • Daily` (Job `materialize`) schreibt bei jedem ausgeführten Materializer-Lauf eine kompakte Laufzeitübersicht in das GitHub-Actions-Run-Summary. Für Push-Trigger werden dabei getrennt ausgewiesen:

- Trigger-/Source-Commit-Zeitpunkt → Start des Materializer-Jobs;
- Start des Materializer-Jobs → erfolgreicher Publish des kanonischen Operations-State;
- Trigger-/Source-Commit-Zeitpunkt → erfolgreicher Publish insgesamt.

Zusätzlich werden Trigger-Grund, Trigger-Commit, veröffentlichter Materializer-Commit und die absoluten Zeitpunkte ausgewiesen. Bei Schedule- oder Manual-Runs ist eine Source-Commit-Latenz nicht definiert und bleibt ausdrücklich `n/a`.

Diese Werte sind **nur Observability**. Sie werden nicht in `source-freshness.json` persistiert, verändern weder `decision` noch `no_event_conclusion_allowed` und dürfen niemals als Ersatz für Success-Heartbeats oder das Freshness Gate verwendet werden.

## Sicherheitsprinzipien

- Freshness ist kein Spielerwert und keine Empfehlung.
- Fehlende Frische darf nie als negatives Spielersignal interpretiert werden.
- Letzte gute Source-Daten bleiben erhalten, wenn ein Refresh nicht bestätigt ist.
- Das Gate erfindet keinen konkreten Fehlergrund aus einem fehlenden Heartbeat.
- Ein unveränderter, technisch erfolgreich geprüfter und fachlich nutzbarer Source-Stand bleibt nutzbar.
- Ein Content-Timestamp ist nicht automatisch ein Fetch-Erfolgsnachweis.
- Fantasy Management darf für eigene Freshness-Zwecke keine App-Produktionspipeline zur Laufzeitabhängigkeit machen.
- `event_count = 0` ist nur dann ein belastbarer No-Event-Befund, wenn `no_event_conclusion_allowed = true`.

## Season-aware Freshness und Dataset-Usability

Technische Source-Freshness, Dataset-Coverage und Consumer-Criticality sind getrennte Achsen.

- Ein technisch erfolgreicher Abruf mit gültigem HTTP-/JSON-/Schema-/Plausibilitätsvertrag darf als erfolgreicher Source-Refresh bestätigt werden, auch wenn ein einzelnes Dataset aktuell zu wenig Coverage für die fachliche Nutzung besitzt.
- Ein Dataset mit `insufficient_coverage` darf dadurch nicht automatisch aktuell nutzbar werden. Der letzte gute normalisierte Snapshot bleibt erhalten, aber eine aktuelle Source-Observation muss den Dataset-Zustand explizit als nicht nutzbar markieren.
- Fantasy Operations darf einen solchen Last-Good-Snapshot nicht still als aktuellen Input konsumieren, sobald die konfigurierte Observation fehlt oder die gemeinsam validierten Sample-Fakten seine Usability verneinen. Das Sample-Alter wird bei jeder Auswertung aus dem Sample-Enddatum und dem expliziten UTC-Auswertungszeitpunkt berechnet (Operations-Run-Instant bzw. Gate-Zeitpunkt; historischer Replay mit eigenem As-of). Ein am Beobachtungstag 45 Tage altes Sample wird am Folgetag auch ohne neue Provider-Datei unbrauchbar; die Consumer-Fingerprints berücksichtigen den Usability-Wechsel statt eines täglichen Uhr-Ticks.
- Jeder produktive Provider-Heartbeat enthält additiv `run_id` und `run_attempt` des tatsächlich ausführenden GitHub-Runs sowie dessen Trigger. Legacy-Heartbeats bleiben als historische Evidenz lesbar, beweisen für die neue Workflow-Health-Zuordnung aber keine eindeutige erfolgreiche Ausführung.
- `source-freshness.json` bewertet technische Refresh-Bestätigung und konfigurierte Dataset-Usability getrennt. FFC bindet die im aktuellen Abruf geänderte Observation mit SHA-256 und Observation-Zeitstempel an den Success-Heartbeat; beide aktiven offensiven Datasets müssen für den Status `fresh` nutzbar sein. Bei unbrauchbaren Daten bleibt `refresh_status=fresh`, aber der Gate-Status ist `unusable`. Der Kicker-Consumer bleibt inaktiv im aktuellen Katalog.
- Die Monitoring-Criticality darf aus einem kanonischen NFL-Domain-Context abgeleitet werden. Der Scheduler bestimmt weiterhin nur die Ausführungsgelegenheit und keine fachliche Saisonphase.

Für FFC ist der erste produktive Vertrag:
- vor Beginn der Regular Season bleibt `redraft_adp` ein No-Event-relevanter Input;
- während der Regular Season bleibt FFC sichtbar und wird weiter refreshed, ist für Daily Free-Agent-No-Event aber `secondary`; ein fehlender FFC-Heartbeat degradiert den Freshness-Status, blockiert jedoch nicht die No-Event-Aussage;
- in Postseason bzw. nach Ende der Regular Season wird FFC für diesen Freshness-Consumer aus der erwarteten Population genommen;
- die Phase stammt aus dem kanonischen NFL Schedule unter `data-source/nfl/schedules/<season>.json`, nicht aus Sleeper- oder Workflow-Kalenderheuristik.

Diese Policy ändert keine Validierungsgrenze. Malformed Payload, falsche Source-Identity, ungültige Teamzahl oder mathematisch inkonsistente Playerdaten bleiben technische Fehler und erzeugen keinen Success-Heartbeat. Ein strukturell valides Sample jenseits der unveränderten Altersgrenze (standardmäßig 45 Tage) ist dagegen ausdrücklich nicht publizierbar, kann jedoch als technische Beobachtung mit `sample_age_status=stale` erfasst werden. Der letzte gute Ranking- und Raw-Stand bleibt erhalten.

## Consumer Activity Contract

`source-freshness.json` veröffentlicht zusätzlich zum Source-Readiness-State den aktuellen Fantasy-Operations-Consumer-State unter `consumer_activity`.

Der Contract wird aus demselben kanonischen NFL Season Context abgeleitet und verwendet genau drei fachliche Relevanzwerte:

- `required` — der Consumer gehört in dieser Phase zum normalen Operations-Prozess und soll bei erlaubter Freshness ausgeführt/interpretiert werden;
- `secondary` — der Consumer bleibt fachlich aktiv und darf laufen, ist aber kein verpflichtender Kernbestandteil der Phase;
- `inactive` — der Consumer ist in dieser Phase fachlich nicht aktiv.

Runtime-Status:

- `active_ready` — Phase aktiv und globaler Freshness-State `ok`;
- `active_degraded` — Phase aktiv, Monitoring darf trotz degradiertem Freshness-State weiterlaufen;
- `blocked_by_freshness` — Phase aktiv, aber Freshness blockiert die Ausführung;
- `inactive_by_policy` — die Phase deaktiviert den Consumer unabhängig von technischer Freshness.

`inactive_by_policy` ist **kein technischer Fehler** und **kein No-Event-Befund**. Für ein inaktives Modul gilt deshalb `execution_allowed=false` und `no_event_conclusion_allowed=null`. Der Consumer muss vor dem Lesen/Interpretieren seiner Event- oder Target-Artefakte still beenden.

Der erste produktive Consumer-Policy-Satz liegt übergangsweise in `fantasy-management/automation/source-freshness-gate.json -> consumer_activity`. Diese physische Lage ist bewusst nicht die endgültige Shared-Data-Struktur; die Semantik soll beim späteren Data-Platform-Cutover unverändert mitwandern.

Aktuelle Policy:
- `free-agent-daily-monitoring`: vor und während der Regular Season `required`; Postseason und `post_regular_season` `inactive`;
- `kicker-daily-monitoring`: vor der Regular Season `secondary`, während der Regular Season `required`, Postseason und `post_regular_season` `inactive`.

Scheduler und Workflow-Zeitpläne bestimmen weiterhin nur Ausführungsgelegenheiten. Sie dürfen diese Domain-Policy nicht duplizieren.
