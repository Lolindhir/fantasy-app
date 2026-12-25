# Trade Decision Record – D’Andre Swift an Marcel

> Lesbare Begleitfassung zum versiegelten [decision-record.json](decision-record.json). Keine Resultate des aktuellen Trades nach dem Abschluss werden in die Ex-ante-Bewertung aufgenommen.

## Metadaten

- Record-ID: `trade-2026-12-25-marcel-dandre-swift`
- Trade-ID: `sleeper-1442218301261373440`
- Transaktionsdatum: 25.12.2026 (Week 16, Playoffs)
- Erfasst / versiegelt: `2026-12-25T16:43:16.231Z`
- Ursprung: `contemporaneous` (am Ausführungstag, vor aussagekräftigem Outcome des Verkaufs)
- Status: `sealed` · dauerhafte Speicherung und Versiegelung ausdrücklich von Robert bestätigt.

## 1. Exakte Transaktion

| Mighty Giants / Robert erhalten | Ruhr Valley Packers / Marcel erhalten |
|---|---|
| Marcels Rookie 2nd 2027 – `2027_Rookie_R2_OO2` (erwartet 2.05 oder 2.06) | D’Andre Swift (RB, Sleeper-ID 6790) |
| Marcels FA 1st 2027 – `2027_Free_Agent_R1_OO2` (Robert: 1.05 erwartet) | – |

Beide Picks sind bei Robert, ursprünglich Marcel. Die endgültigen Pickpositionen bleiben in den kanonischen Daten **null**; die Slotangaben sind Roberts Erwartung, nicht nachträglich als fix eingetragen. Sleeper-ID `1442218301261373440`, Status complete; der FA-Pick wurde im Manual Overlay ergänzt und ist in Transactions/Drafts/League bestätigt. Keine Leihe, kein Rücktrade, keine sonstigen Assets.

## 2. Evidenzbasis

| ID | Quelle | Aussage |
|---|---|---|
| E1 | canonical_transaction: `public/data/Transactions.json#TransactionID=1442218301261373440 (blob 2105225ad9d6b64c61b7a67fe8b7ab1cceea06c2)` | Completed Sleeper_Manual transaction Week 16; Swift to Team 2 and both exact picks from Team 2 to Team 1. FA manual overlay commit 4b415fc3feebe19734846fd6a0863aab43811e63. Platform confirmation establishes executed facts, not later player outcome. |
| E2 | repository_snapshot: `public/data/Drafts.json (blob fcd4a9ac117ec66920f70f2aa383f47933e5230a); public/data/League.json (blob 79e6a59d564e1b90e53d0a41813f2857884b883c)` | Both picks open, OriginalOwnerRosterID 2, CurrentOwnerRosterID 1 and matching trade-history ID; both PositionInRound and OverallPick null. Robert stated the rookie would be 2.05 or 2.06 and FA 1.05; these are decision-time order expectations, not yet assigned canonical slots. |
| E3 | contemporary_chat: `user_supplied_whatsapp:2026-12-25:robert-marcel-swift-final` | Marcel expressed finals need, salary risk, reluctance to trade a first because of aging roster, protected Price/Charbonnet and suggested a loan. Robert rejected loan on integrity grounds, asked 2028 Rookie 1st + 2027 FA 2nd, declined Henry/low-pick alternatives, countered Rookie 2nd + FA 1st 2027. Marcel agreed 16:47 local and confirmed acceptance 17:08. |
| E4 | contemporary_chat: `conversation:2026-12-25:swift-trade-decision-and-calibration` | Robert explicitly wanted third place, no sale below value and retained Chicago hedge importance; after final agreement he requested a real final check. Before material outcome evidence, Robert explicitly confirmed exact execution-time decision confidence 3/5 (keeping Swift similarly defensible), outcome uncertainty 4/5 (pick returns vary), positive gut feeling. |
| E5 | market_snapshot: `data-source/market/market-value/fantasycalc/dynasty-superflex-ppr-8-team/snapshots/2026-12-25/ranking.csv (blob 4419456538cb93a050ef4164c09e225bd6b59589)` | Swift 2838, late Rookie 2nd 1615, Tucker 1159, late Rookie 4th 785. Generic eight-team SF/PPR proxy, not calibrated six-team salary-limited value; FA first has no direct market mapping. Gap to Swift 1223 in that proxy, versus 329 to match contemporaneous marked value of original outgoing assets. |
| E6 | contemporary_analysis: `conversation:2026-12-25:swift-trade-final-check; data-derived/player-valuation/nfl-reise/2026/week-15.json; public/data/League.json pretrade roster` | Week-15 through scored data: Swift 214.9 points/13 games (16.53 per game); salary 21,631,753 current and 25,614,903 projected. Top-20 replacement 8,144,648 / 11,523,280; net relief 13,487,105 / 14,091,623. Pre/post projected 2027 cap usage 487,044,326 / 472,952,703 at projected cap 440,284,255 (46,760,071 to 32,668,448 over). Existing rules; future draft salary and pending reform excluded. |
| E7 | contemporary_analysis: `conversation:2026-12-25:week-16-win-prob-v2-swap; public/data/MatchupProjections.json` | Conditional Week 16 estimates Swift 16.2832 vs Monangai 12.4546, -3.8286 expected points; Robert weekly win 27.36% to 24.18%, placement series 33.8% to 31.6%; Marcel Swift for Wilson weekly 21.2% to 26.4%, series 18.94% to 22.29%. Model not calibrated, independent player variance, W17 historical fallback does not fully price future lineup change; scenario estimates only. |
| E8 | repository_snapshot: `fantasy-management/decisions/MIGHTY_GIANTS_STRATEGY.md (2026-12-16); fantasy-management/analyses/2026/trades/2026-11-05-dennis-dandre-swift/decision-record.json; public/data/TradeReview.json through Week 15` | Targeted reload for 2027 contention; Swift already market-test candidate, no forced sale. Predecessor bought Swift for Tucker + Marcel's 2027 Rookie 4th. Available pre-sale TradeReview showed 64.2 Swift starter points and 12.3 Tucker starter points on Dennis roster, not a causal/net replacement gain. Earlier Monangai hedge thesis remains unchanged. This is prior-trade evidence, not outcome of current sale. |
| E9 | contemporary_analysis: `conversation:2026-12-25:free-agent-pick-calibration; public/data/Drafts.json#DraftKey=2026_Free_Agent` | 2026 FA 1.05 Dobbins, 1.06 Parker Washington, 2.05 Doubs, 2.06 Hubbard illustrate potentially useful player shelf, not projected availability or calibrated fair value in 2027. |

