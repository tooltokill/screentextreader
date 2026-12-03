"""Optimizes the captured image for OCR."""

import enum
import functools
import logging
from collections import Counter
from collections.abc import Iterable

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage, QPainter

logger = logging.getLogger(__name__)


@enum.unique
class Variant(enum.StrEnum):
    """Differently preprocessed versions of the same image.

    Tesseract binarizes the image with a single global threshold, which fails for
    text on busy, dark or gradient backgrounds (e.g. white text with dark outline on
    a photo). Therefore, additional binarized variants are created, which isolate
    either very light or very dark pixels, assuming those are most likely the text.
    """

    ORIGINAL = "original"
    LIGHT_TEXT = "light_text"
    DARK_TEXT = "dark_text"


# Luminance thresholds (0-255) for isolating light resp. dark text.
LIGHT_TEXT_THRESHOLD = 170
DARK_TEXT_THRESHOLD = 85

# A binarized variant where more pixels than this ratio are considered as text is
# very likely showing the background instead of the text, so it is skipped.
# (Rather high, as large light areas in a variant for light text are fine. Tesseract
# reads the text inside of them as inverted text.)
MAX_FOREGROUND_RATIO = 0.9

# Below this ratio, there are too few pixels left to contain any text.
MIN_FOREGROUND_RATIO = 0.002

# If more pixels than this ratio share (about) the same luminance, the image has a
# plain background, which Tesseract handles well. Additional variants are skipped
# then, as they would only cost time. (Typical for screenshots of apps & documents.)
UNIFORM_BACKGROUND_RATIO = 0.6

# If more pixels than this ratio share (about) the same luminance, the image is
# considered blank (no text).
BLANK_RATIO = 0.998

# Max width of the downscaled image used for analyzing the background.
_ANALYSIS_WIDTH = 400


def _get_pixels(
    image: QImage, points: Iterable[tuple[int, int]]
) -> list[tuple[int, ...]]:
    pixel_size = 4  # One pixel consists of 4 values: R,G,B,A
    ptr = image.bits()
    width = image.width()

    pixel = []
    for left, top in points:
        start = (left + width * top) * pixel_size
        rgb = tuple(ptr[x] for x in range(start + 2, start - 1, -1))
        pixel.append(rgb)

    return pixel


