# LLM Anonymizer / Deanonymizer — RAM only

Local Python / Tkinter utility to anonymize sensitive data (secrets, tokens, DSNs, IPs, emails, domains) before sending text to an LLM, then rehydrate the response strictly in memory (**RAM only**, zero files written to disk).

---

## 1. Installation on a New Machine (PowerShell)

### Verify Python and Tkinter

```powershell
python --version
python -m tkinter
```

A small test window should open. If `python` is not recognized or Tkinter is missing, install Python 3.12 via `winget`:

```powershell
winget install -e --id Python.Python.3.12
```

### Place the Script

```powershell
New-Item -ItemType Directory -Path "$env:USERPROFILE\Tools\anon-llm" -Force | Out-Null
# Copy llmanon.py into this folder
```

No third-party dependencies are required (Python standard library only: `ctypes`, `re`, `tkinter`).

### Launch from the Command Line

```powershell
python "$env:USERPROFILE\Tools\anon-llm\llmanon.py"
```

---

## 2. Create a Windows Shortcut

To launch the application without keeping a PowerShell/CMD window open in the background, use `pythonw.exe`:

```powershell
$target   = (Get-Command pythonw.exe -ErrorAction Stop).Source
$script   = "$env:USERPROFILE\Tools\anon-llm\llmanon.py"
$workDir  = "$env:USERPROFILE\Tools\anon-llm"
$shortcut = "$env:USERPROFILE\Desktop\Anon LLM.lnk"

$wsh = New-Object -ComObject WScript.Shell
$lnk = $wsh.CreateShortcut($shortcut)
$lnk.TargetPath       = $target
$lnk.Arguments        = "`"$script`""
$lnk.WorkingDirectory = $workDir
$lnk.WindowStyle      = 7
$lnk.Description      = "LLM Anonymizer / Deanonymizer (RAM only)"
$lnk.Save()
```

---

## 3. How It Works

### Anonymization Pipeline (`do_anon`)

1. **Existing token protection**: `@@TYPE_N@@` patterns already present (including manual tokens) are temporarily replaced with `__KEEP_PROT_i__` placeholders to prevent double anonymization.
2. **Sequential rule passes (`RULES`)**, ordered from most specific to most generic:
   * Multi-line private keys (`PRIVATE_KEY`)
   * DSNs / URIs with credentials (`CREDENTIAL_URI`, with `rsplit("@", 1)` to tolerate `@` inside passwords)
   * URL hosts (`URL`, filtered by public domain allowlist)
   * Cloud / Git access keys (`ACCESS_KEY`)
   * Bearer headers and JWTs (`TOKEN`)
   * Sensitive key/value pairs (`SECRET`)
   * Robot accounts (`ROBOT_USER`)
   * IPv6 and IPv4 addresses (`IPV6`, `IPV4`)
   * Email addresses (`EMAIL`)
   * Domains (`DOMAIN`), filtered by public allowlists, technical filenames, Python module prefixes, and ignored extensions.
3. **Protected token restoration** and highlight refresh on **INPUT / OUTPUT**.

### Deanonymization Pipeline (`do_deanon`)

* Builds a lookup table from `to_orig` (tolerating Markdown wrappers `` ` `` or `**`, as well as `__...__` and bare variants).
* Performs a single-pass replacement with a combined regex to prevent collisions on adjacent tokens.

### Memory Management (RAM only)

* `to_token` / `to_orig`: bidirectional value ↔ token dictionaries.
* `manual_tokens`: set of manually created tokens (highlighted in blue).
* `session_allowlist`: temporary exclusions for the current session.
* `Reset RAM`: clears mappings, exclusions, counters, and highlights.

---

## 4. Interface and Controls

### Top Area

* **INPUT**: raw text to anonymize or LLM response containing `@@TYPE_N@@` tokens.
* **`Exclusions: N` badge** (top right): opens the session exclusions window to restore excluded items in bulk.

### Control Bar

* **Left**:
  * **`Manual`**: replaces the current selection in **INPUT** with a `@@MASKED_N@@` token (or the label configured via `MANUAL_TOKEN_LABEL`) and re-runs anonymization.
  * **`Scroll`**: toggles vertical scroll synchronization between **INPUT** and **OUTPUT**.
  * **`Diff`**: toggles visual highlights.
* **Right**:
  * **`X variables in memory`**: compact counter of active mappings.
  * **`Reset RAM`**: full wipe of the in-memory session.
  * **`← Deanonymize`**: restores tokens found in **INPUT** into **OUTPUT**.
  * **`Anonymize →`**: produces the anonymized output in **OUTPUT**.

### Direct Interactions

* **Click red / yellow highlight (INPUT)**: toggles the item in `session_allowlist` (exclude / restore) and recalculates immediately.
* **Click blue highlight (INPUT)**: undoes the manual token and restores the original text.
* **`Copy output` button** (docked bottom-right of **OUTPUT**): copies the cleaned output to the clipboard.
