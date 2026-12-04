# Changelog

## v1.2.0 (2026-12-04)

- Windows: start a capture from any application with the shortcut **Ctrl+Alt+T**,
  while ScreenTextReader runs (e.g. in the system tray).
- Windows (installed app): new setting "Start with Windows" to start in the system tray
  when logging in, so the shortcut is always available.
- "Keep in system tray" is now enabled by default (for new installations).
- Known limitations: the shortcut only works while the app runs (with "Keep in system
  tray" disabled it exits after a capture); if another app already uses Ctrl+Alt+T,
  it is not registered (see the log).

## v1.1.0 (2026-12-03)

- Text is always recognized in all installed languages at once; selecting a language is
  no longer needed (the menu lists the languages in use). Specific languages can still
  be chosen on the command line, e.g. `screentextreader -l rus eng`.
- Languages are recognized in groups: Latin & Cyrillic languages together, each
  Chinese/Japanese and right-to-left language separately (mixing them in one run gives
  wrong characters or reversed columns). For each line, the best recognized result of
  all groups is used, so a selection can contain e.g. Russian and Chinese text. Of
  simplified/traditional Chinese and Japanese, only the one which recognized the most
  characters is used per selection (simplified Chinese on a near tie); similar text
  can still come out in the other Chinese variant.
  With the 9 bundled languages, recognition takes about 2x as long as with a single
  language on multi-core CPUs (e.g. a line 0.12 s → 0.25 s, a meme 0.5 s → 1.5 s), up
  to ~4x on dual-core CPUs. French accents are sometimes lost, and in mixed
  Latin/Cyrillic text single letters can be read in the wrong alphabet.
- Tests no longer use the settings and single-instance socket of an installed app.

## v1.0.0 (2026-12-03)

First release of ScreenTextReader, a modified version of
[NormCap](https://github.com/dynobo/normcap) (based on its `main` branch after v0.6.0).
For the history before, see NormCap's changelog.

Changes compared to NormCap:

- Recognize text on difficult backgrounds (light text on dark or busy images, dark text
  on gradients or textured backgrounds): additional binarized image variants are
  recognized in parallel and the best lines are merged.
- Faster OCR: images are passed to Tesseract as uncompressed BMP instead of PNG (up to
  50% faster on photos).
- Retry in single line mode, if nothing was recognized in a line-shaped selection (e.g.
  Arabic in some fonts).
- Windows installer includes English, Russian, Ukrainian, German, French, Arabic,
  Japanese and Chinese (simplified and traditional); newly bundled languages are added
  on update.
- Fix crash of prebuilt packages on start (missing `typing_extensions`).
- Renamed to ScreenTextReader, own app id, settings and data folders.
- Removed donation links, documentation website, Flatpak, AppImage and macOS packaging.
