#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# LinSpectacles - Linux Inspection Suite
# Copyright (C) 2026 brunonlinespace
# GPL-3.0-or-later

import json
import os
import sys
from pathlib import Path

from PyQt6.QtCore import QEvent, QProcess, QSocketNotifier, QTimer, QSize, Qt, QUrl
from PyQt6.QtGui import QAction, QColor, QDesktopServices, QFont, QIcon, QPixmap
from PyQt6.QtWidgets import (
    QAbstractItemView, QApplication, QCheckBox, QDialog, QDialogButtonBox,
    QFileDialog, QFontDialog, QFrame, QHBoxLayout, QHeaderView, QLabel,
    QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMenu, QScrollArea,
    QStyle, QStyledItemDelegate, QStyleOptionViewItem, QMessageBox, QPushButton,
    QRadioButton, QStackedWidget, QTableWidget, QTableWidgetItem, QTabWidget,
    QVBoxLayout, QWidget,
)

from . import (APP_NAME, ORGANIZATION_ID, ORGANIZATION_URL, REPOSITORY, VERSION)
from .applets import AppletRegistry, normalize_applet_id
from .config import PortableConfig
from .modules import EventBus, ModuleRegistry
from .migration import copy_legacy_manual_root
from .paths import RuntimePaths
from .styles import DARK_STYLESHEET
from .ui.common import DASHBOARD_ID
from .ui.component_install import ComponentInstallHost
from .ui.configuration_dialog import ConfigurationDialog
from .ui.navigation import AppletNavDelegate, NavigationHost
from .ui.dashboard import DashboardHost
from .module_host import ModuleHost
from .applet_host import AppletHost
from .cli_control import LocalControlServer
from .distribution import readme_path

