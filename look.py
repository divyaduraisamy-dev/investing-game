"""The look of divyaduraisamy.org for the game: page styles, small HTML pieces and the chart.

The colours and fonts are in .streamlit/config.toml. Colours in here come in pairs, light-dark(light, dark),
so they follow whichever one the player is using. The badge colours are the ones Keep or Toss uses on the
site, and they always sit next to a shape and words, never on their own.
"""

from __future__ import annotations

from dataclasses import dataclass
from html import escape

import plotly.graph_objects as go
import streamlit as st

import scenarios as sc
from engine import ASSETS, Game, Portfolio

CREAM, BLACK = "#f2ead3", "#000000"
MUTED = {"dark": "#a89f86", "light": "#6d6650"}  # the comparison line and the axis words
GRID = {"dark": "#2c281d", "light": "#d6cba9"}

CSS = """
<style>
  :root { --sketch: 255px 18px 225px 18px / 18px 225px 18px 255px; --head: 5.6rem; --side: clamp(1rem, 6vw, 5rem); }
  .stApp { --line: color-mix(in srgb, currentColor 45%, transparent); --quiet: light-dark(#4a463c, #c9c1a9);
    --soft: color-mix(in srgb, currentColor 7%, transparent); --paper: light-dark(#f2ead3, #000000);
    --safe: light-dark(#1b6a33, #8fd8a3); --high: light-dark(#8a4f00, #f3c46b); --trap: light-dark(#b0241a, #ff9a90); }
  .block-container { max-width: 76rem; padding: calc(var(--head) + 1.2rem) var(--side) 4rem; }

  /* The game's name, in a bar that stays at the top while the page scrolls under it. Streamlit's own
     menu sits on the same bar, so its strip is see through and just as tall. */
  .gamehead { position: fixed; inset: 0 0 auto 0; z-index: 999980; height: var(--head); background: var(--paper); border-bottom: 1px solid currentColor; }
  .gamehead p { display: flex; align-items: center; box-sizing: border-box; height: 100%; max-width: 76rem; margin: 0 auto; padding: 0 var(--side);
    font-family: "Neat Handwriting", "Rubik", sans-serif; font-size: 3.3rem; line-height: 1; white-space: nowrap; }
  [data-testid="stHeader"] { height: var(--head) !important; background: transparent !important; }
  [data-testid="stToolbar"] { height: 100% !important; }
  [data-testid="stMain"] { scroll-padding-top: calc(var(--head) + 1rem); }

  h1 { font-size: clamp(1.9rem, 4.5vw, 2.6rem) !important; padding: 0 0 0.3rem !important; }
  h2 { font-size: 1.8rem !important; } h3 { font-size: 1.4rem !important; }
  .stApp [data-testid="stMarkdownContainer"] p, .stApp [data-testid="stMarkdownContainer"] li { line-height: 1.55; }
  p.say { font-size: 1.08rem; line-height: 1.6; margin: 0 0 0.7rem; max-width: 42rem; }
  p.kicker { font-size: 0.85rem; font-weight: 600; letter-spacing: 0.07em; text-transform: uppercase; color: var(--quiet); margin: 0; }
  p.quiet { color: var(--quiet); margin: 0 0 0.5rem; line-height: 1.5; }
  p.notice { border: 2px solid var(--line); border-radius: var(--sketch); padding: 0.6rem 1.1rem; margin: 0; font-size: 0.92rem; line-height: 1.45; }

  /* Buttons: a slightly uneven outline, like a box drawn by hand */
  .stButton button { min-height: 44px; border-width: 2px; border-color: currentColor; border-radius: var(--sketch); padding: 0.4rem 1.4rem; }
  .stButton button p { font-weight: 500; white-space: normal; }
  .stButton button:disabled, .stButton button:disabled p { color: var(--quiet) !important; border-color: var(--line) !important; background: transparent !important; }
  button[kind="primary"]:not(:disabled), button[kind="primary"]:not(:disabled) p { color: var(--paper) !important; }
  :focus-visible { outline: 3px solid currentColor !important; outline-offset: 3px; }

  /* Choices: each answer and its small print is one box, thicker when picked. The label's ::after covers
     the box, so a tap anywhere in it counts. */
  [data-testid="stRadio"], [data-testid="stRadioGroup"] { width: 100% !important; }
  [data-testid="stRadioGroup"] { gap: 0.6rem !important; }
  [data-testid="stRadioGroup"] > div { position: relative; width: 100%; padding: 0.7rem 1rem 0.75rem; border: 2px solid var(--line); border-radius: 14px; box-sizing: border-box; }
  [data-testid="stRadioGroup"] > div:hover { border-color: currentColor; }
  [data-testid="stRadioGroup"] > div:has([data-selected="true"]) { border-color: currentColor; background: var(--soft); box-shadow: inset 0 0 0 1px currentColor; }
  [data-testid="stRadioGroup"] > div:focus-within:has(:focus-visible) { outline: 3px solid currentColor; outline-offset: 3px; }
  [data-testid="stRadioOption"]::after { content: ""; position: absolute; inset: 0; cursor: pointer; }
  [data-testid="stRadioOption"][data-selected="true"] > div:first-of-type > div > div { background: var(--paper) !important; }
  [data-testid="stRadioOption"] p { font-weight: 500; font-size: 1.02rem; }
  [data-testid="stWidgetLabel"] p { font-weight: 600; } [data-testid="stRadio"] [data-testid="stWidgetLabel"] p { font-size: 1.1rem; }
  [data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p { color: var(--quiet) !important; opacity: 1; }

  /* The bar of numbers at the top */
  .st-key-topbar { display: grid !important; grid-template-columns: repeat(auto-fit, minmax(9.5rem, 1fr)); gap: 0.6rem; }
  .st-key-topbar > div { width: auto !important; min-width: 0; }
  .st-key-topbar [data-testid="stMetric"] { border: 2px solid var(--line); border-radius: 14px; padding: 0.55rem 0.9rem 0.6rem; height: 100%; box-sizing: border-box; }
  [data-testid="stMetricLabel"] p { font-size: 0.9rem; color: var(--quiet); }
  [data-testid="stMetricValue"], [data-testid="stMetricValue"] * { font-family: "Londrina Solid", sans-serif !important; font-size: 1.85rem; line-height: 1.15; white-space: normal !important; }
  [data-testid="stMetricDelta"], [data-testid="stMetricDelta"] * { color: var(--quiet) !important; background: transparent !important; }
  [data-testid="stMetricDelta"] { padding: 0 !important; height: auto !important; }
  [data-testid="stMetricDelta"] * { white-space: normal !important; overflow: visible !important; text-overflow: clip !important; height: auto !important; }

  /* What the money is in: four patterns instead of four colours */
  .mix { margin: 0.2rem 0 0.4rem; }
  .mix__bar { display: flex; gap: 2px; height: 22px; }
  .mix__bar span, .mix__key i { border: 2px solid currentColor; box-sizing: border-box; border-radius: 4px; min-width: 5px; }
  .mix ul { list-style: none; display: flex; flex-wrap: wrap; gap: 0.3rem 1.5rem; margin: 0.55rem 0 0; padding: 0; }
  .mix li { display: flex; align-items: center; gap: 0.5rem; margin: 0; font-size: 0.95rem; }
  .mix__key i { display: block; width: 20px; height: 14px; flex: none; }
  .p-cash { background: transparent; } .p-market { background: currentColor; }
  .p-sector { background: repeating-linear-gradient(45deg, currentColor 0 2px, transparent 2px 7px); }
  .p-stock { background: radial-gradient(currentColor 1.4px, transparent 1.7px) 0 0 / 7px 7px; }

  /* Badges: a shape, words and a colour */
  .badge { display: inline-flex; align-items: center; gap: 0.55rem; border: 2px solid var(--tone); border-radius: var(--sketch); padding: 0.3rem 1.1rem; font-weight: 600; }
  .badge i { width: 14px; height: 14px; background: var(--tone); flex: none; }
  .badge--safe { --tone: var(--safe); } .badge--safe i { border-radius: 50%; }
  .badge--moderate { --tone: currentColor; }
  .badge--high { --tone: var(--high); } .badge--high i { clip-path: polygon(50% 0, 100% 100%, 0 100%); }
  .badge--trap { --tone: var(--trap); } .badge--trap i { clip-path: polygon(30% 0, 70% 0, 100% 30%, 100% 70%, 70% 100%, 30% 100%, 0 70%, 0 30%); }

  /* Little facts in a row, and cards */
  dl.facts { display: grid; grid-template-columns: repeat(auto-fit, minmax(9rem, 1fr)); gap: 0.8rem 1.2rem; margin: 0.4rem 0 0.8rem !important; padding: 0 !important; }
  dl.facts div { border-top: 2px solid var(--line); padding-top: 0.4rem; }
  dl.facts dt { margin: 0 !important; padding: 0 !important; font-size: 0.9rem; font-weight: 400; color: var(--quiet); } dl.facts dd { margin: 0 !important; padding: 0 !important; font-family: "Londrina Solid", sans-serif; font-size: 1.7rem; line-height: 1.15; }
  dl.facts small { display: block; font-family: "Rubik", sans-serif; font-size: 0.85rem; line-height: 1.35; color: var(--quiet); margin-top: 0.15rem; }
  ul.news { list-style: none; margin: 0 0 0.9rem; padding: 0; display: flex; flex-wrap: wrap; gap: 0.35rem 1.4rem; }
  ul.news li { margin: 0; font-size: 1rem; } ul.news b { font-weight: 600; }
  div[class*="st-key-card-"] { border: 2px solid var(--line); border-radius: 18px 60px 18px 75px / 75px 18px 60px 18px; padding: 1.1rem 1.3rem 1.2rem; }
  div[class*="st-key-card-"] h3 { padding-top: 0; }
  [data-testid="stExpander"] details { border: 2px solid var(--line); border-radius: 14px; }
  [data-testid="stTable"] table { font-size: 0.95rem; } [data-testid="stTable"] th, [data-testid="stTable"] th * { color: inherit !important; font-weight: 600; }
  [data-testid="stElementToolbar"] { display: none; }
  @media (max-width: 640px) {
    :root { --head: 4.4rem; } .gamehead p { font-size: 2.05rem; }
    /* Online, Streamlit adds buttons (Share, GitHub and so on) that don't fit beside the name on a phone, so
       they get a slim row of their own and the name sits under them, a little larger. */
    :root:has([data-testid="stToolbarActionButton"]) { --head: 5.8rem; }
    :root:has([data-testid="stToolbarActionButton"]) .gamehead p { align-items: flex-end; padding-bottom: 0.55rem; font-size: 2.5rem; }
    :root:has([data-testid="stToolbarActionButton"]) [data-testid="stHeader"] { height: 2.5rem !important; min-height: 0 !important; }
    .st-key-topbar { grid-template-columns: repeat(2, 1fr); gap: 0.45rem; }
    .st-key-topbar > div:last-child { grid-column: 1 / -1; }
    [data-testid="stMetricValue"], [data-testid="stMetricValue"] * { font-size: 1.5rem; }
  }
</style>
"""


