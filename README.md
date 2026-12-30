# llmanon — Anon / De-anon LLM (RAM only)

Anonymiseur / désanonymiseur **100 % RAM-only** pour masquer secrets, tokens, DSN, IP, emails et domaines (`@@TYPE_N@@`, `@@MASKED_N@@`) avant envoi à un LLM, puis réhydrater la réponse en mémoire vive.

## Composants

- **Application locale (Python / Tkinter)** → [`src/`](src/)
  - Script autonome : [`src/llmanon.py`](src/llmanon.py)
  - Documentation & installation Windows : [`src/README.md`](src/README.md)
  - Aperçu : [`src/preview.jpg`](src/preview.jpg)
- **Console web RAM-only (GitHub Pages)** → [`web/`](web/)
  - Interface statique sombre mate, zéro dépendance externe, CSP stricte, aucun stockage navigateur ni appel réseau.
  - Accès en ligne : https://llmanon.github.io/
- **Pack hors-ligne** → [GitHub Releases](https://github.com/llmanon/llmanon.github.io/releases/latest)

## Gouvernance & garanties

Les règles d'architecture, de sécurité (RAM-only, zéro-fuite, zéro donnée client) et le journal des décisions sont maintenus dans [`AGENTS.md`](AGENTS.md), [`.antigravity/config.json`](.antigravity/config.json) et [`.antigravity/DECISIONS.md`](.antigravity/DECISIONS.md).
