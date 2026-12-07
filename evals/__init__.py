"""ShopAssist evaluation set, scorer and runner: `uv run --project backend python -m evals.run`.

The backend is not an installable package (uv `package = false`), so put backend/ on the
import path once here; every module in this package can then `import app`.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))
