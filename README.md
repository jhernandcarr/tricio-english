# C1 Speaking Trainer

Web app **100 % local** para que un estudiante hispanohablante prepare su
*speaking* de inglés (nivel C1): **monólogo**, **diálogo 1-to-1** y
**mediación**. La IA es siempre un LLM local que tú mismo sirves (LM Studio,
Ollama, vLLM o MLX-LM). Whisper local transcribe tu voz, Edge TTS genera el
audio de listening y un analizador explicable te devuelve métricas de entrega.

> **Filosofía:** la meta es **mejorar tu speaking**, no memorizar respuestas.
> El material es una guía para que construyas tu propia respuesta.

---

## Requisitos

- **Python 3.10 o superior** (3.12 es la opción ideal por compatibilidad de
  wheels). En Windows, instala Python con el *py launcher* activado.
- ~500 MB libres para el entorno virtual y archivos generados.
- (Opcional) **ffmpeg** para soportar formatos comprimidos del navegador.
- (Opcional) Un servidor LLM local (LM Studio, Ollama, vLLM o MLX-LM).
- (Opcional) `requirements-ml.txt` para transcripción de voz y embeddings de
  vocabulario reales.

La app funciona en **modo demostración** sin LLM y sin las dependencias
opcionales: todo el flujo (Trainer, audios, PDF, evaluación de texto) sigue
operativo con contenido C1 generado de forma determinista.

---

## Arranque con un solo comando

Clona o descarga este repositorio en una carpeta y ejecuta uno de estos:

### macOS / Linux

```bash
./start.sh
```

### Windows (cmd o doble clic)

```bat
start.bat
```

### Windows (PowerShell)

```powershell
.\start.ps1
```

### Multiplataforma (cualquier SO con Python en el PATH)

```bash
python run.py
```

El script:

1. Comprueba que tienes Python ≥ 3.10.
2. Crea un entorno virtual en `.venv/` la primera vez.
3. Instala `requirements.txt`.
4. Copia `.env.example` a `.env` si no existe.
5. Inicializa SQLite y carga datos semilla.
6. Lanza Uvicorn y abre el navegador en <http://localhost:8000>.

> En el primer arranque, la instalación de dependencias puede tardar 1-3
> minutos. Las siguientes veces es prácticamente instantáneo.

---

## Conectar un LLM local

Al arrancar, la app autodetecta los siguientes backends en este orden:

| Orden | Backend     | URL por defecto             |
|------:|-------------|-----------------------------|
| 1     | LM Studio   | `http://localhost:1234/v1`  |
| 2     | Ollama      | `http://localhost:11434/v1` |
| 3     | vLLM        | `http://localhost:8000/v1` (o 8001 si choca con la app) |
| 4     | MLX-LM      | `http://localhost:8080/v1`  |
| 5     | `LLM_BASE_URL` definido en `.env` (tiene prioridad sobre todo lo anterior). |

Si ninguno responde, la app entra en **modo demostración** y lo indica en la
cabecera. Puedes cambiar de backend desde la pestaña **Ajustes LLM** sin
reiniciar.

### LM Studio