def apply() -> None:
    st.html(CSS)


def header(name: str) -> None:
    """The game's name, fixed to the top of every screen."""
    st.html(f'<div class="gamehead"><p>{escape(name)}</p></div>')


# ---------- Words for numbers ----------


def money(x: float) -> str:
    """$1,234. Small costs keep their cents, so a fee never reads as $0."""
    x = abs(x)
    return f"${x:,.2f}" if 0 < x < 9.995 else f"${x:,.0f}"


def percent(x: float) -> str:
    return f"{abs(x) * 100:.1f}%"


def change(x: float) -> str:
    """"up 3.2%", "down 3.2%" or "no change": words, so nobody has to spot a tiny minus sign."""
    if abs(x) < 0.0005:
        return "no change"
    return f"{'up' if x > 0 else 'down'} {percent(x)}"


def money_change(x: float) -> str:
    if abs(x) < 0.5:
        return "no change"
    return f"{'up' if x > 0 else 'down'} {money(x)}"


def plain(text: str) -> str:
    """Text for Streamlit's Markdown, so that two dollar signs are not read as a formula."""
    return text.replace("$", "\\$")


def mix_words(mix: dict[str, float]) -> str:
    """"30% cash, 60% whole market fund, 10% tech fund"."""
    short = {"cash": "cash", "market": "whole market fund", "sector": "tech fund", "stock": sc.COMPANY}
    return ", ".join(f"{mix[a]:.0%} {short[a]}" for a in ASSETS if mix.get(a))


