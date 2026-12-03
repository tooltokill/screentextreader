from PySide6 import QtGui, QtWidgets

from screentextreader.gui import menu_button


def test_show_introduction(qtbot, menu_btn):
    # GIVEN a button with a generated menu
    #   and a certain menu item
    menu_btn.menu().aboutToShow.emit()

    show_introduction_action = menu_btn.findChild(QtGui.QAction, "show_introduction")
    assert "introduction" in show_introduction_action.text().lower()

    # WHEN the menu item entry is clicked
    # THEN the corresponding signal is emitted
    with qtbot.waitSignal(menu_btn.com.on_show_introduction, timeout=1000) as result:
        show_introduction_action.trigger()
    assert result.signal_triggered


def test_enable_language_manager(qtbot, menu_btn):
    # GIVEN a button with a generated menu
    #   and a certain menu item
    menu_btn.menu().aboutToShow.emit()

    language_action = menu_btn.findChild(QtGui.QAction, "manage_languages")
    assert "add/remove" in language_action.text()

    # WHEN the menu item entry is clicked
    # THEN the corresponding signal is emitted
    with qtbot.wait_signal(menu_btn.com.on_manage_languages, timeout=1000) as result:
        language_action.trigger()
    assert result.signal_triggered


def test_disable_language_manager(monkeypatch, menu_btn_without_lang_man):
    menu_btn = menu_btn_without_lang_man
    messages_shown = []

    def _mocked_show_message_box(text):
        messages_shown.append(text)

    monkeypatch.setattr(menu_btn, "_show_message_box", _mocked_show_message_box)
    menu_btn.menu().aboutToShow.emit()

    language_action = menu_btn.findChild(QtGui.QAction, "show_help_languages")
    assert "need more" in language_action.text()

    language_action.trigger()
    assert "please refer to the documentation" in messages_shown[0].lower()


def test_languages_section_lists_installed_languages(menu_btn):
    menu_btn.installed_languages = ["eng", "rus", "deu"]
    menu_btn.menu().aboutToShow.emit()

    action = menu_btn.findChild(QtGui.QAction, "installed_languages")
    assert action.text() == "eng, rus, deu"
    assert not action.isEnabled()


def test_close_triggered(qtbot, menu_btn):
    menu_btn.menu().aboutToShow.emit()

    action = menu_btn.findChild(QtGui.QAction, "close")
    with qtbot.wait_signal(menu_btn.com.on_close, timeout=1000):
        action.trigger()


def test_open_url_triggered(qtbot, menu_btn):
    menu_btn.menu().aboutToShow.emit()

    action_group = menu_btn.findChild(QtGui.QActionGroup, "website_group")
    for action in action_group.children():
        if not action.isEnabled():
            continue
        with qtbot.wait_signal(menu_btn.com.on_open_url, timeout=1000):
            action.trigger()


def test_detection_group(menu_btn):
    menu_btn.menu().aboutToShow.emit()

    settings_group = menu_btn.findChild(QtGui.QActionGroup, "detection_group")
    for action in settings_group.children():
        action.trigger()
        setting_value = bool(menu_btn.settings.value(action.objectName(), type=bool))
        assert setting_value == action.isChecked()


def test_settings_group(menu_btn):
    menu_btn.menu().aboutToShow.emit()

    settings_group = menu_btn.findChild(QtGui.QActionGroup, "settings_group")
    for action in settings_group.children():
        action.trigger()
        setting_value = menu_btn.settings.value(action.objectName(), type=bool)
        assert setting_value == action.isChecked()


def test_show_message_box(qapp, monkeypatch, menu_btn):
    # GIVEN a menu button and a mocked QMessageBox.exec() method
    exec_args = []

    def mocked_exec(cls):
        exec_args.append(cls)

    monkeypatch.setattr(menu_button.QtWidgets.QMessageBox, "exec", mocked_exec)

    # WHEN the message box method is called
    test_message = "Some message box text"
    menu_btn._show_message_box(text=test_message)

    # THEN the message box's exec method should be called
    #   and the message box text should be set to the text provided as argument
    #   and a valid icon pixmap (with dimensions) should be set
    message_box = exec_args[0]
    assert isinstance(message_box, QtWidgets.QMessageBox)
    assert message_box.text() == test_message
    assert message_box.iconPixmap().width() > 0
    assert message_box.iconPixmap().height() > 0


def test_need_more_languages_triggers_messagebox(
    qapp, monkeypatch, menu_btn_without_lang_man
):
    # GIVEN a menu_btn
    menu_btn = menu_btn_without_lang_man
    exec_args = []

    def mocked_exec(cls):
        exec_args.append(cls)

    monkeypatch.setattr(menu_button.QtWidgets.QMessageBox, "exec", mocked_exec)

    # WHEN this menu is shown
    #   and it has a 'Need more?'-languages entry
    #   and that entry is clicked
    menu_btn.menu().aboutToShow.emit()
    language_action = menu_btn.findChild(QtGui.QAction, "show_help_languages")
    assert "need more" in language_action.text()
    language_action.trigger()

    # THEN a message box should be shown
    message_box = exec_args[0]
    assert isinstance(message_box, QtWidgets.QMessageBox)
    assert "please refer to the documentation" in message_box.text()
