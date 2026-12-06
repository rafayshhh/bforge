"""Application entry point for BForge desktop studio."""

import os
import sys
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QIcon

from app.core.config import load_config
from app.core.constants import APP_NAME, ICON_PATH, LOGO_PATH
from app.core.logging import setup_logging
from app.ui.theme import apply_theme
from app.ui.main_window import MainWindow


def main() -> None:
    """Initializes environment, logging, UI theme, and launches the main desktop window."""
    load_config()
    setup_logging()

    app = QApplication.instance() or QApplication(sys.argv)
    if isinstance(app, QApplication):
        app.setApplicationName(APP_NAME)
        app.setStyle("Fusion")
        icon_file = ICON_PATH if os.path.exists(ICON_PATH) else LOGO_PATH
        if os.path.exists(icon_file):
            app.setWindowIcon(QIcon(icon_file))
        apply_theme(app)

    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
