"""Dynamic help menu: built from the commands that are actually loaded (no hard-coded list to maintain)."""
from __future__ import annotations

import contextlib
from typing import Optional

import discord
from discord.ext import commands

from bot.config import COLOR, OWNER_IDS, PREFIX, SETUP_PREFIX
from bot.utils.helpers import E

OWNER_ONLY_COGS = {"Owner", "Setup"}


def _flatten(cmd) -> list[commands.Command]:
    if isinstance(cmd, commands.Group):
        out = [cmd] if (getattr(cmd, "fallback", None) or cmd.invoke_without_command) else []   # group that does something on its own
        for sub in sorted(cmd.commands, key=lambda c: c.name):
            out.extend(_flatten(sub))
        return out
    return [cmd]


def _line(cmd: commands.Command, slash: bool) -> str:
    lead = "/" if slash else PREFIX
    if cmd.name == "setup":
        lead = SETUP_PREFIX
    sig = f" {cmd.signature}" if cmd.signature else ""
    qn = cmd.qualified_name
    if isinstance(cmd, commands.Group) and getattr(cmd, "fallback", None):
        qn = f"{qn} {cmd.fallback}"
    desc = (cmd.description or cmd.short_doc or "No description.").split("\n")[0]
    return f"`{lead}{qn}{sig}`\n{desc}"


def build_pages(bot: commands.Bot, is_owner: bool) -> list[discord.Embed]:
    fields: list[tuple[str, str]] = []
    for name, cog in sorted(bot.cogs.items()):
        if name in OWNER_ONLY_COGS and not is_owner:
            continue
        lines = []
        for cmd in cog.get_commands():
            if cmd.hidden and name not in OWNER_ONLY_COGS:
                continue
            for c in _flatten(cmd):
                lines.append(_line(c, slash=isinstance(c, commands.HybridCommand)))
        if not lines:
            continue
        chunk, size, part = [], 0, 1
        for ln in lines:
            if size + len(ln) > 950 and chunk:
                fields.append((name if part == 1 else f"{name} (cont.)", "\n".join(chunk)))
                chunk, size, part = [], 0, part + 1
            chunk.append(ln)
            size += len(ln) + 1
        if chunk:
            fields.append((name if part == 1 else f"{name} (cont.)", "\n".join(chunk)))

    pages, cur, size = [], [], 0
    for f in fields:
        if cur and (len(cur) >= 5 or size + len(f[1]) > 3800):
            pages.append(cur)
            cur, size = [], 0
        cur.append(f)
        size += len(f[1])
    if cur:
        pages.append(cur)

    embeds = []
    for i, page in enumerate(pages, 1):
        e = discord.Embed(color=COLOR)
        e.set_author(name="❓ Command Help")
        for n, v in page:
            e.add_field(name=n, value=v, inline=False)
        e.set_footer(text=f"Page {i}/{len(pages)} • /name = slash command, {PREFIX}name = prefix command")
        embeds.append(e)
    return embeds or [E("Help", "No commands loaded.")]


class HelpView(discord.ui.View):
    def __init__(self, author_id: int, pages: list[discord.Embed]):
        super().__init__(timeout=300)
        self.author_id, self.pages, self.page = author_id, pages, 0
        self.message: discord.Message | None = None
        self.sync()

    def sync(self):
        last = len(self.pages) - 1
        self.first_b.disabled = self.back_b.disabled = self.page == 0
        self.next_b.disabled = self.last_b.disabled = self.page == last

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.author_id:
            await interaction.response.send_message("Run the help command yourself to use these buttons.", ephemeral=True)
            return False
        return True

    async def show(self, interaction: discord.Interaction, page: int):
        self.page = page
        self.sync()
        await interaction.response.edit_message(embed=self.pages[page], view=self)

    @discord.ui.button(emoji="⏮️", style=discord.ButtonStyle.secondary)
    async def first_b(self, interaction, button):
        await self.show(interaction, 0)

    @discord.ui.button(emoji="⬅️", style=discord.ButtonStyle.primary)
    async def back_b(self, interaction, button):
        await self.show(interaction, max(0, self.page - 1))

    @discord.ui.button(emoji="➡️", style=discord.ButtonStyle.primary)
    async def next_b(self, interaction, button):
        await self.show(interaction, min(len(self.pages) - 1, self.page + 1))

    @discord.ui.button(emoji="⏭️", style=discord.ButtonStyle.secondary)
    async def last_b(self, interaction, button):
        await self.show(interaction, len(self.pages) - 1)

    @discord.ui.button(emoji="🗑️", style=discord.ButtonStyle.danger)
    async def trash_b(self, interaction, button):
        await interaction.response.defer()
        self.stop()
        with contextlib.suppress(discord.HTTPException):
            await interaction.message.delete()

    async def on_timeout(self):
        for item in self.children:
            item.disabled = True
        if self.message:
            with contextlib.suppress(discord.HTTPException):
                await self.message.edit(view=self)


class Help(commands.Cog, name="Help"):
    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_command(name="help", description="Shows help for bot commands.")
    async def help_cmd(self, ctx: commands.Context, *, query: Optional[str] = None):
        is_owner = ctx.author.id in OWNER_IDS
        if query:
            q = query.strip().lstrip("/" + PREFIX + SETUP_PREFIX).lower()
            cmd = self.bot.get_command(q)
            if cmd and not cmd.hidden:
                e = E(f"/{cmd.qualified_name}", cmd.description or cmd.short_doc or "No description.")
                e.add_field(name="Usage", value=f"`{PREFIX}{cmd.qualified_name} {cmd.signature}`".strip())
                if cmd.aliases:
                    e.add_field(name="Aliases", value=", ".join(f"`{a}`" for a in cmd.aliases))
                if isinstance(cmd, commands.Group):
                    e.add_field(name="Subcommands", value=", ".join(f"`{c.name}`" for c in cmd.commands), inline=False)
                return await ctx.reply(embed=e)
            cog = next((c for n, c in self.bot.cogs.items() if n.lower() == q), None)
            if cog:
                e = E(cog.qualified_name, "\n\n".join(_line(c, isinstance(c, commands.HybridCommand))
                                                       for cmd in cog.get_commands() if not cmd.hidden
                                                       for c in _flatten(cmd))[:4000])
                return await ctx.reply(embed=e)
            return await ctx.reply("No such command.", ephemeral=True)
        pages = build_pages(self.bot, is_owner)
        view = HelpView(ctx.author.id, pages)
        view.message = await ctx.reply(embed=pages[0], view=view)


async def setup(bot):
    await bot.add_cog(Help(bot))
