"""Standalone paginated help command."""
import discord
from discord.ext import commands
from ui.help_view import HelpView,help_embed
class HelpCog(commands.Cog):
    def __init__(self,bot):self.bot=bot
    @commands.hybrid_command(name="automod-help",description="Open the paginated automod help menu.")
    @commands.guild_only()
    @commands.has_guild_permissions(manage_guild=True)
    async def help_command(self,ctx):
        view=HelpView()
        await ctx.send(embed=help_embed(0),view=view,ephemeral=ctx.interaction is not None)
async def setup(bot):await bot.add_cog(HelpCog(bot))
