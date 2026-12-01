# Critères de conception — Scanner / Recherche / Classificateur / Renommage de PDF

**Nom du projet :** `gestion-pdf`
**Version du document :** 1.1 — 30/11/2026
**Cible :** Linux (AppImage) et Windows (exécutable autonome)

---

## 1. Contexte et objectifs

Logiciel multi-plateforme avec GUI permettant de :

1. **Rechercher un mot clé** dans le contenu textuel d'une arborescence de PDF ;
2. **Identifier les documents correspondant à un sujet** (facture, mémo, rapport, contrat, CV, etc.) ;
3. **Proposer un renommage** des fichiers PDF en fonction de leur contenu (titre détecté, date, émetteur, numéro de document...).

**Principes directeurs**

- **100 % local** : aucun document ne quitte la machine (confidentialité par défaut, conforme RGPD pour des documents sensibles).
- **Lecture seule par défaut** : le scan et la recherche ne modifient jamais les fichiers ; le renommage est proposé, validé, journalisé et réversible.
- **Cross-plateforme natif** : même code source, comportements identiques sur Linux et Windows.
- **Livrable Linux au format AppImage** : un seul fichier exécutable, autonome, sans dépendance système requise.

---

## 2. Exigences fonctionnelles

### 2.1 Parcours de l'arborescence (scan)

| ID | Exigence | Priorité |
|----|----------|----------|
| F-SCAN-01 | Sélectionner un dossier racine et parcourir récursivement tous les sous-dossiers. | Must |
| F-SCAN-02 | Détecter les PDF par extension **et** par signature binaire (`%PDF-`), y compris les fichiers renommés. | Must |
| F-SCAN-03 | Ignorer les répertoires interdits par l'utilisateur (config : `.git`, `node_modules`, dossiers cachés optionnels). | Should |
| F-SCAN-04 | Gérer les chemins longs, les caractères Unicode, les espaces et les caractères spéciaux (Windows + Linux). | Must |
| F-SCAN-05 | Suivre ou non les liens symboliques (option, **désactivé par défaut** pour éviter les boucles). | Should |
| F-SCAN-06 | Barre de progression, estimation du temps restant, possibilité d'annuler un scan en cours. | Must |
| F-SCAN-07 | Reprendre un scan interrompu grâce à un index persistant (pas de re-extraction systématique). | Should |
| F-SCAN-08 | Détecter les doublons exacts (hash SHA-256 du fichier). | Could |

### 2.2 Extraction du contenu

