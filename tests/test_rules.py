"""Unit tests for llmanon rules, web JS engine parity, RAM-only/CSP security
invariants, and the deterministic offline bundle builder.

All test fixtures use 100% synthetic or RFC-reserved values
(RFC 2606 / RFC 5737 / RFC 3849).
"""

from __future__ import annotations

import hashlib
import importlib.util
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
    """Load src/llmanon.py headlessly without opening a Tk window."""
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
        raise RuntimeError(f"Unable to load {SRC_LLMANON}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _load_bundle_module():
    bundle_script = SCRIPTS_DIR / "build_offline_bundle.py"
    spec = importlib.util.spec_from_file_location("build_offline_bundle", bundle_script)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load {bundle_script}")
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
    """Instantiate AnonymizerApp without GUI to test do_anon / do_deanon / reset_map."""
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

        # Tolerant deanonymization for Markdown wrappers, __BARE__, and bare forms
        llm_reply = "Inspect `@@IPV4_1@@`, **@@MASKED_1@@** and __MASKED_1__"
        restored = _run_deanon(self.app, llm_reply)
        self.assertEqual(
            restored,
            "Inspect 203.0.113.5, Project-Synth-42 and Project-Synth-42",
        )

        # Session exclusion
        self.app.session_allowlist.add("203.0.113.5")
        out_excl = _run_anon(self.app, "ip=203.0.113.5")
        self.assertEqual(out_excl, "ip=203.0.113.5")

        # RAM wipe
        self.app.reset_map()
        self.assertEqual(len(self.app.to_orig), 0)
        self.assertEqual(len(self.app.to_token), 0)
        self.assertEqual(len(self.app.manual_items), 0)
        self.assertEqual(len(self.app.session_allowlist), 0)

    def test_desktop_theme_and_token_breakdown_parity(self) -> None:
        self.assertEqual(LLMANON.THEME["bg"], "#111317")
        self.assertEqual(LLMANON.THEME["panel"], "#07080a")
        self.assertEqual(LLMANON.THEME["border"], "#22262e")
        self.assertEqual(LLMANON.REPO_URL, "https://github.com/llmanon/llmanon.github.io")
        self.assertFalse(hasattr(LLMANON.AnonymizerApp, "download_offline_zip"))
        py_source = SRC_LLMANON.read_text(encoding="utf-8")
        self.assertNotIn("Offline bundle", py_source)
        self.assertNotIn("bg-pipeline", py_source)
        self.assertNotIn("initBackgroundPipeline", py_source)
        for desktop_token in (
            "Local Only  i",
            "Disclaimer  !",
            "User Guide  ?",
            "Source Code  </>",
            "_tab_seam",
        ):
            self.assertIn(desktop_token, py_source)
        _run_anon(self.app, "ip=198.51.100.42 mail=alice@corp.example")
        breakdown = dict(self.app.get_token_breakdown())
        self.assertEqual(breakdown.get("IPV4"), 1)
        self.assertEqual(breakdown.get("EMAIL"), 1)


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
            self.assertIn(directive, html, f"Missing CSP directive: {directive}")

        self.assertNotRegex(html, re.compile(r"\son[a-z]+\s*=", re.IGNORECASE))
        self.assertNotRegex(html, re.compile(r"\sstyle\s*=", re.IGNORECASE))
        self.assertNotRegex(html, re.compile(r"<style\b", re.IGNORECASE))
        # Every <script> tag must load via src= with an empty inline body
        for match in re.finditer(r"<script([^>]*)>([\s\S]*?)</script>", html, re.IGNORECASE):
            attrs, body = match.group(1), match.group(2).strip()
            self.assertIn("src=", attrs, "<script> tag without src= detected")
            self.assertEqual(body, "", "Forbidden inline script body detected")

        # Offline direct ZIP link, discreet Source Code link, title, favicon & key UI labels present
        self.assertIn("<title>llmanon > Code Sanitizer</title>", html)
        self.assertIn("github.com/llmanon/llmanon.github.io/releases/latest/download/llmanon-offline.zip", html)
        self.assertIn('href="https://github.com/llmanon/llmanon.github.io"', html)
        self.assertNotIn("source-popover", html)
        self.assertNotIn("Code Source", html)
        self.assertIn('href="assets/favicon.svg"', html)
        self.assertTrue((WEB_DIR / "assets" / "favicon.svg").is_file())
        self.assertIn("Local Only", html)
        self.assertIn("Disclaimer", html)
        self.assertIn("User Guide", html)
        self.assertIn("Offline bundle", html)
        self.assertIn("info-circle-yellow", html)
        self.assertIn("Source Code", html)
        self.assertIn("info-circle-source", html)
        self.assertIn("Import file", html)
        self.assertIn("Download output", html)
        # Structured airy popovers parity (titles, leads, Scroll & Diff guidance)
        for key in ("local", "disclaimer", "guide"):
            popup = LLMANON.INFO_POPUPS[key]
            self.assertIn(popup["title"], html)
            self.assertIn(popup["lead"], html)
        self.assertIn("info-popover-lead", html)
        self.assertIn("info-popover-body", html)
        self.assertIn("Scroll (sync / unsync)", html)
        self.assertIn("Diff (highlights)", html)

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
        web_files = [p for p in WEB_DIR.rglob("*") if p.is_file()]
        self.assertGreater(len(web_files), 0)
        for file_path in web_files:
            content = file_path.read_text(encoding="utf-8")
            for token in forbidden_tokens:
                self.assertNotIn(
                    token,
                    content,
                    f"Forbidden API/pattern '{token}' found in {file_path.relative_to(WEB_DIR)}",
                )

    def test_security_policy_and_preserved_files(self) -> None:
        for rel in (
            "README.md",
            "SECURITY.md",
            ".gitignore",
            "src/llmanon.py",
            "src/README.md",
            "web/index.html",
        ):
            self.assertTrue((REPO_ROOT / rel).is_file(), f"Missing file: {rel}")

        security_doc = (REPO_ROOT / "SECURITY.md").read_text(encoding="utf-8")
        for needle in ("RAM-only", "connect-src 'none'", "@@TYPE_N@@", "@@MASKED_N@@", "SHA256SUMS"):
            self.assertIn(needle, security_doc)

        self.assertEqual(LLMANON.MANUAL_TOKEN_LABEL, "MASKED")


class TestWebJsEngineParity(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "Node.js required for JS parity test")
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
const breakdown = new Map(eng.getTokenBreakdown());
assert.strictEqual(breakdown.get("IPV4"), 1);
assert.strictEqual(breakdown.get("MASKED"), 1);
assert.strictEqual(breakdown.get("SECRET"), 1);
assert.strictEqual(
  eng.deanonymize("Check `@@IPV4_1@@` and **@@MASKED_1@@**").output,
  "Check 198.51.100.42 and Project-Synth-42"
);
eng.reset();
assert.strictEqual(eng.getStats().variableCount, 0);
assert.strictEqual(eng.getTokenBreakdown().length, 0);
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
            f"JS parity test failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}",
        )


