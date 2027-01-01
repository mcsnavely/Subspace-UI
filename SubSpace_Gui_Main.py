# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import sys
import argparse

from PyQt6 import QtCore, QtWidgets
from application_context import ApplicationContext
from config import DEFAULT_CONFIG_PATH, load_config
from utils.color_scheme import apply_color_scheme
from utils.legal_notice import startup_notice_lines
from utils.version import UI_VERSION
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

def write_startup_notice(stream):
    """Writes the copyright notice to the console and, once redirected, to the Application Log panel."""
    for line in startup_notice_lines("SubSpace", UI_VERSION):
        stream.write(line + "\n")
    stream.flush()


def main(config_path=None):
    app = QtWidgets.QApplication(sys.argv)
    config = load_config(config_path) if config_path is not None else load_config()
    apply_color_scheme(app, config.color_scheme)
    context = ApplicationContext(config=config)
    window_placement = WindowPlacementManager(app)
    MainWindow = QtWidgets.QMainWindow()
    window_placement.center_popups_on(MainWindow)

    ui = UiMainWindow(MainWindow, context, context.message_container,
                      max_log_size_bytes=config.max_log_size_bytes,
                      config_path=config_path if config_path is not None else DEFAULT_CONFIG_PATH)
    original_stdout = sys.stdout
    original_stderr = sys.stderr
    stdout_stream = QtLogStream(original_stdout, MainWindow)
    stderr_stream = QtLogStream(original_stderr, MainWindow)
    stdout_stream.text_written.connect(ui.append_log_text)
    stderr_stream.text_written.connect(ui.append_log_text)
    sys.stdout = stdout_stream
    sys.stderr = stderr_stream
    try:
        write_startup_notice(sys.stdout)
        ui.start()
        exit_code = app.exec()
    finally:
        ui.startup_progress.worker.wait()
        context.close()
        sys.stdout = original_stdout
        sys.stderr = original_stderr
    return exit_code


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="SubSpace desktop client")
    parser.add_argument("--config", help="Client properties path (defaults to beside the executable).")
    arguments = parser.parse_args()
    sys.exit(main(arguments.config))
