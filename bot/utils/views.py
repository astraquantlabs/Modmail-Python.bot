from __future__ import annotations

import contextlib

import discord


class DeleteView(discord.ui.View):
    """Adds a trash button so the invoker (or staff) can remove a bot message."""

    def __init__(self, bot, author_id: int):
        super().__init__(timeout=300)
        self.bot, self.author_id = bot, author_id
        self.message: discord.Message | None = None

    @discord.ui.button(emoji="🗑️", style=discord.ButtonStyle.danger)
    async def trash(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.author_id and not self.bot.is_staff(interaction.user):
            return await interaction.response.send_message("Only the person who ran this can delete it.", ephemeral=True)
        await interaction.response.defer()
        self.stop()
        with contextlib.suppress(discord.HTTPException):
            await interaction.message.delete()

    async def on_timeout(self):
        if self.message:
            with contextlib.suppress(discord.HTTPException):
                await self.message.edit(view=None)
