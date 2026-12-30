"""Tests unitaires des règles llmanon, de la parité web JS, de la sécurité
RAM-only/CSP et du générateur de pack hors-ligne.

Toutes les données de test sont 100 % synthétiques ou réservées RFC
(RFC 2606 / RFC 5737 / RFC 3849).
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_LLMANON = REPO_ROOT / "src" / "llmanon.py"
WEB_DIR = REPO_ROOT / "web"
SCRIPTS_DIR = REPO_ROOT / "scripts"


def _load_llmanon_module():
    """Charge src/llmanon.py en mode headless (sans créer de fenêtre Tk)."""
    try:
        import tkinter  # noqa: F401
        import tkinter.font  # noqa: F401
    except Exception:
        fake_tk = types.ModuleType("tkinter")
        fake_tk.Tk = object
        fake_tk.Canvas = object
        fake_tk.Frame = object
        fake_tk.Toplevel = object
        fake_tk.Text = object
        fake_tk.Label = object
        fake_tk.Listbox = object
        fake_tk.StringVar = object
        fake_tk.TclError = Exception
        fake_tk.WORD = "word"
        fake_tk.END = "end"
        fake_tk.SEL_FIRST = "sel.first"
        fake_tk.SEL_LAST = "sel.last"
        fake_font = types.ModuleType("tkinter.font")
        fake_tk.font = fake_font
        sys.modules.setdefault("tkinter", fake_tk)
        sys.modules.setdefault("tkinter.font", fake_font)

    spec = importlib.util.spec_from_file_location("llmanon_src", SRC_LLMANON)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Impossible de charger {SRC_LLMANON}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _load_bundle_module():
    bundle_script = SCRIPTS_DIR / "build_offline_bundle.py"
    spec = importlib.util.spec_from_file_location("build_offline_bundle", bundle_script)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Impossible de charger {bundle_script}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


LLMANON = _load_llmanon_module()
BUNDLE_MOD = _load_bundle_module()


class _FakePanel:
    def __init__(self) -> None:
        self._text = ""
        self._first = 0.0

    def get_text(self) -> str:
        return self._text

    def set_text(self, content: str) -> None:
        self._text = content

    def set_view_fraction(self, _first: float) -> None:
        pass

    def clear_highlights(self) -> None:
        pass

    def highlight_items(self, *_args, **_kwargs) -> None:
        pass

    def highlight_manual_spans(self, *_args, **_kwargs) -> None:
        pass


class _FakeVar:
    def __init__(self) -> None:
        self.value = ""

    def set(self, val: str) -> None:
        self.value = val


class _FakeWidget:
    def configure(self, **_kwargs) -> None:
        pass


class _FakeRoot:
    def after_idle(self, fn) -> None:
        fn()


def _make_headless_app():
    """Instancie AnonymizerApp sans GUI pour tester do_anon / do_deanon / reset_map."""
    app = LLMANON.AnonymizerApp.__new__(LLMANON.AnonymizerApp)
    app.root = _FakeRoot()
    app.to_token = {}
    app.to_orig = {}
    app.manual_items = {}
    app.manual_tokens = set()
    app.counters = {}
    app.session_allowlist = set()
    app.sync_scroll = True
    app.show_diff = True
    app._last_input_hl = []
    app._last_output_hl = []
    app._last_input_tag = "diff_red"
    app._last_output_tag = "diff_green"
    app._syncing = False
    app._excl_win = None
    app._press_idx = None
    app.input_panel = _FakePanel()
    app.output_panel = _FakePanel()
    app.status_var = _FakeVar()
    app.excl_badge_var = _FakeVar()
    app.excl_badge = _FakeWidget()
    return app


def _run_anon(app, text: str) -> str:
    app.input_panel.set_text(text)
    app.do_anon()
    return app.output_panel.get_text()


def _run_deanon(app, text: str) -> str:
    app.input_panel.set_text(text)
    app.do_deanon()
    return app.output_panel.get_text()


class TestPythonRules(unittest.TestCase):
    def setUp(self) -> None:
        self.app = _make_headless_app()

    def test_private_key_multiline(self) -> None:
        src = (
            "-----BEGIN RSA PRIVATE KEY-----\n"
            "MIIFAKEKEYDATA0001\n"
            "MIIFAKEKEYDATA0002\n"
            "-----END RSA PRIVATE KEY-----"
        )
        out = _run_anon(self.app, src)
        self.assertEqual(out, "@@PRIVATE_KEY_1@@")
        self.assertEqual(_run_deanon(self.app, out), src)

    def test_credential_uri(self) -> None:
        src = "dsn=postgresql://svcuser:synthPass99@db.internal.example:5432/app"
        out = _run_anon(self.app, src)
        self.assertEqual(
            out,
            "dsn=postgresql://@@CRED_USER_1@@:@@PASSWORD_1@@@@@HOST_1@@:5432/app",
        )
        self.assertEqual(_run_deanon(self.app, out), src)

    def test_url_private_vs_public_allowlist(self) -> None:
        src = (
            "private=https://portal.internal.example/login "
            "pub1=https://github.com/llmanon/llmanon.github.io "
            "pub2=https://harbor.exemple.fr/projects"
        )
        out = _run_anon(self.app, src)
        self.assertIn("private=https://@@HOST_1@@/login", out)
        self.assertIn("pub1=https://github.com/llmanon/llmanon.github.io", out)
        self.assertIn("pub2=https://harbor.exemple.fr/projects", out)

    def test_access_keys(self) -> None:
        aws_key = "AKIAIOSFODNN7EXAMPLE"
        gh_key = "ghp_" + "A" * 36
        gl_key = "glpat-" + "B" * 20
        src = f"aws={aws_key} gh={gh_key} gl={gl_key}"
        out = _run_anon(self.app, src)
        self.assertEqual(out, "aws=@@ACCESS_KEY_1@@ gh=@@ACCESS_KEY_2@@ gl=@@ACCESS_KEY_3@@")

    def test_bearer_and_jwt_tokens(self) -> None:
        jwt = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3OCJ9.syntheticSig123456"
        src = f"Authorization: Bearer synth_bearer_001\njwt={jwt}"
        out = _run_anon(self.app, src)
        self.assertIn("Authorization: Bearer @@TOKEN_1@@", out)
        self.assertIn("jwt=@@TOKEN_2@@", out)

    def test_secret_kv_and_python_type_annotation_exclusion(self) -> None:
        src = (
            'api_key="synth-val-1" '
            "client_secret='synth-val-2' "
            "password=synth-val-3 "
            "def login(password: str, token: Optional) -> bool: pass"
        )
        out = _run_anon(self.app, src)
        self.assertIn('api_key="@@SECRET_1@@"', out)
        self.assertIn("client_secret='@@SECRET_2@@'", out)
        self.assertIn("password=@@SECRET_3@@", out)
        self.assertIn("def login(password: str, token: Optional) -> bool: pass", out)

    def test_robot_user_ipv6_ipv4_email(self) -> None:
        src = (
            "bot=robot$ci-runner "
            "v6=2001:db8::42 "
            "v4=198.51.100.42 "
            "mail=alice@corp.example"
        )
        out = _run_anon(self.app, src)
        self.assertEqual(
            out,
            "bot=@@ROBOT_USER_1@@ v6=@@IPV6_1@@ v4=@@IPV4_1@@ mail=@@EMAIL_1@@",
        )

    def test_domain_partial_masking_and_noise_filtering(self) -> None:
        src = (
            "full: corp.example "
            "sub: trivy.apps.platform.corp.example "
            "cfg: config.json "
            "py: os.path.join "
            "imp: from mypkg.submod import helper"
        )
        out = _run_anon(self.app, src)
        self.assertIn("full: @@DOMAIN_1@@", out)
        self.assertIn("sub: trivy.apps.@@DOMAIN_SUFFIX_1@@", out)
        self.assertIn("cfg: config.json", out)
        self.assertIn("py: os.path.join", out)
        self.assertIn("imp: from mypkg.submod import helper", out)

    def test_double_anonymization_idempotence(self) -> None:
        src = "host=198.51.100.10 mail=bob@corp.example"
        first = _run_anon(self.app, src)
        second = _run_anon(self.app, first)
        self.assertEqual(first, second)

    def test_manual_masking_and_exclusions_and_reset(self) -> None:
        tok = self.app._get_token(LLMANON.MANUAL_TOKEN_LABEL, "Project-Synth-42")
        self.app.manual_items["Project-Synth-42"] = tok
        self.app.manual_tokens.add(tok)
        self.assertEqual(tok, "@@MASKED_1@@")

        out = _run_anon(self.app, "tag=Project-Synth-42 ip=203.0.113.5")
        self.assertEqual(out, "tag=@@MASKED_1@@ ip=@@IPV4_1@@")

        # Désanonymisation tolérante Markdown + __BARE__ + bare
        llm_reply = "Inspect `@@IPV4_1@@`, **@@MASKED_1@@** and __MASKED_1__"
        restored = _run_deanon(self.app, llm_reply)
        self.assertEqual(
            restored,
            "Inspect 203.0.113.5, Project-Synth-42 and Project-Synth-42",
        )

        # Exclusion de session
        self.app.session_allowlist.add("203.0.113.5")
        out_excl = _run_anon(self.app, "ip=203.0.113.5")
        self.assertEqual(out_excl, "ip=203.0.113.5")

        # Purge RAM
        self.app.reset_map()
        self.assertEqual(len(self.app.to_orig), 0)
        self.assertEqual(len(self.app.to_token), 0)
        self.assertEqual(len(self.app.manual_items), 0)
        self.assertEqual(len(self.app.session_allowlist), 0)


class TestWebSecurityAndGovernance(unittest.TestCase):
    def test_strict_csp_and_no_inline_code_in_web_html(self) -> None:
        html = (WEB_DIR / "index.html").read_text(encoding="utf-8")
        required_directives = (
            "default-src 'none'",
            "script-src 'self'",
            "style-src 'self'",
            "img-src 'self'",
            "connect-src 'none'",
            "object-src 'none'",
            "base-uri 'none'",
            "form-action 'none'",
        )
        for directive in required_directives:
            self.assertIn(directive, html, f"Directive CSP manquante : {directive}")

        self.assertNotRegex(html, re.compile(r"\son[a-z]+\s*=", re.IGNORECASE))
        self.assertNotRegex(html, re.compile(r"\sstyle\s*=", re.IGNORECASE))
        self.assertNotRegex(html, re.compile(r"<style\b", re.IGNORECASE))
        # Tout tag <script> doit avoir un attribut src et aucun corps inline
        for match in re.finditer(r"<script([^>]*)>([\s\S]*?)</script>", html, re.IGNORECASE):
            attrs, body = match.group(1), match.group(2).strip()
            self.assertIn("src=", attrs, "Balise <script> sans src= détectée")
            self.assertEqual(body, "", "Script inline interdit détecté")

        # Lien release hors-ligne présent
        self.assertIn("github.com/llmanon/llmanon.github.io/releases", html)

    def test_ram_only_zero_leak_static_audit_web(self) -> None:
        forbidden_tokens = (
            "localStorage",
            "sessionStorage",
            "indexedDB",
            "document.cookie",
            "caches",
            "fetch(",
            "XMLHttpRequest",
            "sendBeacon",
            "WebSocket",
            "EventSource",
            "innerHTML",
            "unsafe-inline",
            "eval(",
            "new Function",
        )
        web_files = [p for p in WEB_DIR.iterdir() if p.is_file()]
        self.assertGreater(len(web_files), 0)
        for file_path in web_files:
            content = file_path.read_text(encoding="utf-8")
            for token in forbidden_tokens:
                self.assertNotIn(
                    token,
                    content,
                    f"API/motif interdit '{token}' détecté dans {file_path.name}",
                )

    def test_governance_and_preserved_files(self) -> None:
        for rel in (
            "AGENTS.md",
            ".antigravity/config.json",
            ".antigravity/DECISIONS.md",
            "README.md",
            "src/llmanon.py",
            "src/preview.jpg",
            "src/README.md",
        ):
            self.assertTrue((REPO_ROOT / rel).is_file(), f"Fichier manquant : {rel}")

        cfg = json.loads(
            (REPO_ROOT / ".antigravity" / "config.json").read_text(encoding="utf-8")
        )
        self.assertTrue(cfg["invariants"]["ram_only"]["enabled"])
        self.assertTrue(cfg["invariants"]["csp"]["strict"])
        self.assertEqual(cfg["invariants"]["token_format"]["manual_label"], "MASKED")


class TestWebJsEngineParity(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "Node.js requis pour le test de parité JS")
    def test_js_engine_parity_with_python(self) -> None:
        js_script = r"""
