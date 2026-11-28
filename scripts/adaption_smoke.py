# /// script
# requires-python = ">=3.10"
# dependencies = ["adaption>=0.16.0", "python-dotenv"]
# ///
"""Adaption の疎通確認（読み取りのみ・クレジットを使わない）。

    uv run scripts/adaption_smoke.py
"""

from adaption import Adaption
from dotenv import load_dotenv

load_dotenv()
client = Adaption()

models = client.autoscientist.list_models().models
print(f"AutoScientist models ({len(models)}):")
for m in models:
    print(f"  - {m.id}")
