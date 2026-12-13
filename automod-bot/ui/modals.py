"""Modals and confirmation controls."""
import discord
from core.utils import base_embed,parse_duration
from filters import FILTER_NAMES
from ui.settings_view import settings_embed
class FilterSettingsModal(discord.ui.Modal):
    def __init__(self,bot,filter_key:str,punishment:str):
        super().__init__(title=f"Settings for {FILTER_NAMES[filter_key]}",timeout=300)
        self.bot=bot;self.filter_key=filter_key;self.punishment=punishment
        self.heat=discord.ui.TextInput(label="Heat Value (0.01–100)",placeholder="100",max_length=12,required=True)
        self.duration=discord.ui.TextInput(label="Mute Duration (e.g. 10m)",placeholder="10m",max_length=16,required=False)
        self.add_item(self.heat);self.add_item(self.duration)
    async def on_submit(self,interaction:discord.Interaction):
        try:heat=float(str(self.heat.value).strip())
        except ValueError:
            await interaction.response.send_message("Heat must be a number.",ephemeral=True);return
        if not 0.01<=heat<=100:
            await interaction.response.send_message("Heat must be between 0.01 and 100.",ephemeral=True);return
        duration=str(self.duration.value).strip() or "10m"
        if self.punishment=="mute" and parse_duration(duration) is None:
            await interaction.response.send_message("Mute duration must be a valid value such as 10m, 1h or 1d (maximum 28 days).",ephemeral=True);return
        config=await self.bot.db.get_config(interaction.guild_id)
        item=config["filters"][self.filter_key];item["heat"]=heat;item["punishment"]=self.punishment
        if self.punishment=="mute":config["mute_duration"]=duration
        await self.bot.db.save_config(interaction.guild_id,config)
        await interaction.response.send_message("Saved. Refresh the Automod Master Settings panel to view the updated policy.",ephemeral=True)
class ConfirmResetView(discord.ui.View):
    def __init__(self,bot):
        super().__init__(timeout=60);self.bot=bot
    @discord.ui.button(label="Confirm reset",style=discord.ButtonStyle.danger)
    async def confirm(self,interaction:discord.Interaction,button:discord.ui.Button):
        from config import DEFAULTS,FILTER_DEFAULTS
        import copy
        config=copy.deepcopy(DEFAULTS);config["filters"]=copy.deepcopy(FILTER_DEFAULTS)
        await self.bot.db.save_config(interaction.guild_id,config)
        await interaction.response.edit_message(embed=base_embed("Automod reset","All automod filters and settings have been reset to their defaults."),view=None)
    @discord.ui.button(label="Cancel",style=discord.ButtonStyle.secondary)
    async def cancel(self,interaction:discord.Interaction,button:discord.ui.Button):
        await interaction.response.edit_message(content="Reset cancelled.",embed=None,view=None)
