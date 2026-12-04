# ScreenTextReader

**OCR-powered screen-capture tool: select an area of the screen and get its text in the
clipboard instead of an image.**

ScreenTextReader is a modified version of [NormCap](https://github.com/dynobo/normcap) by
dynobo, licensed under the GPL-3.0 (see [License and credits](#license-and-credits)).

## Features

- Select any area on the screen; the recognized text is copied to the clipboard.
- Works on difficult backgrounds: light text on dark or busy images (e.g. memes, photos,
  starry skies), dark text on gradients or textured backgrounds.
- Recognizes all installed languages at once, no need to select one: English, Russian,
  Ukrainian, German, French, Arabic, Japanese and Chinese (simplified and traditional)
  are included in the Windows installer. More languages can be downloaded from within
  the app.
- Detects QR codes and barcodes.
- Optional parsing of the result: URLs, e-mail addresses, paragraphs, single lines.
- Runs in the system tray; on Windows, Ctrl+Alt+T starts a capture from any application.

## Installation

### Windows

Download `ScreenTextReader-<version>-x86_64-Windows.msi` from the
[Releases](https://github.com/tooltokill/screentextreader/releases) page and run it.

The installer is not signed, so Windows SmartScreen may warn you on first start
("More info" → "Run anyway").

### From source (Windows, Linux, macOS)

Requirements: Python 3.11+ and [Tesseract OCR](https://github.com/tesseract-ocr/tesseract)
(on Linux e.g. `sudo apt install tesseract-ocr`, on macOS `brew install tesseract`).

```sh
git clone https://github.com/tooltokill/screentextreader.git
cd screentextreader
python -m venv .venv
.venv/Scripts/activate      # Linux/macOS: source .venv/bin/activate
pip install -e .
screentextreader
```

## Usage

1. Start ScreenTextReader (or click its tray icon).
2. Select the area of the screen which contains the text.
3. Paste the text wherever you need it.

**Shortcut (Windows):** While ScreenTextReader runs in the system tray (the default),
press **Ctrl+Alt+T** in any application to start a capture. Enable "Start with Windows"
in the settings menu (gear icon) to have it available right after logging in.

You can also pin it: right-click ScreenTextReader in the Start menu and choose "Pin to
taskbar". A click on the pinned icon starts a new capture right away.

Run `screentextreader --help` for command line options (e.g. `--cli-mode` to print the
text to stdout, `--background-mode` to start in the tray).

## FAQ

**The text is not recognized correctly.** All installed languages are used
automatically. A selection with some margin around the text usually helps. To recognize
only specific languages (faster), start it with e.g. `screentextreader -l rus eng`.

**How do I add more languages?** Gear icon → "Languages" → "add/remove …", then download
the languages you need.

**Where are settings and language files stored?** On Windows in the registry
(`HKEY_CURRENT_USER\Software\screentextreader`) and in
`%LOCALAPPDATA%\screentextreader\tessdata`.

## Development

```sh
pip install -e . pytest pytest-qt pytest-cov pytest-instafail ruff ty
python -m pytest -m "not gui"
ruff check && ruff format --check && ty check screentextreader
```

For the OCR tests, Tesseract must be found on the `PATH`, and on Windows the
environment variable `TESSDATA_PREFIX` must point to its `tessdata` folder (e.g. the
one in `screentextreader/resources/` after a build).


### Build the Windows installer

Requires an internet connection (Briefcase templates, Tesseract and language data are
downloaded), the [Briefcase](https://briefcase.readthedocs.io/) version pinned in
`pyproject.toml` and [7-Zip](https://www.7-zip.org/) on the `PATH`:

```sh
pip install "briefcase==0.4.4" babel retry2
cd bundle
python build.py
```

The installer (`.msi`) and a portable version (`.zip`) are written to `bundle/`. The
bundled Tesseract languages are configured in `BUNDLED_LANGUAGES` in
[bundle/platforms/utils.py](bundle/platforms/utils.py).

## License and credits

ScreenTextReader is free software under the
[GNU General Public License v3.0 or later](LICENSE).

- Based on [NormCap](https://github.com/dynobo/normcap), Copyright (C) 2021 dynobo,
  GPL-3.0. Thanks to dynobo and all NormCap contributors and translators.
- OCR by [Tesseract](https://github.com/tesseract-ocr/tesseract) (Apache-2.0), Windows
  build by [UB Mannheim](https://github.com/UB-Mannheim/tesseract).
- Language data from
  [tessdata_fast](https://github.com/tesseract-ocr/tessdata_fast) (Apache-2.0).
- GUI by [Qt for Python](https://doc.qt.io/qtforpython-6/) (LGPL-3.0), barcode detection
  by [zxing-cpp](https://github.com/zxing-cpp/zxing-cpp) (Apache-2.0).
