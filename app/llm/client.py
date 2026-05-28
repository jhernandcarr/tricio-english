"""Wrapper de LLM local compatible con OpenAI /v1/chat/completions.

Incluye:
  - Autodetección de backend (LM Studio, Ollama, vLLM, MLX-LM) y prioridad a
    LLM_BASE_URL del .env.
  - Salida JSON estructurada con validación Pydantic y reintentos.
  - Límite de longitud y filtrado de tokens no latinos (sin tocar acentos ni ñ).
  - Estado consultable y selección manual de backend desde la API/UI.
"""
from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Optional, Type, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from ..config import settings

T = TypeVar("T", bound=BaseModel)

# Candidatos de backend en orden de preferencia. LLM_BASE_URL (env) va primero.
DEFAULT_CANDIDATES: list[tuple[str, str]] = [
    ("LM Studio", "http://localhost:1234/v1"),
    ("Ollama", "http://localhost:11434/v1"),
    ("vLLM", "http://localhost:8000/v1"),
    ("vLLM", "http://localhost:8001/v1"),
    ("MLX-LM", "http://localhost:8080/v1"),
]

# Puntuación tipográfica no-ASCII que SÍ queremos conservar.
_ALLOWED_PUNCT = set("“”‘’–—…•€·º»«")


def filter_non_latin(text: str) -> str:
    """Elimina caracteres no latinos accidentales (CJK, cirílico, emoji…)
    conservando inglés, acentos del español, la ñ/Ñ, dígitos y puntuación común.
    """
    out: list[str] = []
    for ch in text:
        code = ord(ch)
        if code < 0x250:  # Basic Latin + Latin-1 + Latin Extended-A/B
            out.append(ch)
        elif ch in _ALLOWED_PUNCT or ch.isspace():
            out.append(ch)
        else:
            # Conserva cualquier otra letra cuyo nombre Unicode sea "LATIN".
            try:
                if unicodedata.name(ch, "").startswith("LATIN"):
                    out.append(ch)
            except Exception:
                pass
            # Si no, se descarta (no añadimos nada).
    # Compactamos espacios sobrantes que deje el filtrado.
    return re.sub(r"[ \t]{2,}", " ", "".join(out))


def _extract_json(raw: str) -> Optional[dict]:
    """Intenta extraer el primer objeto JSON de una respuesta del modelo."""
    raw = raw.strip()
    # Quita vallas de código markdown si las hay.
    if raw.startswith("```"):
        raw = re.sub(r"^```[a-zA-Z]*\n?", "", raw)
        raw = re.sub(r"\n?```$", "", raw).strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass
    # Busca el primer bloque {...} balanceado.
    start = raw.find("{")
    if start == -1:
        return None
    depth = 0
    for i in range(start, len(raw)):
        if raw[i] == "{":
            depth += 1
        elif raw[i] == "}":
            depth -= 1
            if depth == 0:
                try:
                    return json.loads(raw[start : i + 1])
                except json.JSONDecodeError:
                    return None
    return None


@dataclass
class LLMState:
    available: bool = False
    backend: str = "demo"  # nombre del backend o "demo"
    base_url: str = ""
    model: str = ""
    models: list[str] = field(default_factory=list)
    detail: str = "Modo demostración (sin LLM): se genera contenido C1 de ejemplo."


class LLMClient:
    """Cliente perezoso: detecta el backend al primer uso y cachea el estado."""

    def __init__(self) -> None:
        self._state: Optional[LLMState] = None
        self._forced: Optional[tuple[str, str, str]] = None  # (backend, base_url, model)

    # ---- Detección / estado -------------------------------------------------

    def _candidates(self) -> list[tuple[str, str]]:
        cands: list[tuple[str, str]] = []
        if settings.llm_base_url:
            cands.append(("Personalizado (.env)", settings.llm_base_url.rstrip("/")))
        if self._forced:
            cands.insert(0, (self._forced[0], self._forced[1].rstrip("/")))
        return cands + DEFAULT_CANDIDATES

    def _probe(self, name: str, base_url: str) -> Optional[LLMState]:
        try:
            r = httpx.get(f"{base_url}/models", timeout=2.5,
                          headers=self._auth_headers())
            if r.status_code != 200:
                return None
            data = r.json()
            models = [m.get("id", "") for m in data.get("data", []) if m.get("id")]
        except Exception:
            return None
        model = settings.llm_model or (self._forced[2] if self._forced else "")
        if not model:
            model = models[0] if models else "local-model"
        return LLMState(
            available=True,
            backend=name,
            base_url=base_url,
            model=model,
            models=models,
            detail=f"Conectado a {name} · modelo {model}",
        )

    def detect(self, force: bool = False) -> LLMState:
        if self._state is not None and not force:
            return self._state
        for name, url in self._candidates():
            st = self._probe(name, url)
            if st:
                self._state = st
                return st
        self._state = LLMState()  # demo
        return self._state

    @property
    def state(self) -> LLMState:
        return self.detect()

    def select(self, backend: Optional[str] = None, base_url: Optional[str] = None,
               model: Optional[str] = None) -> LLMState:
        """Fuerza un backend/modelo y reintenta la detección."""
        if base_url:
            self._forced = (backend or "Personalizado", base_url, model or "")
        elif model and self._state and self._state.available:
            # Solo cambiar el modelo del backend actual.
            self._forced = (self._state.backend, self._state.base_url, model)
        return self.detect(force=True)

    def _auth_headers(self) -> dict:
        key = settings.llm_api_key
        return {"Authorization": f"Bearer {key}"} if key else {}

    # ---- Inferencia ---------------------------------------------------------

    def chat(self, system: str, user: str, max_tokens: Optional[int] = None,
             temperature: float = 0.6) -> str:
        st = self.detect()
        if not st.available:
            raise LLMUnavailable("No hay backend LLM disponible.")
        payload = {
            "model": st.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": temperature,
            "max_tokens": max_tokens or settings.llm_max_tokens,
        }
        r = httpx.post(
            f"{st.base_url}/chat/completions",
            json=payload,
            timeout=settings.llm_timeout_seconds,
            headers={"Content-Type": "application/json", **self._auth_headers()},
        )
        r.raise_for_status()
        content = r.json()["choices"][0]["message"]["content"]
        return filter_non_latin(content)

    def complete_json(self, system: str, user: str, schema: Type[T],
                      retries: int = 2, max_tokens: Optional[int] = None) -> T:
        """Pide JSON, lo valida con `schema` y reintenta si viene roto."""
        sys_json = (
            system
            + "\n\nResponde EXCLUSIVAMENTE con un único objeto JSON válido que "
            "cumpla el esquema pedido. Sin texto antes ni después, sin markdown. "
            "Escribe el contenido del estudiante en inglés natural de nivel C1."
        )
        last_err = ""
        for attempt in range(retries + 1):
            extra = "" if attempt == 0 else (
                f"\n\nTu respuesta anterior no era JSON válido ({last_err}). "
                "Devuelve SOLO el objeto JSON, bien formado."
            )
            raw = self.chat(sys_json, user + extra, max_tokens=max_tokens, temperature=0.5)
            obj = _extract_json(raw)
            if obj is None:
                last_err = "no se encontró JSON"
                continue
            try:
                return schema.model_validate(obj)
            except ValidationError as e:
                last_err = str(e)[:200]
                continue
        raise LLMBadJSON(f"El modelo no devolvió JSON válido tras {retries + 1} intentos: {last_err}")


class LLMUnavailable(RuntimeError):
    pass


class LLMBadJSON(RuntimeError):
    pass


# Instancia única compartida.
llm_client = LLMClient()
