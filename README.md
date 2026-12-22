================================================================================
Anon / De-anon LLM — RAM only
================================================================================

Utilitaire local en Python / Tkinter pour anonymiser les données sensibles
(secrets, tokens, DSN, IP, emails, domaines) avant envoi à un LLM, puis
réhydrater la réponse en mémoire vive (RAM uniquement, aucun fichier écrit sur
disque).


--------------------------------------------------------------------------------
1. INSTALLATION SUR UN NOUVEAU POSTE (POWERSHELL)
--------------------------------------------------------------------------------

A. Vérifier Python et Tkinter
-----------------------------
python --version
python -m tkinter

Une petite fenêtre test doit s'ouvrir. Si "python" n'est pas reconnu ou si
Tkinter manque, installez Python 3.12 via winget :

winget install -e --id Python.Python.3.12

B. Placer le script
-------------------
New-Item -ItemType Directory -Path "$env:USERPROFILE\Tools\anon-llm" -Force | Out-Null
# Copiez anon_app.py dans ce dossier

Aucune dépendance externe n'est requise (bibliothèque standard uniquement :
ctypes, re, tkinter).

C. Lancer en ligne de commande
------------------------------
python "$env:USERPROFILE\Tools\anon-llm\anon_app.py"


--------------------------------------------------------------------------------
2. CRÉER UN RACCOURCI WINDOWS
--------------------------------------------------------------------------------

Pour lancer l'application sans laisser une fenêtre PowerShell/CMD ouverte en
arrière-plan, utilisez pythonw.exe :

$target   = (Get-Command pythonw.exe -ErrorAction Stop).Source
$script   = "$env:USERPROFILE\Tools\anon-llm\anon_app.py"
$workDir  = "$env:USERPROFILE\Tools\anon-llm"
$shortcut = "$env:USERPROFILE\Desktop\Anon LLM.lnk"

$wsh = New-Object -ComObject WScript.Shell
$lnk = $wsh.CreateShortcut($shortcut)
$lnk.TargetPath       = $target
$lnk.Arguments        = "`"$script`""
$lnk.WorkingDirectory = $workDir
$lnk.WindowStyle      = 7
$lnk.Description      = "Anonymiseur / Désanonymiseur LLM (RAM only)"
$lnk.Save()


--------------------------------------------------------------------------------
3. FONCTIONNEMENT DU SCRIPT
--------------------------------------------------------------------------------

Pipeline d'anonymisation (do_anon)
----------------------------------
1. Protection des jetons existants : les motifs @@TYPE_N@@ déjà présents (y
   compris les jetons manuels) sont remplacés temporairement par des marqueurs
   __KEEP_PROT_i__ pour éviter toute double anonymisation.
2. Passage séquentiel des règles (RULES), du plus spécifique au plus générique :
   - Clés privées multi-lignes (PRIVATE_KEY)
   - DSN / URI avec identifiants (CREDENTIAL_URI, avec séparation rsplit("@", 1)
     pour tolérer un "@" dans le mot de passe)
   - Clés d'accès cloud / Git (ACCESS_KEY)
   - En-têtes Bearer et JWT (TOKEN)
   - Paires clé/valeur sensibles (SECRET)
   - Comptes robots (ROBOT_USER)
   - Adresses IPv6 et IPv4 (IPV6, IPV4)
   - Emails (EMAIL)
   - Domaines (DOMAIN), filtrés par allowlists publiques, noms de fichiers
     techniques, préfixes Python et extensions ignorées.
3. Restauration des jetons protégés et mise à jour des surlignages
   ENTRÉE / SORTIE.

Pipeline de désanonymisation (do_deanon)
----------------------------------------
- Construit une table de correspondance depuis to_orig (en tolérant
  l'encadrement Markdown ` ou **, ainsi que certaines variantes __...__).
- Effectue le remplacement en un seul passage via une regex combinée pour
  limiter les collisions sur des jetons collés.

Gestion mémoire (RAM only)
--------------------------
- to_token / to_orig : dictionnaires bidirectionnels valeur <-> jeton.
- manual_tokens : ensemble des jetons créés manuellement (surlignés en bleu).
- session_allowlist : exclusions ponctuelles de la session courante.
- Reset RAM : vide mappings, exclusions, compteurs et surlignages.


--------------------------------------------------------------------------------
4. INTERFACE ET FONCTIONS
--------------------------------------------------------------------------------

Zone supérieure
---------------
- ENTRÉE : texte brut à anonymiser ou réponse LLM contenant des jetons
  @@TYPE_N@@.
- Badge "Exclusions : N" (en haut à droite) : ouvre la fenêtre de gestion des
  exclusions de session pour réintégrer des éléments en lot.

Barre de contrôles
------------------
- Gauche :
  * Manuel : remplace la sélection courante dans ENTRÉE par un jeton
    @@MASKED_N@@ (ou le label configuré via MANUAL_TOKEN_LABEL) et relance
    l'anonymisation.
  * Scroll : active/désactive la synchronisation verticale entre ENTRÉE et
    SORTIE.
  * Diff : affiche/masque les surlignages.
- Droite :
  * X variables en mémoire : compteur compact du mapping actif.
  * Reset RAM : purge complète de la session en mémoire.
  * ← Désanonymiser : réhydrate les jetons présents dans ENTRÉE vers SORTIE.
  * Anonymiser → : produit la version anonymisée dans SORTIE.

Interactions directes
---------------------
- Clic sur surlignage rouge / jaune (ENTRÉE) : bascule l'élément dans
  session_allowlist (exclusion / réintégration) et recalcul immédiat.
- Clic sur surlignage bleu (ENTRÉE) : annule le jeton manuel et restaure le
  texte d'origine.
- Bouton "Copier sortie" (incrusté en bas à droite de SORTIE) : copie le
  résultat nettoyé dans le presse-papiers.
