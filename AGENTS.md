# AGENTS.md — Project Governance & Memory (`llmanon`)

Repository: `github.com/llmanon/llmanon.github.io`  
Goal: structure and maintain the **RAM-only** web console (GitHub Pages) and the **offline bundle** around `src/llmanon.py`, in **100% DevOps / IaC** mode, step by step.

---

## 1. Non-Negotiable Rules (Invariants)

1. **Governance & memory kept up to date**: maintain `AGENTS.md`, `.antigravity/config.json`, and `.antigravity/DECISIONS.md` after every validated change.
2. **Preserve existing functionality**: keep `src/llmanon.py` and `src/preview.jpg` fully functional with zero regressions.
3. **Strict RAM-only (web & desktop)**:
   - Zero disk or browser persistence: strict prohibition of `localStorage`, `sessionStorage`, `IndexedDB`, `document.cookie`, and Cache API / persistent Service Workers.
   - Zero outbound network calls from the app: strict prohibition of `fetch`, `XMLHttpRequest`, `navigator.sendBeacon`, `WebSocket`, `EventSource`, and external assets (CDNs, remote fonts, analytics).
   - Pressing `F5` (reload) or clicking `Reset RAM` completely wipes mappings, counters, session exclusions, highlights, and text panels.
4. **Zero-leak & strict CSP**:
   - Required minimum CSP policy in `web/index.html`:
     `default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'`
   - Zero inline scripts, zero inline styles (`'unsafe-inline'` forbidden), zero trackers, zero telemetry.
5. **Zero secrets / client data**:
   - No real names, internal domains, real IPs, credentials, or real tokens anywhere in the repo, fixtures, docs, or tests.
   - Use strictly synthetic or RFC-reserved values (`example.com`, `exemple.fr`, `192.0.2.x`, `198.51.100.x`, `203.0.113.x`, `2001:db8::/32`, generated dummy tokens).
6. **Token format parity with `src/llmanon.py`**:
   - Automatic tokens: `@@TYPE_N@@` (e.g. `@@PRIVATE_KEY_1@@`, `@@CRED_USER_1@@`, `@@PASSWORD_1@@`, `@@HOST_1@@`, `@@ACCESS_KEY_1@@`, `@@TOKEN_1@@`, `@@SECRET_1@@`, `@@ROBOT_USER_1@@`, `@@IPV6_1@@`, `@@IPV4_1@@`, `@@EMAIL_1@@`, `@@DOMAIN_1@@`, `@@DOMAIN_SUFFIX_1@@`).
   - Manual tokens: `@@MASKED_N@@` (`MANUAL_TOKEN_LABEL = "MASKED"`).
   - Partial domain masking: `PARTIAL_DOMAIN_KEEP_LABELS = 2` (e.g. `svc.apps.@@DOMAIN_SUFFIX_1@@`).
   - Tolerant deanonymization for Markdown wrappers (`` `...` ``, `**...**`), `__BARE__`, and bare forms (`len >= 6`).
7. **Project language**: 100% English across codebase, UI, documentation, launchers, tests, workflows, and governance files.

---

## 2. Repository Layout

```text
.
├── .antigravity/
│   ├── config.json                  # Machine-readable governance & step tracking
│   └── DECISIONS.md                 # Architecture Decision Records (ADR)
├── .github/workflows/
│   ├── ci.yml                       # Python/JS tests + RAM-only/CSP audit + bundle check
│   ├── pages.yml                    # GitHub Pages deployment of web/
│   └── release.yml                  # Ergonomic offline bundle & GitHub Release (tag v*.*.*)
├── .gitignore
├── AGENTS.md                        # This file (operational contract for agents)
├── README.md                        # Concise root entry point linking to src/ and web/
├── scripts/
│   └── build_offline_bundle.py      # Deterministic builder (llmanon-offline.zip, llmanon-local.html, llmanon.py, SHA256SUMS)
├── src/
│   ├── README.md                    # Desktop application documentation
│   ├── llmanon.py                   # Python / Tkinter desktop app (source of truth for rules)
│   └── preview.jpg                  # Existing visual preview
├── tests/
│   └── test_rules.py                # Python rules + JS parity + RAM-only/CSP audit + bundle tests
└── web/
    ├── assets/
    │   └── favicon.svg              # Minimalist matte-black ">" console favicon ('self')
    ├── index.html                   # Minimalist matte-black RAM-only console, strict CSP
    ├── styles.css                   # Windows Terminal matte-black theme (local fonts only)
    ├── engine.js                    # RAM-only engine aligned with src/llmanon.py
    └── app.js                       # RAM-only UI controller (zero inline, zero storage/network)
```

---

## 3. Agent Execution Rules

- **Validated incremental delivery**: confirm each structural milestone with the user and keep governance files synchronized.
- **Systematic verification**: run `python -m unittest discover -s tests -p "test_*.py" -v` and inspect `git status` after every change.
- **GitHub Actions workflows (IaC)**:
  - Explicit least-privilege permissions (`permissions: contents: read`, scoped elevation per job only).
  - Official GitHub actions (`actions/*`) and preinstalled `gh` CLI only; avoid unnecessary third-party actions.
- **Testing & security conventions**:
  - Any rule change in `src/llmanon.py` must stay synchronized with `web/engine.js` and be covered in `tests/test_rules.py`.
  - Any change in `web/` must pass the static RAM-only / CSP audit in `tests/test_rules.py`.

---

## 4. Milestone Tracking

| Step | Scope | Status |
| --- | --- | --- |
| **Step 1** | Governance & memory (`AGENTS.md`, `.antigravity/config.json`, `.antigravity/DECISIONS.md`), `git status` check, roadmap | Completed |
| **Step 2** | `src/` reorganization + root `README.md`, `web/` RAM-only matte dark console + `.github/workflows/pages.yml` | Completed |
| **Step 3** | Ergonomic offline bundle (`llmanon-offline.zip` with `llmanon-win.bat` / `llmanon-lin.sh`, `llmanon.py`, `SHA256SUMS`), `tests/test_rules.py`, `ci.yml`, `release.yml`, full English standardization | Completed |
