"""Synthetic images with text on difficult backgrounds, for tests and benchmarks.

The images are generated instead of stored, so they are reproducible and free of
copyright concerns.
"""

import random
from collections.abc import Callable
from dataclasses import dataclass

from PySide6 import QtCore, QtGui

TEXT_LINES = [
    "The quick brown fox jumps",
    "over the lazy dog while five",
    "boxing wizards jump quickly.",
]
TEXT = "\n".join(TEXT_LINES)

WIDTH, HEIGHT = 760, 230


@dataclass
class HardBackgroundCase:
    name: str
    draw_background: Callable[[QtGui.QPainter], None]
    text_color: QtGui.QColor
    outline_color: QtGui.QColor | None = None

    def render(self) -> QtGui.QImage:
        image = QtGui.QImage(WIDTH, HEIGHT, QtGui.QImage.Format.Format_RGB32)
        painter = QtGui.QPainter(image)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        self.draw_background(painter)

        font = QtGui.QFont("Georgia")
        font.setPixelSize(40)
        metrics = QtGui.QFontMetrics(font)
        for idx, line in enumerate(TEXT_LINES):
            path = QtGui.QPainterPath()
            path.addText(30, 60 + idx * metrics.lineSpacing(), font, line)
            if self.outline_color:
                painter.strokePath(path, QtGui.QPen(self.outline_color, 4))
            painter.fillPath(path, self.text_color)
        painter.end()
        return image


def _fill(color: QtGui.QColor) -> Callable[[QtGui.QPainter], None]:
    def draw(painter: QtGui.QPainter) -> None:
        painter.fillRect(0, 0, WIDTH, HEIGHT, color)

    return draw


def _starfield(painter: QtGui.QPainter) -> None:
    """Dark blue space with a bright nebula in the center and many stars."""
    gradient = QtGui.QRadialGradient(WIDTH / 2, HEIGHT / 2, WIDTH / 2)
    gradient.setColorAt(0, QtGui.QColor(190, 170, 200))
    gradient.setColorAt(0.35, QtGui.QColor(60, 70, 130))
    gradient.setColorAt(1, QtGui.QColor(5, 10, 35))
    painter.fillRect(0, 0, WIDTH, HEIGHT, gradient)
    rnd = random.Random(42)  # noqa: S311
    for _ in range(1500):
        lum = rnd.randint(120, 255)
        painter.setPen(QtGui.QColor(lum, lum, min(lum + 20, 255)))
        size = rnd.choice([1, 1, 1, 2, 3])
        painter.drawEllipse(
            QtCore.QPointF(rnd.uniform(0, WIDTH), rnd.uniform(0, HEIGHT)), size, size
        )


def _noisy_light(painter: QtGui.QPainter) -> None:
    """Light paper-like texture with blotches."""
    painter.fillRect(0, 0, WIDTH, HEIGHT, QtGui.QColor(225, 215, 190))
    rnd = random.Random(7)  # noqa: S311
    painter.setPen(QtCore.Qt.PenStyle.NoPen)
    for _ in range(400):
        lum = rnd.randint(120, 200)
        painter.setBrush(QtGui.QColor(lum, lum - 10, lum - 30, 110))
        r = rnd.uniform(2, 18)
        painter.drawEllipse(
            QtCore.QPointF(rnd.uniform(0, WIDTH), rnd.uniform(0, HEIGHT)), r, r
        )


def _gradient(painter: QtGui.QPainter) -> None:
    """Background from white to dark gray, so no single threshold fits everywhere."""
    gradient = QtGui.QLinearGradient(0, 0, WIDTH, 0)
    gradient.setColorAt(0, QtGui.QColor(250, 250, 250))
    gradient.setColorAt(1, QtGui.QColor(70, 70, 70))
    painter.fillRect(0, 0, WIDTH, HEIGHT, gradient)


hard_background_cases = [
    HardBackgroundCase(
        name="plain_dark_on_white",
        draw_background=_fill(QtGui.QColor(255, 255, 255)),
        text_color=QtGui.QColor(0, 0, 0),
    ),
    HardBackgroundCase(
        name="light_outlined_on_starfield",
        draw_background=_starfield,
        text_color=QtGui.QColor(245, 245, 245),
        outline_color=QtGui.QColor(20, 20, 40),
    ),
    HardBackgroundCase(
        name="dark_on_noisy_paper",
        draw_background=_noisy_light,
        text_color=QtGui.QColor(25, 20, 15),
    ),
    HardBackgroundCase(
        name="dark_on_gradient",
        draw_background=_gradient,
        text_color=QtGui.QColor(15, 15, 15),
    ),
    HardBackgroundCase(
        name="low_contrast_gray",
        draw_background=_fill(QtGui.QColor(150, 150, 150)),
        text_color=QtGui.QColor(115, 115, 115),
    ),
    HardBackgroundCase(
        name="red_on_green",
        draw_background=_fill(QtGui.QColor(60, 140, 60)),
        text_color=QtGui.QColor(200, 50, 50),
    ),
]
