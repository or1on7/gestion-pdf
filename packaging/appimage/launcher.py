"""Point d'entrée PyInstaller (AppImage et ZIP Windows)."""

import sys

from gestion_pdf.__main__ import main

if __name__ == "__main__":
    sys.exit(main())
