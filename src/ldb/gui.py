"""Linux Driver Bridge desktop interface."""
from __future__ import annotations

from pathlib import Path

import json
import sys

from PySide6.QtCore import QThread, Signal, Qt
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QInputDialog,
    QGroupBox,
    QPushButton,
    QTabWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from .driver_database import analyse_driver_knowledge
from .hardware import scan_hardware
from .inf_parser import parse_inf
from .exe_extractor import extract_exe
from .package_inspector import inspect_package, resolve_package_dependencies
from .source_generator import generate_usb_driver, generate_pci_driver, get_install_sections
from .virtual_testing import virtual_test, build_test


RUFUS_STYLE = """
QWidget {
    background-color: #f0f0f0;
    color: #202020;
    font-family: "Segoe UI", "Noto Sans", sans-serif;
    font-size: 9pt;
}
QMainWindow { background-color: #f0f0f0; }
QLabel { background: transparent; }
QTabWidget::pane {
    background: #f0f0f0;
    border: 1px solid #b8b8b8;
    top: -1px;
}
QTabBar::tab {
    background: #e6e6e6;
    color: #202020;
    border: 1px solid #b8b8b8;
    border-bottom: none;
    padding: 7px 16px;
    margin-right: 2px;
    min-width: 92px;
}
QTabBar::tab:selected {
    background: #ffffff;
    border-top: 2px solid #1683d8;
    padding-top: 6px;
}
QTabBar::tab:hover:!selected { background: #f7f7f7; }
QGroupBox {
    background: #f0f0f0;
    border: 1px solid #bdbdbd;
    border-radius: 3px;
    margin-top: 10px;
    padding: 10px 9px 8px 9px;
    font-weight: 600;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 9px;
    padding: 0 4px;
    background: #f0f0f0;
}
QPushButton {
    background: #f7f7f7;
    color: #202020;
    border: 1px solid #adadad;
    border-radius: 2px;
    padding: 6px 12px;
    min-height: 20px;
}
QPushButton:hover {
    background: #eaf4fc;
    border-color: #0078d7;
}
QPushButton:pressed { background: #dcecf9; }
QPushButton:disabled { color: #929292; background: #ededed; border-color: #d0d0d0; }
QPushButton#primaryButton {
    background: #0078d7;
    color: #ffffff;
    border: 1px solid #006cc1;
    font-weight: 600;
}
QPushButton#primaryButton:hover { background: #1687e3; }
QPushButton#primaryButton:pressed { background: #0068b8; }
QTreeWidget, QTextEdit {
    background: #ffffff;
    alternate-background-color: #f5f8fb;
    color: #202020;
    border: 1px solid #b8b8b8;
    selection-background-color: #cce8ff;
    selection-color: #111111;
    outline: 0;
}
QTreeWidget::item { padding: 3px 2px; }
QHeaderView::section {
    background: #e9e9e9;
    color: #202020;
    padding: 5px 7px;
    border: none;
    border-right: 1px solid #c8c8c8;
    border-bottom: 1px solid #b8b8b8;
    font-weight: 600;
}
QTextEdit { font-family: "Consolas", "DejaVu Sans Mono", monospace; font-size: 9pt; }
QStatusBar {
    background: #e9e9e9;
    color: #454545;
    border-top: 1px solid #c7c7c7;
}
QStatusBar::item { border: none; }
QScrollBar:vertical { background: #eeeeee; width: 13px; margin: 0; }
QScrollBar::handle:vertical { background: #c5c5c5; min-height: 24px; border: 2px solid #eeeeee; }
QScrollBar::handle:vertical:hover { background: #a9a9a9; }
QScrollBar:horizontal { background: #eeeeee; height: 13px; margin: 0; }
QScrollBar::handle:horizontal { background: #c5c5c5; min-width: 24px; border: 2px solid #eeeeee; }
"""


class ScanThread(QThread):
    completed = Signal(str, object)
    failed = Signal(str)

    def __init__(self, mode: str):
        super().__init__()
        self.mode = mode

    def run(self):
        try:
            inventory = scan_hardware()

            if self.mode == "scan":
                self.completed.emit("scan", inventory)
            else:
                report = analyse_driver_knowledge(inventory)
                self.completed.emit("drivers", report)

        except Exception as exc:
            self.failed.emit(str(exc))


