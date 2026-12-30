from __future__ import annotations

import ctypes
from pathlib import Path
import re
import tkinter as tk
import tkinter.font
import webbrowser

PUBLIC_DOMAIN_ALLOWLIST = {
    "github.com",
    "gitlab.com",
    "kubernetes.io",
    "docs.aws.amazon.com",
    "harbor.exemple.fr",
    "registry.terraform.io",
    "pypi.org",
    "npmjs.com",
    "stackoverflow.com",
    "docker.io",
    "gcr.io",
    "ghcr.io",
    "quay.io",
    "registry-1.docker.io",
    "index.docker.io",
    "registry.access.redhat.com",
    "registry.gitlab.com",
    "docker.elastic.co",
}

TECH_FILENAME_ALLOWLIST = {
    "config.json",
    "auth.json",
    "settings.json",
    "dockercfg",
    "config.yaml",
    "config.yml",
    "values.yaml",
}

PYTHON_ATTR_ALLOWLIST = {
    "path.home",
    "os.path",
}

PYTHON_MOD_PREFIXES = (
    "json.",
    "os.",
    "sys.",
    "re.",
    "time.",
    "path.",
    "logging.",
    "requests.",
    "urllib.",
    "shutil.",
    "subprocess.",
    "datetime.",
    "session.",
    "csv.",
    "concurrent.",
    "packaging.",
    "parsed_url.",
)

FILE_EXTENSIONS_IGNORE = {
    "json",
    "yaml",
    "yml",
    "toml",
    "ini",
    "cfg",
    "conf",
    "py",
    "sh",
    "ps1",
    "sql",
    "log",
    "txt",
    "md",
    "lock",
    "xml",
    "csv",
}

# Common Python attributes and methods ignored to avoid false positives on obj.attr
CODE_ATTR_IGNORE = {
    "get",
    "set",
    "items",
    "keys",
    "values",
    "append",
    "extend",
    "pop",
    "strip",
    "lstrip",
    "rstrip",
    "replace",
    "split",
    "rsplit",
    "join",
    "lower",
    "upper",
    "startswith",
    "endswith",
    "format",
    "returncode",
    "stdout",
    "stderr",
    "submit",
    "result",
    "writer",
    "reader",
    "writerow",
    "url",
    "text",
    "status_code",
    "headers",
    "auth",
    "verify",
    "resolve",
    "mkdir",
    "is_file",
    "netloc",
    "path",
}

# Recognized network TLDs used to filter the DOMAIN rule outside URL context
REAL_TLDS = {
    "com",
    "net",
    "org",
    "io",
    "dev",
    "app",
    "co",
    "fr",
    "de",
    "uk",
    "eu",
    "us",
    "nl",
    "ch",
    "be",
    "es",
    "it",
    "ai",
    "cloud",
    "internal",
    "local",
    "lan",
    "corp",
    "intra",
    "home",
    "example",
    "exemple",
    "test",
    "gov",
    "edu",
    "info",
    "biz",
    "tech",
    "online",
    "site",
    "store",
}

# 0 = full masking; 2 = keep first 2 labels (e.g. trivy.apps.@@DOMAIN_SUFFIX_1@@)
PARTIAL_DOMAIN_KEEP_LABELS = 2

MANUAL_TOKEN_LABEL = "MASKED"
MAX_IMPORT_BYTES = 5 * 1024 * 1024
REPO_URL = "https://github.com/llmanon/llmanon.github.io"

# Structured help popups (wording synchronized with web/index.html)
INFO_POPUPS = {
    "local": {
        "title": "100% Local · No Data Upload",
        "accent_key": "green_fg",
        "dot_key": "accent_border",
        "lead": (
            "Everything runs strictly in your device's volatile memory — "
            "your code and secrets never leave this session."
        ),
        "items": (
            (
                "RAM-only processing",
                "Anonymization, deanonymization, manual masks, and local file imports stay strictly in volatile memory.",
            ),
            (
                "Zero upload or sharing",
                "Nothing is sent to the author, GitHub, or any third party; zero outbound network calls.",
            ),
            (
                "No persistence",
                "Nothing is saved to disk automatically. Clicking Reset RAM or closing the window wipes all mappings immediately.",
            ),
            (
                "Offline mode",
                "Running locally as a standalone Python desktop app with zero internet connection required.",
            ),
        ),
    },
    "disclaimer": {
        "title": "Use With Caution — No Liability",
        "accent_key": "danger_fg",
        "dot_key": "danger_fg",
        "lead": (
            "Automated redaction is a safety net, not a guarantee — "
            "always inspect OUTPUT before sharing it externally."
        ),
        "items": (
            (
                "Best-effort detection",
                "Pattern rules cover common secrets, DSNs, IPs, emails, and domains, but custom, uncommon, or obfuscated formats may slip through.",
            ),
            (
                "Manual review required",
                "Always read the anonymized OUTPUT line by line before pasting it into an LLM, ticket, or chat.",
            ),
            (
                "Catch missed values",
                "Select any remaining sensitive span in INPUT and click Manual to mask it as @@MASKED_N@@.",
            ),
            (
                'No liability ("as is")',
                "Provided without warranty; the authors disclaim all responsibility for accidental data disclosure or loss.",
            ),
        ),
    },
    "guide": {
        "title": "How to use llmanon",
        "accent_key": "blue_fg",
        "dot_key": "blue_fg",
        "lead": (
            "Sanitize sensitive snippets before sending them to an LLM, "
            "then restore the exact original values from the reply."
        ),
        "items": (
            (
                "Anonymize & Deanonymize",
                "Paste text or import a file into INPUT, then click Anonymize → (Ctrl+Enter) or ← Deanonymize (Ctrl+Shift+Enter).",
            ),
            (
                "Scroll (sync / unsync)",
                "Toggle Scroll to link vertical scrolling across INPUT and OUTPUT for side-by-side comparison, or turn it off to inspect each panel independently.",
            ),
            (
                "Diff (highlights)",
                "Toggle Diff to show or hide before/after color highlights (red detections, green tokens, yellow exclusions, and blue manual masks).",
            ),
            (
                "Click highlights & Manual mask",
                "In INPUT, click a red or yellow span to exclude or restore it for this session; select any text and click Manual (@@MASKED_N@@), or click a blue span to undo it.",
            ),
            (
                "Import, export & Reset RAM",
                "Use Import file to read local files strictly in RAM, Copy output / Download output to export, and Reset RAM to wipe all tokens (@@TYPE_N@@ · @@MASKED_N@@).",
            ),
        ),
    },
}

THEME = {
    "bg": "#111317",
    "panel": "#07080a",
    "panel_alt": "#0a0c10",
    "surface": "#141820",
    "dock_bg": "#0b0d11",
    "border": "#22262e",
    "border_hover": "#3b4454",
    "border_focus": "#4d596e",
    "text": "#f2f4f8",
    "muted": "#8b95a5",
    "accent": "#1f7a44",
    "accent_hover": "#269352",
    "accent_border": "#2ea05a",
    "btn_bg": "#161a21",
    "btn_hover": "#212733",
    "btn_border": "#2d3441",
    "btn_in_bg": "#11141a",
    "btn_in_hover": "#1c212b",
    "active_bg": "#132a3a",
    "active_hover": "#19384d",
    "active_border": "#38bdf8",
    "active_fg": "#e0f2fe",
    "dot_off": "#4b5563",
    "danger_bg": "#291417",
    "danger_hover": "#3a1b20",
    "danger_fg": "#ff8e96",
    "danger_border": "#6c2a32",
    "green_bg": "#13261b",
    "green_hover": "#1a3626",
    "green_fg": "#c2f5d3",
    "green_border": "#266941",
    "blue_bg": "#122033",
    "blue_hover": "#192d47",
    "blue_fg": "#b8dcff",
    "blue_border": "#37659c",
    "yellow_bg": "#262010",
    "yellow_hover": "#362d16",
    "yellow_fg": "#fae7a5",
    "yellow_border": "#7d672b",
    "diff_red_bg": "#451c22",
    "diff_red_fg": "#ffd0d5",
    "diff_green_bg": "#143824",
    "diff_green_fg": "#c2f5d3",
    "excluded_bg": "#3e3415",
    "excluded_fg": "#fae7a5",
    "manual_bg": "#16304c",
    "manual_fg": "#c2e2ff",
    "scroll_thumb": "#282f3b",
    "scroll_hover": "#404a5c",
    "selection": "#1c4a6b",
}

SECRET_KEYS = (
    r"client[_-]?secret|aws[_-]?secret[_-]?access[_-]?key|"
    r"access[_-]?key|secret[_-]?key|api[_-]?key|secret|password|passwd|"
    r"pwd|credentials?|auth[_-]?token|access[_-]?token|refresh[_-]?token|token"
)

