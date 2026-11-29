"""Python helpers: pypi, pep, docs, stackoverflow, zen, charinfo, snowflake."""
from __future__ import annotations

import asyncio
import codecs
import contextlib
import difflib
import html
import io
import logging
import re
import unicodedata
import zlib
from typing import Optional
from urllib.parse import quote

import aiohttp

from bot.services.programming import npm_registry_url, parse_npm_metadata

import discord
from discord.ext import commands

from bot.utils.helpers import E

log = logging.getLogger(__name__)
DOCS_BASE = "https://docs.python.org/3/"


def zen_lines() -> list[str]:
    with contextlib.redirect_stdout(io.StringIO()):
        import this as _this
    return codecs.decode(_this.s, "rot13").split("\n")


class PythonTools(commands.Cog, name="Python"):
    def __init__(self, bot):
        self.bot = bot
        self.peps: dict = {}
        self.docs_index: dict[str, str] = {}

    # ---- PyPI ----------------------------------------------------------------------------
    @commands.hybrid_command(description="Look up a PyPI package")
    async def pypi(self, ctx, package: str):
        await ctx.defer()
        async with self.bot.session.get(f"https://pypi.org/pypi/{package}/json") as r:
            if r.status != 200:
                return await ctx.reply("Package not found.")
            info = (await r.json())["info"]
        e = E(f"{info['name']} {info['version']}", info.get("summary") or "No description.", url=info.get("package_url"))
        link = info.get("home_page") or (next(iter(info["project_urls"].values()), None) if info.get("project_urls") else None)
        if link:
            e.add_field(name="Homepage", value=link[:200])
        if info.get("license"):
            e.add_field(name="License", value=str(info["license"])[:100])
        if info.get("requires_python"):
            e.add_field(name="Python", value=info["requires_python"])
        e.add_field(name="Install", value=f"`pip install {info['name']}`", inline=False)
        await ctx.reply(embed=e)


    # ---- npm -----------------------------------------------------------------------------
    @commands.hybrid_command(name="npm", aliases=["npmjs"], description="Look up an npm package")
    async def npm_package(self, ctx, *, package: str):
        try:
            registry_url = npm_registry_url(package)
        except ValueError as exc:
            return await ctx.reply(str(exc))
        await ctx.defer()
        try:
            async with self.bot.session.get(
                registry_url, timeout=aiohttp.ClientTimeout(total=10)
            ) as response:
                if response.status == 404:
                    return await ctx.reply("npm package not found.")
                if response.status == 429:
                    return await ctx.reply("npm registry rate limit reached. Try again shortly.")
                if response.status != 200:
                    return await ctx.reply(f"npm registry returned HTTP {response.status}.")
                data = await response.json(content_type=None)
        except (aiohttp.ClientError, asyncio.TimeoutError):
            return await ctx.reply("npm registry is unavailable right now.")
        except (ValueError, TypeError):
            return await ctx.reply("npm registry returned an unreadable response.")

        info = parse_npm_metadata(data)
        package_url = f"https://www.npmjs.com/package/{quote(info['name'], safe='@/')}"
        embed = E(
            f"{info['name']} • {info['version']}",
            info["description"],
            url=package_url,
        )
        embed.add_field(name="Install", value=f"`npm install {info['name']}`", inline=False)
        embed.add_field(name="License", value=info["license"])
        if info["homepage"]:
            embed.add_field(name="Homepage", value=info["homepage"][:200], inline=False)
        if info["repository"]:
            embed.add_field(name="Repository", value=info["repository"][:200], inline=False)
        await ctx.reply(embed=embed)

    # ---- PEPs ----------------------------------------------------------------------------
    @commands.hybrid_command(description="Look up a PEP")
    async def pep(self, ctx, number: int):
        await ctx.defer()
        if not self.peps:
            async with self.bot.session.get("https://peps.python.org/api/peps.json") as r:
                if r.status == 200:
                    self.peps.update(await r.json(content_type=None))
        p = self.peps.get(str(number))
        if not p:
            return await ctx.reply(f"PEP {number} not found.")
        e = E(f"PEP {number}: {p.get('title', '?')}", url=f"https://peps.python.org/pep-{number:04}/")
        e.add_field(name="Status", value=p.get("status", "?"))
        e.add_field(name="Type", value=p.get("type", "?"))
        e.add_field(name="Created", value=p.get("created", "?"))
        e.add_field(name="Authors", value=str(p.get("authors", "?"))[:200], inline=False)
        await ctx.reply(embed=e)

    # ---- docs ----------------------------------------------------------------------------
    async def _load_docs(self):
        if self.docs_index:
            return
        async with self.bot.session.get(DOCS_BASE + "objects.inv") as r:
            raw_inv = await r.read()
        pos = 0
        for _ in range(4):
            pos = raw_inv.index(b"\n", pos) + 1
        text = zlib.decompress(raw_inv[pos:]).decode()
        rx = re.compile(r"^(.+?)\s+([^\s:]+):(\S+)\s+(-?\d+)\s+(\S*)\s+(.*)$")
        for line in text.splitlines():
            m = rx.match(line)
            if m and m.group(2) == "py":
                name, loc = m.group(1), m.group(5)
                self.docs_index[name] = DOCS_BASE + loc.replace("$", name)

    @commands.hybrid_command(aliases=["doc"], description="Search the Python documentation")
    async def docs(self, ctx, *, query: Optional[str] = None):
        if not query:
            return await ctx.reply(embed=E("Python documentation", DOCS_BASE))
        await ctx.defer()
        try:
            await self._load_docs()
        except Exception:
            log.exception("docs load")
            return await ctx.reply(f"Could not load docs. Try {DOCS_BASE}search.html?q={query.replace(' ', '+')}")
        q, names = query.lower().strip(), list(self.docs_index)
        hits = [n for n in names if n.lower() == q]
        hits += sorted((n for n in names if n not in hits and (n.lower().endswith("." + q) or n.lower().startswith(q))), key=len)
        if len(hits) < 5:
            hits += [n for n in difflib.get_close_matches(query, names, n=5, cutoff=0.6) if n not in hits]
        hits = hits[:6]
        if not hits:
            return await ctx.reply(f"No docs found for `{query}`.")
        await ctx.reply(embed=E(f"Docs: {query}", "\n".join(f"[`{n}`]({self.docs_index[n]})" for n in hits)))

    # ---- Stack Overflow (from Tortoise's utility cog, no API key needed) -----------------
    @commands.hybrid_command(name="stackoverflow", aliases=["so", "stack"], description="Search Stack Overflow")
    async def stackoverflow(self, ctx, *, query: str):
        await ctx.defer()
        params = {"order": "desc", "sort": "relevance", "q": query, "site": "stackoverflow", "pagesize": 5}
        try:
            async with self.bot.session.get("https://api.stackexchange.com/2.3/search/advanced", params=params) as r:
                data = await r.json()
        except Exception:
            return await ctx.reply("Stack Overflow isn't answering right now.")
        items = data.get("items", [])
        if not items:
            return await ctx.reply("No results.")
        lines = [f"{'✅' if i.get('is_answered') else '▫️'} [{html.unescape(i['title'])}]({i['link']}) "
                 f"- {i.get('score', 0)} votes, {i.get('answer_count', 0)} answers" for i in items]
        await ctx.reply(embed=E(f"Stack Overflow: {query[:80]}", "\n".join(lines)))

    # ---- small utilities -----------------------------------------------------------------
    @commands.hybrid_command(description="Unicode info about characters")
    async def charinfo(self, ctx, *, characters: str):
        lines = []
        for ch in characters[:20]:
            if ch.isspace():
                continue
            lines.append(f"`\\U{ord(ch):08x}` {unicodedata.name(ch, 'Unknown')} - {ch}")
        await ctx.reply(embed=E("Character info", "\n".join(lines) or "Nothing to show."))

    @commands.hybrid_command(description="Creation time of Discord IDs")
    async def snowflake(self, ctx, ids: str):
        out = []
        for raw_id in ids.split()[:5]:
            try:
                t = discord.utils.snowflake_time(int(raw_id))
                out.append(f"`{raw_id}` created {discord.utils.format_dt(t, 'F')} ({discord.utils.format_dt(t, 'R')})")
            except (ValueError, OverflowError):
                out.append(f"`{raw_id}` is not a valid snowflake.")
        await ctx.reply(embed=E("Snowflake", "\n".join(out) or "Give an ID."))

    @commands.hybrid_command(description="The Zen of Python")
    async def zen(self, ctx, line: Optional[int] = None):
        lines = zen_lines()
        if line is not None:
            if 0 <= line < len(lines):
                return await ctx.reply(embed=E(f"Zen of Python ({line})", lines[line]))
            return await ctx.reply(f"Pick a number between 0 and {len(lines) - 1}.", ephemeral=True)
        await ctx.reply(embed=E(lines[0], "\n".join(lines[2:])))


async def setup(bot):
    await bot.add_cog(PythonTools(bot))
