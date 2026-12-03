#!/usr/bin/env bash
# Vérifie si l'image de dev Podman (localhost/gestion-pdf-dev) est à jour :
#   1. tire l'image de base (ubuntu:24.04) et compare son digest ;
#   2. rebuild le Containerfile vers un tag temporaire et compare les ID d'image.
#
# Usage :
#   scripts/check-image-freshness.sh            # vérifie seulement (rapport)
#   scripts/check-image-freshness.sh --update   # si obsolète : retag la nouvelle image
#                                               # en :latest et nettoie l'ancienne
set -euo pipefail
source "$(dirname "$0")/_podman.sh"

BASE_IMAGE="docker.io/library/ubuntu:24.04"
CHECK_TAG="localhost/gestion-pdf-dev:check"
UPDATE=0
[ "${1:-}" = "--update" ] && UPDATE=1

echo "== 1/3 Mise à jour de l'image de base $BASE_IMAGE =="
before_base="$(podman image inspect "$BASE_IMAGE" --format '{{.Digest}}' 2>/dev/null || echo '?')"
podman pull -q "$BASE_IMAGE"
after_base="$(podman image inspect "$BASE_IMAGE" --format '{{.Digest}}')"
if [ "$before_base" = "$after_base" ]; then
    echo "   base à jour (digest $after_base)"
else
    echo "   base mise à jour : $before_base -> $after_base"
fi

echo "== 2/3 Rebuild de vérification (tag $CHECK_TAG) =="
old_id="$(podman image inspect "$IMAGE" --format '{{.Id}}')"
podman build --layers -q -t "$CHECK_TAG" -f "$REPO_ROOT/Containerfile" "$REPO_ROOT"
new_id="$(podman image inspect "$CHECK_TAG" --format '{{.Id}}')"

if [ "$old_id" = "$new_id" ]; then
    echo "== 3/3 RÉSULTAT : image À JOUR (ID identique : $old_id)"
    podman rmi -f "$CHECK_TAG" >/dev/null
    exit 0
fi

echo "== 3/3 RÉSULTAT : image OBSOLÈTE"
echo "   actuel : $old_id"
echo "   nouveau: $new_id"
if [ "$UPDATE" = "1" ]; then
    podman tag "$CHECK_TAG" "$IMAGE"
    podman rmi -f "$CHECK_TAG" >/dev/null
    podman image prune -f >/dev/null
    echo "   -> mise à jour appliquée : $IMAGE = $new_id (ancienne image nettoyée)"
else
    podman rmi -f "$CHECK_TAG" >/dev/null
    echo "   -> relancer avec --update pour appliquer la nouvelle image"
    exit 1
fi
