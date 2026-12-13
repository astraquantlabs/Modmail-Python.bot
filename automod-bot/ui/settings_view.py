"""Persistent master settings panel with filter and punishment selectors."""
import discord
from config import BOT_NAME
from filters import FILTER_NAMES
from core.utils import base_embed
from ui.modals import FilterSettingsModal
def settings_embed(config:dict)->discord.Embed:
    rows=[]
    for key,name in FILTER_NAMES.items():
        item=config.get("filters",{}).get(key,{})
        heat=float(item.get("heat",0))
        heat_text=f"{heat:g}"+(" (Max)" if heat>=100 else "")
        rows.append(f"{name} » {item.get('punishment','auto_mute').replace('_',' ').title()} • Heat: {heat_text}")
    embed=base_embed("Automod Master Settings","Configure punishment actions and heat thresholds for automated filters.\n\n"+"\n".join(rows))
    embed.set_footer(text="Format: Filter » Punishment • Heat. Select a filter from the menu below to configure its settings. • Powered By "+BOT_NAME)
    return embed
class SettingsView(discord.ui.View):
    def __init__(self,bot,guild_id:int|None=None,filter_key:str="spam",punishment:str="auto_mute"):
        super().__init__(timeout=None);self.bot=bot;self.guild_id=guild_id;self.filter_key=filter_key;self.punishment=punishment
        self.filter_select.options=[discord.SelectOption(label=name,value=key,default=key==filter_key) for key,name in FILTER_NAMES.items()]
        self.punishment_select.options=[discord.SelectOption(label=x.replace("_"," ").title(),value=x,default=x==punishment) for x in ("mute","kick","ban","auto_mute")]
    @discord.ui.select(placeholder="Anti spam",min_values=1,max_values=1,custom_id="automod:settings:filter")
    async def filter_select(self,interaction:discord.Interaction,select:discord.ui.Select):
        if not interaction.guild or not interaction.user.guild_permissions.manage_guild and not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("Manage Server permission is required.",ephemeral=True);return
        self.filter_key=select.values[0]
        config=await self.bot.db.get_config(interaction.guild_id)
        self.punishment=config["filters"][self.filter_key].get("punishment","auto_mute")
        await interaction.response.edit_message(view=SettingsView(self.bot,interaction.guild_id,self.filter_key,self.punishment))
    @discord.ui.select(placeholder="Select punishment type",min_values=1,max_values=1,custom_id="automod:settings:punishment")
    async def punishment_select(self,interaction:discord.Interaction,select:discord.ui.Select):
        if not interaction.guild or not interaction.user.guild_permissions.manage_guild and not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("Manage Server permission is required.",ephemeral=True);return
        self.punishment=select.values[0]
        await interaction.response.edit_message(view=SettingsView(self.bot,interaction.guild_id,self.filter_key,self.punishment))
    @discord.ui.button(label="Configure selected filter",style=discord.ButtonStyle.primary,custom_id="automod:settings:configure")
    async def configure(self,interaction:discord.Interaction,button:discord.ui.Button):
        if not interaction.guild or not interaction.user.guild_permissions.manage_guild and not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("Server only.",ephemeral=True);return
        await interaction.response.send_modal(FilterSettingsModal(self.bot,self.filter_key,self.punishment,interaction.message))
