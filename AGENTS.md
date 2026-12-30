# AGENTS.md — Gouvernance & Mémoire Projet `llmanon`

Dépôt : `github.com/llmanon/llmanon.github.io`  
Objectif : structurer et maintenir la console web **RAM-only** (GitHub Pages) et le **pack hors-ligne** autour de `src/llmanon.py`, en mode **100 % DevOps / IaC**, étape par étape.

---

## 1. Règles non négociables (Invariants)

1. **Mémoire & gouvernance à jour** : maintenir `AGENTS.md`, `.antigravity/config.json` et `.antigravity/DECISIONS.md` à chaque étape validée.
2. **Compatibilité existante préservée** : garder `src/llmanon.py` et `src/preview.jpg` pleinement fonctionnels sans régression.
3. **RAM-only strict (web & desktop)** :
   - Aucune persistance disque ou navigateur : interdiction stricte de `localStorage`, `sessionStorage`, `IndexedDB`, `document.cookie`, Cache API / Service Worker persistant.
   - Aucun appel réseau sortant depuis l'application : interdiction stricte de `fetch`, `XMLHttpRequest`, `navigator.sendBeacon`, `WebSocket`, `EventSource`, ni ressources externes (CDN, polices distantes, analytics).
   - `F5` (rechargement) ou clic sur `Reset RAM` purge intégralement mappings, compteurs, exclusions de session, surlignages et champs texte.
4. **Zéro-fuite & CSP stricte** :
   - Politique CSP minimale imposée dans `web/index.html` :
     `default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'`
   - Aucun script inline, aucun style inline (`'unsafe-inline'` interdit), aucun tracker, aucune télémétrie.
5. **Zéro secret / donnée client** :
   - Aucun nom réel, domaine interne, IP réelle, identifiant ou token réel dans le dépôt, les fixtures, la documentation ou les tests.
   - Utiliser exclusivement des valeurs synthétiques ou réservées RFC (`example.com`, `exemple.fr`, `192.0.2.x`, `198.51.100.x`, `203.0.113.x`, `2001:db8::/32`, faux jetons générés).
6. **Parité du format de jetons avec `src/llmanon.py`** :
   - Jetons automatiques : `@@TYPE_N@@` (ex. `@@PRIVATE_KEY_1@@`, `@@CRED_USER_1@@`, `@@PASSWORD_1@@`, `@@HOST_1@@`, `@@ACCESS_KEY_1@@`, `@@TOKEN_1@@`, `@@SECRET_1@@`, `@@ROBOT_USER_1@@`, `@@IPV6_1@@`, `@@IPV4_1@@`, `@@EMAIL_1@@`, `@@DOMAIN_1@@`, `@@DOMAIN_SUFFIX_1@@`).
   - Jetons manuels : `@@MASKED_N@@` (`MANUAL_TOKEN_LABEL = "MASKED"`).
   - Masquage partiel des domaines : `PARTIAL_DOMAIN_KEEP_LABELS = 2` (ex. `svc.apps.@@DOMAIN_SUFFIX_1@@`).
   - Désanonymisation tolérante aux encadrements Markdown (`` `...` ``, `**...**`), `__BARE__` et formes nues (`len >= 6`).

---

## 2. Arborescence du dépôt (Étape 3 complète)

```text
.
├── .antigravity/
│   ├── config.json                  # Configuration machine de gouvernance et suivi d'étapes
│   └── DECISIONS.md                 # Journal des décisions d'architecture (ADR)
├── .github/workflows/
│   ├── ci.yml                       # Tests Python/JS + audit statique RAM-only / CSP + build check
│   ├── pages.yml                    # Déploiement GitHub Pages de web/
│   └── release.yml                  # Packaging ergonomique et publication Release (tag v*.*.*)
├── .gitignore
├── AGENTS.md                        # Ce fichier (règles et contrat opérationnel des agents)
├── README.md                        # Point d'entrée court vers src/ et web/
├── scripts/
│   └── build_offline_bundle.py      # Générateur déterministe (llmanon-offline.zip, llmanon.py, SHA256SUMS)
├── src/
│   ├── README.md                    # Documentation complète de l'application locale
│   ├── llmanon.py                   # Application desktop Python / Tkinter (source de vérité des règles)
│   └── preview.jpg                  # Aperçu visuel existant
├── tests/
│   └── test_rules.py                # Tests règles Python + parité JS + audit RAM-only/CSP + bundle
└── web/
    ├── index.html                   # Console web sombre mate épurée, CSP stricte, lien release offline
    ├── styles.css                   # Thème sombre mat sans police ni ressource externe
    ├── engine.js                    # Moteur RAM-only aligné sur src/llmanon.py
    ├── app.js                       # Contrôleur UI RAM-only (zéro inline, zéro stockage/réseau)
    └── favicon.svg                  # Icône locale servie en 'self'
```

---

## 3. Règles d'exécution pour les agents

- **Travail incrémental validé** : valider chaque jalon structurant avec l'utilisateur et maintenir les fichiers de gouvernance à jour.
- **Vérification systématique** : lancer `python -m unittest discover -s tests -p "test_*.py" -v` et vérifier `git status` après toute modification.
- **Workflows GitHub Actions (IaC)** :
  - Permissions minimales explicites (`permissions: contents: read`, élévation ciblée uniquement par job).
  - Uniquement actions officielles GitHub (`actions/*`) et CLI `gh` préinstallée, sans dépendance tierce superflue.
- **Conventions de tests & sécurité** :
  - Toute évolution d'une règle dans `src/llmanon.py` doit être synchronisée dans `web/engine.js` et couverte par `tests/test_rules.py`.
  - Tout ajout dans `web/` doit passer le contrôle statique RAM-only / CSP de `tests/test_rules.py`.

---

## 4. Suivi des étapes

| Étape | Portée | Statut |
| --- | --- | --- |
| **Étape 1** | Gouvernance & mémoire (`AGENTS.md`, `.antigravity/config.json`, `.antigravity/DECISIONS.md`), vérification `git status`, plan | Validée |
| **Étape 2** | Réorganisation `src/` + `README.md` racine, squelette `web/` (console sombre mate épurée, RAM-only, lien release offline) + `.github/workflows/pages.yml` | Validée |
| **Étape 3** | `scripts/build_offline_bundle.py`, `tests/test_rules.py`, `.github/workflows/ci.yml`, `.github/workflows/release.yml` | Terminée |
