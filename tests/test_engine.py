"""The money math: nothing below zero, shares that add up, no money appearing or vanishing."""

import itertools
import random

import pytest

import engine as e
import scenarios as sc


def setup(profile="balanced", years=10, seed=7, money=10_000.0):
    return e.Setup(money, years, profile, sc.PROFILES[profile].mix, seed, len(sc.ROUNDS))


def check(p: e.Portfolio):
    assert all(v >= 0 for v in p.values.values()), p
    assert all(v >= 0 for v in p.paid.values()), p
    assert sum(p.shares.values()) == pytest.approx(1)
    assert p.total == pytest.approx(p.cash + p.invested)
    assert sum(p.percents.values()) == 100
    assert all(abs(p.percents[a] - 100 * p.shares[a]) < 1 for a in e.ASSETS)
    assert 0 <= p.risk_score <= 100


def play(game_setup, pick):
    game = e.new_game(game_setup)
    for rnd in sc.ROUNDS:
        opened, _ = e.open_round(game, rnd)
        game = e.play_round(game, rnd, pick(e.available(rnd, opened)).key)
    return game


def test_thousands_of_random_games_stay_sane():
    rng = random.Random(1)
    for _ in range(3_000):
        s = setup(rng.choice(list(sc.PROFILES)), rng.choice([3, 10]), rng.randrange(10_000), rng.choice([1_000.0, 10_000.0, 1_000_000.0]))
        game = play(s, rng.choice)
        assert game.finished
        for turn in game.turns:
            for p in (turn.start, turn.opened, turn.chosen.trade.after, turn.end, *(o.end for o in turn.others)):
                check(p)
            assert turn.benchmark > 0 and all(v > 0 for v in turn.cases.values())


def test_trading_only_ever_costs_the_fees_and_the_tax():
    rng = random.Random(2)
    for _ in range(500):
        game = play(setup(rng.choice(list(sc.PROFILES)), seed=rng.randrange(999)), rng.choice)
        for turn in game.turns:
            for option in (turn.chosen, *turn.others):
                t = option.trade
                assert t.fees >= 0 and t.tax >= 0
                assert t.after.total == pytest.approx(t.before.total - t.fees - t.tax)


def test_each_round_can_be_worked_out_by_hand():
    game = play(setup(seed=0), lambda choices: choices[0])
    for rnd, turn in zip(sc.ROUNDS, game.turns):
        for a in e.INVESTMENTS:
            grown = turn.chosen.trade.after.values[a] * (1 + rnd.after[a]) * (1 + e.YEARLY_GROWTH[a] - e.FUND_FEE[a])
            assert turn.end.values[a] == pytest.approx(grown)
            assert turn.opened.values[a] == pytest.approx(turn.start.values[a] * (1 + rnd.news.get(a, 0)))
        assert turn.end.cash == pytest.approx(turn.chosen.trade.after.cash * (1 + rnd.cash_rate))


def test_the_benchmark_is_the_untouched_market_fund():
    expected = 10_000.0
    for rnd in sc.ROUNDS:
        expected *= (1 + rnd.news.get("market", 0)) * (1 + rnd.after["market"]) * (1 + 0.0695)
    rng = random.Random(3)
    for _ in range(5):  # whatever the player does
        assert play(setup(seed=0), rng.choice).benchmark == pytest.approx(expected)


def test_same_number_same_market_and_choices_never_change_it():
    first, second = play(setup(), lambda c: c[0]), play(setup(), lambda c: c[-1])
    for a, b in zip(first.turns, second.turns):
        assert (a.news, a.moves, a.growth, a.benchmark) == (b.news, b.moves, b.growth, b.benchmark)
    assert play(setup(), lambda c: c[0]) == first
    other = play(setup(seed=8), lambda c: c[0])
    assert other.turns[0].moves != first.turns[0].moves


def test_wobble_stays_small_and_zero_turns_it_off():
    for seed, rnd, stage, a in itertools.product(range(200), sc.ROUNDS, ("news", "after"), e.INVESTMENTS):
        assert abs(e.wobble(seed, rnd.key, stage, a)) <= (0 if seed == 0 else e.WOBBLE[a])
    draws = [e._steady_number(f"{i}|x") for i in range(4_000)]
    assert 0.48 < sum(draws) / len(draws) < 0.52 and min(draws) < 0.01 and max(draws) > 0.99