class Linspectacles(ComponentInstallHost, NavigationHost, DashboardHost, ModuleHost, AppletHost, QMainWindow):
    def _set_context_window_title(self, context):
        """Keep the Qt window title contextual; desktop identity stays LinSpectacles Hub."""
        label = str(context or "").strip() or "Dashboard"
        self.setWindowTitle(label)

    def __init__(self, program_root, integrated_source=False):
        super().__init__()
        self.program_root = Path(program_root).resolve()
        self.runtime_paths = RuntimePaths.for_program(
            self.program_root, integrated_source=integrated_source
        )
        self.runtime_paths.ensure_config_dirs()
        self._set_context_window_title("Dashboard")
        self.resize(1350, 900)

        icon_path = self.program_root / "assets" / "linspectacles-icon.png"
        if icon_path.is_file():
            self.setWindowIcon(QIcon(str(icon_path)))

        self.config = PortableConfig(self.program_root, self.runtime_paths.config_file)
        self._offer_legacy_manual_location_transition()
        self.runtime_paths.ensure_active_manual_dirs()
        manual_source = self.runtime_paths.active_manual_source_label
        manual_source_key = self.runtime_paths.active_manual_source_key
        self.registry = AppletRegistry(
            self.program_root,
            self.runtime_paths.active_manual_applet_store,
            self.runtime_paths.system_applet_store,
            primary_source=manual_source,
            primary_key=manual_source_key,
        )
        self.registry.discover()
        self.config.migrate_legacy_applet_settings(self.registry.manifests.values())
        self.module_registry = ModuleRegistry(
            self.program_root,
            self.runtime_paths.active_manual_module_store,
            self.runtime_paths.system_module_store,
            primary_source=manual_source,
            primary_key=manual_source_key,
        )
        self.module_registry.discover()
        self.config.migrate_legacy_module_states(self.module_registry.manifests.values())
        self.module_events = EventBus()
        self.module_contexts = {}
        self.active_modules = {}
        self.active_module_directories = {}
        self.module_configuration_pages = []
        self.module_applets_extensions = []
        self.module_applets_columns = []
        self.module_applets_actions = []
        self.module_suite_state_items = []
        self.module_coverage_annotations = []
        self.module_coverage_columns = []
        self.module_contextual_actions = []
        # Module API v5 navigation state must exist before setup_sidebar() and
        # the first rebuild_sidebar() call.  An organizer module may replace
        # these defaults later during sync_suite_modules().
        self.navigation_provider = None
        self.navigation_provider_module_id = None
        self.pages = {}
        self.loaded_applet_directories = {}
        self.manifest_by_id = {}
        # Updates replace on-disk User files; loaded Python code stays in memory
        # until the user restarts the Hub.
        self._component_update_pending = False
        self._restart_requested = False

        central = QWidget()
        self.setCentralWidget(central)
        self.main_layout = QHBoxLayout(central)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(0)

        app = QApplication.instance()
        if app is not None:
            self.setStyleSheet(DARK_STYLESHEET)

        self.setup_menu()
        self.setup_sidebar()
        self.setup_content_area()
        self.setAcceptDrops(True)
        if app is not None:
            app.installEventFilter(self)
        self.rebuild_sidebar(select_id=DASHBOARD_ID)
        self.sync_suite_modules(show_errors=False)

        if not self.config.lazy_load_utilities:
            self.initialize_enabled_applets()

    def _offer_legacy_manual_location_transition(self):
        """Protect 0.1.5 users whose explicit Manual root differs from 0.1.6 runtime ownership."""
        if not self.config.manual_component_location_confirmed:
            return
        try:
            legacy_root = self.runtime_paths.manual_root(
                self.config.manual_component_location,
                self.config.manual_component_custom_root,
            ).resolve()
            target_root = self.runtime_paths.active_manual_root.resolve()
        except Exception:
            self.config.data["manual_component_location_confirmed"] = False
            self.config.save()
            return
        if legacy_root == target_root:
            self.config.data["manual_component_location_confirmed"] = False
            self.config.save()
            return

        answer = QMessageBox.question(
            self,
            "User Component Location Updated",
            "LinSpectacles 0.1.6 made the User component location follow Hub runtime mode.\n\n"
            f"Previous location: {legacy_root}\n"
            f"Current runtime location: {target_root}\n\n"
            "Copy applets and Hub Modules from the previous location into the current runtime location? "
            "Existing destination components will not be overwritten and the previous location will remain untouched.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes,
        )
        if answer == QMessageBox.StandardButton.Yes:
            try:
                result = copy_legacy_manual_root(legacy_root, target_root)
                skipped = list(result["skipped_applets"]) + list(result["skipped_modules"])
                if skipped:
                    QMessageBox.information(
                        self,
                        "User Components Copied",
                        "Copy completed. Existing destination component folders were skipped: " + ", ".join(sorted(skipped)),
                    )
            except Exception as exc:
                QMessageBox.warning(self, "User Component Migration", str(exc))
                return
        self.config.data["manual_component_location_confirmed"] = False
        self.config.save()

    def setup_menu(self):
        # Hub-level applet cycling deliberately skips Dashboard.  The comma
        # and period bindings are laptop-friendly and follow the visible
        # sidebar order, wrapping at either end.
        self.previous_applet_action = QAction("Previous Applet", self)
        self.previous_applet_action.setShortcut("Ctrl+,")
        self.previous_applet_action.triggered.connect(
            lambda: self.navigate_applet(-1)
        )
        self.addAction(self.previous_applet_action)

        self.next_applet_action = QAction("Next Applet", self)
        self.next_applet_action.setShortcut("Ctrl+.")
        self.next_applet_action.triggered.connect(
            lambda: self.navigate_applet(1)
        )
        self.addAction(self.next_applet_action)

        self.find_applet_action = QAction("Find Applet", self)
        self.find_applet_action.setShortcut("Ctrl+Shift+F")
        self.find_applet_action.triggered.connect(self._focus_applet_search)
        self.addAction(self.find_applet_action)

        self.dashboard_action = QAction("Dashboard", self)
        self.dashboard_action.setShortcut("Ctrl+W")
        self.dashboard_action.triggered.connect(self.show_dashboard)
        self.addAction(self.dashboard_action)

        self.configuration_action = QAction("Configuration...", self)
        self.configuration_action.setShortcut("Ctrl+Shift+/")
        self.configuration_action.triggered.connect(lambda: self.open_configuration())
        self.addAction(self.configuration_action)

        self.launch_standalone_action = QAction("Launch Standalone", self)
        self.launch_standalone_action.setShortcut("F5")
        self.launch_standalone_action.setEnabled(False)
        self.launch_standalone_action.triggered.connect(self.launch_current_applet_standalone)
        self.addAction(self.launch_standalone_action)

        self.documentation_action = QAction("Documentation", self)
        self.documentation_action.setShortcut("F1")
        self.documentation_action.triggered.connect(self.open_documentation)
        self.addAction(self.documentation_action)

        # 0.2.0 removes the visible Help/Tools menus.  Hub commands remain
        # available through their documented shortcuts and Configuration.
        self.menuBar().setVisible(False)

    def open_documentation(self):
        readme = readme_path(self.program_root)
        if readme.is_file():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(readme)))
            return
        QDesktopServices.openUrl(
            QUrl(REPOSITORY)
        )

    def _focus_applet_search(self):
        if not hasattr(self, "applet_search"):
            return
        self.applet_search.setFocus()
        self.applet_search.selectAll()

    def eventFilter(self, watched, event):
        # Type-to-search is intentionally conservative: it is active on the
        # Dashboard/sidebar navigation surfaces, never while an inspector has
        # keyboard focus. This avoids stealing ordinary applet keystrokes.
        if event.type() == QEvent.Type.KeyPress and self.isActiveWindow():
            if QApplication.activeModalWidget() is None:
                modifiers = event.modifiers()
                text = event.text()
                focus = QApplication.focusWidget()
                # Dashboard modules may own text-entry controls (for example
                # Encyclopedia search).  Hub type-to-search must never steal
                # printable input from a widget that already accepts text.
                text_entry_context = bool(
                    focus is not None
                    and focus.testAttribute(Qt.WidgetAttribute.WA_InputMethodEnabled)
                )
                dashboard_context = self.current_id() == DASHBOARD_ID
                sidebar_context = focus in {
                    getattr(self, "nav_list", None),
                    getattr(self, "dashboard_btn", None),
                    getattr(self, "launch_standalone_btn", None),
                    getattr(self, "contextual_action_container", None),
                }
                if (
                    text
                    and text.isprintable()
                    and not text.isspace()
                    and not (modifiers & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier | Qt.KeyboardModifier.MetaModifier))
                    and focus is not getattr(self, "applet_search", None)
                    and not text_entry_context
                    and (dashboard_context or sidebar_context)
                ):
                    self.applet_search.setFocus()
                    self.applet_search.insert(text)
                    return True
        return super().eventFilter(watched, event)

    def _component_drop_target(self, position):
        point = position.toPoint()
        # Only the Hub sidebar and Dashboard are installation drop targets.
        # Never claim a drop in an embedded inspector's content area.
        if self.sidebar.rect().contains(self.sidebar.mapFrom(self, point)):
            return True
        return (
            self.current_id() == DASHBOARD_ID
            and self.stack.rect().contains(self.stack.mapFrom(self, point))
        )

    def dragEnterEvent(self, event):
        if self._single_dropped_zip(event) and self._component_drop_target(event.position()):
            event.acceptProposedAction()
            return
        super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        if self._single_dropped_zip(event) and self._component_drop_target(event.position()):
            event.acceptProposedAction()
            return
        event.ignore()

    def dropEvent(self, event):
        filename = self._single_dropped_zip(event)
        if not filename or not self._component_drop_target(event.position()):
            super().dropEvent(event)
            return
        result = self._install_component_archive(filename)
        event.acceptProposedAction()
        if result is None:
            return
        kind, manifest, updating = result
        if updating or self._component_update_pending:
            self.status_lbl.setText(
                f"Updated User {kind}: {manifest.name} {manifest.version}. Restart Hub to activate updated code."
                if updating else "Component installed. Restart Hub to activate pending updates."
            )
            QMessageBox.information(
                self, "LinSpectacles Component Updated" if updating else "LinSpectacles Component Installed",
                f"{'Updated' if updating else 'Installed'} {manifest.name} {manifest.version}.\n\n"
                "Restart LinSpectacles Hub before using updated components.",
            )
            return
        current = self.current_id()
        # Mirror the Configuration-close synchronization without opening it.
        self.sync_suite_modules(show_errors=True)
        self.rebuild_sidebar(select_id=current)
        self._apply_preferences_to_loaded_applets()
        if not self.config.lazy_load_utilities:
            self.initialize_enabled_applets()
        self.update_dashboard()
        self.module_events.emit("applets.changed", applets=self._module_applet_states())
        self.module_events.emit(
            "configuration.changed",
            applets=self._module_applet_states(),
            lazy_load=self.config.lazy_load_utilities,
        )
        self.status_lbl.setText(f"Installed User {kind}: {manifest.name} {manifest.version}")
        QMessageBox.information(
            self, "LinSpectacles Component Installed",
            f"Installed {manifest.name} {manifest.version} to the User {kind} store.",
        )

    def _handle_terminal_control(self, action):
        """Perform only Hub-owned operations on the GUI event-loop thread."""
        if action == "config":
            if self._restart_requested or QApplication.activeModalWidget() is not None:
                return {"ok": False, "message": "Hub is busy; close the active dialog first."}
            def show_configuration():
                self.showNormal() if self.isMinimized() else self.show()
                self.raise_()
                self.activateWindow()
                self.open_configuration()
            QTimer.singleShot(0, show_configuration)
            return {"ok": True, "message": "Opening Hub Configuration."}
        if action == "refresh":
            if self._component_update_pending:
                return {"ok": False, "message": "Hub has updated component files; restart required before refresh."}
            current = self.current_id()
            self.registry.discover()
            self.module_registry.discover()
            # Do not sync/load modules or applets merely to refresh metadata.
            self.rebuild_sidebar(select_id=current, rediscover=False, activate_current=False)
            self.update_dashboard(refresh_module_contributions=False)
            applets = len(self.registry.manifests)
            modules = len(self.module_registry.manifests)
            self.status_lbl.setText(f"Refreshed Hub inventory: {applets} applet(s), {modules} module(s)")
            return {"ok": True, "message": f"Hub inventory refreshed: {applets} applet(s), {modules} Hub Module(s)."}
        if action == "restart":
            if self._restart_requested:
                return {"ok": False, "message": "Hub restart is already in progress."}
            self._restart_requested = True
            # Allow the socket reply to be sent before closing the Qt window.
            def finish_restart():
                self.close()
                # Independent module windows must not keep the old GUI loop
                # alive after the main Hub has closed.
                QApplication.instance().quit()
            QTimer.singleShot(0, finish_restart)
            return {"ok": True, "message": "Restarting LinSpectacles Hub (not the operating system)."}
        return {"ok": False, "message": "Unsupported Hub operation."}

    def closeEvent(self, event):
        app = QApplication.instance()
        if app is not None:
            app.removeEventFilter(self)
        for instance_id in list(self.active_modules):
            self._deactivate_suite_module(instance_id)
        super().closeEvent(event)

    def open_configuration(self, initial_page_id=None):
        previous_lazy = self.config.lazy_load_utilities
        current = self.current_id()
        module_pages = sorted(
            list(self.module_configuration_pages),
            key=lambda item: (self._module_rank(item[0]), str(item[2]).casefold()),
        )
        applet_extensions = sorted(
            list(self.module_applets_extensions),
            key=lambda item: (self._module_rank(item[0]), str(item[2]).casefold()),
        )
        applet_columns = sorted(
            list(self.module_applets_columns),
            key=lambda item: (self._module_rank(item[0]), str(item[2]).casefold()),
        )
        applet_actions = sorted(
            list(self.module_applets_actions),
            key=lambda item: (self._module_rank(item[0]), str(item[2]).casefold()),
        )
        dialog = ConfigurationDialog(
            self.registry, self.module_registry, self.config, self,
            module_pages=module_pages, applet_extensions=applet_extensions,
            applet_columns=applet_columns, applet_actions=applet_actions,
            initial_page_id=initial_page_id,
        )
        dialog.exec()
        if getattr(dialog, "runtime_migration_completed", False):
            return
        if getattr(dialog, "_component_update_pending", False):
            self._component_update_pending = True
        if self._component_update_pending:
            # Do not unload/reimport already-running module or applet Python
            # during the same session as an on-disk component replacement.
            self.status_lbl.setText("User component updated. Restart LinSpectacles Hub to activate updated code.")
            return

        # Hub Modules are synchronized before applet-change events are sent,
        # so disabled/removed modules cannot receive a stale notification and
        # newly enabled modules immediately see the current host state.
        self.sync_suite_modules(show_errors=True)
        self.rebuild_sidebar(select_id=current)
        self._apply_preferences_to_loaded_applets()
        enabled = self.config.lazy_load_utilities
        if not enabled:
            self.initialize_enabled_applets()
        elif not previous_lazy and enabled:
            self.status_lbl.setText(
                "Lazy loading enabled; already loaded applets remain cached."
            )
        self.update_dashboard()
        self.module_events.emit("applets.changed", applets=self._module_applet_states())
        self.module_events.emit(
            "configuration.changed",
            applets=self._module_applet_states(),
            lazy_load=self.config.lazy_load_utilities,
        )