const assert = require("assert");
const { AnonymizerEngine } = require("./web/engine.js");
const eng = new AnonymizerEngine();

const input = [
  "-----BEGIN RSA PRIVATE KEY-----\nMIIFAKE001\n-----END RSA PRIVATE KEY-----",
  "dsn=postgresql://svcuser:synthPass99@db.internal.example:5432/app",
  "url=https://portal.internal.example/v1 pub=https://github.com/llmanon/llmanon.github.io",
  "aws=AKIAIOSFODNN7EXAMPLE",
  "Authorization: Bearer synth_bearer_001",
  "jwt=eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3OCJ9.syntheticSig123456",
  'api_key="synth-val-1" def login(password: str): pass',
  "bot=robot$ci-runner v6=2001:db8::42 v4=198.51.100.42 mail=alice@corp.example",
  "sub=trivy.apps.platform.corp.example cfg=config.json py=os.path.join",
].join("\n");

const res = eng.anonymize(input);
assert(res.output.includes("@@PRIVATE_KEY_1@@"));
assert(res.output.includes("postgresql://@@CRED_USER_1@@:@@PASSWORD_1@@@@@HOST_1@@:5432/app"));
assert(res.output.includes("https://@@HOST_2@@/v1"));
assert(res.output.includes("https://github.com/llmanon/llmanon.github.io"));
assert(res.output.includes("@@ACCESS_KEY_1@@"));
assert(res.output.includes("Authorization: Bearer @@TOKEN_1@@"));
assert(res.output.includes("jwt=@@TOKEN_2@@"));
assert(res.output.includes('api_key="@@SECRET_1@@"'));
assert(res.output.includes("def login(password: str): pass"));
assert(res.output.includes("@@ROBOT_USER_1@@"));
assert(res.output.includes("@@IPV6_1@@"));
assert(res.output.includes("@@IPV4_1@@"));
assert(res.output.includes("@@EMAIL_1@@"));
assert(res.output.includes("trivy.apps.@@DOMAIN_SUFFIX_1@@"));
assert(res.output.includes("cfg=config.json"));
assert(res.output.includes("py=os.path.join"));

