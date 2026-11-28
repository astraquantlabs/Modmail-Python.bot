"""$setup - the single configuration command (owner / server owner only). Uses the `$` prefix on purpose."""
from __future__ import annotations

import discord
from discord.ext import commands

from bot.config import OWNER_IDS
from bot.services.provision import ensure_guild, missing_permissions
from bot.utils.checks import NotBotOwner
from bot.utils.helpers import E

# (settings key, picker kind, placeholder) - one list per page, max 4 pickers per page
PAGES = [
    [("staff_role", "role", "Staff role"),
     ("mm_category", "category", "Modmail category"),
     ("mm_log", "text", "Modmail transcript channel (optional)"),
     ("subs", "roles", "Subscribable roles (replaces the list)")],
    [("mod_log", "text", "Mod-log channel (punishments + automod)"),
     ("msg_log", "text", "Message / member log channel"),
     ("bait_channel", "text", "Bait channel (anyone posting there is banned)"),
     ("trusted_role", "role", "Trusted role (skips automod)")],
    [("welcome_channel", "text", "Welcome channel (optional)")],
]
LABELS = {"staff_role": "Staff role", "mm_category": "Modmail category", "mm_log": "Modmail transcripts",
          "subs": "Subscribable roles", "mod_log": "Mod-log", "msg_log": "Message log",
          "bait_channel": "Bait channel", "trusted_role": "Trusted role", "welcome_channel": "Welcome channel"}
ROLE_KEYS = {"staff_role", "trusted_role"}


class SetupView(discord.ui.View):
    def __init__(self, bot, guild: discord.Guild):
        super().__init__(timeout=900)
        self.bot, self.guild, self.page, self.pending = bot, guild, 0, {}
        self.build()

    # ---- state -----------------------------------------------------------------------------
    def value(self, key):
        return self.pending[key] if key in self.pending else self.bot.settings(self.guild.id)[key]

    def embed(self, title="Bot setup", note=None) -> discord.Embed:
        e = E(title, note or "Pick values with the menus, use ◀ ▶ for more pages, then press **Save**.\n"
                             "**Auto-create** makes a missing staff role, modmail category and log channels.")
        for key, label in LABELS.items():
            v = self.value(key)
            if key == "subs":
                text = " ".join(f"<@&{i}>" for i in v) or "none"
            elif not v:
                text = "not set"
            else:
                text = f"<@&{v}>" if key in ROLE_KEYS else f"<#{v}>"
            e.add_field(name=label, value=text)
        e.set_footer(text=f"Page {self.page + 1}/{len(PAGES)}")
        return e

    def commit(self):
        s = self.bot.settings(self.guild.id)
        for key, val in self.pending.items():
            s[key] = val
        self.pending.clear()
        self.bot.store.save()

    # ---- ui --------------------------------------------------------------------------------
    def build(self):
        self.clear_items()
        for row, (key, kind, placeholder) in enumerate(PAGES[self.page]):
            self.add_item(self.make_select(key, kind, placeholder, row))
        for label, style, cb, disabled in (
            ("◀", discord.ButtonStyle.secondary, self.prev_cb, self.page == 0),
            ("▶", discord.ButtonStyle.secondary, self.next_cb, self.page == len(PAGES) - 1),
            ("Save", discord.ButtonStyle.success, self.save_cb, False),
            ("Auto-create", discord.ButtonStyle.primary, self.auto_cb, False),
            ("Close", discord.ButtonStyle.danger, self.close_cb, False),
        ):
            b = discord.ui.Button(label=label, style=style, row=4, disabled=disabled)
            b.callback = cb
            self.add_item(b)

    def make_select(self, key, kind, placeholder, row):
        if kind in ("role", "roles"):
            sel = discord.ui.RoleSelect(placeholder=placeholder, row=row, min_values=0 if kind == "roles" else 1,
                                        max_values=10 if kind == "roles" else 1)
        else:
            ctype = discord.ChannelType.category if kind == "category" else discord.ChannelType.text
            sel = discord.ui.ChannelSelect(placeholder=placeholder, row=row, channel_types=[ctype], min_values=1, max_values=1)

        async def callback(interaction: discord.Interaction):
            ids = [v.id for v in sel.values]
            self.pending[key] = ids if kind == "roles" else ids[0]
            await interaction.response.edit_message(embed=self.embed(), view=self)
        sel.callback = callback
        return sel

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id not in OWNER_IDS and interaction.user.id != self.guild.owner_id:
            await interaction.response.send_message("Owner only.", ephemeral=True)
            return False
        return True

    async def prev_cb(self, interaction: discord.Interaction):
        self.page -= 1
        self.build()
        await interaction.response.edit_message(embed=self.embed(), view=self)

    async def next_cb(self, interaction: discord.Interaction):
        self.page += 1
        self.build()
        await interaction.response.edit_message(embed=self.embed(), view=self)

    async def save_cb(self, interaction: discord.Interaction):
        self.commit()
        note = "Settings saved."
        if not self.value("mm_category"):
            note += "\n⚠️ No modmail category yet - modmail stays off until you pick one."
        if not self.value("staff_role"):
            note += "\n⚠️ No staff role yet - only admins count as staff."
        if missing_permissions(self.guild):
            note += "\n⚠️ I'm missing permissions: " + ", ".join(missing_permissions(self.guild))
        await interaction.response.edit_message(embed=self.embed("Setup saved", note), view=None)
        self.stop()

    async def auto_cb(self, interaction: discord.Interaction):
        await interaction.response.defer()
        self.commit()                                   # keep anything already picked, then fill in what's missing
        made, problems = await ensure_guild(self.bot, self.guild)
        note = ("Created: " + "\n".join(f"- {m}" for m in made) if made else "Nothing was missing.") + "\n\nSettings saved."
        if problems:
            note += "\n" + "\n".join(f"⚠️ {x}" for x in problems)
        await interaction.edit_original_response(embed=self.embed("Setup saved", note), view=None)
        self.stop()

    async def close_cb(self, interaction: discord.Interaction):
        await interaction.response.edit_message(content="Setup closed without saving.", embed=None, view=None)
        self.stop()


class Setup(commands.Cog, name="Setup"):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="setup", description="Owner-only setup panel: staff role, modmail, log channels, bait channel, roles")
    @commands.guild_only()
    async def setup_cmd(self, ctx):
        if ctx.author.id not in OWNER_IDS and ctx.author.id != ctx.guild.owner_id:
            raise NotBotOwner("Owner only.")
        view = SetupView(self.bot, ctx.guild)
        await ctx.reply(embed=view.embed(), view=view)


async def setup(bot):
    await bot.add_cog(Setup(bot))
