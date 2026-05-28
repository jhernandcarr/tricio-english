/* C1 Speaking Trainer — frontend SPA en JS vanilla. */
(() => {
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  // ---------- Tema ----------
  const themeKey = "c1st.theme";
  const setTheme = (t) => {
    document.documentElement.dataset.theme = t;
    localStorage.setItem(themeKey, t);
  };
  setTheme(localStorage.getItem(themeKey) || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"));
  $("#theme-toggle").addEventListener("click", () => {
    setTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");
  });

  // ---------- Tabs ----------
  const tabFromPath = () => {
    const p = location.pathname.replace(/^\//, "");
    return ["coach", "trainer", "practice", "settings"].includes(p) ? p : "coach";
  };
  const showTab = (name) => {
    $$(".tab").forEach((t) => t.classList.toggle("active", t.dataset.tab === name));
    $$(".panel").forEach((p) => p.classList.toggle("active", p.id === "tab-" + name));
    history.replaceState(null, "", "/" + (name === "coach" ? "" : name));
  };
  $$(".tab").forEach((t) => t.addEventListener("click", () => showTab(t.dataset.tab)));
  showTab(tabFromPath());

  // ---------- Util ----------
  const escapeHtml = (s) => String(s ?? "").replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const fmt = (n, d = 1) => (n == null || Number.isNaN(n)) ? "—" : Number(n).toFixed(d);

  const api = async (url, opts = {}) => {
    const res = await fetch(url, opts);
    if (!res.ok) throw new Error(`${res.status} ${await res.text().catch(() => res.statusText)}`);
    return res;
  };

  // ---------- LLM status ----------
  const pill = $("#llm-pill");
  const renderPill = (st) => {
    pill.classList.remove("ok", "demo", "bad");
    if (st.available) {
      pill.classList.add("ok");
      $(".pill-text", pill).textContent = `Conectado: ${st.backend} · ${st.model}`;
    } else {
      pill.classList.add("demo");
      $(".pill-text", pill).textContent = "Modo demostración (sin LLM)";
    }
  };
  const renderLLMCard = (st) => {
    const r = st.ram;
    const apple = r.is_apple_silicon ? " · Apple Silicon" : "";
    $("#llm-card").innerHTML = `
      <p><b>${st.available ? "✅ " + escapeHtml(st.detail) : "🟡 " + escapeHtml(st.detail)}</b></p>
      <p class="muted">RAM detectada: ${r.total_ram_gb} GB${apple}. Categoría: ${escapeHtml(r.tier)}.</p>
      <p><b>Modelos recomendados:</b> ${r.models.map((m) => `<span class="tag">${escapeHtml(m)}</span>`).join("")}</p>
      <p class="muted">${escapeHtml(r.note)}</p>
      <p class="small muted">LM Studio: ${escapeHtml(r.lmstudio_hint)}<br/>Ollama: ${escapeHtml(r.ollama_hint)}</p>
      ${st.models && st.models.length ? `<p class="small muted">Modelos disponibles en el backend: ${st.models.slice(0, 8).map((m) => `<code>${escapeHtml(m)}</code>`).join(", ")}${st.models.length > 8 ? "…" : ""}</p>` : ""}
    `;
  };
  const refreshLLM = async (force = false) => {
    try {
      const st = await (await api(force ? "/llm/redetect" : "/llm/status", { method: force ? "POST" : "GET" })).json();
      // /llm/redetect doesn't return ram; fetch /llm/status to enrich.
      const full = force ? await (await api("/llm/status")).json() : st;
      renderPill(full);
      renderLLMCard(full);
      return full;
    } catch (e) {
      $(".pill-text", pill).textContent = "Estado LLM indisponible";
    }
  };
  pill.addEventListener("click", () => refreshLLM(true));
  refreshLLM();

  $("#llm-redetect").addEventListener("click", () => refreshLLM(true));
  $("#llm-select-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const data = new FormData(e.target);
    const body = JSON.stringify({
      base_url: (data.get("base_url") || "").trim() || null,
      model: (data.get("model") || "").trim() || null,
    });
    await api("/llm/select", { method: "POST", headers: { "Content-Type": "application/json" }, body });
    refreshLLM();
  });

  // ---------- Vocab ----------
  $("#vocab-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const q = $("#vocab-q").value.trim();
    if (!q) return;
    const res = await (await api(`/vocab/search?q=${encodeURIComponent(q)}&k=12`)).json();
    $("#vocab-results").innerHTML = res.results.map((r) => `
      <li><span class="score">${fmt(r.score, 3)}</span>
        <b>${escapeHtml(r.term)}</b> — ${escapeHtml(r.meaning_en)}
        <div class="muted small"><i>${escapeHtml(r.example_en)}</i> ${r.topic_tag ? `<span class="tag">${escapeHtml(r.topic_tag)}</span>` : ""}</div>
      </li>`).join("") || `<li class="muted">Sin resultados.</li>`;
  });

  // ---------- Trainer ----------
  let currentSession = null;
  const formatSel = $("#trainer-form select[name=exam_format]");
  const mediationWrap = $("#mediation-source-wrap");
  formatSel.addEventListener("change", () => {
    mediationWrap.hidden = formatSel.value !== "mediation";
  });

  const renderSession = (s) => {
    currentSession = s;
    const fmtLabel = { monologue: "Monólogo", dialogue: "Diálogo", mediation: "Mediación" }[s.exam_format] || s.exam_format;
    const sourceTag = s.source === "llm" ? "🧠 LLM" : "🟡 Demo";

    const turns = (s.dialogue_turns || []).map((t) => `<p><b>${escapeHtml((t.speaker || "").toUpperCase())}:</b> ${escapeHtml(t.text || "")}</p>`).join("");
    const vocab = (s.key_vocab || []).map((v) => `<li><b>${escapeHtml(v.term)}</b> — ${escapeHtml(v.meaning_en)}<br/><i class="muted">${escapeHtml(v.example_en)}</i></li>`).join("");
    const ideas = (s.ideas_en || []).map((i) => `<li>${escapeHtml(i)}</li>`).join("");
    const conn = (s.connectors_en || []).map((c) => `<span class="tag">${escapeHtml(c)}</span>`).join(" ");
    const structs = (s.advanced_structures_en || []).map((c) => `<li>${escapeHtml(c)}</li>`).join("");
    const fields = (s.semantic_fields || []).map((f) => `
      <li><b>${escapeHtml(f.headword)}</b>: ${escapeHtml(f.synonyms.join(", "))}.<br/>
      <span class="muted">${escapeHtml(f.nuance_en)}</span><br/>
      <i>${escapeHtml(f.example_en)}</i></li>`).join("");
    const fups = (s.followup_questions_en || []).map((q) => `<li>${escapeHtml(q)}</li>`).join("");

    $("#trainer-result").hidden = false;
    $("#trainer-result").innerHTML = `
      <h3>${fmtLabel} <span class="tag">${escapeHtml(s.topic)}</span> <span class="tag">${sourceTag}</span></h3>
      <p><b>Tarea:</b> ${escapeHtml(s.question_en)}</p>
      ${s.mediation_source ? `<details><summary>Texto fuente</summary><p>${escapeHtml(s.mediation_source)}</p></details>` : ""}
      ${ideas ? `<h4>Ideas para desarrollar</h4><ul>${ideas}</ul>` : ""}
      ${vocab ? `<h4>Vocabulario clave</h4><ul>${vocab}</ul>` : ""}
      ${conn ? `<h4>Conectores</h4><p>${conn}</p>` : ""}
      ${structs ? `<h4>Estructuras avanzadas</h4><ul>${structs}</ul>` : ""}
      ${fields ? `<h4>Campo semántico (sinónimos contextualizados)</h4><ul>${fields}</ul>` : ""}
      ${s.model_answer_en ? `<h4>Respuesta modelo</h4><p>${escapeHtml(s.model_answer_en).replace(/\n/g, "<br/>")}</p>` : ""}
      ${turns ? `<h4>Ejemplo de diálogo</h4>${turns}` : ""}
      ${fups ? `<h4>Preguntas de seguimiento</h4><ol>${fups}</ol>` : ""}
      <div class="row">
        <button class="btn" data-act="listening">🎧 Audio listening (normal)</button>
        <button class="btn" data-act="pronunciation">🐢 Audio pronunciación (lento)</button>
        <button class="btn" data-act="pdf">📄 Descargar PDF</button>
        <button class="btn primary" data-act="practice">▶️ Practicar esta sesión</button>
      </div>
      <div id="audio-slot"></div>
      <p class="muted small">Recordatorio: usa el material como guía, <b>no memorices</b> la respuesta. La meta es hablar con seguridad y precisión propia.</p>
    `;

    $$("#trainer-result [data-act]").forEach((btn) => btn.addEventListener("click", () => handleAction(btn.dataset.act, btn)));
  };

  const composeBodyForAudio = (s) => ({ text: s.model_answer_en, followup_questions_en: s.followup_questions_en || [] });

  const handleAction = async (act, btn) => {
    if (!currentSession) return;
    btn.disabled = true; const original = btn.textContent;
    btn.textContent = "Generando…";
    try {
      if (act === "listening" || act === "pronunciation") {
        const r = await api(`/study/audio/${act}`, {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify(composeBodyForAudio(currentSession)),
        });
        const blob = await r.blob();
        const url = URL.createObjectURL(blob);
        const slot = $("#audio-slot");
        const audio = document.createElement("audio");
        audio.controls = true; audio.src = url; audio.style.display = "block"; audio.style.marginTop = "8px";
        const label = document.createElement("div");
        label.className = "muted small";
        label.textContent = act === "listening" ? "Listening (ritmo normal)" : "Pronunciación (lento)";
        slot.append(label, audio);
      } else if (act === "pdf") {
        const r = await api("/study/pdf", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify(currentSession),
        });
        const blob = await r.blob();
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url; a.download = `c1-study-${currentSession.exam_format}.pdf`; a.click();
      } else if (act === "practice") {
        const ctx = $("#practice-context");
        ctx.hidden = false;
        ctx.innerHTML = `<b>Tarea actual:</b> ${escapeHtml(currentSession.question_en)}
          <div class="muted small">Tema: ${escapeHtml(currentSession.topic)} · Formato: ${escapeHtml(currentSession.exam_format)}</div>`;
        showTab("practice");
      }
    } catch (e) {
      alert("Error: " + e.message);
    } finally {
      btn.disabled = false; btn.textContent = original;
    }
  };

  $("#trainer-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const data = new FormData(e.target);
    const body = {
      exam_format: data.get("exam_format"),
      topic: (data.get("topic") || "").trim() || null,
      mediation_source: (data.get("mediation_source") || "").trim() || null,
    };
    $("#trainer-status").textContent = "Generando…";
    try {
      const s = await (await api("/trainer/generate", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      })).json();
      renderSession(s);
      $("#trainer-status").textContent = `Listo (${s.source === "llm" ? "LLM" : "demo"}).`;
    } catch (err) {
      $("#trainer-status").textContent = "Error: " + err.message;
    }
  });

  // ---------- Practice: grabación ----------
  let mediaRecorder = null, recChunks = [], recBlob = null, recStart = 0, recTimerH = null;
  const recBtn = $("#rec-toggle");
  const recTimer = $("#rec-timer");
  const playback = $("#rec-playback");
  const evalAudioBtn = $("#evaluate-audio");

  const fmtTime = (ms) => {
    const s = Math.floor(ms / 1000);
    return `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
  };

  recBtn.addEventListener("click", async () => {
    if (mediaRecorder && mediaRecorder.state === "recording") {
      mediaRecorder.stop();
      return;
    }
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      alert("Tu navegador no soporta MediaRecorder. Prueba Chrome, Edge o Firefox.");
      return;
    }
    let stream;
    try { stream = await navigator.mediaDevices.getUserMedia({ audio: true }); }
    catch (e) { alert("No se pudo acceder al micrófono: " + e.message); return; }
    recChunks = []; recBlob = null;
    mediaRecorder = new MediaRecorder(stream);
    mediaRecorder.ondataavailable = (ev) => ev.data && ev.data.size && recChunks.push(ev.data);
    mediaRecorder.onstop = () => {
      stream.getTracks().forEach((t) => t.stop());
      clearInterval(recTimerH); recTimerH = null;
      recBlob = new Blob(recChunks, { type: mediaRecorder.mimeType || "audio/webm" });
      playback.src = URL.createObjectURL(recBlob);
      playback.hidden = false;
      recBtn.textContent = "🎤 Empezar grabación";
      evalAudioBtn.disabled = false;
    };
    mediaRecorder.start();
    recStart = Date.now();
    recTimer.textContent = "00:00";
    recTimerH = setInterval(() => recTimer.textContent = fmtTime(Date.now() - recStart), 250);
    recBtn.textContent = "⏹ Detener";
  });

  const renderResult = (data) => {
    const tr = data.transcription || {};
    const m = data.metrics || {};
    const fb = data.feedback || {};
    const ph = data.phonetic || {};
    const fillerList = Object.entries(m.filler_counts || {}).map(([k, v]) => `<span class="tag">${escapeHtml(k)}×${v}</span>`).join(" ");
    const unclear = (tr.low_confidence_words || []).map((w) => `<span class="tag" title="prob ${w.probability}">${escapeHtml(w.word)} (${fmt(w.start, 1)}s)</span>`).join(" ");
    const noteHtml = (m.notes || []).map((n) => `<li>${escapeHtml(n)}</li>`).join("");

    $("#practice-result").hidden = false;
    $("#practice-result").innerHTML = `
      <h3>Resultado <span class="tag">${fb.source === "llm" ? "🧠 LLM" : "🟡 Demo"}</span></h3>
      ${tr.available === false ? `<p class="muted">Transcripción no disponible: ${escapeHtml(tr.note || "")}</p>` : ""}
      ${tr.text ? `<details open><summary><b>Transcripción</b></summary><p>${escapeHtml(tr.text)}</p></details>` : ""}
      <div class="metric-grid">
        <div class="metric"><div class="value">${fmt(m.words_per_minute, 0)}</div><div class="label">WPM</div></div>
        <div class="metric"><div class="value">${fmt(m.duration_s, 1)}s</div><div class="label">Duración</div></div>
        <div class="metric"><div class="value">${fmt((m.speech_ratio || 0) * 100, 0)}%</div><div class="label">% habla</div></div>
        <div class="metric"><div class="value">${m.long_pauses || 0}</div><div class="label">Pausas largas</div></div>
        <div class="metric"><div class="value">${fmt(m.rms_dbfs, 0)} dBFS</div><div class="label">Volumen aprox.</div></div>
        <div class="metric"><div class="value">${fmt((m.clipping_ratio || 0) * 100, 2)}%</div><div class="label">Saturación</div></div>
        <div class="metric"><div class="value">${fmt((m.transcription_confidence || 0) * 100, 0)}%</div><div class="label">Confianza STT</div></div>
        <div class="metric"><div class="value">${m.filler_total || 0}</div><div class="label">Muletillas</div></div>
      </div>
      ${fillerList ? `<p>Muletillas detectadas: ${fillerList}</p>` : ""}
      ${unclear ? `<p>Fragmentos poco claros (repítelos): ${unclear}</p>` : ""}
      ${noteHtml ? `<ul>${noteHtml}</ul>` : ""}
      ${m.overall_tip ? `<p><b>Consejo de entrega:</b> ${escapeHtml(m.overall_tip)}</p>` : ""}
      <hr/>
      <p><b>Estimación orientativa:</b> ${escapeHtml(fb.band_estimate || "—")}</p>
      ${fb.strengths_en?.length ? `<h4>Fortalezas</h4><ul>${fb.strengths_en.map((x) => `<li>${escapeHtml(x)}</li>`).join("")}</ul>` : ""}
      ${fb.improvements_en?.length ? `<h4>Mejoras</h4><ul>${fb.improvements_en.map((x) => `<li>${escapeHtml(x)}</li>`).join("")}</ul>` : ""}
      ${fb.better_phrasings_en?.length ? `<h4>Mejor fraseo</h4><ul>${fb.better_phrasings_en.map((x) => `<li>${escapeHtml(x)}</li>`).join("")}</ul>` : ""}
      ${fb.grammar_notes_en?.length ? `<h4>Notas gramaticales</h4><ul>${fb.grammar_notes_en.map((x) => `<li>${escapeHtml(x)}</li>`).join("")}</ul>` : ""}
      ${fb.next_step_en ? `<p><b>Siguiente paso:</b> ${escapeHtml(fb.next_step_en)}</p>` : ""}
      ${ph.enabled && ph.available ? `<details><summary>Análisis fonético (experimental)</summary><p><b>Referencia:</b> ${escapeHtml(ph.reference_phonemes)}</p><p><b>Tu salida:</b> ${escapeHtml(ph.candidate_phonemes)}</p></details>` : ""}
      <p class="muted small">El análisis de speaking es <b>orientativo</b>: te ayuda a ver fluidez y calidad de grabación, no certifica pronunciación.</p>
    `;
  };

  $("#evaluate-text").addEventListener("click", async () => {
    const answer = $("#practice-answer").value.trim();
    if (!answer) { alert("Escribe una respuesta o graba audio primero."); return; }
    const ctx = currentSession || {};
    $("#practice-status").textContent = "Evaluando…";
    try {
      const fb = await (await api("/feedback/evaluate-text", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          exam_format: ctx.exam_format || "monologue",
          topic: ctx.topic || "",
          question: ctx.question_en || "",
          answer,
          mediation_source: ctx.mediation_source || null,
        }),
      })).json();
      renderResult({ feedback: fb, metrics: {}, transcription: { text: answer, available: true } });
      $("#practice-status").textContent = `Listo (${fb.source === "llm" ? "LLM" : "demo"}).`;
    } catch (e) {
      $("#practice-status").textContent = "Error: " + e.message;
    }
  });

  $("#evaluate-audio").addEventListener("click", async () => {
    if (!recBlob) { alert("Graba primero."); return; }
    const ctx = currentSession || {};
    const fd = new FormData();
    fd.append("audio", recBlob, "practice.webm");
    fd.append("exam_format", ctx.exam_format || "monologue");
    fd.append("topic", ctx.topic || "");
    fd.append("question", ctx.question_en || "");
    if (ctx.mediation_source) fd.append("mediation_source", ctx.mediation_source);
    if (ctx.model_answer_en) fd.append("reference_text", ctx.model_answer_en);
    $("#practice-status").textContent = "Transcribiendo y evaluando (puede tardar la primera vez)…";
    try {
      const r = await (await api("/feedback/evaluate-audio", { method: "POST", body: fd })).json();
      if (r.transcription?.text) $("#practice-answer").value = r.transcription.text;
      renderResult(r);
      $("#practice-status").textContent = "Listo.";
    } catch (e) {
      $("#practice-status").textContent = "Error: " + e.message;
    }
  });
})();
