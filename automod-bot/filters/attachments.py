"""Attachment flood detection."""
import discord
from .base import BaseFilter,Finding
class AttachmentFilter(BaseFilter):
    key="attachments";name="Anti attachment spam";description="Detects messages with too many attachments."
    async def detect(self,message,settings,words=None):
        count=len(message.attachments);threshold=max(0,int(settings.get("threshold",5)))
        return Finding(float(settings.get("heat",20)),f"{count} attachments") if count>threshold else None
