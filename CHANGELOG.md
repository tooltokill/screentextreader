# Changelog

## v1.1.0 (2026-12-03)

- Text is always recognized in all installed languages at once; selecting a language is
  no longer needed (the menu lists the languages in use). Specific languages can still
  be chosen on the command line, e.g. `screentextreader -l rus eng`.
- Trade-offs of recognizing all 9 bundled languages at once (compared to one language):
  4–6x slower (e.g. a line 0.15 s → 0.6 s, a meme 0.5 s → 3 s), Chinese and Japanese
  text is recognized much worse, and on busy backgrounds and in mixed Latin/Cyrillic
  text single letters can be read in the wrong alphabet.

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
