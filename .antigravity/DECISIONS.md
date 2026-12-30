# Architecture Decision Records (ADR) — `llmanon`

Log of architectural decisions maintained across validated milestones.

---

## ADR-001 — Incremental DevOps/IaC Governance and Persistent Memory
- **Date**: 2026-12-30
- **Step**: 1
- **Status**: Accepted
- **Context**: The project is evolving from a local script (`src/llmanon.py`) into a dual distribution (GitHub Pages web console + automated offline bundle) managed through IaC workflows.
- **Decision**:
  - Maintain three governance files at the root and under `.antigravity/`: `AGENTS.md`, `.antigravity/config.json`, and `.antigravity/DECISIONS.md`.
  - Progress strictly in validated steps without modifying out-of-scope files.
- **Consequences**: Complete traceability of security decisions and reliable context resumption for any agent or contributor.

---

## ADR-002 — Strict RAM-only Guarantee and Zero-Leak Web Policy
- **Date**: 2026-12-30
- **Step**: 1
- **Status**: Accepted
- **Context**: The tool processes sensitive excerpts (secrets, DSNs, keys, IPs, domains) before sending prompts to an LLM. Any browser persistence or network request would compromise confidentiality.
- **Decision**:
  - Forbid all browser storage APIs (`localStorage`, `sessionStorage`, `IndexedDB`, cookies, Cache API) and all network APIs (`fetch`, `XMLHttpRequest`, `sendBeacon`, `WebSocket`, `EventSource`).
  - Enforce a strict `Content-Security-Policy` without `'unsafe-inline'`: `default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'`.
  - Load zero external fonts, icons, or libraries from CDNs; zero trackers.
  - Guarantee that `F5` and `Reset RAM` completely clear volatile memory.
  - Enforce these constraints automatically in CI.
- **Consequences**: Zero runtime front-end dependencies, minimal attack surface, and immediate auditability via code inspection and automated tests.

---

## ADR-003 — Rule Engine Parity and Backward Compatibility
- **Date**: 2026-12-30
- **Step**: 1 (updated in Step 2)
- **Status**: Accepted
- **Context**: `src/llmanon.py` defines the rule order (`PRIVATE_KEY`, `CREDENTIAL_URI`, `URL`, `ACCESS_KEY`, `TOKEN`, `SECRET`, `ROBOT_USER`, `IPV6`, `IPV4`, `EMAIL`, `DOMAIN`), allowlists, partial domain masking (`PARTIAL_DOMAIN_KEEP_LABELS = 2`), token format (`@@TYPE_N@@`, `@@MASKED_N@@`), and tolerant deanonymization.
- **Decision**:
  - Keep `src/llmanon.py`, `src/preview.jpg`, and `src/README.md` functional with zero regressions.
  - Align the JavaScript engine (`web/engine.js`) with `src/llmanon.py` semantics and token format (`@@TYPE_N@@`, `@@MASKED_N@@`).
  - Forbid real client data or real secrets in the repository and test suites (synthetic/RFC values only).
- **Consequences**: Anonymizing via the web console or `src/llmanon.py` produces a consistent, predictable, and reversible token format.

---

## ADR-004 — Dual Distribution: GitHub Pages + Offline Bundle (IaC)
- **Date**: 2026-12-30
- **Step**: 1 (Pages in Step 2, CI/Release in Step 3)
- **Status**: Accepted
- **Context**: Some users prefer instant browser access with zero installation (GitHub Pages), while isolated/air-gapped environments require a standalone offline package.
- **Decision**:
  - Publish `web/` via `.github/workflows/pages.yml` with a direct link to GitHub Releases.
  - Build the offline bundle via `scripts/build_offline_bundle.py` and publish via `.github/workflows/release.yml`, gated by `.github/workflows/ci.yml` and `tests/test_rules.py`.
- **Consequences**: Reproducible, versioned, end-to-end verified delivery pipeline.

---

