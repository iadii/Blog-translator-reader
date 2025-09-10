const statusEl = document.getElementById("status");
const player = document.getElementById("player");
const audioEl = document.getElementById("audio");
const playBtn = document.getElementById("play");
const seek = document.getElementById("seek");
const curEl = document.getElementById("current");
const durEl = document.getElementById("duration");
const titleEl = document.getElementById("track-title");
const modeSel = document.getElementById("mode");
const modeCtrl = document.getElementById("mode-ctrl");
const modeBtn = document.getElementById("mode-dd");
const modeText = document.getElementById("mode-dd-text");
const modeList = document.getElementById("mode-list");

function openModeMenu() {
  modeCtrl.classList.add("open");
  modeBtn.setAttribute("aria-expanded", "true");
}
function closeModeMenu() {
  modeCtrl.classList.remove("open");
  modeBtn.setAttribute("aria-expanded", "false");
}
function setMode(value, label) {
  modeSel.value = value;
  modeText.textContent = label;
  [...modeList.querySelectorAll("[role=option]")].forEach((li) =>
    li.setAttribute(
      "aria-selected",
      (li.dataset.value || "") === (value || "") ? "true" : "false"
    )
  );
  closeModeMenu();
}
modeBtn.addEventListener("click", () => {
  modeCtrl.classList.contains("open") ? closeModeMenu() : openModeMenu();
});
document.addEventListener("click", (e) => {
  if (!modeCtrl.contains(e.target)) closeModeMenu();
});
modeList.addEventListener("click", (e) => {
  const li = e.target.closest("[role=option]");
  if (!li) return;
  setMode(li.dataset.value || "", li.textContent.trim());
});
modeBtn.addEventListener("keydown", (e) => {
  if (e.key === "Enter" || e.key === " ") {
    e.preventDefault();
    modeCtrl.classList.contains("open") ? closeModeMenu() : openModeMenu();
  }
  if (e.key === "Escape") {
    closeModeMenu();
  }
});
// Initialize with current select value (default: Auto)
(function initMode() {
  const v = modeSel.value || "";
  const opt =
    modeList.querySelector(`[data-value="${v}"]`) ||
    modeList.querySelector('[data-value=""]');
  if (opt) setMode(v, opt.textContent.trim());
})();

function setStatus(msg, cls = "") {
  statusEl.textContent = msg || "";
  statusEl.className = "status " + (cls || "");
}

function fmtTime(sec) {
  if (!isFinite(sec)) return "0:00";
  const m = Math.floor(sec / 60);
  const s = Math.floor(sec % 60);
  return `${m}:${s.toString().padStart(2, "0")}`;
}

function wirePlayer() {
  audioEl.addEventListener("loadedmetadata", () => {
    durEl.textContent = fmtTime(audioEl.duration || 0);
  });
  audioEl.addEventListener("timeupdate", () => {
    curEl.textContent = fmtTime(audioEl.currentTime || 0);
    if (audioEl.duration) {
      seek.value = String((audioEl.currentTime / audioEl.duration) * 100);
    }
  });
  playBtn.addEventListener("click", () => {
    if (!audioEl.src) {
      setStatus(
        "No audio loaded yet. Submit a URL, text, or PDF to generate audio.",
        "err"
      );
      return;
    }
    if (audioEl.paused) audioEl.play();
    else audioEl.pause();
  });
  audioEl.addEventListener("play", () => {
    playBtn.textContent = "Pause";
  });
  audioEl.addEventListener("pause", () => {
    playBtn.textContent = "Play";
  });
  seek.addEventListener("input", () => {
    if (audioEl.duration) {
      audioEl.currentTime = (seek.value / 100) * audioEl.duration;
    }
  });
}
wirePlayer();

async function readJson(res) {
  const ct = res.headers.get("content-type") || "";
  if (ct.includes("application/json")) {
    return await res.json();
  }
  const text = await res.text();
  throw new Error(
    text && text.trim()
      ? text.trim().slice(0, 500)
      : `HTTP ${res.status} ${res.statusText}`
  );
}

// 1) URL form
const frmUrl = document.getElementById("frm-url");
const urlInput = document.getElementById("url");
frmUrl.addEventListener("submit", async (e) => {
  e.preventDefault();
  const url = urlInput.value.trim();
  if (!url) return;
  setStatus("Processing URL...");
  try {
    const res = await fetch("/api/synthesize", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url, mode: modeSel.value || null }),
    });
    const data = await readJson(res);
    if (!res.ok || !data.ok)
      throw new Error(data.error || `HTTP ${res.status}`);
    setStatus("Done!", "ok");
    player.style.display = "flex";
    audioEl.src = data.audio_url;
    audioEl.load();
    titleEl.textContent = "Generated audio";
  } catch (err) {
    setStatus(err.message || "Request failed", "err");
  }
});

// 2) Text form
const frmText = document.getElementById("frm-text");
const textInput = document.getElementById("text");
frmText.addEventListener("submit", async (e) => {
  e.preventDefault();
  const text = textInput.value.trim();
  if (!text) return setStatus("Please enter some text.", "err");
  setStatus("Processing text...");
  try {
    const formData = new FormData();
    formData.append("text", text);
    if (modeSel.value) formData.append("mode", modeSel.value);
    const res = await fetch("/api/synthesize-text", {
      method: "POST",
      body: formData,
    });
    const data = await readJson(res);
    if (!res.ok || !data.ok)
      throw new Error(data.error || `HTTP ${res.status}`);
    setStatus("Done!", "ok");
    player.style.display = "flex";
    audioEl.src = data.audio_url;
    audioEl.load();
    titleEl.textContent = "Generated audio";
  } catch (err) {
    setStatus(err.message || "Request failed", "err");
  }
});

// 3) Drag & drop PDF
const dropzone = document.getElementById("dropzone");
const pdfInput = document.getElementById("pdf-input");

dropzone.addEventListener("click", () => pdfInput.click());

["dragenter", "dragover"].forEach((evt) => {
  dropzone.addEventListener(evt, (e) => {
    e.preventDefault();
    e.stopPropagation();
    dropzone.classList.add("dragover");
  });
});

["dragleave", "drop"].forEach((evt) => {
  dropzone.addEventListener(evt, (e) => {
    e.preventDefault();
    e.stopPropagation();
    dropzone.classList.remove("dragover");
  });
});

dropzone.addEventListener("drop", async (e) => {
  const file = e.dataTransfer.files[0];
  if (!file) return;
  await uploadPdf(file);
});
pdfInput.addEventListener("change", async (e) => {
  const file = e.target.files[0];
  if (!file) return;
  await uploadPdf(file);
});

async function uploadPdf(file) {
  if (
    file.type !== "application/pdf" &&
    !file.name.toLowerCase().endsWith(".pdf")
  )
    return setStatus("Please select a PDF file.", "err");
  setStatus("Uploading and processing PDF...");
  try {
    const formData = new FormData();
    formData.append("file", file);
    if (modeSel.value) formData.append("mode", modeSel.value);
    const res = await fetch("/api/synthesize-pdf", {
      method: "POST",
      body: formData,
    });
    const data = await readJson(res);
    if (!res.ok || !data.ok)
      throw new Error(data.error || `HTTP ${res.status}`);
    setStatus("Done!", "ok");
    player.style.display = "flex";
    audioEl.src = data.audio_url;
    audioEl.load();
    titleEl.textContent = "Generated audio";
  } catch (err) {
    setStatus(err.message || "Request failed", "err");
  }
}