| ID | Exigence | Priorité |
|----|----------|----------|
| F-EXT-01 | Extraire le texte de la couche texte native des PDF. | Must |
| F-EXT-02 | Détecter les PDF « scannés » (image sans couche texte) et déclencher l'OCR. | Must |
| F-EXT-03 | OCR multilingue configurable (français + anglais par défaut), avec option « OCR seulement si nécessaire ». | Must |
| F-EXT-04 | Extraire les métadonnées (titre, auteur, sujet, dates de création/modification, nombre de pages, producteur). | Must |
| F-EXT-05 | Extraire la **première page en vignette** pour l'aperçu visuel dans la GUI. | Should |
| F-EXT-06 | Gérer les PDF protégés par mot de passe : tentative avec liste de mots de passe utilisateur, sinon marquer « verrouillé » sans échouer le scan. | Should |
| F-EXT-07 | Gérer les PDF corrompus : les signaler, continuer le scan (jamais d'arrêt brutal). | Must |
| F-EXT-08 | Extraire le texte page par page avec la référence de page pour chaque occurrence de recherche. | Must |

### 2.3 Recherche par mot clé

| ID | Exigence | Priorité |
|----|----------|----------|
| F-SRC-01 | Recherche plein texte sur l'index, insensible à la casse et aux accents (normalisation Unicode NFKD). | Must |
| F-SRC-02 | Mots-clés multiples : ET / OU / phrase exacte (guillemets) / négation (`-mot`). | Should |
| F-SRC-03 | Recherche par expression régulière (mode avancé). | Could |
| F-SRC-04 | Recherche dans les métadonnées (titre, auteur) en plus du contenu. | Should |
| F-SRC-05 | Résultats avec **contexte** : extrait de ~200 caractères autour de chaque occurrence, page concernée. | Must |
| F-SRC-06 | Tri des résultats : pertinence, date, nom, taille. Filtres : dossier, type de sujet, plage de dates. | Must |
| F-SRC-07 | Export des résultats (CSV, JSON, liste de chemins). | Should |
| F-SRC-08 | Recherche incrémentale « au fil de l'eau » pendant le scan. | Could |

### 2.4 Classification par sujet

| ID | Exigence | Priorité |
|----|----------|----------|
| F-CLS-01 | Taxonomie de sujets extensible par l'utilisateur (fichier YAML/JSON). **Sujets par défaut retenus : `facture`, `devis`, `mémo`, `compte-rendu`, `rapport`, `contrat`** (+ `autre` / `incertain`). | Must |
| F-CLS-02 | Classification **hybride** : règles (mots-clés, regex, structures : tableaux de montants, TVA, IBAN, n° de facture) + modèle sémantique local (embeddings + classifieur léger, ex. zero-shot ou k-NN sur centroïdes). | Must |
| F-CLS-03 | Chaque classification est accompagnée d'un **score de confiance** (0–100 %) et des « preuves » (extraits déclencheurs). | Must |
| F-CLS-04 | Seuil de confiance réglable ; en dessous, le document est classé `incertain` et peut être revu manuellement. | Should |
| F-CLS-05 | Possibilité de corriger la classification d'un document (apprentissage : la correction alimente les règles). | Could |
| F-CLS-06 | Vue « par sujet » : regrouper/filtrer l'arborescence par catégorie détectée. | Must |

### 2.5 Proposition de renommage

| ID | Exigence | Priorité |
|----|----------|----------|
| F-REN-01 | Générer un **nouveau nom proposé** à partir du contenu : combinaison configurable de champs détectés (sujet, émetteur, date, numéro, titre extrait, mots-clés du titre). | Must |
| F-REN-02 | Schémas de nommage configurables, ex. `2026-03-14_Facture_EDF_FR123456789.pdf`, `Rapport_annuel_2025.pdf`. | Must |
| F-REN-03 | **Mode simulation (dry-run) par défaut** : afficher ancien → nouveau nom, sans toucher au disque. | Must |
| F-REN-04 | Détection et gestion des conflits : si le nom cible existe déjà, proposer suffixe `-2`, `-copie`, ou fusion via comparaison de hash. | Must |
| F-REN-05 | Sanitisation des noms : suppression des caractères interdits Windows (`<>:"/\|?*`) et des caractères de contrôle, troncature à 255 octets, pas de nom vide, pas de point final/espaces finales (règles Windows). | Must |
| F-REN-06 | **Journal d'annulation** : chaque renommage réel est enregistré (JSON) permettant un « Annuler le dernier lot » qui restaure les noms d'origine. | Must |
| F-REN-07 | Jamais d'écrasement : si le fichier cible existe et n'est pas identique (hash différent), le renommage est refusé pour ce fichier et signalé. | Must |
| F-REN-08 | Option « déplacer dans un dossier de sortie » au lieu de renommer sur place. | Could |
| F-REN-09 | Conservation de l'extension `.pdf` et de la casse d'origine configurable. | Should |
| F-REN-10 | Aperçu du nom proposé en surimpression dans la liste avant validation. | Should |

---

## 3. Exigences non fonctionnelles

### 3.1 Performance

| ID | Critère | Cible |
|----|---------|-------|
| NF-PERF-01 | Extraction couche texte | ≥ 50 pages/seconde sur machine standard (SSD, 8 cœurs) |
| NF-PERF-02 | OCR | ≥ 2 pages/seconde en français, parallélisé sur les cœurs disponibles |
| NF-PERF-03 | Indexation | 10 000 PDF « texte » indexés en < 5 min ; recherche < 200 ms sur 100 000 documents |
| NF-PERF-04 | Mémoire | < 1 Go de RAM pour 10 000 documents indexés ; traitement par lots avec libération explicite |
| NF-PERF-05 | GUI réactive | aucune opération bloquante sur le thread UI ; toutes les tâches longues en worker avec annulation |

### 3.2 Portabilité et packaging

| ID | Critère |
|----|---------|
| NF-PORT-01 | Un seul code source Python, fonctionne tel quel sur Linux et Windows (paths via `pathlib`, séparateurs gérés, encodages UTF-8 explicites). |
| NF-PORT-02 | **Livrable Linux : AppImage** `gestion-pdf-x86_64.AppImage` (construit avec `appimagetool`), exécutable sans installation, testé sur Ubuntu 22.04/24.04, Debian 12, Fedora 40. |
| NF-PORT-03 | AppImage embarque toutes les dépendances natives : Python embarqué, bibliothèques PDF/OCR (MuPDF, Tesseract + données `fra`/`eng`, Poppler si utilisé), Qt. Aucune dépendance système requise hormis FUSE (mode `--appimage-extract-and-run` comme repli). |
| NF-PORT-04 | Livrable Windows : **ZIP portable** (mode principal : dossier autonome PyInstaller `--onedir` zippé, exécutable sans installation ni droits admin) + installateur Inno Setup optionnel ; testé sur Windows 10/11. |
| NF-PORT-05 | Signatures/attestations : checksums SHA-256 publiés ; AppImage signé si possible. |

### 3.3 Confidentialité et sécurité

| ID | Critère |
|----|---------|
| NF-SEC-01 | Aucun appel réseau sortant par défaut (mode « hors-ligne » certifié ; option de télémétrie **opt-in** et anonymisée, jamais de contenu de documents). |
| NF-SEC-02 | L'index local (SQLite) est stocké dans le profil utilisateur, jamais à côté des documents scannés. |
| NF-SEC-03 | Chiffrement optionnel de l'index. |
| NF-SEC-04 | Le renommage s'effectue uniquement dans le dossier scanné ou un dossier choisi explicitement ; traversée de répertoires interdite. |
| NF-SEC-05 | Gestion des erreurs de permission : signaler, ignorer, continuer. |

### 3.4 Robustesse et utilisabilité

| ID | Critère |
|----|---------|
| NF-ROB-01 | Aucun crash sur PDF corrompu, chiffré, géant (> 2 Go) ou à structure atypique ; tout est journalisé. |
| NF-ROB-02 | Journal applicatif structuré (niveaux debug/info/warning/error), rotation, exportable. |
| NF-ROB-03 | GUI accessible (contraste WCAG AA, navigation clavier, lecteur d'écran), thème clair/sombre, langue FR/EN. |
| NF-ROB-04 | Reprise sur erreur : un scan interrompu reprend là où il s'est arrêté. |
| NF-USE-01 | Premier lancement guidé (assistant : choisir le dossier, la langue OCR, les sujets à détecter). |
| NF-USE-02 | Raccourcis clavier pour les actions fréquentes (scan, recherche, appliquer renommage). |

---

## 4. Architecture

### 4.1 Vue en couches (MVC / architecture propre)

```
┌─────────────────────────────────────────────┐
│  Couche Présentation : GUI (Qt Widgets)     │  ← écrans, modèles de table, aperçu
├─────────────────────────────────────────────┤
│  Couche Application : orchestrateurs         │  ← ScanService, SearchService,
│  (use-cases, workers QThread/QRunnable)      │    ClassifyService, RenameService
├─────────────────────────────────────────────┤
│  Couche Domaine : entités                   │  ← PdfDocument, SearchHit, TopicLabel,
│  (pur Python, testable sans GUI)             │    RenameProposal, ScanJob
├─────────────────────────────────────────────┤
│  Couche Infrastructure :                     │  ← extracteur PDF (MuPDF), OCR
│  PDF/OCR, persistance (SQLite FTS5),        │    (Tesseract), classification,
│  classification, système de fichiers        │    stockage config (TOML)
└─────────────────────────────────────────────┘
```

**Règles**

- Le domaine ne dépend jamais de Qt ni d'aucune bibliothèque d'infrastructure.
- Communication GUI ↔ traitements via signaux/événements (jamais d'appel bloquant).
- Un **bus d'événements** interne (scan démarré, document traité N/M, terminé, erreur) alimente la barre de progression et les logs.

### 4.2 Flux des trois fonctionnalités

```
Scan : Dossier ──► Crawler ──► Extracteur texte ──► (si vide) OCR ──► Index SQLite (FTS5)
                                                    │                     │
                                              Métadonnées + hash      Recherche mot-clé ──► résultats + extraits
                                                    │                     │
                                              Classifieur (règles +      Topic + confiance
                                              embeddings locaux) ◄────────┘
                                                    │
                                              RenameService ──► propositions ──► validation utilisateur ──► renommage + journal
```

### 4.3 Concurrence

- Pool de workers (taille = `min(cœurs, 8)`) pour l'extraction/OCR/classification.
- File d'indexation avec lots (batch) et commit SQLite par lot de 500 documents.
- L'OCR, plus coûteux, est lancé en tâche de fond séparée avec file dédiée et priorité basse.

---

## 5. Choix technologiques (proposition)

| Couche | Choix | Justification |
|--------|-------|---------------|
| Langage | **Python 3.12+** | écosystème PDF/OCR/NLP riche, packaging mature, courbe d'apprentissage faible, AppImage bien supporté |
| Extraction PDF | **PyMuPDF (MuPDF)** | rapide, licence AGPL (ou commerciale), gère PDF chiffrés/corrompus, rendu vignettes |
| OCR | **Tesseract 5** embarqué + `pytesseract` | standard de fait, langues `fra`/`eng` embarquées dans l'AppImage |
| Index / recherche | **SQLite + FTS5** (via `sqlite3` stdlib) | zéro dépendance serveur, recherche plein texte native, insensible casse/accents via tokenizer unicode61 + `remove_diacritics` |
| Classification | **Règles (YAML) + embeddings locaux** (`sentence-transformers` all-MiniLM-L6-v2, ~80 Mo, CPU) ou zero-shot léger ; repli 100 % règles si modèle absent | fonctionne hors-ligne, CPU uniquement, suffisant pour des catégories documentaires |
| GUI | **PySide6 (Qt for Python, LGPL)** | widgets natifs, thèmes, accessible, PyInstaller/AppImage bien supportés |
| Config | **TOML** (`tomllib` stdlib) | lisible, standard |
| Packaging Linux | **PyInstaller + appimagetool** → `gestion-pdf-x86_64.AppImage` | un seul fichier, autonome |
| Packaging Windows | **PyInstaller `--onedir` → ZIP portable** (livraison principale) + Inno Setup (optionnel) | dossier dézippable et exécutable sans installation |
| Build/CI | **GitHub Actions** : matrice linux/windows, tests, génération AppImage + ZIP, publication des checksums | reproductibilité |
| Environnement de dev | **Podman** (conteneur reproductible, voir §10.1) | même environnement pour tous les développeurs, sans rien installer sur le poste |

**Alternatives écartées (et pourquoi)** : Electron/Tauri (trop lourd pour du traitement local intensif, AppImage moins naturel) ; Rust (excellent perf mais écosystème OCR/embeddings moins direct, délai de dev plus long) ; LLM cloud (exclu par le critère confidentialité).

---

## 6. Modèle de données (index SQLite)

```sql
CREATE TABLE documents (
  id            INTEGER PRIMARY KEY,
  path          TEXT UNIQUE NOT NULL,     -- chemin absolu
  sha256        TEXT NOT NULL,            -- hash fichier (dédup + intégrité)
  size          INTEGER,
  mtime         INTEGER,
  pages         INTEGER,
  title_meta    TEXT, author_meta TEXT, producer_meta TEXT,
  created_meta  TEXT, modified_meta TEXT,
  encrypted     INTEGER DEFAULT 0,
  ocr_done      INTEGER DEFAULT 0,
  status        TEXT DEFAULT 'ok'         -- ok | error | locked | skipped
);
CREATE VIRTUAL TABLE content USING fts5(
  text,                                        -- texte intégral par page concaténé
  title = 'documents'                          -- jointure externe
);
CREATE TABLE topics (
  doc_id   INTEGER REFERENCES documents(id),
  label    TEXT,          -- facture, rapport...
  score    REAL,          -- 0..1
  evidence TEXT           -- extraits déclencheurs (JSON)
);
CREATE TABLE rename_log (          -- journal d'annulation
  id INTEGER PRIMARY KEY, ts TEXT, old_path TEXT, new_path TEXT, batch_id TEXT
);
```

- Recherche mot-clé = requête FTS5 (`MATCH`) + jointure, avec `snippet()` pour les extraits.
- Le hash permet de détecter les doublons et d'éviter de ré-extraire un fichier inchangé (re-scan incrémental via `sha256`).

---

## 7. Stratégie de détection du « sujet » (détail)

1. **Normalisation** du texte (NFKD, casse, espaces).
2. **Règles déterministes** par sujet, définies en YAML, ex. facture :
   - présence de `facture` + (`TVA` ou `IBAN` ou `n°` + montant `€`) ;
   - regex `N°\s*(de\s*)?facture`, taux de TVA `\d{1,2}([.,]\d{1,2})?\s?%` ;
   - score = somme pondérée des règles déclenchées.
3. **Complément sémantique** : embedding du début du document (512 premiers tokens) comparé aux centroïdes des sujets (cosine) — capture les formulations indirectes.
4. **Agrégation** : label = argmax(règles, sémantique) ; confiance = score combiné ; preuves = extraits des règles/segments similaires.
5. **Taxonomie éditable** : `config/topics.yaml` — l'utilisateur ajoute ses propres sujets (ex. `bon_de_livraison`) avec mots-clés et poids.

---

## 8. Stratégie de proposition de nommage (détail)

Champs extraits du contenu (regex + règles par sujet) :

| Champ | Exemple | Source |
|-------|---------|--------|
| sujet | `Facture` | classification |
| émetteur | `EDF`, `ACME SAS` | ligne d'en-tête / métadonnées auteur / pied de page |
| date | `2026-03-14` | dates du document (JJ/MM/AAAA, ISO...) préférées aux métadonnées |
| numéro | `FA-2026-0142` | regex `n°` par sujet |
| titre | 1ʳᵉ ligne longue en capitales de la page 1 | repli |

Schéma configurable (TOML), ex. :

```toml
[rename]
pattern = "{date}_{sujet}_{emetteur}_{numero}"
separator = "_"
max_length = 120
lowercase = false
```

- Génération **déterministe** (même contenu → même nom) pour la reproductibilité.
- Si un champ manque : omis du schéma (pas de `None` dans le nom).
- Collisions gérées par suffixe numérique ; hash comparé pour détecter un renommage inutile.

---

## 9. Conception de la GUI

**Écran principal (3 panneaux)** :

1. **Arborescence** (gauche) : dossiers scannés, filtres par sujet, statut (indexé / OCR en attente / erreur / verrouillé).
2. **Résultats** (centre) : table avec colonnes — nom, chemin, sujet + confiance, score pertinence, pages touchées, extrait de contexte, vignette (aperçu 1ʳᵉ page au survol/clic).
3. **Détail / actions** (droite) : métadonnées, texte extrait, **proposition de renommage** (ancien → nouveau, édition manuelle du nouveau nom, case à cocher par fichier), boutons *Simuler*, *Appliquer*, *Annuler le lot*, *Exporter*.

**Autres écrans** : assistant de premier lancement, paramètres (dossier racine, langues OCR, seuil de confiance, schéma de nommage, exclusions), journal des opérations, aide.

**Flux renommage** : Sélection → *Proposer les renommages* → prévisualisation colorée (vert = ok, orange = conflit/suffixe, rouge = refusé) → *Simuler* (rapport) → *Appliquer* → confirmation → journal d'annulation alimenté.

**État implémenté (v0.1.x, 01/12/2026)** : ✅ vignettes de la 1ʳᵉ page (stockées en BLOB
SQLite, affichées dans la table et en grand format dans le panneau détail), ✅ filtres
par sujet et par dossier (combos rechargés depuis l'index), ✅ export CSV des résultats
de recherche et des propositions de renommage, ✅ champ de renommage pré-rempli à la
sélection. Capture d'écran de validation : GUI rendue offscreen dans le conteneur.

---

## 10. Packaging AppImage — critères spécifiques

| ID | Critère |
|----|---------|
| PKG-01 | Structure AppDir standard : `AppRun`, `*.desktop`, icône 256 px, `usr/bin/`, `usr/lib/`, `usr/share/`. |
| PKG-02 | `AppRun` = binaire PyInstaller (ou script lançant le binaire embarqué) ; support `--appimage-extract-and-run` automatique. |
| PKG-03 | Binaires natifs embarqués et patchés (`patchelf`) : `libmupdf`, `libtesseract`, `liblept`, `libpoppler` (si utilisé), Qt6, Python embarqué, `tessdata/fra.traineddata` + `eng.traineddata`, modèle d'embeddings (dans `usr/share/gestion-pdf/models/`). |
| PKG-04 | AppImage de type 2 (`gestion-pdf-x86_64.AppImage`), généré par `appimagetool` en CI, testé en conteneur propre (pas de libs système requises hormis FUSE/libc de base). |
| PKG-05 | Taille cible < 250 Mo (modèle ML léger obligatoire). |
| PKG-06 | `desktop file` conforme (Name, Exec, Icon, Categories=Office;Utility;, MimeType=application/pdf). |
| PKG-07 | Mise à jour : AppImageUpdate optionnel (update information embarquée) — Could. |
| PKG-08 | Checksums SHA-256 + fichier `.AppImage` testé automatiquement (lancement `--help` en smoke test CI). |
| PKG-09 | **Livrable Windows : `gestion-pdf-windows-x64.zip`** — dossier PyInstaller `--onedir` complet zippé (`gestion-pdf.exe` à la racine), aucune installation requise, aucune dépendance système (pas de Python, pas de VC++ redistribuable installable séparément : PyInstaller embarque le runtime). Test : dézipper sur Windows 10/11 nue et lancer. | Must |
| PKG-10 | Le ZIP Windows est produit par la CI sur un runner `windows-latest` (PyInstaller ne se cross-compile pas depuis Linux de façon fiable) ; l'AppImage est produit dans le conteneur Podman Linux. | Must |

**Build reproductible** : `Containerfile` (Ubuntu 24.04) construit et exécuté avec **Podman** (voir §10.1) : Python 3.12, appimagetool, tesseract + `fra`/`eng`, Qt6, patchelf, toutes les libs natives ; la CI construit dedans pour garantir l'isolation.

### 10.1 Environnement de développement conteneurisé (Podman)

| ID | Critère |
|----|---------|
| DEV-01 | Tout le développement, les tests et le build Linux se font **dans un conteneur Podman** défini par `Containerfile` à la racine du dépôt : aucun outil installé sur le poste du développeur (hors Podman et un éditeur). |
| DEV-02 | Image basée sur Ubuntu 24.04, avec Python 3.12 (deadsnakes ou image `python:3.12`), pip, `appimagetool`, `tesseract-ocr` + `tesseract-ocr-fra`/`-eng`, libs Qt6, `patchelf`, `wget`, `fuse`, `desktop-file-utils`. |
| DEV-03 | Montage du dépôt en volume (`-v $PWD:/workspace:Z`) pour éditer le code depuis l'hôte tout en exécutant dans le conteneur ; UID/GID propagés via `--userns=keep-id` pour éviter les fichiers `root` sur l'hôte. |
| DEV-04 | Scripts d'enveloppe à la racine : `scripts/dev-shell.sh` (shell interactif dans le conteneur), `scripts/test.sh` (pytest), `scripts/build-appimage.sh` (build AppImage → `dist/`), `scripts/lint.sh` (ruff + mypy). |
| DEV-05 | Build de l'image en rootless (`podman build`, mapping automatique via `/etc/subuid` — note : `--userns=keep-id` n'est pas accepté par `podman build` 4.x, il s'applique au `podman run`) ; pas besoin de droits root sur l'hôte. ✅ validé en pratique (Podman 4.9.3). |
| DEV-06 | CI GitHub Actions : job Linux qui build l'image Podman puis lance tests + build AppImage ; job Windows qui build le ZIP portable. Aucun build « sur le poste » documenté. |
| DEV-07 | Tests GUI headless via `QT_QPA_PLATFORM=offscreen` (baked dans l'image) — **ne pas utiliser `xvfb-run` en conteneur rootless, il bloque indéfiniment si Xvfb échoue** (constaté en pratique) ; `xvfb` reste installé pour les tests nécessitant un vrai serveur X. `python-is-python3` installé pour l'alias `python`. ✅ |
| DEV-08 | `scripts/build-windows-zip.sh` est exécuté **uniquement** sur Windows (CI ou poste Windows) : PyInstaller `--onedir` puis compression ZIP ; documenté dans le README. |
| DEV-09 | Après un arrêt brutal (redémarrage serveur), des `conmon` orphelins peuvent bloquer les runs suivants : `scripts/_podman.sh` fait un `cleanup_stale` (suppression des conteneurs de l'image) avant chaque run CI. Ne jamais tuber la sortie des scripts (`| tail`) : un enfant Podman survivant bloque le pipe indéfiniment — rediriger vers un fichier. ✅ retour d'expérience Podman 4.9.3 |

---

## 11. Tests et qualité

| Niveau | Contenu | Outils |
|--------|---------|--------|
| Unitaires | extracteur (PDF texte/corrompu/chiffré/OCR-requis), recherche FTS5 (accents, négation, regex), classificateur (fixtures par sujet), renommage (sanitisation Windows, conflits, annulation) | `pytest`, fixtures PDF générés (`reportlab`/`fpdf`) + PDF scannés synthétiques (image + OCR ground truth) |
| Intégration | scan complet d'un dossier fixture de 200 PDF mixtes, recherche, classification, dry-run + apply + undo | `pytest` + dossier `tests/fixtures/` versionné (ou généré) |
| E2E GUI | parcours utilisateur (scan → recherche → renommage) | `pytest-qt` |
| Performance | benchmark 10 000 PDF (texte) et 500 PDF OCR sur machine de référence, seuils NF-PERF | script `bench/` + rapport CI |
| Packaging | build AppImage en CI, smoke test (lancement, version, scan d'un PDF de test), vérification `ldd` (aucune dépendance externe manquante) | GitHub Actions + conteneur |
| Qualité | `ruff` (lint/format), `mypy --strict` sur le domaine, couverture ≥ 80 % sur domaine + services | pre-commit |

---

## 12. Livrables et organisation du dépôt

```
gestion-pdf/
├── docs/
│   └── 01-criteres-de-conception.md      ← ce document
├── src/gestion_pdf/
│   ├── domain/          # entités pures (entities, events, errors) — mypy strict
│   ├── application/     # ports (Protocols) + services (scan, search, classify, rename)
│   ├── infrastructure/  # fs/crawler, pdf/mupdf_extractor, ocr/tesseract_ocr,
│   │                    # db/sqlite_index (FTS5), classifier/rules_classifier
│   ├── gui/             # PySide6 (app.py, main_window.py)
│   ├── config.py        # chargement TOML/YAML (profil utilisateur multi-OS)
│   └── __main__.py      # CLI : scan / search / classify / rename --apply|--undo / gui
├── config/default_topics.yaml   # taxonomie par défaut (6 sujets, éditable)
├── packaging/           # appimage/ (AppDir, spec PyInstaller), windows/ (spec + ZIP)
├── scripts/             # _podman.sh, dev-shell.sh, test.sh, lint.sh,
│                        # build-appimage.sh, build-windows-zip.sh
├── Containerfile        # image Podman de dev/build (Ubuntu 24.04) ✅ validée
├── .containerignore
├── tests/               # 20 tests (crawler, index FTS5, classifieur, renommage, scan, GUI)
├── pyproject.toml
└── .github/workflows/build.yml   # job linux (podman) + job windows (ZIP) — à écrire
```

**État V0–V5 (01/12/2026) — IMPLÉMENTÉ ET VALIDÉ** :
- `scripts/test.sh` : **22 tests OK** (crawler, FTS5, classifieur, renommage, scan
  incrémental, **OCR de bout en bout**, GUI)
- `scripts/lint.sh` : ruff + format + mypy strict : 0 erreur (27 fichiers)
- `scripts/build-appimage.sh` : **AppImage produit dans le conteneur Podman**
  (`dist/gestion-pdf-x86_64.AppImage`, **188 Mo** < cible 250 Mo) avec tesseract,
  tessdata fra/eng/osd et taxonomie embarqués
- Smoke test sur l'hôte (`--appimage-extract-and-run`) : `--version`, scan 3 PDF
  (dont 1 scanné → OCR OK, `ocr=1`), recherche « facture » retrouve le PDF texte
  **et** le PDF scanné, classification Facture 100 %/Mémo 100 %/Facture 68 % (OCR),
  `rename` dry-run → `--apply` (lot journalisé) → `--undo` restaure 100 % des noms,
  rescan incrémental (fichiers inchangés ignorés, `ocr=0`)
- CI `.github/workflows/build.yml` : job Linux (Podman : tests, lint, AppImage,
  smoke test) + job Windows (`windows-latest` : tests + ZIP portable)

---

## 13. Critères d'acceptation (résumé mesurable)

1. L'AppImage se lance sans installation sur Ubuntu 24.04 nue, scanne un dossier de 1 000 PDF en < 2 min (couche texte), recherche « mot » en < 200 ms.
2. 95 % des factures d'un jeu de test de 50 documents sont classées `facture` avec confiance > 70 %.
3. Le dry-run ne modifie aucun fichier (vérifié par hash) ; l'application + annulation restaure 100 % des noms d'origine.
4. Aucun caractère interdit Windows dans les noms générés ; aucune erreur sur chemins Unicode/espaces.
5. 0 appel réseau sortant en fonctionnement normal (vérifié par test de sandbox réseau).
6. Le ZIP portable Windows (`gestion-pdf-windows-x64.zip`) dézippé fonctionne sur Windows 10/11 nue sans Python ni installation.
7. `scripts/dev-shell.sh` ouvre un environnement de dev complet via Podman sur une machine n'ayant que Podman d'installé ; `scripts/build-appimage.sh` produit l'AppImage dans `dist/`.

---

## 14. Risques et parades

| Risque | Impact | Parade |
|--------|--------|--------|
| OCR lent sur gros volumes scannés | scan interminable | file OCR dédiée, parallélisme, option « texte uniquement », reprise incrémentale |
| Faux positifs de classification | mauvais renommage | seuil de confiance, mode dry-run obligatoire, journal d'annulation, revue manuelle des « incertains » |
| PDF corrompus/chiffrés | crash ou blocage | try/except systématiques, statut `locked`/`error`, jamais de blocage UI |
| AppImage trop lourd (modèle ML) | téléchargement pénible | modèle MiniLM (~80 Mo), compression SquashFS, cible < 250 Mo |
| Chemins Windows problématiques | renommage échoue | sanitisation stricte, tests sur Windows CI, longueurs réservées (CON, NUL...) |
| Licence AGPL de MuPDF | contrainte de distribution | soit distribuer les sources (AGPL ok pour AppImage avec sources publiées), soit licence commerciale MuPDF, soit alternative pikepdf/pdfminer (à arbitrer en V1) |

---

## 15. Feuille de route proposée

| Phase | Contenu | Durée indicative |
|-------|---------|------------------|
| V0 | squelette projet, domaine + extracteur MuPDF + index FTS5 + tests fixtures | 2 sem. |
| V1 | scan + recherche mot-clé + GUI minimale (PySide6) + CLI de secours | 3 sem. |
| V2 | OCR Tesseract intégré + reprise de scan + vignettes | 2 sem. |
| V3 | classification par sujet (règles + embeddings) + taxonomie YAML | 3 sem. |
| V4 | propositions de renommage + dry-run + journal d'annulation + conflits | 2 sem. |
| V5 | packaging AppImage + installeur Windows + CI + perf + doc utilisateur | 2 sem. |

---

## 16. Décisions actées et hypothèses restantes

**Décisions actées (30/11/2026)** :

1. ✅ **Hors-ligne strict** : aucun modèle cloud, zéro appel réseau sortant en fonctionnement normal (vérifié par test en sandbox réseau).
2. ⏸️ **Licence** : à arbitrer (AGPL-3.0 cohérent avec MuPDF, ou MIT/Apache avec bibliothèque PDF alternative) — décision reportée à la V1.
3. ✅ **Sujets par défaut** : `facture`, `devis`, `mémo`, `compte-rendu`, `rapport`, `contrat` (+ `autre`/`incertain`), taxonomie extensible en YAML.
4. ✅ **Environnement de développement : Podman** (conteneur rootless défini par `Containerfile`, scripts dans `scripts/`) — voir §10.1.
5. ✅ **Distribution Windows : ZIP portable** (`gestion-pdf-windows-x64.zip`, PyInstaller `--onedir`), installateur Inno Setup en option — voir PKG-09.

**Hypothèses restantes à valider** :

1. Langues OCR par défaut : **français + anglais**.
2. Le renommage se fait **sur place** (pas de déplacement) par défaut.
3. Cible AppImage : x86_64 uniquement (ARM64 en V2).