1. Descarga LM Studio (<https://lmstudio.ai/>).
2. En la pestaña *Search*, baja un modelo (ver tabla de RAM más abajo).
3. En la pestaña *Local Server*, pulsa **Start Server** (puerto 1234 por
   defecto). Asegúrate de que el formato es OpenAI-compatible.
4. Refresca la app: arriba a la derecha verás *Conectado: LM Studio · ...*.

### Ollama

```bash
ollama pull llama3.1
ollama serve   # expone http://localhost:11434/v1
```

### vLLM

```bash
python -m vllm.entrypoints.openai.api_server --model meta-llama/Llama-3.1-8B-Instruct --port 8001
```

> Si tu vLLM está en el puerto 8000 chocará con esta app. Cambia uno de los
> dos: edita `PORT=` en `.env` o lanza vLLM en 8001.

### MLX-LM (Apple Silicon)

```bash
mlx_lm.server --model mlx-community/Llama-3.2-3B-Instruct-4bit --port 8080
```

---

## Qué modelo elegir según tu RAM

La app detecta tu RAM con `psutil` y muestra la recomendación en la UI.
Resumen rápido:

| RAM            | Modelos recomendados                                | Notas                                     |
|----------------|------------------------------------------------------|-------------------------------------------|
| Hasta 8 GB     | Llama 3.2 3B (Q4), Qwen2.5 3B (Q4), Phi-3.5-mini    | Irá justo; cierra otras apps.             |
| 16 GB          | Llama 3.1 8B (Q4), Qwen2.5 7B (Q4), Mistral 7B (Q4) | Punto dulce: 7B-8B Q4.                    |
| 32 GB          | Qwen2.5 14B, Gemma 2 12B/14B, 8B en mayor precisión | 12B-14B fluyen bien.                      |
| 64 GB o más    | Gemma 2 27B, Qwen2.5 32B                            | Modelos grandes; usa contexto generoso.   |
| Apple Silicon  | Lo anterior + variantes **MLX**                     | La memoria unificada ayuda mucho.         |

**Tiempos:** un 7B en CPU puede tardar 10-30 s por respuesta; un 27B varios
minutos. Por eso `LLM_TIMEOUT_SECONDS` por defecto es **300 s** (configurable
en `.env`). Si tu modelo es lento, paciencia: la app está esperándolo.

---

## Funciones principales

- **Coach** (`/coach`): estrategia interactiva para cada formato y tarjetas
  para ensayar bajo presión.
- **Trainer** (`/trainer`): genera la sesión completa — pregunta, ideas,
  vocabulario clave, conectores, estructuras avanzadas, modelo y preguntas de
  seguimiento. En diálogo simula 6-8 turnos; en mediación pide y reutiliza
  tu texto fuente.
- **Audio listening (MP3)**: modelo + follow-ups a ritmo natural.
- **Audio pronunciación lenta (MP3)**: para escucha y repetición.
- **PDF de estudio A4**: ficha imprimible con todo el material y pasos para
  practicar en casa (no para memorizar).
- **Practice** (`/practice`): escribe o **graba** tu respuesta con el
  micrófono del navegador. Si grabas, la app transcribe en local con
  faster-whisper y devuelve métricas + feedback accionable.
- **Análisis de speaking**: WPM, % de habla, duración, pausas largas,
  muletillas, volumen aproximado, saturación del micro, confianza de
  transcripción y fragmentos poco claros para repetir.
- **Búsqueda de vocabulario semántica**: SQLite + embeddings locales
  (`sentence-transformers/all-MiniLM-L6-v2` si está instalado; si no, un
  vector hash determinista de respaldo).

---

## Configuración (`.env`)

| Variable                  | Por defecto             | Comentario                                |
|---------------------------|-------------------------|-------------------------------------------|
| `PORT`                    | 8000                    | Cámbialo si el puerto está ocupado.       |
| `LLM_BASE_URL`            | *(vacío)*               | Si lo defines, tiene prioridad.           |
| `LLM_API_KEY`             | *(vacío)*               | Solo si tu backend la pide.               |
| `LLM_MODEL`               | *(vacío)*               | Fuerza un modelo concreto.                |
| `LLM_TIMEOUT_SECONDS`     | 300                     | Los locales tardan: no lo bajes mucho.    |
| `LLM_MAX_TOKENS`          | 1200                    | Longitud máxima de respuesta.             |
| `TTS_VOICE`               | `en-GB-SoniaNeural`     | Voz británica natural.                    |
| `TTS_LISTENING_RATE`      | `+0%`                   | Velocidad de listening normal.            |
| `TTS_PRONUNCIATION_RATE`  | `-25%`                  | Velocidad lenta para repetir.             |
| `WHISPER_MODEL`           | `base.en`               | `tiny.en` (rápido), `small.en` (precisión).|
| `WHISPER_LANGUAGE`        | `en`                    | Idioma forzado a inglés.                  |
| `WHISPER_DEVICE`          | `cpu`                   | `cuda` si tienes GPU NVIDIA + CTranslate2.|
| `WHISPER_COMPUTE_TYPE`    | `int8`                  | `int8_float16` con GPU.                   |
| `PHONETIC_ANALYSIS`       | `false`                 | Experimental: requiere espeak-ng.         |

---

## Activar la transcripción de voz y los embeddings reales

Las dependencias opcionales se instalan aparte para que el primer arranque
sea ligero:

```bash
.venv/bin/python -m pip install -r requirements-ml.txt        # macOS/Linux
.\.venv\Scripts\python -m pip install -r requirements-ml.txt  # Windows
```

Una vez instaladas:

- **faster-whisper** descargará el modelo `base.en` la primera vez que pulses
  *Evaluar audio* (avisado en la UI). Se cachea en tu carpeta de usuario.
- **sentence-transformers** descargará MiniLM la primera vez que busques
  vocabulario.

Sin ellas la app sigue siendo usable: en *Practice* puedes evaluar **texto**
escrito, y la búsqueda de vocabulario usa el hash determinista (peor calidad
pero sin descargas).

---

## Solución de problemas

### El puerto 8000 ya está en uso

Edita `.env` y cambia `PORT=8001` (o cualquier otro libre). Vuelve a lanzar.

### `ffmpeg` no encontrado

La grabación del navegador suele ser `webm/opus`. soundfile no lo lee y
recurrimos a librosa, que necesita ffmpeg para descomprimirlo:

- **macOS:** `brew install ffmpeg`
- **Windows:** `winget install Gyan.FFmpeg` o `choco install ffmpeg`
- **Linux (Debian/Ubuntu):** `sudo apt install ffmpeg`

Si no lo instalas, el análisis de audio puede fallar para grabaciones
comprimidas. La transcripción con faster-whisper también pide ffmpeg en
muchas plataformas.

### El micrófono no responde

- El navegador exige confirmación la primera vez. Comprueba el icono del
  candado en la barra de URL.
- En `http://localhost` Chrome/Edge/Firefox conceden permisos sin HTTPS; en
  IP de red (192.168...) no. Usa siempre `localhost`.
- En macOS, ve a *Ajustes del Sistema → Privacidad → Micrófono* y autoriza el
  navegador.

### Whisper tarda muchísimo la primera vez

La primera transcripción descarga el modelo (~150 MB para `base.en`). Las
siguientes son inmediatas. Usa `WHISPER_MODEL=tiny.en` si quieres ir más
rápido a costa de precisión.

### El LLM tarda demasiado y la app parece colgada

Es normal con modelos grandes en CPU. Sube `LLM_TIMEOUT_SECONDS` o cambia a
un modelo más pequeño desde *Ajustes LLM*.

### El modelo devuelve caracteres raros (CJK, cirílico…)

El wrapper LLM filtra tokens accidentales no latinos preservando acentos y la
ñ. Si aun así ves contenido extraño, prueba con otro modelo: algunos
multilingües generan trozos en lengua incorrecta cuando se les fuerza
formato JSON.

---

## Limitaciones del análisis de speaking

El analizador es **orientativo**. Mide cosas comprobables (WPM, duración,
pausas, energía, confianza de Whisper) y te las muestra con honestidad. **No
es** un diagnóstico fonético: ni te dice que pronuncias mal una vocal, ni
sustituye a un examinador humano. Úsalo como ayuda para detectar lentitud,
silencios, muletillas y fragmentos donde el reconocimiento dudó (señal de
articulación poco clara).

El módulo experimental de **comparación fonética** (`PHONETIC_ANALYSIS=true`)
necesita `phonemizer` y `espeak-ng` en el sistema. Es frágil entre
plataformas; queda desactivado por defecto.

---

## Endpoints

Toda la API está documentada en <http://localhost:8000/docs> al arrancar.
Resumen:

| Método | Ruta                          | Qué hace                                                    |
|--------|-------------------------------|-------------------------------------------------------------|
| GET    | `/health`                     | Salud del servicio.                                         |
| GET    | `/llm/status`                 | Backend detectado, modelo, RAM y recomendación.             |
| POST   | `/llm/select`                 | Fuerza un backend o modelo.                                 |
| POST   | `/llm/redetect`               | Reintenta la autodetección.                                 |
| POST   | `/trainer/generate`           | Genera la sesión completa.                                  |
| POST   | `/study/audio/listening`      | MP3 a ritmo normal.                                         |
| POST   | `/study/audio/pronunciation`  | MP3 a ritmo lento.                                          |
| POST   | `/study/pdf`                  | PDF de estudio A4.                                          |
| POST   | `/feedback/evaluate-text`     | Feedback sobre un texto.                                    |
| POST   | `/feedback/evaluate-audio`    | Transcribe audio y evalúa (multipart).                      |
| GET    | `/vocab/search`               | Búsqueda semántica de vocabulario.                          |

---

## Tests

```bash
.venv/bin/python -m pytest -q       # macOS/Linux
.\.venv\Scripts\python -m pytest -q # Windows
```

Cubren: filtrado de tokens no latinos del LLM, extracción de JSON, fallback
de modo demostración, métricas de entrega (WPM, pausas, muletillas, % de
habla, saturación), recomendación por RAM y endpoints principales (`/health`,
`/llm/status`, `/trainer/generate`, `/vocab/search`, `/feedback/evaluate-text`).

---

## Estructura del repositorio

```
c1-speaking-trainer/
├─ run.py · start.sh · start.bat · start.ps1
├─ requirements.txt · requirements-ml.txt · .env.example · README.md
├─ app/
│  ├─ main.py · config.py · db.py · seed.py · schemas.py
│  ├─ llm/        (client.py: wrapper + autodetección + filtrado;
│  │              recommend.py: RAM → modelo)
│  ├─ services/   (trainer · tts · stt · pdf · delivery · phonetics · vocab · feedback)
│  └─ api/        (routers por dominio: health · llm · trainer · study · feedback · vocab)
├─ web/           (SPA: index.html · app.js · styles.css)
├─ tests/         (pytest)
└─ data/          (sqlite + audios/PDFs generados)
```

---

## Notas finales

- Los datos viven en `data/`. Bórralo si quieres reinicializar la BD o la
  caché de audios/PDFs.
- La app no envía nada a internet más allá de **Edge TTS** (que necesita red
  para sintetizar voz). Todo lo demás es local.
- Si quieres ejecutar la app sin Edge TTS (modo 100 % aislado), no uses los
  botones de audio; el resto del flujo funciona perfectamente.
