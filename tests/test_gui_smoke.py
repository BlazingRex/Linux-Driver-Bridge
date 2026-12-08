import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication

from ldb.gui import MainWindow


def test_main_window_constructs_with_expected_tabs():
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    try:
        assert window.windowTitle() == "Linux Driver Bridge"
        assert window.tabs.count() == 3
        assert window.tabs.tabText(0) == "Hardware"
        assert window.tabs.tabText(1) == "Driver package"
        assert window.tabs.tabText(2) == "Driver analysis"
        assert not window.generate_button.isEnabled()
    finally:
        window.close()
        app.processEvents()
