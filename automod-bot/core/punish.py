"""Permission-checked moderation actions and repeat-offender auto mute."""
from __future__ import annotations
import time
from collections import defaultdict,deque
from datetime import timedelta
import discord
from config import AUTO_MUTE_STEPS
from core.utils import can_moderate,parse_duration
class Punisher:
    def __init__(self):self.offenses:dict[tuple[int,int],deque[float]]=defaultdict(deque)
    async def apply(self,guild:discord.Guild,target:discord.Member,action:str,mute_duration:str="10m",reason:str="Automod rule triggered")->tuple[bool,str]:
        me=guild.me
        if me is None:return False,"I could not resolve my server member."
        allowed,error=can_moderate(guild,target,me)
        if not allowed:return False,error
        try:
            if action in ("mute","auto_mute"):
                if not me.guild_permissions.moderate_members:return False,"I need the Moderate Members permission."
                seconds=parse_duration(mute_duration) if action=="mute" else self._next_auto_mute(guild.id,target.id)
                if seconds is None:return False,"The configured mute duration is invalid."
                await target.timeout(discord.utils.utcnow()+timedelta(seconds=seconds),reason=reason[:480]);return True,f"Timeout ({seconds}s)"
            if action=="kick":
                if not me.guild_permissions.kick_members:return False,"I need the Kick Members permission."
                await target.kick(reason=reason[:480]);return True,"Kick"
            if action=="ban":
                if not me.guild_permissions.ban_members:return False,"I need the Ban Members permission."
                await target.ban(reason=reason[:480],delete_message_seconds=0);return True,"Ban"
            return False,"Unknown punishment type."
        except discord.Forbidden:return False,"Discord denied the action; check permissions and role hierarchy."
        except discord.HTTPException as exc:return False,f"Discord API error ({exc.status})."
    def _next_auto_mute(self,guild_id:int,user_id:int)->int:
        key=(guild_id,user_id);now=time.monotonic();queue=self.offenses[key]
        while queue and now-queue[0]>7*86400:queue.popleft()
        queue.append(now);return AUTO_MUTE_STEPS[min(len(queue),len(AUTO_MUTE_STEPS))-1][1]
    def prune(self,now:float|None=None):
        current=time.monotonic() if now is None else now
        for key,queue in list(self.offenses.items()):
            while queue and current-queue[0]>7*86400:queue.popleft()
            if not queue:self.offenses.pop(key,None)
    def clear_guild(self,guild_id:int):
        for key in [k for k in self.offenses if k[0]==guild_id]:self.offenses.pop(key,None)
