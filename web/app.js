(function () {
  "use strict";

  const { AnonymizerEngine } = window.LLManonEngine;
  const engine = new AnonymizerEngine();

  const MAX_IMPORT_BYTES = 5 * 1024 * 1024; // 5 MB safety limit in RAM

  const inputShell = document.getElementById("input-shell");
  const inputBackdrop = document.getElementById("input-backdrop");
  const inputText = document.getElementById("input-text");
  const inputMeta = document.getElementById("input-meta");
  const inputFileBadge = document.getElementById("input-file-badge");
  const fileInput = document.getElementById("file-input");
  const outputView = document.getElementById("output-view");
  const statusCounter = document.getElementById("status-counter");
  const statusBreakdown = document.getElementById("status-breakdown");
  const feedbackMsg = document.getElementById("feedback-msg");

  const btnImport = document.getElementById("btn-import");
  const btnManual = document.getElementById("btn-manual");
  const btnScroll = document.getElementById("btn-scroll");
  const btnDiff = document.getElementById("btn-diff");
  const btnReset = document.getElementById("btn-reset");
  const btnDeanon = document.getElementById("btn-deanon");
  const btnAnon = document.getElementById("btn-anon");
  const btnCopy = document.getElementById("btn-copy");
  const btnDownload = document.getElementById("btn-download");

  const popoverWraps = Array.from(document.querySelectorAll("[data-popover-wrap]"));

  const exclusionsBtn = document.getElementById("exclusions-btn");
  const exclusionsDialog = document.getElementById("exclusions-dialog");
  const exclusionsList = document.getElementById("exclusions-list");
  const exclusionsEmpty = document.getElementById("exclusions-empty");
  const btnCloseExcl = document.getElementById("btn-close-excl");
  const btnDoneExcl = document.getElementById("btn-done-excl");
  const btnClearExcl = document.getElementById("btn-clear-excl");

  const state = {
    syncScroll: true,
    showDiff: true,
    syncing: false,
    lastMode: null,
    lastOutput: "",
    lastInputHl: [],
    lastOutputHl: [],
    inputSpans: [],
    inputDirty: false,
    importedFileName: null,
    dragDepth: 0,
    pointerDownPos: null,
    feedbackTimer: null,
    copyBtnTimer: null,
  };

  function showFeedback(message) {
    if (state.feedbackTimer !== null) {
      window.clearTimeout(state.feedbackTimer);
      state.feedbackTimer = null;
    }
    feedbackMsg.textContent = message;
    if (message) {
      state.feedbackTimer = window.setTimeout(() => {
        feedbackMsg.textContent = "";
        state.feedbackTimer = null;
      }, 2400);
    }
  }

  function resetCopyButtonLabel() {
    if (state.copyBtnTimer !== null) {
      window.clearTimeout(state.copyBtnTimer);
      state.copyBtnTimer = null;
    }
    btnCopy.textContent = "Copy output";
    btnCopy.classList.remove("is-copied");
  }

  function updateFileBadge() {
    if (state.importedFileName) {
      inputFileBadge.textContent = state.importedFileName;
      inputFileBadge.classList.remove("is-hidden");
    } else {
      inputFileBadge.textContent = "";
      inputFileBadge.classList.add("is-hidden");
    }
  }

  function renderTokenBreakdown() {
    if (!statusBreakdown) {
      return;
    }
    const entries = engine.getTokenBreakdown();
    statusBreakdown.textContent = "";
    if (entries.length === 0) {
      statusBreakdown.textContent = "No variables in memory yet.";
      return;
    }
    const frag = document.createDocumentFragment();
    for (let i = 0; i < entries.length; i += 1) {
      const label = entries[i][0];
      const count = entries[i][1];
      if (i > 0) {
        const sep = document.createElement("span");
        sep.className = "breakdown-sep";
        sep.textContent = "·";
        frag.appendChild(sep);
      }
      const chip = document.createElement("span");
      chip.className = "breakdown-chip";

      const num = document.createElement("span");
      num.className = "breakdown-count";
      num.textContent = String(count);

      chip.appendChild(num);
      chip.appendChild(document.createTextNode(" " + label));
      frag.appendChild(chip);
    }
    statusBreakdown.appendChild(frag);
  }

  function updateCounters() {
    const stats = engine.getStats();
    const label = stats.variableCount === 1 ? "variable" : "variables";
    statusCounter.textContent = stats.variableCount + " " + label + " in memory";
    statusCounter.classList.toggle("has-vars", stats.variableCount > 0);
    renderTokenBreakdown();

    exclusionsBtn.textContent = "Exclusions: " + stats.exclusionCount;
    exclusionsBtn.classList.toggle("has-exclusions", stats.exclusionCount > 0);

    const len = inputText.value.length;
    inputMeta.textContent = len + (len === 1 ? " char" : " chars");
  }

  function renderExclusionsList() {
    const items = engine.getExclusions();
    exclusionsList.textContent = "";
    exclusionsEmpty.classList.toggle("is-hidden", items.length > 0);

    const frag = document.createDocumentFragment();
    for (let i = 0; i < items.length; i += 1) {
      const value = items[i];
      const li = document.createElement("li");
      li.className = "exclusion-item";

      const span = document.createElement("span");
      span.className = "exclusion-value";
      span.textContent = value;

      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "pill-btn pill-btn-sm";
      btn.textContent = "Restore";
      btn.addEventListener("click", () => {
        engine.removeExclusion(value);
        renderExclusionsList();
        updateCounters();
        if (inputText.value) {
          doAnon();
        }
      });

      li.appendChild(span);
      li.appendChild(btn);
      frag.appendChild(li);
    }
    exclusionsList.appendChild(frag);
  }

  // Compute non-overlapping highlight spans by priority: manual > excluded > primary
  function computeHighlightSpans(text, groups) {
    if (!text) {
      return [];
    }
    const len = text.length;
    const occupied = new Uint8Array(len);
    const spans = [];

    for (let g = 0; g < groups.length; g += 1) {
      const group = groups[g];
      const needles = Array.from(
        new Set(
          (group.needles || []).filter((n) => typeof n === "string" && n.length >= (group.minLen || 1))
        )
      ).sort((a, b) => b.length - a.length);

      if (needles.length === 0) {
        continue;
      }

      const haystack = group.caseInsensitive ? text.toLowerCase() : text;
      for (let i = 0; i < needles.length; i += 1) {
        const needle = needles[i];
        const query = group.caseInsensitive ? needle.toLowerCase() : needle;
        let idx = haystack.indexOf(query, 0);

        while (idx !== -1) {
          const end = idx + query.length;
          let free = true;
          for (let pos = idx; pos < end; pos += 1) {
            if (occupied[pos] !== 0) {
              free = false;
              break;
            }
          }
          if (free) {
            for (let pos = idx; pos < end; pos += 1) {
              occupied[pos] = 1;
            }
            spans.push({
              start: idx,
              end: end,
              kind: group.kind,
              className: group.className,
              value: text.slice(idx, end),
            });
          }
          idx = haystack.indexOf(query, idx + 1);
        }
      }
    }

    spans.sort((a, b) => a.start - b.start);
    return spans;
  }

  function renderHighlightedNode(container, text, spans, trailingSentinel) {
    container.textContent = "";
    const frag = document.createDocumentFragment();
    let cursor = 0;

    for (let i = 0; i < spans.length; i += 1) {
      const span = spans[i];
      if (span.start > cursor) {
        frag.appendChild(document.createTextNode(text.slice(cursor, span.start)));
      }
      const mark = document.createElement("mark");
      mark.className = span.className;
      mark.textContent = text.slice(span.start, span.end);
      frag.appendChild(mark);
      cursor = span.end;
    }

    if (cursor < text.length) {
      frag.appendChild(document.createTextNode(text.slice(cursor)));
    }

    // Preserve matching scroll height when text ends with a trailing newline
    if (trailingSentinel && text.endsWith("\n")) {
      frag.appendChild(document.createTextNode(" "));
    }

    container.appendChild(frag);
  }

  function syncBackdropScroll() {
    inputBackdrop.scrollTop = inputText.scrollTop;
    inputBackdrop.scrollLeft = inputText.scrollLeft;
  }

  function renderViews() {
    const src = inputText.value;
    const out = state.lastOutput;

    if (state.showDiff && !state.inputDirty && state.lastMode !== null) {
      const inputGroups = [];
      if (state.lastMode === "anon") {
        inputGroups.push({
          kind: "manual",
          className: "hl-manual",
          needles: engine.getManualOrigs(),
          minLen: 1,
          caseInsensitive: false,
        });
        inputGroups.push({
          kind: "excluded",
          className: "hl-excluded",
          needles: engine.getExclusions(),
          minLen: 3,
          caseInsensitive: true,
        });
        inputGroups.push({
          kind: "diff",
          className: "hl-red",
          needles: state.lastInputHl,
          minLen: 3,
          caseInsensitive: false,
        });
      } else {
        inputGroups.push({
          kind: "manual",
          className: "hl-manual",
          needles: engine.getManualTokens(),
          minLen: 1,
          caseInsensitive: false,
        });
        inputGroups.push({
          kind: "diff",
          className: "hl-red",
          needles: state.lastInputHl,
          minLen: 1,
          caseInsensitive: false,
        });
      }

      state.inputSpans = computeHighlightSpans(src, inputGroups);
      renderHighlightedNode(inputBackdrop, src, state.inputSpans, true);
      inputShell.classList.toggle("diff-active", state.inputSpans.length > 0);
      syncBackdropScroll();
    } else {
      state.inputSpans = [];
      inputBackdrop.textContent = "";
      inputShell.classList.remove("diff-active");
    }

    if (!out) {
      outputView.textContent = "Anonymized or deanonymized output will appear here.";
      outputView.classList.add("is-empty");
    } else {
      outputView.classList.remove("is-empty");
      if (state.showDiff && state.lastMode !== null) {
        const outputGroups = [];
        if (state.lastMode === "anon") {
          outputGroups.push({
            kind: "manual",
            className: "hl-manual",
            needles: engine.getManualTokens(),
            minLen: 1,
            caseInsensitive: false,
          });
        } else {
          outputGroups.push({
            kind: "manual",
            className: "hl-manual",
            needles: engine.getManualOrigs(),
            minLen: 1,
            caseInsensitive: false,
          });
        }
        outputGroups.push({
          kind: "diff",
          className: "hl-green",
          needles: state.lastOutputHl,
          minLen: 1,
          caseInsensitive: false,
        });

        const outSpans = computeHighlightSpans(out, outputGroups);
        renderHighlightedNode(outputView, out, outSpans, false);
      } else {
        outputView.textContent = out;
      }
    }

    updateCounters();
  }

  function doAnon() {
    const res = engine.anonymize(inputText.value);
    state.lastMode = "anon";
    state.lastOutput = res.output;
    state.lastInputHl = res.usedOrigs;
    state.lastOutputHl = res.usedTokens;
    state.inputDirty = false;
    renderViews();
  }

  function doDeanon() {
    const res = engine.deanonymize(inputText.value);
    state.lastMode = "deanon";
    state.lastOutput = res.output;
    state.lastInputHl = res.matchedTokens;
    state.lastOutputHl = res.restoredValues;
    state.inputDirty = false;
    renderViews();
  }

  function doManual() {
    const start = inputText.selectionStart;
    const end = inputText.selectionEnd;
    if (start === end) {
      showFeedback("Select a text span in INPUT first.");
      return;
    }
    const selected = inputText.value.slice(start, end);
    const tok = engine.addManual(selected);
    if (!tok) {
      return;
    }
    renderExclusionsList();
    doAnon();
    showFeedback("Manually masked: " + tok);
  }

  function resetRam() {
    engine.reset();
    inputText.value = "";
    fileInput.value = "";
    state.lastMode = null;
    state.lastOutput = "";
    state.lastInputHl = [];
    state.lastOutputHl = [];
    state.inputSpans = [];
    state.inputDirty = false;
    state.importedFileName = null;
    resetCopyButtonLabel();
    updateFileBadge();
    if (exclusionsDialog.open) {
      exclusionsDialog.close();
    }
    renderExclusionsList();
    renderViews();
    showFeedback("RAM cleared");
  }

  function copyOutput() {
    if (!state.lastOutput) {
      showFeedback("No output to copy.");
      return;
    }
    if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
      navigator.clipboard.writeText(state.lastOutput).then(
        () => {
          resetCopyButtonLabel();
          btnCopy.textContent = "Copied!";
          btnCopy.classList.add("is-copied");
          state.copyBtnTimer = window.setTimeout(() => {
            resetCopyButtonLabel();
          }, 1500);
        },
        () => showFeedback("Unable to access clipboard")
      );
      return;
    }
    showFeedback("Manual copy required in this browser");
  }

  function buildDownloadFilename() {
    const suffix = state.lastMode === "deanon" ? "restored" : "anonymized";
    if (!state.importedFileName) {
      return "llmanon-" + suffix + ".txt";
    }
    const raw = state.importedFileName.replace(/[\\/:*?"<>|]/g, "_");
    const dotIdx = raw.lastIndexOf(".");
    if (dotIdx > 0 && dotIdx < raw.length - 1) {
      return raw.slice(0, dotIdx) + "." + suffix + raw.slice(dotIdx);
    }
    return raw + "." + suffix + ".txt";
  }

  function downloadOutput() {
    if (!state.lastOutput) {
      showFeedback("No output to download.");
      return;
    }
    const filename = buildDownloadFilename();
    const blob = new Blob([state.lastOutput], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    showFeedback("Downloaded " + filename);
  }

  function loadLocalFile(file) {
    if (!file) {
      return;
    }
    if (file.size > MAX_IMPORT_BYTES) {
      showFeedback("File too large (max 5 MB in RAM).");
      return;
    }
    const reader = new FileReader();
    reader.onload = () => {
      const content = typeof reader.result === "string" ? reader.result : "";
      inputText.value = content;
      state.importedFileName = file.name || "local-file.txt";
      state.inputDirty = true;
      state.inputSpans = [];
      inputBackdrop.textContent = "";
      inputShell.classList.remove("diff-active");
      updateFileBadge();
      updateCounters();
      showFeedback("Loaded in RAM: " + state.importedFileName);
    };
    reader.onerror = () => {
      showFeedback("Unable to read local file.");
    };
    reader.readAsText(file, "utf-8");
  }

  function syncPanelScroll(source, target) {
    if (!state.syncScroll || state.syncing) {
      return;
    }
    state.syncing = true;
    const maxSrc = Math.max(1, source.scrollHeight - source.clientHeight);
    const ratio = source.scrollTop / maxSrc;
    const maxDst = Math.max(0, target.scrollHeight - target.clientHeight);
    target.scrollTop = Math.round(ratio * maxDst);
    if (target === inputText) {
      syncBackdropScroll();
    }
    window.requestAnimationFrame(() => {
      state.syncing = false;
    });
  }

  // Topbar info popovers (hover on desktop, click to pin/toggle for mobile & desktop)
  function closeAllPopovers(exceptWrap) {
    for (let i = 0; i < popoverWraps.length; i += 1) {
      const wrap = popoverWraps[i];
      if (wrap === exceptWrap) {
        continue;
      }
      wrap.classList.remove("is-open");
      const trig = wrap.querySelector("[data-popover-trigger]");
      if (trig) {
        trig.setAttribute("aria-expanded", "false");
      }
    }
  }

  for (let i = 0; i < popoverWraps.length; i += 1) {
    const wrap = popoverWraps[i];
    const trigger = wrap.querySelector("[data-popover-trigger]");
    if (!trigger) {
      continue;
    }
    trigger.addEventListener("click", (event) => {
      event.stopPropagation();
      const willOpen = !wrap.classList.contains("is-open");
      closeAllPopovers(willOpen ? wrap : null);
      wrap.classList.toggle("is-open", willOpen);
      trigger.setAttribute("aria-expanded", String(willOpen));
    });
  }

  document.addEventListener("click", (event) => {
    for (let i = 0; i < popoverWraps.length; i += 1) {
      if (popoverWraps[i].contains(event.target)) {
        return;
      }
    }
    closeAllPopovers(null);
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      closeAllPopovers(null);
    }
  });

  // Local file import via button & drag-and-drop (FileReader, 100% RAM)
  btnImport.addEventListener("click", () => {
    fileInput.value = "";
    fileInput.click();
  });

  fileInput.addEventListener("change", () => {
    if (fileInput.files && fileInput.files.length > 0) {
      loadLocalFile(fileInput.files[0]);
      fileInput.value = "";
    }
  });

  function hasDraggedFiles(event) {
    return (
      event.dataTransfer &&
      event.dataTransfer.types &&
      Array.prototype.indexOf.call(event.dataTransfer.types, "Files") !== -1
    );
  }

  inputShell.addEventListener("dragenter", (event) => {
    if (!hasDraggedFiles(event)) {
      return;
    }
    event.preventDefault();
    state.dragDepth += 1;
    inputShell.classList.add("is-dragover");
  });

  inputShell.addEventListener("dragover", (event) => {
    if (!hasDraggedFiles(event)) {
      return;
    }
    event.preventDefault();
    event.dataTransfer.dropEffect = "copy";
  });

  inputShell.addEventListener("dragleave", (event) => {
    if (!hasDraggedFiles(event)) {
      return;
    }
    event.preventDefault();
    state.dragDepth = Math.max(0, state.dragDepth - 1);
    if (state.dragDepth === 0) {
      inputShell.classList.remove("is-dragover");
    }
  });

  inputShell.addEventListener("drop", (event) => {
    if (!hasDraggedFiles(event)) {
      return;
    }
    event.preventDefault();
    state.dragDepth = 0;
    inputShell.classList.remove("is-dragover");
    if (event.dataTransfer.files && event.dataTransfer.files.length > 0) {
      loadLocalFile(event.dataTransfer.files[0]);
    }
  });

  // Prevent browser from navigating away if a file is dropped outside INPUT
  window.addEventListener("dragover", (event) => {
    if (hasDraggedFiles(event)) {
      event.preventDefault();
    }
  });

  window.addEventListener("drop", (event) => {
    if (hasDraggedFiles(event)) {
      event.preventDefault();
    }
  });

  // INPUT events: editing, scrolling, and direct click on highlights
  inputText.addEventListener("input", () => {
    state.inputDirty = true;
    state.inputSpans = [];
    inputBackdrop.textContent = "";
    inputShell.classList.remove("diff-active");
    updateCounters();
  });

  inputText.addEventListener("scroll", () => {
    syncBackdropScroll();
    syncPanelScroll(inputText, outputView);
  });

  outputView.addEventListener("scroll", () => {
    syncPanelScroll(outputView, inputText);
  });

  inputText.addEventListener("mousedown", () => {
    state.pointerDownPos = {
      start: inputText.selectionStart,
      end: inputText.selectionEnd,
    };
  });

  inputText.addEventListener("mouseup", () => {
    if (!state.showDiff || state.inputDirty || state.lastMode !== "anon") {
      return;
    }
    if (inputText.selectionStart !== inputText.selectionEnd) {
      return;
    }
    const clickOffset = inputText.selectionStart;
    for (let i = 0; i < state.inputSpans.length; i += 1) {
      const span = state.inputSpans[i];
      if (clickOffset >= span.start && clickOffset < span.end) {
        if (span.kind === "manual") {
          if (engine.removeManual(span.value)) {
            doAnon();
            showFeedback("Manual mask removed");
          }
          return;
        }
        if (span.kind === "diff" || span.kind === "excluded") {
          const excluded = engine.toggleExclusion(span.value);
          renderExclusionsList();
          doAnon();
          showFeedback(excluded ? "Excluded for this session" : "Restored in this session");
          return;
        }
      }
    }
  });

  inputText.addEventListener("keydown", (event) => {
    if (event.ctrlKey && event.key === "Enter") {
      event.preventDefault();
      if (event.shiftKey) {
        doDeanon();
      } else {
        doAnon();
      }
    }
  });

  // Controls
  btnManual.addEventListener("click", doManual);
  btnAnon.addEventListener("click", doAnon);
  btnDeanon.addEventListener("click", doDeanon);
  btnReset.addEventListener("click", resetRam);
  btnCopy.addEventListener("click", copyOutput);
  btnDownload.addEventListener("click", downloadOutput);

  btnScroll.addEventListener("click", () => {
    state.syncScroll = !state.syncScroll;
    btnScroll.classList.toggle("is-active", state.syncScroll);
    btnScroll.setAttribute("aria-pressed", String(state.syncScroll));
  });

  btnDiff.addEventListener("click", () => {
    state.showDiff = !state.showDiff;
    btnDiff.classList.toggle("is-active", state.showDiff);
    btnDiff.setAttribute("aria-pressed", String(state.showDiff));
    renderViews();
  });

  // Exclusions dialog
  exclusionsBtn.addEventListener("click", () => {
    renderExclusionsList();
    if (typeof exclusionsDialog.showModal === "function") {
      exclusionsDialog.showModal();
    }
  });

  btnCloseExcl.addEventListener("click", () => exclusionsDialog.close());
  btnDoneExcl.addEventListener("click", () => exclusionsDialog.close());
  btnClearExcl.addEventListener("click", () => {
    engine.clearExclusions();
    renderExclusionsList();
    updateCounters();
    if (inputText.value && state.lastMode === "anon") {
      doAnon();
    }
  });

  exclusionsDialog.addEventListener("click", (event) => {
    if (event.target === exclusionsDialog) {
      exclusionsDialog.close();
    }
  });

  // Defensive RAM wipe on page unload (prevents bfcache retention)
  window.addEventListener("pagehide", () => {
    engine.reset();
    inputText.value = "";
    fileInput.value = "";
    state.importedFileName = null;
    outputView.textContent = "";
  });

  // BG_PIPELINE_START
  // Isolated & reversible DevOps pipeline background
  // Set ENABLE_BG_PIPELINE = false (or <body data-bg-anim="off">) to disable instantly.
  const ENABLE_BG_PIPELINE = true;

  function initBackgroundPipeline() {
    if (!ENABLE_BG_PIPELINE || document.body.getAttribute("data-bg-anim") === "off") {
      return;
    }
    const canvas = document.getElementById("bg-pipeline");
    if (!canvas || typeof canvas.getContext !== "function") {
      return;
    }
    const ctx = canvas.getContext("2d");
    if (!ctx) {
      return;
    }

    const reducedMotionQuery =
      typeof window.matchMedia === "function"
        ? window.matchMedia("(prefers-reduced-motion: reduce)")
        : null;

    const appShellEl = document.querySelector(".app-shell");
    const outputShellEl = document.querySelector(".output-shell");

    let width = 0;
    let height = 0;
    let dpr = 1;
    let rafId = null;
    let lastTime = 0;
    let elapsed = 0;
    let resizeTimer = null;

    let shellRect = { left: 0, right: 0 };
    let terminalRects = [];
    let tracks = [];
    let junctionDots = [];
    let ambientPulses = [];

    const FADE_IN_SECONDS = 1.4;
    const FADE_OUT_SECONDS = 1.8;
    const LEAVE_HYSTERESIS_SECONDS = 0.22;

    const sideState = {
      left: { raw: 0, reveal: 0, phase: 0, lastHoverAt: -10, stageHover: [0, 0, 0, 0, 0] },
      right: { raw: 0, reveal: 0, phase: 0, lastHoverAt: -10, stageHover: [0, 0, 0, 0, 0] },
    };

    const pointer = {
      active: false,
      lastOutsideAt: -10,
      targetX: -9999,
      targetY: -9999,
      x: -9999,
      y: -9999,
      alpha: 0,
    };

    function smoothstep(t) {
      const c = Math.max(0, Math.min(1, t));
      return c * c * (3 - 2 * c);
    }

    function expApproach(current, target, dt, tau) {
      if (tau <= 0) {
        return target;
      }
      const k = 1 - Math.exp(-dt / tau);
      return current + (target - current) * k;
    }

    function refreshLayoutBounds() {
      terminalRects = [];
      const els = [inputShell, outputShellEl];
      for (let i = 0; i < els.length; i += 1) {
        if (!els[i]) {
          continue;
        }
        const r = els[i].getBoundingClientRect();
        if (r.width > 0 && r.height > 0) {
          terminalRects.push({
            left: r.left,
            top: r.top,
            right: r.right,
            bottom: r.bottom,
          });
        }
      }
      if (appShellEl) {
        const sr = appShellEl.getBoundingClientRect();
        shellRect = { left: sr.left, right: sr.right };
      } else {
        shellRect = { left: 18, right: width - 18 };
      }
    }

    function isInsideTerminal(x, y) {
      for (let i = 0; i < terminalRects.length; i += 1) {
        const r = terminalRects[i];
        if (x >= r.left && x <= r.right && y >= r.top && y <= r.bottom) {
          return true;
        }
      }
      return false;
    }

    // Build a slightly denser, symmetrical orthogonal + 45-degree elbow circuit across the viewport
    function buildUniformCircuit() {
      refreshLayoutBounds();
      tracks = [];
      junctionDots = [];
      ambientPulses = [];

      const laneSpacing = 58;
      const laneCount = Math.max(10, Math.ceil(height / laneSpacing));
      const yOffset = (height - (laneCount - 1) * laneSpacing) * 0.5;
      const laneBaseYs = [];

      for (let i = 0; i < laneCount; i += 1) {
        const y0 = Math.round(yOffset + i * laneSpacing);
        laneBaseYs.push(y0);
        const dir = i % 2 === 0 ? 1 : -1;
        const jog = (18 + (i % 3) * 5) * dir;
        const x1 = Math.round(width * (0.14 + (i % 4) * 0.045));
        const x2 = Math.round(width - x1);

        const pts = [
          { x: -24, y: y0 },
          { x: x1 - Math.abs(jog) * 0.5, y: y0 },
          { x: x1 + Math.abs(jog) * 0.5, y: y0 + jog },
          { x: x2 - Math.abs(jog) * 0.5, y: y0 + jog },
          { x: x2 + Math.abs(jog) * 0.5, y: y0 },
          { x: width + 24, y: y0 },
        ];

        const cumLen = [0];
        let totalLen = 0;
        for (let p = 1; p < pts.length; p += 1) {
          totalLen += Math.hypot(pts[p].x - pts[p - 1].x, pts[p].y - pts[p - 1].y);
          cumLen.push(totalLen);
        }

        tracks.push({ pts, cumLen, totalLen });

        for (let p = 1; p < pts.length - 1; p += 1) {
          junctionDots.push({ x: pts[p].x, y: pts[p].y, hollow: p === 1 || p === 4 });
        }
      }

      // Symmetrical orthogonal vertical bus columns spanning top to bottom
      const colRatios = [0.04, 0.095, 0.16, 0.28, 0.41, 0.59, 0.72, 0.84, 0.905, 0.96];
      for (let c = 0; c < colRatios.length; c += 1) {
        const x0 = Math.round(width * colRatios[c]);
        const jog = (c % 2 === 0 ? 1 : -1) * 18;
        const midY = Math.round(height * (c % 3 === 0 ? 0.34 : c % 3 === 1 ? 0.52 : 0.68));
        const pts = [
          { x: x0, y: -24 },
          { x: x0, y: midY - Math.abs(jog) * 0.5 },
          { x: x0 + jog, y: midY + Math.abs(jog) * 0.5 },
          { x: x0 + jog, y: height + 24 },
        ];

        const cumLen = [0];
        let totalLen = 0;
        for (let p = 1; p < pts.length; p += 1) {
          totalLen += Math.hypot(pts[p].x - pts[p - 1].x, pts[p].y - pts[p - 1].y);
          cumLen.push(totalLen);
        }
        tracks.push({ pts, cumLen, totalLen });
        junctionDots.push({ x: pts[1].x, y: pts[1].y, hollow: false });
        junctionDots.push({ x: pts[2].x, y: pts[2].y, hollow: true });

        // Subtle anchor nodes at selected horizontal/vertical intersections
        for (let l = 0; l < laneBaseYs.length; l += 3) {
          const ly = laneBaseYs[l];
          const ix = ly < midY ? x0 : x0 + jog;
          if (Math.abs(ly - midY) > 26) {
            junctionDots.push({ x: ix, y: ly, hollow: (c + l) % 2 === 0 });
          }
        }
      }

      // Rare, slow ambient micro-pulses (calm drift, never busy)
      const pulseCount = Math.min(5, tracks.length);
      for (let i = 0; i < pulseCount; i += 1) {
        const trackIndex = Math.floor(((i + 0.5) * tracks.length) / pulseCount);
        const tr = tracks[trackIndex];
        ambientPulses.push({
          trackIndex,
          dist: ((i * 0.41) % 1) * tr.totalLen,
          speed: 14 + (i % 3) * 4,
          tail: 64 + (i % 2) * 18,
          dir: i % 2 === 0 ? 1 : -1,
        });
      }
    }

    function sampleTrack(track, dist) {
      const clamped = Math.max(0, Math.min(track.totalLen, dist));
      const pts = track.pts;
      const cum = track.cumLen;
      for (let i = 1; i < cum.length; i += 1) {
        if (clamped <= cum[i] || i === cum.length - 1) {
          const segLen = Math.max(0.0001, cum[i] - cum[i - 1]);
          const t = (clamped - cum[i - 1]) / segLen;
          return {
            x: pts[i - 1].x + (pts[i].x - pts[i - 1].x) * t,
            y: pts[i - 1].y + (pts[i].y - pts[i - 1].y) * t,
          };
        }
      }
      return pts[pts.length - 1];
    }

    function drawRoundedRectPath(x, y, w, h, r) {
      const rr = Math.min(r, w * 0.5, h * 0.5);
      ctx.beginPath();
      ctx.moveTo(x + rr, y);
      ctx.lineTo(x + w - rr, y);
      ctx.quadraticCurveTo(x + w, y, x + w, y + rr);
      ctx.lineTo(x + w, y + h - rr);
      ctx.quadraticCurveTo(x + w, y + h, x + w - rr, y + h);
      ctx.lineTo(x + rr, y + h);
      ctx.quadraticCurveTo(x, y + h, x, y + h - rr);
      ctx.lineTo(x, y + rr);
      ctx.quadraticCurveTo(x, y, x + rr, y);
      ctx.closePath();
    }

    // Minimalist vector glyphs (no text labels): 0: </>, 1: >, 2: LLM sparkle, 3: <, 4: { }
    function drawStageGlyph(stageIndex, cx, cy, size, strokeColor) {
      const s = size * 0.25;
      ctx.save();
      ctx.strokeStyle = strokeColor;
      ctx.fillStyle = strokeColor;
      ctx.lineWidth = 1.35;
      ctx.lineCap = "round";
      ctx.lineJoin = "round";

      if (stageIndex === 0) {
        // Code: </>
        ctx.beginPath();
        ctx.moveTo(cx - s * 0.65, cy - s * 0.55);
        ctx.lineTo(cx - s * 1.15, cy);
        ctx.lineTo(cx - s * 0.65, cy + s * 0.55);

        ctx.moveTo(cx + s * 0.65, cy - s * 0.55);
        ctx.lineTo(cx + s * 1.15, cy);
        ctx.lineTo(cx + s * 0.65, cy + s * 0.55);

        ctx.moveTo(cx + s * 0.22, cy - s * 0.72);
        ctx.lineTo(cx - s * 0.22, cy + s * 0.72);
        ctx.stroke();
      } else if (stageIndex === 1) {
        // Anonymize: >
        ctx.lineWidth = 1.6;
        ctx.beginPath();
        ctx.moveTo(cx - s * 0.42, cy - s * 0.68);
        ctx.lineTo(cx + s * 0.52, cy);
        ctx.lineTo(cx - s * 0.42, cy + s * 0.68);
        ctx.stroke();
      } else if (stageIndex === 2) {
        // LLM AI sparkle (filled 4-point star + subtle secondary dot)
        const rOut = s * 0.98;
        const rIn = s * 0.28;
        ctx.beginPath();
        ctx.moveTo(cx, cy - rOut);
        ctx.quadraticCurveTo(cx + rIn * 0.45, cy - rIn * 0.45, cx + rOut, cy);
        ctx.quadraticCurveTo(cx + rIn * 0.45, cy + rIn * 0.45, cx, cy + rOut);
        ctx.quadraticCurveTo(cx - rIn * 0.45, cy + rIn * 0.45, cx - rOut, cy);
        ctx.quadraticCurveTo(cx - rIn * 0.45, cy - rIn * 0.45, cx, cy - rOut);
        ctx.closePath();
        ctx.fill();

        ctx.beginPath();
        ctx.arc(cx + s * 0.72, cy - s * 0.68, 1.25, 0, Math.PI * 2);
        ctx.fill();
      } else if (stageIndex === 3) {
        // Deanonymize: <
        ctx.lineWidth = 1.6;
        ctx.beginPath();
        ctx.moveTo(cx + s * 0.42, cy - s * 0.68);
        ctx.lineTo(cx - s * 0.52, cy);
        ctx.lineTo(cx + s * 0.42, cy + s * 0.68);
        ctx.stroke();
      } else {
        // Restored code: { }
        ctx.beginPath();
        // Left brace {
        ctx.moveTo(cx - s * 0.35, cy - s * 0.75);
        ctx.quadraticCurveTo(cx - s * 0.72, cy - s * 0.75, cx - s * 0.72, cy - s * 0.36);
        ctx.lineTo(cx - s * 0.72, cy - s * 0.16);
        ctx.quadraticCurveTo(cx - s * 0.72, cy, cx - s * 1.0, cy);
        ctx.quadraticCurveTo(cx - s * 0.72, cy, cx - s * 0.72, cy + s * 0.16);
        ctx.lineTo(cx - s * 0.72, cy + s * 0.36);
        ctx.quadraticCurveTo(cx - s * 0.72, cy + s * 0.75, cx - s * 0.35, cy + s * 0.75);

        // Right brace }
        ctx.moveTo(cx + s * 0.35, cy - s * 0.75);
        ctx.quadraticCurveTo(cx + s * 0.72, cy - s * 0.75, cx + s * 0.72, cy - s * 0.36);
        ctx.lineTo(cx + s * 0.72, cy - s * 0.16);
        ctx.quadraticCurveTo(cx + s * 0.72, cy, cx + s * 1.0, cy);
        ctx.quadraticCurveTo(cx + s * 0.72, cy, cx + s * 0.72, cy + s * 0.16);
        ctx.lineTo(cx + s * 0.72, cy + s * 0.36);
        ctx.quadraticCurveTo(cx + s * 0.72, cy + s * 0.75, cx + s * 0.35, cy + s * 0.75);
        ctx.stroke();
      }
      ctx.restore();
    }

    // Vertical 5-stage product pipeline revealed smoothly on margin hover
    function drawVerticalPipeline(centerX, availWidth, stateObj, dt, animate) {
      if (stateObj.reveal <= 0.01 || availWidth < 52) {
        return;
      }
      const reveal = stateObj.reveal;
      const boxSize = availWidth >= 90 ? 38 : 32;
      const gap = Math.max(24, Math.min(38, Math.floor((height - 140 - boxSize * 5) / 4)));
      const totalH = boxSize * 5 + gap * 4;
      const startY = Math.round((height - totalH) * 0.5);
      const step = boxSize + gap;

      // Smooth descending stage cycle: 0..5 (each unit = 1 stage + connector below)
      const cycle = animate ? (stateObj.phase % 5.4) : 2.0;

      // Subtle vertical spine behind the pipeline
      ctx.save();
      for (let i = 0; i < 4; i += 1) {
        const y1 = startY + i * step + boxSize;
        const y2 = y1 + gap;

        ctx.beginPath();
        ctx.moveTo(centerX, y1);
        ctx.lineTo(centerX, y2);
        ctx.lineWidth = 1.2;
        ctx.strokeStyle = "rgba(116, 166, 198, " + (0.28 * reveal).toFixed(4) + ")";
        ctx.stroke();

        // Descending luminous pulse along connector i -> i+1
        if (animate) {
          const segStart = i + 0.35;
          const segEnd = i + 1.0;
          if (cycle >= segStart && cycle <= segEnd) {
            const t = (cycle - segStart) / (segEnd - segStart);
            const py = y1 + (y2 - y1) * t;
            const tailY = Math.max(y1, py - gap * 0.65);

            const grad = ctx.createLinearGradient(centerX, tailY, centerX, py);
            grad.addColorStop(0, "rgba(104, 192, 232, 0)");
            grad.addColorStop(1, "rgba(168, 226, 250, " + (0.85 * reveal).toFixed(4) + ")");
            ctx.beginPath();
            ctx.moveTo(centerX, tailY);
            ctx.lineTo(centerX, py);
            ctx.lineWidth = 1.7;
            ctx.strokeStyle = grad;
            ctx.stroke();

            ctx.beginPath();
            ctx.arc(centerX, py, 2.0, 0, Math.PI * 2);
            ctx.fillStyle = "rgba(210, 242, 255, " + (0.9 * reveal).toFixed(4) + ")";
            ctx.fill();
          }
        }
      }

      // Draw 5 rounded squares with minimalist icons
      for (let i = 0; i < 5; i += 1) {
        const bx = Math.round(centerX - boxSize * 0.5);
        const by = Math.round(startY + i * step);
        const cx = bx + boxSize * 0.5;
        const cy = by + boxSize * 0.5;

        // Active pulse proximity for stage i
        const distStage = Math.abs(cycle - i);
        const stagePulse = distStage < 0.7 ? Math.cos((distStage / 0.7) * Math.PI * 0.5) : 0;

        // Smoothly damped extra sheen when pointer Y passes near this stage
        let targetHoverBoost = 0;
        if (pointer.active && pointer.alpha > 0.05) {
          const dy = Math.abs(pointer.y - cy);
          if (dy < 90) {
            targetHoverBoost = (1 - dy / 90) * 0.34 * pointer.alpha;
          }
        }
        stateObj.stageHover[i] = expApproach(stateObj.stageHover[i], targetHoverBoost, dt, 0.45);

        const energy = Math.min(1, stagePulse * 0.78 + stateObj.stageHover[i]);

        // Soft restrained outer halo on active stage (never aggressive neon)
        if (energy > 0.05) {
          const glowR = boxSize * 0.95;
          const halo = ctx.createRadialGradient(cx, cy, boxSize * 0.2, cx, cy, glowR);
          halo.addColorStop(0, "rgba(104, 192, 232, " + (0.14 * energy * reveal).toFixed(4) + ")");
          halo.addColorStop(1, "rgba(104, 192, 232, 0)");
          ctx.fillStyle = halo;
          ctx.fillRect(cx - glowR, cy - glowR, glowR * 2, glowR * 2);
        }

        // Matte dark rounded square
        drawRoundedRectPath(bx, by, boxSize, boxSize, 9);
        ctx.fillStyle = "rgba(12, 15, 20, " + (0.82 * reveal).toFixed(4) + ")";
        ctx.fill();

        const borderAlpha = (0.34 + energy * 0.5) * reveal;
        ctx.lineWidth = 1.25;
        ctx.strokeStyle =
          energy > 0.15
            ? "rgba(130, 204, 238, " + borderAlpha.toFixed(4) + ")"
            : "rgba(116, 152, 184, " + borderAlpha.toFixed(4) + ")";
        ctx.stroke();

        const glyphAlpha = (0.58 + energy * 0.38) * reveal;
        const glyphColor =
          energy > 0.15
            ? "rgba(202, 238, 255, " + glyphAlpha.toFixed(4) + ")"
            : "rgba(164, 194, 218, " + glyphAlpha.toFixed(4) + ")";
        drawStageGlyph(i, cx, cy, boxSize, glyphColor);
      }
      ctx.restore();
    }

    function resizeCanvas() {
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      width = window.innerWidth;
      height = window.innerHeight;
      canvas.width = Math.max(1, Math.floor(width * dpr));
      canvas.height = Math.max(1, Math.floor(height * dpr));
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      buildUniformCircuit();
    }

    function drawFrame(dt, animate) {
      ctx.clearRect(0, 0, width, height);
      elapsed += dt;

      const overTerminal = pointer.active && isInsideTerminal(pointer.targetX, pointer.targetY);
      if (pointer.active && !overTerminal) {
        pointer.lastOutsideAt = elapsed;
      }
      const pointerDesired = elapsed - pointer.lastOutsideAt <= LEAVE_HYSTERESIS_SECONDS ? 1 : 0;
      const pointerTau = pointerDesired > pointer.alpha ? 0.65 : 0.95;
      pointer.alpha = expApproach(pointer.alpha, pointerDesired, dt, pointerTau);

      if (pointer.active) {
        if (pointer.x < -1000) {
          pointer.x = pointer.targetX;
          pointer.y = pointer.targetY;
        } else {
          pointer.x = expApproach(pointer.x, pointer.targetX, dt, 0.22);
          pointer.y = expApproach(pointer.y, pointer.targetY, dt, 0.22);
        }
      }

      // 1. Uniform orthogonal + 45-degree circuit spanning the entire viewport (~10.5% resting opacity)
      ctx.lineWidth = 1.1;
      for (let i = 0; i < tracks.length; i += 1) {
        const pts = tracks[i].pts;
        ctx.beginPath();
        ctx.moveTo(pts[0].x, pts[0].y);
        for (let p = 1; p < pts.length; p += 1) {
          ctx.lineTo(pts[p].x, pts[p].y);
        }
        ctx.strokeStyle = "rgba(118, 154, 188, 0.105)";
        ctx.stroke();

        // Slow, smooth pointer awakening on nearby circuit tracks
        if (pointer.alpha > 0.015) {
          const grad = ctx.createRadialGradient(pointer.x, pointer.y, 0, pointer.x, pointer.y, 185);
          grad.addColorStop(0, "rgba(108, 188, 224, " + (0.22 * pointer.alpha).toFixed(4) + ")");
          grad.addColorStop(1, "rgba(108, 188, 224, 0)");
          ctx.strokeStyle = grad;
          ctx.stroke();
        }
      }

      // Discreet anchor micro-nodes at bends and intersections
      for (let i = 0; i < junctionDots.length; i += 1) {
        const d = junctionDots[i];
        let prox = 0;
        if (pointer.alpha > 0.015) {
          const dist = Math.hypot(d.x - pointer.x, d.y - pointer.y);
          if (dist < 175) {
            prox = (1 - dist / 175) * pointer.alpha;
          }
        }
        const a = 0.16 + prox * 0.32;
        ctx.beginPath();
        ctx.arc(d.x, d.y, d.hollow ? 2.3 : 1.6, 0, Math.PI * 2);
        if (d.hollow) {
          ctx.fillStyle = "#111317";
          ctx.fill();
          ctx.lineWidth = 1.05;
          ctx.strokeStyle = "rgba(126, 174, 210, " + a.toFixed(3) + ")";
          ctx.stroke();
        } else {
          ctx.fillStyle = "rgba(126, 174, 210, " + a.toFixed(3) + ")";
          ctx.fill();
        }
      }

      // Rare, slow ambient micro-pulses across the uniform circuit
      if (animate) {
        for (let i = 0; i < ambientPulses.length; i += 1) {
          const pulse = ambientPulses[i];
          const track = tracks[pulse.trackIndex];
          pulse.dist += pulse.speed * pulse.dir * dt;
          if (pulse.dir > 0 && pulse.dist > track.totalLen + pulse.tail) {
            pulse.dist = -pulse.tail * 0.6;
          } else if (pulse.dir < 0 && pulse.dist < -pulse.tail) {
            pulse.dist = track.totalLen + pulse.tail * 0.6;
          }

          const head = sampleTrack(track, pulse.dist);
          const tailDist = pulse.dist - pulse.tail * pulse.dir;
          const tail = sampleTrack(track, tailDist);

          const grad = ctx.createLinearGradient(tail.x, tail.y, head.x, head.y);
          grad.addColorStop(0, "rgba(96, 178, 218, 0)");
          grad.addColorStop(0.75, "rgba(104, 186, 224, 0.18)");
          grad.addColorStop(1, "rgba(176, 226, 248, 0.36)");

          ctx.beginPath();
          for (let s = 0; s <= 6; s += 1) {
            const pt = sampleTrack(track, tailDist + ((pulse.dist - tailDist) * s) / 6);
            if (s === 0) {
              ctx.moveTo(pt.x, pt.y);
            } else {
              ctx.lineTo(pt.x, pt.y);
            }
          }
          ctx.lineWidth = 1.25;
          ctx.strokeStyle = grad;
          ctx.stroke();

          if (pulse.dist >= 0 && pulse.dist <= track.totalLen) {
            ctx.beginPath();
            ctx.arc(head.x, head.y, 1.5, 0, Math.PI * 2);
            ctx.fillStyle = "rgba(196, 236, 252, 0.42)";
            ctx.fill();
          }
        }
      }

      // 2. Hover-revealed 5-stage vertical product pipeline with 220ms hysteresis & 1.4s/1.8s eased fade
      const leftMarginW = Math.max(0, shellRect.left);
      const rightMarginX = shellRect.right;
      const rightMarginW = Math.max(0, width - rightMarginX);

      const hoveringLeft =
        pointer.active && !overTerminal && pointer.targetX < shellRect.left + 12 && leftMarginW >= 52;
      const hoveringRight =
        pointer.active && !overTerminal && pointer.targetX > shellRect.right - 12 && rightMarginW >= 52;

      if (hoveringLeft) {
        sideState.left.lastHoverAt = elapsed;
      }
      if (hoveringRight) {
        sideState.right.lastHoverAt = elapsed;
      }

      const wantLeft = elapsed - sideState.left.lastHoverAt <= LEAVE_HYSTERESIS_SECONDS;
      const wantRight = elapsed - sideState.right.lastHoverAt <= LEAVE_HYSTERESIS_SECONDS;

      sideState.left.raw = wantLeft
        ? Math.min(1, sideState.left.raw + dt / FADE_IN_SECONDS)
        : Math.max(0, sideState.left.raw - dt / FADE_OUT_SECONDS);
      sideState.right.raw = wantRight
        ? Math.min(1, sideState.right.raw + dt / FADE_IN_SECONDS)
        : Math.max(0, sideState.right.raw - dt / FADE_OUT_SECONDS);

      sideState.left.reveal = smoothstep(sideState.left.raw);
      sideState.right.reveal = smoothstep(sideState.right.raw);

      if (animate) {
        if (sideState.left.reveal > 0.01) {
          sideState.left.phase += dt * 0.95;
        }
        if (sideState.right.reveal > 0.01) {
          sideState.right.phase += dt * 0.95;
        }
      }

      drawVerticalPipeline(leftMarginW * 0.5, leftMarginW, sideState.left, dt, animate);
      drawVerticalPipeline(rightMarginX + rightMarginW * 0.5, rightMarginW, sideState.right, dt, animate);
    }

    function stopLoop() {
      if (rafId !== null) {
        window.cancelAnimationFrame(rafId);
        rafId = null;
      }
    }

    function shouldAnimate() {
      if (document.hidden) {
        return false;
      }
      if (document.body.getAttribute("data-bg-anim") === "off") {
        return false;
      }
      if (reducedMotionQuery && reducedMotionQuery.matches) {
        return false;
      }
      return true;
    }

    function tick(now) {
      if (!shouldAnimate()) {
        stopLoop();
        return;
      }
      const dt = lastTime ? Math.min(0.05, (now - lastTime) / 1000) : 0.016;
      lastTime = now;
      drawFrame(dt, true);
      rafId = window.requestAnimationFrame(tick);
    }

    function syncLoopState() {
      if (document.body.getAttribute("data-bg-anim") === "off") {
        stopLoop();
        ctx.clearRect(0, 0, width, height);
        return;
      }
      if (reducedMotionQuery && reducedMotionQuery.matches) {
        stopLoop();
        drawFrame(0, false);
        return;
      }
      if (document.hidden) {
        stopLoop();
        return;
      }
      if (rafId === null) {
        lastTime = 0;
        rafId = window.requestAnimationFrame(tick);
      }
    }

    window.addEventListener(
      "pointermove",
      (event) => {
        pointer.active = true;
        pointer.targetX = event.clientX;
        pointer.targetY = event.clientY;
      },
      { passive: true }
    );

    window.addEventListener(
      "pointerleave",
      () => {
        pointer.active = false;
      },
      { passive: true }
    );

    window.addEventListener("resize", () => {
      if (resizeTimer !== null) {
        window.clearTimeout(resizeTimer);
      }
      resizeTimer = window.setTimeout(() => {
        resizeCanvas();
        if (reducedMotionQuery && reducedMotionQuery.matches) {
          drawFrame(0, false);
        }
      }, 120);
    });

    document.addEventListener("visibilitychange", syncLoopState);

    if (reducedMotionQuery && typeof reducedMotionQuery.addEventListener === "function") {
      reducedMotionQuery.addEventListener("change", syncLoopState);
    }

    window.addEventListener("pagehide", () => {
      stopLoop();
      ctx.clearRect(0, 0, width, height);
    });

    resizeCanvas();
    syncLoopState();
  }
  // BG_PIPELINE_END

  // Clean initial state
  renderViews();
  // BG_PIPELINE_START
  initBackgroundPipeline();
  // BG_PIPELINE_END
})();
