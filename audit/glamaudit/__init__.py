"""glamaudit: Glamsterdam (Amsterdam fork) gas impact audit tooling."""
from pathlib import Path

PKG = Path(__file__).resolve().parent
SUITE = PKG.parent.parent
ACTIVATION_UNIX = 1800974423  # 26 Jan 2027 14:40:23 GMT (Besu 26.12.1, PR #12351)
__version__ = "0.1.0"
