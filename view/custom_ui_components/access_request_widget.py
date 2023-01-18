from PyQt5 import QtWidgets
from PyQt5.QtCore import QRegExp, pyqtSlot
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
        self.form_fields = None

        self.setMinimumSize(400, 200)
        self.setMaximumSize(512, 800)
        self.setWindowTitle("Access Request")

        window_layout = QVBoxLayout()
        self.form_layout = QFormLayout()
        window_layout.addLayout(self.form_layout)
        self.setLayout(window_layout)

        self.populate_form()

        button_layout = QHBoxLayout()
        window_layout.addLayout(button_layout)

        self.submit_button = QPushButton(self)
        self.submit_button.setText("Submit")
        button_layout.addWidget(self.submit_button)
        self.submit_button.clicked.connect(self.submit_form)

        self.cancel_button = QPushButton(self)
        self.cancel_button.setText("Cancel")
        button_layout.addWidget(self.cancel_button)
        self.cancel_button.clicked.connect(self.cancel_submit)

        self.__access_request_controller.registration_form_model.registration_status_changed.connect(self.received_response)

    def populate_form(self):
        print("form dictionary\n---\n", self.__form_data)
        self.form_fields = []
        for row in self.__form_data["Fields"]:
            if row["Type"] == 1 or row["Type"] == 3 or row["Type"] == 4 or row["Type"] == 5:    # string input
                form_input = QLineEdit(self)
                form_input.setText(row["Value"])
                self.form_layout.addRow(row["Name"], form_input)
                self.form_fields.append(form_input)
                if row["Pattern"] is not None and len(row["Pattern"]) > 0:
                    validator = QRegExpValidator(QRegExp(row["Pattern"]), form_input)
                    form_input.setValidator(validator)
            elif row["Type"] == 2:      # test area
                form_input = QPlainTextEdit(self)
                form_input.setPlainText(row["Value"])
                self.form_layout.addRow(row["Name"], form_input)
                self.form_fields.append(form_input)

    def cancel_submit(self):
        self.hide()

    def submit_form(self):
        form_name_values = []
        i = 0

        for field in self.form_fields:
            if isinstance(field, QLineEdit):
                form_name_values.append((self.__form_data["Fields"][i]["Name"], field.text(), self.__form_data["Fields"][i]["Type"],
                                         self.__form_data["Fields"][i]["Pattern"]))
            elif isinstance(field, QPlainTextEdit):
                form_name_values.append((self.__form_data["Fields"][i]["Name"], field.toPlainText(), self.__form_data["Fields"][i]["Type"],
                                         self.__form_data["Fields"][i]["Pattern"]))
            i += 1
        self.__access_request_controller.submit_access_request(form_name_values)

    @pyqtSlot()
    def received_response(self):
        if self.__access_request_controller.registration_form_model.is_accepted:
            self.setVisible(False)
        else:
            print(self.__access_request_controller.registration_form_model.error_message)
            error_message = self.__access_request_controller.registration_form_model.error_message
            i = 0

            for field_data in self.__form_data["Fields"]:
                if error_message.find(field_data["Name"]) > -1:
                    self.form_fields[i].setFocus()
                    break
                i += 1
