"""In-memory heat accounting with lazy decay and stale-user pruning."""
from __future__ import annotations
import time
from collections import defaultdict
from config import HEAT_DECAY_AMOUNT,HEAT_DECAY_SECONDS,MAX_HEAT
class HeatTracker:
    def __init__(self):
        self._heat:dict[tuple[int,int],float]=defaultdict(float);self._updated:dict[tuple[int,int],float]={}
    def _decay(self,key,now):
        previous=self._updated.get(key,now);ticks=max(0,int((now-previous)/HEAT_DECAY_SECONDS))
        if ticks:self._heat[key]=max(0.0,self._heat[key]-ticks*HEAT_DECAY_AMOUNT);self._updated[key]=previous+ticks*HEAT_DECAY_SECONDS
    def add(self,guild_id:int,user_id:int,amount:float,now:float|None=None)->tuple[float,bool]:
        current=time.monotonic() if now is None else now;key=(guild_id,user_id);self._decay(key,current)
        self._heat[key]=min(MAX_HEAT,self._heat[key]+max(0.0,amount));self._updated[key]=current
        reached=self._heat[key]>=MAX_HEAT
        if reached:self._heat[key]=0.0
        return round(self._heat[key],3),reached
    def get(self,guild_id:int,user_id:int,now:float|None=None)->float:
        current=time.monotonic() if now is None else now;key=(guild_id,user_id);self._decay(key,current);return round(self._heat[key],3)
    def reset(self,guild_id:int,user_id:int):
        key=(guild_id,user_id);self._heat.pop(key,None);self._updated.pop(key,None)
    def prune(self,now:float|None=None):
        current=time.monotonic() if now is None else now
        for key,updated in list(self._updated.items()):
            self._decay(key,current)
            if self._heat.get(key,0)<=0 and current-self._updated.get(key,updated)>3600:
                self._heat.pop(key,None);self._updated.pop(key,None)
    def clear_guild(self,guild_id:int):
        for key in [key for key in self._heat if key[0]==guild_id]:self.reset(*key)
    def clear(self):self._heat.clear();self._updated.clear()
