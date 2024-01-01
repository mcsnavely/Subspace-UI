from PyQt5 import QtWidgets

from application_context import ApplicationContext
from view.custom_ui_components.main_control_bar import UiMainWindow

# make this an executable stand-alone
if __name__ == "__main__":
    import sys

    context = ApplicationContext(use_encryption=True)
    app = QtWidgets.QApplication(sys.argv)
    MainWindow = QtWidgets.QMainWindow()

    ui = UiMainWindow(MainWindow, context, context.message_container)
    MainWindow.show()
    sys.exit(app.exec_())
