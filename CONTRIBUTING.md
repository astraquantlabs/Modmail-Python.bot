# Contributing

1. Fork the repo and create a branch.
2. `pip install -r requirements-dev.txt`
3. Make your change. Each feature is one file in `bot/cogs/` with a `setup(bot)` function; it is loaded automatically.
   Keep Discord event handlers thin; put deterministic logic in `bot/services/` and cover it with tests in `tests/`. Add a regression test for every bug fix.
4. Run `python -m compileall -q bot main.py`, `python -m pyflakes bot main.py`, and `python -m pytest -q`. The GitHub Actions workflow compiles, lints and tests on Python 3.10, 3.11, 3.12 and 3.13.
5. Open a pull request describing what changed and why.

Never commit `.env`, tokens, user data, transcripts or the `data/` folder (they are in `.gitignore`). Keep optional features disabled by default unless enabling them is safe and unsurprising. Do not add mandatory database or hosting services without an approved migration plan.