PYTHON_TYPE_NAMES = (
    "str",
    "int",
    "float",
    "bool",
    "bytes",
    "dict",
    "list",
    "tuple",
    "set",
    "any",
    "optional",
    "path",
    "none",
)

# Intentionally ordered from most specific to most generic
RULES = [
    (
        "PRIVATE_KEY",
        re.compile(
            r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----"
        ),
        None,
    ),
    (
        "CREDENTIAL_URI",
        re.compile(
            r"\b([a-zA-Z][a-zA-Z0-9+.-]*://)([^/\s\"']+):([^\s\"']+)@([A-Za-z0-9.-]+)(?=[:/?#\s\"']|$)"
        ),
        "uri_creds",
    ),
    (
        "URL",
        re.compile(
            r"\b(https?://)([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+)(?=[:/?#\s\"']|$)"
        ),
        "url_host",
    ),
    (
        "ACCESS_KEY",
        re.compile(
            r"\b(?:AKIA|ASIA|A3T|AGPA|AIDA|AROA|AIPA|ANPA|ANVA|MSKA)[A-Z0-9]{16,20}\b"
            r"|\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36,}\b"
            r"|\bgithub_pat_[A-Za-z0-9_]{22,}\b"
            r"|\bglpat-[A-Za-z0-9\-_]{20,}\b"
        ),
        None,
    ),
    (
        "TOKEN",
        re.compile(
            r"(?i)\bauthorization\s*:\s*bearer\s+([A-Za-z0-9\-._~+/]+=*)"
            r"|\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"
        ),
        "bearer_group",
    ),
    (
        "SECRET",
        re.compile(
            rf"(?i)[A-Z0-9_]*(?:{SECRET_KEYS})\s*(?::=|=(?!=)|:(?!\s*(?:{'|'.join(PYTHON_TYPE_NAMES)})\b))\s*(\"([^\"]+)\"|'([^']+)'|([^\s#;,}}\]]+))"
        ),
        "kv_value_quoted",
    ),
    (
        "ROBOT_USER",
        re.compile(r"\brobot[$_-][A-Za-z0-9._-]+\b"),
        None,
    ),
    (
        "IPV6",
        re.compile(
            r"::ffff(?::0{1,4})?:(?:(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\.){3}(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\b"
            r"|\b(?:[0-9a-fA-F]{1,4}:){7}[0-9a-fA-F]{1,4}\b"
            r"|\b(?:[0-9a-fA-F]{1,4}:){1,6}:[0-9a-fA-F]{1,4}\b"
            r"|\b[0-9a-fA-F]{1,4}::(?:[0-9a-fA-F]{1,4}:){0,5}[0-9a-fA-F]{1,4}\b"
            r"|\b(?:[0-9a-fA-F]{1,4}:){1,7}:\b"
        ),
        None,
    ),
    (
        "IPV4",
        re.compile(
            r"\b(?:(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\.){3}(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\b"
        ),
        None,
    ),
    (
        "EMAIL",
        re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,24}\b"),
        None,
    ),
    (
        "DOMAIN",
        re.compile(
            r"(?<![A-Za-z0-9._%+-@])\b(?!(?:[0-9]{1,3}\.){3}[0-9]{1,3}\b)"
            r"(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+"
            r"[a-zA-Z]{2,24}\b"
        ),
        "domain_filter",
    ),
]


def _pick_mono_font() -> str:
    try:
        fams = set(tkinter.font.families())
        for candidate in ("Cascadia Mono", "JetBrains Mono", "Consolas", "DejaVu Sans Mono"):
            if candidate in fams:
                return candidate
    except Exception:
        pass
    return "Consolas"


def apply_windows_dark_titlebar(root: tk.Tk | tk.Toplevel) -> None:
    try:
        root.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(root.winfo_id())
        if not hwnd:
            hwnd = root.winfo_id()
        dwmapi = ctypes.windll.dwmapi
        value = ctypes.c_int(1)
        res = dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(value), ctypes.sizeof(value))
        if res != 0:
            dwmapi.DwmSetWindowAttribute(hwnd, 19, ctypes.byref(value), ctypes.sizeof(value))
    except Exception:
        pass


def draw_rounded_rect(canvas: tk.Canvas, x1, y1, x2, y2, r, **kwargs):
    r = min(r, (x2 - x1) / 2, (y2 - y1) / 2)
    pts = [
        x1 + r, y1,
        x2 - r, y1,
        x2, y1, x2, y1 + r,
        x2, y2 - r,
        x2, y2, x2 - r, y2,
        x1 + r, y2,
        x1, y2, x1, y2 - r,
        x1, y1 + r,
        x1, y1,
    ]
    return canvas.create_polygon(pts, smooth=True, splinesteps=12, **kwargs)


class TerminalTab(tk.Canvas):
    """Fused folder-style tab joining seamlessly with the 1px top border of DarkTextPanel."""

    def __init__(self, parent, title: str, mono: str):
        self.title_text = title
        self.font = (mono, 8, "bold")
        measure_font = tkinter.font.Font(family=mono, size=8, weight="bold")
        w = measure_font.measure(title) + 28
        h = 26
        self.tab_width = w
        super().__init__(
            parent,
            width=w,
            height=h,
            bg=THEME["bg"],
            highlightthickness=0,
            bd=0,
        )
        self._border_color = THEME["border"]
        self._draw()

    def set_focused(self, focused: bool) -> None:
        self._border_color = THEME["border_focus"] if focused else THEME["border"]
        self._draw()

    def _draw(self) -> None:
        self.delete("all")
        w = int(self["width"])
        h = int(self["height"])
        r = 7
        # Background fill with rounded top corners and flat bottom flush with terminal
        pts = [
            0, h,
            0, r,
            0, 0, r, 0,
            w - 1 - r, 0,
            w - 1, 0, w - 1, r,
            w - 1, h,
        ]
        self.create_polygon(pts, smooth=True, splinesteps=10, fill=THEME["panel"], outline="")
        # Square off bottom interior cleanly
        self.create_rectangle(1, r, w - 2, h, fill=THEME["panel"], outline="")
        # Continuous 1px left, top-left arc, top, top-right arc, and right border lines
        self.create_line(0, h, 0, r, fill=self._border_color, width=1)
        self.create_arc(0, 0, r * 2, r * 2, start=90, extent=90, style=tk.ARC, outline=self._border_color, width=1)
        self.create_line(r, 0, w - 1 - r, 0, fill=self._border_color, width=1)
        self.create_arc(w - 1 - r * 2, 0, w - 1, r * 2, start=0, extent=90, style=tk.ARC, outline=self._border_color, width=1)
        self.create_line(w - 1, r, w - 1, h, fill=self._border_color, width=1)
        self.create_text(w / 2, h / 2 + 1, text=self.title_text, fill=THEME["text"], font=self.font)


