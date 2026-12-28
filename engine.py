"""The money math of the Investing Game. No Streamlit in here, so it can be tested (or rewritten for a web page).

How one round works, in order:

1. News.    Every investment moves by:   news number + wobble
2. Choice.  The player's choice is turned into trades. Buying and selling cost a small fee (selling
            costs more in a cash crunch), and selling at a profit costs a simple tax.
3. After.   Every investment moves by:   after number + wobble
4. Time.    Every investment grows by:   (yearly growth - yearly fund fee) x years in the round
            Cash earns:                  that round's yearly interest x years in the round

Time is its own step so that the story of a round ("tech slipped back") is always true of the numbers
beside it, even in the 10 year game, where a whole year of growth follows.

The numbers for each round are in scenarios.py. The wobble comes only from the replay number, the
round and the investment, never from the choice, so two different answers always face the same market.
Replay number 0 turns the wobble off.

Every function returns new objects and changes nothing it was given, so earlier rounds can be kept
and played again.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace

ASSETS = ("cash", "market", "sector", "stock")
INVESTMENTS = ("market", "sector", "stock")  # everything except cash

YEARLY_GROWTH = {"market": 0.07, "sector": 0.08, "stock": 0.06}  # before the fund's own fee
FUND_FEE = {"market": 0.0005, "sector": 0.004, "stock": 0.0}  # what the fund keeps each year
WOBBLE = {"market": 0.015, "sector": 0.03, "stock": 0.05}  # the most a replay number can add or take away
BUY_FEE = 0.001  # of the amount bought; the fee for selling is set by each round
TAX_RATE = 0.15  # of the profit, when something is sold for more than was paid
RISK_WEIGHT = {"cash": 0, "market": 45, "sector": 75, "stock": 100}
WORST_MOVE = -0.95  # nothing can lose more than this in one step, so nothing goes below zero

SMALL_STOCK, SMALL_SECTOR = 0.25, 0.50  # above these shares, any choice counts as high risk
CENT = 0.005


# ---------- What the player owns ----------


@dataclass(frozen=True)
class Portfolio:
    """What each part is worth now, and what was paid for the investments (cash has no price paid)."""

    values: dict[str, float]
    paid: dict[str, float]

    @property
    def total(self) -> float:
        return sum(self.values.values())

    @property
    def cash(self) -> float:
        return self.values["cash"]

    @property
    def invested(self) -> float:
        return sum(self.values[a] for a in INVESTMENTS)

    @property
    def paper_profit(self) -> float:
        """Unrealized profit or loss: worth now, less what was paid, for everything still held."""
        return sum(self.values[a] - self.paid[a] for a in INVESTMENTS)

    @property
    def shares(self) -> dict[str, float]:
        """Each part as a share of the whole (they add up to 1)."""
        total = self.total
        return {a: (self.values[a] / total if total else 0.0) for a in ASSETS}

    @property
    def percents(self) -> dict[str, int]:
        """The shares as whole percents that always add up to exactly 100, for showing on screen.

        Everything is rounded down, then the points left over go to the parts that lost the most.
        """
        exact = {a: share * 100 for a, share in self.shares.items()}
        whole = {a: int(x) for a, x in exact.items()}
        left = (100 if self.total else 0) - sum(whole.values())
        for a in sorted(ASSETS, key=lambda a: whole[a] - exact[a])[:left]:
            whole[a] += 1
        return whole

    @property
    def risk_score(self) -> int:
        """0 (all cash) to 100 (all in one company): each share times its risk weight, added up."""
        return round(sum(self.shares[a] * RISK_WEIGHT[a] for a in ASSETS))


def new_portfolio(money: float, mix: dict[str, float]) -> Portfolio:
    if abs(sum(mix.values()) - 1) > 1e-9 or any(share < 0 for share in mix.values()):
        raise ValueError(f"A mix has to add up to 1 with nothing below zero: {mix}")
    values = {a: money * mix.get(a, 0.0) for a in ASSETS}
    return Portfolio(values, {a: values[a] for a in INVESTMENTS})


# ---------- Trades ----------


@dataclass(frozen=True)
class Trade:
    """What a choice did: dollars sold and bought for each investment, and what it cost."""

    before: Portfolio
    after: Portfolio
    sold: dict[str, float] = field(default_factory=dict)
    bought: dict[str, float] = field(default_factory=dict)
    fees: float = 0.0
    tax: float = 0.0

    @property
    def costs(self) -> float:
        return self.fees + self.tax


def _sell(p: Portfolio, amounts: dict[str, float], sell_fee: float) -> tuple[Portfolio, float, float]:
    """Sell these dollar amounts into cash. Returns the new portfolio, the fees and the tax.

    The price paid is averaged: selling a third of something uses up a third of what was paid for it.
    Profits and losses sold in the same choice are added together before the tax.
    """
    values, paid = dict(p.values), dict(p.paid)
    raised = profit = 0.0
    for asset, amount in amounts.items():
        amount = min(max(amount, 0.0), values[asset])
        if amount <= 0:
            continue
        part = amount / values[asset]
        profit += amount - paid[asset] * part
        paid[asset] *= 1 - part
        values[asset] -= amount
        if values[asset] < CENT:  # sweep up crumbs
            amount += values[asset]
            values[asset] = paid[asset] = 0.0
        raised += amount
    fees = raised * sell_fee
    tax = TAX_RATE * max(0.0, profit - fees)
    values["cash"] += raised - fees - tax
    return Portfolio(values, paid), fees, tax


def _buy(p: Portfolio, amounts: dict[str, float]) -> tuple[Portfolio, float]:
    """Spend these dollar amounts of cash (the fee comes out of them). Returns the portfolio and the fees."""
    values, paid = dict(p.values), dict(p.paid)
    wanted = sum(max(a, 0.0) for a in amounts.values())
    scale = min(1.0, values["cash"] / wanted) if wanted > 0 else 0.0
    fees = 0.0
    for asset, amount in amounts.items():
        spend = max(amount, 0.0) * scale
        fee = spend * BUY_FEE
        values[asset] += spend - fee
        paid[asset] += spend
        values["cash"] -= spend
        fees += fee
    values["cash"] = max(values["cash"], 0.0)  # rounding dust only: spending is capped at the cash there is
    return Portfolio(values, paid), fees


def _finish(before: Portfolio, after: Portfolio, sold, bought, fees: float, tax: float) -> Trade:
    keep = lambda amounts: {a: x for a, x in amounts.items() if x >= CENT}  # noqa: E731
    return Trade(before, after, keep(sold), keep(bought), fees, tax)


def to_mix(p: Portfolio, mix: dict[str, float], sell_fee: float) -> Trade:
    """Sell what is above the mix, then use the cash to top up what is below it."""
    total = p.total
    for _ in range(12):  # selling costs shrink the total the shares are measured against, so close in on it
        sold = {a: max(0.0, p.values[a] - total * mix.get(a, 0.0)) for a in INVESTMENTS}
        middle, selling, tax = _sell(p, sold, sell_fee)
        if abs(middle.total - total) < 1e-9:
            break
        total = middle.total
    bought = {a: max(0.0, total * mix.get(a, 0.0) - middle.values[a]) for a in INVESTMENTS}
    spare = max(0.0, middle.cash - total * mix.get("cash", 0.0))
    wanted = sum(bought.values())
    if wanted > spare:
        bought = {a: x * spare / wanted for a, x in bought.items()}
    after, buying = _buy(middle, bought)
    return _finish(p, after, sold, bought, selling + buying, tax)


def sell_share(p: Portfolio, what: tuple[str, ...], share: float, into: str, sell_fee: float) -> Trade:
    """Sell a share of each holding named, into cash or straight into another investment."""
    sold = {a: p.values[a] * share for a in what if a != into}
    middle, selling, tax = _sell(p, sold, sell_fee)
    if into == "cash":
        return _finish(p, middle, sold, {}, selling, tax)
    proceeds = middle.cash - p.cash
    after, buying = _buy(middle, {into: proceeds})
    return _finish(p, after, sold, {into: proceeds}, selling + buying, tax)


def move_into(p: Portfolio, what: str, points: float, sell_fee: float) -> Trade:
    """Move a share of the whole portfolio into one investment: cash first, then the other holdings."""
    wanted = p.total * points
    sold, still = {}, max(0.0, wanted - p.cash)
    for source in INVESTMENTS:
        if source != what and still > 0:
            sold[source] = min(still, p.values[source])
            still -= sold[source]
    middle, selling, tax = _sell(p, sold, sell_fee)
    spend = min(wanted, middle.cash)
    after, buying = _buy(middle, {what: spend})
    return _finish(p, after, sold, {what: spend}, selling + buying, tax)


def use_cash(p: Portfolio, what: str, share: float) -> Trade:
    """Spend a share of the cash on one investment."""
    spend = p.cash * share
    after, fees = _buy(p, {what: spend})
    return _finish(p, after, {}, {what: spend}, fees, 0.0)


def make_trade(p: Portfolio, action: dict, plan: dict[str, float], sell_fee: float) -> Trade:
    """Turn a choice's action (plain data in scenarios.py) into trades."""
    kind = action["do"]
    if kind == "hold":
        return Trade(p, p)
    if kind == "plan":
        return to_mix(p, plan, sell_fee)
    if kind == "mix":
        return to_mix(p, action["mix"], sell_fee)
    if kind == "sell":
        return sell_share(p, tuple(action["what"]), action["share"], action["into"], sell_fee)
    if kind == "move":
        return move_into(p, action["what"], action["points"], sell_fee)
    if kind == "use_cash":
        return use_cash(p, action["what"], action["share"])
    raise ValueError(f"Unknown action: {kind}")


