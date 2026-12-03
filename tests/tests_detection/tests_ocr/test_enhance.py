from collections import Counter
from pathlib import Path

from PySide6 import QtCore, QtGui

from screentextreader.detection.ocr import enhance

from .hard_backgrounds import hard_background_cases

TESTIMAGES_PATH = Path(__file__).parent / "testimages"


def test_identify_most_frequent_edge_color():
    image = QtGui.QImage(str((TESTIMAGES_PATH / "color.png").resolve()))
    color = enhance._identify_most_frequent_edge_color(image)
    assert color == (0, 0, 255)


def test_identify_most_frequent_edge_color_small_image():
    # GIVEN an image with small dimensions (border < max_sample_size)
    image = QtGui.QImage(str((TESTIMAGES_PATH / "color.png").resolve()))
    image = image.scaled(40, 40)
    # WHEN the most frequent color is identified
    color = enhance._identify_most_frequent_edge_color(image)
    # THEN the result should be correct (blue)
    assert color == (0, 0, 255)


def test_add_padding():
    padding = 33
    img = QtGui.QImage(Path(__file__).parent / "testimages" / "color.png")
    img_pad = enhance.add_padding(img, padding=padding)
    assert img.width() == img_pad.width() - padding * 2
    assert img.height() == img_pad.height() - padding * 2

    points = [(x, 0) for x in range(img_pad.width())]  # top
    points += [(x, img_pad.height() - 1) for x in range(img_pad.width())]  # bottom
    points += [(0, x) for x in range(img_pad.height())]  # left
    points += [(img_pad.width() - 1, x) for x in range(img_pad.height())]  # right

    edge_pixels = enhance._get_pixels(image=img_pad, points=points)
    color_count = Counter(edge_pixels)
    assert set(color_count.keys()) == {(0, 0, 255)}


def test_resize_image():
    factor = 2.5
    img = QtGui.QImage(Path(__file__).parent / "testimages" / "color.png")
    img_result = enhance.resize_image(img.copy(), factor=factor)
    assert img.width() * factor == img_result.width()
    assert img.height() * factor == img_result.height()


def test_preprocess():
    img = QtGui.QImage(Path(__file__).parent / "testimages" / "dark.png")
    factor = 2
    padding = 10
    img_result = enhance.preprocess(img.copy(), resize_factor=factor, padding=padding)
    assert img.width() * factor + padding * 2 == img_result.width()
    assert enhance._get_pixels(image=img_result, points=[(0, 0)])[0] == (0, 0, 0)
    assert enhance._get_pixels(image=img_result, points=[(99, 49)])[0] == (0, 0, 0)


def _image_with_text_pixels(bg: int, fg: int) -> QtGui.QImage:
    """Gray image with a small block of 'text' pixels in a different luminance."""
    img = QtGui.QImage(100, 50, QtGui.QImage.Format.Format_RGB32)
    img.fill(QtGui.QColor(bg, bg, bg))
    painter = QtGui.QPainter(img)
    painter.fillRect(10, 10, 30, 10, QtGui.QColor(fg, fg, fg))
    painter.end()
    return img


def test_binarize_light_text_becomes_black_on_white():
    # GIVEN dark image with light pixels
    img = _image_with_text_pixels(bg=20, fg=240)

    # WHEN binarized for light text
    result = enhance.binarize(img, threshold=170, light_text=True)

    # THEN the light pixels are black, the rest is white
    assert result is not None
    assert result.size() == img.size()
    assert result.pixelColor(15, 15).value() == 0
    assert result.pixelColor(80, 40).value() == 255


def test_binarize_dark_text_becomes_black_on_white():
    img = _image_with_text_pixels(bg=200, fg=30)
    result = enhance.binarize(img, threshold=85, light_text=False)
    assert result is not None
    assert result.pixelColor(15, 15).value() == 0
    assert result.pixelColor(80, 40).value() == 255


def test_binarize_returns_none_for_implausible_foreground():
    # GIVEN an image without any light pixels and one with only light pixels
    dark = _image_with_text_pixels(bg=20, fg=30)
    light = _image_with_text_pixels(bg=240, fg=250)

    # WHEN binarized for light text
    # THEN no variant is created, as it can't contain text
    assert enhance.binarize(dark, threshold=170, light_text=True) is None
    assert enhance.binarize(light, threshold=170, light_text=True) is None


