# Owner Profiles

Purpose: human-readable manager profiles for Fantasy Management trade, roster and negotiation analysis.

Use together with:

- `owner-registry.json` for owner and TeamID resolution
- `trade-negotiation-history.md` for historical discussions and outcomes
- current `public/data/League.json` for rosters, picks, salary/cap and standings
- `fantasy-management/analyses/2026/drafts/2026-07-13_2024-startup-draft-retrospective.md` for the multi-year draft evidence base

Do not treat these profiles as permanent truth. Update them when new trade talks, decisions or repeated behavior provide better evidence. Draft tendencies and negotiation tendencies are separate: a confirmed draft pattern does not automatically prove how a manager negotiates trades.

Human-facing manager references follow `owner-registry.json`: use Robert, Marcel, Flo, Jan, Dennis and Tim by default. Add the current team name in parentheses only when the franchise identity is relevant.

## Evidence levels

- **Confirmed:** repeated across multiple independent decisions, or directly stated by the manager in a way that is highly diagnostic of future interaction.
- **Provisional:** plausible pattern with more than one signal, but not yet stable enough for strong prediction.
- **Candidate:** single or weak signal that should only be watched.

## Negotiation evidence source note

On 2026-08-14 Robert supplied WhatsApp text exports for Marcel, Flo, Jan, Tim and Dennis. The direct text messages through July 2026 were used to enrich the negotiation sections below and `trade-negotiation-history.md`.

On 2026-08-18 Robert additionally supplied the complete Antonio Williams negotiation with Jan from 2026-08-17 to 2026-08-18. That current exchange was used to update Jan's process evidence and Robert's negotiation-style evidence below.

On 2026-09-02 Robert additionally supplied the complete live-FA-draft trade exchange with Marcel around 2026 FA 4.04 and AJ Barner. That exchange was used to update Marcel's negotiation and target-conviction evidence below.

