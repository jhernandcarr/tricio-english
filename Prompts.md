ROL Y OBJETIVO

Eres un ingeniero de software senior. Vas a construir, desde cero y en un único repositorio, una web app 100% local llamada "C1 Speaking Trainer" para que un estudiante hispanohablante practique y mejore su speaking en inglés (preparación de exámenes orales: monólogo, diálogo 1-to-1 y mediación).

La app debe funcionar completamente offline para la IA apoyándose en un modelo LLM local servido por el propio usuario (LM Studio, Ollama, vLLM o MLX-LM), usar Whisper local para transcribir la voz del alumno, Edge TTS para generar audio de listening, y aplicar algoritmos de análisis de speaking (entrega y pronunciación).

Requisito crítico de portabilidad: debe arrancar en macOS, Windows y Linux con el mínimo esfuerzo posible para una persona no técnica. Nada de Docker. La instalación y el arranque deben resolverse con un solo comando.

Trabaja de forma autónoma: crea todos los archivos, instala lo necesario, escribe pruebas y deja la app ejecutándose. No me pidas confirmación en cada paso; toma decisiones razonables y documéntalas en el README.

STACK OBLIGATORIO (simple y portable)

— Backend: Python 3.10+ con FastAPI + Uvicorn.

— Base de datos: SQLite (archivo local, sin servidores externos). Usa SQLModel o SQLAlchemy. No uses PostgreSQL ni pgvector. Para búsqueda semántica de vocabulario, guarda embeddings como JSON/blobs en SQLite y calcula similitud coseno en Python (numpy).

— Frontend: una SPA ligera servida por el propio backend. Prioriza HTML + JavaScript vanilla + CSS moderno (o React/Vite compilado a estáticos que sirva FastAPI). El usuario abre una sola URL, http://localhost:8000, y todo funciona, sin levantar un segundo servidor de frontend.

— TTS: paquete edge-tts (genera MP3 sin API key).

— STT (voz a texto): faster-whisper en CPU por defecto (compute_type=int8), con uso de GPU si está disponible.

— PDF: reportlab para fichas de estudio A4 imprimibles.

— Análisis de audio: numpy, soundfile/librosa para métricas de speaking. Para análisis fonético opcional, valora phonemizer o los word-timestamps de Whisper.

— Cliente LLM: wrapper compatible con el contrato de chat completions de OpenAI (/v1/chat/completions), que es el que exponen LM Studio, Ollama, vLLM, LiteLLM y la mayoría de servidores locales.

Mantén las dependencias al mínimo y fija versiones en requirements.txt.

DETECCIÓN AUTOMÁTICA DEL LLM Y MODELO SEGÚN LA RAM

Al arrancar, autodetecta qué servidor LLM local está disponible probando, en este orden, endpoints OpenAI-compatibles:

1. LM Studio: http://localhost:1234/v1

2. Ollama: http://localhost:11434/v1

3. vLLM: http://localhost:8000/v1 (si choca con el backend, usa 8001 y hazlo configurable)

4. MLX-LM server (Apple Silicon): http://localhost:8080/v1

5. Cualquier LLM_BASE_URL definido por el usuario en .env (tiene prioridad).

Para cada candidato, intenta GET /v1/models. El primero que responda se selecciona como activo y se muestra en la UI ("Conectado a: LM Studio / modelo X"). Permite cambiar de backend desde la UI y reintentar la detección.

Modo demostración (fallback): si no hay ningún servidor LLM, la app debe seguir siendo usable generando contenido C1 de ejemplo, coherente y determinista, para que todo el flujo funcione sin IA. Indícalo en la UI.

Recomendación de modelo según la RAM (con psutil), mostrando instrucciones para descargarlo en LM Studio/Ollama, sin descargar nada automáticamente:

— Hasta 8 GB: modelos 3B-4B cuantizados Q4 (Llama 3.2 3B, Qwen2.5 3B, Phi-3.5-mini). Avisar de que irá justo.