## ADR-005 — `src/` / `web/` Separation and Static Console Architecture
- **Date**: 2026-12-30
- **Step**: 2
- **Status**: Accepted
- **Context**: The Python desktop application (`src/llmanon.py`, `src/preview.jpg`, `src/README.md`) was placed under `src/` to cleanly separate the desktop app from the static web console (`web/`).
- **Decision**:
  - Keep a concise root `README.md` linking to `src/`, `web/`, and GitHub Releases.
  - Structure `web/` with zero bundler or external dependencies: `index.html`, `styles.css`, `engine.js` (reusable in browser and Node for tests), `app.js` (RAM-only UI with `Reset RAM` + `pagehide` wipe), `favicon.svg`.
  - Render INPUT highlights via a synchronized backdrop layer under `<textarea>` (zero inline styles/scripts), enabling native editing, text selection for `Manual`, and direct red/yellow/blue click interactions matching `src/llmanon.py`.
- **Consequences**: Full CSP compliance both on GitHub Pages and when opened locally.

---

## ADR-006 — Deterministic Offline Packaging, Headless Tests, and First-Party CI
- **Date**: 2026-12-30
- **Step**: 3
- **Status**: Accepted
- **Context**: The offline bundle must be SHA-256 verifiable and the CI/Release pipeline should minimize third-party supply-chain exposure.
- **Decision**:
  - `tests/test_rules.py` runs `src/llmanon.py` headlessly (`unittest`, zero external dependencies, 100% synthetic/RFC fixtures), validates parity with `web/engine.js` via Node, audits RAM-only/CSP invariants, and verifies bundle determinism.
  - `.github/workflows/ci.yml` and `.github/workflows/release.yml` use only official `actions/*` and the preinstalled `gh` CLI with explicit least-privilege permissions.
- **Consequences**: Reproducible builds, automated security gates on every push/PR/release, and zero unvetted third-party CI actions.

---

## ADR-007 — Migration to GitHub Organization `llmanon/llmanon.github.io`
- **Date**: 2026-12-30
- **Status**: Accepted
- **Context**: Desired GitHub Pages URL is `https://llmanon.github.io/` without a personal username, remaining 100% free, 100% GitHub, and monorepo-based.
- **Decision**:
  - Transfer the monorepo to the `llmanon` GitHub organization and rename it to `llmanon.github.io`.
  - Update Git remote, Releases links in `web/index.html`, `README.md`, `tests/test_rules.py`, and governance files.
- **Consequences**: Web console served at root `https://llmanon.github.io/`, Releases centralized at `github.com/llmanon/llmanon.github.io/releases`.

---

## ADR-008 — Ergonomic Offline Bundle (`llmanon-offline.zip` + Launchers + `SHA256SUMS`)
- **Date**: 2026-12-30
- **Status**: Accepted
- **Context**: End users downloading an offline release do not need raw repository internals (`src/`, `web/`, tests, workflows), only a ready-to-run folder for Windows and Linux/macOS.
- **Decision**:
  - `scripts/build_offline_bundle.py` generates exactly 3 release artifacts in `dist/`: `llmanon-offline.zip`, `llmanon.py` (standalone copy of `src/llmanon.py`), and `SHA256SUMS` covering both files.
  - `llmanon-offline.zip` contains strictly `llmanon/` with 4 files: `llmanon.py`, `llmanon-win.bat` (Windows launcher with `pythonw`/`pyw`/`python` detection + optional `winget` Python 3.12 install or manual instructions), `llmanon-lin.sh` (executable `0755`, checks `python3` + `tkinter`, optional `apt-get`/`dnf`/`pacman`/`brew` install or manual instructions), and concise `README.txt`.
  - `.github/workflows/release.yml` publishes strictly `llmanon-offline.zip`, `llmanon.py`, and `SHA256SUMS` on `v*.*.*` tags.
- **Consequences**: Immediate double-click / terminal UX, standard SHA-256 verification, and minimal deterministic archives.

---

## ADR-009 — Full English Localization & Explicit OS Launcher Names
- **Date**: 2026-12-30
- **Status**: Accepted
- **Context**: Standardizing the entire project in English improves accessibility and maintainability, and explicit OS suffixes make the offline bundle launchers immediately self-explanatory.
- **Decision**:
  - Rename the offline bundle launchers to `llmanon-win.bat` (Windows) and `llmanon-lin.sh` (Linux/macOS).
  - Translate all user-facing strings, comments, docs, launchers, tests, workflows, and governance files to 100% English while keeping all anonymization/deanonymization rules, allowlists, token formats, and security invariants strictly unchanged.
- **Consequences**: Uniform English experience across desktop app, web console, offline launchers, documentation, and CI/CD with zero functional regression.

---

