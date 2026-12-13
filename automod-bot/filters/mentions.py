"""Mass mention detection, including everyone/here mentions."""
import discord
from .base import BaseFilter,Finding
class MentionFilter(BaseFilter):
    key="mentions";name="Anti mass mention";description="Detects messages with too many mentions."
    async def detect(self,message,settings,words=None):
        count=len(message.mentions)+len(message.role_mentions)+(2 if message.mention_everyone else 0)
        threshold=max(1,int(settings.get("threshold",5)))
        return Finding(float(settings.get("heat",20)),f"{count} mention targets") if count>threshold else None
