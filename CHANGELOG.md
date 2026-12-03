# Changelog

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