# ---------- How prices move ----------


def _steady_number(text: str) -> float:
    """The same text always gives the same number from 0 to 1 (FNV hash, then one mulberry32 step).

    Written out in 32 bit steps so a JavaScript version can give exactly the same markets.
    """
    h = 0x811C9DC5
    for byte in text.encode("utf-8"):
        h = ((h ^ byte) * 0x01000193) & 0xFFFFFFFF
    h = (h + 0x6D2B79F5) & 0xFFFFFFFF
    t = ((h ^ (h >> 15)) * (h | 1)) & 0xFFFFFFFF
    t ^= (t + (((t ^ (t >> 7)) * (t | 61)) & 0xFFFFFFFF)) & 0xFFFFFFFF
    return ((t ^ (t >> 14)) & 0xFFFFFFFF) / 4294967296


def wobble(seed: int, round_key: str, stage: str, asset: str) -> float:
    """A small extra move, up or down. Replay number 0 means none."""
    if seed == 0 or asset == "cash":
        return 0.0
    return WOBBLE[asset] * (2 * _steady_number(f"{seed}|{round_key}|{stage}|{asset}") - 1)


def news_moves(rnd, seed: int) -> dict[str, float]:
    """What the news did to prices before the player chooses. Empty when the round has no news move."""
    if not rnd.news:
        return {}
    moves = {a: rnd.news[a] + wobble(seed, rnd.key, "news", a) for a in INVESTMENTS}
    return {"cash": 0.0} | {a: max(m, WORST_MOVE) for a, m in moves.items()}


