"""Investing Game: a practice game about investing for complete beginners.

Run it with:  uv run streamlit run app.py --server.port 8592 --server.headless true

This file is only the screens. The money math is in engine.py, the rounds are in scenarios.py and the
styles are in look.py. Everything about the game being played is in st.session_state (see start_state);
buttons change it through callbacks, and then the page draws whatever screen is current.
"""

from __future__ import annotations

import random

import streamlit as st

import engine
import look
import scenarios as sc
from look import change, money, money_change, plain

NAME = "Investing Game"
DEFAULTS = {"money": 10_000, "years": 10, "profile": "balanced", "seed": 7}


# ---------- State and callbacks ----------


def start_state() -> None:
    """Set up everything the game remembers, once per visit."""
    if "screen" in st.session_state:
        return
    st.session_state.screen = "setup"  # setup, round, debrief or summary
    st.session_state.game = None  # an engine.Game
    st.session_state.visit = 0  # goes up with every new screen, so each round's widgets start fresh
    st.session_state.last_time = {}  # round -> the answer given the last time it was played
    st.session_state.finished = []  # finished games, to compare at the end
    fill_setup(**DEFAULTS)


def fill_setup(money: float, years: int, profile: str, seed: int) -> None:
    st.session_state.setup_money = int(money)
    st.session_state.setup_years = years
    st.session_state.setup_profile = profile
    st.session_state.setup_seed = seed


def show(screen: str) -> None:
    st.session_state.screen = screen
    st.session_state.visit += 1


def begin(setup: engine.Setup) -> None:
    st.session_state.game = engine.new_game(setup)
    show("round")


def on_start() -> None:
    state = st.session_state
    profile = state.setup_profile
    begin(engine.Setup(float(state.setup_money), state.setup_years, profile, sc.PROFILES[profile].mix,
                       int(state.setup_seed), len(sc.ROUNDS)))


def on_lock(radio_key: str) -> None:
    choice = st.session_state.get(radio_key)
    if choice is None:
        return
    game = st.session_state.game
    rnd = sc.ROUNDS[len(game.turns)]
    st.session_state.game = engine.play_round(game, rnd, choice)
    st.session_state.last_time = st.session_state.last_time | {rnd.key: choice}
    show("debrief")


def on_next() -> None:
    game = st.session_state.game
    if not game.finished:
        show("round")
        return
    setup = game.setup
    st.session_state.finished = st.session_state.finished + [{
        "Game": f"Game {len(st.session_state.finished) + 1}",
        "Setup": f"{setup.years} years, {sc.PROFILES[setup.profile].name.lower()}, replay number {setup.seed}",
        "Started with": plain(money(setup.money)),
        "You": plain(money(game.portfolio.total)),
        "Whole market fund": plain(money(game.benchmark)),
    }]
    show("summary")


def on_go_back(turn_index: int | None = None) -> None:
    """Play one round again: the last one, or the one picked at the end of the game."""
    game = st.session_state.game
    index = st.session_state.get("go_back_to", 0) if turn_index is None else turn_index
    st.session_state.game = engine.rewind(game, index)
    show("round")


def on_replay(new_market: bool = False) -> None:
    setup = st.session_state.game.setup
    if new_market:
        seed = random.choice([n for n in range(1, 10_000) if n != setup.seed])
        setup = engine.replace(setup, seed=seed)
    begin(setup)


def on_change_setup() -> None:
    setup = st.session_state.game.setup
    fill_setup(setup.money, setup.years, setup.profile, setup.seed)
    show("setup")


# ---------- Pieces used on more than one screen ----------


def top_bar(p: engine.Portfolio, number: int, moved: float | None, since: str) -> None:
    """Portfolio value, cash, allocation, round and risk score."""
    with st.container(key="topbar"):
        st.metric("Portfolio value", plain(money(p.total)), None if moved is None else f"{change(moved)} {since}",
                  delta_color="off", delta_arrow="off", height="stretch")
        st.metric("Cash", plain(money(p.cash)), height="stretch")
        st.metric("Allocation", f"{100 - p.percents['cash']}% invested", height="stretch",
                  help="How much of your money is in investments. The rest is in cash. The bar below shows the parts.")
        st.metric("Round", f"{number} of {len(sc.ROUNDS)}", height="stretch")
        st.metric("Risk score", f"{p.risk_score} of 100", look.risk_word(p.risk_score), delta_color="off", delta_arrow="off",
                  height="stretch",
                  help="0 is all cash and 100 is everything in one company. Each part counts for its share: cash 0, "
                       "whole market fund 45, tech fund 75, one company 100.")
    look.mix_bar(p)


