"""Dynamic seven-page help menu built from commands that are actually loaded."""
from __future__ import annotations

import contextlib
from typing import Optional

import discord
from discord.ext import commands

from bot.config import COLOR, OWNER_IDS, PREFIX, SETUP_PREFIX
from bot.utils.helpers import E

OWNER_ONLY_COGS = {"Owner", "Setup"}
STAFF_COGS = {
    "AntiNuke", "AutoMod", "Giveaway", "Logging", "Moderation",
    "ModerationIntelligence", "Modmail", "RaidGuard", "Security",
    "Staff Permissions", "Starboard", "Welcome",
}
FIELD_LIMIT = 950
PAGE_COUNT = 7


def _flatten(cmd) -> list[commands.Command]:
    if isinstance(cmd, commands.Group):
        out = [cmd] if (getattr(cmd, "fallback", None) or cmd.invoke_without_command) else []
        for sub in sorted(cmd.commands, key=lambda c: c.name):
            out.extend(_flatten(sub))
        return out
    return [cmd]


def _line(cmd: commands.Command, slash: bool) -> str:
    lead = "/" if slash else PREFIX
    if cmd.name == "setup":
        lead = SETUP_PREFIX
    signature = f" {cmd.signature}" if cmd.signature else ""
    qualified_name = cmd.qualified_name
    if isinstance(cmd, commands.Group) and getattr(cmd, "fallback", None):
        qualified_name = f"{qualified_name} {cmd.fallback}"
    description = (cmd.description or cmd.short_doc or "No description.").split("\n")[0]
    return f"\x60{lead}{qualified_name}{signature}\x60\n{description}"


def _entries_for_cog(name: str, cog, *, include_hidden: bool = False,
                     command_names: set[str] | None = None) -> list[tuple[str, str]]:
    entries = []
    for cmd in sorted(cog.get_commands(), key=lambda item: item.name):
        if command_names is not None and cmd.name not in command_names:
            continue
        if cmd.hidden and not include_hidden:
            continue
        for command in _flatten(cmd):
            entries.append((name, _line(
                command, slash=isinstance(command, commands.HybridCommand)
            )))
    return entries


def _distribute(entries: list[tuple[str, str]], page_count: int) -> list[list[tuple[str, str]]]:
    """Balance command counts across pages while keeping each command exactly once."""
    pages: list[list[tuple[str, str]]] = [[] for _ in range(page_count)]
    for entry in entries:
        target = min(range(page_count), key=lambda index: (len(pages[index]), index))
        pages[target].append(entry)
    return pages


def _fields(entries: list[tuple[str, str]]) -> list[tuple[str, str]]:
    grouped: dict[str, list[str]] = {}
    for name, line in entries:
        grouped.setdefault(name, []).append(line)

    result: list[tuple[str, str]] = []
    for name, lines in grouped.items():
        chunk: list[str] = []
        size = 0
        part = 1
        for line in lines:
            if len(line) > FIELD_LIMIT:
                line = line[: FIELD_LIMIT - 1] + "…"
            extra = len(line) + (1 if chunk else 0)
            if size + extra > FIELD_LIMIT and chunk:
                result.append((name if part == 1 else f"{name} (cont.)", "\n".join(chunk)))
                chunk, size, part = [], 0, part + 1
            chunk.append(line)
            size += len(line) + (1 if len(chunk) > 1 else 0)
        if chunk:
            result.append((name if part == 1 else f"{name} (cont.)", "\n".join(chunk)))
    return result


def _page(title: str, fields: list[tuple[str, str]], page_number: int) -> discord.Embed:
    embed = discord.Embed(color=COLOR)
    embed.set_author(name=f"❓ Command Help • {title}")
    if not fields:
        embed.description = "No commands in this category."
    else:
        total = len(embed.author.name or "")
        for field_name, value in fields:
            cost = len(field_name) + len(value)
            if len(embed.fields) >= 25 or total + cost > 5700:
                embed.add_field(
                    name="More commands",
                    value="Some command details do not fit in this Discord embed. Use \x60!help command\x60 for details.",
                    inline=False,
                )
                break
            embed.add_field(name=field_name, value=value, inline=False)
            total += cost
    embed.set_footer(text=f"Page {page_number}/{PAGE_COUNT} • {title}")
    return embed


