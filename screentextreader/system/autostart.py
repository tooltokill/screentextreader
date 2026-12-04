"""Start the prebuilt Windows app together with Windows (per user)."""

import contextlib
import logging
import sys

logger = logging.getLogger(__name__)

_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
_VALUE_NAME = "ScreenTextReader"


def is_supported() -> bool:
    """Only the installed Windows app has a stable executable to start."""
    from screentextreader.system import info

    return sys.platform == "win32" and info.is_briefcase_package()


def _command() -> str:
    from screentextreader.system import info

    # The launcher of the prebuilt app is next to the "app" folder of the package
    exe = info.get_package_root() / "ScreenTextReader.exe"
    return f'"{exe if exe.is_file() else sys.executable}" --background-mode'


def is_enabled() -> bool:
    if sys.platform != "win32":
        return False
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY) as key:
            value, _ = winreg.QueryValueEx(key, _VALUE_NAME)
    except OSError:
        return False
    return value == _command()


def set_enabled(enabled: bool) -> None:
    if sys.platform != "win32":
        return
    import winreg

    with winreg.OpenKey(
        winreg.HKEY_CURRENT_USER, _RUN_KEY, 0, winreg.KEY_SET_VALUE
    ) as key:
        if enabled:
            winreg.SetValueEx(key, _VALUE_NAME, 0, winreg.REG_SZ, _command())
            logger.debug("Enabled start with Windows")
        else:
            with contextlib.suppress(FileNotFoundError):
                winreg.DeleteValue(key, _VALUE_NAME)
            logger.debug("Disabled start with Windows")
