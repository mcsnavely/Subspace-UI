import pytest
from PyQt6.QtWidgets import QApplication


def pytest_addoption(parser):
    group = parser.getgroup("live SubSpace")
    group.addoption("--live", action="store_true", help="Run isolated real-server / Qt-client tests")
    group.addoption("--live-server-project", help="Path to the SubSpace-Server Gradle project")
    group.addoption("--live-server-jar", help="Use a specific executable server jar")
    group.addoption("--live-build", action="store_true", help="Build the backend bootJar first")
    group.addoption("--live-visible", action="store_true", help="Show the automated Qt windows")
    group.addoption("--live-no-encryption", action="store_true", help="Test unencrypted transport")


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
