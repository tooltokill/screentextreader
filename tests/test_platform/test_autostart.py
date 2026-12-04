import sys

import pytest

from screentextreader.system import autostart


@pytest.mark.skipif(sys.platform != "win32", reason="Windows only")
def test_autostart_enable_disable(monkeypatch):
    # GIVEN a test registry key instead of the real Run key
    monkeypatch.setattr(
        autostart, "_RUN_KEY", r"Software\screentextreader_tests_app\Run"
    )
    import winreg

    winreg.CreateKey(winreg.HKEY_CURRENT_USER, autostart._RUN_KEY).Close()
    monkeypatch.setattr(autostart.sys, "executable", r"C:\Apps\ScreenTextReader.exe")

    try:
        assert not autostart.is_enabled()

        # WHEN enabled
        autostart.set_enabled(True)
        # THEN the app is registered to start in background mode
        assert autostart.is_enabled()
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, autostart._RUN_KEY) as key:
            value, _ = winreg.QueryValueEx(key, autostart._VALUE_NAME)
        assert value == r'"C:\Apps\ScreenTextReader.exe" --background-mode'

        # WHEN disabled (also twice)
        autostart.set_enabled(False)
        autostart.set_enabled(False)
        assert not autostart.is_enabled()
    finally:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, autostart._RUN_KEY)


def test_autostart_not_supported_outside_prebuilt_package(monkeypatch):
    monkeypatch.setattr(autostart.sys, "platform", "linux")
    assert not autostart.is_supported()
    assert not autostart.is_enabled()
    autostart.set_enabled(True)  # no-op
