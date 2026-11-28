import os
import sys
import tempfile
from pathlib import Path

os.environ["DATA_FILE"] = str(Path(tempfile.mkdtemp()) / "data.json")   # tests never touch real data
os.environ.pop("DISCORD_TOKEN", None)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