class RoundedButton(tk.Canvas):
    """Pill-shaped matte button supporting variants, toggle indicators, and dynamic resizing."""

    def __init__(
        self,
        parent,
        text: str,
        command,
        primary: bool = False,
        danger: bool = False,
        variant: str | None = None,
        radius: int | None = None,
        height: int = 29,
        font_size: int = 9,
        bg_parent: str | None = None,
        mono: str | None = None,
        toggle: bool = False,
        dot_color: str | None = None,
    ):
        if variant is None:
            if primary:
                variant = "primary"
            elif danger:
                variant = "danger"
            else:
                variant = "default"

        self.text = text
        self.command = command
        self.btn_height = height
        self.radius = radius if radius is not None else height // 2
        self.font_family = mono or _pick_mono_font()
        self.font_size = font_size
        self._hover = False
        self._is_toggle = toggle
        self._active_toggle = False
        self._static_dot = dot_color

        self._apply_variant_colors(variant)

        super().__init__(
            parent,
            width=self._compute_width(),
            height=self.btn_height,
            bg=bg_parent or THEME["bg"],
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self._draw()
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_click)

    def _apply_variant_colors(self, variant: str) -> None:
        self.variant = variant
        if variant == "primary":
            self.bg_normal = THEME["accent"]
            self.bg_hover = THEME["accent_hover"]
            self.fg = "#ffffff"
            self.outline = THEME["accent_border"]
            self.font_weight = "bold"
        elif variant == "danger":
            self.bg_normal = THEME["danger_bg"]
            self.bg_hover = THEME["danger_hover"]
            self.fg = THEME["danger_fg"]
            self.outline = THEME["danger_border"]
            self.font_weight = "normal"
        elif variant == "green":
            self.bg_normal = THEME["green_bg"]
            self.bg_hover = THEME["green_hover"]
            self.fg = THEME["green_fg"]
            self.outline = THEME["green_border"]
            self.font_weight = "normal"
        elif variant == "blue":
            self.bg_normal = THEME["blue_bg"]
            self.bg_hover = THEME["blue_hover"]
            self.fg = THEME["blue_fg"]
            self.outline = THEME["blue_border"]
            self.font_weight = "normal"
        elif variant == "yellow":
            self.bg_normal = THEME["yellow_bg"]
            self.bg_hover = THEME["yellow_hover"]
            self.fg = THEME["yellow_fg"]
            self.outline = THEME["yellow_border"]
            self.font_weight = "normal"
        elif variant == "in_terminal":
            self.bg_normal = THEME["btn_in_bg"]
            self.bg_hover = THEME["btn_in_hover"]
            self.fg = THEME["text"]
            self.outline = THEME["border"]
            self.font_weight = "normal"
        elif variant == "in_terminal_muted":
            self.bg_normal = THEME["btn_in_bg"]
            self.bg_hover = THEME["btn_in_hover"]
            self.fg = THEME["muted"]
            self.outline = THEME["border"]
            self.font_weight = "normal"
        else:
            self.bg_normal = THEME["btn_bg"]
            self.bg_hover = THEME["btn_hover"]
            self.fg = THEME["text"] if not self._is_toggle else THEME["muted"]
            self.outline = THEME["btn_border"]
            self.font_weight = "normal"

        self.font = (self.font_family, self.font_size, self.font_weight)

    def _compute_width(self) -> int:
        weight = "bold" if (self.font_weight == "bold" or self._active_toggle) else "normal"
        measure_font = tkinter.font.Font(
            family=self.font_family,
            size=self.font_size,
            weight=weight,
        )
        extra = 24
        if self._is_toggle or self._static_dot:
            extra += 12
        return measure_font.measure(self.text) + extra

    def set_text(self, new_text: str) -> None:
        self.text = new_text
        self.configure(width=self._compute_width())
        self._draw()

    def set_variant(self, variant: str) -> None:
        self._apply_variant_colors(variant)
        self.configure(width=self._compute_width())
        self._draw()

    def set_active_toggle(self, active: bool) -> None:
        self._is_toggle = True
        self._active_toggle = active
        self.configure(width=self._compute_width())
        self._draw()

    def _draw(self) -> None:
        self.delete("all")
        w = int(self["width"])
        h = self.btn_height
        if self._is_toggle and self._active_toggle:
            fill = THEME["active_hover"] if self._hover else THEME["active_bg"]
            outline = "#7dd3fc" if self._hover else THEME["active_border"]
            fg = THEME["active_fg"]
            font = (self.font_family, self.font_size, "bold")
            dot = THEME["active_border"]
        else:
            fill = self.bg_hover if self._hover else self.bg_normal
            outline = THEME["border_hover"] if (self._hover and self.variant in ("default", "in_terminal", "in_terminal_muted")) else self.outline
            fg = THEME["text"] if (self._hover and self.variant == "in_terminal_muted") else self.fg
            font = self.font
            dot = self._static_dot or (THEME["dot_off"] if self._is_toggle else None)

        draw_rounded_rect(
            self,
            1,
            1,
            w - 1,
            h - 1,
            self.radius,
            fill=fill,
            outline=outline,
            width=1,
        )

        if dot:
            dot_x = 12
            dot_y = h / 2
            self.create_oval(dot_x - 3, dot_y - 3, dot_x + 3, dot_y + 3, fill=dot, outline="")
            self.create_text((w + 10) / 2, h / 2, text=self.text, fill=fg, font=font)
        else:
            self.create_text(w / 2, h / 2, text=self.text, fill=fg, font=font)

    def _on_enter(self, _e) -> None:
        self._hover = True
        self._draw()

    def _on_leave(self, _e) -> None:
        self._hover = False
        self._draw()

    def _on_click(self, _e) -> None:
        if callable(self.command):
            self.command()


class DarkTextPanel(tk.Frame):
    def __init__(
        self,
        parent,
        height: int = 14,
        readonly: bool = False,
        on_scroll=None,
        on_focus_change=None,
        mono: str | None = None,
        tab_width: int = 0,
    ):
        # Outer frame renders the exact 1px terminal border; a top seam bridge fuses TerminalTab cleanly
        super().__init__(
            parent,
            bg=THEME["border"],
            highlightthickness=0,
            bd=0,
        )
        self.on_scroll = on_scroll
        self.on_focus_change = on_focus_change
        mono_fam = mono or _pick_mono_font()

        self.inner = tk.Frame(self, bg=THEME["panel"], highlightthickness=0, bd=0)
        self.inner.pack(fill="both", expand=True, padx=1, pady=1)

        if tab_width > 2:
            self._tab_seam = tk.Frame(self, bg=THEME["panel"], highlightthickness=0, bd=0)
            self._tab_seam.place(x=1, y=0, width=tab_width - 2, height=1)

        # Reserve symmetric top/bottom clearance inside the matte-black terminal so corner docks never cover lines
        self.text = tk.Text(
            self.inner,
            height=height,
            wrap=tk.WORD,
            bg=THEME["panel"],
            fg=THEME["text"],
            insertbackground=THEME["text"],
            selectbackground=THEME["selection"],
            selectforeground="#ffffff",
            relief="flat",
            bd=0,
            padx=14,
            pady=36,
            font=(mono_fam, 10),
            undo=not readonly,
            state="normal",
        )
        self.text.tag_configure(
            "diff_red",
            background=THEME["diff_red_bg"],
            foreground=THEME["diff_red_fg"],
        )
        self.text.tag_configure(
            "diff_green",
            background=THEME["diff_green_bg"],
            foreground=THEME["diff_green_fg"],
        )
        self.text.tag_configure(
            "excluded_hl",
            background=THEME["excluded_bg"],
            foreground=THEME["excluded_fg"],
        )
        self.text.tag_configure(
            "manual_hl",
            background=THEME["manual_bg"],
            foreground=THEME["manual_fg"],
        )
        self.text.tag_raise("excluded_hl", "diff_red")
        self.text.tag_raise("manual_hl", "excluded_hl")
        self.readonly = readonly
        self.text.pack(side="left", fill="both", expand=True)

        self.scrollbar = tk.Canvas(
            self.inner,
            width=12,
            bg=THEME["panel_alt"],
            highlightthickness=0,
            bd=0,
        )
        self.scrollbar.pack(side="right", fill="y", padx=(0, 2), pady=4)

        self._first = 0.0
        self._last = 1.0
        self._hover_thumb = False
        self._dragging = False
        self._drag_start_y = 0

        self.text.configure(yscrollcommand=self._on_text_scroll)
        self.text.bind("<FocusIn>", lambda _e: self._notify_focus(True), add="+")
        self.text.bind("<FocusOut>", lambda _e: self._notify_focus(False), add="+")
        self.scrollbar.bind("<Configure>", lambda _e: self._redraw_thumb())
        self.scrollbar.bind("<Motion>", self._on_sb_motion)
        self.scrollbar.bind("<Leave>", self._on_sb_leave)
        self.scrollbar.bind("<Button-1>", self._on_sb_press)
        self.scrollbar.bind("<B1-Motion>", self._on_sb_drag)
        self.scrollbar.bind("<ButtonRelease-1>", self._on_sb_release)

    def _notify_focus(self, focused: bool) -> None:
        self.configure(bg=THEME["border_focus"] if focused else THEME["border"])
        if callable(self.on_focus_change):
            self.on_focus_change(focused)

    def _on_text_scroll(self, first: str, last: str) -> None:
        self._first = float(first)
        self._last = float(last)
        self._redraw_thumb()
        if callable(self.on_scroll):
            self.on_scroll(self._first, self._last)

    def set_view_fraction(self, first: float) -> None:
        span = max(0.0, self._last - self._first)
        target = max(0.0, min(max(0.0, 1.0 - span), first))
        self.text.yview_moveto(target)

    def _redraw_thumb(self) -> None:
        self.scrollbar.delete("thumb")
        h = self.scrollbar.winfo_height()
        if h <= 8:
            return
        span = max(self._last - self._first, 0.05)
        if span >= 0.999:
            return
        y1 = max(2, int(self._first * h))
        y2 = min(h - 2, max(y1 + 28, int(self._last * h)))
        color = THEME["scroll_hover"] if (self._hover_thumb or self._dragging) else THEME["scroll_thumb"]
        draw_rounded_rect(self.scrollbar, 2, y1, 10, y2, 4, fill=color, outline="", tags="thumb")

    def _on_sb_motion(self, e) -> None:
        self._hover_thumb = True
        self._redraw_thumb()

    def _on_sb_leave(self, _e) -> None:
        if not self._dragging:
            self._hover_thumb = False
            self._redraw_thumb()

    def _on_sb_press(self, e) -> None:
        h = max(self.scrollbar.winfo_height(), 1)
        y1 = self._first * h
        y2 = self._last * h
        if y1 <= e.y <= y2:
            self._dragging = True
            self._drag_start_y = e.y
        else:
            target = max(0.0, min(1.0, (e.y / h) - (self._last - self._first) / 2))
            self.text.yview_moveto(target)

    def _on_sb_drag(self, e) -> None:
        if not self._dragging:
            return
        h = max(self.scrollbar.winfo_height(), 1)
        delta = (e.y - self._drag_start_y) / h
        self._drag_start_y = e.y
        self.text.yview_moveto(max(0.0, min(1.0, self._first + delta)))

    def _on_sb_release(self, _e) -> None:
        self._dragging = False
        self._redraw_thumb()

    def get_text(self) -> str:
        return self.text.get("1.0", tk.END)

    def get_selection_indices(self) -> tuple[str, str, str] | None:
        try:
            start = self.text.index(tk.SEL_FIRST)
            end = self.text.index(tk.SEL_LAST)
            content = self.text.get(start, end)
            return start, end, content
        except tk.TclError:
            return None

    def set_text(self, content: str) -> None:
        self.text.delete("1.0", tk.END)
        self.text.insert("1.0", content)

    def clear_highlights(self) -> None:
        for tag in ("diff_red", "diff_green", "excluded_hl", "manual_hl"):
            self.text.tag_remove(tag, "1.0", tk.END)

    def highlight_manual_spans(self, needles: list[str], enabled: bool = True, raise_over_green: bool = False) -> None:
        self.text.tag_remove("manual_hl", "1.0", tk.END)
        if not enabled or not needles:
            return
        for needle in sorted({n for n in needles if n}, key=len, reverse=True):
            start = "1.0"
            while True:
                idx = self.text.search(needle, start, stopindex=tk.END)
                if not idx:
                    break
                end = f"{idx}+{len(needle)}c"
                if raise_over_green:
                    self.text.tag_remove("diff_green", idx, end)
                self.text.tag_add("manual_hl", idx, end)
                start = end
        if raise_over_green:
            self.text.tag_raise("manual_hl", "diff_green")
        else:
            self.text.tag_raise("excluded_hl", "diff_red")
            self.text.tag_raise("manual_hl", "excluded_hl")

    def highlight_items(
        self,
        items: list[str],
        tag: str,
        enabled: bool = True,
        min_len: int = 1,
        excluded_items: set[str] | None = None,
    ) -> None:
        self.text.tag_remove("diff_red", "1.0", tk.END)
        self.text.tag_remove("diff_green", "1.0", tk.END)
        self.text.tag_remove("excluded_hl", "1.0", tk.END)
        if not enabled:
            return

        excluded_lower = {e.lower() for e in (excluded_items or set())}

        if items:
            unique_items = sorted({s for s in items if len(s) >= min_len}, key=len, reverse=True)
            for needle in unique_items:
                start = "1.0"
                while True:
                    idx = self.text.search(needle, start, stopindex=tk.END)
                    if not idx:
                        break
                    end = f"{idx}+{len(needle)}c"
                    if needle.lower() in excluded_lower:
                        self.text.tag_add("excluded_hl", idx, end)
                    else:
                        self.text.tag_add(tag, idx, end)
                    start = end

        if tag == "diff_red" and excluded_lower:
            for needle in sorted(excluded_lower, key=len, reverse=True):
                if len(needle) < min_len:
                    continue
                start = "1.0"
                while True:
                    idx = self.text.search(needle, start, stopindex=tk.END, nocase=True)
                    if not idx:
                        break
                    end = f"{idx}+{len(needle)}c"
                    self.text.tag_add("excluded_hl", idx, end)
                    start = end
        self.text.tag_raise("excluded_hl", "diff_red")
        self.text.tag_raise("manual_hl", "excluded_hl")


class AnonymizerApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.mono = _pick_mono_font()

        root.title("llmanon > Code Sanitizer")
        root.geometry("1220x780")
        root.minsize(920, 560)
        root.configure(bg=THEME["bg"])
        apply_windows_dark_titlebar(root)

        self.to_token: dict[str, str] = {}
        self.to_orig: dict[str, str] = {}
        self.manual_items: dict[str, str] = {}
        self.manual_tokens: set[str] = set()
        self.counters: dict[str, int] = {}
        self.session_allowlist: set[str] = set()
        self.sync_scroll = True
        self.show_diff = True
        self.last_mode: str | None = None
        self.imported_filename: str | None = None
        self._last_input_hl: list[str] = []
        self._last_output_hl: list[str] = []
        self._last_input_tag = "diff_red"
        self._last_output_tag = "diff_green"
        self._syncing = False
        self._excl_win: tk.Toplevel | None = None
        self._vars_win: tk.Toplevel | None = None
        self._info_win: tk.Toplevel | None = None
        self._info_key: str | None = None
        self._press_idx: str | None = None
        self._feedback_after: str | None = None
        self._copy_after: str | None = None

        # 1. Minimalist top header: "> llmanon" + transient feedback
        topbar = tk.Frame(root, bg=THEME["bg"])
        topbar.pack(fill="x", padx=18, pady=(10, 4))
        tk.Label(
            topbar,
            text=">",
            bg=THEME["bg"],
            fg=THEME["green_fg"],
            font=(self.mono, 11, "bold"),
        ).pack(side="left")
        tk.Label(
            topbar,
            text="llmanon",
            bg=THEME["bg"],
            fg=THEME["text"],
            font=(self.mono, 11, "bold"),
        ).pack(side="left", padx=(6, 12))

        self.feedback_var = tk.StringVar(value="")
        tk.Label(
            topbar,
            textvariable=self.feedback_var,
            bg=THEME["bg"],
            fg=THEME["green_fg"],
            font=(self.mono, 9),
        ).pack(side="left")

        # 2. INPUT section (fused top tab + matte-black terminal + symmetric corner docks)
        input_section = tk.Frame(root, bg=THEME["bg"])
        input_section.pack(fill="both", expand=True, padx=18, pady=(2, 0))

        input_tab_row = tk.Frame(input_section, bg=THEME["bg"])
        input_tab_row.pack(fill="x")
        self.input_tab = TerminalTab(input_tab_row, "INPUT", self.mono)
        self.input_tab.pack(side="left")

        self.file_badge_var = tk.StringVar(value="")
        self.file_badge = tk.Label(
            input_tab_row,
            textvariable=self.file_badge_var,
            bg=THEME["bg"],
            fg=THEME["manual_fg"],
            font=(self.mono, 8),
            padx=8,
        )
        self.file_badge.pack(side="left", padx=(6, 0), pady=(2, 0))

        self.input_panel = DarkTextPanel(
            input_section,
            height=13,
            readonly=False,
            on_scroll=lambda first, _last: self._on_panel_scroll("input", first),
            on_focus_change=self.input_tab.set_focused,
            mono=self.mono,
            tab_width=self.input_tab.tab_width,
        )
        self.input_panel.pack(fill="both", expand=True)
        self.input_panel.text.bind("<ButtonPress-1>", self._on_input_press, add="+")
        self.input_panel.text.bind("<ButtonRelease-1>", self._on_input_release, add="+")
        self.input_panel.text.bind("<KeyRelease>", lambda _e: self._update_char_count(), add="+")
        self.input_panel.text.bind("<Control-Return>", self._on_ctrl_enter, add="+")
        self.input_panel.text.bind("<Control-Shift-Return>", self._on_ctrl_shift_enter, add="+")

        # Top-right inside INPUT: Exclusions: N
        self.excl_badge_var = tk.StringVar(value="Exclusions: 0")
        self.excl_badge = RoundedButton(
            self.input_panel.inner,
            "Exclusions: 0",
            self.open_exclusions_window,
            variant="in_terminal_muted",
            height=24,
            font_size=8,
            bg_parent=THEME["panel"],
            mono=self.mono,
        )
        self.excl_badge.place(relx=1.0, rely=0.0, anchor="ne", x=-17, y=6)

        # Bottom-right inside INPUT: N chars + Import file
        input_br = tk.Frame(
            self.input_panel.inner,
            bg=THEME["dock_bg"],
            highlightthickness=1,
            highlightbackground=THEME["border"],
        )
        input_br.place(relx=1.0, rely=1.0, anchor="se", x=-17, y=-7)

        self.char_count_var = tk.StringVar(value="0 chars")
        tk.Label(
            input_br,
            textvariable=self.char_count_var,
            bg=THEME["dock_bg"],
            fg=THEME["muted"],
            font=(self.mono, 8),
            padx=8,
        ).pack(side="left")

        self.import_btn = RoundedButton(
            input_br,
            "Import file",
            self.import_file,
            variant="in_terminal",
            height=24,
            font_size=8,
            bg_parent=THEME["dock_bg"],
            mono=self.mono,
        )
        self.import_btn.pack(side="left", padx=(0, 3), pady=2)

        # 3. OUTPUT section (fused OUTPUT tab on left + 6 right-aligned controls on same row)
        output_section = tk.Frame(root, bg=THEME["bg"])
        output_section.pack(fill="both", expand=True, padx=18, pady=(10, 0))

        output_row = tk.Frame(output_section, bg=THEME["bg"])
        output_row.pack(fill="x")

        self.output_tab = TerminalTab(output_row, "OUTPUT", self.mono)
        self.output_tab.pack(side="left", anchor="s")

        controls = tk.Frame(output_row, bg=THEME["bg"])
        controls.pack(side="right", pady=(0, 4))

        RoundedButton(
            controls,
            "Manual",
            self.do_manual_anon,
            height=28,
            font_size=8,
            mono=self.mono,
        ).pack(side="left", padx=(0, 6))

        self.sync_btn = RoundedButton(
            controls,
            "Scroll",
            self.toggle_sync_scroll,
            height=28,
            font_size=8,
            mono=self.mono,
            toggle=True,
        )
        self.sync_btn.set_active_toggle(self.sync_scroll)
        self.sync_btn.pack(side="left", padx=(0, 6))

        self.diff_btn = RoundedButton(
            controls,
            "Diff",
            self.toggle_diff,
            height=28,
            font_size=8,
            mono=self.mono,
            toggle=True,
        )
        self.diff_btn.set_active_toggle(self.show_diff)
        self.diff_btn.pack(side="left", padx=(0, 6))

        RoundedButton(
            controls,
            "Reset RAM",
            self.reset_map,
            danger=True,
            height=28,
            font_size=8,
            mono=self.mono,
        ).pack(side="left", padx=(0, 6))

        RoundedButton(
            controls,
            "← Deanonymize",
            self.do_deanon,
            height=28,
            font_size=8,
            mono=self.mono,
        ).pack(side="left", padx=(0, 6))

        RoundedButton(
            controls,
            "Anonymize →",
            self.do_anon,
            primary=True,
            height=28,
            font_size=8,
            mono=self.mono,
        ).pack(side="left")

        self.output_panel = DarkTextPanel(
            output_section,
            height=13,
            readonly=True,
            on_scroll=lambda first, _last: self._on_panel_scroll("output", first),
            on_focus_change=self.output_tab.set_focused,
            mono=self.mono,
            tab_width=self.output_tab.tab_width,
        )
        self.output_panel.pack(fill="both", expand=True)

        # Top-right inside OUTPUT: N variables in memory (click opens downward breakdown popover)
        self.status_var = tk.StringVar(value="0 variables in memory")
        self.status_btn = RoundedButton(
            self.output_panel.inner,
            "0 variables in memory",
            self.open_vars_popover,
            variant="in_terminal_muted",
            height=24,
            font_size=8,
            bg_parent=THEME["panel"],
            mono=self.mono,
        )
        self.status_btn.place(relx=1.0, rely=0.0, anchor="ne", x=-17, y=6)

        # Bottom-right inside OUTPUT: Download output + Copy output
        output_br = tk.Frame(
            self.output_panel.inner,
            bg=THEME["dock_bg"],
            highlightthickness=1,
            highlightbackground=THEME["border"],
        )
        output_br.place(relx=1.0, rely=1.0, anchor="se", x=-17, y=-7)

        self.download_btn = RoundedButton(
            output_br,
            "Download output",
            self.download_output,
            variant="in_terminal",
            height=24,
            font_size=8,
            bg_parent=THEME["dock_bg"],
            mono=self.mono,
        )
        self.download_btn.pack(side="left", padx=(3, 4), pady=2)

        self.copy_btn = RoundedButton(
            output_br,
            "Copy output",
            self.copy_output,
            variant="in_terminal",
            height=24,
            font_size=8,
            bg_parent=THEME["dock_bg"],
            mono=self.mono,
        )
        self.copy_btn.pack(side="left", padx=(0, 3), pady=2)

        # 4. Centered 4-pill footer: Local Only (green) · Disclaimer (red) · User Guide (blue) · Source Code (neutral)
        footer_wrap = tk.Frame(root, bg=THEME["bg"])
        footer_wrap.pack(fill="x", padx=18, pady=(8, 10))

        footer = tk.Frame(footer_wrap, bg=THEME["bg"])
        footer.pack(anchor="center")

        RoundedButton(
            footer,
            "Local Only  i",
            lambda: self.open_info_popup("local"),
            variant="green",
            height=26,
            font_size=8,
            mono=self.mono,
            dot_color=THEME["accent_border"],
        ).pack(side="left", padx=(0, 8))

        RoundedButton(
            footer,
            "Disclaimer  !",
            lambda: self.open_info_popup("disclaimer"),
            variant="danger",
            height=26,
            font_size=8,
            mono=self.mono,
        ).pack(side="left", padx=(0, 8))

        RoundedButton(
            footer,
            "User Guide  ?",
            lambda: self.open_info_popup("guide"),
            variant="blue",
            height=26,
            font_size=8,
            mono=self.mono,
        ).pack(side="left", padx=(0, 8))

        RoundedButton(
            footer,
            "Source Code  </>",
            self.open_source_repo,
            variant="default",
            height=26,
            font_size=8,
            mono=self.mono,
        ).pack(side="left")

    def _on_ctrl_enter(self, _event) -> str:
        self.do_anon()
        return "break"

    def _on_ctrl_shift_enter(self, _event) -> str:
        self.do_deanon()
        return "break"

    def _show_feedback(self, message: str) -> None:
        if not hasattr(self, "feedback_var"):
            return
        if self._feedback_after is not None:
            try:
                self.root.after_cancel(self._feedback_after)
            except Exception:
                pass
            self._feedback_after = None
        self.feedback_var.set(message)
        if message and hasattr(self.root, "after"):
            self._feedback_after = self.root.after(2400, lambda: self.feedback_var.set(""))

    def _update_char_count(self) -> None:
        if not hasattr(self, "char_count_var"):
            return
        raw = self.input_panel.get_text()
        if raw.endswith("\n"):
            raw = raw[:-1]
        n = len(raw)
        unit = "char" if n == 1 else "chars"
        self.char_count_var.set(f"{n} {unit}")

    def _refresh_excl_badge(self) -> None:
        n = len(self.session_allowlist)
        label = f"Exclusions: {n}"
        self.excl_badge_var.set(label)
        if isinstance(self.excl_badge, RoundedButton):
            self.excl_badge.set_variant("yellow" if n else "in_terminal_muted")
            self.excl_badge.set_text(label)
        else:
            self.excl_badge.configure(fg=THEME["excluded_fg"] if n else THEME["muted"])

    def get_token_breakdown(self) -> list[tuple[str, int]]:
        counts: dict[str, int] = {}
        for tok in self.to_orig.keys():
            m = re.match(r"^@@([A-Z0-9_]+)_\d+@@$", tok)
            label = m.group(1) if m else "OTHER"
            counts[label] = counts.get(label, 0) + 1
        return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))

    def import_file(self) -> None:
        from tkinter import filedialog

        path_str = filedialog.askopenfilename(
            parent=self.root,
            title="Import local file into RAM (zero upload)",
            filetypes=[
                (
                    "Text & config files",
                    "*.log *.yaml *.yml *.env *.json *.txt *.cfg *.conf *.ini *.toml *.xml *.csv *.md *.py *.sh *.ps1 *.tf *.hcl *.sql",
                ),
                ("All files", "*.*"),
            ],
        )
        if not path_str:
            return
        file_path = Path(path_str)
        try:
            if file_path.stat().st_size > MAX_IMPORT_BYTES:
                self._show_feedback("File too large (max 5 MB in RAM)")
                return
            content = file_path.read_text(encoding="utf-8", errors="replace")
        except Exception as exc:
            self._show_feedback(f"Read error: {exc}")
            return

        self.imported_filename = file_path.name
        if hasattr(self, "file_badge_var"):
            self.file_badge_var.set(file_path.name)
        self.input_panel.set_text(content)
        self.input_panel.clear_highlights()
        self._update_char_count()
        self._show_feedback(f"Loaded in RAM: {file_path.name}")

    def download_output(self) -> None:
        from tkinter import filedialog

        out = self.output_panel.get_text().rstrip("\n")
        if not out:
            self._show_feedback("No output to save")
            return

        suffix = "restored" if self.last_mode == "deanon" else "anonymized"
        if self.imported_filename:
            p = Path(self.imported_filename)
            default_name = f"{p.stem}.{suffix}{p.suffix or '.txt'}"
        else:
            default_name = f"llmanon-{suffix}.txt"

        dest = filedialog.asksaveasfilename(
            parent=self.root,
            title="Save output locally",
            initialfile=default_name,
            defaultextension=".txt",
            filetypes=[("Text & config files", "*.txt *.log *.yaml *.yml *.json *.env"), ("All files", "*.*")],
        )
        if not dest:
            return
        try:
            Path(dest).write_text(out, encoding="utf-8")
            self._show_feedback(f"Saved {Path(dest).name}")
        except Exception as exc:
            self._show_feedback(f"Save error: {exc}")

    def open_vars_popover(self) -> None:
        if self._vars_win and self._vars_win.winfo_exists():
            self._vars_win.destroy()
            self._vars_win = None
            return

        win = tk.Toplevel(self.root)
        self._vars_win = win
        win.title("Variables in memory (RAM)")
        win.configure(bg=THEME["surface"])
        win.transient(self.root)
        apply_windows_dark_titlebar(win)

        # Position cleanly downward below the status button inside OUTPUT
        try:
            self.root.update_idletasks()
            bx = self.status_btn.winfo_rootx() + self.status_btn.winfo_width()
            by = self.status_btn.winfo_rooty() + self.status_btn.winfo_height() + 6
            pop_w, pop_h = 380, 260
            win.geometry(f"{pop_w}x{pop_h}+{max(20, bx - pop_w)}+{by}")
        except Exception:
            win.geometry("380x260")

        card = tk.Frame(
            win,
            bg=THEME["surface"],
            highlightthickness=1,
            highlightbackground=THEME["border_hover"],
        )
        card.pack(fill="both", expand=True, padx=1, pady=1)

        tk.Label(
            card,
            text="Detected tokens in RAM",
            bg=THEME["surface"],
            fg=THEME["text"],
            font=(self.mono, 9, "bold"),
            anchor="w",
        ).pack(fill="x", padx=12, pady=(10, 6))

        breakdown = self.get_token_breakdown()
        summary = (
            "  ·  ".join(f"{cnt} {lbl}" for lbl, cnt in breakdown)
            if breakdown
            else "No variables in memory yet."
        )
        tk.Label(
            card,
            text=summary,
            bg=THEME["panel"],
            fg=THEME["green_fg"] if breakdown else THEME["muted"],
            font=(self.mono, 9),
            anchor="w",
            justify="left",
            wraplength=340,
            padx=10,
            pady=8,
        ).pack(fill="x", padx=12, pady=(0, 8))

        listbox = tk.Listbox(
            card,
            bg=THEME["panel"],
            fg=THEME["text"],
            selectbackground=THEME["selection"],
            relief="flat",
            highlightthickness=1,
            highlightbackground=THEME["border"],
            font=(self.mono, 9),
        )
        listbox.pack(fill="both", expand=True, padx=12, pady=(0, 8))
        for tok in sorted(self.to_orig.keys()):
            val = self.to_orig[tok].replace("\n", " ")
            if len(val) > 36:
                val = val[:33] + "..."
            listbox.insert(tk.END, f"{tok}  ←  {val}")

        btn_row = tk.Frame(card, bg=THEME["surface"])
        btn_row.pack(fill="x", padx=12, pady=(0, 10))
        RoundedButton(
            btn_row,
            "Close",
            win.destroy,
            variant="default",
            height=26,
            font_size=8,
            bg_parent=THEME["surface"],
            mono=self.mono,
        ).pack(side="right")

        win.bind("<Escape>", lambda _e: win.destroy())

    def open_source_repo(self) -> None:
        webbrowser.open(REPO_URL)
        self._show_feedback("Opening GitHub repository")

    def open_info_popup(self, key: str) -> None:
        if self._info_win and self._info_win.winfo_exists():
            same = self._info_key == key
            self._info_win.destroy()
            self._info_win = None
            self._info_key = None
            if same:
                return

        spec = INFO_POPUPS[key]
        title = spec["title"]
        accent_fg = THEME[spec["accent_key"]]
        dot_fg = THEME[spec["dot_key"]]
        lead = spec["lead"]
        items = spec["items"]

        win = tk.Toplevel(self.root)
        self._info_win = win
        self._info_key = key
        win.title(title)
        win.configure(bg=THEME["surface"])
        win.transient(self.root)
        width = 480 if key == "guide" else 445
        height = 400 if key == "guide" else 345
        win.geometry(f"{width}x{height}")
        win.minsize(380, 280)
        apply_windows_dark_titlebar(win)

        card = tk.Frame(
            win,
            bg=THEME["surface"],
            highlightthickness=1,
            highlightbackground=THEME["border_hover"],
        )
        card.pack(fill="both", expand=True, padx=1, pady=1)

        tk.Label(
            card,
            text=title,
            bg=THEME["surface"],
            fg=accent_fg,
            font=(self.mono, 10, "bold"),
            anchor="w",
        ).pack(fill="x", padx=18, pady=(15, 6))

        tk.Label(
            card,
            text=lead,
            bg=THEME["surface"],
            fg=THEME["text"],
            font=("Segoe UI", 9),
            anchor="w",
            justify="left",
            wraplength=width - 42,
        ).pack(fill="x", padx=18, pady=(0, 10))

        tk.Frame(card, bg=THEME["border"], height=1).pack(fill="x", padx=18, pady=(0, 10))

        # Contained scrollable body (only scrolls if content exceeds compact window height)
        body_wrap = tk.Frame(card, bg=THEME["surface"])
        body_wrap.pack(fill="both", expand=True, padx=(18, 10), pady=(0, 8))

        body_text = tk.Text(
            body_wrap,
            bg=THEME["surface"],
            fg=THEME["muted"],
            bd=0,
            highlightthickness=0,
            wrap="word",
            font=("Segoe UI", 9),
            spacing1=2,
            spacing2=4,
            spacing3=8,
            cursor="arrow",
            padx=0,
            pady=0,
        )
        body_scroll = tk.Canvas(
            body_wrap,
            width=8,
            bg=THEME["surface"],
            highlightthickness=0,
            bd=0,
        )

        def _update_popup_scroll(first: str, last: str) -> None:
            f_val, l_val = float(first), float(last)
            body_scroll.delete("all")
            if l_val - f_val >= 0.999:
                return
            h = max(body_scroll.winfo_height(), 1)
            top = int(f_val * h)
            bot = max(int(l_val * h), top + 24)
            body_scroll.create_rectangle(
                2, top, 6, min(bot, h), fill=THEME["scroll_thumb"], outline=""
            )

        body_text.configure(yscrollcommand=_update_popup_scroll)
        body_scroll.pack(side="right", fill="y", padx=(6, 0))
        body_text.pack(side="left", fill="both", expand=True)

        def _on_popup_wheel(event) -> str:
            delta = -1 if getattr(event, "delta", 0) > 0 else 1
            body_text.yview_scroll(delta, "units")
            return "break"

        body_text.bind("<MouseWheel>", _on_popup_wheel)
        body_text.bind("<Button-4>", lambda _e: (body_text.yview_scroll(-1, "units"), "break")[1])
        body_text.bind("<Button-5>", lambda _e: (body_text.yview_scroll(1, "units"), "break")[1])

        body_text.tag_configure("dot", foreground=dot_fg, font=("Segoe UI", 9, "bold"))
        body_text.tag_configure("label", foreground=THEME["text"], font=("Segoe UI", 9, "bold"))
        body_text.tag_configure("desc", foreground=THEME["muted"], font=("Segoe UI", 9))

        for idx, (item_label, item_desc) in enumerate(items):
            if idx > 0:
                body_text.insert("end", "\n")
            body_text.insert("end", "•  ", "dot")
            body_text.insert("end", item_label, "label")
            body_text.insert("end", f" — {item_desc}", "desc")

        body_text.configure(state="disabled")

        btn_row = tk.Frame(card, bg=THEME["surface"])
        btn_row.pack(fill="x", padx=18, pady=(4, 14))

        RoundedButton(
            btn_row,
            "Close",
            win.destroy,
            variant="default",
            height=26,
            font_size=8,
            bg_parent=THEME["surface"],
            mono=self.mono,
        ).pack(side="right")

        win.bind("<Escape>", lambda _e: win.destroy())

    def do_manual_anon(self) -> None:
        sel = self.input_panel.get_selection_indices()
        if not sel:
            self._show_feedback("Select a text span in INPUT first")
            return
        _start, _end, content = sel
        val = content.strip()
        if not val:
            return
        tok = self._get_token(MANUAL_TOKEN_LABEL, val)
        self.manual_items[val] = tok
        self.manual_tokens.add(tok)
        self.session_allowlist.discard(val.lower())
        self._refresh_excl_badge()
        self._refresh_excl_window()
        self.do_anon()
        self._show_feedback(f"Manually masked: {tok}")

    def _on_input_press(self, event) -> None:
        self._press_idx = self.input_panel.text.index(f"@{event.x},{event.y}")

    def _on_input_release(self, event) -> str | None:
        txt = self.input_panel.text
        release_idx = txt.index(f"@{event.x},{event.y}")
        press_idx = self._press_idx
        self._press_idx = None

        if press_idx and txt.compare(press_idx, "!=", release_idx):
            return None

        line_no = release_idx.split(".")[0]
        line_start = f"{line_no}.0"
        line_end = f"{line_no}.end"
        line_text = txt.get(line_start, line_end)
        click_col = int(release_idx.split(".")[1])

        tags = txt.tag_names(release_idx)

        # 1. Click on manual highlight (blue) -> undo manual masking
        if "manual_hl" in tags:
            for orig in sorted(self.manual_items.keys(), key=len, reverse=True):
                start_col = 0
                while True:
                    pos = line_text.find(orig, start_col)
                    if pos == -1:
                        break
                    end_col = pos + len(orig)
                    if pos <= click_col < end_col:
                        tok = self.manual_items.pop(orig, None)
                        if tok:
                            self.manual_tokens.discard(tok)
                            self.to_orig.pop(tok, None)
                            if self.to_token.get(orig) == tok:
                                self.to_token.pop(orig, None)
                        self.do_anon()
                        return "break"
                    start_col = pos + 1

        # 2. Click on red / yellow span -> toggle session exclusion
        in_hl = ("diff_red" in tags) or ("excluded_hl" in tags)

        matched_excl = None
        for excl in sorted(self.session_allowlist, key=len, reverse=True):
            start_col = 0
            while True:
                pos = line_text.lower().find(excl.lower(), start_col)
                if pos == -1:
                    break
                end_col = pos + len(excl)
                if pos <= click_col < end_col:
                    matched_excl = line_text[pos:end_col]
                    break
                start_col = pos + 1
            if matched_excl:
                break

        if not in_hl and not matched_excl:
            return None

        target_span = matched_excl
        if not target_span:
            candidates = sorted(
                set(self._last_input_hl) | set(self.session_allowlist),
                key=len,
                reverse=True,
            )
            for cand in candidates:
                if not cand:
                    continue
                start_col = 0
                while True:
                    pos = line_text.lower().find(cand.lower(), start_col)
                    if pos == -1:
                        break
                    end_col = pos + len(cand)
                    if pos <= click_col < end_col:
                        target_span = line_text[pos:end_col]
                        break
                    start_col = pos + 1
                if target_span:
                    break

        if not target_span:
            return None

        key = target_span.lower()
        if key in self.session_allowlist:
            self.session_allowlist.discard(key)
        else:
            self.session_allowlist.add(key)

        self._refresh_excl_badge()
        self._refresh_excl_window()
        self.do_anon()
        return "break"

    def open_exclusions_window(self) -> None:
        if self._excl_win and self._excl_win.winfo_exists():
            self._excl_win.lift()
            return
        win = tk.Toplevel(self.root)
        self._excl_win = win
        win.title("Session exclusions (RAM)")
        win.geometry("420x320")
        win.configure(bg=THEME["surface"])
        win.transient(self.root)
        apply_windows_dark_titlebar(win)

        listbox = tk.Listbox(
            win,
            bg=THEME["panel"],
            fg=THEME["excluded_fg"],
            selectbackground=THEME["selection"],
            relief="flat",
            highlightthickness=1,
            highlightbackground=THEME["border"],
            font=(self.mono, 10),
        )
        listbox.pack(fill="both", expand=True, padx=12, pady=12)
        win._listbox = listbox

        def _remove_selected() -> None:
            for i in reversed(listbox.curselection()):
                item = listbox.get(i)
                self.session_allowlist.discard(item)
            self._refresh_excl_badge()
            self._refresh_excl_window()
            self.do_anon()

        btn_row = tk.Frame(win, bg=THEME["surface"])
        btn_row.pack(fill="x", padx=12, pady=(0, 12))
        RoundedButton(
            btn_row,
            "Restore selected",
            _remove_selected,
            height=26,
            font_size=8,
            bg_parent=THEME["surface"],
            mono=self.mono,
        ).pack(side="left")
        RoundedButton(
            btn_row,
            "Close",
            win.destroy,
            height=26,
            font_size=8,
            bg_parent=THEME["surface"],
            mono=self.mono,
        ).pack(side="right")
        win.bind("<Escape>", lambda _e: win.destroy())
        self._refresh_excl_window()

    def _refresh_excl_window(self) -> None:
        if not (self._excl_win and self._excl_win.winfo_exists()):
            return
        lb = self._excl_win._listbox
        lb.delete(0, tk.END)
        for item in sorted(self.session_allowlist):
            lb.insert(tk.END, item)

    def toggle_sync_scroll(self) -> None:
        self.sync_scroll = not self.sync_scroll
        self.sync_btn.set_active_toggle(self.sync_scroll)
        self._update_status()

    def _apply_highlights(self) -> None:
        excluded = self.session_allowlist if self._last_input_tag == "diff_red" else set()
        self.input_panel.highlight_items(
            self._last_input_hl,
            tag=self._last_input_tag,
            enabled=self.show_diff,
            min_len=3 if self._last_input_tag == "diff_red" else 1,
            excluded_items=excluded,
        )
        self.input_panel.highlight_manual_spans(
            list(self.manual_items.keys()),
            enabled=self.show_diff,
            raise_over_green=False,
        )
        self.output_panel.highlight_items(
            self._last_output_hl,
            tag=self._last_output_tag,
            enabled=self.show_diff,
            min_len=1,
        )
        self.output_panel.highlight_manual_spans(
            list(self.manual_tokens),
            enabled=self.show_diff,
            raise_over_green=True,
        )

    def toggle_diff(self) -> None:
        self.show_diff = not self.show_diff
        self.diff_btn.set_active_toggle(self.show_diff)
        self._apply_highlights()
        self._update_status()

    def _on_panel_scroll(self, source: str, first: float) -> None:
        if not self.sync_scroll or self._syncing:
            return
        self._syncing = True
        try:
            if source == "input":
                self.output_panel.set_view_fraction(first)
            else:
                self.input_panel.set_view_fraction(first)
        finally:
            self._syncing = False

    def _update_status(self, _note: str | None = None) -> None:
        n = len(self.to_orig)
        label = "variable" if n == 1 else "variables"
        text = f"{n} {label} in memory"
        self.status_var.set(text)
        btn = getattr(self, "status_btn", None)
        if btn is not None:
            btn.set_variant("green" if n else "in_terminal_muted")
            btn.set_text(text)

    def _get_token(
        self,
        label: str,
        value: str,
        used_tokens: list[str] | None = None,
        used_origs: list[str] | None = None,
    ) -> str:
        if value in self.to_token:
            tok = self.to_token[value]
        else:
            n = self.counters.get(label, 0) + 1
            self.counters[label] = n
            tok = f"@@{label}_{n}@@"
            self.to_token[value] = tok
            self.to_orig[tok] = value
        if used_tokens is not None:
            used_tokens.append(tok)
        if used_origs is not None:
            used_origs.append(value)
        return tok

    def _is_code_or_file_noise(self, domain: str, context_before: str = "") -> bool:
        d = domain.lower().rstrip(".")
        if d.startswith("@@") and d.endswith("@@"):
            return True
        if d in self.session_allowlist:
            return True
        if d in TECH_FILENAME_ALLOWLIST or d in PYTHON_ATTR_ALLOWLIST:
            return True
        if d.startswith(PYTHON_MOD_PREFIXES):
            return True

        # Ignore patterns immediately following "from " or "import "
        ctx_tail = context_before.rstrip(" \t")
        if ctx_tail.endswith(("from", "import")):
            return True

        parts = d.rsplit(".", 1)
        if len(parts) == 2:
            left, ext = parts
            if ext in FILE_EXTENSIONS_IGNORE:
                return True
            if ext in CODE_ATTR_IGNORE:
                return True
            if ext not in REAL_TLDS:
                return True
            if "_" in left and ext not in REAL_TLDS:
                return True
        return False

    def _is_public_allowed_domain(self, domain: str) -> bool:
        d = domain.lower().rstrip(".")
        if d in PUBLIC_DOMAIN_ALLOWLIST or d in self.session_allowlist:
            return True
        return any(d.endswith("." + allowed) for allowed in PUBLIC_DOMAIN_ALLOWLIST)

    def _anonymize_domain(
        self,
        domain: str,
        used_tokens: list[str],
        used_origs: list[str],
        allow_partial: bool = True,
        context_before: str = "",
    ) -> str:
        if self._is_code_or_file_noise(domain, context_before) or self._is_public_allowed_domain(domain):
            return domain

        parts = domain.split(".")
        keep = PARTIAL_DOMAIN_KEEP_LABELS if allow_partial else 0
        if keep > 0 and len(parts) > keep:
            prefix = ".".join(parts[:keep])
            suffix = ".".join(parts[keep:])
            tok_suffix = self._get_token("DOMAIN_SUFFIX", suffix, used_tokens, used_origs)
            used_origs.append(domain)
            return f"{prefix}.{tok_suffix}"

        return self._get_token("DOMAIN", domain, used_tokens, used_origs)

    def do_anon(self) -> None:
        try:
            in_first = self.input_panel._first
            out_first = self.output_panel._first

            text = self.input_panel.get_text()
            used_tokens: list[str] = []
            used_origs: list[str] = []

            protected: dict[str, str] = {}
            prot_counter = 0

            def _protect_tokens(src: str) -> str:
                nonlocal prot_counter

                def _sub(m: re.Match) -> str:
                    nonlocal prot_counter
                    tok = m.group(0)
                    ph = f"__KEEP_PROT_{prot_counter}__"
                    prot_counter += 1
                    protected[ph] = tok
                    return ph

                return re.sub(r"@@[A-Za-z0-9_]+@@", _sub, src)

            text = _protect_tokens(text)

            # Apply manual replacements first (output only)
            for orig, tok in sorted(self.manual_items.items(), key=lambda kv: len(kv[0]), reverse=True):
                if orig and orig in text:
                    ph = f"__KEEP_PROT_{prot_counter}__"
                    prot_counter += 1
                    protected[ph] = tok
                    text = text.replace(orig, ph)
                    used_tokens.append(tok)
                    used_origs.append(orig)

            for label, pattern, mode in RULES:
                def repl(m: re.Match) -> str:
                    full = m.group(0)

                    if "__KEEP_PROT_" in full:
                        return full
                    if full.lower() in self.session_allowlist:
                        return full

                    if mode == "uri_creds":
                        scheme = m.group(1)
                        user = m.group(2)
                        pwd_raw = m.group(3)
                        host_raw = m.group(4)

                        if "@" in pwd_raw:
                            pwd_part, host = pwd_raw.rsplit("@", 1)
                        else:
                            pwd_part = pwd_raw
                            host = host_raw

                        tok_user = (
                            user
                            if user.lower() in self.session_allowlist
                            else self._get_token("CRED_USER", user, used_tokens, used_origs)
                        )
                        tok_pwd = (
                            pwd_part
                            if pwd_part.lower() in self.session_allowlist
                            else self._get_token("PASSWORD", pwd_part, used_tokens, used_origs)
                        )
                        tok_host = (
                            host
                            if host.lower() in self.session_allowlist
                            else self._get_token("HOST", host, used_tokens, used_origs)
                        )
                        rest = full[m.end(4) - m.start(0) :]
                        return _protect_tokens(f"{scheme}{tok_user}:{tok_pwd}@{tok_host}{rest}")

                    if mode == "url_host":
                        scheme = m.group(1)
                        host = m.group(2)
                        if host.lower() in self.session_allowlist or self._is_public_allowed_domain(host):
                            return full
                        tok_host = self._get_token("HOST", host, used_tokens, used_origs)
                        return _protect_tokens(f"{scheme}{tok_host}")

                    if mode == "kv_value_quoted":
                        for grp_idx in (2, 3, 4):
                            val = m.group(grp_idx)
                            if val is not None:
                                if not val or "__KEEP_PROT_" in val:
                                    return full
                                if val.lower() in self.session_allowlist:
                                    return full
                                tok_val = self._get_token(label, val, used_tokens, used_origs)
                                start = m.start(grp_idx) - m.start(0)
                                end = m.end(grp_idx) - m.start(0)
                                return _protect_tokens(full[:start] + tok_val + full[end:])
                        return full

                    if mode in ("bearer_group", "kv_value") and m.lastindex:
                        val = m.group(1)
                        if not val or "__KEEP_PROT_" in val:
                            return full
                        if val.lower() in self.session_allowlist:
                            return full
                        if mode == "kv_value" and len(val) < 3:
                            key_prefix = full.split(":", 1)[0].split("=", 1)[0].lower()
                            if not any(k in key_prefix for k in ("pass", "pwd", "secret", "token", "key")):
                                return full
                        tok_val = self._get_token(label, val, used_tokens, used_origs)
                        start = m.start(1) - m.start(0)
                        end = m.end(1) - m.start(0)
                        return _protect_tokens(full[:start] + tok_val + full[end:])

                    if mode == "domain_filter":
                        src = m.string
                        ctx_start = max(0, m.start(0) - 16)
                        context_before = src[ctx_start : m.start(0)]
                        return _protect_tokens(
                            self._anonymize_domain(
                                full,
                                used_tokens,
                                used_origs,
                                context_before=context_before,
                            )
                        )

                    return _protect_tokens(self._get_token(label, full, used_tokens, used_origs))

                text = pattern.sub(repl, text)

            for placeholder, tok in reversed(list(protected.items())):
                text = text.replace(placeholder, tok)

            out_text = text.rstrip("\n")
            self.last_mode = "anon"
            self.output_panel.set_text(out_text)
            self._last_input_hl = list(dict.fromkeys(used_origs))
            self._last_input_tag = "diff_red"
            self._last_output_hl = list(dict.fromkeys(used_tokens))
            self._last_output_tag = "diff_green"
            self._apply_highlights()
            self._update_status()
            self._update_char_count()

            def _restore_scroll() -> None:
                self._syncing = True
                try:
                    self.input_panel.set_view_fraction(in_first)
                    self.output_panel.set_view_fraction(out_first)
                finally:
                    self._syncing = False

            self.root.after_idle(_restore_scroll)
        except Exception as exc:
            self.status_var.set(f"error: {exc}")

    def do_deanon(self) -> None:
        text = self.input_panel.get_text()
        matched_tokens: list[str] = []
        restored_values: list[str] = []

        lookup: dict[str, str] = {}
        patterns: list[str] = []

        for token in sorted(self.to_orig.keys(), key=len, reverse=True):
            orig = self.to_orig[token]
            escaped = re.escape(token)
            pat = rf"(?:\*\*|`)?{escaped}(?:\*\*|`)?"
            patterns.append(pat)
            lookup[token] = orig

        stripped_map: dict[str, str] = {}
        for token, orig in self.to_orig.items():
            bare = token.strip("@_")
            if bare and bare != token and len(bare) >= 6:
                stripped_map[bare] = orig

        for bare in sorted(stripped_map.keys(), key=len, reverse=True):
            orig = stripped_map[bare]
            pat_dunder = rf"(?:\*\*|`)?__{re.escape(bare)}__(?:\*\*|`)?"
            pat_bare = rf"(?<![A-Za-z0-9_@]){re.escape(bare)}(?![A-Za-z0-9_@])"
            patterns.extend([pat_dunder, pat_bare])
            lookup[f"__{bare}__"] = orig
            lookup[bare] = orig

        if patterns:
            combined = re.compile("|".join(f"(?:{p})" for p in patterns))

            def _repl(m: re.Match) -> str:
                raw = m.group(0)
                cleaned = raw.strip("*`")
                matched_tokens.append(raw)
                orig = lookup.get(cleaned, self.to_orig.get(cleaned, raw))
                restored_values.append(orig)
                return orig

            text = combined.sub(_repl, text)

        out_text = text.rstrip("\n")
        self.last_mode = "deanon"
        self.output_panel.set_text(out_text)
        self._last_input_hl = list(dict.fromkeys(matched_tokens))
        self._last_input_tag = "diff_red"
        self._last_output_hl = list(dict.fromkeys(restored_values))
        self._last_output_tag = "diff_green"
        self._apply_highlights()
        self._update_status()

    def _reset_copy_btn(self) -> None:
        if getattr(self, "_copy_after", None) is not None:
            try:
                self.root.after_cancel(self._copy_after)
            except Exception:
                pass
            self._copy_after = None
        btn = getattr(self, "copy_btn", None)
        if btn is not None:
            btn.set_variant("in_terminal")
            btn.set_text("Copy output")

    def copy_output(self) -> None:
        out = self.output_panel.get_text().rstrip("\n")
        if not out:
            self._show_feedback("No output to copy")
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(out)
        self._reset_copy_btn()
        btn = getattr(self, "copy_btn", None)
        if btn is not None:
            btn.set_variant("green")
            btn.set_text("Copied!")
            if hasattr(self.root, "after"):
                self._copy_after = self.root.after(1500, self._reset_copy_btn)

    def reset_map(self) -> None:
        self.to_token.clear()
        self.to_orig.clear()
        self.manual_items.clear()
        self.manual_tokens.clear()
        self.counters.clear()
        self.session_allowlist.clear()
        self.last_mode = None
        self.imported_filename = None
        if hasattr(self, "file_badge_var"):
            self.file_badge_var.set("")
        self._refresh_excl_badge()
        self._refresh_excl_window()
        if getattr(self, "_vars_win", None) and self._vars_win.winfo_exists():
            self._vars_win.destroy()
            self._vars_win = None
        self._reset_copy_btn()
        self._last_input_hl.clear()
        self._last_output_hl.clear()
        self.input_panel.clear_highlights()
        self.output_panel.clear_highlights()
        self._update_status()
        self._update_char_count()
        self._show_feedback("RAM cleared")


if __name__ == "__main__":
    root = tk.Tk()
    AnonymizerApp(root)
    root.mainloop()
