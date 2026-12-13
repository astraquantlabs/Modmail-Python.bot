"""Automod commands and message enforcement."""
from __future__ import annotations
import time
import discord
from discord.ext import commands,tasks
from config import OWNER_ID,WARNING_DELETE_SECONDS
from core.logger import log_event
from core.utils import base_embed
from filters import FILTERS,FILTER_NAMES
from ui.help_view import HelpView,help_embed
from ui.setup_view import SetupView,setup_embed
from ui.settings_view import SettingsView,settings_embed
class AutomodCog(commands.Cog):
    def __init__(self,bot):
        self.bot=bot;self.notice_times={};self.cleanup.start()
    def cog_unload(self):self.cleanup.cancel()
    @tasks.loop(minutes=10)
    async def cleanup(self):
        now=time.monotonic()
        self.bot.heat.prune(now);self.bot.punisher.prune(now)
        for detector in FILTERS.values():
            if hasattr(detector,"prune"):detector.prune(now)
        for key,last in list(self.notice_times.items()):
            if now-last>60:self.notice_times.pop(key,None)
    def bypassed(self,message,config):
        member=message.author
        if member.id==OWNER_ID or member.guild_permissions.manage_guild or member.guild_permissions.administrator:return True
        whitelist=config.get("whitelist",{})
        if member.id in whitelist.get("users",[]) or message.channel.id in whitelist.get("channels",[]) or getattr(message.channel,"parent_id",None) in whitelist.get("channels",[]):return True
        return bool({r.id for r in member.roles}.intersection(whitelist.get("roles",[])))
    async def process_message(self,message,edited=False):
        if not message.guild or message.author.bot or not isinstance(message.author,discord.Member):return
        config=await self.bot.db.get_config(message.guild.id)
        if not config.get("enabled") or self.bypassed(message,config):return
        words=await self.bot.db.list_words(message.guild.id) if config.get("filters",{}).get("blacklist",{}).get("enabled") else []
        for key,filter_obj in FILTERS.items():
            options=config.get("filters",{}).get(key,{})
            if not options.get("enabled") or (edited and key in ("spam","similar")):continue
            if key=="image_mod" and not await self.bot.db.is_premium(message.guild.id):continue
            scoped=config.get("whitelist",{}).get("per_filter",{}).get(key,{})
            if message.author.id in scoped.get("users",[]) or message.channel.id in scoped.get("channels",[]) or getattr(message.channel,"parent_id",None) in scoped.get("channels",[]):continue
            if {r.id for r in message.author.roles}.intersection(scoped.get("roles",[])):continue
            try:finding=await filter_obj.detect(message,options,words)
            except Exception:
                self.bot.logger.exception("Filter %s failed in guild %s",key,message.guild.id);continue
            if finding is None:continue
            try:await message.delete()
            except discord.NotFound:return
            except (discord.Forbidden,discord.HTTPException) as exc:
                self.bot.logger.warning("Could not delete automod message %s: %s",message.id,exc);return
            heat,reached=self.bot.heat.add(message.guild.id,message.author.id,finding.heat)
            punishment="Heat added; no punishment threshold reached"
            if reached:
                ok,result=await self.bot.punisher.apply(message.guild,message.author,options.get("punishment","auto_mute"),options.get("duration",config.get("mute_duration","10m")),f"Automod: {filter_obj.name}")
                punishment=result if ok else f"Punishment failed: {result}"
            await log_event(message.guild,config,message.author,filter_obj.name,finding.heat,punishment,message.content,message.jump_url)
            now=time.monotonic();key2=(message.guild.id,message.author.id)
            if now-self.notice_times.get(key2,0)>=5:
                self.notice_times[key2]=now
                text=f"{message.author.mention}, your message was removed by {filter_obj.name}."
                if reached:text+=f" Action: {punishment}."
                try:await message.channel.send(text,delete_after=WARNING_DELETE_SECONDS,allowed_mentions=discord.AllowedMentions(users=True))
                except (discord.Forbidden,discord.HTTPException):pass
            return
    @commands.Cog.listener()
    async def on_message(self,message):await self.process_message(message)
    @commands.Cog.listener()
    async def on_message_edit(self,before,after):
        if before.content!=after.content or before.attachments!=after.attachments:await self.process_message(after,edited=True)
    @commands.hybrid_group(name="automod",invoke_without_command=True)
    @commands.guild_only()
    @commands.has_guild_permissions(manage_guild=True)
    async def automod(self,ctx):
        view=HelpView();await ctx.send(embed=help_embed(0),view=view,ephemeral=ctx.interaction is not None)
    @automod.command(name="enable")
    async def enable(self,ctx):
        config=await self.bot.db.get_config(ctx.guild.id)
        await ctx.send(embed=setup_embed(config),view=SetupView(self.bot,config),ephemeral=ctx.interaction is not None)
    @automod.command(name="disable")
    async def disable(self,ctx):
        config=await self.bot.db.get_config(ctx.guild.id)
        for item in config["filters"].values():item["enabled"]=False
        config["enabled"]=False;await self.bot.db.save_config(ctx.guild.id,config)
        await ctx.send(embed=base_embed("Automod disabled","All filters are now disabled."),ephemeral=ctx.interaction is not None)
    @automod.command(name="settings")
    async def settings(self,ctx):
        config=await self.bot.db.get_config(ctx.guild.id)
        await ctx.send(embed=settings_embed(config),view=SettingsView(self.bot,ctx.guild.id,"spam",config["filters"]["spam"].get("punishment","auto_mute")),ephemeral=ctx.interaction is not None)
    @automod.command(name="whitelist")
    async def whitelist(self,ctx,action:str,kind:str,target:str,filter_key:str="global"):
        action=action.lower();kind=kind.lower()
        if action not in ("add","remove") or kind not in ("user","role","channel"):
            await ctx.send("Usage: automod whitelist <add|remove> <user|role|channel> <ID> [filter_key]",ephemeral=ctx.interaction is not None);return
        try:target_id=int(target.strip("<@#!&>"))
        except ValueError:
            await ctx.send("Target must be a valid Discord ID or mention.",ephemeral=ctx.interaction is not None);return
        if filter_key!="global" and filter_key not in FILTERS:
            await ctx.send("Unknown filter key.",ephemeral=ctx.interaction is not None);return
        config=await self.bot.db.get_config(ctx.guild.id)
        section=config["whitelist"] if filter_key=="global" else config["whitelist"]["per_filter"].setdefault(filter_key,{"users":[],"roles":[],"channels":[]})
        list_key={"user":"users","role":"roles","channel":"channels"}[kind];items=section.setdefault(list_key,[])
        if action=="add" and target_id not in items:items.append(target_id)
        if action=="remove" and target_id in items:items.remove(target_id)
        await self.bot.db.save_config(ctx.guild.id,config)
        await ctx.send(f"Whitelist updated: {action} {kind} {target_id} ({filter_key}).",ephemeral=ctx.interaction is not None)
    @automod.command(name="wlshow")
    async def wlshow(self,ctx):
        config=await self.bot.db.get_config(ctx.guild.id);wl=config["whitelist"]
        lines=[f"**{label}:** "+(", ".join(map(str,wl.get(key,[]))) or "None") for key,label in (("users","Users"),("roles","Roles"),("channels","Channels"))]
        for filter_name,entries in wl.get("per_filter",{}).items():lines.append(f"**{filter_name}:** {entries}")
        await ctx.send(embed=base_embed("Automod Whitelist","\n".join(lines)),ephemeral=ctx.interaction is not None)
    @automod.command(name="logging")
    async def logging(self,ctx,channel:discord.TextChannel|None=None):
        config=await self.bot.db.get_config(ctx.guild.id);config["log_channel_id"]=channel.id if channel else None
        await self.bot.db.save_config(ctx.guild.id,config)
        await ctx.send("Automod logging updated.",ephemeral=ctx.interaction is not None)
    @automod.command(name="allowdomain",help="Add or remove a domain allowed by Anti link.")
    async def allowdomain(self,ctx,action:str,domain:str):
        import re
        action=action.lower();domain=domain.lower().strip().rstrip(".")
        if action not in ("add","remove") or not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}",domain):
            await ctx.send("Usage: automod allowdomain <add|remove> example.com",ephemeral=ctx.interaction is not None);return
        config=await self.bot.db.get_config(ctx.guild.id);allowed=config["filters"]["links"].setdefault("allowed_domains",[])
        if action=="add" and domain not in allowed:allowed.append(domain)
        elif action=="remove" and domain in allowed:allowed.remove(domain)
        await self.bot.db.save_config(ctx.guild.id,config)
        await ctx.send(f"Allowed-domain list updated ({action} {domain}).",ephemeral=ctx.interaction is not None)
    @automod.command(name="manage")
    async def manage(self,ctx,filter_key:str,enabled:bool|None=None):
        if filter_key not in FILTERS:
            await ctx.send("Valid filters: "+", ".join(FILTERS),ephemeral=ctx.interaction is not None);return
        config=await self.bot.db.get_config(ctx.guild.id);item=config["filters"][filter_key]
        if enabled is not None:
            if filter_key=="image_mod" and enabled and not await self.bot.db.is_premium(ctx.guild.id):
                await ctx.send("Image Moderation is premium-only.",ephemeral=ctx.interaction is not None);return
            item["enabled"]=enabled;config["enabled"]=any(v.get("enabled") for v in config["filters"].values())
            await self.bot.db.save_config(ctx.guild.id,config)
        await ctx.send(embed=base_embed(FILTER_NAMES[filter_key],f"Enabled: {item['enabled']}\nPunishment: {item['punishment']}\nHeat: {item['heat']:g}"),ephemeral=ctx.interaction is not None)
    @automod.command(name="reset")
    async def reset(self,ctx):
        from ui.modals import ConfirmResetView
        await ctx.send(embed=base_embed("Confirm automod reset","This disables all filters and resets all settings."),view=ConfirmResetView(self.bot),ephemeral=ctx.interaction is not None)
    @commands.hybrid_command(name="ping")
    @commands.guild_only()
    @commands.has_guild_permissions(manage_guild=True)
    async def ping(self,ctx):await ctx.send(embed=base_embed("Pong",f"Gateway latency: {self.bot.latency*1000:.0f} ms"),ephemeral=ctx.interaction is not None)
    @commands.hybrid_command(name="status")
    @commands.guild_only()
    @commands.has_guild_permissions(manage_guild=True)
    async def status(self,ctx):
        config=await self.bot.db.get_config(ctx.guild.id);enabled=sum(1 for v in config["filters"].values() if v.get("enabled"))
        await ctx.send(embed=base_embed("Automod Status",f"Global enabled: {config['enabled']}\nActive filters: {enabled}/{len(FILTERS)}\nPremium image moderation: {await self.bot.db.is_premium(ctx.guild.id)}"),ephemeral=ctx.interaction is not None)
async def setup(bot):await bot.add_cog(AutomodCog(bot))
