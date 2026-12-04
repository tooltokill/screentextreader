import ctypes
import sys

import pytest

from screentextreader.gui import hotkey


@pytest.mark.skipif(sys.platform != "win32", reason="Windows only")
def test_hotkey_event_filter_calls_callback(qapp):
    # GIVEN the event filter is installed
    calls = []
    event_filter = hotkey._HotkeyEventFilter(lambda: calls.append(True))
    qapp.installNativeEventFilter(event_filter)

    try:
        # WHEN Windows posts the hotkey message to this thread
        kernel32 = ctypes.windll.kernel32
        user32 = ctypes.windll.user32
        thread_id = kernel32.GetCurrentThreadId()
        user32.PostThreadMessageW(thread_id, hotkey._WM_HOTKEY, hotkey._HOTKEY_ID, 0)
        user32.PostThreadMessageW(thread_id, hotkey._WM_HOTKEY, 999, 0)  # other id
        qapp.processEvents()
        qapp.processEvents()  # callback is queued via a timer

        # THEN the callback is called once (only for our hotkey id)
        assert calls == [True]
    finally:
        qapp.removeNativeEventFilter(event_filter)


def test_global_hotkey_unregister_is_safe_when_not_registered(qapp, monkeypatch):
    monkeypatch.setattr(hotkey.sys, "platform", "linux")
    global_hotkey = hotkey.GlobalHotkey(qapp, lambda: None)
    assert not global_hotkey.registered
    global_hotkey.unregister()