def _identify_most_frequent_edge_color(img: QImage) -> tuple[int, ...]:
    """Heuristically find color for padding."""
    points = [(x, 0) for x in range(img.width())]  # top
    points += [(x, img.height() - 1) for x in range(img.width())]  # bottom
    points += [(0, x) for x in range(img.height())]  # left
    points += [(img.width() - 1, x) for x in range(img.height())]  # right

    # cap points as trade-off between certainty and compute
    max_sample_size = 400
    sample_size = min(len(points), max_sample_size)

    # Evenly spaced instead of random samples, so results are reproducible
    step = max(len(points) // sample_size, 1)
    points = points[::step][:sample_size]
    edge_pixels = _get_pixels(image=img, points=points)

    color_count = Counter(edge_pixels)
    return color_count.most_common()[0][0]


def add_padding(img: QImage, padding: int = 80, color: QColor | None = None) -> QImage:
    """Pad the selected part of the image.

    Tesseract is optimized for e.g. scans or documents and therefore
    works better with a certain amount of padding around the content.

    Uses the given color or, by default, the most frequent edge color of an RGB32
    image as background color. The image format is kept.
    """
    logger.debug("Pad image by %spx", padding)

    padded_img = QImage(
        img.width() + padding * 2,
        img.height() + padding * 2,
        img.format(),
    )

    if color is None:
        color = QColor(*_identify_most_frequent_edge_color(img))
    padded_img.fill(color)

    painter = QPainter(padded_img)
    painter.drawImage(padding, padding, img)

    return padded_img


def resize_image(image: QImage, factor: float) -> QImage:
    """Resize image to get equivalent of 300dpi.

    According to various sources, it seems like tesseract performs best when with
    capital letter of height 20px-50px. => A resize factor of 2 seems reasonable.

    References:
    https://groups.google.com/g/tesseract-ocr/c/Wdh_JJwnw94/m/24JHDYQbBQAJ
    https://willus.com/blog.shtml?tesseract_accuracy
    """
    logger.debug("Scale image x%s", factor)

    return image.scaled(
        int(image.width() * factor),
        int(image.height() * factor),
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )


@functools.cache
def _threshold_table(threshold: int, *, light_text: bool) -> bytes:
    """Lookup table mapping luminance to black (text) or white (background)."""
    if light_text:
        return bytes(0 if v > threshold else 255 for v in range(256))
    return bytes(0 if v < threshold else 255 for v in range(256))


def binarize(image: QImage, threshold: int, *, light_text: bool) -> QImage | None:
    """Turn pixels lighter (or darker) than threshold into black text on white.

    The pixel mapping uses bytes.translate() on the grayscale buffer, which runs in C
    and is therefore fast even without numpy.

    Returns:
        Binarized image in Grayscale8 format (a quarter of the memory of RGB32), or
        None if the result is implausible to contain text (almost everything or
        almost nothing is foreground).
    """
    gray = image.convertToFormat(QImage.Format.Format_Grayscale8)
    width, height, stride = gray.width(), gray.height(), gray.bytesPerLine()

    table = _threshold_table(threshold, light_text=light_text)
    data = bytes(gray.constBits()).translate(table)

    # Rows can be padded to 4-byte alignment; padding bytes are ignored for the ratio
    rows = (data[r * stride : r * stride + width] for r in range(height))
    foreground_pixels = sum(row.count(0) for row in rows)
    foreground_ratio = foreground_pixels / max(width * height, 1)
    if not MIN_FOREGROUND_RATIO <= foreground_ratio <= MAX_FOREGROUND_RATIO:
        logger.debug(
            "Skip binarized variant (light_text=%s), foreground ratio is %.3f",
            light_text,
            foreground_ratio,
        )
        return None

    binary = QImage(data, width, height, stride, QImage.Format.Format_Grayscale8)
    # Deep copy, so the image does not depend on the lifetime of the data buffer
    return binary.copy()


def preprocess(
    image: QImage, resize_factor: float | None, padding: int | None
) -> QImage:
    image = image.convertToFormat(QImage.Format.Format_RGB32)
    if resize_factor:
        image = resize_image(image, factor=resize_factor)
    if padding:
        image = add_padding(image, padding=padding)
    return image


def _luminance_histogram(image: QImage) -> list[int]:
    """Count pixels of a downscaled image in 32 luminance buckets."""
    if image.width() > _ANALYSIS_WIDTH:
        image = image.scaledToWidth(
            _ANALYSIS_WIDTH, Qt.TransformationMode.FastTransformation
        )
    gray = image.convertToFormat(QImage.Format.Format_Grayscale8)
    width, height, stride = gray.width(), gray.height(), gray.bytesPerLine()
    data = bytes(gray.constBits())
    pixels = b"".join(data[r * stride : r * stride + width] for r in range(height))
    buckets = pixels.translate(bytes(v // 8 for v in range(256)))
    return [buckets.count(b) for b in range(32)]


def _luminance_peak_ratio(image: QImage) -> float:
    """Share of pixels which have about the most frequent luminance."""
    counts = _luminance_histogram(image)
    if not sum(counts):
        return 1.0
    # Use the most populated pair of adjacent buckets, so a peak at a bucket boundary
    # is not split up.
    peak = max(counts[i] + counts[i + 1] for i in range(31))
    return peak / sum(counts)


def _has_dark_background(image: QImage) -> bool:
    """Check if the median luminance is in the darker half."""
    counts = _luminance_histogram(image)
    half, cumulated = sum(counts) / 2, 0
    for bucket, count in enumerate(counts):
        cumulated += count
        if cumulated >= half:
            return bucket < 16  # noqa: PLR2004 # 16 of 32 buckets = luminance 128
    return False


def has_uniform_background(image: QImage) -> bool:
    """Check if most pixels have about the same luminance."""
    return _luminance_peak_ratio(image) >= UNIFORM_BACKGROUND_RATIO


def is_blank(image: QImage) -> bool:
    """Check if (nearly) all pixels have the same luminance, so there is no text."""
    return _luminance_peak_ratio(image) >= BLANK_RATIO


def preprocess_variants(
    image: QImage,
    resize_factor: float | None,
    padding: int | None,
    *,
    max_binarized: int = 2,
) -> dict[Variant, QImage]:
    """Create the original and (where useful) binarized variants of the image.

    The original variant is always included. Binarized variants are only included,
    if the background is not plain and the ratio of their foreground pixels makes it
    plausible that they show text. All variants have the same dimensions, so
    positions of detected words can be compared between them.

    With max_binarized=1 (e.g. on machines with few CPU cores), only the variant
    contrasting with the background is created: light text on dark backgrounds,
    dark text on light backgrounds.
    """
    image = image.convertToFormat(QImage.Format.Format_RGB32)
    if resize_factor:
        image = resize_image(image, factor=resize_factor)

    variants: dict[Variant, QImage] = {Variant.ORIGINAL: image}

    if has_uniform_background(image):
        logger.debug("Uniform background, skip binarized variants")
    else:
        # Binarize after resizing: on the larger image, the threshold separates text
        # from busy backgrounds more precisely (measured on outlined text on photos).
        dark_background = _has_dark_background(image)
        create_light = max_binarized >= 2 or dark_background  # noqa: PLR2004
        create_dark = max_binarized >= 2 or not dark_background  # noqa: PLR2004

        if create_light and (
            light := binarize(image, LIGHT_TEXT_THRESHOLD, light_text=True)
        ):
            variants[Variant.LIGHT_TEXT] = light

        if create_dark and (
            dark := binarize(image, DARK_TEXT_THRESHOLD, light_text=False)
        ):
            variants[Variant.DARK_TEXT] = dark

    if padding:
        variants = {
            k: add_padding(
                v,
                padding=padding,
                # Binarized variants always have a white background
                color=None if k == Variant.ORIGINAL else QColor(255, 255, 255),
            )
            for k, v in variants.items()
        }

    return variants
