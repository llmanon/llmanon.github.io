# Architecture Decision Records (ADR) — `llmanon`

Journal des décisions structurantes prises et maintenues à chaque étape validée.

---

## ADR-001 — Gouvernance DevOps/IaC incrémentale et mémoire persistante
- **Date** : 2026-12-30
- **Étape** : 1
- **Statut** : Acceptée
- **Contexte** : Le projet évolue d'un script local (`src/llmanon.py`) vers une double distribution (console web GitHub Pages + pack hors-ligne automatisé) gérée par workflows IaC.
- **Décision** :
  - Maintenir trois fichiers de gouvernance à la racine et sous `.antigravity/` : `AGENTS.md`, `.antigravity/config.json` et `.antigravity/DECISIONS.md`.
  - Avancer strictement par étapes validées (Étape 1 → Étape 2 → Étape 3), sans modifier de fichiers hors périmètre de l'étape courante.
- **Conséquences** : Traçabilité complète des choix de sécurité et reprise de contexte fiable pour tout agent ou contributeur.

---

## ADR-002 — Garantie stricte RAM-only et politique Zéro-fuite côté web
- **Date** : 2026-12-30
- **Étape** : 1
- **Statut** : Acceptée
- **Contexte** : L'outil traite des extraits sensibles (secrets, DSN, clés, IP, domaines) avant envoi à un LLM. Toute persistance navigateur ou requête réseau compromettrait la promesse de confidentialité.
- **Décision** :
  - Interdire toute API de stockage navigateur (`localStorage`, `sessionStorage`, `IndexedDB`, cookies, Cache API) et toute API réseau (`fetch`, `XMLHttpRequest`, `sendBeacon`, `WebSocket`, `EventSource`).
  - Appliquer une `Content-Security-Policy` stricte sans `'unsafe-inline'` : `default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'`.
  - Ne charger aucune police, icône ou bibliothèque depuis un CDN externe ; zéro tracker.
  - Garantir que `F5` et `Reset RAM` vident intégralement l'état en mémoire vive.
  - Vérifier ces contraintes automatiquement en CI dès l'Étape 3.
- **Conséquences** : Zéro dépendance front-end runtime, surface d'attaque minimale, auditabilité immédiate par lecture du code et par tests automatisés.

---

