"""Configuración de pytest: BD aislada por sesión de tests."""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

# Aseguramos que la raíz del repo está en sys.path para `import app`.
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Apuntamos pydantic-settings a un .env que no rompa, antes de importar config.
os.environ.setdefault("LLM_BASE_URL", "")
