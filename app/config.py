"""Configuración central: lee .env, define rutas portables (pathlib) y settings.

Todas las rutas se calculan a partir de la raíz del repositorio para que la app
funcione igual en macOS, Windows y Linux sin nada hardcodeado.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# Raíz del repositorio = carpeta que contiene a app/
ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
WEB_DIR = ROOT_DIR / "web"
GENERATED_DIR = DATA_DIR / "generated"  # MP3 y PDF generados
ENV_FILE = ROOT_DIR / ".env"

# Aseguramos que existan los directorios de datos al importar.
DATA_DIR.mkdir(parents=True, exist_ok=True)
GENERATED_DIR.mkdir(parents=True, exist_ok=True)


class Settings(BaseSettings):
    """Settings de la app, sobreescribibles por .env o variables de entorno."""

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    port: int = 8000

    # LLM
    llm_base_url: str = ""
    llm_api_key: str = ""
    llm_model: str = ""
    llm_timeout_seconds: int = 300
    llm_max_tokens: int = 1200

    # TTS
    tts_voice: str = "en-GB-SoniaNeural"
    tts_listening_rate: str = "+0%"
    tts_pronunciation_rate: str = "-25%"

    # Whisper / STT
    whisper_model: str = "base.en"
    whisper_language: str = "en"
    whisper_device: str = "cpu"
    whisper_compute_type: str = "int8"

    # Fonética experimental
    phonetic_analysis: bool = False

    @property
    def database_url(self) -> str:
        return f"sqlite:///{(DATA_DIR / 'trainer.db').as_posix()}"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
