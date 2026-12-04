"""Global hotkey to start a capture from any application (Windows only)."""

import ctypes
import logging
import sys
from collections.abc import Callable
from ctypes import wintypes

from PySide6 import QtCore

logger = logging.getLogger(__name__)

HOTKEY_TEXT = "Ctrl+Alt+T"

_WM_HOTKEY = 0x0312
_MOD_ALT = 0x0001
_MOD_CONTROL = 0x0002
_MOD_NOREPEAT = 0x4000
_VK_T = 0x54
_HOTKEY_ID = 0x5354  # Any id, unique within this application

# Messages Qt passes to native event filters on Windows (thread & window messages)
_WINDOWS_MSG_TYPES = {b"windows_generic_MSG", b"windows_dispatcher_MSG"}


class _HotkeyEventFilter(QtCore.QAbstractNativeEventFilter):
    def __init__(self, callback: Callable[[], None]) -> None:
        super().__init__()
        self.callback = callback

    def nativeEventFilter(  # noqa: N802 # ty: ignore[incompatible-method-override]
        self, event_type: QtCore.QByteArray | bytes, message: int
    ) -> tuple[bool, int]:
        if bytes(event_type) in _WINDOWS_MSG_TYPES:  # ty: ignore[invalid-argument-type]
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == _WM_HOTKEY and msg.wParam == _HOTKEY_ID:
                logger.debug("Global hotkey %s pressed", HOTKEY_TEXT)
                # Run outside of the native event handling
                QtCore.QTimer.singleShot(0, self.callback)
                return True, 0
        return False, 0


class GlobalHotkey:
    """Register Ctrl+Alt+T system-wide and call `callback` when it is pressed.

    Works only while the application is running (e.g. in the system tray). On other
    platforms than Windows, nothing is registered.
    """

    def __init__(
        self, app: QtCore.QCoreApplication, callback: Callable[[], None]
    ) -> None:
        self.app = app
        self.registered = False
        self._filter = _HotkeyEventFilter(callback)

        if sys.platform != "win32":
            return

        user32 = ctypes.windll.user32
        self.registered = bool(
            user32.RegisterHotKey(
                None, _HOTKEY_ID, _MOD_CONTROL | _MOD_ALT | _MOD_NOREPEAT, _VK_T
            )
        )
        if self.registered:
            app.installNativeEventFilter(self._filter)
            logger.debug("Registered global hotkey %s", HOTKEY_TEXT)
        else:
            logger.warning(
                "Could not register global hotkey %s, it is probably used by "
                "another application.",
                HOTKEY_TEXT,
            )

    def unregister(self) -> None:
        if not self.registered:
            return
        self.app.removeNativeEventFilter(self._filter)
        ctypes.windll.user32.UnregisterHotKey(None, _HOTKEY_ID)
        self.registered = False