Die dokumentierten 2026er Markt- und Modelldaten sind datierte Entscheidungsevidenz; keine Bewertung des späteren Verkaufsresultats. Die heutige Nutzerkalibrierung ist ausdrücklich nicht die Note des Assistenten.

## 3. Entscheidungskontext

Robert verfolgt den gezielten Reload für 2027 und weiterhin Platz drei 2026. Marcel will im Finale unmittelbare RB-Produktion erhalten. Robert kann Swift mit Monangai teilweise kompensieren, verliert allerdings die wertvolle gemeinsame Chicago-Absicherung. Swift war zuvor kein zwingender Verkauf, sondern ein Marktsondierungs-Kandidat.

### Salary unter bestehenden Regeln

| Kennzahl | 2026 | 2027 projiziert |
|---|---:|---:|
| Swift Salary | 21,632 Mio. | 25,615 Mio. |
| Nachrückendes Top-20-Salary | 8,145 Mio. | 11,523 Mio. |
| Marginale Entlastung | **13,487 Mio.** | **14,092 Mio.** |
| Salary vor Trade | 440,459 Mio. | 487,044 Mio. |
| Salary nach Trade | 426,972 Mio. | 472,953 Mio. |
| Cap | 428,891 Mio. | 440,284 Mio. |

2027er Überhang reduziert sich von 46,760 auf 32,668 Mio. (ca. 30 %). Noch keine künftigen Pick-Verträge, Zugänge oder nicht beschlossenen Reformen eingerechnet. Ein Spielerplatz wird frei.

### Sportlicher Preis und Markt

- Swift: 214,9 Punkte in 13 Spielen, 16,53 PPG bis Week 15.
- Week 16: Swift 16,28 vs. Monangai 12,45; erwarteter marginaler Verlust ca. 3,83 Punkte, Wochenchance 27,36 → 24,18 %, Serie um Platz 3 ca. 33,8 → 31,6 %. Week 17 nur historischer Fallback; Modell nicht kalibriert, keine Garantie.
- FantasyCalc 25.12., 8-Team SF/PPR: Swift 2.838, später Rookie Second 1.615; Lücke 1.223. FA First hat keinen vergleichbaren direkten Marktwert. League-spezifische Salary-/Slotvorteile sind separat.
- FA-1.05 bietet plausibel eine relevante Auswahl, aber 2026er Shelf-Beispiele sind keine Garantie für 2027.

## 4. Ex-ante-Thesen (noch nicht bewertet)

