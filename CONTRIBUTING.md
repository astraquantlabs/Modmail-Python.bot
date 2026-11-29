# Contributing

1. Fork the repo and create a branch.
2. `pip install -r requirements-dev.txt`
3. Make your change. Each feature is one file in `bot/cogs/` with a `setup(bot)` function; it is loaded automatically.
   Keep Discord event handlers thin; put deterministic logic in `bot/services/` and cover them with tests in `tests/`. Add a regression test for every bug fix.
4. Run `python -m compileall -q bot main.py`, `python -m pyflakes bot main.py`, and `python -m pytest -q`. The GitHub Actions workflow currently checks Python 3.10, 3.11, 3.12, 3.13 and 3.14.
5. Open a pull request describing what changed and why.

Never commit `.env`, tokens, user data, transcripts or the `data/` folder (they are in `.gitignore`). Keep optional features disabled by default unless enabling them is safe and unsurprising. Do not add mandatory database or hosting services without an approved migration plan.

## Third-party code, assets and dependencies

- Prefer adding a maintained package through the dependency files over copying source code into the repository.
- Before adding a dependency, check that its license is compatible with this project's MIT License and record its name, purpose, license identifier and upstream project in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
- If you copy or adapt code, documentation, templates, icons, fonts or other assets, verify that the license permits the intended use and preserve the required copyright, attribution and license notices.
- Do not copy code from another project merely because it is publicly visible. Keep the source URL and applicable license information with the contribution.
- Do not claim third-party work as original Programming Bot work. Clearly identify substantial adaptations.
- If a dependency is removed or replaced, update the notices file accordingly. For bundled releases, include the complete notices required by every dependency actually included; the direct-dependency list alone is not sufficient.
