"""Detect OCR tool & language and perform OCR on selected part of image."""

import dataclasses
import logging
import os
import sys
import tempfile
import time
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from os import PathLike
from pathlib import Path

from PySide6 import QtGui

from screentextreader.detection.models import DetectionResult, TextDetector, TextType
from screentextreader.detection.ocr import enhance, fusion, tesseract, transformer
from screentextreader.detection.ocr.models import OEM, PSM, OcrResult, TessArgs

logger = logging.getLogger(__name__)


def _save_image_in_temp_folder(image: QtGui.QImage, postfix: str = "") -> None:
    """For debugging it can be useful to store the cropped image."""
    if logger.getEffectiveLevel() != logging.DEBUG:
        return

    temp_dir = Path(tempfile.gettempdir()) / "screentextreader"
    temp_dir.mkdir(exist_ok=True)

    now_str = time.strftime("%Y-%m-%d_%H-%M-%S", time.gmtime())
    file_name = f"{now_str}{postfix}.png"

    logger.debug("Save debug image as %s", temp_dir / file_name)
    image.save(str(temp_dir / file_name))


def _available_cpus() -> int:
    """Number of CPUs usable by this process (respects affinity on Python 3.13+)."""
    count_cpus = getattr(os, "process_cpu_count", os.cpu_count)
    return count_cpus() or 1


def _perform_ocr_on_variants(
    tesseract_bin_path: PathLike,
    variants: dict[enhance.Variant, QtGui.QImage],
    tess_args: TessArgs,
) -> dict[enhance.Variant, list[dict]]:
    """Run Tesseract on all variants in parallel.

    Each run is a separate Tesseract process, so threads are sufficient to utilize
    multiple CPU cores. The total duration is about the one of the slowest variant.
    """
    max_workers = min(len(variants), _available_cpus())
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {
            variant: executor.submit(
                tesseract.perform_ocr,
                tesseract_bin_path=tesseract_bin_path,
                image=variant_image,
                args=tess_args.as_list(),
            )
            for variant, variant_image in variants.items()
        }
    return {variant: future.result() for variant, future in futures.items()}


# Min. mean confidence for words found by the single line fallback. Running in single
# line mode on an image without text tends to produce low confidence garbage.
MIN_CONF_SINGLE_LINE_FALLBACK = 60.0

# Only selections at least this many times wider than high are considered to show
# a single line of text. (Short words like "السلام عليكم" have a ratio of ~2.2.)
SINGLE_LINE_MIN_ASPECT_RATIO = 2


def _might_be_single_line(image: QtGui.QImage) -> bool:
    """Check if the image is shaped like a line of text and not blank."""
    is_line_shaped = image.width() >= SINGLE_LINE_MIN_ASPECT_RATIO * image.height()
    return is_line_shaped and not enhance.is_blank(image)


def _perform_single_line_fallback(
    tesseract_bin_path: PathLike, image: QtGui.QImage, tess_args: TessArgs
) -> list[dict]:
    single_line_args = dataclasses.replace(tess_args, psm=PSM.SINGLE_LINE)
    words = tesseract.perform_ocr(
        tesseract_bin_path=tesseract_bin_path,
        image=image,
        args=single_line_args.as_list(),
    )
    if not words:
        return []
    mean_conf = sum(w["conf"] for w in words) / len(words)
    if mean_conf < MIN_CONF_SINGLE_LINE_FALLBACK:
        logger.debug("Discard single line fallback, mean conf is %.1f", mean_conf)
        return []
    logger.debug("Use result of single line fallback (mean conf %.1f)", mean_conf)
    return words


def get_text_from_image(
    languages: str | Iterable[str],
    image: QtGui.QImage,
    tesseract_bin_path: PathLike,
    tessdata_path: PathLike | str | None = None,
    *,
    parse: bool = True,
    resize_factor: float | None = None,
    padding_size: int | None = None,
) -> list[DetectionResult]:
    """Apply OCR on selected image section.

    OCR runs in parallel on several differently preprocessed variants of the image,
    and the best recognized lines of all variants are merged. This makes text on
    busy, dark or gradient backgrounds readable, which Tesseract alone misses.
    """
    if image.isNull() or image.width() == 0 or image.height() == 0:
        logger.debug("Skip OCR on empty image")
        return []

    unscaled_image = image
    variants = enhance.preprocess_variants(
        image,
        resize_factor=resize_factor,
        padding=padding_size,
        max_binarized=2 if _available_cpus() >= 4 else 1,  # noqa: PLR2004
    )
    for variant, variant_image in variants.items():
        _save_image_in_temp_folder(variant_image, postfix=f"_enhanced_{variant}")
    image = variants[enhance.Variant.ORIGINAL]

    # TODO: Improve handling of tesseract_cmd and tessdata_path
    if sys.platform == "win32" and tessdata_path:
        tessdata_path = tesseract.get_short_path(str(tessdata_path))

    tess_args = TessArgs(
        tessdata_path=tessdata_path,
        lang=languages if isinstance(languages, str) else "+".join(languages),
        oem=OEM.DEFAULT,
        psm=PSM.AUTO,
    )
    logger.debug(
        "Run Tesseract on %s variant(s) of size %s with args:\n%s",
        len(variants),
        (image.width(), image.height()),
        tess_args,
    )
    words_per_variant = _perform_ocr_on_variants(
        tesseract_bin_path=tesseract_bin_path, variants=variants, tess_args=tess_args
    )
    ocr_result_data = fusion.merge(words_per_variant)

    if not ocr_result_data and _might_be_single_line(unscaled_image):
        # Tesseract sometimes misses a single line of text completely, e.g. Arabic in
        # Arial font, which is only recognized in single line mode and without
        # upscaling (Tesseract 5.4). Only in this case, which otherwise yields no
        # result at all, retry like that.
        ocr_result_data = _perform_single_line_fallback(
            tesseract_bin_path=tesseract_bin_path,
            image=enhance.preprocess(
                unscaled_image, resize_factor=None, padding=padding_size
            ),
            tess_args=tess_args,
        )

    result = OcrResult(tess_args=tess_args, words=ocr_result_data, image=image)
    logger.debug("OCR detections:\n%s", ",\n".join(str(w) for w in result.words))

    if not parse:
        return [
            DetectionResult(
                text=result.text,
                text_type=TextType.SINGLE_LINE,
                detector=TextDetector.OCR_RAW,
            )
        ]

    result = transformer.apply(result)
    logger.debug("Parsed text:\n%s", result.parsed)
    text_type = (
        TextType[result.best_scored_transformer.value]
        if result.best_scored_transformer
        else TextType.SINGLE_LINE
    )

    detections = [
        DetectionResult(
            text=s,
            text_type=text_type,
            detector=TextDetector.OCR_PARSED,
        )
        for s in result.parsed
    ]
    return detections
