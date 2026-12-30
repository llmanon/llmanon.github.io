import ctypes
import re
import tkinter as tk
import tkinter.font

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

# Attributs et méthodes Python courants pour éviter les faux positifs sur obj.attr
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

# TLDs réseau reconnus pour filtrer la règle DOMAIN hors contexte URL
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

# 0 = masquage complet ; 2 = garde les 2 premiers segments (ex. trivy.apps.@@DOMAIN_SUFFIX_1@@)
PARTIAL_DOMAIN_KEEP_LABELS = 2

MANUAL_TOKEN_LABEL = "MASKED"

THEME = {
    "bg": "#0e1116",
    "panel": "#161b22",
    "panel_alt": "#11161d",
    "border": "#2a313c",
    "text": "#e6edf3",
    "muted": "#8b949e",
    "accent": "#238636",
    "accent_hover": "#2ea043",
    "accent_border": "#2ea043",
    "btn_bg": "#21262d",
    "btn_hover": "#30363d",
    "active_bg": "#1f3a5f",
    "active_border": "#58a6ff",
    "danger_bg": "#2a1619",
    "danger_hover": "#3d1e22",
    "danger_fg": "#f85149",
    "danger_border": "#5c262b",
    "diff_red_bg": "#4c2329",
    "diff_red_fg": "#ffd6d6",
    "diff_green_bg": "#1f3d29",
    "diff_green_fg": "#c8f7d6",
    "excluded_bg": "#4a3f1a",
    "excluded_fg": "#fff0b3",
    "manual_bg": "#1b3554",
    "manual_fg": "#c9e4ff",
    "scroll_thumb": "#30363d",
    "scroll_hover": "#484f58",
    "selection": "#1f6feb",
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

# Ordre volontairement du plus spécifique au plus générique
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


def apply_windows_dark_titlebar(root: tk.Tk) -> None:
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


class RoundedButton(tk.Canvas):
    def __init__(
        self,
        parent,
        text: str,
        command,
        primary: bool = False,
        danger: bool = False,
        radius: int = 8,
        bg_parent: str | None = None,
    ):
        if primary:
            self.bg_normal = THEME["accent"]
            self.bg_hover = THEME["accent_hover"]
            self.fg = "#ffffff"
            self.outline = THEME["accent_border"]
            font_weight = "bold"
        elif danger:
            self.bg_normal = THEME["danger_bg"]
            self.bg_hover = THEME["danger_hover"]
            self.fg = THEME["danger_fg"]
            self.outline = THEME["danger_border"]
            font_weight = "normal"
        else:
            self.bg_normal = THEME["btn_bg"]
            self.bg_hover = THEME["btn_hover"]
            self.fg = THEME["text"]
            self.outline = THEME["border"]
            font_weight = "normal"

        self.text = text
        self.command = command
        self.radius = radius
        self.font = ("Segoe UI", 9, font_weight)
        self._hover = False
        self._active_toggle = False

        measure_font = tkinter.font.Font(family="Segoe UI", size=9, weight=font_weight)
        w = measure_font.measure(text) + 28
        h = 32

        super().__init__(
            parent,
            width=w,
            height=h,
            bg=bg_parent or THEME["bg"],
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self._draw()
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_click)

    def set_active_toggle(self, active: bool) -> None:
        self._active_toggle = active
        self._draw()

    def _draw(self) -> None:
        self.delete("all")
        w = int(self["width"])
        h = int(self["height"])
        if self._active_toggle:
            fill = THEME["active_bg"] if not self._hover else "#274c7a"
            outline = THEME["active_border"]
            fg = "#ffffff"
        else:
            fill = self.bg_hover if self._hover else self.bg_normal
            outline = self.outline
            fg = self.fg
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
        self.create_text(w / 2, h / 2, text=self.text, fill=fg, font=self.font)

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
    def __init__(self, parent, height: int = 15, readonly: bool = False, on_scroll=None):
        super().__init__(
            parent,
            bg=THEME["panel"],
            highlightthickness=1,
            highlightbackground=THEME["border"],
            highlightcolor="#58a6ff",
        )
        self.on_scroll = on_scroll
        mono = "Cascadia Mono" if "Cascadia Mono" in tkinter.font.families() else "Consolas"

        self.text = tk.Text(
            self,
            height=height,
            wrap=tk.WORD,
            bg=THEME["panel"],
            fg=THEME["text"],
            insertbackground=THEME["text"],
            selectbackground=THEME["selection"],
            selectforeground="#ffffff",
            relief="flat",
            bd=0,
            padx=12,
            pady=10,
            font=(mono, 10),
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
            self,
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
        self.scrollbar.bind("<Configure>", lambda _e: self._redraw_thumb())
        self.scrollbar.bind("<Motion>", self._on_sb_motion)
        self.scrollbar.bind("<Leave>", self._on_sb_leave)
        self.scrollbar.bind("<Button-1>", self._on_sb_press)
        self.scrollbar.bind("<B1-Motion>", self._on_sb_drag)
        self.scrollbar.bind("<ButtonRelease-1>", self._on_sb_release)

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
        draw_rounded_rect(self.scrollbar, 2, y1, 10, y2, 4, fill=color, outline="")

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
        root.title("Anon / De-anon LLM — RAM only")
        root.geometry("1120x740")
        root.minsize(820, 520)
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
        self._last_input_hl: list[str] = []
        self._last_output_hl: list[str] = []
        self._last_input_tag = "diff_red"
        self._last_output_tag = "diff_green"
        self._syncing = False
        self._excl_win: tk.Toplevel | None = None
        self._press_idx: str | None = None

        header = tk.Frame(root, bg=THEME["bg"])
        header.pack(fill="x", padx=14, pady=(12, 6))
        tk.Label(
            header,
            text="ENTRÉE",
            bg=THEME["bg"],
            fg=THEME["muted"],
            font=("Segoe UI", 8, "bold"),
        ).pack(side="left")
        tk.Label(
            header,
            text="Clic rouge/jaune = exclure/réintégrer  •  Clic bleu = annuler manuel  •  Sélection + Manuel",
            bg=THEME["bg"],
            fg=THEME["muted"],
            font=("Segoe UI", 8),
        ).pack(side="left", padx=(10, 0))

        self.excl_badge_var = tk.StringVar(value="Exclusions : 0")
        self.excl_badge = tk.Label(
            header,
            textvariable=self.excl_badge_var,
            bg=THEME["panel"],
            fg=THEME["muted"],
            font=("Segoe UI", 8),
            padx=8,
            pady=2,
            cursor="hand2",
        )
        self.excl_badge.pack(side="right")
        self.excl_badge.bind("<Button-1>", lambda _e: self.open_exclusions_window())

        self.input_panel = DarkTextPanel(
            root,
            height=15,
            readonly=False,
            on_scroll=lambda first, _last: self._on_panel_scroll("input", first),
        )
        self.input_panel.pack(fill="both", expand=True, padx=14)
        self.input_panel.text.bind("<ButtonPress-1>", self._on_input_press, add="+")
        self.input_panel.text.bind("<ButtonRelease-1>", self._on_input_release, add="+")

        bar = tk.Frame(root, bg=THEME["bg"])
        bar.pack(fill="x", padx=14, pady=10)

        RoundedButton(bar, "Manuel", self.do_manual_anon).pack(side="left", padx=(0, 8))

        self.sync_btn = RoundedButton(bar, "Scroll", self.toggle_sync_scroll)
        self.sync_btn.set_active_toggle(self.sync_scroll)
        self.sync_btn.pack(side="left", padx=(0, 8))

        self.diff_btn = RoundedButton(bar, "Diff", self.toggle_diff)
        self.diff_btn.set_active_toggle(self.show_diff)
        self.diff_btn.pack(side="left")

        RoundedButton(bar, "Anonymiser  →", self.do_anon, primary=True).pack(side="right")
        RoundedButton(bar, "←  Désanonymiser", self.do_deanon).pack(side="right", padx=(0, 8))
        RoundedButton(bar, "Reset RAM", self.reset_map, danger=True).pack(side="right", padx=(0, 8))

        self.status_var = tk.StringVar(value="0 variables en mémoire")
        tk.Label(
            bar,
            textvariable=self.status_var,
            bg=THEME["bg"],
            fg=THEME["muted"],
            font=("Segoe UI", 9),
        ).pack(side="right", padx=(0, 14))

        out_header = tk.Frame(root, bg=THEME["bg"])
        out_header.pack(fill="x", padx=14, pady=(0, 6))
        tk.Label(
            out_header,
            text="SORTIE",
            bg=THEME["bg"],
            fg=THEME["muted"],
            font=("Segoe UI", 8, "bold"),
        ).pack(side="left")

        self.output_panel = DarkTextPanel(
            root,
            height=15,
            readonly=True,
            on_scroll=lambda first, _last: self._on_panel_scroll("output", first),
        )
        self.output_panel.pack(fill="both", expand=True, padx=14, pady=(0, 14))

        self.copy_btn = RoundedButton(
            self.output_panel,
            "Copier sortie",
            self.copy_output,
            bg_parent=THEME["panel"],
        )
        self.copy_btn.place(relx=1.0, rely=1.0, anchor="se", x=-20, y=-12)

    def _refresh_excl_badge(self) -> None:
        n = len(self.session_allowlist)
        self.excl_badge_var.set(f"Exclusions : {n}")
        self.excl_badge.configure(fg=THEME["excluded_fg"] if n else THEME["muted"])

    def do_manual_anon(self) -> None:
        sel = self.input_panel.get_selection_indices()
        if not sel:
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

        # 1. Clic sur un surlignage manuel (bleu) -> annulation du masquage manuel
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

        # 2. Clic sur un span rouge / jaune -> toggle exclusion de session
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
        win.title("Exclusions de session (RAM)")
        win.geometry("420x320")
        win.configure(bg=THEME["bg"])
        apply_windows_dark_titlebar(win)

        listbox = tk.Listbox(
            win,
            bg=THEME["panel"],
            fg=THEME["text"],
            selectbackground=THEME["selection"],
            relief="flat",
            font=("Consolas", 10),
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

        btn_row = tk.Frame(win, bg=THEME["bg"])
        btn_row.pack(fill="x", padx=12, pady=(0, 12))
        RoundedButton(btn_row, "Réintégrer sélection", _remove_selected).pack(side="left")
        RoundedButton(btn_row, "Fermer", win.destroy).pack(side="right")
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
        self.status_var.set(f"{n} {label} en mémoire")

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

        # Ignore les motifs juste après "from " ou "import "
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

            # Remplacements manuels en priorité (uniquement dans la sortie)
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
            self.output_panel.set_text(out_text)
            self._last_input_hl = list(dict.fromkeys(used_origs))
            self._last_input_tag = "diff_red"
            self._last_output_hl = list(dict.fromkeys(used_tokens))
            self._last_output_tag = "diff_green"
            self._apply_highlights()
            self._update_status()

            def _restore_scroll() -> None:
                self._syncing = True
                try:
                    self.input_panel.set_view_fraction(in_first)
                    self.output_panel.set_view_fraction(out_first)
                finally:
                    self._syncing = False

            self.root.after_idle(_restore_scroll)
        except Exception as exc:
            self.status_var.set(f"erreur: {exc}")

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
        self.output_panel.set_text(out_text)
        self._last_input_hl = list(dict.fromkeys(matched_tokens))
        self._last_input_tag = "diff_red"
        self._last_output_hl = list(dict.fromkeys(restored_values))
        self._last_output_tag = "diff_green"
        self._apply_highlights()
        self._update_status()

    def copy_output(self) -> None:
        out = self.output_panel.get_text().rstrip("\n")
        if out:
            self.root.clipboard_clear()
            self.root.clipboard_append(out)

    def reset_map(self) -> None:
        self.to_token.clear()
        self.to_orig.clear()
        self.manual_items.clear()
        self.manual_tokens.clear()
        self.counters.clear()
        self.session_allowlist.clear()
        self._refresh_excl_badge()
        self._refresh_excl_window()
        self._last_input_hl.clear()
        self._last_output_hl.clear()
        self.input_panel.clear_highlights()
        self.output_panel.clear_highlights()
        self._update_status()


if __name__ == "__main__":
    root = tk.Tk()
    AnonymizerApp(root)
    root.mainloop()