### T1 – season

Under the existing salary model and pretrade roster, permanently moving Swift frees approximately 14.09m projected 2027 marginal top-20 salary and one player slot before spending the acquired picks; this expands practical retention flexibility.

Prüfbedingungen:
- Recomputed pre/post cap at comparable inputs shows materially smaller marginal relief.
- Replacement acquisitions/contracts consume the relief without meaningful retained-player or roster flexibility; distinguish model or rule changes from original arithmetic.

### T2 – asset_lifecycle

The rookie second plus FA first in 2027 can create sufficient actionable talent or trade optionality to justify Swift's current dynasty value and contribute to the reload; the FA shelf must be meaningful rather than assumed equivalent to a rookie first.

Prüfbedingungen:
- Both available shelves or realized onward options are materially weaker than the foregone Swift retention/trade alternative at the applicable decision point.
- Picks cannot be used or monetized without losing more valuable roster assets; evaluate actual possible alternatives not just drafted player hindsight.

### T3 – immediate

Keeping Monangai and existing depth limits the immediate third-place marginal loss; simplified Week 16 substitution estimated -3.83 points, with the series estimate only a partial scenario.

Prüfbedingungen:
- Available alternatives cannot legally or credibly replace Swift in the remaining matchup.
- Comparative usable lineup evidence materially exceeds the expected loss; assess role/availability and opportunity, not a single lucky touchdown.

### T4 – season

Foregoing the Chicago tandem reduces insurance but is acceptable if retained Monangai and other RBs plus obtained assets/cap flexibility sustain competitive 2027 starting quality.

Prüfbedingungen:
- Chicago role split/absence exposes a material persistent shortage that keeping Swift would reasonably have prevented.
- Competitive 2027 RB coverage requires a costly replacement that outweighs the retained cap/pick optionality.

### T5 – asset_lifecycle

Finals demand allows a permanent sale at the agreed minimum construction without surrendering extra assets or taking back aging salary; the sale should be assessed independently of the favorable initial purchase, with portfolio chain evaluated separately.

Prüfbedingungen:
- Contemporaneously realistic superior alternative was overlooked, or the two-pick package is materially below Swift's achievable standalone return after cap/slot adjustment.
- Linked purchase-to-sale transformation fails to create meaningful pick optionality relative to Tucker plus original fourth, after accounting for actual Swift usable production and opportunity cost.

Einzelne Thesis-Confidence-Werte wurden nicht separat von Robert bewertet und bleiben `null`.

## 5. Alternativen und geschützte Assets

- **Keep Swift and Monangai through playoffs and into offseason; consider selling later or retaining Swift.** Comparable defensible path, but concrete finals-buyer offer and cap/draft flexibility gained now; no need to sell below floor. (`less_preferred`)
- **2028 Rookie first + 2027 FA second (opening price).** Marcel explicitly reluctant to lose a rookie first with his aging roster; no acceptance. (`unavailable`)
- **2027 Rookie second + Robert's returned 2027 FA fourth + Marcel's 2028 FA third.** Robert preferred higher-quality picks to quantity and countered for FA first. (`rejected`)
- **Rookie second + package involving Derrick Henry.** Henry at age 32 posed age/retention salary risk and was less attractive than picks; precise package never specified. (`rejected`)
- **Price or Charbonnet, potentially with picks.** Marcel deliberately retained duo; direct player package not agreed; Price uncertainty and Robert preferred picks. (`unavailable`)
- **Temporary Swift loan for average FA pick.** Both commissioners acknowledged integrity concern; permanent trade only. (`rejected`)
- **2027 rookie first or alternative 2028 pick constructions.** First-round concession unlikely and no concrete other acceptable offer; 2027 double-pick counter was accepted. (`not_pursued`)

Bewusst behalten: **Kyle Monangai** (Sleeper 12534), kein weiterer eigener Spieler oder eigener Pick als Gegenleistung. Keine Änderung der übergeordneten Strategie.

## 6. Price Ceiling / Walk-away

Verkäuferseitige Untergrenze: 2027er Rookie Second + FA First von Marcel, ohne weitere Abgänge oder übernommenes Salary. Wunschpreis beim Einstieg: 2028er Rookie First + 2027er FA Second. Keine weiteren Nachlässe; Halten war eine vergleichbar vernünftige Alternative. Einhaltung: `at` (Untergrenze erreicht). Keine Leihkonstruktion.

## 7. Bekannte Risiken

