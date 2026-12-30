#!/usr/bin/env python3
"""Deterministic builder for the ergonomic llmanon offline bundle.

Uses only the Python standard library.
Generates in ``dist/`` (by default):
  - ``llmanon-offline.zip`` containing only:
      llmanon/
      ├── llmanon.py
      ├── llmanon-win.bat
      ├── llmanon-lin.sh
      └── README.txt
  - ``llmanon.py`` (direct copy of ``src/llmanon.py``)
  - ``SHA256SUMS`` (SHA-256 checksums for ``llmanon-offline.zip`` and ``llmanon.py``)
"""

from __future__ import annotations

import argparse
import hashlib
import sys
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SOURCE_SCRIPT = Path("src") / "llmanon.py"

# Fixed timestamp to ensure deterministic ZIP builds across runs.
DETERMINISTIC_ZIP_DATE = (2026, 1, 1, 0, 0, 0)

ARCHIVE_ROOT = "llmanon"
ARCHIVE_NAME = "llmanon-offline.zip"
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

WINDOWS LAUNCH
1. Extract llmanon-offline.zip.
2. Double-click llmanon-win.bat.
   (If Python 3.12+ / Tkinter is missing, the launcher offers installation via winget.)

LINUX / MACOS LAUNCH
1. Extract llmanon-offline.zip.
2. Open a terminal inside the llmanon/ directory and run:
     chmod +x llmanon-lin.sh
     ./llmanon-lin.sh
   (Or run directly: python3 llmanon.py)

SHA-256 VERIFICATION (from the folder containing SHA256SUMS)
- Linux / macOS:
    sha256sum -c SHA256SUMS
- Windows (PowerShell):
    Get-FileHash llmanon-offline.zip, llmanon.py -Algorithm SHA256
    Get-Content SHA256SUMS
"""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _to_crlf(text: str) -> bytes:
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    return normalized.replace("\n", "\r\n").encode("utf-8")


def _to_lf(text: str) -> bytes:
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    return normalized.encode("utf-8")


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
) -> tuple[Path, Path, Path]:
    src_script = repo_root / SOURCE_SCRIPT
    if not src_script.is_file():
        raise FileNotFoundError(f"Source script not found: {src_script}")

    output_dir.mkdir(parents=True, exist_ok=True)

    llmanon_bytes = src_script.read_bytes()
    standalone_path = output_dir / STANDALONE_NAME
    standalone_path.write_bytes(llmanon_bytes)

    zip_path = output_dir / ARCHIVE_NAME
    checksums_path = output_dir / CHECKSUMS_NAME

    entries: list[tuple[str, bytes, bool]] = [
        ("README.txt", _to_lf(README_TXT), False),
        ("llmanon-lin.sh", _to_lf(UNIX_LAUNCHER_SH), True),
        ("llmanon-win.bat", _to_crlf(WINDOWS_LAUNCHER_BAT), False),
        ("llmanon.py", llmanon_bytes, True),
    ]
    entries.sort(key=lambda item: item[0])

    with zipfile.ZipFile(zip_path, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel, raw, is_exec in entries:
            arcname = f"{ARCHIVE_ROOT}/{rel}"
            _write_deterministic_entry(zf, arcname, raw, executable=is_exec)

    zip_digest = sha256_file(zip_path)
    py_digest = sha256_file(standalone_path)
    checksums_content = (
        f"{zip_digest}  {ARCHIVE_NAME}\n"
        f"{py_digest}  {STANDALONE_NAME}\n"
    )
    checksums_path.write_text(checksums_content, encoding="utf-8", newline="\n")

    return zip_path, standalone_path, checksums_path


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build llmanon-offline.zip, llmanon.py, and SHA256SUMS."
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
        zip_path, standalone_path, checksums_path = build_offline_bundle(
            output_dir=args.output_dir,
        )
    except Exception as exc:
        print(f"Offline bundle build error: {exc}", file=sys.stderr)
        return 1

    print(f"Archive built    : {zip_path}")
    print(f"Standalone script: {standalone_path}")
    print(f"SHA256 checksums : {checksums_path}")
    print(checksums_path.read_text(encoding="utf-8").strip())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
