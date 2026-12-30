# llmanon — LLM Anonymizer / Deanonymizer (RAM only)

**100% RAM-only** anonymizer and deanonymizer for redacting secrets, tokens, DSNs, IPs, emails, and domains (`@@TYPE_N@@`, `@@MASKED_N@@`) before sending prompts to an LLM, then restoring the response strictly in memory.

## Components

- **Desktop Application (Python / Tkinter)** → [`src/`](src/)
  - Standalone script: [`src/llmanon.py`](src/llmanon.py)
  - Documentation & Windows setup: [`src/README.md`](src/README.md)
- **RAM-only Web Console (GitHub Pages)** → [`web/`](web/)
  - Matte dark static interface, zero external dependencies, strict CSP, no browser storage, no network calls.
  - Live URL: https://llmanon.github.io/
- **Offline Bundle** → [GitHub Releases](https://github.com/llmanon/llmanon.github.io/releases/latest)
  - **`llmanon-offline.zip`** (`llmanon-local.html`, `llmanon.py`, `llmanon-win.bat`, `llmanon-lin.sh`, `README.txt`), standalone **`llmanon-local.html`**, standalone **`llmanon.py`**, and **`SHA256SUMS`**.

## Security & Privacy Guarantees

RAM-only execution rules, strict Content Security Policy (CSP), token format parity, and `SHA256SUMS` verification instructions are documented in [`SECURITY.md`](SECURITY.md).
