"""Unicode and obfuscation-resistant blacklist matching with wildcard support."""
from __future__ import annotations
import fnmatch,re,unicodedata
import discord
from .base import BaseFilter,Finding
LEET=str.maketrans({"0":"o","1":"i","3":"e","4":"a","5":"s","7":"t","@":"a","$":"s"})
def normalize_text(value:str)->str:
    value=unicodedata.normalize("NFKC",value).casefold().translate(LEET)
    value="".join(c for c in value if not unicodedata.combining(c))
    value=re.sub(r"(.)\1{2,}",r"\1\1",value)
    return "".join(c for c in value if c.isalnum() or c in "*?")
class BlacklistFilter(BaseFilter):
    key="blacklist";name="Blacklist word";description="Detects blacklisted words, including common obfuscation."
    async def detect(self,message,settings,words=None):
        if not words:return None
        normalized=normalize_text(message.content)
        for word in words:
            pattern=normalize_text(word)
            if not pattern:continue
            if fnmatch.fnmatchcase(normalized,"*"+pattern+"*"):
                return Finding(float(settings.get("heat",100)),f"Matched blacklist entry: {word[:60]}")
        return None
