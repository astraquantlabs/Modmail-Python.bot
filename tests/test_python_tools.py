import asyncio
from types import SimpleNamespace

from bot.cogs.programming_tools import ProgrammingTools
from bot.cogs.python_tools import PythonTools
from bot.services.programming.formatting import FormatResult


class FakeContext:
    def __init__(self):
        self.replies = []

    async def reply(self, *args, **kwargs):
        self.replies.append((args, kwargs))
        return SimpleNamespace(id=123, **kwargs)


def test_existing_python_tool_commands_and_aliases_remain_available():
    commands = {command.name: command for command in PythonTools(None).get_commands()}

    assert {"pypi", "pep", "docs", "stackoverflow", "charinfo", "snowflake", "zen"} <= set(commands)
    assert "doc" in commands["docs"].aliases
    assert {"so", "stack"} <= set(commands["stackoverflow"].aliases)


def test_programming_toolkit_commands_are_registered():
    commands = {command.name for command in ProgrammingTools(None).get_commands()}

    assert {"codecheck", "formatcode", "explainerror", "snippet", "snippets"} <= commands


def test_codecheck_reports_valid_python_source():
    cog = ProgrammingTools(None)
    ctx = FakeContext()

    asyncio.run(cog.codecheck.callback(cog, ctx, code="print('ready')"))

    embed = ctx.replies[0][1]["embed"]
    assert embed.title == "Python syntax"
    assert "valid" in embed.description.lower()


def test_codecheck_reports_syntax_error_line():
    cog = ProgrammingTools(None)
    ctx = FakeContext()

    asyncio.run(cog.codecheck.callback(cog, ctx, code="def broken(:\n    pass"))

    embed = ctx.replies[0][1]["embed"]
    assert "SyntaxError" in embed.description
    assert "line 1" in embed.description.lower()


def test_formatcode_reports_optional_formatter_unavailable():
    cog = ProgrammingTools(None)
    ctx = FakeContext()

    asyncio.run(cog.formatcode.callback(cog, ctx, code="value=1"))

    embed = ctx.replies[0][1]["embed"]
    assert "unavailable" in embed.title.lower()
    assert "Black" in embed.description


def test_formatcode_returns_formatted_source(monkeypatch):
    import bot.cogs.programming_tools as module

    monkeypatch.setattr(module, "format_python", lambda source: FormatResult(True, "value = 1\n"))
    cog = ProgrammingTools(None)
    ctx = FakeContext()

    asyncio.run(cog.formatcode.callback(cog, ctx, code="value=1"))

    embed = ctx.replies[0][1]["embed"]
    assert embed.title == "Formatted Python"
    assert "value = 1" in embed.description


def test_explainerror_returns_a_known_explanation():
    cog = ProgrammingTools(None)
    ctx = FakeContext()

    asyncio.run(cog.explainerror.callback(cog, ctx, error="NameError: name 'item' is not defined"))

    embed = ctx.replies[0][1]["embed"]
    assert embed.title == "NameError"
    assert "defined" in embed.description.lower()


def test_snippet_returns_code_for_a_known_name():
    cog = ProgrammingTools(None)
    ctx = FakeContext()

    asyncio.run(cog.snippet.callback(cog, ctx, name="hello-python"))

    embed = ctx.replies[0][1]["embed"]
    assert "Hello, world!" in embed.description


def test_snippet_reports_unknown_names_without_exception():
    cog = ProgrammingTools(None)
    ctx = FakeContext()

    asyncio.run(cog.snippet.callback(cog, ctx, name="not-a-real-snippet"))

    assert "No snippet" in ctx.replies[0][0][0]
