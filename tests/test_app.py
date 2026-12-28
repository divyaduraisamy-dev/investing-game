"""The screens, clicked through without a browser."""

import re

import pytest
from streamlit.testing.v1 import AppTest

import engine
import scenarios as sc


def start(**setup):
    at = AppTest.from_file("../app.py", default_timeout=20).run()
    for key, value in setup.items():
        at.session_state[f"setup_{key}"] = value
    at.run()
    at.button(key="start").click().run()
    assert not at.exception
    return at


def answer(at, position=0):
    radio = at.radio[0]
    assert at.button(key="lock").disabled
    radio.set_value(radio.options and list(engine_keys(at))[position]).run()
    assert not at.button(key="lock").disabled
    at.button(key="lock").click().run()
    assert not at.exception
    return at


def engine_keys(at):
    game = at.session_state.game
    rnd = sc.ROUNDS[len(game.turns)]
    return [c.key for c in engine.available(rnd, engine.open_round(game, rnd)[0])]


@pytest.mark.parametrize("position", [0, 1, -1])
@pytest.mark.parametrize("years,profile", [(3, "careful"), (10, "bold")])
def test_whole_game(position, years, profile):
    at = start(years=years, profile=profile)
    for _ in sc.ROUNDS:
        assert at.session_state.screen == "round"
        assert [m.label for m in at.metric] == ["Portfolio value", "Cash", "Allocation", "Round", "Risk score"]
        answer(at, position)
        assert at.session_state.screen == "debrief"
        at.button(key="next").click().run()
        assert not at.exception
    assert at.session_state.screen == "summary"
    assert at.button(key="replay").label == "Replay with different choices"


def test_replay_and_go_back():
    at = start(money=25_000, seed=42)
    first_market = None
    for n in range(len(sc.ROUNDS)):
        answer(at)
        if n == 0:
            at.button(key="again").click().run()  # try the round again
            assert at.session_state.game.turns == () and at.session_state.screen == "round"
            assert "You picked this last time." in at.radio[0].proto.captions[0]
            answer(at)
        at.button(key="next").click().run()
    first_market = [t.moves for t in at.session_state.game.turns]
    at.selectbox(key="go_back_to").set_value(5).run()
    at.button(key="go_back").click().run()
    assert len(at.session_state.game.turns) == 5
    for _ in range(5):
        answer(at, 1)
        at.button(key="next").click().run()
    assert [t.moves for t in at.session_state.game.turns] == first_market
    assert len(at.session_state.finished) == 2
    at.button(key="replay").click().run()
    assert at.session_state.game.turns == () and at.session_state.game.setup.seed == 42
    for _ in sc.ROUNDS:
        answer(at)
        at.button(key="next").click().run()
    at.button(key="new_market").click().run()
    assert at.session_state.game.setup.seed != 42 and at.session_state.game.setup.money == 25_000


def test_change_setup_remembers_the_last_one():
    at = start(money=50_000, years=3, profile="careful", seed=9)
    for _ in sc.ROUNDS:
        answer(at)
        at.button(key="next").click().run()
    at.button(key="change_setup").click().run()
    assert not at.exception
    assert at.number_input(key="setup_money").value == 50_000
    assert at.radio(key="setup_profile").value == "careful"
    assert at.number_input(key="setup_seed").value == 9


def test_disclaimer_first_and_last():
    at = start()
    text = lambda: [h.proto.body for h in at.get("html")]  # noqa: E731
    assert any(sc.DISCLAIMER in t for t in text())
    for _ in sc.ROUNDS:
        answer(at)
        at.button(key="next").click().run()
    assert sum(sc.DISCLAIMER in t for t in text()) == 2


def test_app_words_have_no_dashes():
    """Words typed straight into app.py and look.py, as the player sees them."""
    at = start(years=3)
    seen = []

    def collect():
        for kind in ("title", "header", "subheader", "markdown", "caption"):
            seen.extend(e.value for e in at.get(kind) if hasattr(e, "value"))
        seen.extend(m.label + m.value + m.delta for m in at.metric)
        seen.extend(b.label for b in at.button)
        seen.extend(e.label for e in at.expander)
        for h in at.get("html"):
            if "<style" not in h.proto.body and "<script" not in h.proto.body:
                seen.append(re.sub(r"<[^>]+>", " ", h.proto.body))

    collect()
    for _ in sc.ROUNDS:
        answer(at, -1)
        collect()
        at.button(key="next").click().run()
        collect()
    for text in seen:
        assert not re.search("[-\u2010-\u2015\u2212]", text), text
