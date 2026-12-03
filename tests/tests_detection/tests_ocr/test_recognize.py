from difflib import SequenceMatcher

import pytest
from PySide6 import QtGui

from screentextreader.detection import ocr

from .hard_backgrounds import TEXT, hard_background_cases
from .testcases import testcases


@pytest.mark.parametrize("testcase", testcases)
def test_remove_spaces_in_chi(testcase, tesseract_cmd):
    image = QtGui.QImage(testcase.image_path)
    results = ocr.recognize.get_text_from_image(
        tesseract_bin_path=tesseract_cmd,
        image=image,
        languages=testcase.lang.split(","),
    )

    assert len(results) == 1
    result = results[0]

    similarity = SequenceMatcher(None, result.text, testcase.transformed).ratio()

    is_equal = 1
    assert pytest.approx(similarity, abs=0.15) == is_equal, (
        result.text,
        testcase.transformed,
    )


@pytest.mark.parametrize(
    "case", hard_background_cases, ids=[c.name for c in hard_background_cases]
)
def test_get_text_from_image_on_hard_backgrounds(case, tesseract_cmd, qapp):
    # GIVEN text rendered on a difficult background
    image = case.render()

    # WHEN OCR is performed (with the same preprocessing as ScreenTextReader uses)
    results = ocr.recognize.get_text_from_image(
        tesseract_bin_path=tesseract_cmd,
        image=image,
        languages="eng",
        parse=False,
        resize_factor=2,
        padding_size=80,
    )

    # THEN the text is recognized (nearly) correctly
    text = " ".join(results[0].text.split())
    similarity = SequenceMatcher(None, text, TEXT.replace("\n", " ")).ratio()
    assert similarity >= 0.9, text


def _line_shaped_image(width: int = 200, height: int = 50) -> QtGui.QImage:
    """White image with some dark 'text' pixels."""
    image = QtGui.QImage(width, height, QtGui.QImage.Format.Format_RGB32)
    image.fill(QtGui.QColor("white"))
    painter = QtGui.QPainter(image)
    painter.fillRect(10, 15, width // 2, height // 3, QtGui.QColor("black"))
    painter.end()
    return image


def _fake_word(text: str, conf: float) -> dict:
    return {
        "block_num": 1,
        "par_num": 1,
        "line_num": 1,
        "word_num": 1,
        "left": 0,
        "top": 0,
        "width": 10,
        "height": 10,
        "conf": conf,
        "text": text,
    }


@pytest.mark.parametrize(
    ("single_line_words", "expected_text"),
    [
        ([_fake_word("found", 90)], "found"),
        ([_fake_word("garbage", 20)], ""),
        ([], ""),
    ],
)
def test_get_text_from_image_single_line_fallback(
    monkeypatch, single_line_words, expected_text
):
    # GIVEN Tesseract finds nothing in automatic mode, but maybe in single line mode
    calls = []

    def fake_perform_ocr(tesseract_bin_path, image, args):
        psm = args[args.index("--psm") + 1]
        calls.append(psm)
        return single_line_words if psm == "7" else []

    monkeypatch.setattr(ocr.tesseract, "perform_ocr", fake_perform_ocr)
    image = _line_shaped_image()

    # WHEN OCR is performed
    results = ocr.recognize.get_text_from_image(
        tesseract_bin_path="tesseract", image=image, languages="ara", parse=False
    )

    # THEN the single line mode is tried, and only a confident result is used
    assert calls == ["3", "7"]
    assert results[0].text == expected_text


def test_get_text_from_image_no_fallback_if_text_found(monkeypatch):
    calls = []

    def fake_perform_ocr(tesseract_bin_path, image, args):
        calls.append(args[args.index("--psm") + 1])
        return [_fake_word("text", 95)]

    monkeypatch.setattr(ocr.tesseract, "perform_ocr", fake_perform_ocr)
    image = _line_shaped_image()

    ocr.recognize.get_text_from_image(
        tesseract_bin_path="tesseract", image=image, languages="eng", parse=False
    )

    assert calls == ["3"]


@pytest.mark.parametrize(
    "image",
    [
        _line_shaped_image(width=100, height=100),  # not line shaped
        QtGui.QImage(),  # null image
    ],
)
def test_get_text_from_image_no_fallback_for_non_line_images(monkeypatch, image):
    calls = []

    def fake_perform_ocr(tesseract_bin_path, image, args):
        calls.append(args[args.index("--psm") + 1])
        return []

    monkeypatch.setattr(ocr.tesseract, "perform_ocr", fake_perform_ocr)

    ocr.recognize.get_text_from_image(
        tesseract_bin_path="tesseract", image=image, languages="eng", parse=False
    )

    assert "7" not in calls


def test_get_text_from_image_no_fallback_for_blank_image(monkeypatch):
    calls = []

    def fake_perform_ocr(tesseract_bin_path, image, args):
        calls.append(args[args.index("--psm") + 1])
        return []

    monkeypatch.setattr(ocr.tesseract, "perform_ocr", fake_perform_ocr)
    image = QtGui.QImage(300, 50, QtGui.QImage.Format.Format_RGB32)
    image.fill(QtGui.QColor("white"))

    ocr.recognize.get_text_from_image(
        tesseract_bin_path="tesseract", image=image, languages="eng", parse=False
    )

    assert calls == ["3"]
