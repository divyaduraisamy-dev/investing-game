# Investing Game: instructions for Claude Code

A beginner's investing game in Streamlit. Read README.md first.

- Use `uv` only. Never pip, venv, conda or another environment tool.
- Run: `uv run streamlit run app.py --server.port 8592 --server.headless true`.
- Tests: `uv run pytest`. Run them after any change to `engine.py` or `scenarios.py`.
- Keep `pyproject.toml` and `requirements.txt` in step. Don't delete `requirements.txt`.
- Pushing is two steps, each with the user's OK: `dev` first, then `main`, which Streamlit Cloud puts live.
  Commits use the GitHub no reply email (set in this repo).
- `engine.py` stays free of Streamlit, and rounds stay plain data: a JavaScript version for
  divyaduraisamy.org is planned later.
- Words players see: plain language, no emojis, no dashes or hyphens (tests check). Say "down 3%", not "-3%".
- No real companies, tickers or advice. The disclaimer stays at the top of every screen and at the end.
- Badges rate the decision, never the result. Keep luck and skill apart in every explanation.
- The game's name sits in a bar fixed to the top of every screen (`look.header`) and is the largest text on the
  page. Keep other headings smaller, and leave room beside it for Streamlit's own buttons.
- The look follows divyaduraisamy.org: cream and black, Londrina Solid headings, Rubik text, fonts from
  `static/fonts` only.
