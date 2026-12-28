# Investing Game

A practice game about investing for complete beginners. Ten rounds, one decision in each: tips from
friends, tariffs, a tech crash, an election. After every choice you see what it did to your pretend
money, and why. Nothing you do in it is saved or sent anywhere.

**It is for learning only and is not financial advice. The companies, events and numbers are invented.**

## Start it on your computer

You need [uv](https://docs.astral.sh/uv/). It gets Python and Streamlit by itself the first time.

```bash
cd investing-game
```

```bash
uv run streamlit run app.py --server.port 8592 --server.headless true
```

Then open http://localhost:8592. Press Control and C in the terminal to stop it.

## Check the math

```bash
uv run pytest
```

The tests play thousands of random games and check that nothing ever goes below zero, that shares add
up to 100%, that trades cost exactly the fee and the tax, that the same replay number always gives the
same market, and that the words of each round are true of its numbers.

## The files

| File | What it is |
|---|---|
| `app.py` | The screens and buttons. All game state is in `st.session_state`, set up once in `start_state`. |
| `engine.py` | The money math. No Streamlit in it. |
| `scenarios.py` | The ten rounds, the glossary, the starting mixes and every number behind them. |
| `look.py` | The styles, the small page pieces and the chart. |
| `.streamlit/config.toml` | The site's colours and fonts, light and dark. |
| `static/fonts/` | Rubik, Londrina Solid and Neat Handwriting, so nothing loads from the web. |
| `tests/` | Tests for the math, the rounds and the screens. |
| `pyproject.toml`, `requirements.txt` | What the app needs. Keep the two in step. |

## The math of a round

1. **News.** Each investment moves by `news + wobble`.
2. **Your choice** becomes trades. Buying costs 0.1% and selling costs 0.1% (3% in the cash crunch round).
   Selling at a profit costs 15% of the profit, after fees. Losses don't lower the tax, to keep it simple.
3. **What happens next.** Each investment moves by `after + wobble`.
4. **Time passes.** Each investment grows by `(yearly growth - yearly fund fee) x years in the round`.
   Cash earns that round's interest.

Yearly growth is 7% for the whole market fund, 8% for the tech fund and 6% for Quillfern. A round is
1 year in the 10 year game and 0.3 years in the 3 year game.

The wobble is at most 1.5 points for the whole market fund, 3 for the tech fund and 5 for Quillfern. It
depends only on the replay number, the round and the investment, never on the choice. Replay number 0
turns it off, so every result can be worked out by hand.

The risk score adds up each share times its weight: cash 0, whole market fund 45, tech fund 75, Quillfern 100.

Badges rate the decision, not the result. More than 25% in Quillfern or 50% in the tech fund makes any
choice High Risk, and 80% or more in cash makes a moderate one Safe.

## Changing a round

Every round is one block in `scenarios.py`: the story, the choices, and the numbers for the news, what
happens next, and the best and worst case. Run the tests after a change. They catch a round where the
best case isn't the best, or a story that says prices rose when they fell.

## Later: a version for divyaduraisamy.org

The public pages there can't run Python. The rounds are plain data, and the replay number uses a small
formula that JavaScript can copy exactly, so a web version can show the very same markets.
