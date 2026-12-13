"""Async SQLite persistence with hot in-memory caches."""
from __future__ import annotations
import asyncio,copy,json
from pathlib import Path
from typing import Any
import aiosqlite
from config import DEFAULTS,FILTER_DEFAULTS
class Database:
    def __init__(self,path:Path):
        self.path=path;self.cache:dict[int,dict[str,Any]]={};self.word_cache:dict[int,list[str]]={};self.premium_cache:dict[int,bool]={};self._write_lock=asyncio.Lock();self.connection:aiosqlite.Connection|None=None
    async def initialize(self):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        self.connection=await aiosqlite.connect(self.path);self.connection.row_factory=aiosqlite.Row
        await self.connection.execute("PRAGMA journal_mode=WAL");await self.connection.execute("PRAGMA synchronous=NORMAL")
        await self.connection.executescript("""
        CREATE TABLE IF NOT EXISTS guild_config(guild_id INTEGER PRIMARY KEY,config_json TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS blacklist_words(guild_id INTEGER NOT NULL,word TEXT NOT NULL,PRIMARY KEY(guild_id,word));
        CREATE TABLE IF NOT EXISTS premium_servers(guild_id INTEGER PRIMARY KEY,enabled INTEGER NOT NULL DEFAULT 0);
        """);await self.connection.commit()
    async def close(self):
        if self.connection is not None:await self.connection.close();self.connection=None
    def _defaults(self):
        result=copy.deepcopy(DEFAULTS);result["filters"]=copy.deepcopy(FILTER_DEFAULTS);return result
    async def get_config(self,guild_id:int)->dict[str,Any]:
        if guild_id in self.cache:return copy.deepcopy(self.cache[guild_id])
        if self.connection is None:raise RuntimeError("Database is not initialized")
        cur=await self.connection.execute("SELECT config_json FROM guild_config WHERE guild_id=?",(guild_id,));row=await cur.fetchone();config=self._defaults()
        if row:
            try:
                stored=json.loads(row["config_json"])
                if isinstance(stored,dict):
                    config.update(stored);merged=copy.deepcopy(FILTER_DEFAULTS)
                    for key,value in stored.get("filters",{}).items():
                        if key in merged and isinstance(value,dict):merged[key].update(value)
                    config["filters"]=merged
            except (ValueError,TypeError,AttributeError):pass
        self.cache[guild_id]=copy.deepcopy(config);return copy.deepcopy(config)
    async def save_config(self,guild_id:int,config:dict[str,Any]):
        if self.connection is None:raise RuntimeError("Database is not initialized")
        payload=json.dumps(config,separators=(",",":"),ensure_ascii=False)
        async with self._write_lock:
            await self.connection.execute("INSERT INTO guild_config VALUES(?,?) ON CONFLICT(guild_id) DO UPDATE SET config_json=excluded.config_json",(guild_id,payload))
            await self.connection.commit();self.cache[guild_id]=copy.deepcopy(config)
    async def update_config(self,guild_id:int,mutator):
        value=await self.get_config(guild_id);mutator(value);await self.save_config(guild_id,value);return value
    async def list_words(self,guild_id:int)->list[str]:
        if guild_id in self.word_cache:return list(self.word_cache[guild_id])
        if self.connection is None:raise RuntimeError("Database is not initialized")
        cur=await self.connection.execute("SELECT word FROM blacklist_words WHERE guild_id=? ORDER BY word COLLATE NOCASE",(guild_id,))
        self.word_cache[guild_id]=[row["word"] for row in await cur.fetchall()]
        return list(self.word_cache[guild_id])
    async def add_words(self,guild_id:int,words:list[str])->int:
        if self.connection is None:raise RuntimeError("Database is not initialized")
        await self.list_words(guild_id)
        clean=sorted({word.strip()[:80] for word in words if word.strip()})
        async with self._write_lock:
            before=self.connection.total_changes
            await self.connection.executemany("INSERT OR IGNORE INTO blacklist_words VALUES(?,?)",[(guild_id,word) for word in clean])
            await self.connection.commit()
            current=set(self.word_cache.get(guild_id,[]));current.update(clean);self.word_cache[guild_id]=sorted(current,key=str.casefold)
            return self.connection.total_changes-before
    async def remove_word(self,guild_id:int,word:str)->bool:
        if self.connection is None:raise RuntimeError("Database is not initialized")
        async with self._write_lock:
            cur=await self.connection.execute("DELETE FROM blacklist_words WHERE guild_id=? AND word=? COLLATE NOCASE",(guild_id,word.strip()))
            await self.connection.commit()
            if guild_id in self.word_cache:self.word_cache[guild_id]=[item for item in self.word_cache[guild_id] if item.casefold()!=word.strip().casefold()]
            return cur.rowcount>0
    async def reset_words(self,guild_id:int):
        if self.connection is None:raise RuntimeError("Database is not initialized")
        async with self._write_lock:
            await self.connection.execute("DELETE FROM blacklist_words WHERE guild_id=?",(guild_id,));await self.connection.commit();self.word_cache[guild_id]=[]
    async def is_premium(self,guild_id:int)->bool:
        if guild_id in self.premium_cache:return self.premium_cache[guild_id]
        if self.connection is None:raise RuntimeError("Database is not initialized")
        cur=await self.connection.execute("SELECT enabled FROM premium_servers WHERE guild_id=?",(guild_id,));row=await cur.fetchone()
        self.premium_cache[guild_id]=bool(row and row["enabled"]);return self.premium_cache[guild_id]
    async def set_premium(self,guild_id:int,enabled:bool):
        if self.connection is None:raise RuntimeError("Database is not initialized")
        async with self._write_lock:
            await self.connection.execute("INSERT INTO premium_servers VALUES(?,?) ON CONFLICT(guild_id) DO UPDATE SET enabled=excluded.enabled",(guild_id,int(enabled)))
            await self.connection.commit();self.premium_cache[guild_id]=enabled