- **R1:** Swift remains a productive RB and may outperform Monangai and other RB depth in the rest of 2026 and beyond; viable alternative was to keep him. (Wahrscheinlichkeit: medium; Auswirkung: high).
- **R2:** 2027 rookie and FA picks are contingent on actual draft shelves; late second may yield no durable starter, FA first may lose value with changed cut patterns. (Wahrscheinlichkeit: high; Auswirkung: high).
- **R3:** Loss of Chicago hedge exposes Robert to Monangai role limitations or injury; same-team holding previously served as insurance. (Wahrscheinlichkeit: unknown; Auswirkung: high).
- **R4:** Projected salary and reform uncertainty: current relief is marginal Top-20 arithmetic, not guaranteed final cap or automatic compliance; future contracts can consume it. (Wahrscheinlichkeit: high; Auswirkung: medium).
- **R5:** Win-prob model uncalibrated; W17 effect incomplete, Monangai and other lineup roles uncertain; third-place cost may be larger than modeled. (Wahrscheinlichkeit: unknown; Auswirkung: medium).
- **R6:** Generic external value proxy differs from six-team league, FA picks not mapped. Cheap original acquisition may create mental accounting anchor; a chain profit does not prove current sale fair. (Wahrscheinlichkeit: unknown; Auswirkung: high).

## 8. Entscheidungszustand

| Skala | Robert, am Ausführungstag bestätigt |
|---|---|
| Decision Confidence | **3/5 – knapp**: Swift behalten wäre ähnlich vertretbar |
| Outcome Uncertainty | **4/5 – hoch**: große mögliche Streuung der Pick-Erträge |
| Bauchgefühl | **positiv** (`positive`) |
| Decision Margin | `close` (aus explizit gewählter Antwort) |
| Provenienz | `direct_contemporaneous` |

Confidence-Treiber: 2027er Pickqualität, marginale Cap-Entlastung, Monangai. Zweifel: etablierte RB-Produktion und Backfield-Hedge gegen zwei unsichere Picks. Mögliche Bias-Risiken: Einstandspreis/Ankereffekt aus der Kaufkette, jüngste Produktion, Platz drei und zeitliche Nähe zum Kickoff; keine diagnostizierten Prozessfehler. Robert wollte weder unter Wert verkaufen noch Marcel in eine übereilte Entscheidung drängen.

## 9. Asset-Kette

- 02.09.: FA 4.04 → Marcel Rookie 4th 2027 (`sleeper-1400904559005532160`).
- 05.11.: Tre Tucker + dieser Rookie 4th → Swift ([vorheriger versiegelter Record](../2026-11-05-dennis-dandre-swift/decision-record.md), `sleeper-1424008779854282752`).
- 25.12.: Swift → Marcel Rookie Second + FA First 2027.

Zum Verkaufszeitpunkt waren 64,2 Swift-Starterpunkte seit Erwerb bis Week 15 dokumentiert, gegenüber 12,3 Starterpunkten Tuckers bei Dennis (kein kausaler Netto-Vergleich). Mark-to-market der früher abgegebenen Assets 1.944; Rookie Second 1.615, Differenz 329 vor dem FA-Pick. Günstiger Kauf ist keine hinreichende Rechtfertigung für den einzelnen Verkauf. Keine Behauptung, diese Kette sei im November schon geplant gewesen.

## 10. Review-Plan

- **season_end:** 2026 fantasy playoffs complete – Compare immediate lineup replacement and third-place cost; no final grade for unresolved picks.
- **asset_resolution:** Each acquired 2027 pick obtains exact slot, is exercised or traded onward – Resolve actual pick shelf, value and retention constraints, track both pick lifecycles separately.
- **year_1:** End 2027 fantasy season – Assess Swift/Monangai and replacement starter/cap value, 2027 competitive rebuild/reload and combined chain, with process/outcome separate.
- **ad_hoc:** Material Chicago role/injury shift or adopted salary reform affecting original thesis – Re-evaluate impacted thesis using later evidence in separate review only.

Keine Review-Automation eingerichtet, keine späteren Outcomes oder Prozessnoten in diesen Record aufgenommen.

## 11. Seal und Corrections

- Exakte Assets, Ownership und Transfer überprüft; endgültige Slotnummern noch nicht zugewiesen.
- Direkte Bestätigung des Entscheidungszustands, testbare Thesen, Risiken, Alternativen und Verhandlungsgrenze dokumentiert.
- Versiegelt am `2026-12-25T16:43:16.231Z`; `sealed_with_user_confirmation: true`.
- Corrections: keine. Nach Seal nur protokollierte faktische Korrekturen; spätere Bewertungen ausschließlich in separaten Reviews.
