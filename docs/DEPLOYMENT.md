# BForge Packaging & Distribution

BForge can be packaged into a standalone desktop executable using **PyInstaller** or run directly from source via `start.bat` / `start.sh`.

## Running From Source (Recommended)

- **Windows:** `start.bat`
- **macOS / Linux:** `./start.sh`

## Standalone Executable (PyInstaller)

```bash
pip install pyinstaller
pyinstaller --name BForge --windowed --onefile --icon app/assets/bforge_icon.ico app/main.py
```

Keep `.env` out of any distributed archive; users configure their own API keys on first launch via the Onboarding Wizard.
