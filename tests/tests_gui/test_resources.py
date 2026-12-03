from importlib import resources as importlib_resources
from pathlib import Path
from xml.etree import ElementTree as ET

from PySide6 import QtGui

from screentextreader.gui import resources


def test_resources_complete(qtbot):
    icons_path = (
        Path(str(importlib_resources.files("screentextreader.resources"))) / "icons"
    )
    icon_files = [f.name for f in icons_path.glob("*.png")]

    tree = ET.parse(icons_path / "resources.qrc")  # noqa: S314
    root = tree.getroot()
    qresource = root.find("qresource")
    assert qresource is not None
    icons_qrc = [el.text for el in qresource.findall("file")]

    assert set(icons_qrc) == set(icon_files)

    for icon in icons_qrc:
        if icon is None:
            continue
        stem = icon.split(".")[0]
        assert QtGui.QIcon(f":{stem}").availableSizes(), stem


def test_cleanup_resources():
    resources.qCleanupResources()
    resources.qInitResources()


def test_all_icon_can_be_loaded(qapp):
    icons_path = (
        Path(str(importlib_resources.files("screentextreader.resources"))) / "icons"
    )
    icon_names = [f.stem for f in icons_path.glob("*.png")]

    for icon in icon_names:
        qicon = QtGui.QIcon(f":{icon}")
        assert qicon
        assert len(qicon.availableSizes()) >= 1
