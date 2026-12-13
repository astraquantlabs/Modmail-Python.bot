"""Excessive uppercase detection."""
import discord
from .base import BaseFilter,Finding
class CapsFilter(BaseFilter):
    key="caps";name="Anti caps";description="Detects messages with excessive capital letters."
    async def detect(self,message:discord.Message,settings,words=None):
        letters=[c for c in message.content if c.isalpha()]
        minimum=max(1,int(settings.get("min_length",12)));ratio=max(0.1,min(1.0,float(settings.get("ratio",0.75))))
        upper=sum(c.isupper() for c in letters)
        if len(letters)>=minimum and upper/len(letters)>=ratio:
            return Finding(upper*float(settings.get("heat",0.12)),f"{upper} uppercase letters in {len(letters)} letters")
        return None
