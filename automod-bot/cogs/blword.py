"""Hybrid commands for per-server blacklist word management."""
import discord
import shlex
from discord.ext import commands
from core.utils import base_embed,split_pages
class WordResetView(discord.ui.View):
    def __init__(self,bot):super().__init__(timeout=None);self.bot=bot
    @discord.ui.button(label="Confirm reset",style=discord.ButtonStyle.danger,custom_id="automod:blword:reset:confirm")
    async def confirm(self,interaction,button):
        if not interaction.guild or not interaction.user.guild_permissions.manage_guild and not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("Manage Server permission is required.",ephemeral=True);return
        await self.bot.db.reset_words(interaction.guild_id)
        await interaction.response.edit_message(content="Blacklist cleared.",embed=None,view=None)
    @discord.ui.button(label="Cancel",style=discord.ButtonStyle.secondary,custom_id="automod:blword:reset:cancel")
    async def cancel(self,interaction,button):
        await interaction.response.edit_message(content="Reset cancelled.",embed=None,view=None)
class WordPages(discord.ui.View):
    def __init__(self,pages):super().__init__(timeout=120);self.pages=pages;self.page=0
    def embed(self):
        values=self.pages[self.page]
        return base_embed("Word Blacklist",("\n".join("• "+x for x in values) if values else "No words configured.")+f"\n\nPage {self.page+1}/{len(self.pages)}")
    @discord.ui.button(label="Previous",style=discord.ButtonStyle.secondary)
    async def previous(self,interaction,button):
        self.page=max(0,self.page-1);await interaction.response.edit_message(embed=self.embed(),view=self)
    @discord.ui.button(label="Next",style=discord.ButtonStyle.secondary)
    async def next(self,interaction,button):
        self.page=min(len(self.pages)-1,self.page+1);await interaction.response.edit_message(embed=self.embed(),view=self)
class BlacklistCog(commands.Cog):
    def __init__(self,bot):self.bot=bot
    @commands.hybrid_group(name="blword",invoke_without_command=True)
    @commands.guild_only()
    @commands.has_guild_permissions(manage_guild=True)
    async def blword(self,ctx):
        await ctx.send(embed=base_embed("Word Blacklist","Use blword add, remove, show, guide or reset."),ephemeral=ctx.interaction is not None)
    @blword.command(name="add")
    async def add(self,ctx,*,words:str):
        values=[x.strip() for x in shlex.split(words.replace(",", " ")) if x.strip()]
        if not values:
            await ctx.send("Provide comma-separated words or wildcard patterns.",ephemeral=ctx.interaction is not None);return
        count=await self.bot.db.add_words(ctx.guild.id,values)
        await ctx.send(f"Added {count} new blacklist entr{'y' if count==1 else 'ies'}.",ephemeral=ctx.interaction is not None)
    @blword.command(name="remove")
    async def remove(self,ctx,*,word:str):
        removed=await self.bot.db.remove_word(ctx.guild.id,word)
        await ctx.send("Entry removed." if removed else "That entry was not found.",ephemeral=ctx.interaction is not None)
    @blword.command(name="show")
    async def show(self,ctx):
        words=await self.bot.db.list_words(ctx.guild.id);view=WordPages(split_pages(words,10))
        await ctx.send(embed=view.embed(),view=view,ephemeral=ctx.interaction is not None)
    @blword.command(name="guide")
    async def guide(self,ctx):
        text="Add comma-separated words. Wildcards: * matches any number of characters; ? matches one character. Matching normalizes Unicode compatibility forms, common leetspeak, separators and repeated letters. This reduces simple evasion but is not a substitute for human review; avoid broad patterns that create false positives."
        await ctx.send(embed=base_embed("Blacklist matching",text),ephemeral=ctx.interaction is not None)
    @blword.command(name="reset")
    async def reset(self,ctx):
        await ctx.send(embed=base_embed("Confirm blacklist reset","This permanently removes every blacklist entry for this server."),view=WordResetView(self.bot),ephemeral=ctx.interaction is not None)
async def setup(bot):await bot.add_cog(BlacklistCog(bot))
