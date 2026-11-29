"""Developer toolkit commands that do not execute submitted source."""
from __future__ import annotations

import io

import discord
from discord.ext import commands

from bot.services.programming.explanations import explain_python_error
from bot.services.programming.formatting import format_python
from bot.services.programming.snippets import get_snippet, list_snippets
from bot.services.programming.toolkit import validate_python
from bot.utils.helpers import E


class ProgrammingTools(commands.Cog, name="ProgrammingTools"):
    """Expose deterministic programming helpers through Discord commands."""

    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_command(description="Check Python source syntax without running it")
    async def codecheck(self, ctx, *, code: str):
        result = validate_python(code)
        if result.valid:
            description = "The source is syntactically valid Python. It was parsed, not executed."
        else:
            location = f"Line {result.line}" if result.line is not None else "Unknown line"
            if result.offset is not None:
                location += f", column {result.offset}"
            description = f"**{result.message}**\n{location}. The source was not executed."
        await ctx.reply(
            embed=E("Python syntax", description),
            allowed_mentions=discord.AllowedMentions.none(),
        )

    @commands.hybrid_command(description="Format Python source with optional Black")
    async def formatcode(self, ctx, *, code: str):
        result = format_python(code)
        if not result.formatted:
            await ctx.reply(
                embed=E("Formatter unavailable", result.message or "Black could not format this source."),
                allowed_mentions=discord.AllowedMentions.none(),
            )
            return

        if len(result.source) <= 1800 and "```" not in result.source:
            embed = E("Formatted Python", f"```python\n{result.source}\n```")
            await ctx.reply(embed=embed, allowed_mentions=discord.AllowedMentions.none())
            return

        file = discord.File(io.BytesIO(result.source.encode("utf-8")), filename="formatted.py")
        await ctx.reply(
            embed=E("Formatted Python", "The formatted source is attached as `formatted.py`."),
            file=file,
            allowed_mentions=discord.AllowedMentions.none(),
        )

    @commands.hybrid_command(description="Explain a common Python error")
    async def explainerror(self, ctx, *, error: str):
        result = explain_python_error(error)
        await ctx.reply(
            embed=E(result.title, result.explanation),
            allowed_mentions=discord.AllowedMentions.none(),
        )

    @commands.hybrid_command(description="Show a reusable programming snippet")
    async def snippet(self, ctx, name: str):
        result = get_snippet(name)
        if result is None:
            available = ", ".join(item.name for item in list_snippets())
            await ctx.reply(
                f"No snippet named `{name[:80]}`. Available snippets: {available}",
                allowed_mentions=discord.AllowedMentions.none(),
            )
            return
        description = f"{result.description}\n\n```{result.language}\n{result.code}\n```"
        await ctx.reply(
            embed=E(f"Snippet: {result.name}", description),
            allowed_mentions=discord.AllowedMentions.none(),
        )

    @commands.hybrid_command(description="List reusable programming snippets")
    async def snippets(self, ctx):
        lines = [
            f"`{item.name}` ({item.language}) — {item.description}"
            for item in list_snippets()
        ]
        await ctx.reply(
            embed=E("Programming snippets", "\n".join(lines) or "No snippets are available."),
            allowed_mentions=discord.AllowedMentions.none(),
        )


async def setup(bot):
    await bot.add_cog(ProgrammingTools(bot))
