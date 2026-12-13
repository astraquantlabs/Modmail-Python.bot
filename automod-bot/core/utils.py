"""Shared duration, permission, pagination and embed helpers."""
from __future__ import annotations
import re
import discord
DURATION_RE=re.compile(r"^([1-9]\d{0,5})(s|m|h|d)$",re.I)
def parse_duration(value:str)->int|None:
    match=DURATION_RE.fullmatch(value.strip())
    if not match:return None
    amount,unit=int(match.group(1)),match.group(2).lower();seconds=amount*{"s":1,"m":60,"h":3600,"d":86400}[unit]
    return seconds if 1<=seconds<=28*86400 else None
def duration_text(seconds:int)->str:
    for unit,size in (("d",86400),("h",3600),("m",60)):
        if seconds>=size and seconds%size==0:return f"{seconds//size}{unit}"
    return f"{seconds}s"
def can_moderate(guild:discord.Guild,target:discord.Member,bot_member:discord.Member)->tuple[bool,str]:
    if target.id==guild.owner_id:return False,"The server owner cannot be moderated."
    if target.id==bot_member.id:return False,"I cannot moderate myself."
    if target.top_role>=bot_member.top_role:return False,"The member's highest role is above or equal to my highest role."
    return True,""
def base_embed(title:str,description:str="",color:int=0x5865F2)->discord.Embed:
    return discord.Embed(title=title[:256],description=description[:4096],color=color)
def split_pages(items:list[str],size:int=10)->list[list[str]]:
    return [items[i:i+size] for i in range(0,len(items),size)] or [[]]
def is_admin(member:discord.Member)->bool:
    return member.guild_permissions.administrator or member.guild_permissions.manage_guild