class BuildThread(QThread):
    completed = Signal(object)
    failed = Signal(str)

    def __init__(self, project_dir: str):
        super().__init__()
        self.project_dir = project_dir

    def run(self):
        try:
            self.completed.emit(build_test(self.project_dir))
        except Exception as exc:
            self.failed.emit(str(exc))


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        self.setWindowTitle("Linux Driver Bridge")
        self.resize(940, 650)
        self.setMinimumSize(780, 540)
        self.scan_thread = None
        self.last_package_report = None
        self.last_generated_project = None
        self.build_thread = None

        root = QWidget()
        layout = QVBoxLayout(root)
        layout.setContentsMargins(12, 10, 12, 8)
        layout.setSpacing(8)

        # Compact title area, inspired by Rufus's practical utility layout.
        header = QHBoxLayout()
        title_stack = QVBoxLayout()
        title_stack.setSpacing(1)
        heading = QLabel("Linux Driver Bridge")
        heading.setStyleSheet("font-size: 17pt; font-weight: 600; color: #202020;")
        subtitle = QLabel("Inspect Windows drivers and create Linux-native driver scaffolds")
        subtitle.setStyleSheet("font-size: 9pt; color: #555555;")
        title_stack.addWidget(heading)
        title_stack.addWidget(subtitle)
        header.addLayout(title_stack)
        header.addStretch()
        version_label = QLabel("0.6.1")
        version_label.setStyleSheet("color: #666666; font-size: 9pt;")
        header.addWidget(version_label, 0,  Qt.AlignmentFlag.AlignBottom)
        layout.addLayout(header)

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(False)

        # Hardware page
        hardware_page = QWidget()
        hardware_layout = QVBoxLayout(hardware_page)
        hardware_layout.setContentsMargins(10, 10, 10, 10)
        hardware_layout.setSpacing(8)

        hardware_group = QGroupBox("System hardware")
        hardware_group_layout = QVBoxLayout(hardware_group)
        controls = QHBoxLayout()
        self.scan_button = QPushButton("Scan hardware")
        self.scan_button.clicked.connect(lambda: self.start_task("scan"))
        self.driver_button = QPushButton("Analyse Linux drivers")
        self.driver_button.clicked.connect(lambda: self.start_task("drivers"))
        controls.addWidget(self.scan_button)
        controls.addWidget(self.driver_button)
        controls.addStretch()

        self.device_count = QLabel("No hardware scan loaded yet")
        self.device_count.setStyleSheet("font-weight: 600; color: #333333;")
        self.device_table = QTreeWidget()
        self.device_table.setHeaderLabels(
            ["Bus", "Device / Interface", "Hardware ID / Modalias", "Kernel driver", "Address"]
        )
        self.device_table.setAlternatingRowColors(True)
        self.device_table.setEditTriggers(QTreeWidget.EditTrigger.NoEditTriggers)
        self.device_table.setUniformRowHeights(True)
        self.device_table.header().setStretchLastSection(True)
        self.device_table.setColumnWidth(0, 95)
        self.device_table.setColumnWidth(1, 210)
        self.device_table.setColumnWidth(2, 270)
        self.device_table.setColumnWidth(3, 145)
        hardware_group_layout.addLayout(controls)
        hardware_group_layout.addWidget(self.device_count)
        hardware_group_layout.addWidget(self.device_table)
        hardware_layout.addWidget(hardware_group)
        self.tabs.addTab(hardware_page, "Hardware")

        # Driver package page: one compact workflow from import to validation.
        inf_page = QWidget()
        inf_layout = QVBoxLayout(inf_page)
        inf_layout.setContentsMargins(10, 10, 10, 10)
        inf_layout.setSpacing(8)

        import_group = QGroupBox("Driver package")
        import_layout = QVBoxLayout(import_group)
        import_layout.setSpacing(7)
        import_buttons = QHBoxLayout()
        self.package_button = QPushButton("Open driver folder…")
        self.package_button.clicked.connect(self.open_package)
        self.exe_button = QPushButton("Extract Windows EXE…")
        self.exe_button.clicked.connect(self.open_exe)
        self.inf_button = QPushButton("Open INF file…")
        self.inf_button.clicked.connect(self.open_inf)
        import_buttons.addWidget(self.package_button)
        import_buttons.addWidget(self.exe_button)
        import_buttons.addWidget(self.inf_button)
        import_layout.addLayout(import_buttons)

        self.generate_button = QPushButton("Generate Linux driver scaffold…")
        self.generate_button.setObjectName("primaryButton")
        self.generate_button.clicked.connect(self.generate_from_package)
        self.generate_button.setEnabled(False)
        import_layout.addWidget(self.generate_button)

        validation_group = QGroupBox("Test generated project")
        validation_layout = QHBoxLayout(validation_group)
        self.virtual_test_button = QPushButton("Offline device test…")
        self.virtual_test_button.clicked.connect(self.run_virtual_test)
        self.build_test_button = QPushButton("Build check…")
        self.build_test_button.clicked.connect(self.run_build_test)
        validation_layout.addWidget(self.virtual_test_button)
        validation_layout.addWidget(self.build_test_button)
        validation_layout.addStretch()

        output_group = QGroupBox("Operation details")
        output_layout = QVBoxLayout(output_group)
        self.inf_output = QTextEdit()
        self.inf_output.setReadOnly(True)
        self.inf_output.setPlaceholderText(
            "Open a Windows driver package or INF file. Inspection and operation results will appear here."
        )
        output_layout.addWidget(self.inf_output)

        inf_layout.addWidget(import_group)
        inf_layout.addWidget(validation_group)
        inf_layout.addWidget(output_group, 1)
        self.tabs.addTab(inf_page, "Driver package")

        # Driver analysis page
        analysis_page = QWidget()
        analysis_layout = QVBoxLayout(analysis_page)
        analysis_layout.setContentsMargins(10, 10, 10, 10)
        analysis_layout.setSpacing(8)

        analysis_group = QGroupBox("Linux driver matches")
        analysis_group_layout = QVBoxLayout(analysis_group)
        self.analysis_summary = QLabel("Run driver analysis from the Hardware tab to inspect Linux driver matches.")
        self.analysis_summary.setStyleSheet("font-weight: 600; color: #333333;")
        self.analysis_tree = QTreeWidget()
        self.analysis_tree.setHeaderLabels([
            "Device / Target", "Status / Confidence", "Driver candidates", "Details"
        ])
        self.analysis_tree.setAlternatingRowColors(True)
        self.analysis_tree.setEditTriggers(QTreeWidget.EditTrigger.NoEditTriggers)
        self.analysis_tree.setUniformRowHeights(True)
        self.analysis_tree.setColumnWidth(0, 260)
        self.analysis_tree.setColumnWidth(1, 155)
        self.analysis_tree.setColumnWidth(2, 210)
        self.analysis_tree.setColumnWidth(3, 280)
        analysis_group_layout.addWidget(self.analysis_summary)
        analysis_group_layout.addWidget(self.analysis_tree)
        analysis_layout.addWidget(analysis_group)
        self.tabs.addTab(analysis_page, "Driver analysis")

        layout.addWidget(self.tabs, 1)
        self.setCentralWidget(root)
        self.statusBar().showMessage("Ready")

    def start_task(self, mode: str):
        if self.scan_thread is not None:
            return

        self.scan_button.setEnabled(False)
        self.driver_button.setEnabled(False)
        self.statusBar().showMessage("Working...")

        self.scan_thread = ScanThread(mode)
        self.scan_thread.completed.connect(self.task_completed)
        self.scan_thread.failed.connect(self.task_failed)
        self.scan_thread.finished.connect(self.task_finished)
        self.scan_thread.start()

    def task_completed(self, mode: str, data: dict):
        if mode == "scan":
            devices = data.get("devices", [])
            self.device_count.setText(
                f"{len(devices)} hardware devices detected"
            )

            self.device_table.clear()

            for device in devices:
                driver = device.get("kernel_driver") or "Not directly bound"

                parent = QTreeWidgetItem([
                    str(device.get("bus", "")),
                    str(device.get("description", "")),
                    str(device.get("hardware_id", "")),
                    str(driver),
                    str(device.get("address", "")),
                ])

                self.device_table.addTopLevelItem(parent)

                for interface in device.get("interfaces", []):
                    number = str(interface.get("number", "?"))
                    class_code = str(interface.get("class", ""))
                    subclass = str(interface.get("subclass", ""))
                    protocol = str(interface.get("protocol", ""))

                    description = f"Interface {number}"
                    if class_code:
                        description += f" (class {class_code})"

                    interface_driver = (
                        interface.get("kernel_driver")
                        or interface.get("driver")
                        or "Not directly bound"
                    )

                    interface_item = QTreeWidgetItem([
                        "USB interface",
                        description,
                        str(interface.get("modalias", "")),
                        str(interface_driver),
                        str(device.get("address", "")),
                    ])

                    interface_item.setToolTip(
                        1,
                        f"Class: {class_code or 'Unknown'}\n"
                        f"Subclass: {subclass or 'Unknown'}\n"
                        f"Protocol: {protocol or 'Unknown'}"
                    )

                    parent.addChild(interface_item)

            self.device_table.expandAll()

            self.statusBar().showMessage("Hardware scan completed")
            self.tabs.setCurrentIndex(0)

        elif mode == "drivers":
            results = data.get("results", [])
            self.analysis_tree.clear()

            bound_count = 0
            generic_usb_count = 0
            candidate_count = 0
            no_candidate_count = 0

            for result in results:
                device = result.get("device", {})
                targets = result.get("targets", [])
                bound = result.get("bound_driver")
                bus = device.get("bus", "")

                candidates_exist = any(
                    target.get("candidates") for target in targets
                )

                if bound and bound != "usb":
                    status = "Bound"
                    bound_count += 1
                elif bound == "usb":
                    status = "Generic USB layer"
                    generic_usb_count += 1
                elif candidates_exist:
                    status = "Candidate found"
                else:
                    status = "Needs investigation"

                if candidates_exist:
                    candidate_count += 1
                else:
                    no_candidate_count += 1

                parent = QTreeWidgetItem([
                    str(device.get("description", "Unknown device")),
                    status,
                    str(bound or "None"),
                    f"{len(targets)} target(s)",
                ])

                self.analysis_tree.addTopLevelItem(parent)

                for target in targets:
                    modules = [
                        candidate.get("module", "Unknown")
                        for candidate in target.get("candidates", [])
                    ]

                    target_item = QTreeWidgetItem([
                        str(target.get("target", "Unknown target")),
                        str(target.get("confidence", "Unknown")),
                        ", ".join(modules) if modules else "No candidate",
                        str(target.get("modalias", "")),
                    ])

                    parent.addChild(target_item)

                    for candidate in target.get("candidates", []):
                        firmware = candidate.get("firmware", [])
                        candidate_item = QTreeWidgetItem([
                            "Candidate module",
                            "Alias match",
                            str(candidate.get("module", "Unknown")),
                            str(candidate.get("source", "")),
                        ])

                        if firmware:
                            candidate_item.setToolTip(
                                3,
                                "Firmware references:\n" +
                                "\n".join(firmware)
                            )

                        target_item.addChild(candidate_item)

            self.analysis_summary.setText(
                f"{len(results)} devices analysed  |  "
                f"{bound_count} bound drivers  |  "
                f"{generic_usb_count} generic USB  |  "
                f"{candidate_count} with candidates  |  "
                f"{no_candidate_count} without candidates"
            )

            self.analysis_summary.setToolTip(
                "These are independent counts. A device can have a "
                "bound driver and still have candidate matches, or "
                "have no candidate match despite using a generic "
                "USB layer."
            )

            self.analysis_tree.expandAll()
            self.statusBar().showMessage("Driver analysis completed")
            self.tabs.setCurrentIndex(2)

    def task_failed(self, message: str):
        QMessageBox.critical(
            self, "LDB operation failed", message
        )
        self.statusBar().showMessage("Operation failed")

    def task_finished(self):
        self.scan_button.setEnabled(True)
        self.driver_button.setEnabled(True)
        self.scan_thread = None

    def open_package(self):
        directory = QFileDialog.getExistingDirectory(
            self,
            "Select a Windows driver package folder",
            "",
        )

        if not directory:
            return

        self.last_package_report = None
        self.generate_button.setEnabled(False)
        try:
            result = inspect_package(directory)

            inf_results = []
            for item in result.get("files", []):
                if item.get("extension") != ".inf":
                    continue

                inf_path = Path(directory) / item["relative_path"]

                try:
                    inf_data = parse_inf(inf_path)
                    inf_results.append({
                        "file": item["relative_path"],
                        "inf": inf_data,
                        "dependencies": resolve_package_dependencies(directory, inf_data),
                    })
                except (OSError, ValueError) as exc:
                    inf_results.append({
                        "file": item["relative_path"],
                        "error": str(exc),
                    })

            result["inf_analysis"] = inf_results
            self.last_package_report = result
            self.generate_button.setEnabled(any(entry.get("inf") for entry in inf_results))

            self.inf_output.setPlainText(
                json.dumps(result, indent=2)
            )

            self.tabs.setCurrentIndex(1)
            self.statusBar().showMessage(
                f"Inspected driver package: {Path(directory).name}"
            )

        except (OSError, ValueError) as exc:
            QMessageBox.critical(
                self, "Package inspection failed", str(exc)
            )

    def open_exe(self):
        filename, _ = QFileDialog.getOpenFileName(
            self,
            "Select a Windows installer EXE",
            "",
            "Windows executables (*.exe);;All files (*)",
        )

        if not filename:
            return

        self.last_package_report = None
        self.generate_button.setEnabled(False)
        destination = QFileDialog.getExistingDirectory(
            self,
            "Select an empty extraction destination folder",
            str(Path(filename).parent),
        )

        if not destination:
            return

        try:
            extraction = extract_exe(filename, destination)

            if extraction.get("status") != "success":
                self.inf_output.setPlainText(
                    json.dumps(extraction, indent=2)
                )
                self.tabs.setCurrentIndex(1)
                self.statusBar().showMessage(
                    "EXE was not extracted: "
                    + extraction.get("status", "unknown")
                )
                return

            result = inspect_package(destination)

            inf_results = []
            for item in result.get("files", []):
                if item.get("extension") != ".inf":
                    continue

                inf_path = Path(destination) / item["relative_path"]

                try:
                    inf_data = parse_inf(inf_path)
                    inf_results.append({
                        "file": item["relative_path"],
                        "inf": inf_data,
                        "dependencies": resolve_package_dependencies(destination, inf_data),
                    })
                except (OSError, ValueError) as exc:
                    inf_results.append({
                        "file": item["relative_path"],
                        "error": str(exc),
                    })

            result["exe_extraction"] = extraction
            result["inf_analysis"] = inf_results
            self.last_package_report = result
            self.generate_button.setEnabled(any(entry.get("inf") for entry in inf_results))

            self.inf_output.setPlainText(
                json.dumps(result, indent=2)
            )

            self.tabs.setCurrentIndex(1)
            self.statusBar().showMessage(
                f"EXE extracted and inspected: {Path(filename).name}"
            )

        except (OSError, ValueError, RuntimeError) as exc:
            QMessageBox.critical(
                self, "EXE extraction failed", str(exc)
            )

    def generate_from_package(self):
        report = self.last_package_report
        if not report:
            QMessageBox.information(
                self, "No package loaded", "Import a driver package before generating a scaffold."
            )
            return

        entries = [entry for entry in report.get("inf_analysis", []) if entry.get("inf")]
        if not entries:
            QMessageBox.information(
                self, "No usable INF", "No INF file was parsed successfully in this package."
            )
            return
        inf_choices = [entry.get("file", "unknown.inf") for entry in entries]
        selected_inf = inf_choices[0]
        if len(inf_choices) > 1:
            selected_inf, accepted = QInputDialog.getItem(
                self, "Select INF", "Choose the INF to generate from:", inf_choices, 0, False
            )
            if not accepted:
                return

        bus, accepted = QInputDialog.getItem(
            self, "Select hardware bus", "Generate scaffold for:", ["USB", "PCI"], 0, False
        )
        if not accepted:
            return

        try:
            sections = get_install_sections(report, selected_inf)
        except ValueError as exc:
            QMessageBox.critical(self, "Cannot inspect INF models", str(exc))
            return

        if not sections:
            QMessageBox.information(
                self, "No model sections", "This INF has no parsed model installation sections."
            )
            return

        section, accepted = QInputDialog.getItem(
            self, "Select model", "Choose the INF installation section:", sections, 0, False
        )
        if not accepted:
            return

        parent = QFileDialog.getExistingDirectory(
            self, "Choose a parent folder for the generated project", str(Path.home())
        )
        if not parent:
            return

        folder_name, accepted = QInputDialog.getText(
            self, "Project folder", "New folder name (must not already exist):",
            text=f"ldb-{Path(selected_inf).stem}-{bus.lower()}-scaffold"
        )
        if not accepted or not folder_name.strip():
            return
        if Path(folder_name).name != folder_name or folder_name in {".", ".."}:
            QMessageBox.warning(self, "Invalid folder name", "Enter a single folder name without path separators.")
            return

        try:
            generator = generate_usb_driver if bus == "USB" else generate_pci_driver
            result = generator(
                report, Path(parent) / folder_name.strip(),
                inf_file=selected_inf, install_section=section,
            )
            self.last_generated_project = result["output_directory"]
            self.inf_output.setPlainText(json.dumps(result, indent=2))
            self.statusBar().showMessage(
                f"Generated non-binding {bus} scaffold: {result['output_directory']}"
            )
            QMessageBox.information(
                self, "Scaffold generated",
                f"A build-only Linux {bus} driver scaffold was created. It deliberately declines device binding and does not implement hardware communication."
            )
        except (OSError, ValueError) as exc:
            QMessageBox.critical(self, "Source generation failed", str(exc))

    def run_virtual_test(self):
        project = QFileDialog.getExistingDirectory(
            self, "Select an LDB generated driver project",
            self.last_generated_project or str(Path.home()),
        )
        if not project:
            return
        devices_path, _ = QFileDialog.getOpenFileName(
            self, "Optional synthetic device descriptor JSON (Cancel for no devices)",
            str(Path.home()), "JSON files (*.json);;All files (*)",
        )
        try:
            devices = []
            if devices_path:
                with Path(devices_path).open("r", encoding="utf-8") as handle:
                    devices = json.load(handle)
            result = virtual_test(project, devices)
            self.inf_output.setPlainText(json.dumps(result, indent=2))
            self.tabs.setCurrentIndex(1)
            self.statusBar().showMessage(
                f"Offline virtual test completed: {result['match_count']} matches; no physical hardware accessed"
            )
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            QMessageBox.critical(self, "Virtual test failed", str(exc))

    def run_build_test(self):
        if self.build_thread is not None:
            return
        project = QFileDialog.getExistingDirectory(
            self, "Select an LDB generated driver project",
            self.last_generated_project or str(Path.home()),
        )
        if not project:
            return
        self.build_test_button.setEnabled(False)
        self.statusBar().showMessage("Compiling generated module; it will not be installed or loaded...")
        self.build_thread = BuildThread(project)
        self.build_thread.completed.connect(self.build_test_completed)
        self.build_thread.failed.connect(self.build_test_failed)
        self.build_thread.finished.connect(self.build_test_finished)
        self.build_thread.start()

    def build_test_completed(self, result: dict):
        self.inf_output.setPlainText(json.dumps(result, indent=2))
        self.tabs.setCurrentIndex(1)
        self.statusBar().showMessage(f"Build check: {result.get('status', 'unknown')} — module not loaded")

    def build_test_failed(self, message: str):
        QMessageBox.critical(self, "Build check failed", message)
        self.statusBar().showMessage("Build check failed")

    def build_test_finished(self):
        self.build_test_button.setEnabled(True)
        self.build_thread = None

    def open_inf(self):
        filename, _ = QFileDialog.getOpenFileName(
            self,
            "Select a Windows driver INF file",
            "",
            "Windows INF files (*.inf);;All files (*)",
        )

        if not filename:
            return

        self.last_package_report = None
        self.generate_button.setEnabled(False)
        try:
            result = parse_inf(filename)
            self.inf_output.setPlainText(
                json.dumps(result, indent=2)
            )
            self.tabs.setCurrentIndex(1)
            self.statusBar().showMessage(
                f"Inspected {filename}"
            )

        except (OSError, ValueError) as exc:
            QMessageBox.critical(
                self, "INF inspection failed", str(exc)
            )


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(RUFUS_STYLE)

    window = MainWindow()
    window.show()

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
