"""Modals and confirmation controls."""
import discord
from core.utils import base_embed,parse_duration
from filters import FILTER_NAMES
class FilterSettingsModal(discord.ui.Modal):
    def __init__(self,bot,filter_key:str,punishment:str,source_message=None):
        super().__init__(title=f"Settings for {FILTER_NAMES[filter_key]}",timeout=300)
        self.bot=bot;self.filter_key=filter_key;self.punishment=punishment;self.source_message=source_message
        self.heat=discord.ui.TextInput(label="Heat Value (0.01–100)",placeholder="100",max_length=12,required=True)
        self.duration=discord.ui.TextInput(label="Mute Duration (e.g. 10m)",placeholder="10m",max_length=16,required=punishment=="mute")
        self.threshold=discord.ui.TextInput(label="Detection threshold / limit (optional)",placeholder="Leave blank to keep current",max_length=12,required=False)
        self.window=discord.ui.TextInput(label="Spam window seconds (optional)",placeholder="5",max_length=4,required=False)
        self.add_item(self.heat);self.add_item(self.duration);self.add_item(self.threshold);self.add_item(self.window)
    async def on_submit(self,interaction:discord.Interaction):
        if not interaction.guild or not interaction.user.guild_permissions.manage_guild and not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("Manage Server permission is required.",ephemeral=True);return
        if self.filter_key=="image_mod" and not await self.bot.db.is_premium(interaction.guild_id):
            await interaction.response.send_message("Image Moderation is premium-only for this server.",ephemeral=True);return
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
        raw_threshold=str(self.threshold.value).strip()
        if raw_threshold:
            try: threshold=int(raw_threshold)
            except ValueError:
                await interaction.response.send_message("Detection threshold must be a whole number.",ephemeral=True);return
            if not 1<=threshold<=2000:
                await interaction.response.send_message("Detection threshold must be between 1 and 2000.",ephemeral=True);return
            threshold_key={"spam":"threshold","mentions":"threshold","emoji":"threshold","attachments":"threshold","zalgo":"threshold","similar":"threshold","newlines":"threshold","caps":"min_length","characters":"limit"}.get(self.filter_key)
            if threshold_key:item[threshold_key]=threshold
        raw_window=str(self.window.value).strip()
        if raw_window and self.filter_key=="spam":
            try:window=float(raw_window)
            except ValueError:
                await interaction.response.send_message("Spam window must be a number of seconds.",ephemeral=True);return
            if not 0.5<=window<=120:
                await interaction.response.send_message("Spam window must be between 0.5 and 120 seconds.",ephemeral=True);return
            item["window"]=window
        if self.punishment=="mute":item["duration"]=duration
        await self.bot.db.save_config(interaction.guild_id,config)
        await interaction.response.defer(ephemeral=True)
        if self.source_message is not None:
            from ui.settings_view import SettingsView,settings_embed
            await self.source_message.edit(embed=settings_embed(config),view=SettingsView(self.bot,interaction.guild_id,self.filter_key,self.punishment))
        await interaction.followup.send("Automod filter settings saved.",ephemeral=True)
class ConfirmResetView(discord.ui.View):
    def __init__(self,bot):
        super().__init__(timeout=None);self.bot=bot
    @discord.ui.button(label="Confirm reset",style=discord.ButtonStyle.danger,custom_id="automod:reset:confirm")
    async def confirm(self,interaction:discord.Interaction,button:discord.ui.Button):
        if not interaction.guild or not interaction.user.guild_permissions.manage_guild and not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("Manage Server permission is required.",ephemeral=True);return
        from config import DEFAULTS,FILTER_DEFAULTS
        import copy
        config=copy.deepcopy(DEFAULTS);config["filters"]=copy.deepcopy(FILTER_DEFAULTS)
        await self.bot.db.save_config(interaction.guild_id,config)
        self.bot.heat.clear_guild(interaction.guild_id);self.bot.punisher.clear_guild(interaction.guild_id)
        await interaction.response.edit_message(embed=base_embed("Automod reset","All automod filters and settings have been reset to their defaults."),view=None)
    @discord.ui.button(label="Cancel",style=discord.ButtonStyle.secondary,custom_id="automod:reset:cancel")
    async def cancel(self,interaction:discord.Interaction,button:discord.ui.Button):
        await interaction.response.edit_message(content="Reset cancelled.",embed=None,view=None)
