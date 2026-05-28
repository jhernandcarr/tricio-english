#!/usr/bin/env bash
# Arranca C1 Speaking Trainer en macOS / Linux con un solo comando.
set -euo pipefail
cd "$(dirname "$0")"

# Detecta un Python adecuado (>=3.10). Prefiere python3.12 si está disponible
# por compatibilidad con wheels de ML (faster-whisper, sentence-transformers).
pick_python() {
  for candidate in python3.12 python3.11 python3.10 python3 python; do
    if command -v "$candidate" >/dev/null 2>&1; then
      # Comprueba que sea >=3.10
      if "$candidate" -c 'import sys;exit(0 if sys.version_info>=(3,10) else 1)' >/dev/null 2>&1; then
        echo "$candidate"; return 0
      fi
    fi
  done
  return 1
}

PY=$(pick_python || true)
if [[ -z "${PY:-}" ]]; then
  echo "ERROR: necesito Python >= 3.10. Instálalo desde https://www.python.org/ y vuelve a probar." >&2
  exit 1
fi

exec "$PY" run.py "$@"
