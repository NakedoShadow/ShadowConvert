/**
 * Shadow Convert — Frontend Logic
 * Shadows Company — ADA System
 */

const CONVERSIONS = {
    pdf:  ["jpg", "png", "docx", "txt"],
    jpg:  ["pdf", "png", "webp"],
    jpeg: ["pdf", "png", "webp"],
    png:  ["pdf", "jpg", "webp"],
    webp: ["pdf", "jpg", "png"],
    gif:  ["pdf", "jpg", "png"],
    bmp:  ["pdf", "jpg", "png"],
    tiff: ["pdf", "jpg", "png"],
    docx: ["pdf", "txt"],
    txt:  ["pdf"],
};

const IMAGE_OUTPUTS = new Set(["jpg", "png", "webp"]);

// ── State ──────────────────────────────────────

let state = {
    sourceFormat: "pdf",
    targetFormat: "jpg",
    quality: "screen",
    seal: true,
    file: null,
    mergeFiles: [],
    tab: "convert",
};

// ── DOM refs ───────────────────────────────────

const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => document.querySelectorAll(sel);

const dropZone = $("#dropZone");
const fileInput = $("#fileInput");
const filePreview = $("#filePreview");
const fileName = $("#fileName");
const fileMeta = $("#fileMeta");
const btnConvert = $("#btnConvert");
const progressBar = $("#progressBar");
const progressFill = $("#progressFill");
const results = $("#results");
const resultFiles = $("#resultFiles");
const targetSelector = $("#targetSelector");
const qualityBar = $("#qualityBar");
const toast = $("#toast");

// ── Tabs ───────────────────────────────────────

$$(".nav-tab").forEach((tab) => {
    tab.addEventListener("click", () => {
        $$(".nav-tab").forEach((t) => t.classList.remove("active"));
        tab.classList.add("active");
        state.tab = tab.dataset.tab;
        $("#tab-convert").style.display = state.tab === "convert" ? "block" : "none";
        $("#tab-merge").style.display = state.tab === "merge" ? "block" : "none";
    });
});

// ── Conversion cards ───────────────────────────

$$(".conv-card").forEach((card) => {
    card.addEventListener("click", () => {
        $$(".conv-card").forEach((c) => c.classList.remove("active"));
        card.classList.add("active");
        state.sourceFormat = card.dataset.from;
        state.targetFormat = card.dataset.defaultTo;
        updateTargetSelector();
        updateAcceptFilter();
        resetFile();
    });
});

function updateTargetSelector() {
    const targets = CONVERSIONS[state.sourceFormat] || [];
    targetSelector.innerHTML = targets
        .map(
            (t) =>
                `<button class="target-btn ${t === state.targetFormat ? "active" : ""}" data-target="${t}">.${t.toUpperCase()}</button>`
        )
        .join("");

    targetSelector.querySelectorAll(".target-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
            targetSelector.querySelectorAll(".target-btn").forEach((b) => b.classList.remove("active"));
            btn.classList.add("active");
            state.targetFormat = btn.dataset.target;
            updateQualityBar();
        });
    });

    updateQualityBar();
}

function updateQualityBar() {
    qualityBar.style.display = IMAGE_OUTPUTS.has(state.targetFormat) ? "flex" : "none";
}

function updateAcceptFilter() {
    const fmt = state.sourceFormat;
    const acceptMap = {
        pdf: ".pdf",
        jpg: ".jpg,.jpeg",
        jpeg: ".jpg,.jpeg",
        png: ".png",
        webp: ".webp",
        gif: ".gif",
        bmp: ".bmp",
        tiff: ".tiff,.tif",
        docx: ".docx",
        txt: ".txt",
    };

    // For image→X conversions, accept all image types
    if (["jpg", "jpeg", "png", "webp", "gif", "bmp", "tiff"].includes(fmt)) {
        fileInput.accept = ".jpg,.jpeg,.png,.webp,.gif,.bmp,.tiff,.tif";
    } else {
        fileInput.accept = acceptMap[fmt] || "";
    }
}

// ── Quality buttons ────────────────────────────

$$(".quality-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
        $$(".quality-btn").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        state.quality = btn.dataset.q;
    });
});

// ── Seal toggle ────────────────────────────────

const sealToggle = $("#sealToggle");
sealToggle.addEventListener("click", () => {
    state.seal = !state.seal;
    sealToggle.classList.toggle("active", state.seal);
    sealToggle.textContent = state.seal ? "◆ Actif" : "◇ Inactif";
    sealToggle.dataset.seal = state.seal;
});

