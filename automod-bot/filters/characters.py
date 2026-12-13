"""Character length and newline flood filters."""
import discord
from .base import BaseFilter,Finding
class CharacterFilter(BaseFilter):
    key="characters";name="Character limit spam";description="Detects messages that exceed a character limit."
    async def detect(self,message,settings,words=None):
        limit=max(1,int(settings.get("limit",1500)));extra=max(0,len(message.content)-limit)
        return Finding(extra*float(settings.get("heat",0.08)),f"{extra} characters over the {limit} character limit") if extra else None
class NewlineFilter(BaseFilter):
    key="newlines";name="New line spam";description="Detects messages with excessive new lines."
    async def detect(self,message,settings,words=None):
        count=message.content.count("\n");threshold=max(0,int(settings.get("threshold",12)))
        return Finding(float(settings.get("heat",5)),f"{count} new lines") if count>threshold else None
