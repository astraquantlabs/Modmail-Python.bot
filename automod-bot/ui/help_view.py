"""Paginated command help view."""
import discord
from config import BOT_NAME
from core.utils import base_embed
PAGES=[
("Automod","automod enable — open the setup panel\nautomod disable — disable all filters\nautomod settings — open master settings\nautomod manage — inspect or toggle one filter\nautomod whitelist — manage bypasses\nautomod wlshow — show whitelist\nautomod logging — set log channel\nautomod reset — reset configuration"),
("Word Blacklist","blword add <words...> — add words or wildcard patterns\nblword remove <word> — remove one word\nblword show — list words\nblword guide — explain matching\nblword reset — clear the blacklist"),
("Filters","Anti spam • Anti caps • Anti link • Anti invites\nAnti mass mention • Anti emoji spam • Anti NSFW link\nAnti attachment spam • Anti zalgo spam • Similar message spam\nCharacter limit spam • New line spam • Blacklist word • Image Moderation"),
("Safety","All filters are OFF by default.\nManage Server or Administrator is required.\nAdmins and the configured bot owner bypass moderation.\nImage Moderation requires premium and a supplied local classifier.")
]
def help_embed(page:int)->discord.Embed:
    title,body=PAGES[page]
    embed=base_embed(f"Automod Help • {title}",body)
    embed.set_footer(text=f"Powered By {BOT_NAME} • {page+1}/{len(PAGES)}")
    return embed
class JumpModal(discord.ui.Modal,title="Jump to help page"):
    page=discord.ui.TextInput(label="Page number",placeholder="1",max_length=2)
    def __init__(self,view,message):super().__init__();self.owner_view=view;self.message=message
    async def on_submit(self,interaction:discord.Interaction):
        try:number=int(str(self.page.value))
        except ValueError:
            await interaction.response.send_message("Enter a valid page number.",ephemeral=True);return
        self.owner_view.page=max(0,min(len(PAGES)-1,number-1))
        await interaction.response.defer(ephemeral=True)
        if self.message is not None: await self.message.edit(embed=help_embed(self.owner_view.page),view=self.owner_view)
class HelpView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=180);self.page=0
        self.module.options=[discord.SelectOption(label=title,value=str(i),default=i==0) for i,(title,_) in enumerate(PAGES)]
    @discord.ui.select(placeholder="Select a module to see",min_values=1,max_values=1)
    async def module(self,interaction:discord.Interaction,select:discord.ui.Select):
        self.page=int(select.values[0])
        for index,option in enumerate(self.module.options):option.default=index==self.page
        await interaction.response.edit_message(embed=help_embed(self.page),view=self)
    @discord.ui.button(label="Previous",emoji="◀",style=discord.ButtonStyle.secondary)
    async def previous(self,interaction:discord.Interaction,button:discord.ui.Button):
        self.page=(self.page-1)%len(PAGES);await interaction.response.edit_message(embed=help_embed(self.page),view=self)
    @discord.ui.button(label="Delete",emoji="🗑",style=discord.ButtonStyle.danger)
    async def delete(self,interaction:discord.Interaction,button:discord.ui.Button):
        await interaction.response.defer()
        if interaction.message is not None: await interaction.message.delete()
    @discord.ui.button(label="Next",emoji="▶",style=discord.ButtonStyle.secondary)
    async def next(self,interaction:discord.Interaction,button:discord.ui.Button):
        self.page=(self.page+1)%len(PAGES);await interaction.response.edit_message(embed=help_embed(self.page),view=self)
    @discord.ui.button(label="Jump",emoji="🔢",style=discord.ButtonStyle.primary)
    async def jump(self,interaction:discord.Interaction,button:discord.ui.Button):
        await interaction.response.send_modal(JumpModal(self,interaction.message))
