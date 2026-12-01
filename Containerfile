# Image de développement / build pour gestion-pdf (Podman, rootless)
# Build :  podman build --userns=keep-id -t localhost/gestion-pdf-dev:latest -f Containerfile .
# Usage :  scripts/dev-shell.sh   (voir docs/01-criteres-de-conception.md §10.1)
FROM docker.io/library/ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    PIP_BREAK_SYSTEM_PACKAGES=1 \
    APPIMAGE_EXTRACT_AND_RUN=1 \
    QT_QPA_PLATFORM=offscreen

# Outils système + dépendances natives (OCR, Qt6, appimagetool)
RUN apt-get update && apt-get install -y --no-install-recommends \
        python3.12 python3.12-venv python3-pip python-is-python3 libpython3.12 \
        tesseract-ocr tesseract-ocr-fra tesseract-ocr-eng \
        patchelf wget ca-certificates desktop-file-utils file binutils zlib1g git \
        libgl1 libegl1 libxkbcommon0 libdbus-1-3 libfontconfig1 libglib2.0-0 libxcb-cursor0 \
        xvfb xauth \
    && rm -rf /var/lib/apt/lists/*

# appimagetool (lancé avec APPIMAGE_EXTRACT_AND_RUN=1 : pas besoin de FUSE dans le conteneur)
ARG APPIMAGETOOL_RELEASE=continuous
RUN wget -q "https://github.com/AppImage/appimagetool/releases/download/${APPIMAGETOOL_RELEASE}/appimagetool-x86_64.AppImage" \
        -O /usr/local/bin/appimagetool \
    && chmod +x /usr/local/bin/appimagetool

WORKDIR /workspace

# Dépendances Python figées dans l'image (le code source est monté en volume sur /workspace)
COPY pyproject.toml ./
COPY src/ ./src/
RUN pip install --no-cache-dir --break-system-packages -e ".[dev]"

# Le dépôt est monté ici par les scripts (scripts/*.sh) ; l'install editable pointe dessus.
VOLUME ["/workspace"]
WORKDIR /workspace

CMD ["bash"]
