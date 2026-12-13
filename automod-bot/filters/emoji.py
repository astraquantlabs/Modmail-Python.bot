"""Unicode and custom emoji flood detection."""
import re
import discord
from .base import BaseFilter,Finding
CUSTOM=re.compile(r"<a?:[A-Za-z0-9_]{2,32}:\d{15,22}>")
class EmojiFilter(BaseFilter):
    key="emoji";name="Anti emoji spam";description="Detects messages with too many emojis."
    async def detect(self,message,settings,words=None):
        custom=len(CUSTOM.findall(message.content))
        unicode_count=sum(1 for c in message.content if ord(c)>=0x1F000)
        count=custom+unicode_count;threshold=max(1,int(settings.get("threshold",12)))
        return Finding(float(settings.get("heat",12)),f"{count} emoji tokens") if count>threshold else None
