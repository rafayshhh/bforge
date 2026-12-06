"""Application-wide constants for BForge."""

import os

APP_NAME = "BForge"
APP_VERSION = "1.0.0"
APP_PACKAGE_ID = "com.rafayshhh.bforge"

_ASSETS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")
LOGO_PATH = os.path.join(_ASSETS_DIR, "bforge_logo.png")
ICON_PATH = os.path.join(_ASSETS_DIR, "bforge_icon.ico")
