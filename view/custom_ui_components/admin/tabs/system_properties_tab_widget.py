from PyQt5 import QtWidgets, QtGui
from PyQt5.QtCore import pyqtSlot, QTimer, Qt, QThread, pyqtSignal
from PyQt5.QtWidgets import QTabWidget

from controller.admin_controller import AdminController
from controller.data_transfer_objects.system_properties import SystemProperties
from view.custom_ui_components.admin.welcome_editor import WelcomeEditWindow
from view.custom_ui_components.custom_ui_controls.button_flow_layout import ButtonFlowLayout
from view.custom_ui_components.custom_ui_controls.drag_and_drop_viewer import DragAndDropViewer, encode_image


class SystemPropertiesSaveWorker(QThread):
    encoded = pyqtSignal(object)
    sent = pyqtSignal(bool)
    failed = pyqtSignal(str)

    def __init__(self, controller, previous, updated, images, parent):
        super().__init__(parent)
        self.controller = controller
        self.previous = previous
        self.updated = updated
        self.images = images

    def run(self):
        try:
            for current, setter, image, remove in self.images:
                value = None if remove else encode_image(image)
                if value == "" and current[1] is None:
                    value = None
                setter(current[0], value)
            self.encoded.emit((self.updated.get_system_banner()[1], self.updated.get_owner_avatar()[1]))
            self.sent.emit(self.controller.update_system_properties(self.previous, self.updated))
        except (OSError, ValueError, RuntimeError) as error:
            self.failed.emit(str(error))


