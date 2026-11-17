import sys
import argparse

from PyQt5 import QtCore, QtWidgets
from application_context import ApplicationContext
from config import load_config
from utils.color_scheme import apply_color_scheme
from utils.window_placement import WindowPlacementManager
from view.custom_ui_components.main_control_bar import UiMainWindow


class QtLogStream(QtCore.QObject):
    text_written = QtCore.pyqtSignal(str)

    def __init__(self, original_stream, parent=None):
        super().__init__(parent)
        self.__original_stream = original_stream

    def write(self, text):
        self.__original_stream.write(text)
        self.text_written.emit(text)

    def flush(self):
        self.__original_stream.flush()

def main(config_path=None):
    app = QtWidgets.QApplication(sys.argv)
    config = load_config(config_path) if config_path is not None else load_config()
    if "--server" in sys.argv:
        from installer.wizard import ServerLauncher
        from pathlib import Path

        apply_color_scheme(app, config.color_scheme)
        launcher = ServerLauncher(Path(config.server_jar_path).parent)
        launcher.show()
        return app.exec_()
    apply_color_scheme(app, config.color_scheme)
    context = ApplicationContext(config=config)
    window_placement = WindowPlacementManager(app)
    MainWindow = QtWidgets.QMainWindow()

    ui = UiMainWindow(MainWindow, context, context.message_container,
                      max_log_size_bytes=config.max_log_size_bytes)
    ui.dashboard_edges.remember_state()
    original_stdout = sys.stdout
    original_stderr = sys.stderr
    stdout_stream = QtLogStream(original_stdout, MainWindow)
    stderr_stream = QtLogStream(original_stderr, MainWindow)
    stdout_stream.text_written.connect(ui.append_log_text)
    stderr_stream.text_written.connect(ui.append_log_text)
    sys.stdout = stdout_stream
    sys.stderr = stderr_stream
    try:
        ui.start()
        exit_code = app.exec_()
    finally:
        ui.startup_progress.worker.wait()
        context.close()
        sys.stdout = original_stdout
        sys.stderr = original_stderr
    return exit_code


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="SubSpace desktop client")
    parser.add_argument("--config", help="Client properties path (defaults to beside the executable).")
    parser.add_argument("--server", action="store_true", help="Open the installed server launcher.")
    arguments = parser.parse_args()
    sys.exit(main(arguments.config))
