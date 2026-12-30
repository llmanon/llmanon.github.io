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

  // Isolated & reversible DevOps pipeline constellation background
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

    const outputShellEl = document.querySelector(".output-shell");

    let width = 0;
    let height = 0;
    let dpr = 1;
    let rafId = null;
    let lastTime = 0;
    let elapsed = 0;
    let resizeTimer = null;

    let terminalRects = [];
    let nodes = [];
    let edges = [];
    let ambientPulses = [];
    let burstPulses = [];
    let ringFlashes = [];

    const pointer = {
      active: false,
      targetX: -9999,
      targetY: -9999,
      x: -9999,
      y: -9999,
      alpha: 0,
    };

    function createRng(seed) {
      let s = seed >>> 0;
      return function () {
        s = (s * 1664525 + 1013904223) >>> 0;
        return s / 4294967296;
      };
    }

    function refreshTerminalRects() {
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
    }

    function distToRect(x, y, r) {
      const dx = x < r.left ? r.left - x : x > r.right ? x - r.right : 0;
      const dy = y < r.top ? r.top - y : y > r.bottom ? y - r.bottom : 0;
      return Math.hypot(dx, dy);
    }

    // Smooth visibility attenuation near terminal edges so text legibility is never affected
    function terminalVisibility(x, y) {
      if (terminalRects.length === 0) {
        return 1;
      }
      let minDist = Infinity;
      for (let i = 0; i < terminalRects.length; i += 1) {
        const d = distToRect(x, y, terminalRects[i]);
        if (d < minDist) {
          minDist = d;
        }
      }
      if (minDist <= 0) {
        return 0;
      }
      if (minDist < 16) {
        return minDist / 16;
      }
      return 1;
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

    // Build orthogonal + 45-degree chamfered elbow polyline between two nodes
    function getElbowPoints(ax, ay, bx, by, bendDir) {
      const dx = bx - ax;
      const dy = by - ay;
      if (Math.abs(dx) < 2 || Math.abs(dy) < 2) {
        return [
          { x: ax, y: ay },
          { x: bx, y: by },
        ];
      }
      const jog = Math.min(Math.abs(dx) * 0.45, Math.abs(dy), 26);
      const sx = dx >= 0 ? 1 : -1;
      const sy = dy >= 0 ? 1 : -1;

      if (bendDir >= 0) {
        const midX = ax + dx * 0.52;
        return [
          { x: ax, y: ay },
          { x: midX - sx * jog * 0.5, y: ay },
          { x: midX + sx * jog * 0.5, y: ay + sy * jog },
          { x: midX + sx * jog * 0.5, y: by },
          { x: bx, y: by },
        ];
      }
      const midY = ay + dy * 0.52;
      return [
        { x: ax, y: ay },
        { x: ax, y: midY - sy * jog * 0.5 },
        { x: ax + sx * jog, y: midY + sy * jog * 0.5 },
        { x: bx, y: midY + sy * jog * 0.5 },
        { x: bx, y: by },
      ];
    }

    function samplePolyline(pts, t) {
      const clamped = Math.max(0, Math.min(1, t));
      let total = 0;
      const segs = [];
      for (let i = 1; i < pts.length; i += 1) {
        const l = Math.hypot(pts[i].x - pts[i - 1].x, pts[i].y - pts[i - 1].y);
        segs.push(l);
        total += l;
      }
      if (total < 0.001) {
        return pts[0];
      }
      let target = clamped * total;
      for (let i = 0; i < segs.length; i += 1) {
        if (target <= segs[i] || i === segs.length - 1) {
          const frac = segs[i] > 0.0001 ? target / segs[i] : 0;
          return {
            x: pts[i].x + (pts[i + 1].x - pts[i].x) * frac,
            y: pts[i].y + (pts[i + 1].y - pts[i].y) * frac,
          };
        }
        target -= segs[i];
      }
      return pts[pts.length - 1];
    }

    function buildConstellation() {
      refreshTerminalRects();
      const rand = createRng(91817);
      nodes = [];
      edges = [];
      ambientPulses = [];
      burstPulses = [];
      ringFlashes = [];

      const topRect = terminalRects[0] || { left: 18, right: width - 18, top: 68, bottom: height * 0.48 };
      const botRect = terminalRects[1] || { left: 18, right: width - 18, top: height * 0.54, bottom: height - 52 };

      const leftMarginW = Math.max(0, topRect.left);
      const rightMarginX = topRect.right;
      const rightMarginW = Math.max(0, width - rightMarginX);
      const midBandY = (topRect.bottom + botRect.top) * 0.5;
      const topBandY = Math.max(18, topRect.top * 0.42);
      const botBandY = Math.min(height - 16, botRect.bottom + (height - botRect.bottom) * 0.52);

      // Anchor constellation islands in visible anthracite regions (margins, top, inter-terminal, footer)
      const anchors = [
        { cx: width * 0.24, cy: topBandY, rx: width * 0.14, ry: 12, count: 5 },
        { cx: width * 0.74, cy: topBandY, rx: width * 0.15, ry: 12, count: 5 },
        { cx: width * 0.22, cy: midBandY, rx: width * 0.14, ry: 14, count: 5 },
        { cx: width * 0.52, cy: midBandY, rx: width * 0.13, ry: 14, count: 5 },
        { cx: width * 0.82, cy: midBandY, rx: width * 0.12, ry: 14, count: 5 },
        { cx: width * 0.18, cy: botBandY, rx: width * 0.13, ry: 14, count: 5 },
        { cx: width * 0.82, cy: botBandY, rx: width * 0.13, ry: 14, count: 5 },
      ];

      if (leftMarginW >= 44) {
        anchors.push({ cx: leftMarginW * 0.5, cy: height * 0.28, rx: leftMarginW * 0.36, ry: height * 0.14, count: 6 });
        anchors.push({ cx: leftMarginW * 0.5, cy: height * 0.72, rx: leftMarginW * 0.36, ry: height * 0.14, count: 6 });
      }
      if (rightMarginW >= 44) {
        anchors.push({ cx: rightMarginX + rightMarginW * 0.5, cy: height * 0.28, rx: rightMarginW * 0.36, ry: height * 0.14, count: 6 });
        anchors.push({ cx: rightMarginX + rightMarginW * 0.5, cy: height * 0.72, rx: rightMarginW * 0.36, ry: height * 0.14, count: 6 });
      }

      const clusterRanges = [];

      for (let c = 0; c < anchors.length; c += 1) {
        const a = anchors[c];
        const startIdx = nodes.length;
        for (let k = 0; k < a.count; k += 1) {
          const frac = a.count > 1 ? k / (a.count - 1) - 0.5 : 0;
          const bx = Math.max(12, Math.min(width - 12, a.cx + frac * a.rx * 1.8 + (rand() - 0.5) * 26));
          const by = Math.max(10, Math.min(height - 10, a.cy + (rand() - 0.5) * a.ry * 1.9));
          nodes.push({
            id: nodes.length,
            cluster: c,
            baseX: bx,
            baseY: by,
            x: bx,
            y: by,
            ox: 0,
            oy: 0,
            shape: k % 3 === 0 ? "diamond" : "circle",
            r: k % 3 === 0 ? 2.7 : 2.1 + rand() * 0.8,
            hollow: k % 2 === 0,
            glow: 0,
            lastFlashAt: -10,
            adjEdges: [],
          });
        }
        clusterRanges.push({ start: startIdx, end: nodes.length });

        // Connect nodes inside each cluster into an infra/CI-CD DAG mesh
        for (let i = startIdx; i < nodes.length - 1; i += 1) {
          const nextIdx = i + 1;
          const edgeIdx = edges.length;
          edges.push({
            a: i,
            b: nextIdx,
            bendDir: (i + c) % 2 === 0 ? 1 : -1,
            flash: 0,
          });
          nodes[i].adjEdges.push(edgeIdx);
          nodes[nextIdx].adjEdges.push(edgeIdx);

          // Occasional parallel branch edge for DAG feel
          if (i + 2 < nodes.length && rand() > 0.52) {
            const branchIdx = edges.length;
            edges.push({
              a: i,
              b: i + 2,
              bendDir: -1,
              flash: 0,
            });
            nodes[i].adjEdges.push(branchIdx);
            nodes[i + 2].adjEdges.push(branchIdx);
          }
        }
      }

      // Add a few sparse inter-cluster pipeline bridges
      for (let c = 0; c < clusterRanges.length - 1; c += 1) {
        const fromIdx = clusterRanges[c].end - 1;
        const toIdx = clusterRanges[c + 1].start;
        const dist = Math.hypot(
          nodes[toIdx].baseX - nodes[fromIdx].baseX,
          nodes[toIdx].baseY - nodes[fromIdx].baseY
        );
        if (dist < width * 0.34) {
          const bridgeIdx = edges.length;
          edges.push({
            a: fromIdx,
            b: toIdx,
            bendDir: c % 2 === 0 ? 1 : -1,
            flash: 0,
          });
          nodes[fromIdx].adjEdges.push(bridgeIdx);
          nodes[toIdx].adjEdges.push(bridgeIdx);
        }
      }

      // Slow ambient micro-pulses across selected edges
      const pulseTarget = Math.min(10, Math.max(5, Math.floor(edges.length / 5)));
      for (let i = 0; i < pulseTarget; i += 1) {
        ambientPulses.push({
          edgeIndex: Math.floor((i * edges.length) / pulseTarget),
          t: rand(),
          speed: 0.16 + rand() * 0.16,
          dir: i % 2 === 0 ? 1 : -1,
        });
      }
    }

    function spawnNodeBurst(node) {
      if (burstPulses.length >= 24) {
        return;
      }
      ringFlashes.push({
        nodeIndex: node.id,
        age: 0,
        duration: 0.72,
      });

      const limit = Math.min(2, node.adjEdges.length);
      for (let i = 0; i < limit; i += 1) {
        const edgeIdx = node.adjEdges[i];
        const edge = edges[edgeIdx];
        edge.flash = Math.min(1, edge.flash + 0.75);
        burstPulses.push({
          edgeIndex: edgeIdx,
          t: edge.a === node.id ? 0 : 1,
          dir: edge.a === node.id ? 1 : -1,
          speed: 0.95 + (i * 0.2),
          life: 1,
        });
      }
    }

    function drawPacketOnEdge(pts, t, dir, intensity, fade) {
      const trailSpan = 0.22;
      const tTail = Math.max(0, Math.min(1, t - trailSpan * dir));
      const head = samplePolyline(pts, t);
      const tail = samplePolyline(pts, tTail);

      const grad = ctx.createLinearGradient(tail.x, tail.y, head.x, head.y);
      grad.addColorStop(0, "rgba(86, 178, 222, 0)");
      grad.addColorStop(0.7, "rgba(104, 194, 234, " + (0.42 * intensity * fade).toFixed(4) + ")");
      grad.addColorStop(1, "rgba(196, 238, 255, " + (0.78 * intensity * fade).toFixed(4) + ")");

      ctx.beginPath();
      const segs = 5;
      for (let s = 0; s <= segs; s += 1) {
        const pt = samplePolyline(pts, tTail + ((t - tTail) * s) / segs);
        if (s === 0) {
          ctx.moveTo(pt.x, pt.y);
        } else {
          ctx.lineTo(pt.x, pt.y);
        }
      }
      ctx.lineWidth = 1.5;
      ctx.strokeStyle = grad;
      ctx.stroke();

      ctx.beginPath();
      ctx.arc(head.x, head.y, 1.8, 0, Math.PI * 2);
      ctx.fillStyle = "rgba(205, 240, 255, " + (0.82 * intensity * fade).toFixed(4) + ")";
      ctx.fill();
    }

    function resizeCanvas() {
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      width = window.innerWidth;
      height = window.innerHeight;
      canvas.width = Math.max(1, Math.floor(width * dpr));
      canvas.height = Math.max(1, Math.floor(height * dpr));
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      buildConstellation();
    }

    function drawFrame(dt, animate) {
      ctx.clearRect(0, 0, width, height);
      elapsed += dt;

      // Damped pointer interpolation (lerp), attenuated when typing inside a terminal
      const pointerInTerm = pointer.active && isInsideTerminal(pointer.targetX, pointer.targetY);
      const targetAlpha = pointer.active ? (pointerInTerm ? 0.18 : 1) : 0;
      pointer.alpha += (targetAlpha - pointer.alpha) * 0.08;
      if (pointer.active) {
        if (pointer.x < -1000) {
          pointer.x = pointer.targetX;
          pointer.y = pointer.targetY;
        } else {
          pointer.x += (pointer.targetX - pointer.x) * 0.09;
          pointer.y += (pointer.targetY - pointer.y) * 0.09;
        }
      }

      // Soft radial steel-cyan wake around cursor (only in visible anthracite space)
      const pointerVis = pointer.alpha > 0.02 ? terminalVisibility(pointer.x, pointer.y) : 0;
      if (pointer.alpha * pointerVis > 0.015) {
        const haloAlpha = 0.075 * pointer.alpha * pointerVis;
        const halo = ctx.createRadialGradient(pointer.x, pointer.y, 0, pointer.x, pointer.y, 185);
        halo.addColorStop(0, "rgba(82, 174, 218, " + haloAlpha.toFixed(4) + ")");
        halo.addColorStop(1, "rgba(82, 174, 218, 0)");
        ctx.fillStyle = halo;
        ctx.fillRect(pointer.x - 185, pointer.y - 185, 370, 370);
      }

      // Update node glow & gentle organic micro-displacement (max ~4.5 px, eased return)
      const radius = 195;
      for (let i = 0; i < nodes.length; i += 1) {
        const n = nodes[i];
        let targetOx = 0;
        let targetOy = 0;
        let targetGlow = 0;

        if (animate && pointer.alpha > 0.02) {
          const dx = n.baseX - pointer.x;
          const dy = n.baseY - pointer.y;
          const dist = Math.hypot(dx, dy);
          if (dist < radius && dist > 0.5) {
            const prox = (1 - dist / radius) * pointer.alpha;
            targetGlow = prox;
            const push = prox * prox * 4.5;
            targetOx = (dx / dist) * push;
            targetOy = (dy / dist) * push;

            if (
              prox > 0.42 &&
              terminalVisibility(n.baseX, n.baseY) > 0.25 &&
              elapsed - n.lastFlashAt > 1.15
            ) {
              n.lastFlashAt = elapsed;
              spawnNodeBurst(n);
            }
          }
        }

        n.ox += (targetOx - n.ox) * 0.09;
        n.oy += (targetOy - n.oy) * 0.09;
        n.glow += (targetGlow - n.glow) * 0.12;
        n.x = n.baseX + n.ox;
        n.y = n.baseY + n.oy;
      }

      // Precompute live edge polylines and draw orthogonal/elbowed infra links
      const edgePaths = new Array(edges.length);
      for (let i = 0; i < edges.length; i += 1) {
        const e = edges[i];
        const na = nodes[e.a];
        const nb = nodes[e.b];
        const pts = getElbowPoints(na.x, na.y, nb.x, nb.y, e.bendDir);
        edgePaths[i] = pts;

        e.flash = Math.max(0, e.flash - dt * 1.15);

        const mid = samplePolyline(pts, 0.5);
        const vis = Math.max(
          terminalVisibility(na.x, na.y),
          terminalVisibility(nb.x, nb.y),
          terminalVisibility(mid.x, mid.y)
        );
        if (vis <= 0.02) {
          continue;
        }

        const glow = Math.max(na.glow, nb.glow, e.flash * 0.85);
        const alpha = (0.13 + glow * 0.38) * vis;

        ctx.beginPath();
        ctx.moveTo(pts[0].x, pts[0].y);
        for (let p = 1; p < pts.length; p += 1) {
          ctx.lineTo(pts[p].x, pts[p].y);
        }
        ctx.lineWidth = 1 + glow * 0.45;
        ctx.strokeStyle =
          glow > 0.1
            ? "rgba(104, 188, 226, " + alpha.toFixed(4) + ")"
            : "rgba(96, 128, 160, " + alpha.toFixed(4) + ")";
        ctx.stroke();
      }

      // Draw expanding micro-ring flashes on awakened nodes
      for (let i = ringFlashes.length - 1; i >= 0; i -= 1) {
        const rf = ringFlashes[i];
        rf.age += dt;
        if (rf.age >= rf.duration) {
          ringFlashes.splice(i, 1);
          continue;
        }
        const n = nodes[rf.nodeIndex];
        const vis = terminalVisibility(n.x, n.y);
        if (vis <= 0.02) {
          continue;
        }
        const p = rf.age / rf.duration;
        const r = n.r + 2 + p * 11;
        const a = (1 - p) * 0.42 * vis;
        ctx.beginPath();
        ctx.arc(n.x, n.y, r, 0, Math.PI * 2);
        ctx.lineWidth = 1;
        ctx.strokeStyle = "rgba(130, 208, 240, " + a.toFixed(4) + ")";
        ctx.stroke();
      }

      // Draw constellation nodes (circles & 45-degree rotated diamonds)
      for (let i = 0; i < nodes.length; i += 1) {
        const n = nodes[i];
        const vis = terminalVisibility(n.x, n.y);
        if (vis <= 0.02) {
          continue;
        }
        const alpha = (0.24 + n.glow * 0.56) * vis;
        const color =
          n.glow > 0.12
            ? "rgba(148, 216, 246, " + alpha.toFixed(4) + ")"
            : "rgba(116, 150, 184, " + alpha.toFixed(4) + ")";

        if (n.shape === "diamond") {
          const s = n.r + n.glow * 0.6;
          ctx.beginPath();
          ctx.moveTo(n.x, n.y - s);
          ctx.lineTo(n.x + s, n.y);
          ctx.lineTo(n.x, n.y + s);
          ctx.lineTo(n.x - s, n.y);
          ctx.closePath();
          ctx.fillStyle = n.hollow ? "#111317" : color;
          ctx.fill();
          if (n.hollow) {
            ctx.lineWidth = 1.1;
            ctx.strokeStyle = color;
            ctx.stroke();
          }
        } else {
          ctx.beginPath();
          ctx.arc(n.x, n.y, n.r + n.glow * 0.45, 0, Math.PI * 2);
          if (n.hollow) {
            ctx.fillStyle = "#111317";
            ctx.fill();
            ctx.lineWidth = 1.1;
            ctx.strokeStyle = color;
            ctx.stroke();
          } else {
            ctx.fillStyle = color;
            ctx.fill();
          }
        }
      }

      if (!animate) {
        return;
      }

      // Slow ambient micro-pulses
      for (let i = 0; i < ambientPulses.length; i += 1) {
        const ap = ambientPulses[i];
        ap.t += ap.speed * ap.dir * dt;
        if (ap.t > 1.15 || ap.t < -0.15) {
          ap.edgeIndex = (ap.edgeIndex + 3) % edges.length;
          ap.dir = ap.edgeIndex % 2 === 0 ? 1 : -1;
          ap.t = ap.dir > 0 ? 0 : 1;
        }
        const pts = edgePaths[ap.edgeIndex];
        if (!pts) {
          continue;
        }
        const cur = samplePolyline(pts, ap.t);
        const vis = terminalVisibility(cur.x, cur.y);
        if (vis > 0.05 && ap.t >= 0 && ap.t <= 1) {
          drawPacketOnEdge(pts, ap.t, ap.dir, 0.58, vis);
        }
      }

      // Hover-triggered burst packets on connected constellation edges
      for (let i = burstPulses.length - 1; i >= 0; i -= 1) {
        const bp = burstPulses[i];
        bp.t += bp.speed * bp.dir * dt;
        if (bp.t > 1.05 || bp.t < -0.05) {
          burstPulses.splice(i, 1);
          continue;
        }
        const pts = edgePaths[bp.edgeIndex];
        if (!pts) {
          burstPulses.splice(i, 1);
          continue;
        }
        const cur = samplePolyline(pts, bp.t);
        const vis = terminalVisibility(cur.x, cur.y);
        if (vis > 0.05) {
          drawPacketOnEdge(pts, bp.t, bp.dir, 0.92, vis);
        }
      }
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

  // Clean initial state
  renderViews();
  initBackgroundPipeline();
})();
