"""Combining-mark flood detection."""
import unicodedata
import discord
from .base import BaseFilter,Finding
class ZalgoFilter(BaseFilter):
    key="zalgo";name="Anti zalgo";description="Detects messages with excessive combining characters."
    async def detect(self,message,settings,words=None):
        marks=sum(1 for c in message.content if unicodedata.category(c) in ("Mn","Mc","Me"))
        threshold=max(1,int(settings.get("threshold",8)))
        return Finding(marks*float(settings.get("heat",1.5)),f"{marks} combining characters") if marks>threshold else None
