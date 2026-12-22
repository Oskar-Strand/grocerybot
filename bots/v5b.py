"""V5b for ranked: v4 med terskelen T = 6,6 poeng per biltick (GB_V5_T). ai.py er uendret og spiller som v4.

  grocerybot ranked -- python3 -u bots/v5b.py
"""
import os
import runpy
import sys
from pathlib import Path

os.environ.setdefault("GB_V5_T", "6.6")
print(f"V5b: terskel T = {os.environ['GB_V5_T']} poeng per biltick", file=sys.stderr, flush=True)
runpy.run_path(str(Path(__file__).resolve().parent.parent / "ai.py"), run_name="__main__")
