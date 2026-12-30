#!/usr/bin/env python3
"""Générateur déterministe du pack hors-ligne llmanon (console web + app desktop).

Utilise uniquement la bibliothèque standard Python.
Produit dans ``dist/`` (par défaut) :
  - ``llmanon-offline-<version>.zip``
  - ``llmanon-offline-<version>.zip.sha256``
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

# Horodatage fixe pour garantir un zip déterministe d'un build à l'autre.
DETERMINISTIC_ZIP_DATE = (2026, 1, 1, 0, 0, 0)

REQUIRED_FILES = (
    "README.md",
    "src/llmanon.py",
    "src/README.md",
    "src/preview.jpg",
    "web/index.html",
    "web/styles.css",
    "web/engine.js",
    "web/app.js",
    "web/favicon.svg",
)

OFFLINE_README_TEMPLATE = """# llmanon — Pack hors-ligne ({version})

Ce pack contient deux interfaces **100 % RAM-only** fonctionnant sans accès réseau :

## 1. Console web hors-ligne (sans installation)

1. Décompressez cette archive dans un dossier local.
2. Ouvrez `web/index.html` directement dans votre navigateur (Chrome, Edge, Firefox).
3. Aucune connexion réseau ni serveur local requis (`default-src 'none'`, `script-src 'self'`, `style-src 'self'`).
4. Appuyez sur `F5` ou cliquez sur **Reset RAM** pour purger immédiatement la mémoire.

## 2. Application desktop Python / Tkinter

Prérequis : Python 3.10+ avec Tkinter (aucune dépendance externe).

```powershell
python src/llmanon.py
```

Consultez `src/README.md` pour l'installation complète et le raccourci Windows `pythonw.exe`.

## 3. Intégrité

Les empreintes SHA-256 de chaque fichier du pack figurent dans `MANIFEST.json`.
L'empreinte de l'archive complète est fournie dans `llmanon-offline-{version}.zip.sha256`.
"""


def sanitize_version(raw_version: str) -> str:
    cleaned = raw_version.strip()
    if cleaned.startswith("v") and len(cleaned) > 1:
        cleaned = cleaned[1:]
    if not cleaned or not re.fullmatch(r"[A-Za-z0-9._-]+", cleaned):
        raise ValueError(
            f"Version invalide '{raw_version}' (caractères autorisés : A-Z, a-z, 0-9, ., _, -)."
        )
    return cleaned


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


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
    version: str,
    output_dir: Path,
    repo_root: Path = REPO_ROOT,
) -> tuple[Path, Path]:
    safe_version = sanitize_version(version)

    missing = [rel for rel in REQUIRED_FILES if not (repo_root / rel).is_file()]
    if missing:
        raise FileNotFoundError(
            "Fichiers requis introuvables : " + ", ".join(missing)
        )

    output_dir.mkdir(parents=True, exist_ok=True)

    bundle_root = f"llmanon-offline-{safe_version}"
    zip_name = f"{bundle_root}.zip"
    zip_path = output_dir / zip_name
    sha_path = output_dir / f"{zip_name}.sha256"

    entries: list[tuple[str, bytes, bool]] = []
    manifest_files: list[dict[str, object]] = []

    offline_readme = OFFLINE_README_TEMPLATE.format(version=safe_version).encode("utf-8")
    entries.append(("README_OFFLINE.md", offline_readme, False))

    for rel in sorted(REQUIRED_FILES):
        src_path = repo_root / rel
        raw = src_path.read_bytes()
        is_exec = rel.endswith(".py")
        entries.append((rel, raw, is_exec))

    entries.sort(key=lambda item: item[0])

    for rel, raw, _is_exec in entries:
        manifest_files.append(
            {
                "path": rel,
                "size": len(raw),
                "sha256": sha256_bytes(raw),
            }
        )

    manifest_payload = {
        "schema_version": "1.0.0",
        "project": "llmanon",
        "version": safe_version,
        "ram_only": True,
        "files": manifest_files,
    }
    manifest_bytes = (
        json.dumps(manifest_payload, indent=2, ensure_ascii=False) + "\n"
    ).encode("utf-8")
    entries.append(("MANIFEST.json", manifest_bytes, False))
    entries.sort(key=lambda item: item[0])

    with zipfile.ZipFile(zip_path, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel, raw, is_exec in entries:
            arcname = f"{bundle_root}/{rel}"
            _write_deterministic_entry(zf, arcname, raw, executable=is_exec)

    archive_digest = sha256_file(zip_path)
    sha_path.write_text(f"{archive_digest}  {zip_name}\n", encoding="utf-8")
    return zip_path, sha_path


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Construit le pack hors-ligne déterministe llmanon (.zip + .sha256)."
    )
    parser.add_argument(
        "--version",
        default="dev",
        help="Version du pack (ex. v1.0.0 ou 1.0.0 ; défaut : dev).",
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
        zip_path, sha_path = build_offline_bundle(
            version=args.version,
            output_dir=args.output_dir,
        )
    except Exception as exc:
        print(f"Erreur build pack hors-ligne : {exc}", file=sys.stderr)
        return 1

    print(f"Archive générée : {zip_path}")
    print(f"Empreinte SHA-256 : {sha_path}")
    print(sha_path.read_text(encoding="utf-8").strip())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
