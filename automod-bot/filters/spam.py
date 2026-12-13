"""Rapid-message and similar-message detection."""
from __future__ import annotations
import time
from collections import defaultdict,deque
from difflib import SequenceMatcher
from config import MAX_TRACKED_MESSAGES
from .base import BaseFilter,Finding
class SpamFilter(BaseFilter):
    key="spam";name="Anti spam";description="Detects rapid messages from a user."
    def __init__(self):self.messages=defaultdict(deque)
    async def detect(self,message,settings,words=None):
        now=time.monotonic();key=(message.guild.id,message.author.id);queue=self.messages[key]
        window=max(1,float(settings.get("window",5)));threshold=max(2,int(settings.get("threshold",6)))
        while queue and now-queue[0]>window:queue.popleft()
        queue.append(now)
        while len(queue)>MAX_TRACKED_MESSAGES:queue.popleft()
        return Finding(float(settings.get("heat",15)),f"{len(queue)} messages in {window:g}s") if len(queue)>=threshold else None
    def prune(self,now:float|None=None):
        current=time.monotonic() if now is None else now
        for key,queue in list(self.messages.items()):
            while queue and current-queue[-1]>180:queue.popleft()
            if not queue:self.messages.pop(key,None)
class SimilarFilter(BaseFilter):
    key="similar";name="Similar message spam";description="Detects users sending very similar recent messages."
    def __init__(self):self.messages=defaultdict(deque)
    async def detect(self,message,settings,words=None):
        text=message.content.casefold().strip()
        if len(text)<8:return None
        key=(message.guild.id,message.author.id);now=time.monotonic();queue=self.messages[key]
        while queue and now-queue[0][0]>20:queue.popleft()
        similar=sum(SequenceMatcher(None,text,old).ratio()>=0.88 for _,old in queue)
        queue.append((now,text))
        while len(queue)>MAX_TRACKED_MESSAGES:queue.popleft()
        threshold=max(2,int(settings.get("threshold",3)))
        return Finding(float(settings.get("heat",22)),f"{similar+1} similar messages") if similar+1>=threshold else None
    def prune(self,now:float|None=None):
        current=time.monotonic() if now is None else now
        for key,queue in list(self.messages.items()):
            while queue and current-queue[-1][0]>180:queue.popleft()
            if not queue:self.messages.pop(key,None)