## ADR-003 — Parité du moteur de règles et préservation de l'existant
- **Date** : 2026-12-30
- **Étape** : 1 (mis à jour à l'Étape 2)
- **Statut** : Acceptée
- **Contexte** : `src/llmanon.py` définit l'ordre des règles (`PRIVATE_KEY`, `CREDENTIAL_URI`, `URL`, `ACCESS_KEY`, `TOKEN`, `SECRET`, `ROBOT_USER`, `IPV6`, `IPV4`, `EMAIL`, `DOMAIN`), les allowlists, le masquage partiel de domaine (`PARTIAL_DOMAIN_KEEP_LABELS = 2`), le format de jetons (`@@TYPE_N@@`, `@@MASKED_N@@`) et la désanonymisation tolérante.
- **Décision** :
  - Conserver `src/llmanon.py`, `src/preview.jpg` et `src/README.md` intacts et fonctionnels.
  - Aligner le moteur JavaScript (`web/engine.js`) sur la sémantique et le format de jetons de `src/llmanon.py` (`@@TYPE_N@@`, `@@MASKED_N@@`).
  - Interdire toute donnée client ou secret réel dans le dépôt et dans les jeux de tests (données RFC/synthétiques uniquement).
- **Conséquences** : Un texte anonymisé sur la console web ou via `src/llmanon.py` produit un format homogène, prévisible et réversible de façon cohérente.

---

## ADR-004 — Double distribution GitHub Pages + Pack hors-ligne (IaC)
- **Date** : 2026-12-30
- **Étape** : 1 (implémentation Pages à l'Étape 2, CI/Release à l'Étape 3)
- **Statut** : Acceptée
- **Contexte** : Certains environnements exigent un accès web rapide sans installation (GitHub Pages) tandis que d'autres environnements isolés (air-gapped / poste durci) nécessitent une archive hors-ligne autonome avec `src/llmanon.py` et la console statique.
- **Décision** :
  - Publier `web/` via `.github/workflows/pages.yml` (Étape 2), avec un lien direct vers les GitHub Releases pour le pack hors-ligne.
  - Construire le pack hors-ligne via `scripts/build_offline_bundle.py` et le publier via `.github/workflows/release.yml`, contrôlé par `.github/workflows/ci.yml` et `tests/test_rules.py` (Étape 3).
- **Conséquences** : Chaîne de livraison reproductible, versionnée et vérifiable de bout en bout.

---

## ADR-005 — Séparation `src/` / `web/` et architecture de la console statique
- **Date** : 2026-12-30
- **Étape** : 2
- **Statut** : Acceptée
- **Contexte** : L'application desktop Python (`src/llmanon.py`, `src/preview.jpg`, `src/README.md`) a été isolée sous `src/` pour séparer clairement la distribution desktop de la console web statique (`web/`).
- **Décision** :
  - Maintenir un `README.md` court à la racine pointant vers `src/`, `web/` et les GitHub Releases.
  - Structurer `web/` sans bundler ni dépendance externe : `index.html`, `styles.css`, `engine.js` (moteur pur réutilisable en navigateur et en Node pour les tests), `app.js` (UI RAM-only avec purge `Reset RAM` + `pagehide`), `favicon.svg`.
  - Rendre les surlignages ENTRÉE via un miroir synchronisé sous le `<textarea>` (zéro style inline, zéro script inline) permettant à la fois l'édition native, la sélection pour `Manuel` et le clic direct rouge/jaune/bleu comme dans `src/llmanon.py`.
- **Conséquences** : La console fonctionne directement sur GitHub Pages et en ouverture locale (`file://` ou pack hors-ligne) avec une conformité CSP totale.

---

## ADR-006 — Packaging hors-ligne déterministe, tests headless et CI sans action tierce
- **Date** : 2026-12-30
- **Étape** : 3
- **Statut** : Acceptée
- **Contexte** : Le pack hors-ligne doit être vérifiable par empreinte SHA-256, conserver la CSP stricte (`script-src 'self'`, `style-src 'self'` sans inline), et la chaîne CI/Release doit minimiser sa surface supply-chain.
- **Décision** :
  - `scripts/build_offline_bundle.py` (bibliothèque standard uniquement) produit un `.zip` déterministe (horodatage fixe, entrées triées) contenant `web/`, `src/`, `README_OFFLINE.md` et `MANIFEST.json` (empreintes par fichier) + un fichier `.zip.sha256`. Les fichiers `web/` restent séparés dans l'archive pour préserver la CSP stricte sans `'unsafe-inline'`.
  - `tests/test_rules.py` exécute `src/llmanon.py` en mode headless (`unittest`, zéro dépendance externe, 100 % données synthétiques/RFC), vérifie la parité avec `web/engine.js` via Node, audite les invariants RAM-only/CSP et vérifie le déterminisme du bundle.
  - `.github/workflows/ci.yml` et `.github/workflows/release.yml` n'utilisent que des actions officielles `actions/*` et la CLI GitHub `gh` préinstallée, avec permissions minimales explicites.
- **Conséquences** : Builds reproductibles, audits exécutés à chaque PR/push/release, et aucune dépendance CI tierce non contrôlée.

---

## ADR-007 — Migration vers l'organisation GitHub `llmanon/llmanon.github.io`
- **Date** : 2026-12-30
- **Statut** : Acceptée
- **Contexte** : L'URL GitHub Pages souhaitée est `https://llmanon.github.io/` sans nom d'utilisateur personnel, tout en restant 100 % gratuit et 100 % GitHub, avec source unique de vérité (monorepo).
- **Décision** :
  - Transférer le monorepo vers l'organisation GitHub `llmanon` et renommer le dépôt en `llmanon.github.io`.
  - Mettre à jour le remote Git, le lien GitHub Releases de `web/index.html`, `README.md`, `tests/test_rules.py` et les fichiers de gouvernance.
- **Conséquences** : Console web servie à la racine `https://llmanon.github.io/`, Releases centralisées sur `github.com/llmanon/llmanon.github.io/releases`.

---

## ADR-008 — Pack hors-ligne ergonomique (`llmanon-offline.zip` + lanceurs + `SHA256SUMS`)
- **Date** : 2026-12-30
- **Statut** : Acceptée
- **Contexte** : L'utilisateur final qui télécharge le pack hors-ligne depuis GitHub Releases n'a pas besoin de l'arborescence brute du dépôt (`src/`, `web/`, tests, workflows), mais d'un dossier prêt à l'emploi en un clic sur Windows comme sur Linux/macOS.
- **Décision** :
  - `scripts/build_offline_bundle.py` génère dans `dist/` exactement 3 artefacts : `llmanon-offline.zip`, `llmanon.py` (copie autonome de `src/llmanon.py`) et `SHA256SUMS` couvrant ces deux fichiers.
  - `llmanon-offline.zip` contient exclusivement `llmanon/` avec 4 fichiers : `llmanon.py`, `Lancer_llmanon.bat` (détection `pythonw`/`pyw`/`python`, proposition interactive `winget` Python 3.12 ou guide manuel), `lancer_llmanon.sh` (exécutable `0755`, vérification `python3` + `tkinter`, proposition interactive `apt-get`/`dnf`/`pacman`/`brew` ou guide manuel) et `README.txt` court en français.
  - `.github/workflows/release.yml` publie uniquement `llmanon-offline.zip`, `llmanon.py` et `SHA256SUMS` sur les tags `v*.*.*`.
- **Conséquences** : Expérience utilisateur immédiate (double-clic Windows / script prêt Linux-macOS), vérification SHA-256 standard et archive minimale déterministe.
