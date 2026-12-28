"""The rounds: complete, fair, readable, and true to their own numbers."""

import re
from statistics import mean

import pytest

import engine as e
import scenarios as sc
from test_engine import play, setup

EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]")


def words():
    """Every piece of text a player can read in scenarios.py."""
    yield from (sc.DISCLAIMER, *sc.NAMES.values(), *sc.WHAT_IT_IS.values(), *sc.RATINGS.values())
    for p in sc.PROFILES.values():
        yield from (p.name, p.about)
    for t in sc.TERMS.values():
        yield from (t.name, t.meaning, t.matters)
    for r in sc.ROUNDS:
        yield from (r.kind, r.title, *r.story, r.question, r.what_happened, r.best_note, r.base_note, r.worst_note, *r.time_note.values())
        for c in r.choices:
            yield from (c.label, c.detail, c.idea, c.why, c.why_cash)


def test_no_emojis_and_no_dashes():
    for text in words():
        assert not re.search("[-\u2010-\u2015\u2212]", text), text
        assert not EMOJI.search(text), text


def test_rounds_are_complete():
    assert 8 <= len(sc.ROUNDS) <= 10
    assert len({r.key for r in sc.ROUNDS}) == len(sc.ROUNDS)
    for r in sc.ROUNDS:
        assert len({c.key for c in r.choices}) == len(r.choices)
        assert all(t in sc.TERMS for t in r.terms)
        assert all(c.rating in sc.RATINGS and c.why for c in r.choices)
        assert {c.rating for c in r.choices} & {"high", "trap"}, r.key
        assert {c.rating for c in r.choices} & {"safe", "moderate"}, r.key
    used = {t for r in sc.ROUNDS for t in r.terms}
    assert used == set(sc.TERMS), "a glossary word no round shows"


def test_mixes_add_up():
    mixes = [p.mix for p in sc.PROFILES.values()] + [c.action["mix"] for r in sc.ROUNDS for c in r.choices if "mix" in c.action]
    for mix in mixes:
        assert sum(mix.values()) == pytest.approx(1) and set(mix) <= set(e.ASSETS)


@pytest.mark.parametrize("mix", [{"cash": 1.0}, {"market": 1.0}, {"sector": 1.0}, {"stock": 1.0}, *[p.mix for p in sc.PROFILES.values()]])
def test_always_three_or_four_choices(mix):
    for r in sc.ROUNDS:
        assert 3 <= len(e.available(r, e.new_portfolio(10_000, mix))) <= 4, r.key


def test_best_and_worst_really_are():
    """Even with the biggest wobble, what happens stays between the best and the worst case."""
    for r in sc.ROUNDS:
        for a in e.INVESTMENTS:
            assert r.worst[a] < r.after[a] - e.WOBBLE[a], (r.key, a)
            assert r.best[a] > r.after[a] + e.WOBBLE[a], (r.key, a)


def test_the_crash_is_a_real_crash():
    for seed in range(300):
        assert -0.40 <= e.news_moves(sc.ROUND_BY_KEY["crash"], seed)["sector"] <= -0.25


def test_the_story_matches_the_numbers():
    """Words like "slipped" and "recovered" have to be true for every replay number."""
    signs = {"tip": {"market": 1, "stock": 1}, "hot": {"sector": -1}, "tariffs": {"market": 1, "sector": 1, "stock": -1},
             "earnings": {"stock": -1}, "rates": {"market": 1, "sector": -1}, "crash": {"market": 1, "sector": 1},
             "crunch": {"market": 1, "sector": 1, "stock": 1}, "election": {"market": 1, "sector": 1, "stock": 1},
             "finish": {"market": -1, "sector": -1, "stock": -1}}
    for key, wanted in signs.items():
        for seed in range(500):
            moves = e.after_moves(sc.ROUND_BY_KEY[key], seed)
            assert all(moves[a] * sign >= 0 for a, sign in wanted.items()), (key, seed, moves)


def test_comparisons_in_the_story_hold():
    """"X did better than Y" has to survive every wobble."""
    ahead = {"tip": [("stock", "market"), ("stock", "sector")], "tariffs": [("market", "stock"), ("sector", "stock")],
             "earnings": [("market", "stock")], "rates": [("market", "sector")], "crash": [("market", "sector")],
             "regulators": [("market", "sector")]}
    for key, pairs in ahead.items():
        for seed in range(500):
            moves = e.after_moves(sc.ROUND_BY_KEY[key], seed)
            assert all(moves[a] > moves[b] for a, b in pairs), (key, seed, moves)
    for seed in range(500):  # "its price drops the most"
        news = e.news_moves(sc.ROUND_BY_KEY["tariffs"], seed)
        assert news["stock"] < min(news["market"], news["sector"])


@pytest.mark.parametrize("years", [3, 10])
@pytest.mark.parametrize("profile", list(sc.PROFILES))
def test_the_game_teaches_the_right_thing(profile, years):
    """Over a whole game, steady choices beat traps and big bets. Single rounds may still reward a gamble."""
    order = list(sc.RATINGS)

    def average(pick):
        return mean(play(setup(profile, years, seed), pick).portfolio.total for seed in range(25))

    steady = average(lambda cs: next(c for c in cs if c.rating == "moderate"))
    traps = average(lambda cs: max(cs, key=lambda c: order.index(c.rating)))
    bets = average(lambda cs: next((c for c in cs if c.rating == "high"), cs[0]))
    assert steady > traps and steady > bets
    follow = e.play_round(e.new_game(setup(profile, years)), sc.ROUNDS[0], "follow").turns[0]
    assert follow.edge > 0 and follow.chosen.rating == "high", "the first gamble pays off, which is the point"