// ── Drop zone ──────────────────────────────────

dropZone.addEventListener("click", () => fileInput.click());
$("#btnBrowse").addEventListener("click", (e) => {
    e.stopPropagation();
    fileInput.click();
});

dropZone.addEventListener("dragover", (e) => {
    e.preventDefault();
    dropZone.classList.add("dragover");
});

dropZone.addEventListener("dragleave", () => {
    dropZone.classList.remove("dragover");
});

dropZone.addEventListener("drop", (e) => {
    e.preventDefault();
    dropZone.classList.remove("dragover");
    if (e.dataTransfer.files.length) handleFile(e.dataTransfer.files[0]);
});

fileInput.addEventListener("change", () => {
    if (fileInput.files.length) handleFile(fileInput.files[0]);
});

function handleFile(file) {
    const ext = file.name.split(".").pop().toLowerCase();

    // Auto-detect source format from file
    if (CONVERSIONS[ext]) {
        state.sourceFormat = ext;
        // Update active card if possible
        $$(".conv-card").forEach((c) => c.classList.remove("active"));
        // Find matching card
        const matchCard = [...$$(".conv-card")].find(
            (c) => c.dataset.from === ext || (["jpg", "jpeg", "png", "webp", "gif", "bmp", "tiff"].includes(ext) && ["jpg", "jpeg", "png", "webp", "gif", "bmp", "tiff"].includes(c.dataset.from))
        );
        if (matchCard) matchCard.classList.add("active");

        // Set default target
        const targets = CONVERSIONS[ext];
        if (targets && !targets.includes(state.targetFormat)) {
            state.targetFormat = targets[0];
        }
        updateTargetSelector();
    }

    if (file.size > 50 * 1024 * 1024) {
        showToast("Fichier trop volumineux (max 50 MB)", "error");
        return;
    }

    state.file = file;
    fileName.textContent = file.name;
    fileMeta.textContent = formatSize(file.size) + " — " + ext.toUpperCase();
    filePreview.classList.add("visible");
    dropZone.style.display = "none";
    btnConvert.disabled = false;
    results.classList.remove("visible");
}

function resetFile() {
    state.file = null;
    fileInput.value = "";
    filePreview.classList.remove("visible");
    dropZone.style.display = "";
    btnConvert.disabled = true;
    results.classList.remove("visible");
    progressBar.classList.remove("visible");
}

$("#btnRemove").addEventListener("click", resetFile);

// ── Convert ────────────────────────────────────

btnConvert.addEventListener("click", async () => {
    if (!state.file) return;

    btnConvert.disabled = true;
    btnConvert.classList.add("loading");
    btnConvert.innerHTML = "<span>⏳</span> Conversion en cours...";
    progressBar.classList.add("visible");
    progressFill.style.width = "30%";
    results.classList.remove("visible");

    const formData = new FormData();
    formData.append("file", state.file);
    formData.append("target", state.targetFormat);
    formData.append("quality", state.quality);
    formData.append("seal", state.seal);
    const sourceUrl = ($("#sourceUrl") || {}).value || "";
    if (sourceUrl) formData.append("source_url", sourceUrl);

    try {
        progressFill.style.width = "60%";
        const resp = await fetch("/api/convert", { method: "POST", body: formData });
        const data = await resp.json();
        progressFill.style.width = "100%";

        if (!data.ok) {
            showToast(data.error || "Erreur de conversion", "error");
            resetConvertButton();
            return;
        }

        showResults(data.job_id, data.files);
        showToast(`${data.count} fichier(s) converti(s)`, "success");
    } catch (err) {
        showToast("Erreur reseau: " + err.message, "error");
    }

    resetConvertButton();
});

function resetConvertButton() {
    btnConvert.disabled = false;
    btnConvert.classList.remove("loading");
    btnConvert.innerHTML = "<span>⚡</span> Convertir";
    setTimeout(() => {
        progressBar.classList.remove("visible");
        progressFill.style.width = "0%";
    }, 500);
}

function showResults(jobId, files) {
    resultFiles.innerHTML = files
        .map(
            (f) => `
        <div class="result-file">
            <div class="file-icon">${getIcon(f)}</div>
            <div class="file-name">${f}</div>
            <a class="btn-dl" href="/api/download/${jobId}/${f}" download>⬇ Telecharger</a>
        </div>`
        )
        .join("");

    $("#btnDownloadAll").href = `/api/download-all/${jobId}`;
    results.classList.add("visible");
}

// ── Merge ──────────────────────────────────────

