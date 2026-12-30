#!/usr/bin/env python3
"""Deterministic builder for llmanon offline distribution artifacts.

Uses only the Python standard library.
Generates in ``dist/`` (by default):
  - ``llmanon-offline.zip`` containing:
      llmanon/
      ├── llmanon-local.html
      ├── llmanon.py
      ├── llmanon-win.bat
      ├── llmanon-lin.sh
      └── README.txt
  - ``llmanon-local.html`` (single-file self-contained HTML console, zero Python,
    strict SHA-256 CSP, zero network)
  - ``llmanon.py`` (direct copy of ``src/llmanon.py``)
  - ``SHA256SUMS`` (SHA-256 checksums for ``llmanon-local.html``,
    ``llmanon-offline.zip``, and ``llmanon.py``)
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import re
import sys
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SOURCE_SCRIPT = Path("src") / "llmanon.py"
WEB_DIR = Path("web")

# Fixed timestamp to ensure deterministic ZIP builds across runs.
DETERMINISTIC_ZIP_DATE = (2026, 1, 1, 0, 0, 0)

ARCHIVE_ROOT = "llmanon"
ARCHIVE_NAME = "llmanon-offline.zip"
LOCAL_HTML_NAME = "llmanon-local.html"
STANDALONE_NAME = "llmanon.py"
CHECKSUMS_NAME = "SHA256SUMS"

WINDOWS_LAUNCHER_BAT = """@echo off
setlocal
chcp 65001 >nul 2>&1

set "SCRIPT_DIR=%~dp0"
set "APP=%SCRIPT_DIR%llmanon.py"

if not exist "%APP%" (
    echo [ERROR] File not found: "%APP%"
    pause
    exit /b 1
)

where pythonw >nul 2>&1
if not errorlevel 1 (
    pythonw -c "import sys, tkinter" >nul 2>&1
    if not errorlevel 1 (
        start "" pythonw "%APP%"
        exit /b 0
    )
)

where pyw >nul 2>&1
if not errorlevel 1 (
    pyw -c "import sys, tkinter" >nul 2>&1
    if not errorlevel 1 (
        start "" pyw "%APP%"
        exit /b 0
    )
)

where python >nul 2>&1
if not errorlevel 1 (
    python -c "import sys, tkinter" >nul 2>&1
    if not errorlevel 1 (
        start "" python "%APP%"
        exit /b 0
    )
)

echo.
echo Python 3 (with Tkinter) was not detected on this machine.
echo.

where winget >nul 2>&1
if errorlevel 1 goto :manual_install

choice /C YN /M "Install Python 3.12 via winget?"
if errorlevel 2 goto :manual_install

echo.
echo Installing Python 3.12 via winget...
winget install -e --id Python.Python.3.12
if errorlevel 1 goto :manual_install

echo.
echo Python 3.12 has been installed.
echo Please close this window and run llmanon-win.bat again.
echo.
pause
exit /b 0

:manual_install
echo.
echo Manual installation required:
echo   1. Download Python 3.12+ from https://www.python.org/downloads/
echo   2. Make sure to check "Add python.exe to PATH" and "tcl/tk and IDLE".
echo   3. Run llmanon-win.bat again once installed.
echo.
pause
exit /b 1
"""

UNIX_LAUNCHER_SH = """#!/usr/bin/env sh
set -u

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
APP="$SCRIPT_DIR/llmanon.py"

if [ ! -f "$APP" ]; then
    echo "[ERROR] File not found: $APP" >&2
    exit 1
fi

has_python_tk() {
    command -v python3 >/dev/null 2>&1 && python3 -c "import tkinter" >/dev/null 2>&1
}

if has_python_tk; then
    exec python3 "$APP"
fi

echo "Python 3 with Tkinter is not available on this machine."
echo ""

PKG_MGR=""
INSTALL_DESC=""

if command -v apt-get >/dev/null 2>&1; then
    PKG_MGR="apt-get"
    INSTALL_DESC="sudo apt-get update && sudo apt-get install -y python3 python3-tk"
