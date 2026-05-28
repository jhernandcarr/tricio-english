"""C1 Speaking Trainer — aplicación local de práctica de speaking en inglés (C1)."""

__version__ = "1.0.0"

# En entornos corporativos (proxies con MITM, certificados internos), el bundle
# de certifi suele estar desactualizado y rompe las llamadas HTTPS (notable: el
# WebSocket de Edge TTS). Si está disponible, delegamos al almacén de
# certificados del sistema operativo, que sí incluye la CA corporativa.
try:  # pragma: no cover - best-effort
    import truststore as _truststore  # type: ignore

    _truststore.inject_into_ssl()
except Exception:
    pass
