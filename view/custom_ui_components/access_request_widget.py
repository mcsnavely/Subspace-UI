from PyQt5 import QtWidgets
from PyQt5.QtCore import QRegExp
from PyQt5.QtGui import QRegExpValidator
from PyQt5.QtWidgets import QHBoxLayout, QVBoxLayout, QPushButton, QFormLayout, QLineEdit, QPlainTextEdit


# Field Types:
# 	STRING FieldTypeEnum = iota + 1
# 	TEXT
# 	INTEGER
# 	FLOAT
# 	EMAIL

class AccessRequestWindow(QtWidgets.QWidget):
    def __init__(self, access_request_controller, form_dict):
        super().__init__()
        self.__access_request_controller = access_request_controller
        self.__form_data = form_dict

        self.setMinimumSize(400, 200)
        self.setMaximumSize(512, 800)
        self.setWindowTitle("Access Request")

        window_layout = QVBoxLayout(self)
        form_layout = QFormLayout(self)
        window_layout.addLayout(form_layout)
        self.setLayout(window_layout)

        self.populate_form(form_layout)

        button_layout = QHBoxLayout(self)
        window_layout.addLayout(button_layout)

        self.submit_button = QPushButton(self)
        self.submit_button.setText("Submit")
        button_layout.addWidget(self.submit_button)

        self.cancel_button = QPushButton(self)
        self.cancel_button.setText("Cancel")
        button_layout.addWidget(self.cancel_button)

    def populate_form(self, form_layout):
        print("form dictionary\n---\n", self.__form_data)

        for row in self.__form_data["Fields"]:
            if row["Type"] == 1 or row["Type"] == 3 or row["Type"] == 4 or row["Type"] == 5:    # string input
                form_input = QLineEdit(self)
                form_input.setText(row["Value"])
                form_layout.addRow(row["Name"], form_input)
                if row["Pattern"] is not None and len(row["Pattern"]) > 0:
                    validator = QRegExpValidator(QRegExp(row["Pattern"]), form_input)
                    form_input.setValidator(validator)
            elif row["Type"] == 2:  # test area
                form_input = QPlainTextEdit(self)
                form_input.setPlainText(row["Value"])
                form_layout.addRow(row["Name"], form_input)