## ADR-010 — Web Console UX Enhancements & Standalone Single-File `llmanon-local.html`
- **Date**: 2026-12-30
- **Status**: Accepted
- **Context**: Users need a frictionless offline option requiring zero Python installation and zero OS warnings, plus streamlined web ergonomics (copy button confirmation, uncluttered workspace via a topbar User Guide popover, and RAM-only local file drag-and-drop / download).
- **Decision**:
  - Add topbar **User Guide** and **Disclaimer** popovers next to **Local Only · No Data Upload** (hoverable on desktop, click-to-pin for mobile/desktop) plus a hover/click token-breakdown popover on the in-memory variable counter (`N SECRET · N IPV4 · ...`).
  - Add `Copied!` 1.5 s confirmation state on **Copy output**, RAM-only local file import via drag-and-drop / **Import file** (`FileReader`, 5 MB safety cap, zero upload), and **Download output** via ephemeral `Blob` URLs (`URL.revokeObjectURL`).
  - Extend `scripts/build_offline_bundle.py` and `.github/workflows/release.yml` to build and publish a deterministic single-file `llmanon-local.html` alongside `llmanon-offline.zip`, `llmanon.py`, and `SHA256SUMS`. Inline CSS and JS in `llmanon-local.html` are authorized strictly via computed CSP `'sha256-...'` hashes (still zero `'unsafe-inline'`, `default-src 'none'`, `connect-src 'none'`).
- **Consequences**: Zero-install offline execution in any browser while maintaining strict RAM-only and zero-leak CSP guarantees.

---

## ADR-011 — Minimalist Matte-Black Windows Console Redesign & `web/assets/favicon.svg`
- **Date**: 2026-12-30
- **Status**: Accepted
- **Context**: Consolidating added controls and info badges into a unified, distraction-free modern Windows Terminal aesthetic improves readability and visual hierarchy without changing any security or functional behavior.
- **Decision**:
  - Adopt a neutral matte-black palette (`#0a0a0a` background, `#111111` panels, `#262626` borders, `#f2f2f2` / `#8a8a8a` typography) with monospace terminal identity and restrained functional accents only.
  - Replace the shield favicon with a minimalist matte-black `>` prompt icon at `web/assets/favicon.svg` (inlined as a data URI into `llmanon-local.html`).
  - Keep a minimalist 1-line header (`> llmanon` on the left; `Offline bundle` + `Exclusions: N` on the right), a unified 1-line pill control bar (`Manual`, `Scroll`, `Diff`, memory counter popover, `Reset RAM`, `← Deanonymize`, `Anonymize →`), aligned `Download output` / `Copy output` on the `OUTPUT` header, and move `Local Only · No Data Upload`, `User Guide`, and `Disclaimer` into a 1-line bottom footer bar with upward-opening popovers (`bottom: calc(100% + 10px)`).
- **Consequences**: Clean, cohesive console interface with zero clipped popovers and full parity with `llmanon-local.html`.

---

## ADR-012 — Inverted Double-Terminal Contrast (Anthracite Canvas / Matte-Black Terminals)
- **Date**: 2026-12-30
- **Status**: Accepted
- **Context**: A deep anthracite page background makes the matte-black `INPUT` and `OUTPUT` terminal panes visually distinct while merging all controls into the `OUTPUT` tab row maximizes vertical space for logs and prompts.
- **Decision**:
  - Set page canvas (`body`) to deep anthracite (`#1b1f26`) and `INPUT` / `OUTPUT` terminal panes to deep matte black (`#090b0e`) with `#2f3642` borders and fused folder-style `INPUT` / `OUTPUT` top tabs.
  - Merge the action bar onto the `OUTPUT` tab row (1 single line on desktop: `OUTPUT` + `Manual` · `Scroll` · `Diff` on the left; memory counter popover · `Reset RAM` · `← Deanonymize` · `Anonymize →` · `Download output` · `Copy output` on the right).
  - Use high-contrast active states on `Scroll` and `Diff` (bright cyan border `#38bdf8`, tinted background, and glowing status dot) while keeping `Anonymize →` emerald green and `Reset RAM` sober red.
- **Consequences**: Sharper visual separation between workspace and chrome, more vertical editing space, and unmistakable toggle states.

---