CHART_NOTE = ("The dashed line is the same starting money, all in the whole market fund and never touched. "
              "Points between two rounds show the news hitting prices.")


def chart_side(game: engine.Game, news=None) -> None:
    st.subheader("You and the market", anchor=False)
    look.chart(game, key=f"chart_{st.session_state.visit}", news=news)
    st.caption(CHART_NOTE)
    with st.expander("See the chart as a table"):
        look.chart_table(game, news)


def glossary(rnd: sc.Round) -> None:
    terms = [sc.TERMS[t] for t in rnd.terms]
    with st.expander("Why this term matters: " + ", ".join(look.small_first(t.name) for t in terms)):
        for term in terms:
            st.markdown(plain(f"**{term.name}.** {term.meaning} *Why it matters:* {term.matters}"))


def when(setup: engine.Setup, turn_index: int) -> str:
    if setup.years == setup.rounds:
        return f"year {turn_index + 1} of {setup.years}"
    months = setup.years * 12 / setup.rounds
    return f"about month {max(1, round(turn_index * months))} of {setup.years * 12}"


# ---------- Screens ----------


def setup_screen() -> None:
    look.paragraph(sc.DISCLAIMER, kind="notice")
    st.title("Practice investing without losing real money", anchor=False)
    look.paragraph("Ten rounds, one decision in each. Prices will crash, headlines will shout and friends will brag. You will "
                   "see what your choice did to your money, and why.")
    left, right = st.columns([3, 2], gap="large")
    with left:
        st.header("Set up your game", anchor=False)
        st.number_input("Pretend money to start with, in dollars", min_value=1_000, max_value=1_000_000, step=1_000, key="setup_money")
        st.segmented_control("How long can you leave it alone?", [3, 10], format_func=lambda y: f"{y} years", required=True,
                             key="setup_years", help="The game always has ten rounds. In the 10 year game a whole year passes in "
                             "each one, so prices have more time to recover. In the 3 year game it is under four months.")
        st.radio("Pick your starting mix", list(sc.PROFILES), format_func=lambda k: sc.PROFILES[k].name,
                 captions=[p.about for p in sc.PROFILES.values()], key="setup_profile", width="stretch")
        with st.expander("Replay number"):
            st.number_input("Replay number", min_value=0, max_value=9_999, step=1, key="setup_seed", label_visibility="collapsed")
            st.markdown("The same number always gives the same market, so you can test another reaction to the same crash. "
                        "A new number makes each rise and fall a little bigger or smaller. 0 turns that off.")
        st.button("Start the game", type="primary", key="start", on_click=on_start)
    with right:
        st.header("What you can own", anchor=False)
        for asset in engine.ASSETS:
            st.markdown(f"**{sc.NAMES[asset]}**  \n{sc.WHAT_IT_IS[asset]}")
        with st.expander("How the game does the math"):
            st.markdown(plain(
                "Each round has four steps.\n"
                "1. **News.** Prices move before you can react.\n"
                "2. **Your choice.** Buying costs 0.1% of the amount, and so does selling. Selling at a profit also costs 15% of the "
                "profit in tax. In real life, losses can often lower your tax. The game leaves that out.\n"
                "3. **What happens next.** Prices move again, by the same amount whatever you chose.\n"
                "4. **Time passes.** The funds and the company grow by 6% to 8% a year, less a small fund fee. Cash earns 3% to 4.5%.\n\n"
                "You can't borrow, so you can never lose more than you have. The numbers are invented to feel real. They are not a "
                "forecast."))


