"""Public programming utilities that never execute submitted code."""
from __future__ import annotations

import io
import logging
import re

import discord
from discord.ext import commands

from bot.services.code_analysis import MAX_SOURCE_LENGTH, analyze_source, format_json, python_outline
from bot.services.programming import (
    MAX_SNIPPET_LENGTH,
    delete_snippet,
    get_snippet,
    list_snippets,
    save_snippet,
)
from bot.utils.helpers import E

log = logging.getLogger(__name__)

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


    # ---- guild-scoped code snippets ------------------------------------------------------
    @commands.hybrid_group(
        name="snippet",
        invoke_without_command=True,
        fallback="get",
        description="Save, retrieve, list, and delete reusable server code snippets",
    )
    async def snippet(self, ctx, name: str):
        if ctx.guild is None:
            return await ctx.reply("Snippets are available inside servers only.")
        try:
            record = get_snippet(self.bot.settings(ctx.guild.id), name)
        except ValueError as exc:
            return await ctx.reply(str(exc))
        if record is None:
            return await ctx.reply(f"No snippet named `{name}` was found.")
        source = record["content"]
        language = re.sub(r"[^a-zA-Z0-9#+._-]", "", record.get("language", "text"))[:20] or "text"
        if len(source) <= 1700 and "```" not in source:
            return await ctx.reply(f"```{language}\n{source}\n```")
        file = discord.File(
            io.BytesIO(source.encode("utf-8")),
            filename=f"{record['name']}.txt",
        )
        await ctx.reply(f"Snippet `{record['name']}` ({language}):", file=file)

    @snippet.command(name="save", description="Save a code snippet for this server")
    async def snippet_save(self, ctx, name: str, language: str, *, source: str):
        if ctx.guild is None:
            return await ctx.reply("Snippets are available inside servers only.")
        if len(source) > MAX_SNIPPET_LENGTH:
            return await ctx.reply(f"Snippets are limited to {MAX_SNIPPET_LENGTH:,} characters.")
        settings = self.bot.settings(ctx.guild.id)
        previous = dict(settings.get("snippets", {}))
        try:
            save_snippet(settings, name, source, ctx.author.id, language)
            self.bot.store.save()
        except PermissionError as exc:
            settings["snippets"] = previous
            return await ctx.reply(str(exc))
        except ValueError as exc:
            settings["snippets"] = previous
            return await ctx.reply(str(exc))
        except Exception:
            settings["snippets"] = previous
            log.exception("failed to persist a code snippet for guild %s", ctx.guild.id)
            return await ctx.reply("Could not save the snippet because storage failed. No change was kept.")
        await ctx.reply(f"Saved snippet `{name.strip().lower()}`.")

    @snippet.command(name="list", description="List saved snippets in this server")
    async def snippet_list(self, ctx):
        if ctx.guild is None:
            return await ctx.reply("Snippets are available inside servers only.")
        records = list_snippets(self.bot.settings(ctx.guild.id))
        if not records:
            return await ctx.reply("This server has no saved snippets yet.")
        lines = [f"`{item['name']}` • {item['language']} • owner <@{item['owner_id']}>" for item in records]
        await ctx.reply(embed=discord.Embed(title="Server code snippets", description="\n".join(lines)))

    @snippet.command(name="delete", description="Delete your snippet or moderate a server snippet")
    async def snippet_delete(self, ctx, name: str):
        if ctx.guild is None:
            return await ctx.reply("Snippets are available inside servers only.")
        settings = self.bot.settings(ctx.guild.id)
        previous = dict(settings.get("snippets", {}))
        can_manage = bool(
            getattr(ctx.author.guild_permissions, "manage_messages", False)
            or getattr(ctx.author.guild_permissions, "administrator", False)
            or ctx.author.id == ctx.guild.owner_id
        )
        try:
            deleted = delete_snippet(settings, name, ctx.author.id, can_manage=can_manage)
            if deleted:
                self.bot.store.save()
        except PermissionError as exc:
            return await ctx.reply(str(exc))
        except ValueError as exc:
            return await ctx.reply(str(exc))
        except Exception:
            settings["snippets"] = previous
            log.exception("failed to delete a code snippet for guild %s", ctx.guild.id)
            return await ctx.reply("Could not delete the snippet because storage failed. No change was kept.")
        if not deleted:
            return await ctx.reply(f"No snippet named `{name}` was found.")
        await ctx.reply(f"Deleted snippet `{name.strip().lower()}`.")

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


    @commands.hybrid_command(description="Show top-level imports, classes, and functions in Python source")
    async def pyoutline(self, ctx, *, source: str):
        source = _strip_code_fence(source)
        try:
            outline = python_outline(source)
        except SyntaxError as exc:
            return await ctx.reply(
                f"Python syntax error on line {exc.lineno or '?'}: {exc.msg}"
            )
        except ValueError as exc:
            return await ctx.reply(str(exc))

        embed = discord.Embed(title="Python source outline", color=discord.Color.blurple())
        for label, key in (("Imports", "imports"), ("Classes", "classes"), ("Functions", "functions")):
            values = outline[key]
            field_value = "\\n".join(f"`{value}`" for value in values[:20]) or "None found"
            if len(field_value) > 1000:
                field_value = field_value[:997] + "..."
            embed.add_field(
                name=f"{label} ({len(values)})",
                value=field_value,
                inline=False,
            )
        embed.set_footer(text="Top-level static analysis only • Source is never executed")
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
