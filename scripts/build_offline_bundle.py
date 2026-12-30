#!/usr/bin/env python3
"""Générateur déterministe du pack hors-ligne ergonomique llmanon.

Utilise uniquement la bibliothèque standard Python.
Produit dans ``dist/`` (par défaut) :
  - ``llmanon-offline.zip`` contenant uniquement :
      llmanon/
      ├── llmanon.py
      ├── Lancer_llmanon.bat
      ├── lancer_llmanon.sh
      └── README.txt
  - ``llmanon.py`` (copie directe de ``src/llmanon.py``)
  - ``SHA256SUMS`` (empreintes SHA-256 de ``llmanon-offline.zip`` et ``llmanon.py``)
"""

from __future__ import annotations

import argparse
import hashlib
import sys
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SOURCE_SCRIPT = Path("src") / "llmanon.py"

# Horodatage fixe pour garantir un zip déterministe d'un build à l'autre.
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
    echo [ERREUR] Fichier introuvable : "%APP%"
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
echo Python 3 (avec Tkinter) n'a pas ete detecte sur ce poste.
echo.

where winget >nul 2>&1
if errorlevel 1 goto :manual_install

choice /C ON /M "Installer Python 3.12 via winget ?"
if errorlevel 2 goto :manual_install

echo.
echo Installation de Python 3.12 via winget...
winget install -e --id Python.Python.3.12
if errorlevel 1 goto :manual_install

echo.
echo Python 3.12 a ete installe.
echo Fermez cette fenetre puis relancez Lancer_llmanon.bat.
echo.
pause
exit /b 0

:manual_install
echo.
echo Installation manuelle requise :
echo   1. Telechargez Python 3.12+ sur https://www.python.org/downloads/
echo   2. Cochez "Add python.exe to PATH" et "tcl/tk and IDLE" lors de l'installation.
echo   3. Relancez ensuite Lancer_llmanon.bat.
echo.
pause
exit /b 1
"""

UNIX_LAUNCHER_SH = """#!/usr/bin/env sh
set -u

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
APP="$SCRIPT_DIR/llmanon.py"

if [ ! -f "$APP" ]; then
    echo "[ERREUR] Fichier introuvable : $APP" >&2
    exit 1
fi

has_python_tk() {
    command -v python3 >/dev/null 2>&1 && python3 -c "import tkinter" >/dev/null 2>&1
}

if has_python_tk; then
    exec python3 "$APP"
fi

echo "Python 3 avec Tkinter n'est pas disponible sur ce poste."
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
    echo "Commande proposee ($PKG_MGR) : $INSTALL_DESC"
    printf "Installer Python 3 + Tkinter maintenant ? [o/N] "
    read -r REPLY
    case "$REPLY" in
        o|O|oui|OUI|y|Y)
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
            echo "Installation terminee. Si besoin, ouvrez un nouveau terminal puis relancez ./lancer_llmanon.sh."
            exit 0
            ;;
    esac
fi

echo ""
echo "Installation manuelle requise :"
echo "  - Debian / Ubuntu : sudo apt-get install python3 python3-tk"
echo "  - Fedora / RHEL   : sudo dnf install python3 python3-tkinter"
echo "  - Arch Linux      : sudo pacman -S python tk"
echo "  - macOS           : brew install python@3.12 python-tk@3.12"
echo "  - Sinon           : https://www.python.org/downloads/"
exit 1
"""

README_TXT = """llmanon — Pack hors-ligne (RAM-only)
====================================

GARANTIE RAM-ONLY
- 100 % local, zero appel reseau, aucun fichier ecrit sur disque.
- Le bouton "Reset RAM" ou la fermeture de la fenetre purge toute la memoire.

LANCEMENT WINDOWS
1. Decompressez l'archive llmanon-offline.zip.
2. Double-cliquez sur Lancer_llmanon.bat.
   (Si Python 3.12+ / Tkinter manque, le lanceur propose l'installation via winget.)

LANCEMENT LINUX / MACOS
1. Decompressez l'archive llmanon-offline.zip.
2. Ouvrez un terminal dans le dossier llmanon/ et executez :
     chmod +x lancer_llmanon.sh
     ./lancer_llmanon.sh
   (Ou directement : python3 llmanon.py)

VERIFICATION SHA-256 (depuis le dossier contenant SHA256SUMS)
- Linux / macOS :
    sha256sum -c SHA256SUMS
- Windows (PowerShell) :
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
        raise FileNotFoundError(f"Script source introuvable : {src_script}")

    output_dir.mkdir(parents=True, exist_ok=True)

    llmanon_bytes = src_script.read_bytes()
    standalone_path = output_dir / STANDALONE_NAME
    standalone_path.write_bytes(llmanon_bytes)

    zip_path = output_dir / ARCHIVE_NAME
    checksums_path = output_dir / CHECKSUMS_NAME

    entries: list[tuple[str, bytes, bool]] = [
        ("Lancer_llmanon.bat", _to_crlf(WINDOWS_LAUNCHER_BAT), False),
        ("README.txt", _to_lf(README_TXT), False),
        ("lancer_llmanon.sh", _to_lf(UNIX_LAUNCHER_SH), True),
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
        description="Construit llmanon-offline.zip, llmanon.py et SHA256SUMS."
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=REPO_ROOT / "dist",
        help="Dossier de sortie des artefacts (défaut : dist/).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        zip_path, standalone_path, checksums_path = build_offline_bundle(
            output_dir=args.output_dir,
        )
    except Exception as exc:
        print(f"Erreur build pack hors-ligne : {exc}", file=sys.stderr)
        return 1

    print(f"Archive générée   : {zip_path}")
    print(f"Script autonome   : {standalone_path}")
    print(f"Empreintes SHA256 : {checksums_path}")
    print(checksums_path.read_text(encoding="utf-8").strip())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