def small_first(text: str) -> str:
    """"Panic selling" -> "panic selling", for the middle of a line. Treasury keeps its capital."""
    return text if text.startswith("Treasury") else text[0].lower() + text[1:]


def risk_word(score: int) -> str:
    return "low" if score < 25 else "medium" if score < 50 else "high" if score < 70 else "very high"


# ---------- Small pieces of page ----------


def paragraph(*texts: str, kind: str = "say") -> None:
    st.html("".join(f'<p class="{kind}">{escape(text)}</p>' for text in texts))


def badge(rating: str) -> None:
    st.html(f'<span class="badge badge--{rating}"><i aria-hidden="true"></i>{escape(sc.RATINGS[rating])}</span>')


def facts(items: list[tuple[str, str, str]]) -> None:
    """Label, big value and a small line under it."""
    st.html('<dl class="facts">' + "".join(
        f"<div><dt>{escape(label)}</dt><dd>{escape(value)}"
        + (f"<small>{escape(note)}</small>" if note else "") + "</dd></div>"
        for label, value, note in items) + "</dl>")


def price_list(moves: dict[str, float]) -> None:
    st.html('<ul class="news">' + "".join(
        f"<li>{escape(sc.NAMES[a])} <b>{change(moves[a])}</b></li>" for a in ("market", "sector", "stock")) + "</ul>")


