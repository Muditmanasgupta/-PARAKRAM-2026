(() => {
  const LANGS = window.__LANGUAGES__;
  const ALL_LANGS = [...LANGS.indian, ...LANGS.international];
  const POPULAR = ALL_LANGS.filter(l => l.popular).map(l => l.name);

  let state = {
    source: "Auto Detect",
    target: "Hindi",
    mode: "standard",
    lastTranslation: "",
    lastExplanation: null,
    recent: JSON.parse(localStorage.getItem("recent_langs") || "[]"),
    history: JSON.parse(localStorage.getItem("trans_history") || "[]"),
    favorites: JSON.parse(localStorage.getItem("trans_favs") || "[]"),
  };

  const el = id => document.getElementById(id);
  const player = el("ttsPlayer");

  function toast(msg) {
    const t = el("toast");
    t.textContent = msg;
    t.classList.remove("hidden");
    setTimeout(() => t.classList.add("hidden"), 2500);
  }

  function addRecent(lang) {
    if (lang === "Auto Detect") return;
    state.recent = [lang, ...state.recent.filter(x => x !== lang)].slice(0, 5);
    localStorage.setItem("recent_langs", JSON.stringify(state.recent));
  }

  // Build searchable grouped dropdown
  function renderDropdown(side) {
    const dd = el(side === "source" ? "sourceDropdown" : "targetDropdown");
    dd.innerHTML = `<input type="text" placeholder="Search language..." />`;
    const listWrap = document.createElement("div");
    dd.appendChild(listWrap);

    function draw(filter = "") {
      const f = filter.toLowerCase();
      listWrap.innerHTML = "";
      const addItem = (name) => {
        const div = document.createElement("div");
        div.className = "dd-item";
        div.textContent = name;
        div.onclick = () => {
          state[side] = name;
          el(side === "source" ? "sourceLangBtn" : "targetLangBtn").textContent = `${name} ▾`;
          if (side === "target") el("outputLangLabel").textContent = name;
          addRecent(name);
          dd.classList.add("hidden");
        };
        listWrap.appendChild(div);
      };
      const addGroup = (title, items) => {
        const filtered = items.filter(n => n.toLowerCase().includes(f));
        if (!filtered.length) return;
        const g = document.createElement("div");
        g.className = "dd-group";
        g.textContent = title;
        listWrap.appendChild(g);
        filtered.forEach(addItem);
      };

      if (side === "source" && "auto detect".includes(f)) addItem("Auto Detect");
      if (state.recent.length) addGroup("Recently Used", state.recent);
      addGroup("Popular", POPULAR);
      addGroup("Indian Languages", LANGS.indian.map(l => l.name));
      addGroup("International Languages", LANGS.international.map(l => l.name));
    }

    draw();
    dd.querySelector("input").oninput = e => draw(e.target.value);
  }

  ["source", "target"].forEach(side => {
    const btn = el(side === "source" ? "sourceLangBtn" : "targetLangBtn");
    const dd = el(side === "source" ? "sourceDropdown" : "targetDropdown");
    btn.onclick = e => {
      e.stopPropagation();
      renderDropdown(side);
      dd.classList.toggle("hidden");
      el(side === "source" ? "targetDropdown" : "sourceDropdown").classList.add("hidden");
    };
  });
  document.addEventListener("click", () => {
    el("sourceDropdown").classList.add("hidden");
    el("targetDropdown").classList.add("hidden");
  });

  // Swap languages
  el("swapBtn").onclick = () => {
    if (state.source === "Auto Detect") return toast("Select a source language first to swap.");
    [state.source, state.target] = [state.target, state.source];
    el("sourceLangBtn").textContent = `${state.source} ▾`;
    el("targetLangBtn").textContent = `${state.target} ▾`;
    el("outputLangLabel").textContent = state.target;
    const prevOut = el("outputText").textContent;
    if (prevOut) {
      el("sourceText").value = prevOut;
      updateCharCount();
    }
  };

  // Multi-language selects
  const defaultMulti = ["Hindi", "Hinglish", "Spanish", "French", "Japanese"];
  document.querySelectorAll(".multi-lang").forEach((sel, idx) => {
    ALL_LANGS.forEach(l => {
      const opt = document.createElement("option");
      opt.value = l.name;
      opt.textContent = l.name;
      if (l.name === defaultMulti[idx]) opt.selected = true;
      sel.appendChild(opt);
    });
  });

  // Mode Tabs
  document.querySelectorAll(".tab").forEach(tab => {
    tab.onclick = () => {
      document.querySelectorAll(".tab").forEach(t => t.classList.remove("active"));
      tab.classList.add("active");
      state.mode = tab.dataset.mode;
      el("regionalBar").classList.toggle("hidden", state.mode !== "regional");
      el("multiSection").classList.toggle("hidden", state.mode !== "multi");
      if (state.mode === "hinglish") {
        state.target = "Hinglish";
        el("targetLangBtn").textContent = "Hinglish ▾";
        el("outputLangLabel").textContent = "Hinglish";
      }
    };
  });

  // Regional Dialect quick-select chips
  document.querySelectorAll(".chip[data-region]").forEach(chip => {
    chip.onclick = () => {
      state.target = chip.dataset.region;
      el("targetLangBtn").textContent = `${state.target} ▾`;
      el("outputLangLabel").textContent = state.target;
      toast(`Regional dialect set to ${state.target}`);
    };
  });

  // Theme toggle
  el("themeToggle").onclick = () => {
    const html = document.documentElement;
    const next = html.dataset.theme === "dark" ? "light" : "dark";
    html.dataset.theme = next;
    el("themeToggle").textContent = next === "dark" ? "🌙" : "☀️";
  };

  // Char count
  function updateCharCount() {
    el("charCount").textContent = `${el("sourceText").value.length} chars`;
  }
  el("sourceText").oninput = updateCharCount;
  updateCharCount();

  // Clear button
  el("clearBtn").onclick = () => {
    el("sourceText").value = "";
    el("outputText").textContent = "";
    el("pronunciationText").textContent = "";
    el("explanationSection").classList.add("hidden");
    updateCharCount();
  };

  // Translate action
  el("translateBtn").onclick = async () => {
    const text = el("sourceText").value.trim();
    if (!text) return toast("Please enter some text first.");

    if (state.mode === "multi") {
      const targets = [...document.querySelectorAll(".multi-lang")].map(s => s.value);
      el("multiResults").innerHTML = "Translating into 5 languages...";
      const r = await fetch("/api/multi-translate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text, targets, tone: el("toneSelect").value }),
      });
      const data = await r.json();
      if (!r.ok) return toast(data.error || "Multi-translate failed");
      el("multiResults").innerHTML = (data.results || []).map(item => `
        <div class="sub-card">
          <h4>${item.language}</h4>
          <div>${item.translation}</div>
          <div class="pronunciation">${item.pronunciation || ""}</div>
        </div>`).join("");
      return;
    }

    el("outputText").textContent = "Translating...";
    el("pronunciationText").textContent = "";
    try {
      const r = await fetch("/api/translate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          text,
          source: state.source,
          target: state.target,
          tone: el("toneSelect").value,
          mode: state.mode,
        }),
      });
      const data = await r.json();
      if (!r.ok) {
        el("outputText").textContent = data.error || "Error";
        return toast(data.error || "Translation failed");
      }
      state.lastTranslation = data.translation || "";
      el("outputText").textContent = state.lastTranslation;
      el("detectedLabel").textContent = data.detected_language || state.source;
      el("pronunciationText").textContent = data.pronunciation || data.notes || "";

      state.history.unshift({ text, translation: state.lastTranslation, target: state.target, time: new Date().toLocaleTimeString() });
      state.history = state.history.slice(0, 20);
      localStorage.setItem("trans_history", JSON.stringify(state.history));
      renderLists();
    } catch (e) {
      el("outputText").textContent = "Network error.";
    }
  };

  // AI Explanation
  el("explainBtn").onclick = async () => {
    const text = el("sourceText").value.trim();
    const translation = el("outputText").textContent.trim();
    if (!text) return toast("Enter text first.");
    el("explanationSection").classList.remove("hidden");
    el("explanationContent").innerHTML = "Analyzing sentence...";

    const r = await fetch("/api/explain", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, translation, target: state.target }),
    });
    const d = await r.json();
    if (!r.ok) return toast(d.error || "Explain failed");
    state.lastExplanation = d;

    const meanings = (d.word_meanings || []).map(m => `<li><b>${m.word}</b>: ${m.meaning}</li>`).join("");
    const examples = (d.examples || []).map(ex => `<li>${ex}</li>`).join("");
    el("explanationContent").innerHTML = `
      <div class="sub-card"><h4>Word Meanings</h4><ul>${meanings}</ul></div>
      <div class="sub-card"><h4>Grammar & Tense</h4><p><b>Tense:</b> ${d.tense || ""}</p><p>${d.grammar || ""}</p></div>
      <div class="sub-card"><h4>Examples</h4><ul>${examples}</ul></div>
      <div class="sub-card"><h4>Synonyms / Antonyms</h4><p><b>Syn:</b> ${(d.synonyms||[]).join(", ")}</p><p><b>Ant:</b> ${(d.antonyms||[]).join(", ")}</p></div>
      <div class="sub-card" style="grid-column: 1 / -1;"><h4>Easy Hinglish Explanation</h4><p>${d.hinglish_explanation || ""}</p></div>
    `;
  };

  // TTS helper
  async function speakText(text, lang = state.target) {
    if (!text) return toast("Nothing to play.");
    const r = await fetch("/api/tts", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        text,
        language: lang,
        gender: el("voiceGender").value,
        speed: parseFloat(el("speedSlider").value),
      }),
    });
    if (!r.ok) return toast("Audio failed.");
    const blob = await r.blob();
    player.src = URL.createObjectURL(blob);
    player.play();
  }

  el("speedSlider").oninput = e => el("speedVal").textContent = `${parseFloat(e.target.value).toFixed(2).replace(/\.00$/, ".0")}x`;
  el("playBtn").onclick = () => speakText(el("outputText").textContent.trim());
  el("pauseBtn").onclick = () => (player.paused ? player.play() : player.pause());
  el("replayBtn").onclick = () => { player.currentTime = 0; player.play(); };
  el("wordByWordBtn").onclick = async () => {
    const words = el("outputText").textContent.trim().split(/\s+/).filter(Boolean).slice(0, 10);
    for (const w of words) {
      await speakText(w);
      await new Promise(res => setTimeout(res, 900));
    }
  };
  el("explainVoiceBtn").onclick = () => {
    const msg = state.lastExplanation?.hinglish_explanation || el("outputText").textContent.trim();
    speakText(msg, "Hinglish");
  };

  // Microphone voice input (Web Speech API)
  el("micBtn").onclick = () => {
    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRec) return toast("Speech recognition not supported in this browser.");
    const rec = new SpeechRec();
    rec.lang = "en-IN";
    rec.onstart = () => { el("micBtn").textContent = "Listening..."; };
    rec.onresult = e => {
      el("sourceText").value = e.results[0][0].transcript;
      updateCharCount();
    };
    rec.onend = () => { el("micBtn").textContent = "🎤 Speak"; };
    rec.start();
  };

  // Copy, Download, Share, Favorite
  el("copyBtn").onclick = () => {
    navigator.clipboard.writeText(el("outputText").textContent);
    toast("Copied!");
  };
  el("downloadBtn").onclick = () => {
    const blob = new Blob([`Original:\n${el("sourceText").value}\n\nTranslation (${state.target}):\n${el("outputText").textContent}`], { type: "text/plain" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "translation.txt";
    a.click();
  };
  el("shareBtn").onclick = async () => {
    const txt = el("outputText").textContent;
    if (navigator.share) await navigator.share({ title: "AI Translation", text: txt });
    else { navigator.clipboard.writeText(txt); toast("Copied for sharing!"); }
  };
  el("favBtn").onclick = () => {
    const item = { text: el("sourceText").value.trim(), translation: el("outputText").textContent.trim(), target: state.target };
    if (!item.translation) return;
    state.favorites.unshift(item);
    localStorage.setItem("trans_favs", JSON.stringify(state.favorites));
    renderLists();
    toast("Added to Favorites!");
  };
  el("clearHistoryBtn").onclick = () => {
    state.history = [];
    localStorage.removeItem("trans_history");
    renderLists();
  };

  function renderLists() {
    el("historyList").innerHTML = state.history.map(h =>
      `<div class="list-item"><b>${h.target}</b> (${h.time})<br>${h.text} → ${h.translation}</div>`
    ).join("") || "<small>No history yet.</small>";
    el("favList").innerHTML = state.favorites.map(f =>
      `<div class="list-item"><b>${f.target}</b><br>${f.text} → ${f.translation}</div>`
    ).join("") || "<small>No favorites yet.</small>";
  }
    // Select-to-Read Aloud toggle
  let selectToRead = false;
  let lastSpokenSelection = "";

 const selectReadBtn = el("selectReadToggle");

  async function syncHotkeyStatus() {
    try {
      const r = await fetch("/api/hotkey/status");
      const d = await r.json();
      selectReadBtn.classList.toggle("active", d.running);
      selectReadBtn.textContent = d.running
        ? "⚡ Ctrl+Alt+E: ON"
        : "⚡ Ctrl+Alt+E: OFF";
    } catch {}
  }

  selectReadBtn.onclick = async () => {
    try {
      const r = await fetch("/api/hotkey/toggle", { method: "POST" });
      const d = await r.json();
      if (!r.ok) return toast(d.error || "Could not toggle Ctrl+Alt+E");
      selectReadBtn.classList.toggle("active", d.running);
      selectReadBtn.textContent = d.running
        ? "⚡ Ctrl+Alt+E: ON"
        : "⚡ Ctrl+Alt+E: OFF";
      toast(
        d.running
          ? "Ctrl+Alt+E is ON! Select text anywhere and press Ctrl+Alt+E."
          : "Ctrl+Alt+E turned OFF."
      );
    } catch {
      toast("Failed to reach backend.");
    }
  };

  syncHotkeyStatus();


  document.addEventListener("mouseup", () => {
    if (!selectToRead) return;
    const selected = window.getSelection().toString().trim();
    if (!selected || selected === lastSpokenSelection) return;
    lastSpokenSelection = selected;

    // Auto-detect Hindi (Devanagari) vs current target/English voice
    const hasHindi = /[\u0900-\u097F]/.test(selected);
    const lang = hasHindi ? "Hindi" : state.target || "English";
    speakText(selected, lang);
  });

  renderLists();
})();