const mergeDropZone = $("#mergeDropZone");
const mergeFileInput = $("#mergeFileInput");
const mergeList = $("#mergeList");
const btnMerge = $("#btnMerge");
const mergeResults = $("#mergeResults");
const mergeResultFiles = $("#mergeResultFiles");

mergeDropZone.addEventListener("click", () => mergeFileInput.click());
$("#btnMergeBrowse").addEventListener("click", (e) => {
    e.stopPropagation();
    mergeFileInput.click();
});

mergeDropZone.addEventListener("dragover", (e) => {
    e.preventDefault();
    mergeDropZone.classList.add("dragover");
});
mergeDropZone.addEventListener("dragleave", () => mergeDropZone.classList.remove("dragover"));

mergeDropZone.addEventListener("drop", (e) => {
    e.preventDefault();
    mergeDropZone.classList.remove("dragover");
    addMergeFiles(e.dataTransfer.files);
});

mergeFileInput.addEventListener("change", () => {
    addMergeFiles(mergeFileInput.files);
    mergeFileInput.value = "";
});

function addMergeFiles(fileList) {
    for (const f of fileList) {
        if (f.name.toLowerCase().endsWith(".pdf")) {
            state.mergeFiles.push(f);
        } else {
            showToast(`${f.name} n'est pas un PDF`, "error");
        }
    }
    renderMergeList();
}

function renderMergeList() {
    if (state.mergeFiles.length === 0) {
        mergeList.classList.remove("visible");
        btnMerge.disabled = true;
        return;
    }

    mergeList.classList.add("visible");
    mergeList.innerHTML = state.mergeFiles
        .map(
            (f, i) => `
        <div class="merge-item">
            <span class="idx">#${i + 1}</span>
            <span class="name">${f.name}</span>
            <span style="font-size:11px;color:var(--text-muted)">${formatSize(f.size)}</span>
            <button class="btn-remove" onclick="removeMergeFile(${i})" title="Retirer">✕</button>
        </div>`
        )
        .join("");

    btnMerge.disabled = state.mergeFiles.length < 2;
}

window.removeMergeFile = function (idx) {
    state.mergeFiles.splice(idx, 1);
    renderMergeList();
};

btnMerge.addEventListener("click", async () => {
    if (state.mergeFiles.length < 2) return;

    btnMerge.disabled = true;
    btnMerge.classList.add("loading");
    btnMerge.innerHTML = "<span>⏳</span> Fusion en cours...";

    const mpb = $("#mergeProgressBar");
    const mpf = $("#mergeProgressFill");
    mpb.classList.add("visible");
    mpf.style.width = "40%";

    const formData = new FormData();
    state.mergeFiles.forEach((f) => formData.append("files", f));

    try {
        mpf.style.width = "70%";
        const resp = await fetch("/api/merge", { method: "POST", body: formData });
        const data = await resp.json();
        mpf.style.width = "100%";

        if (!data.ok) {
            showToast(data.error || "Erreur de fusion", "error");
        } else {
            mergeResultFiles.innerHTML = data.files
                .map(
                    (f) => `
                <div class="result-file">
                    <div class="file-icon">📄</div>
                    <div class="file-name">${f}</div>
                    <a class="btn-dl" href="/api/download/${data.job_id}/${f}" download>⬇ Telecharger</a>
                </div>`
                )
                .join("");
            mergeResults.classList.add("visible");
            showToast("PDF fusionnes avec succes", "success");
        }
    } catch (err) {
        showToast("Erreur reseau: " + err.message, "error");
    }

    btnMerge.disabled = false;
    btnMerge.classList.remove("loading");
    btnMerge.innerHTML = "<span>🔗</span> Fusionner";
    setTimeout(() => {
        mpb.classList.remove("visible");
        mpf.style.width = "0%";
    }, 500);
});

// ── Helpers ────────────────────────────────────

function formatSize(bytes) {
    if (bytes < 1024) return bytes + " B";
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + " KB";
    return (bytes / (1024 * 1024)).toFixed(1) + " MB";
}

function getIcon(filename) {
    const ext = filename.split(".").pop().toLowerCase();
    const icons = {
        pdf: "📄", jpg: "🖼️", jpeg: "🖼️", png: "🖼️", webp: "🖼️",
        docx: "📝", txt: "📃", zip: "📦",
    };
    return icons[ext] || "📎";
}

function showToast(msg, type = "error") {
    toast.textContent = msg;
    toast.className = "toast " + type + " visible";
    setTimeout(() => toast.classList.remove("visible"), 3500);
}

// ── Init ───────────────────────────────────────

updateTargetSelector();
updateAcceptFilter();
