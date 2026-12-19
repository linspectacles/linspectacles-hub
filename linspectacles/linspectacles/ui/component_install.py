#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# LinSpectacles - Linux Inspection Suite
# Copyright (C) 2026 brunonlinespace
# GPL-3.0-or-later

"""Manifest-only ZIP identification and shared user-component installation workflow."""

import json
import zipfile
from pathlib import Path

from PyQt6.QtWidgets import QMessageBox

from ..component_update import compare_component_versions, user_copy


class ComponentInstallHost:
    @staticmethod
    def _single_dropped_zip(event):
        mime = event.mimeData()
        if not mime.hasUrls():
            return None
        urls = mime.urls()
        if len(urls) != 1 or not urls[0].isLocalFile():
            return None
        path = urls[0].toLocalFile()
        return path if path.lower().endswith(".zip") else None

    def _inspect_component_zip(self, filename):
        # Identify from root manifests only. Do not import component Python code.
        with zipfile.ZipFile(filename) as archive:
            names = archive.namelist()
            applet_manifests = [
                name for name in names
                if len(name.split("/")) == 2 and name.endswith("/applet.json")
            ]
            module_manifests = [
                name for name in names
                if len(name.split("/")) == 2 and name.endswith("/module.json")
            ]
            if len(applet_manifests) + len(module_manifests) != 1:
                raise ValueError("Expected exactly one root applet.json or module.json manifest in the ZIP archive.")
            if applet_manifests:
                kind = "applet"
                registry = self.registry
                manifest_path = applet_manifests[0]
            else:
                kind = "module"
                registry = self.module_registry
                manifest_path = module_manifests[0]
            # Reuse the corresponding registry's existing archive checks.
            root, _logical_id = registry.validate_zip(filename)
            raw = json.loads(archive.read(manifest_path).decode("utf-8"))
        return kind, registry, root, _logical_id, str(raw.get("name", _logical_id)), str(raw.get("version", "0"))

    def _install_component_archive(self, filename, expected_kind=None):
        if not filename:
            return None
        try:
            kind, registry, root, logical_id, name, version = self._inspect_component_zip(filename)
            if expected_kind is not None and kind != expected_kind:
                raise ValueError(f"This ZIP contains a Hub {kind}, not a Hub {expected_kind}.")
            current = user_copy(registry, logical_id, "applet_id" if kind == "applet" else "module_id")
            updating = current is not None
            if updating and compare_component_versions(version, current.version) <= 0:
                raise ValueError(
                    f"A User {kind} with ID '{logical_id}' is already installed. "
                    f"Installed version: {current.version}; incoming version: {version}. "
                    "Only a newer version can be installed as an update."
                )
        except Exception as exc:
            QMessageBox.critical(self, "Add LinSpectacles Component", str(exc))
            return None

        destination = current.directory if updating else registry.store / root
        if kind == "applet":
            title = "Update Applet" if updating else "Add Applet"
            warning = "LinSpectacles applets contain executable Python code. Only add an applet you trust."
        else:
            title = "Update Hub Module" if updating else "Add Hub Module"
            warning = (
                "Hub Modules contain executable Python code that runs inside the LinSpectacles host when enabled. "
                "Only add a module you trust. A newly installed logical module starts disabled. If the same logical "
                "module is already enabled from another source, the Preferred Component Source setting determines "
                "which installed implementation runs."
            )
        detail = (
            f"Installed version: {current.version}\nIncoming version: {version}\n"
            f"User installation: {current.directory}\n\n"
            "Only the User copy will be replaced; its Hub settings are retained. "
            "Restart LinSpectacles Hub to activate the updated code.\n\n"
            if updating else f"Version: {version}\nDestination: {destination}\n\n"
        )
        answer = QMessageBox.question(
            self, title,
            f"{name}\n{detail}{warning}\n\n"
            f"{'Update this component?' if updating else 'Continue with this archive?'}",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return None
        try:
            if kind == "applet":
                manifest = self.registry.update_zip(filename) if updating else self.registry.install_zip(filename)
                if not updating:
                    self.config.set_applet_enabled(manifest.instance_id, True, manifest.applet_id)
            else:
                existing_ids = {m.module_id for m in self.module_registry.manifests.values()}
                manifest = self.module_registry.update_zip(filename) if updating else self.module_registry.install_zip(filename)
                if not updating:
                    if manifest.module_id not in existing_ids:
                        self.config.set_module_enabled(manifest.module_id, False)
                    order = self.config.module_order
                    if manifest.module_id not in order:
                        order.append(manifest.module_id)
                        self.config.module_order = order
            if updating:
                self._component_update_pending = True
            return kind, manifest, updating
        except Exception as exc:
            QMessageBox.critical(self, title, str(exc))
            return None