def round_screen(game: engine.Game) -> None:
    index = len(game.turns)
    rnd = sc.ROUNDS[index]
    opened, news = engine.open_round(game, rnd)
    look.paragraph(sc.DISCLAIMER, kind="notice")
    top_bar(opened, index + 1, opened.total / game.portfolio.total - 1 if news else None, "on the news")

    left, right = st.columns([3, 2], gap="large")
    with left:
        look.paragraph(f"{rnd.kind}, {when(game.setup, index)}", kind="kicker")
        st.title(rnd.title, anchor=False)
        look.paragraph(*rnd.story)
        if news:
            look.paragraph("What the news did to prices", kind="kicker")
            look.price_list(news)
        choices = {c.key: c for c in engine.available(rnd, opened)}
        before = st.session_state.last_time.get(rnd.key)
        captions = []
        for choice in choices.values():
            detail = choice.detail
            if choice.action["do"] == "plan":
                detail += f" Your mix: {look.mix_words(game.setup.plan)}."
            captions.append(detail + (" You picked this last time." if choice.key == before else ""))
        key = f"choice_{st.session_state.visit}"
        picked = st.radio(rnd.question, list(choices), index=None, format_func=lambda k: choices[k].label, captions=captions, key=key, width="stretch")
        st.button("Lock in my choice", type="primary", key="lock", disabled=picked is None, on_click=on_lock, args=(key,))
        glossary(rnd)
    with right:
        chart_side(game, (opened, news))


def luck_line(turn: engine.Turn) -> str:
    """A reminder when the result and the decision point in different directions."""
    leads = [(turn.end.total - o.end.total) / turn.start.total for o in turn.others]
    beat_most = sum(x > 0.002 for x in leads) > len(leads) / 2
    lost_to_most = sum(x < -0.002 for x in leads) > len(leads) / 2
    if turn.chosen.rating in ("high", "trap") and beat_most:
        start = "It paid off this time." if turn.change > 0 else "It did better than most of the other answers this time."
        return start + " The badge rates the decision, not the result: a risky choice that works out is still risky."
    if turn.chosen.rating in ("safe", "moderate") and lost_to_most:
        return "Most of the other answers did better this time. That does not make this a bad decision: sound choices have bad rounds too."
    return ""


def what_you_traded(trade: engine.Trade) -> str:
    if not trade.sold and not trade.bought:
        return "You did not buy or sell anything, so there were no costs."
    parts = [f"sold {money(x)} of the {sc.NAMES[a].lower()}" if a != "stock" else f"sold {money(x)} of {sc.COMPANY}" for a, x in trade.sold.items()]
    parts += [f"bought {money(x)} of the {sc.NAMES[a].lower()}" if a != "stock" else f"bought {money(x)} of {sc.COMPANY}" for a, x in trade.bought.items()]
    listed = parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]
    costs = f"That cost {money(trade.fees)} in fees" + (f" and {money(trade.tax)} in tax." if trade.tax >= engine.CENT else " and no tax.")
    return f"You {listed}. {costs}"


def debrief_screen(game: engine.Game) -> None:
    turn = game.turns[-1]
    number = len(game.turns)
    rnd = sc.ROUND_BY_KEY[turn.round_key]
    choices = {c.key: c for c in rnd.choices}
    choice, chosen, end = choices[turn.chosen.choice_key], turn.chosen, turn.end
    look.paragraph(sc.DISCLAIMER, kind="notice")
    top_bar(end, number, turn.change, "this round")

    left, right = st.columns([3, 2], gap="large")
    with left:
        look.paragraph(f"Round {number}: {rnd.title}", kind="kicker")
        st.title("What just happened", anchor=False)
        look.paragraph(f"You chose \"{choice.label}\".")
        look.badge(chosen.rating)
        for line in (chosen.rating_note, luck_line(turn)):
            if line:
                look.paragraph(line, kind="quiet")
        look.paragraph(rnd.what_happened)
        look.facts([
            ("This round", change(turn.change), f"{money_change(end.total - turn.start.total)}, news included"),
            ("Cash", money(end.cash), f"{end.percents['cash']}% of your money"),
            ("Investments", money(end.invested), "what they are worth now"),
            paper(end, "unrealized: compared with what you paid"),
            ("Whole market fund", change(turn.benchmark_change), "this round, on its own"),
        ])
        look.paragraph(what_you_traded(chosen.trade), kind="quiet")

        st.subheader(f"Why: {look.small_first(choice.idea)}", anchor=False)
        in_cash = chosen.trade.after.shares["cash"] >= 0.80
        look.paragraph(choice.why_cash if in_cash and choice.why_cash else choice.why)
        if game.setup.years in rnd.time_note:
            look.paragraph(rnd.time_note[game.setup.years])
    with right:
        chart_side(game)

    st.subheader("What could have happened", anchor=False)
    same = abs(turn.cases["best"] - turn.cases["worst"]) < 0.5
    st.markdown("The same choice, in three different worlds. You got the base case."
                + (" You were all in cash, so they end the same: safe from the worst case, and left out of the best one." if same else ""))
    notes = {"best": ("Best case", rnd.best_note), "base": ("Base case", rnd.base_note), "worst": ("Worst case", rnd.worst_note)}
    st.table([{"": name, "What happens": note, "Your portfolio": plain(money(turn.cases[case])),
               "This round": change(turn.cases[case] / turn.start.total - 1)} for case, (name, note) in notes.items()], hide_index=True)

    st.subheader("If you had chosen differently", anchor=False)
    st.markdown("The same round and the same prices, with the other answers.")
    st.table([{"Choice": choices[o.choice_key].label, "Risk": sc.RATINGS[o.rating], "Your portfolio": plain(money(o.end.total)),
               "Compared with yours": plain(compared(o.end.total - end.total))} for o in turn.others], hide_index=True)

    with st.expander("See the math, step by step"):
        math_table(turn)
    glossary(rnd)

    with st.container(horizontal=True, gap="small"):
        last = game.finished
        st.button("See how it ended" if last else "Next round", type="primary", key="next", on_click=on_next)
        st.button("Try this round again", key="again", on_click=on_go_back, args=(number - 1,))


