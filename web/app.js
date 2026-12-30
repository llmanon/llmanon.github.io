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

  // Clean initial state
  renderViews();
})();
