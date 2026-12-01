#!/usr/bin/env bash
# Fonctions communes aux scripts Podman de gestion-pdf.
set -euo pipefail

IMAGE="localhost/gestion-pdf-dev:latest"
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# Construit l'image si elle n'existe pas encore.
ensure_image() {
    if ! podman image exists "$IMAGE"; then
        echo ">> Construction de l'image $IMAGE (premier lancement, peut prendre quelques minutes)"
        # Pas de --userns au build (non supporté par podman build 4.x) :
        # le build rootless mappe automatiquement via /etc/subuid.
        podman build --layers -t "$IMAGE" -f "$REPO_ROOT/Containerfile" "$REPO_ROOT"
    fi
}

# Supprime les conteneurs orphelins de notre image (ex. après un arrêt brutal
# du serveur : leur conmon reste actif et bloque les runs suivants).
cleanup_stale() {
    local stale
    stale="$(podman ps -aq --filter "ancestor=$IMAGE" 2>/dev/null || true)"
    if [ -n "$stale" ]; then
        echo ">> Nettoyage de conteneurs orphelins : $stale"
        podman rm -f $stale >/dev/null 2>&1 || true
    fi
}

# Exécute une commande dans le conteneur de dev, dépôt monté sur /workspace.
run_in_container() {
    ensure_image
    podman run --rm -it --userns=keep-id \
        -v "$REPO_ROOT":/workspace:Z \
        -v gestion-pdf-pip-cache:/root/.cache/pip \
        -w /workspace \
        -e TERM="${TERM:-xterm}" \
        "$IMAGE" "$@"
}

# Variante non interactive (pour CI / scripts automatisés).
run_in_container_ci() {
    ensure_image
    cleanup_stale
    podman run --rm --userns=keep-id \
        -v "$REPO_ROOT":/workspace:Z \
        -v gestion-pdf-pip-cache:/root/.cache/pip \
        -w /workspace \
        "$IMAGE" "$@"
}
