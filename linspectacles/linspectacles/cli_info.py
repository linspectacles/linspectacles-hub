#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# LinSpectacles - Linux Inspection Suite
# Copyright (C) 2026 brunonlinespace
# GPL-3.0-or-later

"""Read-only, GUI-free Hub runtime and component information commands."""

from collections import defaultdict

from .paths import RuntimePaths


# These are the fixed, Hub-owned shortcuts from main_window.py. Module
# contributions such as Encyclopedia's Shift+F1 are not guaranteed.
HUB_SHORTCUTS = (
    ("Ctrl+,", "Previous applet"),
    ("Ctrl+.", "Next applet"),
    ("Ctrl+F", "Focus applet search"),
    ("Ctrl+W", "Dashboard"),
    ("Ctrl+Shift+/", "Open Configuration..."),
    ("F5", "Launch active applet standalone"),
    ("F1", "Hub documentation"),
)


def _source_name(manifest):
    if manifest.origin == "managed":
        return f"Package-managed ({manifest.source})"
    return f"User ({manifest.source})"


def _print_table(columns, rows):
    widths = [max([len(str(header))] + [len(str(row[i])) for row in rows])
              for i, header in enumerate(columns)]
    print("  ".join(str(label).ljust(width) for label, width in zip(columns, widths)).rstrip())
    print("  ".join("-" * width for width in widths).rstrip())
    for row in rows:
        print("  ".join(str(value).ljust(width) for value, width in zip(row, widths)).rstrip())


def _read_config(paths):
    from .config import PortableConfig
    return PortableConfig(paths.program_root, paths.config_file)


def _applet_rows(paths):
    from .applets import AppletRegistry

    config = _read_config(paths)
    registry = AppletRegistry(
        paths.program_root,
        paths.active_manual_applet_store,
        paths.system_applet_store,
        primary_source=paths.active_manual_source_label,
        primary_key=paths.active_manual_source_key,
    )
    registry.discover()
    return [
        (m.applet_id, m.name, m.version, _source_name(m),
         "Yes" if config.applet_enabled(m.instance_id, m.applet_id) else "No")
        for m in sorted(registry.manifests.values(),
                        key=lambda m: (m.name.casefold(), m.applet_id,
                                       0 if m.origin == "manual" else 1, m.version))
    ]


def _module_rows(paths):
    from .modules import ModuleRegistry

    config = _read_config(paths)
    registry = ModuleRegistry(
        paths.program_root,
        paths.active_manual_module_store,
        paths.system_module_store,
        primary_source=paths.active_manual_source_label,
        primary_key=paths.active_manual_source_key,
    )
    registry.discover()
    manifests = list(registry.manifests.values())
    by_id = defaultdict(list)
    for manifest in manifests:
        by_id[manifest.module_id].append(manifest)

    # Match the GUI's handling of legacy per-instance states in memory only.
    # Do NOT call migrate_legacy_module_states(), which saves config to disk.
    saved = config.data.get("module_states", {})
    def enabled(logical_id):
        copies = by_id[logical_id]
        if logical_id in saved:
            return bool(saved[logical_id])
        legacy_keys = [m.instance_id for m in copies if m.instance_id in saved]
        if legacy_keys:
            return any(bool(saved[key]) for key in legacy_keys)
        return any(m.enabled_by_default for m in copies)

    return [
        (m.module_id, m.name, m.version, _source_name(m),
         "Yes" if enabled(m.module_id) else "No")
        for m in sorted(manifests,
                        key=lambda m: (m.name.casefold(), m.module_id,
                                       0 if m.origin == "manual" else 1, m.version))
    ]


def run_information_command(program_root, command):
    """Print information without initializing Qt, importing plugins or writing state."""
    paths = RuntimePaths.for_program(program_root)
    if command == "runtime":
        print(paths.runtime.display_name)
    elif command == "paths":
        for label, path in (
            ("Runtime", paths.runtime.display_name),
            ("Configuration directory", paths.config_root),
            ("Configuration file", paths.config_file),
            ("User applets", paths.active_manual_applet_store),
            ("User modules", paths.active_manual_module_store),
            ("Package-managed applets", paths.system_applet_store),
            ("Package-managed modules", paths.system_module_store),
        ):
            print(f"{label}: {path}")
    elif command == "list-applets":
        rows = _applet_rows(paths)
        _print_table(("ID", "Name", "Version", "Source", "Enabled"), rows)
        if not rows:
            print("No applets discovered.")
    elif command == "list-modules":
        rows = _module_rows(paths)
        _print_table(("ID", "Name", "Version", "Source", "Enabled"), rows)
        if not rows:
            print("No Hub Modules discovered.")
        else:
            print("Enabled is the logical module state; source preference selects which copy runs.")
    elif command == "list-shortcuts":
        _print_table(("Shortcut", "Action"), HUB_SHORTCUTS)
    elif command == "diagnostics":
        from .cli_diagnostics import check_hub
        return check_hub(paths)
    else:
        raise ValueError(f"Unsupported information command: {command}")
    return 0
