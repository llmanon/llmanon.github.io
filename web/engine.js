(function (root, factory) {
  "use strict";
  const api = factory();
  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  } else {
    root.LLManonEngine = api;
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  const PUBLIC_DOMAIN_ALLOWLIST = new Set([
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
  ]);

  const TECH_FILENAME_ALLOWLIST = new Set([
    "config.json",
    "auth.json",
    "settings.json",
    "dockercfg",
    "config.yaml",
    "config.yml",
    "values.yaml",
  ]);

  const PYTHON_ATTR_ALLOWLIST = new Set([
    "path.home",
    "os.path",
  ]);

  const PYTHON_MOD_PREFIXES = [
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
  ];

  const FILE_EXTENSIONS_IGNORE = new Set([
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
  ]);

  const CODE_ATTR_IGNORE = new Set([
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
  ]);

  const REAL_TLDS = new Set([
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
  ]);

  const PARTIAL_DOMAIN_KEEP_LABELS = 2;
  const MANUAL_TOKEN_LABEL = "MASKED";

  const SECRET_KEYS =
    "client[_-]?secret|aws[_-]?secret[_-]?access[_-]?key|" +
    "access[_-]?key|secret[_-]?key|api[_-]?key|secret|password|passwd|" +
    "pwd|credentials?|auth[_-]?token|access[_-]?token|refresh[_-]?token|token";

  const PYTHON_TYPE_NAMES = [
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
  ];

  // Ordered identically to src/llmanon.py: from most specific to most generic
  const RULES = [
    {
      label: "PRIVATE_KEY",
      pattern: /-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----/g,
      mode: null,
    },
    {
      label: "CREDENTIAL_URI",
      pattern: /\b([a-zA-Z][a-zA-Z0-9+.-]*:\/\/)([^/\s"']+):([^\s"']+)@([A-Za-z0-9.-]+)(?=[:/?#\s"']|$)/g,
      mode: "uri_creds",
    },
    {
      label: "URL",
      pattern: /\b(https?:\/\/)([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+)(?=[:/?#\s"']|$)/g,
      mode: "url_host",
    },
    {
      label: "ACCESS_KEY",
      pattern:
        /\b(?:AKIA|ASIA|A3T|AGPA|AIDA|AROA|AIPA|ANPA|ANVA|MSKA)[A-Z0-9]{16,20}\b|\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36,}\b|\bgithub_pat_[A-Za-z0-9_]{22,}\b|\bglpat-[A-Za-z0-9\-_]{20,}\b/g,
      mode: null,
    },
    {
      label: "TOKEN",
      pattern:
        /\bauthorization\s*:\s*bearer\s+([A-Za-z0-9\-._~+/]+=*)|\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b/gi,
      mode: "bearer_group",
    },
    {
      label: "SECRET",
      pattern: new RegExp(
        "[A-Z0-9_]*(?:" +
          SECRET_KEYS +
          ")\\s*(?::=|=(?!=)|:(?!\\s*(?:" +
          PYTHON_TYPE_NAMES.join("|") +
          ")\\b))\\s*(\"([^\"]+)\"|'([^']+)'|([^\\s#;,}\\]]+))",
        "gi"
      ),
      mode: "kv_value_quoted",
    },
    {
      label: "ROBOT_USER",
      pattern: /\brobot[$_-][A-Za-z0-9._-]+\b/g,
      mode: null,
    },
    {
      label: "IPV6",
      pattern:
        /::ffff(?::0{1,4})?:(?:(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\.){3}(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\b|\b(?:[0-9a-fA-F]{1,4}:){7}[0-9a-fA-F]{1,4}\b|\b(?:[0-9a-fA-F]{1,4}:){1,6}:[0-9a-fA-F]{1,4}\b|\b[0-9a-fA-F]{1,4}::(?:[0-9a-fA-F]{1,4}:){0,5}[0-9a-fA-F]{1,4}\b|\b(?:[0-9a-fA-F]{1,4}:){1,7}:\b/g,
      mode: null,
    },
    {
      label: "IPV4",
      pattern: /\b(?:(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\.){3}(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\b/g,
      mode: null,
    },
    {
      label: "EMAIL",
      pattern: /\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,24}\b/g,
      mode: null,
    },
    {
      label: "DOMAIN",
      pattern:
        /(?<![A-Za-z0-9._%+\-@/])\b(?!(?:[0-9]{1,3}\.){3}[0-9]{1,3}\b)(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,24}\b/g,
      mode: "domain_filter",
    },
  ];

  function escapeRegex(value) {
    return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  }

  function uniqueOrder(list) {
    const seen = new Set();
    const out = [];
    for (let i = 0; i < list.length; i += 1) {
      const item = list[i];
      if (!seen.has(item)) {
        seen.add(item);
        out.push(item);
      }
    }
    return out;
  }

  function stripOuterChars(str, charSet) {
    let start = 0;
    let end = str.length;
    while (start < end && charSet.indexOf(str[start]) !== -1) {
      start += 1;
    }
    while (end > start && charSet.indexOf(str[end - 1]) !== -1) {
      end -= 1;
    }
    return str.slice(start, end);
  }

  class AnonymizerEngine {
    constructor() {
      this.toToken = new Map();
      this.toOrig = new Map();
      this.manualItems = new Map();
      this.manualTokens = new Set();
      this.counters = new Map();
      this.sessionAllowlist = new Set();
    }

    reset() {
      this.toToken.clear();
      this.toOrig.clear();
      this.manualItems.clear();
      this.manualTokens.clear();
      this.counters.clear();
      this.sessionAllowlist.clear();
    }

    getStats() {
      return {
        variableCount: this.toOrig.size,
        exclusionCount: this.sessionAllowlist.size,
        manualCount: this.manualItems.size,
      };
    }

    getTokenBreakdown() {
      const counts = new Map();
      for (const tok of this.toOrig.keys()) {
        const match = /^@@([A-Z0-9_]+)_\d+@@$/.exec(tok);
        const label = match ? match[1] : "OTHER";
        counts.set(label, (counts.get(label) || 0) + 1);
      }
      return Array.from(counts.entries()).sort((a, b) => {
        if (b[1] !== a[1]) {
          return b[1] - a[1];
        }
        return a[0].localeCompare(b[0]);
      });
    }

    getExclusions() {
      return Array.from(this.sessionAllowlist).sort();
    }

    getManualOrigs() {
      return Array.from(this.manualItems.keys());
    }

    getManualTokens() {
      return Array.from(this.manualTokens);
    }

    _getToken(label, value, usedTokens, usedOrigs) {
      let tok;
      if (this.toToken.has(value)) {
        tok = this.toToken.get(value);
      } else {
        const next = (this.counters.get(label) || 0) + 1;
        this.counters.set(label, next);
        tok = "@@" + label + "_" + next + "@@";
        this.toToken.set(value, tok);
        this.toOrig.set(tok, value);
      }
      if (usedTokens) {
        usedTokens.push(tok);
      }
      if (usedOrigs) {
        usedOrigs.push(value);
      }
      return tok;
    }

    addManual(rawValue) {
      const val = (rawValue || "").trim();
      if (!val) {
        return null;
      }
      const tok = this._getToken(MANUAL_TOKEN_LABEL, val, null, null);
      this.manualItems.set(val, tok);
      this.manualTokens.add(tok);
      this.sessionAllowlist.delete(val.toLowerCase());
      return tok;
    }

    removeManual(orig) {
      if (!this.manualItems.has(orig)) {
        return false;
      }
      const tok = this.manualItems.get(orig);
      this.manualItems.delete(orig);
      if (tok) {
        this.manualTokens.delete(tok);
        this.toOrig.delete(tok);
        if (this.toToken.get(orig) === tok) {
          this.toToken.delete(orig);
        }
      }
      return true;
    }

    toggleExclusion(value) {
      const key = (value || "").toLowerCase();
      if (!key) {
        return false;
      }
      if (this.sessionAllowlist.has(key)) {
        this.sessionAllowlist.delete(key);
        return false;
      }
      this.sessionAllowlist.add(key);
      return true;
    }

    removeExclusion(value) {
      if (!value) {
        return;
      }
      this.sessionAllowlist.delete(value.toLowerCase());
    }

    clearExclusions() {
      this.sessionAllowlist.clear();
    }

    _isCodeOrFileNoise(domain, contextBefore) {
      const d = domain.toLowerCase().replace(/\.+$/, "");
      if (d.startsWith("@@") && d.endsWith("@@")) {
        return true;
      }
      if (this.sessionAllowlist.has(d)) {
        return true;
      }
      if (TECH_FILENAME_ALLOWLIST.has(d) || PYTHON_ATTR_ALLOWLIST.has(d)) {
        return true;
      }
      for (let i = 0; i < PYTHON_MOD_PREFIXES.length; i += 1) {
        if (d.startsWith(PYTHON_MOD_PREFIXES[i])) {
          return true;
        }
      }

      const ctxTail = (contextBefore || "").replace(/[ \t]+$/, "");
      if (ctxTail.endsWith("from") || ctxTail.endsWith("import")) {
        return true;
      }

      const dotIdx = d.lastIndexOf(".");
      if (dotIdx !== -1) {
        const left = d.slice(0, dotIdx);
        const ext = d.slice(dotIdx + 1);
        if (FILE_EXTENSIONS_IGNORE.has(ext)) {
          return true;
        }
        if (CODE_ATTR_IGNORE.has(ext)) {
          return true;
        }
        if (!REAL_TLDS.has(ext)) {
          return true;
        }
        if (left.indexOf("_") !== -1 && !REAL_TLDS.has(ext)) {
          return true;
        }
      }
      return false;
    }

    _isPublicAllowedDomain(domain) {
      const d = domain.toLowerCase().replace(/\.+$/, "");
      if (PUBLIC_DOMAIN_ALLOWLIST.has(d) || this.sessionAllowlist.has(d)) {
        return true;
      }
      for (const allowed of PUBLIC_DOMAIN_ALLOWLIST) {
        if (d.endsWith("." + allowed)) {
          return true;
        }
      }
      return false;
    }

    _anonymizeDomain(domain, usedTokens, usedOrigs, allowPartial, contextBefore) {
      if (this._isCodeOrFileNoise(domain, contextBefore) || this._isPublicAllowedDomain(domain)) {
        return domain;
      }

      const parts = domain.split(".");
      const keep = allowPartial ? PARTIAL_DOMAIN_KEEP_LABELS : 0;
      if (keep > 0 && parts.length > keep) {
        const prefix = parts.slice(0, keep).join(".");
        const suffix = parts.slice(keep).join(".");
        const tokSuffix = this._getToken("DOMAIN_SUFFIX", suffix, usedTokens, usedOrigs);
        usedOrigs.push(domain);
        return prefix + "." + tokSuffix;
      }

      return this._getToken("DOMAIN", domain, usedTokens, usedOrigs);
    }

    anonymize(sourceText) {
      let text = String(sourceText || "");
      const usedTokens = [];
      const usedOrigs = [];
      const protectedPairs = [];
      let protCounter = 0;

      const protectTokens = (src) =>
        src.replace(/@@[A-Za-z0-9_]+@@/g, (tok) => {
          const ph = "__KEEP_PROT_" + protCounter + "__";
          protCounter += 1;
          protectedPairs.push([ph, tok]);
          return ph;
        });

      text = protectTokens(text);

      // Apply manual replacements first
      const manualEntries = Array.from(this.manualItems.entries()).sort(
        (a, b) => b[0].length - a[0].length
      );
      for (let i = 0; i < manualEntries.length; i += 1) {
        const orig = manualEntries[i][0];
        const tok = manualEntries[i][1];
        if (orig && text.indexOf(orig) !== -1) {
          const ph = "__KEEP_PROT_" + protCounter + "__";
          protCounter += 1;
          protectedPairs.push([ph, tok]);
          text = text.split(orig).join(ph);
          usedTokens.push(tok);
          usedOrigs.push(orig);
        }
      }

      for (let r = 0; r < RULES.length; r += 1) {
        const rule = RULES[r];
        rule.pattern.lastIndex = 0;

        text = text.replace(rule.pattern, (...args) => {
          const full = args[0];
          const offset = args[args.length - 2];
          const fullStr = args[args.length - 1];

          if (full.indexOf("__KEEP_PROT_") !== -1) {
            return full;
          }
          if (this.sessionAllowlist.has(full.toLowerCase())) {
            return full;
          }

          if (rule.mode === "uri_creds") {
            const scheme = args[1];
            const user = args[2];
            const pwdPart = args[3];
            const host = args[4];

            const tokUser = this.sessionAllowlist.has(user.toLowerCase())
              ? user
              : this._getToken("CRED_USER", user, usedTokens, usedOrigs);
            const tokPwd = this.sessionAllowlist.has(pwdPart.toLowerCase())
              ? pwdPart
              : this._getToken("PASSWORD", pwdPart, usedTokens, usedOrigs);
            const tokHost = this.sessionAllowlist.has(host.toLowerCase())
              ? host
              : this._getToken("HOST", host, usedTokens, usedOrigs);

            return protectTokens(scheme + tokUser + ":" + tokPwd + "@" + tokHost);
          }

          if (rule.mode === "url_host") {
            const scheme = args[1];
            const host = args[2];
            if (this.sessionAllowlist.has(host.toLowerCase()) || this._isPublicAllowedDomain(host)) {
              return full;
            }
            const tokHost = this._getToken("HOST", host, usedTokens, usedOrigs);
            return protectTokens(scheme + tokHost);
          }

          if (rule.mode === "kv_value_quoted") {
            const wrapped = args[1];
            const doubleQuoted = args[2];
            const singleQuoted = args[3];
            const bareVal = args[4];

            let val = null;
            let start = -1;
            let end = -1;

            if (doubleQuoted !== undefined) {
              val = doubleQuoted;
              start = full.length - wrapped.length + 1;
              end = full.length - 1;
            } else if (singleQuoted !== undefined) {
              val = singleQuoted;
              start = full.length - wrapped.length + 1;
              end = full.length - 1;
            } else if (bareVal !== undefined) {
              val = bareVal;
              start = full.length - bareVal.length;
              end = full.length;
            }

            if (!val || val.indexOf("__KEEP_PROT_") !== -1) {
              return full;
            }
            if (this.sessionAllowlist.has(val.toLowerCase())) {
              return full;
            }
            const tokVal = this._getToken(rule.label, val, usedTokens, usedOrigs);
            return protectTokens(full.slice(0, start) + tokVal + full.slice(end));
          }

          if (rule.mode === "bearer_group" && args[1] !== undefined) {
            const val = args[1];
            if (!val || val.indexOf("__KEEP_PROT_") !== -1) {
              return full;
            }
            if (this.sessionAllowlist.has(val.toLowerCase())) {
              return full;
            }
            const tokVal = this._getToken(rule.label, val, usedTokens, usedOrigs);
            const start = full.length - val.length;
            return protectTokens(full.slice(0, start) + tokVal);
          }

          if (rule.mode === "domain_filter") {
            const ctxStart = Math.max(0, offset - 16);
            const contextBefore = fullStr.slice(ctxStart, offset);
            return protectTokens(
              this._anonymizeDomain(full, usedTokens, usedOrigs, true, contextBefore)
            );
          }

          return protectTokens(this._getToken(rule.label, full, usedTokens, usedOrigs));
        });
      }

      for (let i = protectedPairs.length - 1; i >= 0; i -= 1) {
        const ph = protectedPairs[i][0];
        const tok = protectedPairs[i][1];
        text = text.split(ph).join(tok);
      }

      return {
        output: text,
        usedTokens: uniqueOrder(usedTokens),
        usedOrigs: uniqueOrder(usedOrigs),
      };
    }

    deanonymize(sourceText) {
      let text = String(sourceText || "");
      const matchedTokens = [];
      const restoredValues = [];
      const lookup = new Map();
      const patterns = [];

      const tokensSorted = Array.from(this.toOrig.keys()).sort((a, b) => b.length - a.length);
      for (let i = 0; i < tokensSorted.length; i += 1) {
        const token = tokensSorted[i];
        const orig = this.toOrig.get(token);
        const escaped = escapeRegex(token);
        patterns.push("(?:\\*\\*|`)?" + escaped + "(?:\\*\\*|`)?");
        lookup.set(token, orig);
      }

      const strippedMap = new Map();
      for (const [token, orig] of this.toOrig.entries()) {
        const bare = stripOuterChars(token, "@_");
        if (bare && bare !== token && bare.length >= 6) {
          strippedMap.set(bare, orig);
        }
      }

      const bareSorted = Array.from(strippedMap.keys()).sort((a, b) => b.length - a.length);
      for (let i = 0; i < bareSorted.length; i += 1) {
        const bare = bareSorted[i];
        const orig = strippedMap.get(bare);
        const escapedBare = escapeRegex(bare);
        patterns.push("(?:\\*\\*|`)?__" + escapedBare + "__(?:\\*\\*|`)?");
        patterns.push("(?<![A-Za-z0-9_@])" + escapedBare + "(?![A-Za-z0-9_@])");
        lookup.set("__" + bare + "__", orig);
        lookup.set(bare, orig);
      }

      if (patterns.length > 0) {
        const combined = new RegExp(
          patterns.map((p) => "(?:" + p + ")").join("|"),
          "g"
        );
        text = text.replace(combined, (raw) => {
          const cleaned = stripOuterChars(raw, "*`");
          matchedTokens.push(raw);
          const orig = lookup.has(cleaned)
            ? lookup.get(cleaned)
            : this.toOrig.has(cleaned)
              ? this.toOrig.get(cleaned)
              : raw;
          restoredValues.push(orig);
          return orig;
        });
      }

      return {
        output: text,
        matchedTokens: uniqueOrder(matchedTokens),
        restoredValues: uniqueOrder(restoredValues),
      };
    }
  }

  return {
    AnonymizerEngine,
    PUBLIC_DOMAIN_ALLOWLIST,
    TECH_FILENAME_ALLOWLIST,
    PYTHON_ATTR_ALLOWLIST,
    PYTHON_MOD_PREFIXES,
    FILE_EXTENSIONS_IGNORE,
    CODE_ATTR_IGNORE,
    REAL_TLDS,
    PARTIAL_DOMAIN_KEEP_LABELS,
    MANUAL_TOKEN_LABEL,
  };
});
