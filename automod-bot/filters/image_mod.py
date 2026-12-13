"""Premium-only image moderation adapter. Supply a local async classifier to enable detection."""
from __future__ import annotations
from collections.abc import Awaitable,Callable
import discord
from .base import BaseFilter,Finding
ImageDetector=Callable[[discord.Attachment],Awaitable[bool|None]]
async def default_image_detector(attachment:discord.Attachment)->bool|None:
    """No classifier is bundled; None means unsupported/unknown, never a fabricated detection."""
    return None
class ImageModerationFilter(BaseFilter):
    key="image_mod";name="Image Moderation";description="Detects unsafe or scam images using an optional local classifier."
    def __init__(self,detector:ImageDetector=default_image_detector):self.detector=detector
    async def detect(self,message,settings,words=None):
        for attachment in message.attachments:
            if not (attachment.content_type or "").startswith("image/"):continue
            try:flagged=await self.detector(attachment)
            except Exception:continue
            if flagged is True:return Finding(float(settings.get("heat",100)),"Local image classifier flagged an attachment")
        return None
