# MyaDinTran

MyaDinTran is a Windows-only game subtitle translator overlay.

Version 1 focuses on:

- User-selected subtitle scan area
- English OCR
- English to Myanmar translation with Gemini Flash or OpenAI
- Transparent always-on-top overlay
- Draggable overlay position
- Pause/resume hotkey with `F8`
- Translation caching so repeated subtitle lines are not translated again
- Free-tier-safe translation throttling with `TRANSLATION_MIN_INTERVAL_MS`
- Live token status from the last translation request

## MVP Stack

- Python 3.12+
- PyQt6 for the app UI and overlay
- dxcam for fast Windows screen capture
- pytesseract + Tesseract OCR for English subtitle OCR
- Gemini Flash API for translation
- OpenAI API as an optional translation provider
- SQLite for persistent translation cache

## Setup

1. Install Tesseract OCR for Windows.

   Development install path:

   ```text
   C:\Program Files\Tesseract-OCR\tesseract.exe
   ```

   Windows installers are available from UB Mannheim:

   ```text
   https://digi.bib.uni-mannheim.de/tesseract/
   ```

   For a normal 64-bit Windows machine, use the newest `tesseract-ocr-w64-setup-*.exe`
   installer.

2. Create a virtual environment.

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

3. Install Python dependencies.

   ```powershell
   python -m pip install -e .
   ```

4. Copy `.env.example` to `.env` and add your Gemini API key.

   ```powershell
   Copy-Item .env.example .env
   ```

5. Run the app.

   ```powershell
   python -m myadintran
   ```

## Diagnostics

Run this when the app cannot start:

```powershell
python -m myadintran.diagnostics
```

The first run on this machine currently needs:

- Tesseract OCR installed or added to `TESSERACT_CMD`
- `GEMINI_API_KEY` added to `.env`

## Windows Build

To build a user-facing exe that does not require users to install Tesseract
manually, build with the included PowerShell script:

```powershell
.\scripts\Build-MyaDinTran.ps1
```

The script reads Tesseract from `C:\Program Files\Tesseract-OCR`, creates a
minimal portable bundle with `tesseract.exe`, its DLLs, and English tessdata,
then places it inside the PyInstaller app folder. At runtime, MyaDinTran first
looks for the bundled copy, then falls back to `TESSERACT_CMD`, then to the
normal Program Files install path.

Use this for a smaller build when you do not want to bundle OCR:

```powershell
.\scripts\Build-MyaDinTran.ps1 -NoTesseractBundle
```

## Installer Build

For a normal one-click Windows installer, install Inno Setup once on the build
machine:

```powershell
winget install --id JRSoftware.InnoSetup -e
```

Then build the setup file:

```powershell
.\scripts\Build-Installer.ps1 -Version 0.1.0
```

The installer output is written to:

```text
installer-output\MyaDinTran-Setup-0.1.0.exe
```

Users do not need Python, PyQt, pytesseract, or Tesseract installed separately.
The installer deploys the PyInstaller app and bundled OCR files into the user's
local app folder. API keys and runtime settings are saved under
`%LOCALAPPDATA%\MyaDinTran`, not in the install directory.

For Gemini free tier testing, keep `TRANSLATION_MIN_INTERVAL_MS=4200` to stay near
the `gemini-2.5-flash-lite` free-tier request rate. Cached subtitle lines still
show immediately.

## In-App Settings

Use `Settings` in the bottom control bar to edit:

- Translation provider: Gemini or OpenAI
- Gemini API key
- OpenAI API key
- Gemini model
- OpenAI model
- Translation interval in milliseconds

Saving writes the values back to `.env` and applies them to the running app.
`Verify selected provider` also updates token status. OpenAI can show remaining
tokens/requests for the current rate-limit window when the API returns those
headers. Gemini returns last-request token usage, but remaining project quota is
only available in Google AI Studio.

## Notes

- Borderless fullscreen games are the best target for v1.
- Exclusive fullscreen may block overlays in some games.
- New subtitles depend on network latency for Gemini translation. Cached subtitles should update almost instantly.
