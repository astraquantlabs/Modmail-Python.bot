"""Persistent multi-select setup panel."""
import discord
from config import BOT_NAME
from filters import FILTER_DESCRIPTIONS,FILTER_NAMES
from core.utils import base_embed
ICONS={"on":"🟢","off":"⚫"}
def setup_embed(config:dict)->discord.Embed:
    filters=config.get("filters",{})
    lines=[f"{ICONS['on'] if filters.get(key,{}).get('enabled') else ICONS['off']} » {name}" for key,name in FILTER_NAMES.items()]
    embed=base_embed("Setup Automod","Configure automated filters to protect your server from spam and abuse.\n\n"+"\n".join(lines))
    embed.set_footer(text="Select filters from the menu below to toggle them. Image Moderation is only available for premium servers. • Powered By "+BOT_NAME)
    return embed
class SetupView(discord.ui.View):
    def __init__(self,bot):
        super().__init__(timeout=None);self.bot=bot
        options=[discord.SelectOption(label=FILTER_NAMES[k],value=k,description=FILTER_DESCRIPTIONS[k][:100],emoji="🟢" if bot is None else "⚫") for k in FILTER_NAMES]
        self.toggle.options=options
    @discord.ui.select(placeholder="Select filters to toggle",min_values=1,max_values=14,custom_id="automod:setup:toggle")
    async def toggle(self,interaction:discord.Interaction,select:discord.ui.Select):
        if not interaction.guild or not interaction.user.guild_permissions.manage_guild and not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("Manage Server permission is required.",ephemeral=True);return
        config=await self.bot.db.get_config(interaction.guild.id)
        if "image_mod" in select.values and not await self.bot.db.is_premium(interaction.guild.id):
            await interaction.response.send_message("Image Moderation is premium-only. This server does not have the premium flag enabled.",ephemeral=True);return
        for key in select.values:config["filters"][key]["enabled"]=not bool(config["filters"][key].get("enabled"))
        config["enabled"]=any(item.get("enabled") for item in config["filters"].values())
        await self.bot.db.save_config(interaction.guild.id,config)
        await interaction.response.edit_message(embed=setup_embed(config),view=SetupView(self.bot))
