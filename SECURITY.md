# Security Policy (`llmanon`)

`llmanon` is designed from the ground up as a **100% RAM-only** anonymizer and deanonymizer for code snippets, logs, and configuration files.

## Core Security Invariants

1. **Strict RAM-Only Execution**
   - All anonymization, deanonymization, manual masking, session exclusions, and local file reads run strictly in volatile memory.
   - Zero browser persistence: no `localStorage`, `sessionStorage`, `IndexedDB`, cookies, or Cache API storage.
   - Zero outbound network calls: no `fetch`, `XMLHttpRequest`, `navigator.sendBeacon`, `WebSocket`, `EventSource`, external fonts, CDNs, or analytics.
   - Pressing `F5` (reload) or clicking **Reset RAM** (or closing the desktop app) immediately wipes all mappings, counters, exclusions, and text panels from memory.

2. **Strict Content Security Policy (CSP)**
   - Hosted web console (`web/index.html`):
     ```text
     default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'
     ```
   - Standalone offline HTML (`llmanon-local.html`):
     - Zero `'unsafe-inline'` directives — inline styles and scripts are locked with exact `'sha256-...'` hashes alongside `connect-src 'none'`.

3. **Token Format Parity**
   - Automatic tokens follow `@@TYPE_N@@` and manual masks follow `@@MASKED_N@@` across both the web console (`web/engine.js`) and the standalone Python/Tkinter desktop app (`src/llmanon.py`).

4. **Best-Effort Detection Notice**
   - Automated pattern matching cannot guarantee 100% coverage of custom, proprietary, or obfuscated secret formats.
   - Always review `OUTPUT` manually before sharing it with an LLM or any third party, and use **Manual** (`@@MASKED_N@@`) to mask any remaining sensitive values.

## Verifying Offline Releases (`SHA256SUMS`)

Every release publishes a `SHA256SUMS` file covering `llmanon-local.html`, `llmanon-offline.zip`, and `llmanon.py`:

- **Linux / macOS**:
  ```sh
  sha256sum -c SHA256SUMS
  ```
- **Windows (PowerShell)**:
  ```powershell
  Get-FileHash llmanon-local.html, llmanon-offline.zip, llmanon.py -Algorithm SHA256
  Get-Content SHA256SUMS
  ```

## Reporting a Vulnerability

If you discover a security issue, CSP bypass, or false-negative bypass for a standard secret format, please report it via GitHub Security Advisories or open an issue (using synthetic/redacted examples only — never real secrets) on `https://github.com/llmanon/llmanon.github.io`.