def mix_bar(p: Portfolio) -> None:
    """What the money is in, as one bar. The list under it says the same in words."""
    shares, percents = p.shares, p.percents
    held = [a for a in ASSETS if p.values[a] >= 0.5]
    bar = "".join(f'<span class="p-{a}" style="flex: {shares[a]:.4f} 1 0"></span>' for a in held)
    keys = "".join(f'<li class="mix__key"><i class="p-{a}"></i><span>{escape(sc.NAMES[a])}: '
                   f"<b>{percents[a]}%</b>, {money(p.values[a])}</span></li>" for a in held)
    st.html(f'<div class="mix"><div class="mix__bar" aria-hidden="true">{bar}</div><ul>{keys}</ul></div>')


def to_top(turn: str) -> None:
    """Start each new screen at its top (Streamlit keeps the old scroll position otherwise)."""
    st.html(f"""<script>
      /* {turn} */
      (function () {{
        var main = document.querySelector('[data-testid="stMain"]');
        if (main) main.scrollTo(0, 0);
      }})();
    </script>""", unsafe_allow_javascript=True)


# ---------- The chart ----------


@dataclass(frozen=True)
class Point:
    """One point on both lines, named after its place on the chart's axis (see places)."""

    name: str
    yours: float
    fund: float


def places(number: int) -> tuple[str, str]:
    """The two spots a round has on the chart: when the news hits, and when the round ends."""
    title = f"{number}. {sc.ROUNDS[number - 1].title}"
    return f"{title}: the news", f"{title}: the end"


def history(game: Game, news: tuple[Portfolio, dict[str, float]] | None = None) -> list[Point]:
    """Every point so far. `news` is the round being played now: the portfolio after its news, and the moves.

    The news has its own point, because a crash that is followed by a recovery in the same round would
    otherwise look like nothing happened.
    """
    points = [Point("Start", game.setup.money, game.setup.money)]
    for i, t in enumerate(game.turns, 1):
        the_news, the_end = places(i)
        if t.news:
            points.append(Point(the_news, t.opened.total, t.benchmark_opened))
        points.append(Point(the_end, t.end.total, t.benchmark))
    if news and news[1]:
        points.append(Point(places(len(game.turns) + 1)[0], news[0].total, game.benchmark * (1 + news[1]["market"])))
    return points