elif command -v dnf >/dev/null 2>&1; then
    PKG_MGR="dnf"
    INSTALL_DESC="sudo dnf install -y python3 python3-tkinter"
elif command -v pacman >/dev/null 2>&1; then
    PKG_MGR="pacman"
    INSTALL_DESC="sudo pacman -Sy --noconfirm python tk"
elif command -v brew >/dev/null 2>&1; then
    PKG_MGR="brew"
    INSTALL_DESC="brew install python@3.12 python-tk@3.12"
fi

if [ -n "$PKG_MGR" ]; then
    echo "Suggested command ($PKG_MGR): $INSTALL_DESC"
    printf "Install Python 3 + Tkinter now? [y/N] "
    read -r REPLY
    case "$REPLY" in
        y|Y|yes|YES)
            case "$PKG_MGR" in
                apt-get)
                    sudo apt-get update && sudo apt-get install -y python3 python3-tk
                    ;;
                dnf)
                    sudo dnf install -y python3 python3-tkinter
                    ;;
                pacman)
                    sudo pacman -Sy --noconfirm python tk
                    ;;
                brew)
                    brew install python@3.12 python-tk@3.12
                    ;;
            esac
            if has_python_tk; then
                exec python3 "$APP"
            fi
            echo ""
            echo "Installation finished. If needed, open a new terminal and run ./llmanon-lin.sh again."
            exit 0
            ;;
    esac
fi

echo ""
echo "Manual installation required:"
echo "  - Debian / Ubuntu : sudo apt-get install python3 python3-tk"
echo "  - Fedora / RHEL   : sudo dnf install python3 python3-tkinter"
echo "  - Arch Linux      : sudo pacman -S python tk"
echo "  - macOS           : brew install python@3.12 python-tk@3.12"
echo "  - Other           : https://www.python.org/downloads/"
exit 1
"""

README_TXT = """llmanon — Offline Bundle (RAM-only)
===================================

RAM-ONLY GUARANTEE
- 100% local execution, zero network calls, zero files written to disk.
- Clicking "Reset RAM" or closing the window wipes all in-memory data.

ZERO-PYTHON BROWSER EDITION (INCLUDED)
1. Extract llmanon-offline.zip.
2. Double-click llmanon-local.html directly in any browser (zero Python,
   zero installation, strict zero-network SHA-256 CSP).

WINDOWS DESKTOP LAUNCH (PYTHON / TKINTER)
1. Extract llmanon-offline.zip.
2. Double-click llmanon-win.bat.
   (If Python 3.12+ / Tkinter is missing, the launcher offers installation via winget.)

LINUX / MACOS DESKTOP LAUNCH (PYTHON / TKINTER)
1. Extract llmanon-offline.zip.
2. Open a terminal inside the llmanon/ directory and run:
     chmod +x llmanon-lin.sh
     ./llmanon-lin.sh
   (Or run directly: python3 llmanon.py)

SHA-256 VERIFICATION (from the folder containing SHA256SUMS)
- Linux / macOS:
    sha256sum -c SHA256SUMS
- Windows (PowerShell):
    Get-FileHash llmanon-local.html, llmanon-offline.zip, llmanon.py -Algorithm SHA256
    Get-Content SHA256SUMS