def paper(p: engine.Portfolio, note: str) -> tuple[str, str, str]:
    if p.invested < 0.5:
        return "Paper profit or loss", "none", "you own no investments right now"
    return "Paper profit or loss", money_change(p.paper_profit), note


def compared(x: float) -> str:
    return "about the same" if abs(x) < 0.5 else f"{money(x)} {'more' if x > 0 else 'less'}"


def math_table(turn: engine.Turn) -> None:
    trade = turn.chosen.trade
    rows = []
    for a in engine.ASSETS:
        if max(turn.start.values[a], trade.after.values[a]) < engine.CENT:
            continue
        rows.append({
            "": sc.NAMES[a],
            "Start": plain(money(turn.start.values[a])),
            "Step 1: news": change(turn.news.get(a, 0.0)),
            "Step 2: after your trades": plain(money(trade.after.values[a])),
            "Step 3: what happened next": change(turn.moves[a]),
            "Step 4: time passing": change(turn.growth[a]),
            "End": plain(money(turn.end.values[a])),
        })
    rows.append({"": "Total", "Start": plain(money(turn.start.total)), "Step 1: news": change(turn.opened.total / turn.start.total - 1),
                 "Step 2: after your trades": plain(money(trade.after.total)),
                 "Step 3: what happened next": "", "Step 4: time passing": "", "End": plain(money(turn.end.total))})
    st.table(rows, hide_index=True)
    st.markdown(plain(f"End = step 2 × (1 + step 3) × (1 + step 4). Trading costs this round: "
                      f"{money(trade.costs) if trade.costs else '$0'}."))


def summary_screen(game: engine.Game) -> None:
    setup, final = game.setup, game.portfolio
    gain, gap = final.total - setup.money, final.total - game.benchmark
    look.paragraph(sc.DISCLAIMER, kind="notice")
    st.title("How it ended", anchor=False)
    look.facts([
        ("You finished with", money(final.total), f"{change(gain / setup.money)} in {setup.years} years"),
        ("You started with", money(setup.money), f"{sc.PROFILES[setup.profile].name} starting mix"),
        ("Whole market fund", money(game.benchmark), f"{change(game.benchmark / setup.money - 1)}, never touched"),
        ("You and the fund", "level" if abs(gap) < 0.5 else money(gap), "" if abs(gap) < 0.5 else "ahead of the fund" if gap > 0 else "behind the fund"),
        paper(final, "what you still hold, not sold or taxed yet"),
    ])
    if gap > 0:
        look.paragraph("You beat the simple fund. Look at your badges before you celebrate: if risky choices got you here, the same "
                       "choices could end very differently in another market.")
    else:
        look.paragraph("You ended behind the simple fund, and so do most people who trade a lot, professionals included. Part of the gap "
                       "may be cash you kept on purpose, and that is a fair price for calmer rounds.")
    look.chart(game, key=f"chart_{st.session_state.visit}", height=400)
    st.caption(CHART_NOTE)

    verdicts(game)

    with st.expander("Every round in a table"):
        st.table([{"Round": f"{i}. {sc.ROUND_BY_KEY[t.round_key].title}", "Your choice": label_of(t), "Risk": sc.RATINGS[t.chosen.rating],
                   "Your portfolio": plain(f"{money(t.end.total)}, {change(t.change)}"),
                   "Whole market fund": plain(f"{money(t.benchmark)}, {change(t.benchmark_change)}")}
                  for i, t in enumerate(game.turns, 1)], hide_index=True)
    if len(st.session_state.finished) > 1:
        st.subheader("Your games so far", anchor=False)
        st.table(st.session_state.finished, hide_index=True)

    st.header("Play it again", anchor=False)
    st.markdown(f"This was replay number **{setup.seed}**. Replaying keeps the same market, so only your choices change the result.")
    with st.container(horizontal=True, gap="small"):
        st.button("Replay with different choices", type="primary", key="replay", on_click=on_replay)
        st.button("Try a new market", key="new_market", on_click=on_replay, kwargs={"new_market": True})
        st.button("Change my setup", key="change_setup", on_click=on_change_setup)
    with st.container(horizontal=True, gap="small", vertical_alignment="bottom"):
        st.selectbox("Or go back to one round and carry on from there", range(len(game.turns)), key="go_back_to", width=420,
                     format_func=lambda i: f"{i + 1}. {sc.ROUND_BY_KEY[game.turns[i].round_key].title}")
        st.button("Go back to this round", key="go_back", on_click=on_go_back)
    look.paragraph(sc.DISCLAIMER, kind="notice")


