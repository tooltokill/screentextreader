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


def _perform_ocr_parallel(
    tesseract_bin_path: PathLike | str,
    jobs: dict[tuple, tuple[QtGui.QImage, TessArgs]],
) -> dict[tuple, list[dict]]:
    """Run Tesseract for all jobs (image + arguments) in parallel.

    Each run is a separate Tesseract process, so threads are sufficient to utilize
    multiple CPU cores.
    """
    max_workers = min(len(jobs), _available_cpus())
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {
            key: executor.submit(
                tesseract.perform_ocr,
                tesseract_bin_path=tesseract_bin_path,
                image=image,
                args=args.as_list(),
            )
            for key, (image, args) in jobs.items()
        }
    return {key: future.result() for key, future in futures.items()}


# Languages which degrade the results when mixed with other languages in a single
# Tesseract run (CJK: wrong characters, right-to-left: reversed column order). They
# are recognized separately, and the best line of all groups is used per region.
_SEPARATE_LANGUAGE_PREFIXES = ("chi_", "jpn", "kor", "ara", "heb", "fas", "urd")


# Within these script families, only the single most confident group is used for a
# selection (e.g. simplified or traditional Chinese or Japanese). Mixing their lines
# gives a patchwork of similar characters from different languages. Earlier ones are
# preferred, unless another one recognized more confident characters of the script.
_CJK_PREFIXES = ("chi_sim", "chi_tra", "jpn", "kor")
_RTL_PREFIXES = ("ara", "heb", "fas", "urd")
FAMILY_SCORE_MARGIN = 1.03  # e.g. simplified Chinese wins on about equal score


def _family_rank(language: str) -> tuple[int, int]:
    for family, prefixes in enumerate((_CJK_PREFIXES, _RTL_PREFIXES)):
        for rank, prefix in enumerate(prefixes):
            if language.startswith(prefix):
                return family, rank
    return -1, 0


def split_language_groups(languages: list[str]) -> list[list[str]]:
    """Group languages which can be recognized together in a single Tesseract run.

    All "common" languages (e.g. Latin & Cyrillic) form the first group, in the
    given order. Each CJK and right-to-left language forms a group of its own,
    ordered by preference (simplified before traditional Chinese, then Japanese).
    """
    common = [la for la in languages if not la.startswith(_SEPARATE_LANGUAGE_PREFIXES)]
    separate = sorted(
        (la for la in languages if la.startswith(_SEPARATE_LANGUAGE_PREFIXES)),
        key=_family_rank,
    )
    return [g for g in [common, *([la] for la in separate)] if g]


def _mean_conf(words: list[dict]) -> float:
    chars = sum(len(w["text"]) for w in words)
    if not chars:
        return 0
    return sum(w["conf"] * len(w["text"]) for w in words) / chars


# Min. mean confidence for words found by the single line fallback. Running in single
# line mode on an image without text tends to produce low confidence garbage.
MIN_CONF_SINGLE_LINE_FALLBACK = 60.0

# Only selections at least this many times wider than high are considered to show
# a single line of text. (Short words like "السلام عليكم" have a ratio of ~2.2.)
SINGLE_LINE_MIN_ASPECT_RATIO = 2


# Lines of separate language groups (CJK, right-to-left) below this mean confidence
# are ignored: these models read text of other scripts as garbage with a mean
# confidence of ~40-55 (real text: ~65-95).
MIN_CONF_SEPARATE_GROUP = 60.0

# Lines recognized only by a separate language group, where the first group detected
# nothing, need at least this confidence. These models tend to read noise in the
# background as characters.
MIN_CONF_SEPARATE_GROUP_WITHOUT_EVIDENCE = 75.0


# Unicode ranges of the scripts of the families (CJK incl. Hangul; right-to-left)
_FAMILY_CHAR_RANGES = (
    ((0x3000, 0x9FFF), (0xF900, 0xFAFF), (0xAC00, 0xD7AF)),
    ((0x0590, 0x08FF), (0xFB1D, 0xFEFF)),
)


def _is_family_char(char: str, family: int) -> bool:
    """Check if a character belongs to the script family (0: CJK, 1: right-to-left)."""
    code = ord(char)
    return any(start <= code <= end for start, end in _FAMILY_CHAR_RANGES[family])


def _confident_family_chars(words: list[dict], family: int) -> float:
    """Confidence-weighted number of characters of the family's own script.

    Text in other scripts (e.g. a Russian line next to a Chinese one) is read by these
    models as Latin garbage, which must not count for them.
    """
    return sum(
        w["conf"] / 100 * sum(_is_family_char(c, family) for c in w["text"])
        for w in words
    )