assert.strictEqual(eng.anonymize(res.output).output, res.output);
assert.strictEqual(eng.addManual("Project-Synth-42"), "@@MASKED_1@@");
assert.strictEqual(
  eng.deanonymize("Check `@@IPV4_1@@` and **@@MASKED_1@@**").output,
  "Check 198.51.100.42 and Project-Synth-42"
);
eng.reset();
assert.strictEqual(eng.getStats().variableCount, 0);
"""
        proc = subprocess.run(
            ["node", "-e", js_script],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(
            proc.returncode,
            0,
            f"Échec parité JS:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}",
        )


class TestOfflineBundleBuilder(unittest.TestCase):
    def test_deterministic_offline_bundle_and_checksums(self) -> None:
        expected_entries = {
            "llmanon/llmanon.py",
            "llmanon/Lancer_llmanon.bat",
            "llmanon/lancer_llmanon.sh",
            "llmanon/README.txt",
        }
        with tempfile.TemporaryDirectory() as tmp1, tempfile.TemporaryDirectory() as tmp2:
            zip1, py1, sums1 = BUNDLE_MOD.build_offline_bundle(Path(tmp1), REPO_ROOT)
            zip2, py2, sums2 = BUNDLE_MOD.build_offline_bundle(Path(tmp2), REPO_ROOT)

            self.assertEqual(zip1.name, "llmanon-offline.zip")
            self.assertEqual(py1.name, "llmanon.py")
            self.assertEqual(sums1.name, "SHA256SUMS")

            # Reproductibilité octet-pour-octet
            self.assertEqual(sums1.read_text(encoding="utf-8"), sums2.read_text(encoding="utf-8"))
            self.assertEqual(zip1.read_bytes(), zip2.read_bytes())

            # Vérification de SHA256SUMS (llmanon-offline.zip + llmanon.py)
            zip_digest = hashlib.sha256(zip1.read_bytes()).hexdigest()
            py_digest = hashlib.sha256(py1.read_bytes()).hexdigest()
            self.assertEqual(
                sums1.read_text(encoding="utf-8"),
                f"{zip_digest}  llmanon-offline.zip\n{py_digest}  llmanon.py\n",
            )

            # llmanon.py autonome identique à src/llmanon.py
            src_bytes = SRC_LLMANON.read_bytes()
            self.assertEqual(py1.read_bytes(), src_bytes)

            with zipfile.ZipFile(zip1, "r") as zf:
                self.assertEqual(set(zf.namelist()), expected_entries)
                self.assertEqual(zf.read("llmanon/llmanon.py"), src_bytes)

                # Lanceur Windows (CRLF + détection Python + proposition winget + fallback manuel)
                bat_raw = zf.read("llmanon/Lancer_llmanon.bat")
                self.assertIn(b"\r\n", bat_raw)
                bat_text = bat_raw.decode("utf-8")
                for needle in (
                    "where pythonw",
                    "where pyw",
                    "where python",
                    "where winget",
                    'choice /C ON /M "Installer Python 3.12 via winget ?"',
                    "winget install -e --id Python.Python.3.12",
                    "https://www.python.org/downloads/",
                    "Add python.exe to PATH",
                    "tcl/tk and IDLE",
                ):
                    self.assertIn(needle, bat_text)

                # Lanceur Linux/macOS (exécutable + LF + python3/tkinter + gestionnaires de paquets)
                sh_info = zf.getinfo("llmanon/lancer_llmanon.sh")
                sh_mode = (sh_info.external_attr >> 16) & 0o777
                self.assertEqual(sh_mode, 0o755)
                sh_raw = zf.read("llmanon/lancer_llmanon.sh")
                self.assertNotIn(b"\r\n", sh_raw)
                sh_text = sh_raw.decode("utf-8")
                for needle in (
                    'python3 -c "import tkinter"',
                    "apt-get",
                    "dnf",
                    "pacman",
                    "brew",
                    "python3-tk",
                ):
                    self.assertIn(needle, sh_text)

                # README.txt court en français
                readme_text = zf.read("llmanon/README.txt").decode("utf-8")
                for needle in ("RAM-only", "Lancer_llmanon.bat", "lancer_llmanon.sh", "SHA256SUMS"):
                    self.assertIn(needle, readme_text)


if __name__ == "__main__":
    unittest.main()