def label_of(turn: engine.Turn) -> str:
    return next(c.label for c in sc.ROUND_BY_KEY[turn.round_key].choices if c.key == turn.chosen.choice_key)


def verdicts(game: engine.Game) -> None:
    """Best decision, biggest mistake and, when there was one, the lucky break."""
    found = engine.review(game)
    cards = []
    if found.best is None:
        cards.append(("Best decision", None, "Every choice you made was a risky one, so there is no sound decision to point to. Try a "
                      "replay with a few boring answers and compare."))
    else:
        turn = game.turns[found.best]
        cards.append(("Best decision", turn, f"A sound choice that ended the round {against(turn)}."))
    if found.mistake is None:
        cards.append(("Biggest mistake", None, "None that stands out. You stayed away from the traps and the big bets."))
    else:
        turn = game.turns[found.mistake]
        text = {
            "lost": f"This risky choice ended the round {against(turn)}.",
            "lucky": f"None of your risky choices backfired. This one came closest, and still ended the round {against(turn)}. "
                     f"In the worst case, you would have been left with {money(turn.cases['worst'])}.",
            "unlucky": f"You had no traps and no big bets, so this is bad luck more than a mistake. It ended the round {against(turn)}.",
        }[found.mistake_kind]
        cards.append(("Biggest mistake", turn, text))
    if found.lucky is not None and found.mistake_kind != "lucky":
        turn = game.turns[found.lucky]
        cards.append(("Lucky break", turn, f"A risky choice that ended the round {against(turn)}. It could have gone the other way: in the "
                      f"worst case, you would have been left with {money(turn.cases['worst'])}."))
    for number, (column, (title, turn, text)) in enumerate(zip(st.columns(len(cards)), cards)):
        with column, st.container(key=f"card-{number}", height="stretch"):
            st.subheader(title, anchor=False)
            if turn is not None:
                look.paragraph(f"Round {game.turns.index(turn) + 1}: {sc.ROUND_BY_KEY[turn.round_key].title}", kind="kicker")
                look.paragraph(label_of(turn) + ".")
                look.badge(turn.chosen.rating)
            look.paragraph(text)


def against(turn: engine.Turn) -> str:
    if abs(turn.edge) < 0.5:
        return "level with the average of the other answers"
    return f"{money(turn.edge)} {'ahead of' if turn.edge > 0 else 'behind'} the average of the other answers"


# ---------- The page ----------


def main() -> None:
    st.set_page_config(page_title=NAME, page_icon=":material/show_chart:", layout="wide")
    start_state()
    look.apply()
    look.header(NAME)
    game = st.session_state.game
    screen = st.session_state.screen
    if screen == "round":
        round_screen(game)
    elif screen == "debrief":
        debrief_screen(game)
    elif screen == "summary":
        summary_screen(game)
    else:
        setup_screen()
    if st.session_state.visit:
        look.to_top(f"screen {st.session_state.visit}")


main()
