"""Unauthorized URLs, Discord invites, and NSFW link detection."""
import re
from urllib.parse import urlparse
from .base import BaseFilter,Finding
URL_RE=re.compile(r"(?i)(?:https?://|www\.)[^\s<>]+|(?<![@\w])(?:[a-z0-9-]+\.)+[a-z]{2,}(?:/[^\s<>]*)?")
INVITE_RE=re.compile(r"(?i)(?:discord(?:app)?\.com/invite/|discord\.gg/)[\w-]+")
NSFW_DOMAINS={"pornhub.com","xvideos.com","xnxx.com","redtube.com","xhamster.com"}
NSFW_WORDS={"onlyfans","porn","hentai","xxx","nsfw"}
def _host(value:str)->str:
    try:return (urlparse(value if "://" in value else "https://"+value).hostname or "").lower().rstrip(".")
    except ValueError:return ""
class LinkFilter(BaseFilter):
    key="links";name="Anti link";description="Detects unauthorized links."
    async def detect(self,message,settings,words=None):
        allowed={str(x).lower().strip(".") for x in settings.get("allowed_domains",[]) if x}
        for url in URL_RE.findall(message.content):
            if INVITE_RE.search(url):continue
            host=_host(url)
            if host and not any(host==domain or host.endswith("."+domain) for domain in allowed):
                return Finding(float(settings.get("heat",100)),f"Unauthorized URL host: {host[:100]}")
        return None
class InviteFilter(BaseFilter):
    key="invites";name="Anti invites";description="Detects Discord server invites."
    async def detect(self,message,settings,words=None):
        match=INVITE_RE.search(message.content)
        return Finding(float(settings.get("heat",100)),"Discord invite detected") if match else None
class NsfwLinkFilter(BaseFilter):
    key="nsfw_link";name="Anti NSFW link";description="Detects NSFW domains and keywords."
    async def detect(self,message,settings,words=None):
        text=message.content.casefold()
        if any(word in text for word in NSFW_WORDS):return Finding(float(settings.get("heat",100)),"NSFW keyword detected")
        for url in URL_RE.findall(text):
            host=_host(url)
            if any(host==domain or host.endswith("."+domain) for domain in NSFW_DOMAINS):return Finding(float(settings.get("heat",100)),f"NSFW domain: {host}")
        return None