def test_a_mix_is_reached():
    start = e.Portfolio({"cash": 500.0, "market": 4_000.0, "sector": 3_000.0, "stock": 2_500.0},
                        {"market": 3_000.0, "sector": 3_500.0, "stock": 1_000.0})
    for mix in ({"market": 0.6, "cash": 0.4}, {"sector": 1.0}, {"cash": 1.0}, sc.PROFILES["bold"].mix):
        after = e.to_mix(start, mix, 0.001).after
        check(after)
        for a in e.ASSETS:
            assert after.shares[a] == pytest.approx(mix.get(a, 0), abs=0.002)


def test_fees_tax_and_prices_paid():
    # Bought for 1,000, now worth 1,500. Selling half: 750 in, 0.75 fee, profit 250 less the fee, taxed at 15%.
    p = e.Portfolio({"cash": 0.0, "market": 1_500.0, "sector": 0.0, "stock": 0.0}, {"market": 1_000.0, "sector": 0.0, "stock": 0.0})
    t = e.sell_share(p, ("market",), 0.5, "cash", 0.001)
    assert t.fees == pytest.approx(0.75)
    assert t.tax == pytest.approx(0.15 * 249.25)
    assert t.after.cash == pytest.approx(750 - 0.75 - 0.15 * 249.25)
    assert t.after.paid["market"] == pytest.approx(500)
    assert t.after.paper_profit == pytest.approx(250)
    # Selling at a loss is never taxed.
    loser = e.Portfolio({"cash": 0.0, "market": 600.0, "sector": 0.0, "stock": 0.0}, {"market": 1_000.0, "sector": 0.0, "stock": 0.0})
    assert e.sell_share(loser, ("market",), 1.0, "cash", 0.001).tax == 0


def test_you_cannot_spend_more_than_you_have():
    p = e.Portfolio({"cash": 100.0, "market": 50.0, "sector": 0.0, "stock": 850.0}, {"market": 50.0, "sector": 0.0, "stock": 900.0})
    t = e.move_into(p, "stock", 0.5, 0.001)  # wants 500, only 150 is not already there
    check(t.after)
    assert t.after.values["market"] == 0 and t.after.cash == pytest.approx(0, abs=0.01)


def test_no_trade_means_no_cost():
    p = e.new_portfolio(10_000, sc.PROFILES["balanced"].mix)
    assert e.make_trade(p, {"do": "hold"}, {}, 0.03).costs == 0
    assert e.to_mix(p, sc.PROFILES["balanced"].mix, 0.03).costs == pytest.approx(0)


def test_badges_follow_what_is_owned():
    mostly_stock = e.new_portfolio(100, {"stock": 0.4, "cash": 0.6})
    mostly_cash = e.new_portfolio(100, {"market": 0.1, "cash": 0.9})
    assert e.rate("moderate", mostly_stock)[0] == "high"
    assert e.rate("safe", e.new_portfolio(100, {"sector": 0.6, "cash": 0.4}))[0] == "high"
    assert e.rate("moderate", mostly_cash)[0] == "safe"
    assert e.rate("trap", mostly_cash)[0] == "trap"


def test_rewind_gives_the_same_game_back():
    game = play(setup(), lambda c: c[0])
    again = e.rewind(game, 5)
    assert len(again.turns) == 5 and again.portfolio == game.turns[4].end and again.benchmark == game.turns[4].benchmark
    for rnd, turn in zip(sc.ROUNDS[5:], game.turns[5:]):
        again = e.play_round(again, rnd, turn.chosen.choice_key)
    assert again == game


def test_review_keeps_luck_and_skill_apart():
    rng = random.Random(4)
    for _ in range(400):
        game = play(setup(rng.choice(list(sc.PROFILES)), rng.choice([3, 10]), rng.randrange(999)), rng.choice)
        r = e.review(game)
        ratings = [t.chosen.rating for t in game.turns]
        if r.best is not None:
            assert ratings[r.best] in ("safe", "moderate")
        if r.lucky is not None:
            assert ratings[r.lucky] in ("high", "trap") and game.turns[r.lucky].edge > 0
        if r.mistake_kind == "lost":
            assert ratings[r.mistake] in ("high", "trap") and game.turns[r.mistake].edge < 0


def test_a_bad_mix_is_refused():
    with pytest.raises(ValueError):
        e.new_portfolio(100, {"cash": 0.5, "market": 0.6})
    with pytest.raises(ValueError):
        e.play_round(e.new_game(setup()), sc.ROUNDS[0], "nonsense")
