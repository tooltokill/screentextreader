from screentextreader.detection.ocr import fusion
from screentextreader.detection.ocr.enhance import Variant


def _word(text: str, conf: float, left: int, top: int, block=1, par=1, line=1) -> dict:
    return {
        "level": 5,
        "page_num": 1,
        "block_num": block,
        "par_num": par,
        "line_num": line,
        "word_num": 1,
        "left": left,
        "top": top,
        "width": 20 * len(text),
        "height": 30,
        "conf": conf,
        "text": text,
    }


def _line_words(text: str, conf: float, top: int, **kwargs) -> list[dict]:
    words, left = [], 10
    for token in text.split():
        words.append(_word(token, conf, left, top, **kwargs))
        left += 20 * len(token) + 15
    return words


def _texts(words: list[dict]) -> list[str]:
    lines: dict[tuple, list[str]] = {}
    for w in words:
        lines.setdefault((w["block_num"], w["par_num"], w["line_num"]), []).append(
            w["text"]
        )
    return [" ".join(ws) for ws in lines.values()]


def test_merge_returns_original_unchanged_if_variants_dont_improve():
    # GIVEN a good original result, and a worse result of another variant
    original = _line_words("Hello world", 95, top=0)
    results = {
        Variant.ORIGINAL: original,
        Variant.LIGHT_TEXT: _line_words("He1lo wor", 70, top=0),
    }

    # WHEN merged
    merged = fusion.merge(results)

    # THEN the original words are returned as they are
    assert merged is original


def test_merge_replaces_garbage_line_by_better_variant():
    # GIVEN an original result with a garbage line, which another variant recognized
    results = {
        Variant.ORIGINAL: [
            *_line_words("Universe please grant", 96, top=0, line=1),
            *_line_words("~ ck to) nena %", 30, top=50, line=2),
        ],
        Variant.LIGHT_TEXT: _line_words("your genes and not to ponder", 90, top=50),
    }

    # WHEN merged
    merged = fusion.merge(results)

    # THEN the garbage line is replaced and the order is kept
    assert _texts(merged) == ["Universe please grant", "your genes and not to ponder"]


def test_merge_keeps_complete_line_over_confident_fragment():
    # GIVEN a complete line and an overlapping, slightly more confident fragment
    results = {
        Variant.ORIGINAL: _line_words("The quick brown fox jumps", 90, top=0),
        Variant.DARK_TEXT: _line_words("The quick", 97, top=0),
    }

    # WHEN merged
    merged = fusion.merge(results)

    # THEN the complete line wins
    assert _texts(merged) == ["The quick brown fox jumps"]


def test_merge_keeps_adjacent_lines_of_same_variant():
    # GIVEN two lines of one variant with strongly overlapping boxes (e.g. outlines)
    first = _line_words("To benefit you", 95, top=0, line=1)
    second = _line_words("your genes and", 75, top=10, line=2)
    results = {
        Variant.ORIGINAL: _line_words("~ x", 20, top=300),
        Variant.LIGHT_TEXT: [*first, *second],
    }

    # WHEN merged
    merged = fusion.merge(results)

    # THEN both lines are kept, while the noise of the original is dropped
    assert _texts(merged) == ["To benefit you", "your genes and"]


def test_merge_ignores_noise_of_variants():
    # GIVEN a variant which only detected noise (low conf / no alphanumeric chars)
    original = _line_words("Plain text", 93, top=0)
    results = {
        Variant.ORIGINAL: original,
        Variant.LIGHT_TEXT: [
            *_line_words("“3,", 99, top=200, line=1),
            *_line_words("Qe CEG", 12, top=300, line=2),
        ],
    }

    # WHEN merged
    merged = fusion.merge(results)

    # THEN the original stays untouched
    assert merged is original


def test_merge_renumbers_blocks_paragraphs_and_lines():
    # GIVEN lines from two variants, each in their own block
    results = {
        Variant.ORIGINAL: _line_words("Title line", 96, top=0, block=1),
        Variant.LIGHT_TEXT: [
            *_line_words("first line", 90, top=100, block=1, line=1),
            *_line_words("second line", 90, top=150, block=1, line=2),
        ],
    }

    # WHEN merged
    merged = fusion.merge(results)

    # THEN the numbering is consistent, so paragraphs & lines can be reconstructed
    numbering = [(w["block_num"], w["par_num"], w["line_num"]) for w in merged]
    assert numbering == [
        (1, 1, 1),
        (1, 1, 1),
        (2, 1, 1),
        (2, 1, 1),
        (2, 1, 2),
        (2, 1, 2),
    ]


def test_merge_handles_empty_results():
    assert fusion.merge({Variant.ORIGINAL: []}) == []
    assert fusion.merge({}) == []


def test_merge_keeps_low_confidence_original_lines_without_replacement():
    # GIVEN a garbled original line, which another variant also detected (but not
    # better), next to a line which another variant recognized better
    results = {
        Variant.ORIGINAL: [
            *_line_words("@ъешьужеещевлихамялких", 0, top=0, line=1),
            *_line_words("боренщузских Да", 33, top=50, line=2),
        ],
        Variant.DARK_TEXT: [
            *_line_words("СЪЭШЛЬ 20э", 5, top=0, line=1),
            *_line_words("французских булок", 60, top=50, line=2),
        ],
    }

    # WHEN merged
    merged = fusion.merge(results)

    # THEN no line is lost compared to the original
    assert _texts(merged) == ["@ъешьужеещевлихамялких", "французских булок"]


def test_merge_drops_low_confidence_original_noise():
    # GIVEN a low confidence original line, where no other variant detected anything
    # (e.g. stars in the background), and a line which another variant recognized
    results = {
        Variant.ORIGINAL: [
            *_line_words("o* 8 d. 6, aa", 20, top=0, line=1),
            *_line_words("~ fox jvmps", 30, top=200, line=2),
        ],
        Variant.LIGHT_TEXT: _line_words("The fox jumps", 90, top=200),
    }

    # WHEN merged
    merged = fusion.merge(results)

    # THEN the noise is dropped
    assert _texts(merged) == ["The fox jumps"]
