# Workflow Git & GitHub — gestion-pdf

Règle d'or : **git s'utilise sur l'hôte (Linux Mint)**, jamais dans le conteneur
Podman (qui sert uniquement aux tests/lint/build). Les identifiants GitHub
(clés SSH, `gh`) restent sur l'hôte.

## 1. Installation initiale (une fois, sur l'hôte)

```bash
sudo apt install git gh

git config --global user.name "Votre Nom"
git config --global user.email "vous@exemple.com"
git config --global init.defaultBranch main

# Authentification GitHub — SSH (recommandé) :
ssh-keygen -t ed25519 -C "vous@exemple.com"
cat ~/.ssh/id_ed25519.pub        # copier sur https://github.com/settings/keys

# ou GitHub CLI (pratique pour les PR) :
gh auth login
```

## 2. Publier le dépôt existant sur GitHub

```bash
# créer un dépôt vide sur github.com (sans README), puis :
cd /home/nadia/projets/gestion-pdf
git remote add origin git@github.com:<vous>/gestion-pdf.git
git push -u origin main --tags    # pousse main + le tag v0.1.0
```

## 3. Workflow quotidien (feature → PR → merge)

```bash
cd /home/nadia/projets/gestion-pdf

# 1. partir de main à jour
git checkout main && git pull

# 2. créer une branche de fonctionnalité
git checkout -b feat/nom-court        # ex: feat/classifieur-ml, fix/ocr-memo

# 3. développer, tester DANS LE CONTENEUR (jamais de build sur le poste)
scripts/dev-shell.sh                   # ou directement :
scripts/test.sh && scripts/lint.sh

# 4. commiter (commits conventionnels, en français ou anglais, impératif court)
git add -A
git commit -m "feat(gui): filtres par date dans la table de résultats"

# 5. pousser la branche et ouvrir la PR
git push -u origin feat/nom-court
gh pr create --fill --base main       # ou via l'interface web GitHub

# 6. la CI (`.github/workflows/build.yml`) tourne : tests + lint + build AppImage/ZIP
#    corriger si rouge, puis merge (squash recommandé) et supprimer la branche :
gh pr merge --squash --delete-branch
```

## 4. Convention de commits

`<type>(<scope>): <sujet>` — ex : `fix(scan): ignorer les PDF verrouillés`,
`feat(rename): suffixe -2 sur conflit`, `docs:`, `ci:`, `refactor:`, `test:`.

## 5. Releases (tags + artefacts)

```bash
git checkout main && git pull
git tag -a v0.2.0 -m "v0.2.0 : classificateur sémantique (extra ml), build ZIP Windows CI"
git push origin v0.2.0
# la CI peut publier l'AppImage/ZIP en release GitHub (artefacts du workflow build.yml)
```

## 6. Ce qui ne se commite PAS

`dist/` (AppImage/ZIP), caches (`.mypy_cache`, `.ruff_cache`, `.pytest_cache`),
index SQLite utilisateur (`~/.config/gestion-pdf/`) — tout est dans `.gitignore`.

## 7. Rappels Podman

- Le conteneur monte le dépôt en lecture/écriture (`/workspace`) : on y **exécute**
  les tests, on n'y **commite** pas.
- Fichiers appartenant à root après un run : `scripts/_podman.sh` utilise
  `--userns=keep-id` pour éviter ça.
- `scripts/check-image-freshness.sh [--update]` vérifie/met à jour l'image de dev.

## 8. Commandes utiles

```bash
git status --short            # état propre ?
git log --oneline --decorate  # historique + tags
gh pr list                    # PR ouvertes
gh run watch                  # suivre la CI du dernier push
scripts/test.sh               # tests dans le conteneur (depuis l'hôte)
```
