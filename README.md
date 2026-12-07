# gestion-pdf

Logiciel multi-plateforme (Linux / Windows) avec GUI qui scanne une arborescence de
fichiers PDF et permet de :

1. **rechercher un mot clé** dans le contenu des documents ;
2. **classer les documents par sujet** (facture, devis, mémo, compte-rendu, rapport, contrat...) ;
3. **proposer un renommage** des fichiers PDF en fonction de leur contenu
   (simulation par défaut, application journalisée et réversible).

**100 % local** : aucun document ne quitte la machine, zéro appel réseau.
Voir `docs/01-criteres-de-conception.md` pour les critères complets.

## Prérequis

- **Linux** : Podman (rootless) — c'est le seul outil requis sur le poste.
- **Windows (build du ZIP portable)** : Windows 10/11 + Python 3.12+ (CI : runner `windows-latest`).

## Développement (conteneur Podman)

```bash
scripts/dev-shell.sh        # shell interactif dans le conteneur (image construite au 1er lancement)
scripts/test.sh             # pytest (GUI headless via xvfb) dans le conteneur
scripts/lint.sh             # ruff + mypy dans le conteneur
scripts/build-appimage.sh   # produit dist/gestion-pdf-x86_64.AppImage (+ .sha256)
scripts/check-image-freshness.sh          # vérifie si l'image de dev est à jour
scripts/check-image-freshness.sh --update # met à jour l'image si obsolète
```

L'image (`Containerfile`, Ubuntu 24.04) embarque Python 3.12, PyMuPDF, Tesseract
(fra + eng), PySide6, appimagetool, xvfb. Le dépôt est monté sur `/workspace`
(`--userns=keep-id` au `run`) : on édite sur l'hôte, on exécute dans le conteneur.

## Livrables

| Plateforme | Format | Comment | État |
|------------|--------|---------|------|
| Linux | `gestion-pdf-x86_64.AppImage` (188 Mo, autonome) | `scripts/build-appimage.sh` (conteneur Podman) | ✅ construit et smoke-testé |
| Windows | `gestion-pdf-windows-x64.zip` (portable) | `scripts/build-windows-zip.sh` **sur Windows** (PyInstaller ne se cross-compile pas depuis Linux) | ✅ spec prêt, build CI `windows-latest` |

CI : `.github/workflows/build.yml` :
- à chaque **push/PR** : tests + lint + build, artefacts téléchargeables (AppImage + ZIP Windows) ;
- à chaque **tag `v*`** : release GitHub automatique avec `gestion-pdf-x86_64.AppImage`,
  `gestion-pdf-windows-x64.zip` et leurs `.sha256` (le ZIP Windows embarque Tesseract).

Le ZIP Windows est construit sur un runner `windows-latest` (PyInstaller ne se
cross-compile pas depuis Linux). Voir `docs/04-workflow-git-github.md` §5.

## Utilisation (une fois packagé)

```bash
./gestion-pdf-x86_64.AppImage                 # Linux : lance la GUI
./gestion-pdf-x86_64.AppImage --version       # CLI
./gestion-pdf-x86_64.AppImage scan /chemin    # scan + indexe
./gestion-pdf-x86_64.AppImage search "facture" --csv resultats.csv
./gestion-pdf-x86_64.AppImage classify
./gestion-pdf-x86_64.AppImage rename /chemin            # simulation (dry-run)
./gestion-pdf-x86_64.AppImage rename /chemin --apply    # applique (lot journalisé)
./gestion-pdf-x86_64.AppImage rename /chemin --undo <BATCH_ID>
# Windows : dézipper gestion-pdf-windows-x64.zip puis lancer gestion-pdf.exe
```

## Stack

Python 3.12+ · PySide6 (GUI) · PyMuPDF (extraction PDF, `import pymupdf`) ·
Tesseract 5 (OCR) · SQLite FTS5 (index/recherche) · règles YAML + embeddings
locaux (classification) · PyInstaller + appimagetool (packaging).

## Licence

À définir (AGPL-3.0 pressenti, cohérent avec MuPDF — voir doc §16).
