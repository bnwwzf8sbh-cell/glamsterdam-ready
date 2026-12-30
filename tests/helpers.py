import sys
from pathlib import Path
sys.dont_write_bytecode = True
SUITE = Path(__file__).resolve().parent.parent
for p in (SUITE / "audit", SUITE / "api"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
