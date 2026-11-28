# Contributing

1. Fork the repo and create a branch.
2. `pip install -r requirements-dev.txt`
3. Make your change. Each feature is one file in `bot/cogs/` with a `setup(bot)` function; it is loaded automatically.
   Pure text checks belong in `bot/services/filters.py` with a test in `tests/`.
4. Run `python -m compileall -q bot main.py`, `python -m pyflakes bot main.py`, and `python -m pytest -q`. The GitHub Actions workflow runs the lint and test suite on Python 3.10 and 3.12.
5. Open a pull request describing what changed and why.

Never commit `.env`, tokens or the `data/` folder (they are in `.gitignore`).
