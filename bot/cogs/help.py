"""Dynamic five-page help menu built from commands that are actually loaded."""
from __future__ import annotations

import contextlib
from typing import Optional

import discord
from discord.ext import commands

from bot.config import COLOR, OWNER_IDS, PREFIX, SETUP_PREFIX
from bot.utils.helpers import E

OWNER_ONLY_COGS = {"Owner", "Setup"}
STAFF_COGS = {
    "AntiNuke",
    "AutoMod",
    "Giveaway",
    "Logging",
    "Moderation",
    "ModerationIntelligence",
    "Modmail",
    "RaidGuard",
    "Security",
    "Staff Permissions",
    "Starboard",
    "Welcome",
}
PUBLIC_PAGE_COGS = (
    {"AFK", "Community", "Housekeeping", "Info", "Reminders", "SelfRoles", "Subscribe", "Tags"},
    {"CodeRunner", "Programming Tools", "Python Tools", "Advanced Programming"},
)
FIELD_LIMIT = 950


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
    sig = f" {cmd.signature}" if cmd.signature else ""
    qn = cmd.qualified_name
    if isinstance(cmd, commands.Group) and getattr(cmd, "fallback", None):
        qn = f"{qn} {cmd.fallback}"
    desc = (cmd.description or cmd.short_doc or "No description.").split("\n")[0]
    return f"`{lead}{qn}{sig}`\n{desc}"


def _cog_fields(
    name: str, cog, *, include_hidden: bool = False, command_names: set[str] | None = None
) -> list[tuple[str, str]]:
    """Render one cog as Discord-safe fields without dropping long command lists."""
    lines = []
    for cmd in cog.get_commands():
        if command_names is not None and cmd.name not in command_names:
            continue
        if cmd.hidden and not include_hidden:
            continue
        lines.extend(
            _line(command, slash=isinstance(command, commands.HybridCommand))
            for command in _flatten(cmd)
        )

    fields = []
    chunk: list[str] = []
    size = 0
    part = 1
    for line in lines:
        if len(line) > FIELD_LIMIT:
            line = line[: FIELD_LIMIT - 1] + "…"
        if size + len(line) + (1 if chunk else 0) > FIELD_LIMIT and chunk:
            fields.append((name if part == 1 else f"{name} (cont.)", "\n".join(chunk)))
            chunk, size, part = [], 0, part + 1
        chunk.append(line)
        size += len(line) + (1 if len(chunk) > 1 else 0)
    if chunk:
        fields.append((name if part == 1 else f"{name} (cont.)", "\n".join(chunk)))
    return fields


def _page(title: str, fields: list[tuple[str, str]], page_number: int) -> discord.Embed:
    embed = discord.Embed(color=COLOR)
    embed.set_author(name=f"❓ Command Help • {title}")
    if not fields:
        embed.description = "No commands in this category."
    else:
        # Discord allows at most 25 fields and 6,000 aggregate embed characters.
        # Keep a safety margin while preserving every command in the normal menu.
        total = len(embed.author.name or "")
        added = 0
        for field_name, value in fields:
            cost = len(field_name) + len(value)
            if added >= 25 or total + cost > 5700:
                remaining = len(fields) - added
                if remaining:
                    embed.add_field(
                        name="More commands",
                        value=f"{remaining} additional command section(s) are not shown here. Use `!help command` for details.",
                        inline=False,
                    )
                break
            embed.add_field(name=field_name, value=value, inline=False)
            total += cost
            added += 1
    embed.set_footer(text=f"Page {page_number}/5 • {title}")
    return embed


def build_pages(bot: commands.Bot, is_owner: bool) -> list[discord.Embed]:
    """Build exactly five pages: three public, one staff, and one owner."""
    public_cogs = {
        name: cog
        for name, cog in sorted(bot.cogs.items())
        if name not in STAFF_COGS and name not in OWNER_ONLY_COGS
    }

    public_fields: list[list[tuple[str, str]]] = [[], [], []]
    assigned: set[str] = set()
    for page_index, cog_names in enumerate(PUBLIC_PAGE_COGS):
        for name in sorted(cog_names):
            cog = public_cogs.get(name)
            if cog is not None:
                if name == "CodeRunner":
                    # The execution command is public; runner configuration is staff-only.
                    public_fields[page_index].extend(_cog_fields(name, cog, command_names={"run"}))
                else:
                    public_fields[page_index].extend(_cog_fields(name, cog))
                assigned.add(name)

    # Any newly added public cog automatically appears on the third public page.
    for name, cog in public_cogs.items():
        if name not in assigned:
            public_fields[2].extend(_cog_fields(name, cog))

    staff_fields: list[tuple[str, str]] = []
    owner_fields: list[tuple[str, str]] = []
    runner_cog = bot.cogs.get("CodeRunner")
    if runner_cog is not None:
        staff_fields.extend(_cog_fields("Code Runner Configuration", runner_cog, command_names={"runner"}))
    for name, cog in sorted(bot.cogs.items()):
        if name in STAFF_COGS:
            staff_fields.extend(_cog_fields(name, cog))
        elif name in OWNER_ONLY_COGS and is_owner:
            owner_fields.extend(_cog_fields(name, cog, include_hidden=True))

    pages = [
        _page("Public Commands • Community", public_fields[0], 1),
        _page("Public Commands • Programming", public_fields[1], 2),
        _page("Public Commands • More", public_fields[2], 3),
        _page("Staff Commands", staff_fields, 4),
    ]
    if is_owner:
        pages.append(_page("Owner Commands", owner_fields, 5))
    else:
        owner_page = discord.Embed(
            title="👑 Owner Commands",
            description="Owner commands are hidden from non-owners.",
            color=COLOR,
        )
        owner_page.set_footer(text="Page 5/5 • Owner Commands")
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
            q = query.strip().lstrip("/" + PREFIX + SETUP_PREFIX).lower()
            cmd = self.bot.get_command(q)
            if cmd and not cmd.hidden:
                e = E(f"/{cmd.qualified_name}", cmd.description or cmd.short_doc or "No description.")
                e.add_field(name="Usage", value=f"`{PREFIX}{cmd.qualified_name} {cmd.signature}`".strip())
                if cmd.aliases:
                    e.add_field(name="Aliases", value=", ".join(f"`{a}`" for a in cmd.aliases))
                if isinstance(cmd, commands.Group):
                    e.add_field(
                        name="Subcommands",
                        value=", ".join(f"`{c.name}`" for c in cmd.commands),
                        inline=False,
                    )
                return await ctx.reply(embed=e)
            cog = next((c for n, c in self.bot.cogs.items() if n.lower() == q), None)
            if cog:
                e = E(
                    cog.qualified_name,
                    "\n\n".join(
                        _line(command, isinstance(command, commands.HybridCommand))
                        for cmd in cog.get_commands()
                        if not cmd.hidden
                        for command in _flatten(cmd)
                    )[:4000],
                )
                return await ctx.reply(embed=e)
            return await ctx.reply("No such command.", ephemeral=True)
        pages = build_pages(self.bot, is_owner)
        view = HelpView(ctx.author.id, pages)
        view.message = await ctx.reply(embed=pages[0], view=view)


async def setup(bot):
    await bot.add_cog(Help(bot))
