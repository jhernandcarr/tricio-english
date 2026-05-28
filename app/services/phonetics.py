"""Análisis fonético OPCIONAL (desactivado por defecto).

Activar con PHONETIC_ANALYSIS=true en .env. Requiere `phonemizer` y un backend
de fonemización (espeak-ng) instalado en el sistema. Si falla, devolvemos un
resultado vacío con un aviso para que la UI lo explique sin romper el flujo.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..config import settings


@dataclass
class PhoneticReport:
    enabled: bool = False
    available: bool = False
    note: str = ""
    candidate_phonemes: str = ""
    reference_phonemes: str = ""
    differences: list[str] = field(default_factory=list)


def _phonemize(text: str) -> str:
    from phonemizer import phonemize  # type: ignore

    return phonemize(
        text,
        language="en-gb",
        backend="espeak",
        strip=True,
        njobs=1,
    )


def compare(candidate_text: str, reference_text: str) -> PhoneticReport:
    if not settings.phonetic_analysis:
        return PhoneticReport(
            enabled=False,
            note=(
                "Análisis fonético desactivado. Para activarlo: instala phonemizer "
                "y espeak-ng (en macOS: «brew install espeak-ng»; Linux: «apt install "
                "espeak-ng»; Windows: descarga e instala espeak-ng), pon "
                "PHONETIC_ANALYSIS=true en .env y reinicia la app."
            ),
        )
    try:
        cand = _phonemize(candidate_text)
        ref = _phonemize(reference_text)
    except Exception as e:
        return PhoneticReport(
            enabled=True,
            available=False,
            note=f"Fonemización no disponible ({e}). Revisa la instalación de espeak-ng.",
        )
    # Diferencia muy básica: palabras cuya fonemización no coincide.
    cand_ws = cand.split()
    ref_ws = ref.split()
    diffs = []
    for i in range(min(len(cand_ws), len(ref_ws))):
        if cand_ws[i] != ref_ws[i]:
            diffs.append(f"{ref_ws[i]} ↔ {cand_ws[i]}")
    return PhoneticReport(
        enabled=True,
        available=True,
        candidate_phonemes=cand,
        reference_phonemes=ref,
        differences=diffs[:30],
    )
