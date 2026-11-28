"""Optional per-server starboard with persistent post tracking."""
from __future__ import annotations

import asyncio
import logging

import discord
from discord.ext import commands

from bot.services.starboard import make_description, should_publish

log = logging.getLogger(__name__)


class Starboard(commands.Cog, name="Starboard"):
    def __init__(self, bot):
        self.bot = bot
        # Serialise updates so simultaneous reaction gateway events cannot
        # create duplicate starboard posts for the same source message.
        self._update_lock = asyncio.Lock()

    def _settings(self, guild_id: int) -> dict:
        return self.bot.settings(guild_id)

    @commands.group(name="starboard", invoke_without_command=True,
                    description="Configure or view this server's starboard")
    @commands.guild_only()
    @commands.has_guild_permissions(manage_guild=True)
    async def starboard(self, ctx: commands.Context):
        settings = self._settings(ctx.guild.id)
        channel_id = settings.get("starboard_channel")
        channel = ctx.guild.get_channel(channel_id) if channel_id else None
        if channel is None:
            return await ctx.reply("Starboard is disabled. Use !starboard set #channel to enable it.")
        await ctx.reply(
            f"⭐ Starboard: {channel.mention}\n"
            f"Threshold: **{settings.get('starboard_threshold', 3)}** reactions\n"
            f"Emoji: {settings.get('starboard_emoji', '⭐')}"
        )

    @starboard.command(name="set", description="Set the starboard channel, threshold and emoji")
    @commands.guild_only()
    @commands.has_guild_permissions(manage_guild=True)
    async def set_starboard(self, ctx: commands.Context, channel: discord.TextChannel,
                            threshold: int = 3, emoji: str = "⭐"):
        if not 1 <= threshold <= 50:
            return await ctx.reply("Choose a threshold between 1 and 50.")
        try:
            parsed_emoji = await commands.PartialEmojiConverter().convert(ctx, emoji)
        except commands.BadArgument:
            return await ctx.reply("That doesn't look like a valid Unicode or custom emoji.")

        settings = self._settings(ctx.guild.id)
        settings["starboard_channel"] = channel.id
        settings["starboard_threshold"] = threshold
        settings["starboard_emoji"] = str(parsed_emoji)
        self.bot.store.save()
        await ctx.reply(
            f"Starboard enabled in {channel.mention} with {parsed_emoji} and a threshold of {threshold}."
        )

    @starboard.command(name="disable", aliases=["off"], description="Disable this server's starboard")
    @commands.guild_only()
    @commands.has_guild_permissions(manage_guild=True)
    async def disable_starboard(self, ctx: commands.Context):
        settings = self._settings(ctx.guild.id)
        settings["starboard_channel"] = None
        self.bot.store.save()
        await ctx.reply("Starboard disabled. Existing starboard posts were left untouched.")

    @commands.Cog.listener()
    async def on_raw_reaction_add(self, payload: discord.RawReactionActionEvent):
        if payload.member is not None and payload.member.bot:
            return
        await self._update(payload)

    @commands.Cog.listener()
    async def on_raw_reaction_remove(self, payload: discord.RawReactionActionEvent):
        await self._update(payload)

    async def _update(self, payload: discord.RawReactionActionEvent):
        if payload.guild_id is None:
            return
        guild = self.bot.get_guild(payload.guild_id)
        if guild is None:
            return

        async with self._update_lock:
            # Read configuration after acquiring the lock so a concurrent
            # disable/reconfigure command cannot leave this event with stale settings.
            settings = self._settings(guild.id)
            board_id = settings.get("starboard_channel")
            if not board_id or str(payload.emoji) != settings.get("starboard_emoji", "⭐"):
                return

            source_channel = guild.get_channel(payload.channel_id) or guild.get_thread(payload.channel_id)
            board_channel = guild.get_channel(board_id)
            if not isinstance(source_channel, (discord.TextChannel, discord.Thread)):
                return
            if not isinstance(board_channel, discord.TextChannel) or source_channel.id == board_channel.id:
                return

            try:
                source = await source_channel.fetch_message(payload.message_id)
            except (discord.NotFound, discord.Forbidden, discord.HTTPException):
                return
            if source.author.bot or source.webhook_id is not None:
                return

            reaction = next((r for r in source.reactions
                             if str(r.emoji) == settings.get("starboard_emoji", "⭐")), None)
            count = reaction.count if reaction else 0
            threshold = settings.get("starboard_threshold", 3)
            if not isinstance(threshold, int) or not should_publish(count, threshold):
                await self._remove_post(board_channel, settings, source.id)
                return

            embed = discord.Embed(
                description=make_description(source.content, source.jump_url),
                color=discord.Color.gold(),
                timestamp=source.created_at,
            )
            embed.set_author(name=str(source.author), icon_url=source.author.display_avatar.url)
            embed.set_footer(text=f"{settings.get('starboard_emoji', '⭐')} {count} • #{source_channel.name}")
            if source.attachments:
                urls = "\n".join(a.url for a in source.attachments[:5])
                embed.add_field(name="Attachments", value=urls[:1024], inline=False)
            if source.embeds and not source.content and not source.attachments:
                embed.add_field(name="Note", value="This message contains an embed.", inline=False)

            posts = settings.setdefault("starboard_posts", {})
            post_id = posts.get(str(source.id))
            if post_id:
                try:
                    post = await board_channel.fetch_message(int(post_id))
                except discord.NotFound:
                    posts.pop(str(source.id), None)
                    post = None
                except (discord.Forbidden, discord.HTTPException):
                    return
                if post is not None:
                    try:
                        await post.edit(embed=embed, allowed_mentions=discord.AllowedMentions.none())
                    except discord.HTTPException:
                        log.exception("could not update starboard post for message %s", source.id)
                    return

            try:
                post = await board_channel.send(embed=embed, allowed_mentions=discord.AllowedMentions.none())
            except discord.HTTPException:
                log.exception("could not publish message %s to starboard", source.id)
                return
            posts[str(source.id)] = post.id
            self.bot.store.save()

    async def _remove_post(self, board_channel: discord.TextChannel, settings: dict, source_id: int):
        posts = settings.setdefault("starboard_posts", {})
        post_id = posts.get(str(source_id))
        if not post_id:
            return
        try:
            post = await board_channel.fetch_message(int(post_id))
            await post.delete()
        except discord.NotFound:
            pass
        except (discord.Forbidden, discord.HTTPException):
            return
        posts.pop(str(source_id), None)
        self.bot.store.save()


async def setup(bot):
    await bot.add_cog(Starboard(bot))
