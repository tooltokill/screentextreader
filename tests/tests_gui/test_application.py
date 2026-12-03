import pytest

from screentextreader.detection import ocr
from screentextreader.gui.settings import Settings


def test_debug_language_manager_is_deactivated(qapp):
    assert not qapp._DEBUG_LANGUAGE_MANAGER


@pytest.mark.parametrize(
    ("active", "available", "sanitized"),
    [
        ("eng", ["eng"], ["eng"]),
        (["eng"], ["deu"], ["deu"]),
        (["eng"], ["afr", "eng"], ["eng"]),
        (["eng"], ["afr", "deu"], ["afr"]),
        (["deu", "eng"], ["afr", "deu"], ["deu"]),
        (["afr", "deu", "eng"], ["afr", "ben", "deu"], ["afr", "deu"]),
    ],
)
def test_sanitize_active_language(qapp, monkeypatch, active, available, sanitized):
    monkeypatch.setattr(ocr.tesseract, "get_languages", lambda **kwargs: available)
    settings = Settings(organization="screentextreader_TEST")
    try:
        settings.setValue("language", active)
        qapp.settings = settings
        qapp.installed_languages = available
        qapp._sanitize_language_setting()
        assert settings.value("language") == sanitized
    finally:
        for k in settings.allKeys():
            settings.remove(k)


@pytest.mark.parametrize(
    ("cli_languages", "installed", "expected"),
    [
        (None, ["eng", "rus", "deu"], ["eng", "rus", "deu"]),
        ("rus", ["eng", "rus"], ["rus"]),
        (["deu", "xyz"], ["eng", "deu"], ["deu"]),
        (["xyz"], ["eng", "rus"], ["eng", "rus"]),
        # English first, right-to-left & CJK last, no non-language data files
        (
            None,
            ["ara", "chi_sim", "deu", "eng", "osd", "rus", "spa"],
            ["eng", "rus", "deu", "spa", "ara", "chi_sim"],
        ),
        # Order given on the command line is kept
        (["chi_sim", "eng"], ["chi_sim", "eng"], ["chi_sim", "eng"]),
    ],
)
def test_get_ocr_languages(qapp, monkeypatch, cli_languages, installed, expected):
    monkeypatch.setattr(qapp, "cli_languages", cli_languages)
    monkeypatch.setattr(qapp, "installed_languages", installed)
    assert qapp._get_ocr_languages() == expected