def after_moves(rnd, seed: int, case: str = "base") -> dict[str, float]:
    """What the event does to prices after the choice. `case` can be "best" or "worst" for the what if table."""
    numbers = {"base": rnd.after, "best": rnd.best, "worst": rnd.worst}[case]
    moves = {a: numbers[a] + (wobble(seed, rnd.key, "after", a) if case == "base" else 0.0) for a in INVESTMENTS}
    return {"cash": 0.0} | {a: max(m, WORST_MOVE) for a, m in moves.items()}


def time_growth(rnd, years: float) -> dict[str, float]:
    """The slow, steady part: growth less the fund's fee, and interest on cash, for the time that passes."""
    return {"cash": rnd.cash_rate * years} | {a: (YEARLY_GROWTH[a] - FUND_FEE[a]) * years for a in INVESTMENTS}


def apply_moves(p: Portfolio, moves: dict[str, float]) -> Portfolio:
    if not moves:
        return p
    return Portfolio({a: p.values[a] * (1 + moves[a]) for a in ASSETS}, p.paid)


# ---------- Playing ----------


@dataclass(frozen=True)
class Setup:
    money: float
    years: int  # length of the whole game
    profile: str
    plan: dict[str, float]  # the starting mix
    seed: int
    rounds: int

    @property
    def round_years(self) -> float:
        return self.years / self.rounds