On 2026-12-25 Robert supplied the Swift championship trade negotiation with Marcel. The dated offer path and confirmed transaction are preserved in [trade-negotiation-history.md](trade-negotiation-history.md#2026-12-25--marcel--teamid-2--swift-for-2027-rookie-2nd-and-fa-1st); only corroborated tendencies and explicitly contextual new evidence are incorporated here.

- Treat paraphrased historical player/value statements as beliefs at the time of the conversation, not as current player truth.
- `<Medien ausgeschlossen>` content was not reconstructed and must not be inferred.
- Private non-Fantasy conversation is not part of the league context.
- The raw WhatsApp exports and later supplied private chats are not stored in the repository; only the Fantasy-relevant distilled context is persisted.

## TeamID 1 / Robert (Mighty Giants)

Known references:

- Robert
- Lolindhir
- Mighty Giants

Perspective:

- Default user perspective.
- Analyze recommendations from TeamID 1 unless the user explicitly asks for another perspective.

Stable format context:

- 6 teams, PPR, 2QB, 2TE and 4Flex.
- Re-check current roster, picks, cap/salary and league phase before dynamic recommendations.

Draft and roster-construction tendencies:

- **Confirmed, high confidence:** Uses draft-pick trades and later moves aggressively to consolidate into premium assets and targeted positional advantages.
  - Startup evidence: trade from 1.02 to 1.01 for Patrick Mahomes; later trade-ups for Trey McBride, Kenneth Walker and Joe Mixon.
  - Current portfolio evidence: low raw Startup retention but an elite retained core plus later additions such as Breece Hall, Ladd McConkey, Jaylen Waddle and George Pickens.
- **Confirmed, high confidence:** Adapts positional strategy to the current roster instead of following a permanent position bias.
  - 2024 Startup: premium QB and young WR concentration.
  - 2025 Rookie: aggressive investment in two young Tight Ends.
  - 2026 Rookie: Jeremiyah Love plus additional RB roles after the WR room had become exceptionally deep.
- **Confirmed, high confidence:** Explicitly weighs neutral market value against team-specific fit and preserves the reasoning for later review.
  - Examples: Bell over Antonio Williams and Kaelon Black over Zachariah Branch.
- **Provisional, medium confidence:** Tends to prefer consolidation and ceiling over retaining broad replacement-level depth.

Negotiation tendencies:

- **Confirmed, high confidence:** Negotiates analytically and unusually transparently. Robert commonly explains his player evaluation, roster logic, salary implications, draft alternatives and why the proposed deal could work for the counterparty as well as for Mighty Giants.
  - In the April/May 2026 Hall talks Robert explicitly acknowledged that he may be sharing more evaluation detail than a trade partner normally would because he enjoys the discussion.
  - This transparency materially strengthened rapport with Marcel, who repeatedly praised the open exchange.
- **Confirmed, high confidence:** Prefers iterative problem-solving over a single take-it-or-leave-it offer.
  - Robert is comfortable changing the construction from player-for-player to multi-player packages, rookie-pick swaps, Free-Agent-Draft pick swaps and future picks when that helps bridge a value gap.
  - The Hall/Odunze and Fannin negotiations both required several iterations before a mutually acceptable construction appeared.
- **Confirmed, high confidence:** Uses the counterparty's actual roster construction and cap situation as part of the pitch.
  - Examples include Warren to Jan as a cap-saving RB fit, Marks to Tim as Montgomery insurance, and multiple pre-deadline offers to Marcel designed around the Top-20 salary-cap mechanism.
- **Confirmed, high confidence:** Friendly persistence is part of Robert's normal style.
  - He uses low-pressure follow-up pings such as "kein Stress", usually accepts explicit refusals without argument, and may revisit a target later if the context changes.
  - This helped produce a later Fannin agreement with Tim, but the cadence should still be calibrated to the counterparty.
- **Confirmed, high confidence:** Protects a small set of internally critical assets even while trading aggressively.
  - During 2026 talks he explicitly kept Loveland, MHJ, his premium Rookie firsts and FA 1.01 off the table in relevant negotiations.
  - He is willing to pay above his neutral estimate or accept the upper end of his pre-defined fair range for a target when roster fit or personal conviction justifies it. The Fannin reacquisition and the later FA 3.04 payment for Antonio Williams are direct examples.
- **Confirmed, high confidence:** Communication detail must be adapted by manager.
  - Marcel actively enjoys the deep-dive style.
  - Dennis explicitly said the initial highly detailed 2026 offer overwhelmed him and delayed his response.
  - Flo's uncertainty was driven more by roster/rule state than by a lack of argument; more detail did not resolve the timing issue.
  - With Jan, concise availability/price exchanges closed both Pickens and Antonio Williams quickly once Jan's threshold was met.
  - Tim engages with rationale but responds best when the package fits his long-term thesis rather than merely offering veteran floor.
- **Provisional, medium-high confidence:** Robert values successful execution and trade-partner rapport enough that he does not need to optimize every acceptable deal for the final marginal concession.
  - In the Antonio Williams negotiation, Robert explicitly preferred making the trade at FA 3.04 once Jan named that fair threshold rather than continuing to bargain despite having considered a lower opening price.
  - This is consistent with the stronger Fannin reacquisition, where Robert knowingly paid for a conviction target rather than optimizing only against neutral market value.

Practical guardrail for future Robert trade messages:

- Do not use one universal message template.
- Start concise with Dennis and Jan, expand only if they engage.
- Use full analytical collaboration with Marcel.
- With Flo, first resolve whether the player is genuinely available and whether he is ready to trade under the current roster/cap state.
- With Tim, lead with how the asset supports his stated long-term roster plan and specific positional/target convictions.
- Preserve an internal ceiling before outreach; once a counterparty's clean threshold is already inside that ceiling, Robert may intentionally prioritize execution over negotiating solely for a marginal discount.

## TeamID 2 / Marcel (Ruhr Valley Packers)

Known references:

- Marcel
- Marci0231
- Ruhr Valley Packers
- Fighting Childish

Draft and roster-construction tendencies:

- **Confirmed, high confidence:** Prioritizes Running Backs and Tight Ends more aggressively than the neutral market when he sees scarcity, role value or immediate production.
  - Startup evidence: Breece Hall, De'Von Achane, Rachaad White, Travis Kelce, Derrick Henry and multiple later RBs.
  - 2025/2026 evidence: Mason Taylor, Eli Stowers, Jadarian Price und Mike Washington.
  - In the 2026 live FA draft he actively traded up for AJ Barner, explicitly confirming Barner as his target and framing the move as improving his TE starting position alongside Dalton Schultz.
- **Confirmed, high confidence:** Accepts veteran age and handcuff risk when it raises immediate contender production.
  - Startup examples: Kelce, Henry, Deebo Samuel, Cooper Kupp and James Conner.
  - 2026 example: Mike Washington as a Jeanty-handcuff and possible trade chip.
  - On 2026-12-25 he explicitly described Jadarian Price and Zach Charbonnet as a deliberately retained RB duo and preferred keeping it intact even while pursuing a finals RB upgrade. This reinforces portfolio/insurance value but does not make either player permanently unavailable.
- **Confirmed, medium-high confidence:** Often waits on additional quarterback depth after securing one premium anchor.
  - Startup: Josh Allen first, then Bryce Young, Brock Purdy and Bo Nix substantially later.
- **Provisional, medium confidence:** Is willing to trade out of young high-liquidity assets for immediate lineup strength when contending.

Negotiation tendencies:

- **Confirmed, high confidence:** Marcel enjoys detailed, transparent, collaborative negotiation and treats the negotiation process itself as part of the game.
  - In the Hall talks he spent long stretches researching rosters, draft positions and external rankings, openly shared his reasoning and asked Robert for the same.
  - He explicitly said he appreciated the open communication and back-and-forth, called Robert a cooperative and likeable trade partner after the deal, and later contrasted this positively with less constructive negotiations elsewhere.
  - On 2026-09-02 he again explicitly said that trading itself was fun immediately after completing the FA 4.04 deal.
  - He is a good target for long-form reasoning rather than a minimal offer-only message when he has time to engage.
  - On 2026-12-25 he explicitly indicated limited time for research, asked for a concrete price, offered several alternatives and accepted one clear counter. This is a situational communication signal, not a reversal of his usual research-friendly preference.
- **Confirmed, high confidence:** He is comfortable with complex packages and extra variables when they help close the perceived value gap.
  - Hall/Odunze expanded into Rookie-Draft and FA/Veteran-Draft position swaps.
  - In the Waddle talks he explicitly suggested adding another component and said he liked the details.
  - In the live 2026 FA draft his first instinct was again a swap plus a late Rookie pick before he immediately corrected that spontaneous construction and accepted a clean cross-year pick trade instead.
  - On 2026-12-25 he offered a Rookie second, two smaller FA assets and separately floated a Derrick Henry package; ultimately accepted a cleaner 2027 Rookie second plus FA first for Swift.
  - Pick swaps, future picks and cross-draft asset types are legitimate negotiation tools with him; a clean, quality-focused package can be preferable to extra components.
- **Confirmed, high confidence:** Floor, immediate roster function and salary/cap are central components of his value model, but he also values youth and ceiling.
  - He repeatedly framed Hall and Waddle around floor and current startability.
  - His 2026 cap pressure caused him to actively explore moving expensive players and even briefly consider Baker Mayfield.
  - He simultaneously described a desire to get younger and used Odunze/Loveland as preferred return archetypes.
  - During the 2026 championship negotiation he acknowledged Swift's immediate scoring value but explicitly weighed ~25m projected salary and the possibility of having to move him again in 2027. He still made a permanent win-now acquisition at an acceptable price. Salary and age/retention concerns remain relevant even in a championship window.
- **Confirmed, high confidence:** Pick value is highly contextual rather than purely round-based.
  - He considered the 2026 Rookie class weak and repeatedly questioned the value of later Rookie picks.
  - During the Waddle negotiation he viewed Rookie rounds 4/5 as close to cosmetic and said meaningful Rookie value likely ended around round 3 in this skill-player-only draft context.
  - He was more interested in FA/Veteran picks when cap cuts were expected to create usable immediate players.
  - On 2026-09-02 he was willing to exchange his 2027 Rookie 4th for the current 2026 FA 4.04 because a specific target, AJ Barner, remained available; this is strong evidence that the actual player shelf can outweigh the nominal preference for preserving a future Rookie pick.
  - On 2026-12-25 he again said Rookie picks later than round three make little sense, reinforcing the earlier Waddle discussion. His willingness to trade a 2027 Rookie second and FA first for an immediate upgrade confirms that the distinction between Rookie and FA shelves matters; do not infer a permanent numerical conversion or blanket late-pick rejection.
- **Confirmed, medium-high confidence:** Personal or emotional player context can materially alter his preference among otherwise comparable assets.
  - Loveland was especially attractive partly because of Marcel's Chicago connection.
  - Jakobi Meyers carried a negative personal bias from previously disappointing him as a rotation player.
  - Kincaid's prior injury experience made Marcel reluctant even when he accepted that Kincaid could produce when healthy.
- **Confirmed, medium-high confidence:** Marcel will research and revise his own initial anchor rather than rigidly defend it.
  - His first Hall/Metcalf package was very aggressive, but he later acknowledged areas of agreement, researched independently, moved through several structures and closed on a substantially different construction.
  - In the 2026 FA 4.04 exchange he immediately self-corrected his first "swap + late Rookie" suggestion as excitement-driven rather than defending it.
- **Provisional, medium-high confidence:** Specific live-draft target conviction can accelerate Marcel's willingness to spend future draft capital and tolerate near-term roster pressure.
  - Startup pick trading already showed willingness to pay for a concentrated target window.
  - In September 2026 he moved a future Rookie 4th for FA 4.04 to secure AJ Barner even while acknowledging that his roster would still require a cut.
  - Treat this as target-specific behavior, not a generic willingness to overpay for any move-up.
- **Provisional, medium confidence:** After the June 2026 deals he may become more protective of draft capital, but the September 2026 Barner trade is direct counter-evidence against treating that concern as a blanket rule.
  - Marcel explicitly worried in June that he might have been too generous with his picks.
  - In September he nevertheless willingly moved a 2027 Rookie 4th for a current FA 4.04 when he liked the available player and framed the deal partly through the fun of trading.
  - On 2026-12-25 he expressed specific discomfort parting with a Rookie first because his roster was aging, but offered his upcoming Rookie second and agreed to add his FA first. This gives direct current-window evidence of balancing title opportunity against future renewal; it does not establish a general first-round veto or permanently protected asset.
  - Treat pick protection as situational and target-dependent rather than a stable hard constraint.
- **Candidate, medium confidence:** Marcel explicitly re-evaluates prior trades through subsequent player development and outcome, even when he still believes the original transaction returned fair value.
  - After the 2026 preseason he said the earlier Waddle deal had probably weakened his team despite acknowledging that he had received value, and credited Robert for the resulting development.
  - This may increase caution after adverse outcomes, but one retrospective comment is not enough to establish a stable loss-aversion pattern.
- **Confirmed, high confidence:** Trust and reciprocity matter. Marcel shares potentially sensitive thoughts, such as considering a Baker Mayfield sale, when he sees the counterparty as a trusted partner and expects joint reflection rather than exploitation.
  - **Case-specific evidence (2026-12-25):** Marcel suggested a finals-only loan, accepted Robert's commissioner-integrity objection, and agreed to a permanent trade instead. This records his response in that conversation, not an adopted league rule or proof of a universal preference.

Recommended approach for Robert:

- Use a substantive first offer with clear reasoning when Marcel has time. If he explicitly signals time pressure, compress to one actionable offer, allow him to defer without pressure, and do not assume immediate agreement must be forced.
- Invite him to co-construct the package and leave multiple movable variables.
- Explicitly address floor, salary effect, roster need and the quality of the specific draft class; even for an immediate contender buy, discuss next-year retention and current age structure without treating contextual first-round or handcuff protection as permanent.
- In live drafts, identify whether Marcel has a specific target before pricing a move-up; target conviction can make a current slot materially more valuable to him than the nominal round suggests.
- Future Rookie picks can be legitimate return assets when Robert wants to reduce current roster volume and Marcel wants a specific current player.
- Do not assume late picks can bridge a meaningful gap; explain the realistic player shelf.
- Ask about personal targets and emotional preferences when choosing between similar return assets.
- Treat excitement as a useful signal of genuine interest, but not as a pricing mistake to exploit automatically; Marcel has shown that he can self-correct a spontaneous construction immediately.
- Re-check whether adverse outcomes from prior trades have changed his willingness to repeat a similar asset conversion before relying on old precedents.

## TeamID 3 / Flo (Just Bill)

Known references:

- Flo
- FloDHL99
- Just Bill

Draft and roster-construction tendencies:

- **Confirmed, high confidence:** Diversifies format-aware across QB, TE, RB and WR rather than overloading one position.
  - Startup foundation included Bijan Robinson, Amon-Ra St. Brown, Lamar Jackson and Brock Bowers.
  - 2026 class again spread capital over TE, WR, RB and QB.
- **Confirmed, high confidence:** Repeatedly finds useful later RB and upside outcomes.
  - Startup: Bucky Irving in round 24.
  - 2025 Rookie: Cam Skattebo and Jacory Croskey-Merritt.
  - 2026 Rookie: Emmett Johnson.
- **Confirmed, high confidence:** Uses 2QB and 2TE scarcity without sacrificing skill-position ceiling.
- **Provisional, medium confidence:** Comfortable carrying several independent upside paths instead of forcing immediate consolidation.

Negotiation tendencies:

- **Provisional, medium-high confidence:** Flo is generally willing to hear offers, but separates "open to listen" from actual availability and can place hard protection on cornerstone players.
  - In April 2026 he said he generally listens to trades but was reluctant on Amon-Ra because Amon-Ra was his only consistent top receiver.
  - Bijan was an explicit hard no; Cook moved from initial consideration to "auf keinen Fall".
- **Provisional, medium-high confidence:** Current roster uncertainty can stop negotiation even when individual players are theoretically available.
  - During the 2026 cap transition Flo paused trade activity because he first wanted to see what his team looked like after required cuts and the new league mechanisms.
  - This is a timing/state issue; additional seller arguments are unlikely to solve it.
- **Provisional, medium confidence:** He is generally more interested in picks than in taking back salary-heavy players, but draft-class quality strongly changes that preference.
  - Flo explicitly said he would generally prefer picks while also saying the current Rookie class did not interest him.
  - Future-year or FA picks may therefore be more useful than same-year Rookie picks when he dislikes the class.
- **Provisional, medium confidence:** Option value and curiosity can make him reluctant to sell volatile players before seeing a new context play out.
  - He wanted to see Addison with Kyler and whether Brian Thomas Jr. could return to his Rookie-level production before trading them.
- **Candidate, low-medium confidence:** Injury/age concerns can open a trade window on otherwise useful veterans.
  - He independently considered moving Kittle because of a potentially long recovery and the presence of two other good TEs, while still believing in Kittle longer term.

Recommended approach for Robert:

- First ask whether Flo is actually ready to trade under the current roster/cap state; do not assume theoretical availability means actionable availability.
- Keep the first offer concrete and relatively compact.
- For protected stars, do not spend multiple iterations trying to turn a hard no into a yes unless the context materially changes.
- When offering picks, match the asset to his view of that specific class/year rather than assuming "pick value" is generic.
- Revisit curiosity-driven holds only after the information Flo wanted to observe has actually changed.
## TeamID 4 / Jan (Mammoth Marauders)

Known references:

- Jan
- JanB94
- Mammoth Marauders
- Team JanB94

Draft and roster-construction tendencies:

- **Confirmed, high confidence:** Builds around an exceptionally strong and deep Wide-Receiver core.
  - Startup opened Jefferson, Chase and Garrett Wilson before later additions such as Aiyuk, Pittman and Addison.
  - Rookie drafts continued to add Burden, Lemon, Antonio Williams and other receiver profiles.
- **Confirmed, high confidence:** Uses an independent board and is willing to select personal targets ahead of the neutral market.
  - 2026 examples: Antonio Williams and Oscar Delp.
- **Confirmed, high confidence:** Often waits for quarterback value instead of forcing the position early.
  - Startup: Jalen Hurts in round 7, Joe Burrow in round 12, Tua and Goff in the endgame.
  - 2026: Ty Simpson after a market fall.
- **Confirmed, high confidence:** Invests more heavily in Tight-End depth than the standard market and accepts targeted TE reaches.
- **Provisional, medium confidence:** High asset retention can reduce urgency to consolidate overlapping depth.

Negotiation tendencies:

- **Provisional, medium-high confidence:** Jan distinguishes clearly between a core tier and a movable second tier rather than treating every player as generically available for enough pieces.
  - In May 2026 he was very hesitant on Burrow, while saying a star QB could in principle move.
  - At WR he explicitly said he could move someone from his second row and named Pickens as available.
  - Garrett Wilson was later described as extremely important to his team and valuable beyond the next season.
  - In August 2026 he explicitly confirmed Antonio Williams as movable when Robert asked directly.
- **Confirmed, high confidence:** Once Jan states a requested value threshold and Robert meets it, Jan can close quickly without extended bargaining.
  - Warren alone was not strong enough for Pickens; when Robert added Rookie 3.05, Jan immediately accepted.
  - For Antonio Williams, Jan asked for a third-round asset rather than Robert's opening FA 4.04. Robert offered exact FA 3.04 the next morning and Jan accepted within two minutes.
- **Provisional, medium confidence:** Conviction/core assets require a premium and may not be unlockable with a quantity package.
  - For Garrett Wilson he directly asked for Robert's first-round pick.
  - Robert's counter of a second plus Troy Franklin did not produce a deal in the supplied export.
- **Candidate, medium confidence:** Jan may use his own acquisition cost as one reference point when pricing a young player, but this is currently asset-specific evidence rather than a stable rule.
  - For Antonio Williams he explicitly referenced having drafted him in the third round as the reason he wanted a third-round asset back.
  - Do not infer that matching the original round will be required for unrelated players without more evidence.
- **Candidate, medium confidence:** Jan's valuation of Free-Agent-Draft picks can depend materially on his actual expected player shelf rather than the displayed round alone.
  - In the Antonio Williams negotiation he said his own list of interesting FA players was short, so a later pick did not make the sale worthwhile.
  - Treat this as current FA-draft context, not a permanent generic pick preference.
- **Provisional, medium confidence:** Slow responses are not reliable evidence of low interest.
  - Jan previously cited being busy, not checking Sleeper and handling several other trade inquiries before answering the Pickens discussion.
  - After the Antonio Williams deal he jokingly referenced not always replying promptly, while the actual agreement itself closed immediately once the price was settled.

Recommended approach for Robert:

- Start by classifying the target: core, second tier or genuinely surplus.
- Ask for/estimate the price early instead of over-explaining before availability is known.
- When Jan names a clear gap or threshold, answer with one clean counter; two successful deals now support this as the efficient default.
- If Jan's stated threshold is already inside Robert's pre-defined ceiling, do not assume additional bargaining is necessary merely to optimize the final increment.
- Do not assume generic market value will move one of his researched conviction/core assets.
- When FA picks are involved, ask or infer how Jan views the actual available-player shelf; his current shortlist can be a direct pricing input.
- Allow response time and use a light ping rather than treating silence as rejection.

## TeamID 5 / Dennis (Team DennisLACards)

Known references:

- Dennis
- DennisLACards
- Team DennisLACards

Draft and roster-construction tendencies:

- **Confirmed, high confidence:** Concentrates premium talent and was willing to start the Startup with a strong win-now orientation.
  - Startup opened Christian McCaffrey and Tyreek Hill before adding C.J. Stroud, Drake London and DeVonta Smith.
- **Confirmed, high confidence:** Exploits falling quarterbacks aggressively when the price separates from 2QB positional value.
  - Startup: Justin Herbert in round 14.
  - 2025: Shedeur Sanders in round 4.
  - 2026: Fernando Mendoza at 2.02.
- **Confirmed, high confidence:** Reacts to failed contention with a decisive rebuild pivot rather than indefinitely protecting the original construction.
  - 2025 and 2026 rookie classes added Jeanty, Tetairoa McMillan, Judkins, Tyson and Mendoza.
  - In November 2026 he traded Christian McCaffrey to Flo for younger/pick assets and explicitly said D'Andre Swift was also on his list of movable players after reviewing the app. This is evidence of his **current rebuild window**, not a permanent preference for selling veterans.
- **Provisional, medium confidence:** Will accept substantial early age and injury concentration when pursuing immediate upside.
- **Provisional, medium-low confidence:** When Dennis strongly wants a specific incoming asset, he may optimize the immediate roster move locally and underweight the opportunity cost or market value of the boundary asset used to create the roster spot.
  - On 2026-09-09, after acquiring Kaelon Black, Dennis created room by dropping Isaiah Likely before Week 1. Likely already carried a plausible starting-role path entering the season and Marcel claimed him the same day, providing immediate league-demand evidence independent of Likely's later Week-1 production.
  - The 2024 Kyle Pitts reaction is only supporting context: Dennis initially considered moving Pitts after short-term frustration, then explicitly pulled back because Dynasty should be viewed over several years. Treat the pattern as target- and decision-context dependent, not as evidence that Dennis generally acts impulsively.
  - For future roster analysis, compare the desired incoming asset against Dennis's complete cut pool and the likely trade/waiver value of the displaced player instead of assuming the selected cut reflects his stable long-term valuation.

Negotiation tendencies:

- **Confirmed, high confidence:** Dennis prefers a much lower information density than Robert's default style.
  - In May 2026 Dennis explicitly said Robert's detailed initial 1.02 offer and explanation overwhelmed him, delayed his answer and contributed to the message being forgotten.
  - Treat this direct statement as a communication preference even though the sample is small.
- **Confirmed, high confidence:** Dennis performs his own research when he cannot confidently value an offered asset, rather than simply accepting Robert's explanation.
  - In May 2026 he asked for time to research after the detailed 1.02 discussion; his later counter reflected his difficulty valuing Troy Franklin and Dylan Sampson.
  - In November 2026 he said he had not followed Tre Tucker and was hesitant because Tucker had recently been a league Free Agent. He independently compared KeepTradeCut with Dynasty Daddy, recognized their large valuation disagreement and subsequently reassessed his own Nabers suggestion after checking a Dynasty analyzer.
  - **Communication implication:** Give him one simple construction and room to verify it. Offer a short, factual role/upside explanation when he explicitly identifies an unfamiliar player, not a defensive multi-source sales pitch.
- **Provisional, medium confidence:** He can make a meaningful concession to close a deal once the construction is simple enough and he wants the transaction.
  - In the 2026 1.02/1.03 negotiation he said giving up FA 1.01 was difficult but still accepted Robert's cleaner counter.
  - On 2026-11-04, after raising concerns about Tucker and briefly asking for Malik Nabers, he acknowledged that his Nabers suggestion was unfair after checking his analyzer and **returned to the unchanged opening offer** (Swift for Tucker + one 2027 Rookie 4th). The completed Sleeper trade used **Marcel's original 2027 Rookie 4th** (`2027_Rookie_R4_OO2`). This is good evidence of self-correction in this case, not proof of a general discount rule.
- **Candidate, medium confidence:** A recently waiver-available young player he has not personally followed can feel less valuable to him than the same player looks on a market calculator.
  - In the November 2026 Swift negotiation, Tucker's recent Free Agent history was Dennis's explicit objection. He ultimately accepted Tucker plus a Rookie 4th after doing his own research and receiving a candid explanation; do not generalize this into blanket avoidance of waiver pickups.
- **Candidate, low-medium confidence:** He may briefly test a premium counter-asset even when it is substantially more valuable than his own player.
  - He asked for Malik Nabers in a Swift one-for-one concept, then **voluntarily recognized the mismatch** after consulting a dynasty analyzer. One probe is not evidence that he persistently overprices assets.
- **Candidate, low-medium confidence:** Extra late-round quantity is not automatically attractive.
  - In July 2026 he declined 5.03 + 5.05 for 4.02 without countering, saying the current order was fine.
- **Candidate, low-medium confidence:** Dynasty horizon can override short-term frustration on a young asset.
  - In 2024 his immediate emotional reaction was to consider moving Pitts, but he explicitly pulled back because Dynasty should be viewed over several years.

Recommended approach for Robert:

- Keep the first message short: exact trade, one or two reasons, no multi-paragraph scouting dossier.
- Give Dennis room to research independently; delayed assessment is not automatically rejection.
- If the incoming player is unfamiliar or recently waiver-available, give brief and balanced evidence on age, role/opportunity and uncertainty, **without presenting a projection as fact**. Do not rely solely on one calculator.
- Public calculators can disagree materially, especially in this six-team league. Check exact Rookie versus Free Agent pick identity and absolute pick position; do not pressure him to accept the tool most favorable to our offer.
- Present alternatives sequentially rather than listing several branches at once.
- If he says a component is hard to value, first answer the specific uncertainty; do not automatically improve the pick or add players.
- Keep protected elite assets protected with a friendly, categorical no if required. His Nabers self-correction shows that a clear boundary need not end discussions.
- A clean "this is my offer / what would you change?" is likely more effective than proving fairness in advance.
- Refresh his **current** contender/rebuild window rather than assuming November 2026 preferences persist in future seasons.
- Detailed evidence and exact chronology: `trade-negotiation-history.md`, entry **2026-11-04 to 2026-11-05 — Dennis — Swift for Tucker + 2027 Rookie 4th**.

## TeamID 6 / Tim (Team TimpaBay)

Known references:

- Tim
- TimpaBay
- Timpa Bay
- Team TimpaBay

Draft and roster-construction tendencies:

- **Confirmed, high confidence:** Prioritizes young Wide Receivers and maintains unusually deep QB and TE portfolios.
  - Startup core included CeeDee Lamb, Sam LaPorta, Caleb Williams, Jordan Love, Dak Prescott and Drake Maye.
  - 2025/2026 rookie drafts remained receiver-heavy and included additional TE investment.
- **Confirmed, high confidence:** Is willing to trade back or exchange premium slots for greater selection volume and several simultaneous core assets.
  - Startup 1.01 trade resulted in CeeDee Lamb, Jahmyr Gibbs and Jordan Love from the exchanged early slots.
- **Confirmed, medium-high confidence:** Values Tight Ends more aggressively than a standard one-TE market.
  - Startup: LaPorta, Ferguson and Njoku.
  - 2026: Eli Raridon well ahead of the standard market.
- **Provisional, medium confidence:** Prefers maintaining a young liquid asset base even when the immediate lineup still needs consolidation.

Negotiation tendencies:

- **Confirmed, high confidence:** Tim's long-term roster thesis can outweigh immediate veteran floor.
  - In the 2026 1.01 talks he rejected Aaron Jones partly because of age and called Jakobi Meyers average for his purposes.
  - He explicitly said he did not need floor right now and expected a Rookie WR to be able to reach that production in roughly two years.
- **Confirmed, high confidence:** Specific target conviction makes premium draft slots difficult to buy even when the trade-down is objectively small.
  - Tim wanted to address WR with 1.01 and specifically believed in the Tate/Ward path.
  - He considered the risk that his target would be gone at 1.03 more important than extra secondary value.
  - He was unusually transparent with Robert, explicitly saying he intended to take Tate and promising to say so if that changed.
- **Confirmed, medium-high confidence:** Tim protects positions he considers structurally important, especially TE, but can move a protected player for a package that replaces multiple roster functions.
  - In June 2026 LaPorta and Fannin initially formed part of the TE core he wanted to keep.
  - He first offered Otton or Njoku for Marks and only moved Fannin after receiving Marks plus meaningful Rookie and FA draft capital.
- **Provisional, medium confidence:** Pick volume can work when the aggregate crosses his threshold.
  - In the 2024 Startup he rejected two later picks for one earlier pick, countered toward preferred positions, then accepted three later picks.
  - Do not generalize this into a blanket quantity preference when a specific target is involved; 1.01 in 2026 showed the opposite.
- **Confirmed, medium-high confidence:** Tim may be slow to answer but remains engaged.
  - He explicitly told Robert "Ich bin nicht so schnell" during the TE talks.
  - Several successful negotiations included delayed replies and light pings, so silence alone should not be treated as rejection.
- **Provisional, medium confidence:** Uncertainty about the actual FA player pool makes him prefer waiting over trading a premium FA slot early.
  - In May 2026 he declined to move FA 1.02 before seeing who other teams would cut.

Recommended approach for Robert:

- Lead with the long-term case; veteran floor by itself is weak currency when Tim is building for the future.
- Before trying to buy a premium pick, identify whether Tim has a specific target. If yes, expect a much higher price or wait for the target thesis to change.
- For a protected TE, solve the roster function he would lose and add meaningful draft value rather than offering only equivalent depth.
- Give him time; use friendly pings sparingly and do not interpret delayed replies as disinterest.
- Distinguish "trade-back for volume" situations from "must-have target" situations before using historical pick-trade behavior as a guide.