(function () {
  "use strict";

  const { AnonymizerEngine } = window.LLManonEngine;
  const engine = new AnonymizerEngine();

  const inputShell = document.getElementById("input-shell");
  const inputBackdrop = document.getElementById("input-backdrop");
  const inputText = document.getElementById("input-text");
  const inputMeta = document.getElementById("input-meta");
  const outputView = document.getElementById("output-view");
  const statusCounter = document.getElementById("status-counter");
  const feedbackMsg = document.getElementById("feedback-msg");

  const btnManual = document.getElementById("btn-manual");
  const btnScroll = document.getElementById("btn-scroll");
  const btnDiff = document.getElementById("btn-diff");
  const btnReset = document.getElementById("btn-reset");
  const btnDeanon = document.getElementById("btn-deanon");
  const btnAnon = document.getElementById("btn-anon");
  const btnCopy = document.getElementById("btn-copy");

  const privacyPopoverWrap = document.getElementById("privacy-popover-wrap");
  const privacyInfoBtn = document.getElementById("privacy-info-btn");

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
    pointerDownPos: null,
    feedbackTimer: null,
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

  function updateCounters() {
    const stats = engine.getStats();
    const label = stats.variableCount === 1 ? "variable" : "variables";
    statusCounter.textContent = stats.variableCount + " " + label + " in memory";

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
      btn.className = "btn btn-sm";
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
    state.lastMode = null;
    state.lastOutput = "";
    state.lastInputHl = [];
    state.lastOutputHl = [];
    state.inputSpans = [];
    state.inputDirty = false;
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
        () => showFeedback("Output copied"),
        () => showFeedback("Unable to access clipboard")
      );
      return;
    }
    showFeedback("Manual copy required in this browser");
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

  // Privacy info popover (click to pin/toggle for mobile and desktop)
  function setPrivacyPopoverOpen(open) {
    if (!privacyPopoverWrap || !privacyInfoBtn) {
      return;
    }
    privacyPopoverWrap.classList.toggle("is-open", open);
    privacyInfoBtn.setAttribute("aria-expanded", String(open));
  }

  if (privacyInfoBtn && privacyPopoverWrap) {
    privacyInfoBtn.addEventListener("click", (event) => {
      event.stopPropagation();
      const next = !privacyPopoverWrap.classList.contains("is-open");
      setPrivacyPopoverOpen(next);
    });

    document.addEventListener("click", (event) => {
      if (
        privacyPopoverWrap.classList.contains("is-open") &&
        !privacyPopoverWrap.contains(event.target)
      ) {
        setPrivacyPopoverOpen(false);
      }
    });

    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && privacyPopoverWrap.classList.contains("is-open")) {
        setPrivacyPopoverOpen(false);
        privacyInfoBtn.focus();
      }
    });
  }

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
    outputView.textContent = "";
  });

  // Clean initial state
  renderViews();
})();
