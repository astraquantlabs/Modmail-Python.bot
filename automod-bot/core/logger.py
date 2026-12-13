"""Moderation audit embeds delivered to a configured guild log channel."""
from __future__ import annotations
import discord
from core.utils import base_embed
async def log_event(guild:discord.Guild,config:dict,member:discord.Member,filter_name:str,heat:float,punishment:str,content:str,jump_url:str)->None:
    channel_id=config.get("log_channel_id")
    if not channel_id:return
    try:channel_id=int(channel_id)
    except (TypeError,ValueError):return
    channel=guild.get_channel(channel_id)
    if channel is None:
        try:channel=await guild.fetch_channel(channel_id)
        except (discord.NotFound,discord.Forbidden,discord.HTTPException,ValueError):return
    if not isinstance(channel,(discord.TextChannel,discord.Thread)):return
    embed=base_embed(f"Automod • {filter_name}",color=0xE67E22)
    embed.add_field(name="Member",value=f"{member.mention} (ID {member.id})",inline=True)
    embed.add_field(name="Heat",value=f"{heat:g}",inline=True)
    embed.add_field(name="Punishment",value=punishment[:100],inline=True)
    embed.add_field(name="Message",value=(content[:1000] or "[No text content]").replace(chr(96)*3,"'''"),inline=False)
    if jump_url:embed.add_field(name="Message link",value=f"[Jump to message]({jump_url})",inline=False)
    try:await channel.send(embed=embed,allowed_mentions=discord.AllowedMentions.none())
    except (discord.Forbidden,discord.HTTPException):return