class TestOfflineBundleBuilder(unittest.TestCase):
    def test_deterministic_offline_bundle_and_checksums(self) -> None:
        import base64

        expected_entries = {
            "llmanon/llmanon-local.html",
            "llmanon/llmanon.py",
            "llmanon/llmanon-win.bat",
            "llmanon/llmanon-lin.sh",
            "llmanon/README.txt",
        }
        with tempfile.TemporaryDirectory() as tmp1, tempfile.TemporaryDirectory() as tmp2:
            zip1, html1, py1, sums1 = BUNDLE_MOD.build_offline_bundle(Path(tmp1), REPO_ROOT)
            zip2, html2, py2, sums2 = BUNDLE_MOD.build_offline_bundle(Path(tmp2), REPO_ROOT)

            self.assertEqual(zip1.name, "llmanon-offline.zip")
            self.assertEqual(html1.name, "llmanon-local.html")
            self.assertEqual(py1.name, "llmanon.py")
            self.assertEqual(sums1.name, "SHA256SUMS")

            # Byte-for-byte determinism across all generated artifacts
            self.assertEqual(sums1.read_text(encoding="utf-8"), sums2.read_text(encoding="utf-8"))
            self.assertEqual(zip1.read_bytes(), zip2.read_bytes())
            self.assertEqual(html1.read_bytes(), html2.read_bytes())

            # SHA256SUMS covers llmanon-local.html, llmanon-offline.zip, and llmanon.py
            html_digest = hashlib.sha256(html1.read_bytes()).hexdigest()
            zip_digest = hashlib.sha256(zip1.read_bytes()).hexdigest()
            py_digest = hashlib.sha256(py1.read_bytes()).hexdigest()
            self.assertEqual(
                sums1.read_text(encoding="utf-8"),
                f"{html_digest}  llmanon-local.html\n"
                f"{zip_digest}  llmanon-offline.zip\n"
                f"{py_digest}  llmanon.py\n",
            )

            # Standalone llmanon.py matches src/llmanon.py byte-for-byte
            src_bytes = SRC_LLMANON.read_bytes()
            self.assertEqual(py1.read_bytes(), src_bytes)

            # Standalone llmanon-local.html: self-contained, keeps #bg-pipeline animation, strict SHA-256 CSP
            local_html = html1.read_text(encoding="utf-8")
            self.assertNotIn("styles.css", local_html)
            self.assertNotIn('src="engine.js"', local_html)
            self.assertNotIn('src="app.js"', local_html)
            self.assertNotIn('href="assets/favicon.svg"', local_html)
            self.assertNotIn('src="assets/favicon.svg"', local_html)
            self.assertNotIn("unsafe-inline", local_html)
            self.assertIn('<canvas id="bg-pipeline"', local_html)
            self.assertIn('data-bg-anim="on"', local_html)
            self.assertIn("initBackgroundPipeline", local_html)
            self.assertIn("drawVerticalPipeline", local_html)
            self.assertIn("buildUniformCircuit", local_html)
            for ui_token in (
                "<title>llmanon > Code Sanitizer</title>",
                "Exclusions: 0",
                "Import file",
                "Manual",
                "Scroll",
                "Diff",
                "Reset RAM",
                "Deanonymize",
                "Anonymize",
                "0 variables in memory",
                "Download output",
                "Copy output",
                "Local Only",
                "Disclaimer",
                "User Guide",
                "Source Code",
                "100% Local · No Data Upload",
                "Use With Caution — No Liability",
                "How to use llmanon",
                "Scroll (sync / unsync)",
                "Diff (highlights)",
            ):
                self.assertIn(ui_token, local_html)
            local_html_markup = re.sub(r"<style>[\s\S]*?</style>", "", local_html)
            self.assertNotIn("Offline bundle", local_html_markup)
            self.assertNotIn("offline bundle", local_html_markup.lower())
            self.assertNotIn('class="pill-btn pill-btn-sm pill-footer-yellow"', local_html_markup)
            self.assertNotIn("releases/latest/download/llmanon-offline.zip", local_html)
            self.assertNotIn('download="llmanon-offline.zip"', local_html)
            self.assertNotIn("source-popover", local_html)
            self.assertNotIn("Code Source", local_html)
            self.assertIn("default-src 'none'", local_html)
            self.assertIn("connect-src 'none'", local_html)
            self.assertIn("base-uri 'none'", local_html)
            self.assertIn("form-action 'none'", local_html)

            style_match = re.search(r"<style>([\s\S]*?)</style>", local_html)
            script_match = re.search(r"<script>([\s\S]*?)</script>", local_html)
            self.assertIsNotNone(style_match)
            self.assertIsNotNone(script_match)
            css_hash = "sha256-" + base64.b64encode(
                hashlib.sha256(style_match.group(1).encode("utf-8")).digest()
            ).decode("ascii")
            js_hash = "sha256-" + base64.b64encode(
                hashlib.sha256(script_match.group(1).encode("utf-8")).digest()
            ).decode("ascii")
            self.assertIn(f"style-src '{css_hash}'", local_html)
            self.assertIn(f"script-src '{js_hash}'", local_html)

            for forbidden in (
                "localStorage",
                "sessionStorage",
                "indexedDB",
                "document.cookie",
                "fetch(",
                "XMLHttpRequest",
                "sendBeacon",
                "innerHTML",
            ):
                self.assertNotIn(forbidden, local_html)

            with zipfile.ZipFile(zip1, "r") as zf:
                self.assertEqual(set(zf.namelist()), expected_entries)
                self.assertEqual(zf.read("llmanon/llmanon.py"), src_bytes)
                zip_html_bytes = zf.read("llmanon/llmanon-local.html")
                self.assertEqual(zip_html_bytes, html1.read_bytes())
                zip_html_text = zip_html_bytes.decode("utf-8")
                zip_html_markup = re.sub(r"<style>[\s\S]*?</style>", "", zip_html_text)
                self.assertIn('<canvas id="bg-pipeline"', zip_html_text)
                self.assertNotIn("Offline bundle", zip_html_markup)
                self.assertNotIn("releases/latest/download/llmanon-offline.zip", zip_html_text)
                self.assertIn(f"style-src '{css_hash}'", zip_html_text)
                self.assertIn(f"script-src '{js_hash}'", zip_html_text)

                # Windows launcher (CRLF + Python detection + winget prompt + manual fallback)
                bat_raw = zf.read("llmanon/llmanon-win.bat")
                self.assertIn(b"\r\n", bat_raw)
                bat_text = bat_raw.decode("utf-8")
                for needle in (
                    "where pythonw",
                    "where pyw",
                    "where python",
                    "where winget",
                    'choice /C YN /M "Install Python 3.12 via winget?"',
                    "winget install -e --id Python.Python.3.12",
                    "https://www.python.org/downloads/",
                    "Add python.exe to PATH",
                    "tcl/tk and IDLE",
                ):
                    self.assertIn(needle, bat_text)

                # Linux/macOS launcher (executable + LF + python3/tkinter + package managers)
                sh_info = zf.getinfo("llmanon/llmanon-lin.sh")
                sh_mode = (sh_info.external_attr >> 16) & 0o777
                self.assertEqual(sh_mode, 0o755)
                sh_raw = zf.read("llmanon/llmanon-lin.sh")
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

                # Concise English README.txt
                readme_text = zf.read("llmanon/README.txt").decode("utf-8")
                for needle in (
                    "RAM-only",
                    "llmanon-win.bat",
                    "llmanon-lin.sh",
                    "llmanon-local.html",
                    "SHA256SUMS",
                ):
                    self.assertIn(needle, readme_text)

    def test_offline_bundle_cli_entrypoint_writes_real_zip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            rc = BUNDLE_MOD.main(["--output-dir", tmp])
            self.assertEqual(rc, 0)
            out_dir = Path(tmp)
            zip_file = out_dir / "llmanon-offline.zip"
            html_file = out_dir / "llmanon-local.html"
            self.assertTrue(zip_file.is_file())
            self.assertTrue(html_file.is_file())
            with zipfile.ZipFile(zip_file, "r") as zf:
                self.assertIn("llmanon/llmanon-local.html", zf.namelist())
                self.assertEqual(zf.read("llmanon/llmanon-local.html"), html_file.read_bytes())


if __name__ == "__main__":
    unittest.main()