@dataclass(frozen=True)
class Option:
    """One answer, worked out all the way: used for the player's choice and for the ones not taken."""

    choice_key: str
    trade: Trade
    end: Portfolio
    rating: str
    rating_note: str


@dataclass(frozen=True)
class Turn:
    """One finished round."""

    round_key: str
    start: Portfolio  # before the news
    opened: Portfolio  # after the news, when the player chose
    news: dict[str, float]
    moves: dict[str, float]
    growth: dict[str, float]
    chosen: Option
    others: tuple[Option, ...]
    cases: dict[str, float]  # what the portfolio would be worth in the best, base and worst case
    benchmark_start: float
    benchmark: float

    @property
    def end(self) -> Portfolio:
        return self.chosen.end

    @property
    def change(self) -> float:
        """The whole round, news included, as a share of what the player started the round with."""
        return self.end.total / self.start.total - 1

    @property
    def benchmark_opened(self) -> float:
        """The benchmark after the news, before anything else."""
        return self.benchmark_start * (1 + self.news.get("market", 0.0))

    @property
    def benchmark_change(self) -> float:
        return self.benchmark / self.benchmark_start - 1

    @property
    def edge(self) -> float:
        """Dollars better (or worse) than the average of the answers not taken, in this round alone."""
        return self.end.total - sum(o.end.total for o in self.others) / len(self.others)


@dataclass(frozen=True)
class Game:
    setup: Setup
    portfolio: Portfolio
    benchmark: float  # the same money, all in the whole market fund and never touched
    turns: tuple[Turn, ...] = ()

    @property
    def finished(self) -> bool:
        return len(self.turns) >= self.setup.rounds


def new_game(setup: Setup) -> Game:
    return Game(setup, new_portfolio(setup.money, setup.plan), setup.money)


def open_round(game: Game, rnd) -> tuple[Portfolio, dict[str, float]]:
    """The portfolio after this round's news, and the moves the news caused."""
    moves = news_moves(rnd, game.setup.seed)
    return apply_moves(game.portfolio, moves), moves


def rate(rating: str, p: Portfolio) -> tuple[str, str]:
    """The badge for a choice, given what the player holds after it, and a reason if that changed it.

    Traps stay traps. Otherwise a lot of money in one company or one industry makes any choice high
    risk, and almost everything in cash makes a middle of the road choice a safe one.
    """
    if rating == "trap":
        return rating, ""
    shares = p.shares
    if shares["stock"] > SMALL_STOCK:
        return "high", "" if rating == "high" else f"{shares['stock']:.0%} of your money is in one company."
    if shares["sector"] > SMALL_SECTOR:
        return "high", "" if rating == "high" else f"{shares['sector']:.0%} of your money is in one industry."
    if rating == "moderate" and shares["cash"] >= 0.80:
        return "safe", f"{shares['cash']:.0%} of your money is in cash."
    return rating, ""