def chart_words(game: Game, points: list[Point]) -> str:
    """The chart in a few sentences, for screen readers."""
    first, last = points[0], points[-1]
    if len(points) == 1:
        return (f"Line chart, still empty. You and the whole market fund both start at {money(first.yours)}. "
                "New points appear in every round.")
    gap = last.yours - last.fund
    where = "level with" if abs(gap) < 0.5 else f"{money(gap)} {'ahead of' if gap > 0 else 'behind'}"
    low, high = min(points, key=lambda p: p.yours), max(points, key=lambda p: p.yours)
    return (f"Line chart of value over {len(game.turns)} finished rounds of {game.setup.rounds}. Your portfolio is worth "
            f"{money(last.yours)}, {where} the whole market fund on its own, which is worth {money(last.fund)}. "
            f"Both started at {money(first.yours)}. Your lowest point was {money(low.yours)} ({low.name}) and your highest was "
            f"{money(high.yours)} ({high.name}).")


def chart(game: Game, key: str, height: int = 340, news=None) -> None:
    mode = "light" if st.context.theme.type == "light" else "dark"
    ink, paper = (BLACK, CREAM) if mode == "light" else (CREAM, BLACK)
    points = history(game, news)
    yours, fund = [p.yours for p in points], [p.fund for p in points]
    names = [p.name for p in points]
    last = [None] * (len(points) - 1)

    figure = go.Figure()
    for name, values, color, width, dash in (
            ("Whole market fund, never touched", fund, MUTED[mode], 2, "6px,4px"), ("Your portfolio", yours, ink, 3, "solid")):
        figure.add_scatter(
            x=names, y=values, name=name, mode="lines",
            line={"color": color, "width": width, "dash": dash, "shape": "linear"},
            hovertemplate="%{y:$,.0f}<extra>" + name + "</extra>")
        figure.add_scatter(  # a dot at the end of the line, with a ring so it stays clear where lines meet
            x=names, y=last + [values[-1]], mode="markers", showlegend=False, hoverinfo="skip",
            marker={"color": color, "size": 11, "line": {"color": paper, "width": 2}})

    low, high = min(yours + fund), max(yours + fund)
    room = max((high - low) * 0.12, high * 0.04)
    figure.update_layout(
        height=height, margin={"l": 8, "r": 14, "t": 8, "b": 8}, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font={"family": "Rubik, sans-serif", "size": 14, "color": ink}, hovermode="x unified", dragmode=False,
        legend={"orientation": "h", "x": 0, "y": 1.02, "yanchor": "bottom", "traceorder": "reversed", "font": {"size": 14}},
        hoverlabel={"bgcolor": paper, "bordercolor": ink, "font": {"family": "Rubik, sans-serif", "size": 14, "color": ink}})
    count = game.setup.rounds
    ends = ["Start"] + [places(i)[1] for i in range(1, count + 1)]
    figure.update_xaxes(type="category", categoryorder="array",  # every spot is there from the start, so the line grows into it
                        categoryarray=["Start"] + [spot for i in range(1, count + 1) for spot in places(i)],
                        range=[-0.6, 2 * count + 0.8], tickvals=ends, ticktext=["Start"] + [str(i) for i in range(1, count + 1)],
                        title={"text": "Round", "font": {"size": 14}}, showgrid=False, zeroline=False, fixedrange=True, automargin=True,
                        color=MUTED[mode] if mode == "dark" else "#4a463c", linecolor=GRID[mode], showline=True)
    figure.update_yaxes(range=[max(0, low - room), high + room], tickformat="$~s" if high >= 10_000 else "$,.0f", nticks=6,
                        gridcolor=GRID[mode], gridwidth=1, zeroline=False, fixedrange=True, automargin=True,
                        color=MUTED[mode] if mode == "dark" else "#4a463c")
    figure.update_xaxes(unifiedhovertitle={"text": "%{x}"},  # the hover box is headed with the spot's name
                        showspikes=True, spikemode="across", spikethickness=-2, spikedash="solid", spikecolor=MUTED[mode])
    st.plotly_chart(figure, theme=None, key=key, alt=chart_words(game, points), config={"displayModeBar": False})


def chart_table(game: Game, news=None) -> None:
    """The chart's numbers as a table."""
    st.table([{"Point": p.name, "Your portfolio": plain(money(p.yours)), "Whole market fund": plain(money(p.fund))}
              for p in history(game, news)], hide_index=True)
