# Third-party notices

Programming Bot is licensed under the MIT License. The copyright and permission notice in [LICENSE](LICENSE) apply to the Programming Bot project itself.

The project installs the following direct third-party Python dependencies from their upstream package distributions. These projects are maintained by their respective authors; they are not relicensed by Programming Bot.

| Package | Purpose | License | Upstream |
|---|---|---|---|
| [discord.py](https://pypi.org/project/discord.py/) | Discord API library (runtime) | MIT | [Rapptz/discord.py](https://github.com/Rapptz/discord.py) |
| [aiohttp](https://pypi.org/project/aiohttp/) | Async HTTP client/server library (runtime) | Apache-2.0 AND MIT | [aio-libs/aiohttp](https://github.com/aio-libs/aiohttp) |
| [psutil](https://pypi.org/project/psutil/) | Optional system/process statistics (runtime, optional) | BSD-3-Clause | [giampaolo/psutil](https://github.com/giampaolo/psutil) |
| [pytest](https://pypi.org/project/pytest/) | Test framework (development only) | MIT | [pytest-dev/pytest](https://github.com/pytest-dev/pytest) |
| [pyflakes](https://pypi.org/project/pyflakes/) | Python static analysis (development only) | MIT | [PyCQA/pyflakes](https://github.com/PyCQA/pyflakes) |

License information was checked against the projects' published documentation or package metadata. See the upstream projects for the complete license texts, copyright notices, and any additional conditions.

## Dependency scope

This list records the direct dependencies declared in `requirements.txt` and `requirements-dev.txt`; it is not a complete inventory of every transitive dependency selected by pip. Resolved versions and transitive dependencies can vary because the requirements are version-ranged rather than fully locked.

Before redistributing a bundled/frozen build or a copy that includes installed dependency files, generate a license inventory for the exact resolved environment and include every required upstream license and notice. Do not remove or replace third-party copyright or license notices.

Programming Bot does not intentionally vendor third-party package source code in its repository. This statement concerns the repository's declared dependency arrangement and should be rechecked whenever vendored code, assets, templates, or new dependencies are added.