## ADR-013 — Ultra-Dark Anthracite Framing, Internal Terminal Controls & Centered 4-Pill Footer
- **Date**: 2026-12-30
- **Status**: Accepted
- **Context**: Final layout refinement to keep outer framing ultra-dark and subtle, group panel-specific actions directly inside their own terminal frames, and balance the bottom utility bar.
- **Decision**:
  - Darken page canvas to `#111317` framing deep matte-black `#07080a` terminal frames (`#252b35` border).
  - Place `N chars` + `Import file` inside the `INPUT` terminal header (top right) and `Download output` + `Copy output` inside the `OUTPUT` terminal header (top right), keeping a clean 1-line central bar (`Manual`, `Scroll`, `Diff` on the left; memory counter popover, `Reset RAM`, `← Deanonymize`, `Anonymize →` on the right).
  - Center the 4 color-coded pills in the bottom footer in exact order: `Local Only` (green), `Disclaimer` (sober red), `User Guide` (sober blue), and `Offline bundle` (sober yellow), with centered upward popovers.
- **Consequences**: Balanced, self-contained terminal panels with zero visual clutter and full responsive popover readability.

---

## ADR-014 — Fused `INPUT` / `OUTPUT` Top Tabs & Bottom-Right In-Terminal Action Docks
- **Date**: 2026-12-30
- **Status**: Accepted
- **Context**: Combining the seamless folder-style `INPUT` / `OUTPUT` top tabs with discreet bottom-right overlay docks inside each terminal preserves the ultra-dark anthracite framing, central 1-line control bar, and centered 4-pill footer while maximizing clean text area.
- **Decision**:
  - Restore fused top tabs (`INPUT` and `OUTPUT`) seamlessly connected to each `#07080a` terminal border.
  - Dock `N chars` + `Import file` in the bottom-right corner inside `INPUT`, and `Download output` + `Copy output` in the bottom-right corner inside `OUTPUT`, with matching `48px` bottom padding on backdrop, textarea, and output view so bottom lines are never obscured and diff alignment stays exact.
- **Consequences**: Signature terminal aesthetic with zero text overlap and exact parity with `src/llmanon.py`'s bottom-right docked copy button.

---

## ADR-015 — `Exclusions: N` Inside `INPUT` Top-Right & Control Bar Aligned on `OUTPUT` Tab Row
- **Date**: 2026-12-30
- **Status**: Accepted
- **Context**: Moving session exclusions directly into `INPUT` (where click-to-exclude happens) and aligning the primary action controls on the same horizontal line as the `OUTPUT` tab maximizes vertical editing space and visual cohesion.
- **Decision**:
  - Move `Exclusions: N` from the top header to a discreet top-right dock inside `INPUT` (`.terminal-corner-top-right`), with matching `40px` top padding on both `.editor-backdrop` and `.editor-textarea` so line 1 is never obscured and diff alignment remains exact.
  - Place `Manual`, `Scroll`, `Diff` (left) and `N variables in memory`, `Reset RAM`, `← Deanonymize`, `Anonymize →` (right) on the `OUTPUT` tab row (`.output-control-row`), outside the `OUTPUT` terminal border on 1 single desktop line.
- **Consequences**: Minimal top header, context-local exclusions control, and maximum terminal height without sacrificing single-line desktop ergonomics.

---

## ADR-016 — Right-Aligned Control Bar & Symmetric Top-Right Memory Counter in `OUTPUT`
- **Date**: 2026-12-30
- **Status**: Accepted
- **Context**: Keeping the fused `OUTPUT` tab isolated on the left avoids any visual crowding while placing `N variables in memory` in the top-right corner of `OUTPUT` creates exact symmetry with `Exclusions: N` in `INPUT`.
- **Decision**:
  - Group all 6 action pills on the right side of the `OUTPUT` tab row in order: `Manual`, `Scroll`, `Diff`, `Reset RAM`, `← Deanonymize`, `Anonymize →`.
  - Move `N variables in memory` inside `OUTPUT` top-right (`.terminal-corner-top-right`) with matching `40px` top clearance on `.output-view` and a downward-opening right-aligned token breakdown popover (`.popover-down`, `top: calc(100% + 8px)`).
- **Consequences**: Clean left/right balance on the `OUTPUT` row, mirrored corner docks across both terminals, and unclipped downward popover rendering.

---

