# llmanon — LLM Anonymizer / Deanonymizer (RAM only)

**100% RAM-only** anonymizer and deanonymizer for redacting secrets, tokens, DSNs, IPs, emails, and domains (`@@TYPE_N@@`, `@@MASKED_N@@`) before sending prompts to an LLM, then restoring the response strictly in memory.

## Components

- **Desktop Application (Python / Tkinter)** → [`src/`](src/)
  - Standalone script: [`src/llmanon.py`](src/llmanon.py)
  - Documentation & Windows setup: [`src/README.md`](src/README.md)
  - Preview: [`src/preview.jpg`](src/preview.jpg)
- **RAM-only Web Console (GitHub Pages)** → [`web/`](web/)
  - Matte dark static interface, zero external dependencies, strict CSP, no browser storage, no network calls.
  - Live URL: https://llmanon.github.io/
- **Offline Bundle** → [GitHub Releases](https://github.com/llmanon/llmanon.github.io/releases/latest)
  - Zero-install single-file **`llmanon-local.html`** (double-click in any browser, zero Python, strict SHA-256 CSP).
  - Ready-to-use **`llmanon-offline.zip`** (`llmanon.py`, `llmanon-win.bat`, `llmanon-lin.sh`, `README.txt`), standalone **`llmanon.py`**, and **`SHA256SUMS`**.

## Governance & Security Guarantees

Architecture rules, security invariants (RAM-only, zero-leak CSP, zero client data), and Architecture Decision Records are maintained in [`AGENTS.md`](AGENTS.md), [`.antigravity/config.json`](.antigravity/config.json), and [`.antigravity/DECISIONS.md`](.antigravity/DECISIONS.md).
