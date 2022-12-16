from PyQt5 import QtWidgets

from ApplicationRegistry import ApplicationRegistry
from main_control_bar import UiMainWindow


# make this an executable stand-alone
if __name__ == "__main__":
    import sys

    ApplicationRegistry(use_encryption=True)

    app = QtWidgets.QApplication(sys.argv)
    MainWindow = QtWidgets.QMainWindow()
    ui = UiMainWindow(MainWindow)
    MainWindow.show()
    sys.exit(app.exec_())
