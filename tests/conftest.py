import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# orchestrator/app.py imports its sibling answer_contract.py (both are copied to /app in the image).
sys.path.insert(0, str(ROOT / "orchestrator"))
sys.path.insert(0, str(ROOT / "training"))