def _best_of_families(
    words_per_group: list[list[dict]], groups: list[list[str]]
) -> list[list[dict]]:
    """Keep only the most confident group of each script family (CJK, RTL)."""
    words_per_group = list(words_per_group)
    families: dict[int, list[int]] = {}
    for idx, group in enumerate(groups):
        family, _ = _family_rank(group[0])
        if idx > 0 and family >= 0:
            families.setdefault(family, []).append(idx)
    for family, indices in families.items():
        best = indices[0]
        for idx in indices[1:]:
            if _confident_family_chars(words_per_group[idx], family) > (
                _confident_family_chars(words_per_group[best], family)
                * FAMILY_SCORE_MARGIN
            ):
                best = idx
        for idx in indices:
            if idx != best:
                words_per_group[idx] = []
    return words_per_group


def _merge_language_groups(
    words_per_group: list[list[dict]], groups: list[list[str]]
) -> list[dict]:
    """Use the best recognized line of all language groups for each region.

    This way a selection can contain text in multiple scripts, e.g. Russian and
    Chinese. The first group (Latin & Cyrillic) is preferred on equal confidence.
    """
    if len(words_per_group) == 1:
        return words_per_group[0]
    words_per_group = _best_of_families(words_per_group, groups)
    return fusion.merge(
        dict(enumerate(words_per_group)),
        primary=0,
        min_conf=MIN_CONF_SEPARATE_GROUP,
        min_conf_without_evidence={
            0: 0.0,  # already filtered when merging the image variants
            **dict.fromkeys(
                range(1, len(words_per_group)), MIN_CONF_SEPARATE_GROUP_WITHOUT_EVIDENCE
            ),
        },
    )


def _dominant_group(words_per_group: list[list[dict]], merged: list[dict]) -> int:
    """Index of the language group which contributed most characters to the result."""
    merged_texts = [(w["left"], w["top"], w["text"]) for w in merged]

    def contributed(words: list[dict]) -> int:
        keys = {(w["left"], w["top"], w["text"]) for w in words}
        return sum(len(t) for left, top, t in merged_texts if (left, top, t) in keys)

    counts = [contributed(words) for words in words_per_group]
    return max(range(len(counts)), key=lambda idx: (counts[idx], -idx))


def _might_be_single_line(image: QtGui.QImage) -> bool:
    """Check if the image is shaped like a line of text and not blank."""
    is_line_shaped = image.width() >= SINGLE_LINE_MIN_ASPECT_RATIO * image.height()
    return is_line_shaped and not enhance.is_blank(image)


def get_text_from_image(
    languages: str | Iterable[str],
    image: QtGui.QImage,
    tesseract_bin_path: PathLike | str,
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

    language_list = (
        languages.split("+") if isinstance(languages, str) else list(languages)
    )
    groups = split_language_groups(language_list)
    args_per_group = [
        TessArgs(
            tessdata_path=tessdata_path,
            lang="+".join(group),
            oem=OEM.DEFAULT,
            psm=PSM.AUTO,
        )
        for group in groups
    ]

    # The first group runs on all image variants, the separate languages (CJK,
    # right-to-left) only on the original image.
    jobs: dict[tuple, tuple[QtGui.QImage, TessArgs]] = {
        (0, variant): (variant_image, args_per_group[0])
        for variant, variant_image in variants.items()
    }
    jobs |= {
        (idx, enhance.Variant.ORIGINAL): (image, args)
        for idx, args in enumerate(args_per_group[1:], start=1)
    }
    logger.debug(
        "Run %s Tesseract job(s) on image of size %s for language groups %s",
        len(jobs),
        (image.width(), image.height()),
        groups,
    )
    results = _perform_ocr_parallel(tesseract_bin_path=tesseract_bin_path, jobs=jobs)

    words_per_group = [
        fusion.merge({v: w for (idx, v), w in results.items() if idx == 0}),
        *(results[(idx, enhance.Variant.ORIGINAL)] for idx in range(1, len(groups))),
    ]
    ocr_result_data = _merge_language_groups(words_per_group, groups)

    if not ocr_result_data and _might_be_single_line(unscaled_image):
        # Tesseract sometimes misses a single line of text completely, e.g. Arabic in
        # Arial font, which is only recognized in single line mode and without
        # upscaling (Tesseract 5.4). Only in this case, which otherwise yields no
        # result at all, retry like that (all language groups in parallel).
        unscaled = enhance.preprocess(
            unscaled_image, resize_factor=None, padding=padding_size
        )
        fallback = _perform_ocr_parallel(
            tesseract_bin_path=tesseract_bin_path,
            jobs={
                (idx,): (unscaled, dataclasses.replace(args, psm=PSM.SINGLE_LINE))
                for idx, args in enumerate(args_per_group)
            },
        )
        words_per_group = [
            w if _mean_conf(w) >= MIN_CONF_SINGLE_LINE_FALLBACK else []
            for w in (fallback[(idx,)] for idx in range(len(groups)))
        ]
        ocr_result_data = _merge_language_groups(words_per_group, groups)

    # Language specific handling (e.g. no spaces between CJK words) follows the
    # language group which recognized most of the text
    tess_args = args_per_group[_dominant_group(words_per_group, ocr_result_data)]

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
