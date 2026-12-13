"""Filter contract: implement detect; the cog owns enforcement and shared policy."""
from __future__ import annotations
from abc import ABC,abstractmethod
from dataclasses import dataclass
import discord
@dataclass(frozen=True)
class Finding:
    heat:float
    detail:str
class BaseFilter(ABC):
    key="base"
    name="Base filter"
    description="Detects a configured rule violation."
    @abstractmethod
    async def detect(self,message:discord.Message,settings:dict,words:list[str]|None=None)->Finding|None:
        raise NotImplementedError
