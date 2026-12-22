"""Pure assembly of the league-trade-review product (Issue #1910, .ai-context/manual/league-trade-review.yaml).

Neutral points balance of every completed trade of a league: for each side of a trade the assets it received (players and picks) are followed
through the team's canonical matchup rosters ("points while on the roster", ``roster_tenure``), through follow-up trades (trade chain) and, for
picks, through the draft to the drafted player. The rules (what counts, rounding) are the central model ``trade-review-v1``.

The review is a factual account of what each side made of what it received, not an evaluation: every side is computed on its own (what a trade
partner did later never enters it), the full return of every follow-up trade counts (also what was added to the package), and within one review
every acquisition (roster, asset, acquiring transaction) counts once, however many branches of the chain lead to it.

``compute`` is a pure function of in-memory inputs; ``resolve`` reads the persisted league-transactions / league-drafts products, the canonical
matchup rosters (through ``league_matchup_roster_sources`` only) and the week finality, and chooses the model per season from data-meta.
No public/data file is an input; the product contains no winner, grade, salary or market value.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from data_roots import data_derived_dir
from league_matchup_roster_sources import load_week_rosters
from league_metadata import data_meta_root, load_league_metadata, model_for, validate_against_manifest

from .models.registry import get_model
from .roster_tenure import RosterLookup, WeekKey, _hundredths, sum_points, tenure
from .league_week import week_order_key
from .week_finality import resolve_week_finality

PRODUCT = "league-trade-review"
SCHEMA_VERSION = 3
MODEL_KIND = "TradeReview"
MODEL_REGISTRY_KIND = "trade-review"

PLAYER = "player"
PICK = "pick"

FATE_HELD = "held"
FATE_DROPPED = "dropped"
FATE_TRADED = "traded"
FATE_LEFT = "left"
FATE_OPEN = "open"
FATE_NOT_ROSTERED = "not-rostered"

STATE_OPEN = "open"
STATE_TRADED = "traded"
STATE_DRAFTED = "drafted"
STATE_UNRESOLVED = "unresolved"


class TradeReviewError(ValueError):
    """Contradicting or incomplete evidence for the trade review (fail closed)."""


@dataclass
class Inputs:
    """Everything ``compute`` needs; no file access."""

    transactions: list[dict[str, Any]]            # completed transactions of every season, any order
    picks: dict[str, dict[str, Any]]              # PickKey -> drafts-product pick
    scored_weeks: list[WeekKey]                   # ordered (season, week) pairs that count
    lookup: RosterLookup                          # (season, week) -> rosters of that week or None
    refs: dict[str, dict[str, Any]] = field(default_factory=dict)  # Sleeper player ID -> PlayerRef


def _week_key(transaction: dict[str, Any]) -> WeekKey:
    return week_order_key(transaction)  # central ordering key: Week 0 (preseason) first, provider leg in season, post-final last


def _order_key(transaction: dict[str, Any]) -> tuple[int, str]:
    return (int(transaction.get("EffectiveAt") or 0), str(transaction["TransactionID"]))


def _pick_key(pick: dict[str, Any]) -> str:
    return pick.get("PickKey") or f"{pick['Season']}_R{pick['Round']}_OO{pick['OriginalOwnerRosterID']}"


def _add(a: float | None, b: float | None) -> float | None:
    if a is None:
        return b
    return a if b is None else a + b


@dataclass
class _Node:
    """Value of one asset for one team starting at one transaction; raw numbers, rounded only when serialized."""

    kind: str
    ident: str
    fate: str
    pick_state: str | None = None
    drafted: dict[str, Any] | None = None
    direct: dict[str, Any] | None = None
    weeks: list[tuple[WeekKey, float | None, bool]] = field(default_factory=list)  # rostered weeks of this acquisition
    onward: dict[str, Any] | None = None  # {"tx": follow-up trade, "package": assets given, "returned": child nodes}
    key: tuple[int, str, str, int] | None = None  # (roster, kind, ident, acquiring transaction index): one acquisition


class _Reviewer:
    def __init__(self, inputs: Inputs, model: Any, through: WeekKey | None) -> None:
        self.inputs = inputs
        self.model = model
        self.through = through
        self.txs = sorted(inputs.transactions, key=_order_key)
        self.index = {t["TransactionID"]: i for i, t in enumerate(self.txs)}
        self.memo: dict[tuple[int, str, str, int], _Node] = {}

    # --- helpers -----------------------------------------------------------------------------------------------------------------------------
    def _visible(self, transaction: dict[str, Any]) -> bool:
        return self.through is None or _week_key(transaction) <= self.through

    def _leave_player(self, roster: int, player_id: str, after: int) -> dict[str, Any] | None:
        for transaction in self.txs[after + 1:]:
            if int(transaction.get("Drops", {}).get(player_id, -1)) == roster:
                return transaction if self._visible(transaction) else None
        return None

    def _leave_pick(self, roster: int, pick_key: str, after: int) -> tuple[dict[str, Any], dict[str, Any]] | None:
        for transaction in self.txs[after + 1:]:
            if transaction.get("Type") != "trade":
                continue
            for pick in transaction.get("DraftPicks") or []:
                if _pick_key(pick) == pick_key and int(pick.get("PreviousOwnerRosterID", -1)) == roster:
                    return (transaction, pick) if self._visible(transaction) else None
        return None

    def _evidence_end(self, until: WeekKey | None) -> WeekKey | None:
        """End of the evidence window: a departure before a scored week (Week 0) is answered by the first scored week at or after it."""
        if until is None:
            return None
        for week in self.inputs.scored_weeks:
            if week >= until:
                return week
        return until

    def _window_has_evidence(self, roster: int, start: WeekKey, until: WeekKey | None) -> bool:
        end = self._evidence_end(until)
        for week in self.inputs.scored_weeks:
            if week < start or (self.through is not None and week > self.through) or (end is not None and week > end):
                continue
            rosters = self.inputs.lookup(week)
            if rosters is not None and roster in rosters:
                return True
        return False

    # --- player tenure -----------------------------------------------------------------------------------------------------------------------
    def _player(self, roster: int, player_id: str, start: WeekKey, after: int, kind_ident: tuple[str, str],
                drafted: dict[str, Any] | None = None) -> _Node:
        leave = self._leave_player(roster, player_id, after)
        until = _week_key(leave) if leave is not None else None
        result = tenure(player_id, roster, self.inputs.scored_weeks, self.inputs.lookup, start, until, self.through)
        if leave is not None:
            fate = FATE_TRADED if leave.get("Type") == "trade" else FATE_DROPPED
        elif result.ended_at is not None:
            fate = FATE_LEFT
        elif not result.started and self._window_has_evidence(roster, start, until):
            fate = FATE_NOT_ROSTERED
        else:
            fate = FATE_HELD
        link = _Node(kind_ident[0], kind_ident[1], fate)
        link.drafted = drafted  # set before the trade chain: a traded drafted player is matched through his own player id
        if result.started:
            link.weeks = list(result.weeks)
            total, started, weeks, started_weeks, unknown = sum_points(result.weeks)
            link.direct = {"TotalPoints": total, "StarterPoints": started, "RosteredWeeks": weeks, "StartedWeeks": started_weeks, "UnknownPointWeeks": unknown}
        elif self._window_has_evidence(roster, start, until):
            link.direct = {"TotalPoints": 0.0, "StarterPoints": 0.0, "RosteredWeeks": 0, "StartedWeeks": 0, "UnknownPointWeeks": 0}
        if fate in (FATE_TRADED,) and leave is not None:
            self._attach_onward(link, roster, leave)
        return link

    # --- chain -------------------------------------------------------------------------------------------------------------------------------
    def chain(self, roster: int, kind: str, ident: str, after: int, pick: dict[str, Any] | None = None) -> _Node:
        memo_key = (roster, kind, ident, after)
        if memo_key in self.memo:
            return self.memo[memo_key]
        start_tx = self.txs[after]
        if kind == PLAYER:
            link = self._player(roster, ident, _week_key(start_tx), after, (PLAYER, ident))
        else:
            link = self._pick_chain(roster, ident, after)
        link.key = memo_key
        self.memo[memo_key] = link
        return link

    def _pick_chain(self, roster: int, pick_key: str, after: int) -> _Node:
        left = self._leave_pick(roster, pick_key, after)
        if left is not None:
            transaction, _ = left
            link = _Node(PICK, pick_key, FATE_TRADED, pick_state=STATE_TRADED)
            self._attach_onward(link, roster, transaction)
            return link
        drafted = self.inputs.picks.get(pick_key)
        if drafted is not None and drafted.get("Status") == "Picked" and drafted.get("PlayerID"):
            draft_season = int(drafted["Season"])
            if int(drafted.get("CurrentOwnerRosterID", -1)) != roster:
                return _Node(PICK, pick_key, FATE_LEFT, pick_state=STATE_UNRESOLVED)
            if self.through is None or (draft_season, 0) <= self.through:
                player_id = str(drafted["PlayerID"])
                link = self._player(roster, player_id, (draft_season, 0), after, (PICK, pick_key),
                                    {"PlayerID": player_id, "Name": drafted.get("PlayerName")})
                link.pick_state = STATE_DRAFTED
                return link
        return _Node(PICK, pick_key, FATE_OPEN, pick_state=STATE_OPEN)

    # --- trade tree --------------------------------------------------------------------------------------------------------------------------
    @staticmethod
    def _assets_of(transaction: dict[str, Any]) -> list[tuple[str, str, int, int]]:
        """(kind, id, giver, receiver) of every asset moved by a transaction."""
        assets: list[tuple[str, str, int, int]] = []
        adds = transaction.get("Adds") or {}
        drops = transaction.get("Drops") or {}
        for player_id in sorted(set(adds) & set(drops)):
            assets.append((PLAYER, str(player_id), int(drops[player_id]), int(adds[player_id])))
        for pick in transaction.get("DraftPicks") or []:
            assets.append((PICK, _pick_key(pick), int(pick["PreviousOwnerRosterID"]), int(pick["NewOwnerRosterID"])))
        return assets

    def _attach_onward(self, link: _Node, roster: int, follow_up: dict[str, Any]) -> None:
        """What ``roster`` receives in the follow-up trade in which it hands the asset on: the full return, whatever else was in the package."""
        if follow_up.get("Type") != "trade":
            return
        j = self.index[follow_up["TransactionID"]]
        assets = self._assets_of(follow_up)
        package = [a for a in assets if a[2] == roster]
        returned = [a for a in assets if a[3] == roster]
        identities = {(link.kind, link.ident)}
        if link.drafted:  # a pick that became a player is handed on as that player
            identities.add((PLAYER, str(link.drafted["PlayerID"])))
        if not returned or not any((a[0], a[1]) in identities for a in package):
            return
        link.onward = {
            "tx": follow_up,
            "package": package,
            "returned": [self.chain(roster, kind, ident, j) for kind, ident, _g, _r in returned],
        }

    # --- one review: every acquisition once -----------------------------------------------------------------------------------------------------
    @staticmethod
    def reach(roots: list[_Node]) -> tuple[list[_Node], list[_Node]]:
        """(every distinct acquisition reachable from the roots, those of them that were handed on), each once, in discovery order."""
        seen: set[tuple[int, str, str, int]] = set()
        order: list[_Node] = []
        stack = list(reversed(roots))
        while stack:
            entry = stack.pop()
            if entry.key in seen:
                continue
            seen.add(entry.key)
            order.append(entry)
            if entry.onward:
                stack.extend(reversed(entry.onward["returned"]))
        return order, [n for n in order if n.onward]

    @staticmethod
    def value_of(nodes: list[_Node]) -> tuple[float | None, float | None]:
        total: float | None = None
        starter: float | None = None
        for entry in nodes:
            total = _add(total, entry.direct["TotalPoints"] if entry.direct else None)
            starter = _add(starter, entry.direct["StarterPoints"] if entry.direct else None)
        return total, starter

    # --- per season ----------------------------------------------------------------------------------------------------------------------------
    @staticmethod
    def _season_sums(entry: _Node) -> dict[int, list[int]]:
        """season -> [total hundredths, starter hundredths, rostered weeks, started weeks, unknown weeks] of one acquisition."""
        sums: dict[int, list[int]] = {}
        for (season, _week), points, started in entry.weeks:
            row = sums.setdefault(season, [0, 0, 0, 0, 0])
            row[2] += 1
            if points is None:
                row[4] += 1
                continue
            row[0] += _hundredths(points)
            if started:
                row[1] += _hundredths(points)
        for season, row in sums.items():
            row[3] = sum(1 for (s_, _w), _p, st in entry.weeks if s_ == season and st)
        return sums

    def season_values(self, nodes: list[_Node], roster: int, start: WeekKey) -> list[dict[str, Any]]:
        """Total and starter points of one side per season (sum of its distinct acquisitions); only seasons with at least one rostered week of a chain asset, null where the season has no matchup evidence."""
        seasons = sorted({w[0] for w in self.inputs.scored_weeks if w >= start and (self.through is None or w <= self.through)})
        docs: list[dict[str, Any]] = []
        for season in seasons:
            evidence = False
            for week in self.inputs.scored_weeks:
                if week[0] != season or week < start or (self.through is not None and week > self.through):
                    continue
                rosters = self.inputs.lookup(week)
                if rosters is not None and roster in rosters:
                    evidence = True
                    break
            if not evidence:
                docs.append({"Season": str(season), "TotalPoints": None, "StarterPoints": None})
                continue
            total = starter = weeks = 0
            for entry in nodes:
                row = self._season_sums(entry).get(season)
                if row:
                    total += row[0]
                    starter += row[1]
                    weeks += row[2]
            if weeks == 0:
                continue  # no acquisition of this side was on the roster that season: nothing to show
            docs.append({"Season": str(season), "TotalPoints": self.model.round_half_up(total / 100, self.model.POINTS_DIGITS),
                         "StarterPoints": self.model.round_half_up(starter / 100, self.model.POINTS_DIGITS)})
        return docs

    def direct_by_season(self, entry: _Node) -> list[dict[str, Any]] | None:
        if entry.direct is None:
            return None
        digits = self.model.POINTS_DIGITS
        return [{"Season": str(season), "TotalPoints": self.model.round_half_up(row[0] / 100, digits),
                 "StarterPoints": self.model.round_half_up(row[1] / 100, digits), "RosteredWeeks": row[2], "StartedWeeks": row[3],
                 "UnknownPointWeeks": row[4]} for season, row in sorted(self._season_sums(entry).items()) if row[2] > 0]

    # --- serialization -----------------------------------------------------------------------------------------------------------------------
    def asset_doc(self, link: _Node, pick_info: dict[str, Any] | None = None) -> dict[str, Any]:
        round_points = self.model.round_half_up
        digits = self.model.POINTS_DIGITS
        doc: dict[str, Any] = {"Kind": link.kind, "Fate": link.fate}
        if link.kind == PLAYER:
            ref = self.inputs.refs.get(link.ident) or {}
            doc.update({"PlayerID": link.ident, "CanonicalPlayerID": ref.get("CanonicalPlayerID"),
                        "PlayerRef": {"Name": ref.get("Name"), "Position": ref.get("Position")}})
        else:
            doc.update(pick_info or {"PickKey": link.ident})
            doc["PickState"] = link.pick_state
            doc["DraftedPlayer"] = None
            if link.drafted:
                ref = self.inputs.refs.get(link.drafted["PlayerID"]) or {}
                doc["DraftedPlayer"] = {"PlayerID": link.drafted["PlayerID"], "CanonicalPlayerID": ref.get("CanonicalPlayerID"),
                                        "Name": ref.get("Name") or link.drafted.get("Name"), "Position": ref.get("Position")}
        direct = None
        if link.direct:
            direct = {"TotalPoints": round_points(link.direct["TotalPoints"], digits), "StarterPoints": round_points(link.direct["StarterPoints"], digits),
                      "RosteredWeeks": link.direct["RosteredWeeks"], "StartedWeeks": link.direct["StartedWeeks"],
                      "UnknownPointWeeks": link.direct["UnknownPointWeeks"]}
        doc["Direct"] = direct
        doc["DirectBySeason"] = self.direct_by_season(link)
        doc["OnwardTransactionID"] = link.onward["tx"]["TransactionID"] if link.onward else None
        return doc

    def chain_docs(self, handed_on: list[_Node]) -> list[dict[str, Any]]:
        """The follow-up trades of one review, each once: the package (flagging what belongs to the review) and the full return."""
        by_tx: dict[str, list[_Node]] = {}
        for entry in handed_on:
            by_tx.setdefault(entry.onward["tx"]["TransactionID"], []).append(entry)
        docs: list[dict[str, Any]] = []
        for tx_id in sorted(by_tx, key=lambda t: self.index[t]):
            nodes = by_tx[tx_id]
            first = nodes[0].onward
            members: set[tuple[str, str]] = set()
            for entry in nodes:
                members.add((entry.kind, entry.ident))
                if entry.drafted:
                    members.add((PLAYER, str(entry.drafted["PlayerID"])))
            package = []
            for kind, ident, _g, _r in first["package"]:
                item = _gave_doc(kind, ident, self.inputs, self.pick_index)
                item["InReview"] = (kind, ident) in members
                package.append(item)
            returned: list[_Node] = []
            seen_keys: set[tuple[int, str, str, int]] = set()
            for entry in nodes:
                for child in entry.onward["returned"]:
                    if child.key not in seen_keys:
                        seen_keys.add(child.key)
                        returned.append(child)
            tx = first["tx"]
            docs.append({
                "TransactionID": tx_id, "Season": str(tx["Season"]), "Week": tx.get("Week"), "LeagueWeek": tx.get("LeagueWeek"), "WeekPhase": tx.get("WeekPhase"),
                "EffectiveAt": tx.get("EffectiveAt"),
                "Package": package,
                "Returned": [self.asset_doc(child, self._pick_info(child)) for child in returned],
            })
        return docs

    def _pick_info(self, link: _Node) -> dict[str, Any] | None:
        if link.kind != PICK:
            return None
        return pick_identity(link.ident, self.pick_index.get(link.ident))

    pick_index: dict[str, dict[str, Any]] = {}


def pick_identity(pick_key: str, pick: dict[str, Any] | None) -> dict[str, Any]:
    if pick is None:
        return {"PickKey": pick_key}
    return {"PickKey": pick_key, "Season": str(pick.get("Season")), "DraftType": pick.get("DraftType"), "Round": pick.get("Round"),
            "OriginalOwnerRosterID": pick.get("OriginalOwnerRosterID")}


def _side_value(nodes: list[_Node], model: Any) -> dict[str, Any]:
    total, starter = _Reviewer.value_of(nodes)
    return {"TotalPoints": model.round_half_up(total, model.POINTS_DIGITS), "StarterPoints": model.round_half_up(starter, model.POINTS_DIGITS)}


def compute(inputs: Inputs, model: Any) -> list[dict[str, Any]]:
    """The ``Trades`` list (newest first) of the product for the given inputs."""
    transactions = [t for t in inputs.transactions if t.get("Type") == "trade"]
    transactions.sort(key=_order_key, reverse=True)
    last = inputs.scored_weeks[-1] if inputs.scored_weeks else None
    pick_index: dict[str, dict[str, Any]] = {}
    for transaction in inputs.transactions:
        for pick in transaction.get("DraftPicks") or []:
            pick_index.setdefault(_pick_key(pick), pick)

    final = _Reviewer(inputs, model, last)
    final.pick_index = pick_index
    reviewers: dict[WeekKey, _Reviewer] = {}

    def reviewer(week: WeekKey) -> _Reviewer:
        if week not in reviewers:
            r = _Reviewer(inputs, model, week)
            r.pick_index = pick_index
            reviewers[week] = r
        return reviewers[week]

    trades: list[dict[str, Any]] = []
    for transaction in transactions:
        index = final.index[transaction["TransactionID"]]
        moved = _Reviewer._assets_of(transaction)
        rosters = sorted({int(r) for r in transaction.get("RosterIDs") or []} | {m[2] for m in moved} | {m[3] for m in moved})
        start = _week_key(transaction)
        sides: list[dict[str, Any]] = []
        for roster in rosters:
            received = [m for m in moved if m[3] == roster]
            gave = [m for m in moved if m[2] == roster]
            chain_items = [final.chain(roster, kind, ident, index) for kind, ident, _g, _r in received]
            reached, handed_on = final.reach(chain_items)
            series: list[dict[str, Any]] = []
            for week in inputs.scored_weeks:
                if week < start:
                    continue
                r = reviewer(week)
                week_nodes, _ = r.reach([r.chain(roster, kind, ident, index) for kind, ident, _g, _r in received])
                value = _side_value(week_nodes, model)
                series.append({"Season": str(week[0]), "Week": week[1], **value})
            sides.append({
                "RosterID": roster,
                "Received": [final.asset_doc(n, pick_identity(n.ident, pick_index.get(n.ident)) if n.kind == PICK else None) for n in chain_items],
                "Gave": [_gave_doc(kind, ident, inputs, pick_index) for kind, ident, _g, _r in gave],
                "FollowUps": final.chain_docs(handed_on),
                "Value": _side_value(reached, model),
                "SeasonValues": final.season_values(reached, roster, start),
                "Series": series,
                "ThroughWeek": None if last is None else {"Season": str(last[0]), "Week": last[1]},
            })
        trades.append({
            "TransactionID": transaction["TransactionID"], "Season": str(transaction["Season"]), "Week": transaction.get("Week"),
            "LeagueWeek": transaction.get("LeagueWeek"), "WeekPhase": transaction.get("WeekPhase"),
            "EffectiveAt": transaction.get("EffectiveAt"), "Sides": sides,
        })
    return trades


def _gave_doc(kind: str, ident: str, inputs: Inputs, pick_index: dict[str, dict[str, Any]]) -> dict[str, Any]:
    if kind == PLAYER:
        ref = inputs.refs.get(ident) or {}
        return {"Kind": PLAYER, "PlayerID": ident, "CanonicalPlayerID": ref.get("CanonicalPlayerID"),
                "PlayerRef": {"Name": ref.get("Name"), "Position": ref.get("Position")}}
    return {"Kind": PICK, **pick_identity(ident, pick_index.get(ident))}


# --- IO ---------------------------------------------------------------------------------------------------------------------------------------

def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise TradeReviewError(f"Could not read {path}: {error}") from error


def resolve(repo_root: Path, league_id: str, derived_root: Path | None = None) -> dict[str, Any]:
    """The league-trade-review document of one league over every manifest season."""
    import league_standings_sources as sources

    manifest = sources.manifest(repo_root, league_id)
    metadata = load_league_metadata(league_id, data_meta_root(repo_root))
    validate_against_manifest(metadata, manifest)
    seasons = sources.manifest_seasons(manifest)
    chosen = {season: model_for(metadata, season, MODEL_KIND) for season in seasons}
    if len(set(chosen.values())) != 1:
        raise TradeReviewError(f"league-trade-review aggregates all seasons with one model; the league chooses {sorted(set(chosen.values()))}")
    model = get_model(next(iter(chosen.values())), MODEL_REGISTRY_KIND)

    root = derived_root or data_derived_dir(repo_root)
    transactions: list[dict[str, Any]] = []
    refs: dict[str, dict[str, Any]] = {}
    picks: dict[str, dict[str, Any]] = {}
    for season in seasons:
        document = _read_json(root / "league-transactions" / league_id / f"{season}.json")
        for transaction in document.get("Transactions") or []:
            if transaction.get("Status") == "complete":
                transactions.append(transaction)
        refs.update({str(pid): ref for pid, ref in (document.get("PlayerRefs") or {}).items()})
    drafts_dir = root / "league-drafts" / league_id
    for path in sorted(drafts_dir.glob("*.json")):
        document = _read_json(path)
        refs.update({str(pid): ref for pid, ref in (document.get("PlayerRefs") or {}).items() if str(pid) not in refs})
        for draft in document.get("Drafts") or []:
            for pick in draft.get("Picks") or []:
                picks[_pick_key(pick)] = pick

    scored: list[WeekKey] = []
    scored_by_season: dict[str, int | None] = {}
    for season in seasons:
        finality = resolve_week_finality(repo_root, league_id, season)
        last_scored = finality.get("LeagueScoredWeek")
        scored_by_season[str(season)] = last_scored or None
        scored.extend((season, week) for week in range(1, int(last_scored or 0) + 1))

    cache: dict[WeekKey, Any] = {}

    def lookup(week: WeekKey) -> Any:
        if week not in cache:
            cache[week] = load_week_rosters(repo_root, league_id, week[0], week[1])
        return cache[week]

    inputs = Inputs(transactions=transactions, picks=picks, scored_weeks=scored, lookup=lookup, refs=refs)
    last = scored[-1] if scored else None
    return {
        "SchemaVersion": SCHEMA_VERSION,
        "Product": PRODUCT,
        "CanonicalLeagueID": league_id,
        "Models": {str(season): {MODEL_KIND: chosen[season]} for season in seasons},
        "AsOf": {"ThroughWeek": None if last is None else {"Season": str(last[0]), "Week": last[1]}, "LeagueScoredWeek": scored_by_season},
        "Trades": compute(inputs, model),
    }