— 16 GB: 7B-8B Q4 (Llama 3.1 8B, Qwen2.5 7B, Mistral 7B).

— 32 GB: 12B-14B (Gemma 2 / Qwen2.5 14B) o 8B en mayor precisión.

— 64 GB o más (o Apple Silicon con memoria unificada): 27B-32B+ (Gemma 2 27B, Qwen2.5 32B) o variantes MLX en Mac.

Haz configurables LLM_TIMEOUT_SECONDS (por defecto 300, porque los modelos grandes locales tardan) y la longitud máxima de respuesta.

Robustez del wrapper LLM: pide salida en JSON estructurado (con validación Pydantic y reintentos si el JSON viene roto), limita la longitud de las respuestas y fuerza escritura latina filtrando tokens accidentales no latinos que algunos modelos multilingües emiten, sin eliminar acentos ni la ñ del español.

Embeddings locales: usa sentence-transformers (modelo pequeño tipo all-MiniLM-L6-v2) si está instalado; si no, un vector hash determinista como fallback, para que la búsqueda semántica funcione desde el primer arranque sin descargas.

FUNCIONALIDADES

La interfaz guía al alumno en español y genera el material en inglés. Incluye modo claro/oscuro con preferencia persistida en el navegador.

1. Coach (/coach): estrategia interactiva de examen, pasos memorizables, errores evitables y tarjetas para ensayar bajo presión, para monólogo, diálogo y mediación.

2. Trainer (/trainer): el alumno elige formato.

— Monólogo: tema de examen, con ideas, vocabulario clave, conectores, estructuras avanzadas, modelo y preguntas de seguimiento.

— Diálogo 1-to-1: conversación simulada de 5 minutos con el LLM como interlocutor/examinador, con turnos y follow-ups.

— Mediación: el alumno pega un texto o situación y la app genera la tarea y el modelo de respuesta.

Para cada sesión, genera un campo semántico de vocabulario clave: sinónimos contextualizados, matices de uso y ejemplos para variar la respuesta sin caer en expresiones poco naturales.

3. Audio y PDF a partir de una sesión:

— Listening natural (MP3): modelo + preguntas de seguimiento, voz británica a ritmo normal.

— Pronunciación lenta (MP3): versión más pausada para escucha y repetición.

— PDF de estudio (A4): ficha imprimible con pregunta, ideas, vocabulario, estructuras, modelo y pasos para practicar en casa. Debe recordar que hay que adaptar las ideas y practicar, no memorizar una respuesta fija.

Configurable: TTS_VOICE (por defecto en-GB-SoniaNeural), TTS_LISTENING_RATE (+0%), TTS_PRONUNCIATION_RATE (-25%).

4. Practice (/practice): el alumno escribe su respuesta o la graba con el micrófono del navegador (MediaRecorder). Si graba, transcribe con faster-whisper local (inglés) y evalúa el contenido con la rúbrica del formato usando el LLM, devolviendo feedback accionable y la transcripción.

5. Análisis de speaking (entrega y pronunciación): un analizador explicable que calcula, a partir del audio y la transcripción: palabras por minuto, duración y porcentaje de habla detectada; pausas largas y muletillas frecuentes; volumen aproximado, saturación del micrófono y confianza de transcripción; fragmentos poco claros (baja confianza por palabra con los word-timestamps de Whisper) que conviene repetir. Preséntalo como orientación de fluidez y calidad de grabación, no como diagnóstico fonético exacto, y dilo en la UI.

Mejora opcional: comparación fonema a fonema con una referencia mediante alineamiento (phonemizer o forced alignment ligero). Si añade dependencias pesadas o frágiles, déjalo detrás de un flag desactivado por defecto y documenta cómo activarlo.

ENDPOINTS MÍNIMOS (documentados en /docs)

GET /health

GET /llm/status (backend detectado, modelo activo, RAM y recomendación)

POST /llm/select (forzar backend o modelo)

POST /trainer/generate (formato, tema y, en mediación, el texto fuente)

POST /study/audio/listening

POST /study/audio/pronunciation

