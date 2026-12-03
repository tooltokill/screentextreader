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


@pytest.mark.parametrize(
    ("languages", "groups"),
    [
        (["eng"], [["eng"]]),
        (["eng", "rus", "deu"], [["eng", "rus", "deu"]]),
        (
            ["eng", "rus", "ara", "chi_sim", "jpn"],
            [["eng", "rus"], ["chi_sim"], ["jpn"], ["ara"]],
        ),
        (["jpn", "chi_tra"], [["chi_tra"], ["jpn"]]),
        (["chi_tra", "eng", "chi_sim"], [["eng"], ["chi_sim"], ["chi_tra"]]),
    ],
)
def test_split_language_groups(languages, groups):
    assert ocr.recognize.split_language_groups(languages) == groups


@pytest.mark.parametrize(
    ("text", "lang", "font", "expected"),
    [
        (
            "Съешь же ещё этих мягких булок",
            "rus",
            "Segoe UI",
            "Съешь же ещё этих мягких булок",
        ),
        ("今日は良い天気です", "jpn", "Yu Gothic", "今日は良い天気です"),
    ],
)
def test_get_text_from_image_picks_best_language_group(
    qapp, tesseract_cmd, text, lang, font, expected
):
    # GIVEN a text in one language, and all bundled languages being used
    if lang not in ocr.tesseract.get_languages(tesseract_cmd, None):
        pytest.skip(f"Language {lang} not installed")
    image = QtGui.QImage(900, 90, QtGui.QImage.Format.Format_RGB32)
    image.fill(QtGui.QColor("white"))
    painter = QtGui.QPainter(image)
    qfont = QtGui.QFont(font)
    qfont.setPixelSize(34)
    painter.setFont(qfont)
    painter.setPen(QtGui.QColor("black"))
    painter.drawText(20, 55, text)
    painter.end()
    languages = ["eng", "rus", "ukr", "deu", "fra", "ara", "chi_sim", "chi_tra", "jpn"]
    installed = ocr.tesseract.get_languages(tesseract_cmd, None)

    # WHEN OCR is performed with all of them
    results = ocr.recognize.get_text_from_image(
        tesseract_bin_path=tesseract_cmd,
        image=image,
        languages=[la for la in languages if la in installed],
        parse=False,
        resize_factor=2,
        padding_size=80,
    )

    # THEN the matching language group is used
    assert "".join(results[0].text.split()) == "".join(expected.split())


def _word_at(text: str, conf: float, top: int, left: int = 10) -> dict:
    return {
        "block_num": 1,
        "par_num": 1,
        "line_num": 1,
        "word_num": 1,
        "left": left,
        "top": top,
        "width": 30 * len(text),
        "height": 30,
        "conf": conf,
        "text": text,
    }


def test_merge_language_groups_keeps_multiple_scripts():
    # GIVEN a Russian line recognized by the first group (which garbles the Chinese
    # line below), and the Chinese line recognized by the Chinese group
    first_group = [
        _word_at("Привет", 95, top=0),
        {**_word_at("FER", 30, top=60), "line_num": 2},
    ]
    chinese_group = [
        _word_at("你好世界", 90, top=60),
        {**_word_at("口口", 55, top=0), "line_num": 2},  # weak garbage
        {**_word_at("噪音", 70, top=200), "line_num": 3},  # noise, no evidence
    ]

    # WHEN the language groups are merged
    words = ocr.recognize._merge_language_groups(
        [first_group, chinese_group], [["rus"], ["chi_sim"]]
    )

    # THEN both scripts are kept, garbage and noise of the CJK model are dropped
    assert [w["text"] for w in words] == ["Привет", "你好世界"]
