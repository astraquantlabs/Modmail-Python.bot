"""Public programming utilities that never execute submitted code."""
from __future__ import annotations

import io

import discord
from discord.ext import commands

from bot.services.code_analysis import MAX_SOURCE_LENGTH, analyze_source, format_json
from bot.utils.helpers import E

LANGUAGE_DOCS = {
    "python": "https://docs.python.org/3/",
    "javascript": "https://developer.mozilla.org/docs/Web/JavaScript",
    "js": "https://developer.mozilla.org/docs/Web/JavaScript",
    "typescript": "https://www.typescriptlang.org/docs/",
    "ts": "https://www.typescriptlang.org/docs/",
    "html": "https://developer.mozilla.org/docs/Web/HTML",
    "css": "https://developer.mozilla.org/docs/Web/CSS",
    "sql": "https://www.postgresql.org/docs/",
    "java": "https://dev.java/learn/",
    "c": "https://en.cppreference.com/w/c",
    "cpp": "https://en.cppreference.com/w/cpp",
    "c++": "https://en.cppreference.com/w/cpp",
    "rust": "https://doc.rust-lang.org/book/",
    "go": "https://go.dev/doc/",
}


def _strip_code_fence(source: str) -> str:
    source = source.strip()
    if not source.startswith("```"):
        return source
    lines = source.splitlines()
    if len(lines) >= 2 and lines[-1].strip() == "```":
        return "\n".join(lines[1:-1])
    return source


class ProgrammingTools(commands.Cog, name="Programming"):
    """Language-aware checks and official documentation shortcuts."""

    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_command(description="Check Python or JSON syntax without executing code")
    async def codecheck(self, ctx, language: str, *, source: str):
        source = _strip_code_fence(source)
        if len(source) > MAX_SOURCE_LENGTH:
            return await ctx.reply(f"Source is too long. Limit: {MAX_SOURCE_LENGTH:,} characters.")
        result = analyze_source(language, source)
        if result.status == "valid":
            description = f"**{result.message}**\nChecked with: `{result.engine}` parser."
            color = discord.Color.green()
        elif result.status == "invalid":
            description = f"**Syntax error:** {result.message}\nLine: {result.line or '?'} • Column: {result.column or '?'}"
            color = discord.Color.red()
        else:
            description = result.message + "\n\nCurrently supported checks: Python and JSON."
            color = discord.Color.orange()
        embed = discord.Embed(title=f"Code check • {result.language}", description=description, color=color)
        embed.set_footer(text="Static validation only • Submitted code is never executed")
        await ctx.reply(embed=embed)

    @commands.hybrid_command(description="Format valid JSON with two-space indentation")
    async def jsonfmt(self, ctx, *, source: str):
        source = _strip_code_fence(source)
        try:
            formatted = format_json(source)
        except ValueError as exc:
            return await ctx.reply(f"Invalid JSON: {exc}")
        if len(formatted) <= 1800:
            return await ctx.reply(f"```json\n{formatted}\n```")
        file = discord.File(io.BytesIO(formatted.encode("utf-8")), filename="formatted.json")
        await ctx.reply("Formatted JSON:", file=file)

    @commands.hybrid_command(description="Open official documentation for a programming language")
    async def langdocs(self, ctx, language: str):
        key = language.strip().lower()
        url = LANGUAGE_DOCS.get(key)
        if not url:
            choices = "Python, JavaScript, TypeScript, HTML, CSS, SQL, Java, C, C++, Rust, Go"
            return await ctx.reply(f"No documentation shortcut for that language yet. Supported: {choices}.")
        await ctx.reply(embed=E(f"{language.title()} documentation", f"[Open the official documentation]({url})", url=url))


async def setup(bot):
    await bot.add_cog(ProgrammingTools(bot))