POST /study/pdf

POST /feedback/evaluate-text

POST /feedback/evaluate-audio (multipart/form-data: topic, question, exam_format, mediation_source opcional, audio)

GET /vocab/search

ARRANQUE CON UN SOLO COMANDO (lo más importante)

Entrega scripts que creen el entorno, instalen dependencias y lancen la app en las tres plataformas:

— macOS / Linux: ./start.sh

— Windows: start.bat (y/o start.ps1)

— Multiplataforma: python run.py

Cada script debe: verificar Python 3.10+; crear un virtualenv (.venv) si no existe; instalar requirements.txt; crear .env a partir de .env.example si falta; inicializar SQLite y cargar datos semilla (temas y vocabulario) si está vacía; lanzar Uvicorn y abrir el navegador en http://localhost:8000.

Cuida la portabilidad: rutas con pathlib (nada hardcodeado estilo Unix); detecta ffmpeg y, si falta, da instrucciones por SO (brew / winget-choco / apt) y degrada con elegancia; cachea el modelo Whisper localmente en el primer uso y avísalo en la UI; el micrófono funciona en localhost sin HTTPS; maneja el puerto ocupado permitiendo PORT en .env.

.env.example (variables configurables)

PORT=8000

LLM_BASE_URL=

LLM_API_KEY=

LLM_MODEL=

LLM_TIMEOUT_SECONDS=300

TTS_VOICE=en-GB-SoniaNeural

TTS_LISTENING_RATE=+0%

TTS_PRONUNCIATION_RATE=-25%

WHISPER_MODEL=base.en

WHISPER_LANGUAGE=en

WHISPER_DEVICE=cpu

WHISPER_COMPUTE_TYPE=int8

PHONETIC_ANALYSIS=false

ESTRUCTURA SUGERIDA

c1-speaking-trainer/

 run.py, start.sh, start.bat, requirements.txt, .env.example, README.md

 app/main.py (FastAPI + estáticos), config.py, db.py, seed.py

 app/llm/ (client.py: wrapper + autodetección + mock; recommend.py: RAM -> modelo)

 app/services/ (trainer.py, tts.py, stt.py, pdf.py, delivery.py, phonetics.py, vocab.py)

 app/api/ (routers por dominio)

 web/ (frontend), tests/

CALIDAD Y CRITERIOS DE ACEPTACIÓN (verifícalos tú mismo)

1. python run.py (o start.sh/start.bat) levanta la app y abre el navegador sin pasos manuales en una máquina limpia.

2. GET /health responde OK y /docs carga.

3. Sin LLM: la app funciona en modo demostración y todo el flujo (Trainer, audios, PDF, Practice) es operativo.

4. Con LM Studio (o el detectado): /llm/status muestra backend y modelo correctos y el material se genera con el LLM.

5. Se generan los dos MP3 y el PDF, reproducibles/abribles.

6. Grabación de micrófono -> transcripción Whisper -> métricas de speaking -> feedback funciona de extremo a extremo.

7. Las recomendaciones de modelo por RAM se muestran y son coherentes con la RAM detectada.

8. Tests con pytest para: wrapper LLM (incluido fallback mock y filtrado de tokens no latinos), métricas de speaking (WPM, pausas, % habla), recomendación por RAM y endpoints principales.

Escribe un README.md en español con: requisitos, cómo arrancar en cada SO, cómo conectar LM Studio/Ollama/vLLM/MLX-LM, qué modelo elegir según la RAM, solución de problemas (ffmpeg, puerto ocupado, micrófono, descarga de Whisper) y las limitaciones del análisis de speaking.

Nota de producto: el objetivo es mejorar el speaking, no memorizar respuestas; refléjalo en los textos y en el PDF. Sé honesto en la UI sobre qué mide cada métrica y su fiabilidad. Prioriza que arranque a la primera en cualquier ordenador por encima de añadir funciones extra.

Empieza ahora: crea el repositorio completo, impleméntalo, ejecútalo y corrige hasta cumplir todos los criterios de aceptación.