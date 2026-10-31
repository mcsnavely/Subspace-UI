import pytest
from PyQt5.QtWidgets import QApplication


@pytest.fixture(autouse=True)
def isolate_button_visibility_filter():
    """ApplicationContext installs an app-wide filter; keep it from hiding buttons in later tests."""
    app = QApplication.instance()
    already_installed = app is not None and hasattr(app, "_enabled_button_visibility")
    yield
    app = QApplication.instance()
    if app is None or already_installed:
        return
    visibility = getattr(app, "_enabled_button_visibility", None)
    if visibility is not None:
        app.removeEventFilter(visibility)
        del app._enabled_button_visibility
