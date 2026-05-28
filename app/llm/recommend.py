"""Recomendación de modelo LLM local según la RAM disponible (psutil).

No descarga nada: solo informa de qué modelos son razonables y cómo bajarlos
en LM Studio u Ollama. Detecta también Apple Silicon (memoria unificada).
"""
from __future__ import annotations

import platform
from dataclasses import asdict, dataclass


@dataclass
class ModelRecommendation:
    total_ram_gb: float
    tier: str
    is_apple_silicon: bool
    models: list[str]
    note: str
    lmstudio_hint: str
    ollama_hint: str

    def to_dict(self) -> dict:
        return asdict(self)


def _total_ram_gb() -> float:
    try:
        import psutil

        return round(psutil.virtual_memory().total / (1024**3), 1)
    except Exception:
        # Fallback muy conservador si psutil no está disponible.
        return 8.0


def _is_apple_silicon() -> bool:
    return platform.system() == "Darwin" and platform.machine() in {"arm64", "aarch64"}


def recommend_model(ram_gb: float | None = None) -> ModelRecommendation:
    """Devuelve una recomendación coherente con la RAM detectada."""
    if ram_gb is None:
        ram_gb = _total_ram_gb()
    apple = _is_apple_silicon()

    if ram_gb <= 8:
        tier = "≤8 GB"
        models = ["Llama 3.2 3B (Q4)", "Qwen2.5 3B (Q4)", "Phi-3.5-mini (Q4)"]
        note = (
            "Con 8 GB irá justo: usa modelos 3B-4B cuantizados Q4 y cierra otras "
            "apps. Si notas lentitud, baja la longitud máxima de respuesta."
        )
    elif ram_gb <= 16:
        tier = "16 GB"
        models = ["Llama 3.1 8B (Q4)", "Qwen2.5 7B (Q4)", "Mistral 7B (Q4)"]
        note = "16 GB es cómodo para modelos 7B-8B Q4."
    elif ram_gb <= 32:
        tier = "32 GB"
        models = ["Qwen2.5 14B", "Gemma 2 12B/14B", "Llama 3.1 8B en mayor precisión"]
        note = "32 GB permite 12B-14B o un 8B con más precisión."
    else:
        tier = "64 GB o más"
        models = ["Gemma 2 27B", "Qwen2.5 32B"]
        note = "Con 64 GB+ puedes con modelos 27B-32B+."

    if apple:
        models = models + ["Variantes MLX (Apple Silicon)"]
        note += (
            " Detectado Apple Silicon: la memoria unificada ayuda; considera "
            "modelos MLX servidos con MLX-LM."
        )

    first = models[0].split(" (")[0]
    return ModelRecommendation(
        total_ram_gb=ram_gb,
        tier=tier,
        is_apple_silicon=apple,
        models=models,
        note=note,
        lmstudio_hint=(
            "En LM Studio: pestaña Search, busca el modelo, descarga la variante "
            f"sugerida (p. ej. «{first}») y pulsa «Start Server» (puerto 1234)."
        ),
        ollama_hint=(
            "En Ollama (terminal): «ollama pull <modelo>» (p. ej. "
            "«ollama pull llama3.1») y luego «ollama serve»."
        ),
    )