"""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _normalize_lf(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _to_crlf(text: str) -> bytes:
    return _normalize_lf(text).replace("\n", "\r\n").encode("utf-8")


def _to_lf(text: str) -> bytes:
    return _normalize_lf(text).encode("utf-8")


def _csp_sha256(content: str) -> str:
    digest = hashlib.sha256(content.encode("utf-8")).digest()
    return "sha256-" + base64.b64encode(digest).decode("ascii")


def build_single_file_html(repo_root: Path = REPO_ROOT) -> str:
    """Assemble web/ into a self-contained offline HTML file with strict SHA-256 CSP.

    Preserves the reversible background pipeline animation (#bg-pipeline) in
    llmanon-local.html while keeping the desktop Python app strictly static.
    """
    web_root = repo_root / WEB_DIR
    required = ("index.html", "styles.css", "engine.js", "app.js", "assets/favicon.svg")
    missing = [name for name in required if not (web_root / name).is_file()]
    if missing:
        raise FileNotFoundError("Missing web assets for single-file build: " + ", ".join(missing))

    html = _normalize_lf((web_root / "index.html").read_text(encoding="utf-8"))
    css = _normalize_lf((web_root / "styles.css").read_text(encoding="utf-8")).strip() + "\n"
    engine_js = _normalize_lf((web_root / "engine.js").read_text(encoding="utf-8")).strip()
    app_js = _normalize_lf((web_root / "app.js").read_text(encoding="utf-8")).strip()
    favicon_svg = _normalize_lf((web_root / "assets" / "favicon.svg").read_text(encoding="utf-8")).strip()

    js_bundle = engine_js + "\n\n" + app_js + "\n"
    if "</style" in css.lower():
        raise ValueError("CSS contains closing </style tag; cannot inline safely.")
    if "</script" in js_bundle.lower():
        raise ValueError("JavaScript contains closing </script tag; cannot inline safely.")

    css_hash = _csp_sha256(css)
    js_hash = _csp_sha256(js_bundle)
    favicon_data_uri = (
        "data:image/svg+xml;base64,"
        + base64.b64encode(favicon_svg.encode("utf-8")).decode("ascii")
    )

    strict_offline_csp = (
        f"default-src 'none'; "
        f"script-src '{js_hash}'; "
        f"style-src '{css_hash}'; "
        f"img-src data:; "
        f"connect-src 'none'; "
        f"object-src 'none'; "
        f"base-uri 'none'; "
        f"form-action 'none'"
    )

    html, csp_count = re.subn(
        r'<meta\s+http-equiv="Content-Security-Policy"\s+content="[^"]*">',
        f'<meta http-equiv="Content-Security-Policy" content="{strict_offline_csp}">',
        html,
        count=1,
    )
    if csp_count != 1:
        raise RuntimeError("Failed to update Content-Security-Policy meta tag in web/index.html")

    if 'href="assets/favicon.svg"' not in html:
        raise RuntimeError("Failed to locate assets/favicon.svg link in web/index.html")
    html = html.replace('href="assets/favicon.svg"', f'href="{favicon_data_uri}"')
    html = html.replace('src="assets/favicon.svg"', f'src="{favicon_data_uri}"')

    css_link_tag = '<link rel="stylesheet" href="styles.css">'
    if css_link_tag not in html:
        raise RuntimeError("Failed to locate stylesheet link in web/index.html")
    html = html.replace(css_link_tag, f"<style>{css}</style>", 1)

    html, script_tags_removed = re.subn(
        r'[ \t]*<script\s+defer\s+src="(?:engine|app)\.js"></script>\n?',
        "",
        html,
    )
    if script_tags_removed != 2:
        raise RuntimeError("Failed to locate deferred engine.js / app.js script tags in web/index.html")

    if "</body>" not in html:
        raise RuntimeError("Missing closing </body> tag in web/index.html")
    html = html.replace("</body>", f"  <script>{js_bundle}</script>\n</body>", 1)

    # Remove the redundant "Offline bundle" download link from the standalone offline HTML footer
    html, offline_link_removed = re.subn(
        r'\n?[ \t]*<a\b[^>]*class="[^"]*\bpill-footer-yellow\b[^"]*"[^>]*>[\s\S]*?</a>\n?',
        "\n",
        html,
        count=1,
    )
    if offline_link_removed != 1:
        raise RuntimeError("Failed to remove Offline bundle link for single-file offline HTML")

    html = html.replace(
        'aria-label="Privacy, disclaimer, user guide, and offline bundle"',
        'aria-label="Privacy, disclaimer, user guide, and source code"',
        1,
    )

    privacy_offline_bullet = (
        "<li><strong>Offline mode</strong> — Download the "
        "<strong>Offline bundle</strong> (standalone <code>llmanon-local.html</code> "
        "+ desktop Python app) to run completely disconnected from the internet.</li>"
    )
    if privacy_offline_bullet not in html:
        raise RuntimeError("Failed to locate privacy offline bullet in web/index.html")
    html = html.replace(
        privacy_offline_bullet,
        "<li><strong>Offline mode</strong> — Running locally from standalone "
        "<code>llmanon-local.html</code> with zero internet connection required.</li>",
        1,
    )

    return html


def _write_deterministic_entry(
    zf: zipfile.ZipFile,
    arcname: str,
    data: bytes,
    executable: bool = False,
) -> None:
    info = zipfile.ZipInfo(filename=arcname, date_time=DETERMINISTIC_ZIP_DATE)
    info.compress_type = zipfile.ZIP_DEFLATED
    mode = 0o755 if executable else 0o644
    info.external_attr = (mode & 0xFFFF) << 16
    zf.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)


def build_offline_bundle(
    output_dir: Path,
    repo_root: Path = REPO_ROOT,
) -> tuple[Path, Path, Path, Path]:
    src_script = repo_root / SOURCE_SCRIPT
    if not src_script.is_file():
        raise FileNotFoundError(f"Source script not found: {src_script}")

    output_dir.mkdir(parents=True, exist_ok=True)

    llmanon_bytes = src_script.read_bytes()
    standalone_path = output_dir / STANDALONE_NAME
    standalone_path.write_bytes(llmanon_bytes)

    local_html_path = output_dir / LOCAL_HTML_NAME
    local_html_content = build_single_file_html(repo_root=repo_root)
    local_html_bytes = local_html_content.encode("utf-8")
    local_html_path.write_bytes(local_html_bytes)

    zip_path = output_dir / ARCHIVE_NAME
    checksums_path = output_dir / CHECKSUMS_NAME

    entries: list[tuple[str, bytes, bool]] = [
        ("README.txt", _to_lf(README_TXT), False),
        ("llmanon-lin.sh", _to_lf(UNIX_LAUNCHER_SH), True),
        ("llmanon-local.html", local_html_bytes, False),
        ("llmanon-win.bat", _to_crlf(WINDOWS_LAUNCHER_BAT), False),
        ("llmanon.py", llmanon_bytes, True),
    ]
    entries.sort(key=lambda item: item[0])

    with zipfile.ZipFile(zip_path, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel, raw, is_exec in entries:
            arcname = f"{ARCHIVE_ROOT}/{rel}"
            _write_deterministic_entry(zf, arcname, raw, executable=is_exec)

    html_digest = sha256_file(local_html_path)
    zip_digest = sha256_file(zip_path)
    py_digest = sha256_file(standalone_path)
    checksums_content = (
        f"{html_digest}  {LOCAL_HTML_NAME}\n"
        f"{zip_digest}  {ARCHIVE_NAME}\n"
        f"{py_digest}  {STANDALONE_NAME}\n"
    )
    checksums_path.write_text(checksums_content, encoding="utf-8", newline="\n")

    return zip_path, local_html_path, standalone_path, checksums_path


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build llmanon-offline.zip, llmanon-local.html, llmanon.py, and SHA256SUMS."
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=REPO_ROOT / "dist",
        help="Output directory for generated artifacts (default: dist/).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        zip_path, local_html_path, standalone_path, checksums_path = build_offline_bundle(
            output_dir=args.output_dir,
        )
    except Exception as exc:
        print(f"Offline bundle build error: {exc}", file=sys.stderr)
        return 1

    print(f"Archive built    : {zip_path}")
    print(f"Single-file HTML : {local_html_path}")
    print(f"Standalone script: {standalone_path}")
    print(f"SHA256 checksums : {checksums_path}")
    print(checksums_path.read_text(encoding="utf-8").strip())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
