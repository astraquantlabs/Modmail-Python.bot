"""Environment configuration and safe automod defaults."""
from __future__ import annotations
import os
from pathlib import Path
from dotenv import load_dotenv
ROOT=Path(__file__).resolve().parent
load_dotenv(ROOT/".env")
TOKEN=os.getenv("DISCORD_TOKEN","").strip()
OWNER_ID=int(os.getenv("OWNER_ID","0") or 0)
PREFIX=os.getenv("BOT_PREFIX","!").strip() or "!"
BOT_NAME=os.getenv("BOT_NAME","ZEON-style Automod").strip()[:80]
DATABASE_PATH=Path(os.getenv("DATABASE_PATH",str(ROOT/"data"/"automod.sqlite3")))
HEAT_DECAY_AMOUNT=max(0.0,float(os.getenv("HEAT_DECAY_AMOUNT","1")))
HEAT_DECAY_SECONDS=max(0.25,float(os.getenv("HEAT_DECAY_SECONDS","3")))
WARNING_DELETE_SECONDS=max(1,int(os.getenv("WARNING_DELETE_SECONDS","5")))
MAX_HEAT=100.0
AUTO_MUTE_STEPS=((1,300),(2,900),(3,3600),(4,21600),(5,86400))
SPAM_WINDOW_SECONDS=5.0
SIMILAR_WINDOW_SECONDS=20.0
MAX_TRACKED_MESSAGES=12
DEFAULTS={"enabled":False,"filters":{},"whitelist":{"users":[],"roles":[],"channels":[],"per_filter":{}},"log_channel_id":None,"mute_duration":"10m","options":{}}
FILTER_DEFAULTS={
"spam":{"enabled":False,"punishment":"auto_mute","heat":15.0,"threshold":6,"window":5},
"caps":{"enabled":False,"punishment":"auto_mute","heat":0.12,"min_length":12,"ratio":0.75},
"links":{"enabled":False,"punishment":"auto_mute","heat":100.0,"allowed_domains":[]},
"invites":{"enabled":False,"punishment":"auto_mute","heat":100.0},
"mentions":{"enabled":False,"punishment":"auto_mute","heat":20.0,"threshold":5},
"emoji":{"enabled":False,"punishment":"auto_mute","heat":12.0,"threshold":12},
"nsfw_link":{"enabled":False,"punishment":"auto_mute","heat":100.0},
"attachments":{"enabled":False,"punishment":"auto_mute","heat":20.0,"threshold":5},
"zalgo":{"enabled":False,"punishment":"auto_mute","heat":1.5,"threshold":8},
"similar":{"enabled":False,"punishment":"auto_mute","heat":22.0,"threshold":3},
"characters":{"enabled":False,"punishment":"auto_mute","heat":0.08,"limit":1500},
"newlines":{"enabled":False,"punishment":"auto_mute","heat":5.0,"threshold":12},
"blacklist":{"enabled":False,"punishment":"auto_mute","heat":100.0},
"image_mod":{"enabled":False,"punishment":"auto_mute","heat":100.0}}
