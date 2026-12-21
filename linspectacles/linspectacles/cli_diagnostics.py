#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# LinSpectacles - Linux Inspection Suite
# Copyright (C) 2026 brunonlinespace
# GPL-3.0-or-later

"""Read-only Hub health report. Never import applet or module entrypoints."""

import json
from pathlib import Path

from .applets import AppletRegistry
from .modules import ModuleRegistry


def _candidate_errors(store, manifest_name, accepted_directories):
    """Report component-looking directories skipped by manifest-first discovery."""
    issues = []
    if not store.exists():
        return issues
    if not store.is_dir():
        return [f"Component store is not a directory: {store}"]
    try:
        directories = sorted(store.iterdir(), key=lambda p: p.name.casefold())
    except OSError as exc:
        return [f"Cannot enumerate {store}: {exc}"]
    for directory in directories:
        if not directory.is_dir() or directory.name.startswith('_'):
            continue
        if directory.is_symlink():
            issues.append(f"Symlink component directory ignored: {directory}")
            continue
        if directory.resolve() in accepted_directories:
            continue
        path = directory / manifest_name
        if not path.exists():
            issues.append(f"Missing {manifest_name}: {directory}")
            continue
        try:
            json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError) as exc:
            issues.append(f"Invalid {manifest_name}: {path}: {exc}")
        else:
            issues.append(f"Unsupported manifest or entrypoint: {path}")
    return issues


def check_hub(paths):
    errors = []
    print('LinSpectacles Hub diagnostics (read-only)')
    print(f'Runtime: {paths.runtime.display_name}')
    print(f'Configuration directory: {paths.config_root}')
    print(f'Configuration file: {paths.config_file}')
    print(f'User applets: {paths.active_manual_applet_store}')
    print(f'User modules: {paths.active_manual_module_store}')
    print(f'Package-managed applets: {paths.system_applet_store}')
    print(f'Package-managed modules: {paths.system_module_store}')
    if paths.config_file.exists():
        try:
            data = json.loads(paths.config_file.read_text(encoding='utf-8'))
            if not isinstance(data, dict):
                raise ValueError('top-level configuration must be an object')
        except (OSError, ValueError) as exc:
            errors.append(f'Configuration cannot be read as an object: {exc}')
    else:
        print('Configuration: not created (defaults apply)')

    applets = AppletRegistry(paths.program_root, paths.active_manual_applet_store,
        paths.system_applet_store, primary_source=paths.active_manual_source_label,
        primary_key=paths.active_manual_source_key)
    modules = ModuleRegistry(paths.program_root, paths.active_manual_module_store,
        paths.system_module_store, primary_source=paths.active_manual_source_label,
        primary_key=paths.active_manual_source_key)
    applets.discover()
    modules.discover()
    print(f'Applets discovered: {len(applets.manifests)}')
    print(f'Hub Modules discovered: {len(modules.manifests)}')
    for kind, registry, manifest in (('applets', applets, 'applet.json'),
                                      ('modules', modules, 'module.json')):
        recognized = {m.directory for m in registry.manifests.values()}
        stores = (paths.active_manual_applet_store, paths.system_applet_store) if kind == 'applets' else (
            paths.active_manual_module_store, paths.system_module_store)
        for store in dict.fromkeys(stores):
            errors.extend(_candidate_errors(store, manifest, recognized))

    for item in errors:
        print(f'ERROR: {item}')
    print(f'Result: {"ISSUES FOUND" if errors else "OK"} ({len(errors)} issue(s))')
    return 1 if errors else 0