def available(rnd, opened: Portfolio) -> list:
    """The round's choices that make sense for what the player owns (you can't swap what you don't have).

    `needs` is the least share the player must have. Besides the four parts it can name "invested"
    (everything but cash) and "narrow" (the tech fund and the single company together). A backup choice
    only appears when fewer than three others are left.
    """
    shares = opened.shares
    shares = shares | {"invested": 1 - shares["cash"], "narrow": shares["sector"] + shares["stock"]}
    fits = [c for c in rnd.choices if all(shares[part] >= least for part, least in c.needs.items())]
    main = [c for c in fits if not c.backup]
    return main if len(main) >= 3 else fits


def work_out(game: Game, rnd, opened: Portfolio, choice, moves: dict[str, float], growth: dict[str, float]) -> Option:
    trade = make_trade(opened, choice.action, game.setup.plan, rnd.sell_fee)
    rating, note = rate(choice.rating, trade.after)
    return Option(choice.key, trade, apply_moves(apply_moves(trade.after, moves), growth), rating, note)


def play_round(game: Game, rnd, choice_key: str) -> Game:
    """Play one answer. Returns a new game; the old one is untouched."""
    if game.finished:
        raise ValueError("This game is finished")
    setup = game.setup
    opened, news = open_round(game, rnd)
    moves, growth = after_moves(rnd, setup.seed), time_growth(rnd, setup.round_years)
    options = [work_out(game, rnd, opened, c, moves, growth) for c in available(rnd, opened)]
    chosen = next((o for o in options if o.choice_key == choice_key), None)
    if chosen is None:
        raise ValueError(f"{choice_key} is not a choice in {rnd.key}")
    cases = {case: apply_moves(apply_moves(chosen.trade.after, after_moves(rnd, setup.seed, case)), growth).total
             for case in ("best", "base", "worst")}
    # The base case is what really happened, wobble included, so the table and the result agree.
    benchmark = game.benchmark * (1 + news.get("market", 0.0)) * (1 + moves["market"]) * (1 + growth["market"])
    turn = Turn(rnd.key, game.portfolio, opened, news, moves, growth, chosen,
                tuple(o for o in options if o is not chosen), cases, game.benchmark, benchmark)
    return replace(game, portfolio=chosen.end, benchmark=benchmark, turns=game.turns + (turn,))


def rewind(game: Game, turn_index: int) -> Game:
    """The game as it was just before this round (0 is the first round)."""
    turn = game.turns[turn_index]
    return replace(game, portfolio=turn.start, benchmark=turn.benchmark_start, turns=game.turns[:turn_index])


# ---------- The end of the game ----------


@dataclass(frozen=True)
class Review:
    """The rounds to talk about at the end. Numbers are places in game.turns; None when there is none."""

    best: int | None
    mistake: int | None
    mistake_kind: str  # "lost", "lucky" (a risky bet that paid off) or "unlucky" (a sound choice that didn't)
    lucky: int | None


def review(game: Game) -> Review:
    """Good decisions and good luck are kept apart.

    Best decision:   the sound choice (safe or moderate) that beat the other answers by the most.
    Biggest mistake: the risky or trap choice that fell furthest behind them. With none of those, the
                     sound choice that cost the most, named as bad luck.
    Lucky break:     the risky or trap choice that came out furthest ahead.
    """
    edges = {i: turn.edge / turn.start.total for i, turn in enumerate(game.turns)}
    sound = [i for i, t in enumerate(game.turns) if t.chosen.rating in ("safe", "moderate")]
    risky = [i for i in edges if i not in sound]
    best = max(sound, key=edges.get, default=None)
    lucky = max(risky, key=edges.get, default=None)
    if lucky is not None and edges[lucky] <= 0:
        lucky = None
    if risky:
        mistake = min(risky, key=edges.get)
        return Review(best, mistake, "lost" if edges[mistake] < 0 else "lucky", lucky)
    costliest = min(sound, key=edges.get, default=None)
    if costliest is None or edges[costliest] >= 0 or costliest == best:
        return Review(best, None, "", None)
    return Review(best, costliest, "unlucky", None)
