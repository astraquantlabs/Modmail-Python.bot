"""Community tools for programming and large discussion servers.

Includes lightweight polls and a per-server suggestion inbox. Configuration is
stored in the existing JSON settings store; no database or new dependency is
required.
"""
from __future__ import annotations

import logging

import discord
from discord.ext import commands

from bot.services.community import clean_suggestion, parse_poll
from bot.utils.helpers import E

log = logging.getLogger(__name__)
POLL_EMOJIS = ("1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣")


async def _private_reply(ctx: commands.Context, content: str):
    """Reply privately to interactions, and normally to prefix commands."""
    if ctx.interaction is not None:
        return await ctx.reply(content, ephemeral=True)
    return await ctx.reply(content)


class Community(commands.Cog, name="Community"):
    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_command(
        name="poll",
        description="Create a poll: question | option 1 | option 2 (up to 5 options).",
    )
    @commands.guild_only()
    async def poll(self, ctx: commands.Context, *, payload: str):
        """Create a reaction poll with two to five choices."""
        try:
            question, options = parse_poll(payload)
        except ValueError as exc:
            return await _private_reply(ctx, f"❌ {exc}")

        lines = [f"{POLL_EMOJIS[index]} **{option}**" for index, option in enumerate(options)]
        embed = E("📊 " + question, "\n".join(lines))
        embed.set_footer(text=f"Poll by {ctx.author} • React below to vote")
        try:
            message = await ctx.send(embed=embed, allowed_mentions=discord.AllowedMentions.none())
            for emoji in POLL_EMOJIS[:len(options)]:
                await message.add_reaction(emoji)
        except discord.Forbidden:
            return await _private_reply(ctx, "❌ I need permission to send embeds and add reactions here.")
        except discord.HTTPException:
            log.exception("Could not finish creating poll in guild %s", ctx.guild.id)
            return await _private_reply(ctx, "❌ Discord could not finish creating this poll. Check my channel permissions.")

    @commands.hybrid_command(name="suggest", description="Send an idea to this server's suggestion inbox.")
    @commands.guild_only()
    async def suggest(self, ctx: commands.Context, *, idea: str):
        """Submit a suggestion to the configured channel."""
        try:
            idea = clean_suggestion(idea)
        except ValueError as exc:
            return await _private_reply(ctx, f"❌ {exc}")

        settings = self.bot.settings(ctx.guild.id)
        channel_id = settings.get("suggestion_channel")
        channel = ctx.guild.get_channel(channel_id) if channel_id else None
        if not isinstance(channel, discord.TextChannel):
            return await _private_reply(ctx, "Suggestions are not configured yet. Ask a server manager to run `!suggestions set #channel`.")

        embed = E("💡 Community Suggestion", idea)
        embed.set_author(name=str(ctx.author), icon_url=ctx.author.display_avatar.url)
        embed.set_footer(text=f"Submitted by user ID {ctx.author.id}")
        try:
            message = await channel.send(embed=embed, allowed_mentions=discord.AllowedMentions.none())
            await message.add_reaction("👍")
            await message.add_reaction("👎")
        except discord.Forbidden:
            return await _private_reply(ctx, "❌ I cannot post in the configured suggestion channel.")
        except discord.HTTPException:
            log.exception("Could not post suggestion in guild %s", ctx.guild.id)
            return await _private_reply(ctx, "❌ Discord could not post your suggestion. Please try again later.")
        await _private_reply(ctx, f"✅ Suggestion submitted: {message.jump_url}")

    @commands.group(name="suggestions", invoke_without_command=True,
                    description="Configure the server suggestion inbox.")
    @commands.guild_only()
    @commands.has_guild_permissions(manage_guild=True)
    async def suggestions(self, ctx: commands.Context):
        settings = self.bot.settings(ctx.guild.id)
        channel_id = settings.get("suggestion_channel")
        channel = ctx.guild.get_channel(channel_id) if channel_id else None
        if channel is None:
            return await ctx.reply("Suggestion inbox is disabled. Use `!suggestions set #channel`.")
        await ctx.reply(f"💡 Suggestions are sent to {channel.mention}.")

    @suggestions.command(name="set", description="Set the suggestion inbox channel.")
    @commands.has_guild_permissions(manage_guild=True)
    async def set_suggestions(self, ctx: commands.Context, channel: discord.TextChannel):
        permissions = channel.permissions_for(ctx.guild.me)
        required = (permissions.view_channel and permissions.send_messages
                    and permissions.embed_links and permissions.add_reactions)
        if not required:
            return await ctx.reply("❌ I need View Channel, Send Messages, Embed Links and Add Reactions in that channel.")
        self.bot.settings(ctx.guild.id)["suggestion_channel"] = channel.id
        self.bot.store.save()
        await ctx.reply(f"✅ Suggestion inbox set to {channel.mention}.")

    @suggestions.command(name="disable", description="Disable the suggestion inbox.")
    @commands.has_guild_permissions(manage_guild=True)
    async def disable_suggestions(self, ctx: commands.Context):
        self.bot.settings(ctx.guild.id)["suggestion_channel"] = None
        self.bot.store.save()
        await ctx.reply("✅ Suggestion inbox disabled. Existing suggestions were kept.")


async def setup(bot):
    await bot.add_cog(Community(bot))