def build_pages(bot: commands.Bot, is_owner: bool) -> list[discord.Embed]:
    """Build four balanced public pages, two staff pages and one owner page."""
    public_entries: list[tuple[str, str]] = []
    staff_entries: list[tuple[str, str]] = []
    owner_entries: list[tuple[str, str]] = []

    for name, cog in sorted(bot.cogs.items()):
        if name in OWNER_ONLY_COGS:
            if is_owner:
                owner_entries.extend(_entries_for_cog(name, cog, include_hidden=True))
            continue
        if name == "CodeRunner":
            public_entries.extend(_entries_for_cog(name, cog, command_names={"run"}))
            staff_entries.extend(_entries_for_cog(
                "Code Runner Configuration", cog, command_names={"runner"}
            ))
            continue
        if name in STAFF_COGS:
            staff_entries.extend(_entries_for_cog(name, cog))
            continue
        public_entries.extend(_entries_for_cog(name, cog))

    public_entries.sort(key=lambda item: (item[0].casefold(), item[1].casefold()))
    staff_entries.sort(key=lambda item: (item[0].casefold(), item[1].casefold()))
    public_pages = _distribute(public_entries, 4)
    staff_pages = _distribute(staff_entries, 2)

    pages = [
        _page("Public Commands", _fields(public_pages[index]), index + 1)
        for index in range(4)
    ]
    pages.extend(
        _page("Staff Commands", _fields(staff_pages[index]), index + 5)
        for index in range(2)
    )
    if is_owner:
        pages.append(_page("Owner Commands", _fields(owner_entries), 7))
    else:
        owner_page = discord.Embed(
            title="👑 Owner Commands",
            description="Owner commands are hidden from non-owners.",
            color=COLOR,
        )
        owner_page.set_footer(text="Page 7/7 • Owner Commands")
        pages.append(owner_page)
    return pages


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
            await interaction.response.send_message(
                "Run the help command yourself to use these buttons.", ephemeral=True
            )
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
            query = query.strip().lstrip("/" + PREFIX + SETUP_PREFIX).lower()
            command = self.bot.get_command(query)
            if command and not command.hidden:
                embed = E(
                    f"/{command.qualified_name}",
                    command.description or command.short_doc or "No description.",
                )
                embed.add_field(
                    name="Usage",
                    value=f"\x60{PREFIX}{command.qualified_name} {command.signature}\x60".strip(),
                )
                if command.aliases:
                    embed.add_field(
                        name="Aliases",
                        value=", ".join(f"\x60{alias}\x60" for alias in command.aliases),
                    )
                if isinstance(command, commands.Group):
                    embed.add_field(
                        name="Subcommands",
                        value=", ".join(f"\x60{item.name}\x60" for item in command.commands),
                        inline=False,
                    )
                return await ctx.reply(embed=embed)
            cog = next((item for name, item in self.bot.cogs.items() if name.lower() == query), None)
            if cog:
                lines = [
                    _line(command, isinstance(command, commands.HybridCommand))
                    for cmd in cog.get_commands()
                    if not cmd.hidden
                    for command in _flatten(cmd)
                ]
                return await ctx.reply(embed=E(cog.qualified_name, "\n\n".join(lines)[:4000]))
            return await ctx.reply("No such command.", ephemeral=True)
        pages = build_pages(self.bot, is_owner)
        view = HelpView(ctx.author.id, pages)
        view.message = await ctx.reply(embed=pages[0], view=view)


async def setup(bot):
    await bot.add_cog(Help(bot))
