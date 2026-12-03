"""Render ScreenTextReader's icons and installer images.

The motif: a dashed selection frame around lines of text.

Usage: python bundle/make_icons.py
"""

import struct
from pathlib import Path

from PySide6 import QtCore, QtGui

ROOT = Path(__file__).resolve().parents[1]
ICONS_PATH = ROOT / "screentextreader" / "resources" / "icons"
IMGS_PATH = ROOT / "bundle" / "imgs"

ACCENT = QtGui.QColor("#12A89A")
DARK_TOP = QtGui.QColor("#3A4049")
DARK_BOTTOM = QtGui.QColor("#1C2026")
WHITE = QtGui.QColor("#FFFFFF")
BLACK = QtGui.QColor("#000000")


def _new_image(width: int, height: int) -> QtGui.QImage:
    image = QtGui.QImage(width, height, QtGui.QImage.Format.Format_ARGB32)
    image.fill(QtCore.Qt.GlobalColor.transparent)
    return image


def _draw_motif(
    painter: QtGui.QPainter,
    rect: QtCore.QRectF,
    frame_color: QtGui.QColor,
    line_color: QtGui.QColor,
    outline: QtGui.QColor | None = None,
) -> None:
    """Dashed selection frame with three text lines inside, scaled to rect."""
    s = rect.width()
    x, y = rect.x(), rect.y()

    # Text lines (last one shorter)
    line_h = s * 0.09
    lines = [
        QtCore.QRectF(x + s * 0.26, y + s * 0.33, s * 0.48, line_h),
        QtCore.QRectF(x + s * 0.26, y + s * 0.47, s * 0.48, line_h),
        QtCore.QRectF(x + s * 0.26, y + s * 0.61, s * 0.30, line_h),
    ]
    for line in lines:
        if outline is not None:
            painter.setPen(QtGui.QPen(outline, s * 0.035))
        else:
            painter.setPen(QtCore.Qt.PenStyle.NoPen)
        painter.setBrush(line_color)
        painter.drawRoundedRect(line, line_h / 2, line_h / 2)

    # Dashed selection frame
    frame = QtCore.QRectF(x + s * 0.14, y + s * 0.18, s * 0.72, s * 0.64)
    if outline is not None:
        pen = QtGui.QPen(outline, s * 0.11)
        pen.setDashPattern([1.6, 0.9])
        painter.setPen(pen)
        painter.setBrush(QtCore.Qt.BrushStyle.NoBrush)
        painter.drawRect(frame)
    pen = QtGui.QPen(frame_color, s * 0.06)
    pen.setDashPattern([2.6, 1.6])
    painter.setPen(pen)
    painter.setBrush(QtCore.Qt.BrushStyle.NoBrush)
    painter.drawRect(frame)


def app_icon(size: int) -> QtGui.QImage:
    """Dark rounded square with the motif (application icon)."""
    image = _new_image(size, size)
    painter = QtGui.QPainter(image)
    painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
    gradient = QtGui.QLinearGradient(0, 0, 0, size)
    gradient.setColorAt(0, DARK_TOP)
    gradient.setColorAt(1, DARK_BOTTOM)
    painter.setPen(QtCore.Qt.PenStyle.NoPen)
    painter.setBrush(gradient)
    margin = size * 0.03
    rect = QtCore.QRectF(margin, margin, size - 2 * margin, size - 2 * margin)
    painter.drawRoundedRect(rect, size * 0.18, size * 0.18)
    _draw_motif(painter, rect, frame_color=ACCENT, line_color=WHITE)
    painter.end()
    return image


def symbol_icon(
    size: int, color: QtGui.QColor, outline: QtGui.QColor | None
) -> QtGui.QImage:
    """Motif without background (tray & notification icons)."""
    image = _new_image(size, size)
    painter = QtGui.QPainter(image)
    painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
    _draw_motif(
        painter,
        QtCore.QRectF(0, 0, size, size),
        frame_color=color,
        line_color=color,
        outline=outline,
    )
    painter.end()
    return image


def installer_image(width: int, height: int, with_icon: bool) -> QtGui.QImage:
    """White installer background/banner with the icon on the left."""
    image = QtGui.QImage(width, height, QtGui.QImage.Format.Format_RGB32)
    image.fill(WHITE)
    painter = QtGui.QPainter(image)
    painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
    if with_icon:
        # WiX shows the dialog text on the right part of the background image
        side = min(height * 0.5, width * 0.28)
        icon = app_icon(int(side))
        painter.drawImage(int(width * 0.04), int((height - side) / 2), icon)
    # Accent bar at the bottom
    painter.fillRect(0, height - max(3, height // 60), width, height, ACCENT)
    painter.end()
    return image


def write_ico(path: Path, images: list[QtGui.QImage]) -> None:
    """Write a multi-size .ico file with PNG compressed entries."""
    entries = []
    for image in images:
        buffer = QtCore.QBuffer()
        buffer.open(QtCore.QIODevice.OpenModeFlag.WriteOnly)
        image.save(buffer, "PNG")
        entries.append((image.width(), image.height(), bytes(buffer.data())))

    header = struct.pack("<HHH", 0, 1, len(entries))
    offset = len(header) + 16 * len(entries)
    directory, data = b"", b""
    for width, height, png in entries:
        directory += struct.pack(
            "<BBBBHHII",
            width % 256,  # 0 means 256
            height % 256,
            0,
            0,
            1,
            32,
            len(png),
            offset + len(data),
        )
        data += png
    path.write_bytes(header + directory + data)


def main() -> None:
    app = QtGui.QGuiApplication([])  # noqa: F841 # required for QPainter

    ICONS_PATH.mkdir(parents=True, exist_ok=True)
    IMGS_PATH.mkdir(parents=True, exist_ok=True)

    app_icon(256).save(str(ICONS_PATH / "screentextreader.png"))
    symbol_icon(256, WHITE, outline=BLACK).save(str(ICONS_PATH / "tray.png"))
    symbol_icon(256, ACCENT, outline=BLACK).save(str(ICONS_PATH / "tray_done.png"))
    symbol_icon(256, ACCENT, outline=None).save(str(ICONS_PATH / "notification.png"))

    sizes = [16, 24, 32, 48, 64, 128, 256]
    write_ico(IMGS_PATH / "screentextreader.ico", [app_icon(s) for s in sizes])
    write_ico(IMGS_PATH / "screentextreader_install.ico", [app_icon(s) for s in sizes])
    app_icon(512).save(str(IMGS_PATH / "screentextreader.png"))
    installer_image(493, 312, with_icon=True).save(
        str(IMGS_PATH / "screentextreader_install_bg.bmp")
    )
    installer_image(493, 58, with_icon=False).save(
        str(IMGS_PATH / "screentextreader_install_top.bmp")
    )


if __name__ == "__main__":
    main()