def test_binarize_handles_row_padding():
    # GIVEN an odd width, so grayscale rows are padded in memory
    img = _image_with_text_pixels(bg=20, fg=240).scaled(
        101, 50, mode=QtCore.Qt.TransformationMode.FastTransformation
    )
    result = enhance.binarize(img, threshold=170, light_text=True)
    assert result is not None
    assert result.size() == img.size()


def test_has_uniform_background():
    assert enhance.has_uniform_background(_image_with_text_pixels(bg=255, fg=0))

    gradient_img = QtGui.QImage(256, 20, QtGui.QImage.Format.Format_RGB32)
    painter = QtGui.QPainter(gradient_img)
    gradient = QtGui.QLinearGradient(0, 0, 256, 0)
    gradient.setColorAt(0, QtGui.QColor(0, 0, 0))
    gradient.setColorAt(1, QtGui.QColor(255, 255, 255))
    painter.fillRect(0, 0, 256, 20, gradient)
    painter.end()
    assert not enhance.has_uniform_background(gradient_img)


def test_preprocess_variants_skips_binarization_on_uniform_background():
    img = _image_with_text_pixels(bg=255, fg=0)
    variants = enhance.preprocess_variants(img, resize_factor=2, padding=10)
    assert list(variants) == [enhance.Variant.ORIGINAL]
    assert variants[enhance.Variant.ORIGINAL].width() == 100 * 2 + 10 * 2


def test_preprocess_variants_have_same_size(qapp):
    # GIVEN an image with text on a hard background
    img = hard_background_cases[1].render()  # light outlined text on starfield

    # WHEN variants are created
    variants = enhance.preprocess_variants(img, resize_factor=2, padding=80)

    # THEN there are binarized variants, all with the same dimensions
    assert enhance.Variant.LIGHT_TEXT in variants
    assert len({v.size().toTuple() for v in variants.values()}) == 1


def test_identify_most_frequent_edge_color_is_deterministic():
    # GIVEN an image with many different edge colors
    img = QtGui.QImage(500, 500, QtGui.QImage.Format.Format_RGB32)
    painter = QtGui.QPainter(img)
    for x in range(0, 500, 5):
        painter.fillRect(x, 0, 5, 500, QtGui.QColor(x % 256, 0, 0))
    painter.end()

    # WHEN the color is identified multiple times
    colors = {enhance._identify_most_frequent_edge_color(img) for _ in range(10)}

    # THEN the result is always the same
    assert len(colors) == 1


def test_is_blank():
    blank = QtGui.QImage(300, 50, QtGui.QImage.Format.Format_RGB32)
    blank.fill(QtGui.QColor("white"))
    assert enhance.is_blank(blank)
    assert enhance.is_blank(blank.scaled(1, 1))
    assert not enhance.is_blank(_image_with_text_pixels(bg=255, fg=0))


def test_preprocess_variants_binarized_are_grayscale_with_white_padding(qapp):
    img = hard_background_cases[1].render()
    variants = enhance.preprocess_variants(img, resize_factor=1, padding=10)
    light = variants[enhance.Variant.LIGHT_TEXT]
    assert light.format() == QtGui.QImage.Format.Format_Grayscale8
    assert light.pixelColor(0, 0).value() == 255


def test_preprocess_variants_single_binarized_matches_background(qapp):
    # GIVEN a dark image (light text on starfield)
    dark_img = hard_background_cases[1].render()
    # and a light image (dark text on noisy paper)
    light_img = hard_background_cases[2].render()

    # WHEN only one binarized variant is allowed
    dark_variants = enhance.preprocess_variants(dark_img, 1, 0, max_binarized=1)
    light_variants = enhance.preprocess_variants(light_img, 1, 0, max_binarized=1)

    # THEN the variant contrasting with the background is created
    assert set(dark_variants) == {enhance.Variant.ORIGINAL, enhance.Variant.LIGHT_TEXT}
    assert set(light_variants) == {enhance.Variant.ORIGINAL, enhance.Variant.DARK_TEXT}
