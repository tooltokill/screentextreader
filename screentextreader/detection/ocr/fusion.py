"""Combine OCR results of differently preprocessed variants of the same image.

Each variant is good at a different kind of text (e.g. dark text on light
background vs. light text on a busy dark background). The results are merged line
by line: for every region of the image, the line with the highest confidence wins.
"""

import logging
from collections.abc import Hashable, Mapping
from dataclasses import dataclass, field
from typing import Any

from screentextreader.detection.ocr.enhance import Variant

logger = logging.getLogger(__name__)

# Lines of additional variants below this mean confidence are ignored. The value is
# rather low, because on hard backgrounds also correct words get a low confidence.
MIN_CONF = 40.0

# When results get merged, lines below this mean confidence are only kept, if another
# variant also detected something at the same place. Otherwise they are most likely
# noise from the background. For the original variant, the threshold is lower to
# never lose text which only the original variant could see (e.g. text with medium
# luminance, which both binarized variants remove).
MIN_CONF_WITHOUT_EVIDENCE: dict[Hashable, float] = {
    Variant.ORIGINAL: 40.0,
    Variant.LIGHT_TEXT: 60.0,
    Variant.DARK_TEXT: 60.0,
}
DEFAULT_MIN_CONF_WITHOUT_EVIDENCE = 60.0

# Two lines are considered the same region, if their intersection covers more than
# this share of the smaller line.
OVERLAP_THRESHOLD = 0.3


@dataclass
class _Line:
    variant: Hashable
    block_num: int
    par_num: int
    words: list[dict] = field(default_factory=list)

    @property
    def num_chars(self) -> int:
        return sum(len(w["text"]) for w in self.words)

    @property
    def conf(self) -> float:
        """Mean confidence, weighted by word length."""
        if not self.num_chars:
            return 0
        return sum(w["conf"] * len(w["text"]) for w in self.words) / self.num_chars

    @property
    def score(self) -> float:
        """Number of confidently recognized characters.

        Using only the confidence would favor fragments: a short, confident part of a
        line would beat the complete line which overlaps with it.
        """
        return self.conf * self.num_chars / 100

    @property
    def left(self) -> int:
        return min(w["left"] for w in self.words)

    @property
    def top(self) -> int:
        return min(w["top"] for w in self.words)

    @property
    def right(self) -> int:
        return max(w["left"] + w["width"] for w in self.words)

    @property
    def bottom(self) -> int:
        return max(w["top"] + w["height"] for w in self.words)

    @property
    def area(self) -> int:
        return max(self.right - self.left, 1) * max(self.bottom - self.top, 1)

    def overlaps(self, other: "_Line") -> bool:
        width = min(self.right, other.right) - max(self.left, other.left)
        height = min(self.bottom, other.bottom) - max(self.top, other.top)
        if width <= 0 or height <= 0:
            return False
        return width * height / min(self.area, other.area) > OVERLAP_THRESHOLD

    @property
    def text(self) -> str:
        return " ".join(w["text"] for w in self.words)


def group_lines(variant: Hashable, words: list[dict]) -> list[_Line]:
    lines: dict[tuple[int, int, int], _Line] = {}
    for word in words:
        key = (word["block_num"], word["par_num"], word["line_num"])
        if key not in lines:
            lines[key] = _Line(
                variant=variant, block_num=word["block_num"], par_num=word["par_num"]
            )
        lines[key].words.append(word)
    return list(lines.values())


def _is_eligible(line: _Line, primary: Hashable, min_conf: float) -> bool:
    if line.variant == primary:
        return True
    has_text = sum(c.isalnum() for c in line.text) >= 2  # noqa: PLR2004
    return has_text and line.conf >= min_conf


def _renumber(lines: list[_Line]) -> list[dict]:
    """Flatten lines into words with consistent block, paragraph and line numbers.

    Lines are expected in reading order. Consecutive lines which belonged to the same
    block (or paragraph) in their source variant keep belonging together.
    """
    words: list[dict] = []
    block_num, par_num, line_num = 0, 0, 0
    prev_block: tuple | None = None
    prev_par: tuple | None = None

    for line in lines:
        block_key = (line.variant, line.block_num)
        par_key = (*block_key, line.par_num)
        if block_key != prev_block:
            block_num += 1
            par_num, line_num = 0, 0
        if par_key != prev_par:
            par_num += 1
            line_num = 0
        line_num += 1
        prev_block, prev_par = block_key, par_key

        words.extend(
            {**w, "block_num": block_num, "par_num": par_num, "line_num": line_num}
            for w in line.words
        )
    return words


def merge(
    results: Mapping[Any, list[dict]],
    primary: Hashable = Variant.ORIGINAL,
    min_conf_without_evidence: Mapping[Any, float] | None = None,
    min_conf: float = MIN_CONF,
) -> list[dict]:
    """Merge words detected in multiple variants into a single list of words.

    Args:
        results: Words (as returned by tesseract.perform_ocr) per variant. All variants
            must have been created from the same image with identical dimensions.
        primary: Key of the reference result, which is changed as little as possible.
        min_conf_without_evidence: Per key, the min. confidence of a line which no
            line of another key overlaps (defaults: MIN_CONF_WITHOUT_EVIDENCE).
        min_conf: Lines of other than the primary result below this mean confidence
            are ignored.

    Returns:
        Words of the best lines in reading order. If no other result improves the
        primary one, the words of the primary result are returned unchanged.
    """
    thresholds = (
        MIN_CONF_WITHOUT_EVIDENCE
        if min_conf_without_evidence is None
        else min_conf_without_evidence
    )
    original_words = results.get(primary, [])

    all_lines = [
        line
        for variant, words in results.items()
        for line in group_lines(variant, words)
    ]
    candidates = [line for line in all_lines if _is_eligible(line, primary, min_conf)]
    # Prefer primary result on equal confidence to change as little as possible
    candidates.sort(key=lambda ln: (ln.score, ln.variant == primary))

    # Greedily take the best lines. Only lines of *different* variants compete for
    # the same region: boxes of adjacent lines of one variant can overlap a lot,
    # e.g. due to descenders or outlines, but they still are separate lines.
    accepted: list[_Line] = []
    for line in reversed(candidates):
        if not any(line.variant != a.variant and line.overlaps(a) for a in accepted):
            accepted.append(line)

    if all(line.variant == primary for line in accepted):
        return original_words

    accepted = [
        ln
        for ln in accepted
        if ln.conf >= thresholds.get(ln.variant, DEFAULT_MIN_CONF_WITHOUT_EVIDENCE)
        or any(o.variant != ln.variant and o.overlaps(ln) for o in all_lines)
    ]
    accepted.sort(key=lambda ln: (ln.top, ln.left))

    logger.debug(
        "Merged OCR lines from variants:\n%s",
        "\n".join(f"[{ln.variant}, {ln.conf:.0f}] {ln.text}" for ln in accepted),
    )
    return _renumber(accepted)
