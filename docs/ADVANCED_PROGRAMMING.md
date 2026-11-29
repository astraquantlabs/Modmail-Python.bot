# Advanced programming toolkit

All tools in this guide work without a paid AI API. Static analysis, formatting, quizzes and data tools run locally in the bot process but never execute submitted source code. GitHub lookups use GitHub's public REST API. Set the optional GITHUB_TOKEN environment variable to raise authenticated API rate limits; a token is not required for public repositories.

## Commands

| Command | Purpose |
|---|---|
| /projectanalyze | Inspect one ZIP, Python, README, requirements or TOML attachment |
| /codereview | Run conservative AST checks against Python source |
| /gendocs | Draft Markdown API documentation from Python declarations |
| /dependencycheck | Inspect requirements.txt or pyproject.toml text |
| /regextest | Compile a regex and test bounded sample text |
| /jsonformat | Validate and format JSON |
| /yamlformat | Validate and format YAML with safe loading |
| /quiz | Show the Python basics quiz |
| /quizanswer | Check an answer by question number and letter |
| /ghrepo | Look up a public GitHub repository |
| /ghissue | Look up a public GitHub issue |
| /ghpr | Look up a public GitHub pull request |

Prefix commands are also available using the configured bot prefix (default !). Use !help to inspect the live command list.

## Upload and parsing limits

Project inspection accepts one upload up to 1 MB. ZIP archives are inspected in memory and are never extracted to disk. Archives are limited to 40 entries, 128 KB per file and 2 MB total uncompressed data. Absolute paths, traversal paths, Windows-style path separators and symbolic links are rejected. Only UTF-8 Python, Markdown, text and TOML files are read; other file types are ignored.

JSON and YAML input is limited to 64 KB. YAML uses PyYAML's safe loader, disables anchors/aliases, and is optional. Install PyYAML in the bot's environment to enable YAML commands. On Python 3.10, TOML manifest parsing requires the optional tomli package; Python 3.11+ uses the standard library.

## Analysis boundaries

The Python code review is AST-based and checks a deliberately small set of patterns (dynamic code operations, shell execution, unsafe pickle/YAML loading, mutable defaults, bare except clauses, oversized functions, excessive parameters and complex control flow). It is not a full linter, malware scanner, dependency vulnerability database or proof of correctness. Project analysis does not install dependencies, import project modules or run tests.

Documentation generation creates a draft from syntax trees and docstrings. Review generated content before publishing. Dependency inspection extracts declared package names only; it does not resolve versions or download packages.

## Regex safety

The regex tester caps patterns at 200 characters and samples at 256 characters. It rejects numeric backreferences, lookaround assertions, quantified groups with nested quantifiers or alternation, and patterns with more than two variable repetition operators. This conservative subset reduces common catastrophic-backtracking patterns; it is not a general-purpose regex sandbox.

## GitHub integration

Only fixed https://api.github.com endpoints are requested. Repository names must use owner/repository; issue and PR numbers must be positive. The integration is read-only and never creates, edits, merges or closes GitHub resources. Public unauthenticated API limits apply unless an optional token is configured. Keep GITHUB_TOKEN private and grant no write scopes; public read-only access is sufficient.

## Learning tools

The initial quiz catalogue contains Python fundamentals. Answers are checked locally and explanations are deterministic. Quiz content is intentionally small and can be extended by contributors in bot/services/programming/learning.py.