class SystemPropertiesTab(QtWidgets.QWidget):

    def __init__(self, tab_widget: QTabWidget, admin_controller: AdminController, welcome_editor: WelcomeEditWindow):
        super().__init__()
        self.__controller = admin_controller
        self.system_properties = None
        self.save_worker = None
        self.save_confirmed = False
        self.setObjectName("system_tab")
        self.setAcceptDrops(True)
        self.is_accepting_user_input = False
        self.welcome_editor = welcome_editor
        welcome_editor.setVisible(False)

        system_info_submit_button = QtWidgets.QPushButton(self)
        self.system_info_submit_button = system_info_submit_button
        system_info_submit_button.setObjectName("system_info_submit_button")
        system_info_submit_button.setText("Submit")
        system_info_submit_button.clicked.connect(self.update_system_properties)

        welcome_button = QtWidgets.QPushButton(self)
        self.welcome_button = welcome_button
        welcome_button.setObjectName("welcome_button")
        welcome_button.setText("Edit Welcome")
        welcome_button.clicked.connect(self.open_welcome_editor)

        group_box = QtWidgets.QGroupBox(self)
        group_box.setObjectName("groupBox")
        group_box.setTitle("System Properties")

        system_name_label = QtWidgets.QLabel(group_box)
        system_name_label.setObjectName("system_name_label")
        system_name_label.setText("System Name: ")

        system_name_edit = QtWidgets.QPlainTextEdit(group_box)
        self.system_name_edit = system_name_edit
        system_name_edit.setObjectName("system_name_edit")

        system_description_label = QtWidgets.QLabel(group_box)
        system_description_label.setObjectName("system_description_label")
        system_description_label.setText("Description: ")

        system_description_edit = QtWidgets.QPlainTextEdit(group_box)
        self.system_description_edit = system_description_edit
        system_description_edit.setObjectName("system_description_edit")

        system_info_label = QtWidgets.QLabel(group_box)
        system_info_label.setObjectName("system_info_label")
        system_info_label.setText("System Info: ")

        system_info_edit = QtWidgets.QPlainTextEdit(group_box)
        self.system_info_edit = system_info_edit
        system_info_edit.setObjectName("system_info_edit")

        version_label = QtWidgets.QLabel(group_box)
        version_label.setObjectName("version_label")
        version_label.setText("Subspace Version: ")

        version_text = QtWidgets.QLabel(group_box)
        self.version_text = version_text
        version_text.setObjectName("version_text")
        version_text.setText("No version info found")

        system_banner_label = QtWidgets.QLabel(group_box)
        system_banner_label.setObjectName("system_banner_label")
        system_banner_label.setText("System Banner: ")

        system_banner_view = DragAndDropViewer(group_box)
        self.system_banner_view = system_banner_view
        system_banner_view.setObjectName("system_banner_view")
        system_banner_view.setAcceptDrops(True)

        owner_name_label = QtWidgets.QLabel(group_box)
        owner_name_label.setObjectName("owner_name_label")
        owner_name_label.setText("Owner Name: ")

        owner_avatar_label = QtWidgets.QLabel(group_box)
        owner_avatar_label.setObjectName("owner_avatar_label")
        owner_avatar_label.setText("Owner Avatar: ")

        owner_avatar_view = DragAndDropViewer(group_box)
        self.owner_avatar_view = owner_avatar_view
        owner_avatar_view.setObjectName("owner_avatar_view")
        owner_avatar_view.setAcceptDrops(True)

        owner_name_edit = QtWidgets.QPlainTextEdit(group_box)
        self.owner_name_edit = owner_name_edit
        owner_name_edit.setObjectName("owner_name_edit")

        layout = QtWidgets.QVBoxLayout(self)
        scroll = QtWidgets.QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
        scroll.setWidget(group_box)
        layout.addWidget(scroll, 1)
        form = QtWidgets.QFormLayout(group_box)
        form.setFieldGrowthPolicy(QtWidgets.QFormLayout.AllNonFixedFieldsGrow)
        image_labels = []
        for name, label, viewer in (("system_banner", system_banner_label, system_banner_view),
                                    ("owner_avatar", owner_avatar_label, owner_avatar_view)):
            remove_checkbox = QtWidgets.QCheckBox("Remove Image", group_box)
            remove_checkbox.setObjectName("remove_{}_checkbox".format(name))
            remove_checkbox.setToolTip("Check to remove this image when you click Submit. Uncheck to keep it.")
            remove_checkbox.toggled.connect(viewer.setDisabled)
            setattr(self, "remove_{}_checkbox".format(name), remove_checkbox)
            image_label = QtWidgets.QWidget(group_box)
            image_label_layout = QtWidgets.QVBoxLayout(image_label)
            image_label_layout.setContentsMargins(0, 0, 0, 0)
            image_label_layout.addWidget(label)
            image_label_layout.addWidget(remove_checkbox)
            image_labels.append(image_label)
        for label, field in ((system_name_label, system_name_edit),
                             (system_description_label, system_description_edit),
                             (system_info_label, system_info_edit),
                             (version_label, version_text),
                             (image_labels[0], system_banner_view),
                             (owner_name_label, owner_name_edit),
                             (image_labels[1], owner_avatar_view)):
            form.addRow(label, field)
        for field in (system_name_edit, owner_name_edit):
            field.setFixedHeight(36)
        for field in (system_description_edit, system_info_edit):
            field.setFixedHeight(field.sizeHint().height() // 3)
        version_text.setWordWrap(True)
        system_banner_view.setMinimumSize(160, 100)
        owner_avatar_view.setMinimumSize(100, 100)
        buttons = ButtonFlowLayout()
        buttons.addWidget(system_info_submit_button)
        buttons.addWidget(welcome_button)
        layout.addLayout(buttons)
        self.save_status = QtWidgets.QLabel(self)
        self.save_status.setWordWrap(True)
        layout.addWidget(self.save_status)
        self.__controller.system_properties_save_completed.connect(self.save_completed)
        QtWidgets.QApplication.instance().aboutToQuit.connect(self.wait_for_save)
        self.save_timer = QTimer(self)
        self.save_timer.setSingleShot(True)
        self.save_timer.setInterval(15000)
        self.save_timer.timeout.connect(
            lambda: self.save_completed(False, "No save confirmation received from the server"))

        tab_widget.addTab(self, "System")

        self.__controller.system_props_model.system_properties_model_changed.connect(self.system_properties_change)
        self.__controller.get_system_properties()

    @pyqtSlot()
    def system_properties_change(self):
        self.is_accepting_user_input = False

        self.system_properties = self.__controller.system_props_model.contents
        self.remove_system_banner_checkbox.setChecked(False)
        self.remove_owner_avatar_checkbox.setChecked(False)

        self.system_name_edit.setPlainText(self.system_properties.get_system_name()[1])
        self.system_description_edit.setPlainText(self.system_properties.get_description()[1])
        self.system_info_edit.setPlainText(self.system_properties.get_system_information()[1])
        self.version_text.setText(self.system_properties.get_subspace_version()[1])

        if self.system_properties.get_system_banner()[1] is not None:
            self.system_banner_view.base64_to_image(self.system_properties.get_system_banner()[1])
        else:
            self.system_banner_view.clear_image()

        self.owner_name_edit.setPlainText(self.system_properties.get_owner_name()[1])
        if self.system_properties.get_owner_avatar()[1] is not None:
            self.owner_avatar_view.base64_to_image(self.system_properties.get_owner_avatar()[1])
        else:
            self.owner_avatar_view.clear_image()

        self.is_accepting_user_input = True

    def update_system_properties(self):
        if self.is_accepting_user_input and self.save_worker is None:

            self.is_accepting_user_input = False
            self.save_confirmed = False
            self.system_info_submit_button.setEnabled(False)
            self.save_status.setText("Preparing and sending system properties...")
            new_system_properties = SystemProperties()

            new_system_properties.set_system_name(
                self.system_properties.get_system_name()[0], self.system_name_edit.toPlainText())
            new_system_properties.set_description(
                self.system_properties.get_description()[0], self.system_description_edit.toPlainText())
            new_system_properties.set_system_information(
                self.system_properties.get_system_information()[0], self.system_info_edit.toPlainText())
            new_system_properties.set_owner_name(
                self.system_properties.get_owner_name()[0], self.owner_name_edit.toPlainText())
            try:
                images = []
                for current, setter, viewer, checkbox in (
                        (self.system_properties.get_system_banner(), new_system_properties.set_system_banner,
                         self.system_banner_view, self.remove_system_banner_checkbox),
                        (self.system_properties.get_owner_avatar(), new_system_properties.set_owner_avatar,
                         self.owner_avatar_view, self.remove_owner_avatar_checkbox)):
                    # QPixmap stays on the GUI thread; the implicitly shared QImage
                    # snapshot can be encoded safely by the worker.
                    image = viewer.ddi.pixmap.toImage() if viewer.ddi.pixmap is not None else QtGui.QImage()
                    images.append((current, setter, image, checkbox.isChecked()))
            except (OSError, ValueError, RuntimeError) as error:
                self.save_completed(False, str(error))
                return
            worker = SystemPropertiesSaveWorker(
                self.__controller, self.system_properties, new_system_properties, images, self)
            viewers = (self.system_banner_view, self.owner_avatar_view)
            self.save_image_keys = [viewer.ddi.pixmap.cacheKey() if viewer.ddi.pixmap is not None else None
                                    for viewer in viewers]
            worker.encoded.connect(self.images_encoded)
            self.save_worker = worker
            worker.sent.connect(self.save_sent)
            worker.failed.connect(lambda error: self.save_completed(False, error))
            worker.finished.connect(self.save_worker_finished)
            worker.start()

    @pyqtSlot(object)
    def images_encoded(self, values):
        for viewer, value, key in zip(
                (self.system_banner_view, self.owner_avatar_view), values, self.save_image_keys):
            viewer.remember_image_encoding(value, key)

    def save_sent(self, changed):
        if self.save_confirmed:
            return
        if changed:
            self.save_status.setText("Saving...")
            self.save_timer.start()
        else:
            self.save_confirmed = True
            self.save_status.setText("No changes to save.")

    def save_worker_finished(self):
        self.save_worker.deleteLater()
        self.save_worker = None
        if self.save_confirmed:
            self.is_accepting_user_input = True
            self.system_info_submit_button.setEnabled(True)

    def wait_for_save(self):
        if self.save_worker is not None:
            self.save_worker.wait()

    def save_completed(self, success, error):
        self.save_timer.stop()
        self.save_confirmed = True
        self.is_accepting_user_input = self.save_worker is None
        self.system_info_submit_button.setEnabled(self.save_worker is None)
        if success:
            self.save_status.setText("System properties saved.")
        else:
            message = "Save failed: {}. Changes retained; check the connection and retry.".format(error)
            self.save_status.setText(message)
            print(message)

    def open_welcome_editor(self):
        self.welcome_editor.setVisible(True)