## ADR-017 — Isolated, Reversible Full-Viewport Circuit & Hover 5-Stage Product Pipeline
- **Date**: 2026-12-30
- **Status**: Accepted (reversible UI experiment)
- **Context**: Replacing abstract edge clusters with a uniform full-viewport orthogonal/45-degree circuit (passing continuously beneath `INPUT` and `OUTPUT`) plus a hover-revealed 5-stage vertical product pipeline (`</>` → `>` → `✦` → `<` → `{ }`) directly reinforces `llmanon`'s anonymization/deanonymization mental model.
- **Decision**:
  - Mount `<canvas id="bg-pipeline" aria-hidden="true">` fixed at `z-index: 0` behind `.app-shell` (`z-index: 1`) with `pointer-events: none`.
  - Render a slightly denser, low-opacity (`10.5%`, `58px` lane spacing, 10 vertical bus columns) orthogonal + 45-degree circuit with rare slow ambient pulses (`5` pulses, `14–22 px/s`) across the whole viewport.
  - On hovering either free side margin outside the terminals, smoothly reveal a vertical 5-stage rounded-square pipeline (`</> → > → ✦ → < → { }`) with thin vector glyphs (no text labels), `220 ms` leave hysteresis, and slow cubic-eased fades (`1.4 s` fade-in, `1.8 s` fade-out) plus a calm descending stage-by-stage steel-cyan pulse.
  - Keep it 100% toggleable in one step via `<body data-bg-anim="off">` or `ENABLE_BG_PIPELINE = false` in `web/app.js`, with automatic pause on `document.hidden` and static rendering under `prefers-reduced-motion: reduce`.
- **Consequences**: Zero impact on terminal legibility or functionality; reinforces product purpose while remaining instantly reversible.

---

## ADR-018 — Animation-Free Offline `llmanon-local.html` Bundle
- **Date**: 2026-12-30
- **Status**: Accepted
- **Context**: The standalone offline HTML artifact (`llmanon-local.html`) should match `llmanon.github.io`'s exact matte-black / ultra-dark anthracite layout, controls, and 4-pill footer while remaining as lean and calm as possible with zero background canvas animations.
- **Decision**:
  - Mark the isolated background animation blocks with `BG_PIPELINE_START` / `BG_PIPELINE_END` markers in `web/styles.css` and `web/app.js`.
  - Have `scripts/build_offline_bundle.py` strip `<canvas id="bg-pipeline">`, `data-bg-anim`, and both CSS/JS `BG_PIPELINE` blocks before computing strict SHA-256 CSP hashes for `llmanon-local.html`.
  - Assert in `tests/test_rules.py` that `llmanon-local.html` contains zero canvas/pipeline animation code while retaining full UI parity and strict SHA-256 CSP.
- **Consequences**: Smaller, zero-animation standalone offline HTML with 100% visual and functional parity with the hosted console.

---

## ADR-019 — Desktop Tkinter App Visual Parity with Web Console (`llmanon — Code Sanitizer`)
- **Date**: 2026-12-30
- **Status**: Accepted
- **Context**: Users running the local Python/Tkinter app (`src/llmanon.py` via `llmanon-win.bat` / `llmanon-lin.sh`) should experience the exact same visual layout and ergonomics as `llmanon.github.io`, remaining 100% stdlib-only, RAM-only, and animation-free.
- **Decision**:
  - Align `src/llmanon.py` palette (`#111317` anthracite canvas, `#07080a` matte-black terminals, `#22262e` borders, Windows DWM dark titlebar) and fused `INPUT` / `OUTPUT` top tabs (`TerminalTab`).
  - Mirror every control position: `> llmanon` header; `Exclusions: N` (top-right inside `INPUT`); `N chars` + `Import file` (bottom-right inside `INPUT`); `Manual`, `Scroll`, `Diff`, `Reset RAM`, `← Deanonymize`, `Anonymize →` right-aligned on the `OUTPUT` tab row; `N variables in memory` (top-right inside `OUTPUT` opening a downward RAM breakdown popover); `Download output` + `Copy output` (`Copied!` 1.5 s feedback, bottom-right inside `OUTPUT`); and centered 4-pill color-coded footer (`Local Only`, `Disclaimer`, `User Guide`, `Offline bundle`).
  - Preserve 100% of anonymization/deanonymization rules, keyboard shortcuts (`Ctrl+Enter`, `Ctrl+Shift+Enter`), click-to-exclude, manual masking, and headless unit test compatibility.