def run(program_root, integrated_source=False, startup_applet_id=None, force_dashboard=False, startup_configuration=False):
    app = QApplication(sys.argv)
    app.setApplicationName("LinSpectacles Hub")
    app.setApplicationDisplayName("LinSpectacles Hub")
    app.setDesktopFileName("linspectacles-hub")
    app.setOrganizationName(ORGANIZATION_ID)
    icon_path = Path(program_root).resolve() / "assets" / "linspectacles-icon.png"
    if icon_path.is_file():
        app.setWindowIcon(QIcon(str(icon_path)))
    suite = Linspectacles(program_root, integrated_source=integrated_source)
    if startup_applet_id is not None:
        requested = startup_applet_id.strip()
        if ":" not in requested:
            try:
                requested = normalize_applet_id(requested)
            except ValueError as exc:
                print(f"linspectacles: {exc}", file=sys.stderr)
                return 2
        # Logical IDs are used in ordinary navigation. Never choose by version:
        # the Hub preference resolves User vs Package-managed copies.
        match = next((m for m in suite.preferred_applet_manifests()
                      if m.applet_id == requested or m.instance_id == requested), None)
        if match is None:
            print(f"linspectacles: applet not installed/enabled: {requested}", file=sys.stderr)
            return 2
        for row in range(suite.nav_list.count()):
            if suite.nav_list.item(row).data(Qt.ItemDataRole.UserRole) == match.instance_id:
                suite.nav_list.setCurrentRow(row)
                break
        else:
            print(f"linspectacles: applet not available in navigation: {requested}", file=sys.stderr)
            return 2
    elif force_dashboard:
        suite.show_dashboard()
    suite.show()
    control = None
    notifier = None
    try:
        control = LocalControlServer(program_root)
        notifier = QSocketNotifier(control.fileno(), QSocketNotifier.Type.Read, suite)
        notifier.activated.connect(lambda *_: control.process_ready(suite._handle_terminal_control))
    except (OSError, RuntimeError) as exc:
        # Existing independent Hub windows retain their normal launch behaviour.
        print(f"LinSpectacles Hub control unavailable: {exc}", file=sys.stderr)
    if startup_configuration:
        QTimer.singleShot(0, suite.open_configuration)
    result = app.exec()
    if notifier is not None:
        notifier.setEnabled(False)
    if control is not None:
        control.close()
    if suite._restart_requested:
        # Re-exec after the prior Qt event loop and socket have fully stopped:
        # never run two Hub generations simultaneously.
        args = [sys.executable, str(Path(program_root).resolve() / "main.py")]
        if integrated_source:
            args.append("--suite-pythoine")
        os.execv(sys.executable, args)
    return result