- **Consequences**: Complete visual and functional unification across GitHub Pages, standalone `llmanon-local.html`, and desktop `src/llmanon.py`.

---

## ADR-020 — Seamless Tkinter Folder Tabs, Direct ZIP Download, `Code Source` Popover & Animated `llmanon-local.html`
- **Date**: 2026-12-30
- **Status**: Accepted
- **Context**: Improve visual polish of fused `INPUT`/`OUTPUT` tabs in Tkinter, make `Offline bundle` download `llmanon-offline.zip` in one click, surface direct transparency links (`Code Source` → repo, `llmanon-local.html`, `llmanon-offline.zip`, `SHA256SUMS`), and keep the reversible pipeline animation in `llmanon-local.html` while keeping `src/llmanon.py` strictly static.
- **Decision**:
  - Render `DarkTextPanel` with an explicit 1px outer border wrapper and a 1px `#07080a` top seam bridge directly under `TerminalTab` so `INPUT` / `OUTPUT` tabs join seamlessly with zero seam.
  - Point `Offline bundle` directly to `.../releases/latest/download/llmanon-offline.zip` across web, `llmanon-local.html`, and `src/llmanon.py`.
  - Add a `Code Source` footer button + popover/modal exposing direct links to the GitHub repository, `llmanon-local.html`, `llmanon-offline.zip`, and `SHA256SUMS`.
  - Keep `#bg-pipeline` (and its reversible `data-bg-anim="on"` toggle) in `llmanon-local.html` with recomputed strict SHA-256 CSP hashes (superseding ADR-018), while keeping `src/llmanon.py` strictly animation-free.
- **Consequences**: Seamless folder tabs on desktop, one-click ZIP download, full open-source/checksum transparency, and identical web experience in `llmanon-local.html`.

---

## ADR-021 — Clean Direct `Source Code` Link, Uniform Footer Icons & `llmanon-local.html` Inside `llmanon-offline.zip`
- **Date**: 2026-12-30
- **Status**: Accepted
- **Context**: Duplicating offline download links inside a `Source Code` popover added redundant UI next to `Offline bundle`, and users downloading `llmanon-offline.zip` expect the standalone animated `llmanon-local.html` to be included directly inside the archive alongside the Python launchers.
- **Decision**:
  - Replace the download popover/modal with a discreet direct `Source Code </>` pill linking to the GitHub repository, and add a matching `↓` icon badge on `Offline bundle` (direct `.zip` download) across web, `llmanon-local.html`, and `src/llmanon.py`.
  - Bundle `llmanon-local.html` (with `#bg-pipeline` animation preserved and exact SHA-256 CSP hashes) inside `llmanon-offline.zip` (`llmanon/llmanon-local.html`) as well as publishing it as a direct Release asset, verified via `cmp` in CI/Release and real ZIP extraction in `tests/test_rules.py`, while keeping `src/llmanon.py` strictly static.
- **Consequences**: Single complete offline archive (`llmanon-local.html` + `llmanon.py` + `llmanon-win.bat` + `llmanon-lin.sh` + `README.txt`), uniform English footer pills with matching icons, and enforced ZIP parity in CI/Release.

---

## ADR-022 — Remove Redundant `Offline bundle` Action from Offline Editions Only
- **Date**: 2026-12-30
- **Status**: Accepted
- **Context**: Users already running `llmanon-local.html` or the desktop Python/Tkinter app (`src/llmanon.py`) are already in offline mode, making the `Offline bundle ↓` download action redundant in those editions while it remains essential on the hosted web console (`llmanon.github.io`).
- **Decision**:
  - Keep `web/` completely unchanged (`Local Only`, `Disclaimer`, `User Guide`, `Offline bundle ↓`, `Source Code </>`).
  - Strip the `Offline bundle` footer link (and update the offline mode privacy bullet) during `build_single_file_html()` in `scripts/build_offline_bundle.py`, preserving `#bg-pipeline` + vertical pipeline and strict recalculated SHA-256 CSP hashes.
  - Remove the `Offline bundle ↓` button and unused download handler from `src/llmanon.py` while keeping seamless folder tabs and strictly zero background animation.
  - Enforce both rules in `tests/test_rules.py` (present on `web/`, absent in `llmanon-local.html` and `src/llmanon.py`).
- **Consequences**: Cleaner, context-appropriate 4-pill footer in offline editions with zero regression on the hosted web console or offline ZIP packaging.
