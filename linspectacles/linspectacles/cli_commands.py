"""CLI actions using the Hub's runtime paths, component registries and preferences."""
import json
import shutil
import tempfile
import subprocess
import sys
import zipfile
from pathlib import Path

from .applets import AppletRegistry, normalize_applet_id
from .modules import ModuleRegistry
from .config import PortableConfig
from .component_update import _extract_staged, compare_component_versions, user_copy
from .cli_guard import runtime_guard
from .distribution import readme_path
from .migration import build_plan, migrate_source_runtime
from .paths import RuntimePaths


def _confirm(message):
    print(message)
    try:
        return input("Continue? [y/N] ").strip().lower() in {"y", "yes"}
    except EOFError:
        return False


def _config(paths):
    # Never overwrite malformed preferences merely because the GUI's reader
    # normally falls back to defaults for unreadable configuration.
    if paths.config_file.exists():
        raw = json.loads(paths.config_file.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise ValueError("Configuration must contain a JSON object.")
    return PortableConfig(paths.program_root, paths.config_file)


def _save(config):
    if not config.save():
        raise OSError(f"Could not save configuration: {config.path}")


def _registry(paths, kind):
    registry_type = AppletRegistry if kind == "applet" else ModuleRegistry
    store = paths.active_manual_applet_store if kind == "applet" else paths.active_manual_module_store
    managed = paths.system_applet_store if kind == "applet" else paths.system_module_store
    registry = registry_type(paths.program_root, store, managed,
                             primary_source=paths.active_manual_source_label,
                             primary_key=paths.active_manual_source_key)
    registry.discover()
    return registry


def _matches(registry, kind, identifier):
    if identifier in registry.manifests:
        return [registry.manifests[identifier]]
    logical_id = normalize_applet_id(identifier) if kind == "applet" else identifier
    matches = registry.manifests_for(logical_id)
    if not matches:
        raise ValueError(f"No installed {kind} with ID {identifier!r}.")
    return matches


def _folder(path):
    path.mkdir(parents=True, exist_ok=True)
    return _open_file(path)


def _open_file(path):
    if not path.exists():
        raise FileNotFoundError(path)
    # Native desktop handler; no shell interpretation of the path.
    result = subprocess.run(["xdg-open", str(path.resolve())], check=False)
    return result.returncode


def open_readme(program_root):
    return _open_file(readme_path(program_root))


def resolve_open_applet(paths, identifier):
    from .cli_aliases import resolve_launch_id
    return resolve_launch_id(_registry(paths, "applet"), identifier)


def _launch_standalone(registry, config, candidates):
    manifest = config.resolve_applet_presentation(candidates)[0]
    launcher = (manifest.directory / manifest.standalone).resolve()
    if not registry._inside(manifest.directory, launcher) or not launcher.is_file():
        raise ValueError(f"Missing or invalid standalone launcher for {manifest.name}: {launcher}")
    subprocess.Popen([sys.executable, str(launcher)], cwd=manifest.directory,
                     start_new_session=True)
    print(f"Launched standalone: {manifest.name} ({manifest.source}, {manifest.version})")


def standalone(paths, identifier):
    from .cli_aliases import resolve_launch_id
    registry = _registry(paths, "applet")
    config = PortableConfig(paths.program_root, paths.config_file)
    candidates = _matches(registry, "applet", resolve_launch_id(registry, identifier))
    _launch_standalone(registry, config, candidates)
    return 0


def applet_group(paths, name=None):
    from .cli_groups import read_groups
    config = _config(paths)
    groups = read_groups(paths, config, _registry(paths, "module"))
    if name is None:
        if not groups:
            print("No user-defined Applet Organizer groups. Assign a custom Layer in Configuration → Applets.")
        else:
            for group, members in groups.items():
                print(f"{group}: {', '.join(members) if members else '(empty)'}")
        return 0
    name = name.strip()
    if name not in groups:
        raise ValueError(f"No user-defined Applet Organizer group {name!r}. Use -g to list groups.")
    members = groups[name]
    if not members:
        print(f"Group {name!r} is empty.")
        return 0
    registry = _registry(paths, "applet")
    failures = 0
    for logical in members:
        try:
            # Saved group members are exact logical IDs, NEVER aliases.
            candidates = registry.manifests_for(logical)
            if not candidates:
                raise ValueError(f"Applet not installed: {logical}")
            _launch_standalone(registry, config, candidates)
        except (OSError, ValueError, RuntimeError) as exc:
            failures += 1
            print(f"linspectacles: {logical}: {exc}", file=sys.stderr)
    print(f"Group {name!r}: {len(members) - failures} launched; {failures} failed.")
    return 1 if failures else 0


def _assert_user_store(registry):
    # Never let an aliased User store write into a package-managed store.
    if registry.system_store is not None:
        user, managed = registry.store.resolve(), registry.system_store.resolve()
        if user == managed or user.is_relative_to(managed) or managed.is_relative_to(user):
            raise ValueError("User and Package-managed component stores overlap; operation refused.")


def _component_change(paths, kind, action, argument):
    with runtime_guard(paths):
        registry = _registry(paths, kind)
        config = _config(paths)
        field = "applet_id" if kind == "applet" else "module_id"
        if action in ("set-on", "set-off"):
            matches = _matches(registry, kind, argument)
            enabled = action == "set-on"
            # Logical applet IDs operate on all installed copies; the displayed
            # source-qualified instance ID can address one physical copy.
            if kind == "applet":
                config.migrate_legacy_applet_settings(registry.manifests.values())
                for manifest in matches:
                    config.set_applet_enabled(manifest.instance_id, enabled, manifest.applet_id)
            else:
                config.migrate_legacy_module_states(registry.manifests.values())
                config.set_module_enabled(matches[0].module_id, enabled)
            _save(config)
            print(f"{argument}: {'enabled' if enabled else 'disabled'}")
            return 0

        _assert_user_store(registry)
        if action == "add":
            incoming = Path(argument).expanduser().resolve()
            if incoming.suffix.lower() != ".zip" or not incoming.is_file():
                raise ValueError("A regular component ZIP archive is required.")
            with tempfile.TemporaryDirectory(prefix="linspectacles-intake-") as temporary:
                staging = Path(temporary)
                filename = staging / "component.zip"
                shutil.copyfile(incoming, filename)
                root, logical_id = registry.validate_zip(filename)
                _extract_staged(filename, staging / "validated", root)
                with zipfile.ZipFile(filename) as archive:
                    manifests = [name for name in archive.namelist()
                                 if len(name.split("/")) == 2 and
                                 name.endswith(("/applet.json", "/module.json"))]
                    if manifests != [f"{root}/{kind}.json"]:
                        raise ValueError(f"Expected exactly one root {kind}.json manifest.")
                    metadata = json.loads(archive.read(manifests[0]))
                current = user_copy(registry, logical_id, field)
                version = str(metadata.get("version", "0"))
                if current and compare_component_versions(version, current.version) <= 0:
                    raise ValueError(f"Update refused: installed {current.version}, incoming {version}. Only a newer version may replace a User component.")
                destination = current.directory if current else registry.store / root
                new_destination = registry.store / root
                if new_destination.is_symlink():
                    raise ValueError("Refusing to install through a symlink component folder.")
                if not _confirm(f"{'Update' if current else 'Install'} User {kind} {logical_id}: "
                                f"{(current.version + ' -> ') if current else ''}{version}\n"
                                f"Destination: {destination}\nOnly add executable components you trust."):
                    print("Cancelled.")
                    return 1
                previous_ids = {getattr(m, field) for m in registry.manifests.values()}
                manifest = registry.update_zip(filename) if current else registry.install_zip(filename)
                if not current:
                    if kind == "applet":
                        config.set_applet_enabled(manifest.instance_id, True, manifest.applet_id)
                    else:
                        if manifest.module_id not in previous_ids:
                            config.set_module_enabled(manifest.module_id, False)
                        if manifest.module_id not in config.module_order:
                            config.module_order = config.module_order + [manifest.module_id]
                    _save(config)
                print(f"{'Updated' if current else 'Installed'} User {kind}: {manifest.name} {manifest.version}")
                return 0

        if action == "remove":
            matches = _matches(registry, kind, argument)
            users = [m for m in matches if m.origin == "manual" and m.removable]
            if len(users) != 1:
                raise ValueError(f"No unique User {kind} copy; Package-managed files cannot be removed.")
            manifest = users[0]
            if not _confirm(f"Remove User {kind} {manifest.name} {manifest.version}?\n"
                            f"This deletes {manifest.directory}."):
                print("Cancelled.")
                return 1
            if not registry.remove(manifest.instance_id):
                raise RuntimeError("Component was not removed.")
            if kind == "applet":
                config.set_applet_enabled(manifest.instance_id, True, manifest.applet_id)
            elif not registry.manifests_for(manifest.module_id):
                config.forget_module_state(manifest.module_id)
                config.forget_module_dashboard_visibility(manifest.module_id)
                config.module_order = [item for item in config.module_order if item != manifest.module_id]
            _save(config)
            print(f"Removed User {kind}: {manifest.name}")
            return 0
        raise ValueError(f"Unsupported component action: {action}")


def component_command(paths, kind, action, argument=None):
    if action == "user-folder":
        return _folder(paths.active_manual_applet_store if kind == "applet" else paths.active_manual_module_store)
    return _component_change(paths, kind, action, argument)


def config_command(paths, action, value=None):
    if action == "user-folder":
        return _folder(paths.config_root)
    with runtime_guard(paths):
        config = _config(paths)
        if action == "set-lazy":
            current = "on" if config.lazy_load_utilities else "off"
            alternative = "off" if current == "on" else "on"
            key = "lazy_load_utilities"
            values = {"on": True, "off": False}
        elif action == "set-source":
            current = "user" if config.preferred_component_source == "manual" else "package"
            alternative = "package" if current == "user" else "user"
            key = "preferred_component_source"
            values = {"user": "manual", "package": "managed"}
        else:
            raise ValueError(f"Unsupported configuration action: {action}")
        if value is None:
            if not _confirm(f"Current: {current}. Switch to {alternative}?"):
                print("Unchanged.")
                return 0
            value = alternative
        if value not in values:
            raise ValueError(f"Expected one of: {', '.join(values)}")
        if value != current:
            config.data[key] = values[value]
            _save(config)
        print(f"{action}: {value}")
        return 0


def migrate(paths, requested, copy_applets, copy_modules):
    if paths.packaged:
        raise ValueError("Packaged Hub runtimes cannot migrate Portable/Integrated mode.")
    current = paths.runtime.source_mode
    target_mode = requested or ("integrated" if current == "portable" else "portable")
    if target_mode == current:
        print(f"Already Source — {current.capitalize()}. No migration needed.")
        return 0
    target = RuntimePaths.for_source_mode(paths.program_root, target_mode)
    with runtime_guard(paths, target):
        plan = build_plan(paths, target_mode)
        config = _config(paths)
        print(f"Source runtime: {current} -> {target_mode}")
        for label, source, dest in (
            ("Configuration", paths.config_root, target.config_root),
            ("User applets", paths.active_manual_applet_store, target.active_manual_applet_store),
            ("User modules", paths.active_manual_module_store, target.active_manual_module_store),
        ):
            print(f"{label}: {source} -> {dest}")
        print(f"Copy applets: {'yes' if copy_applets else 'no'}; copy modules: {'yes' if copy_modules else 'no'}")
        policy = "replace"
        if plan.config_conflict:
            try:
                choice = input("Target configuration exists. Use current (backup target), keep target, or cancel? [current/keep/cancel] ").strip().lower()
            except EOFError:
                choice = "cancel"
            if choice not in {"current", "keep"}:
                print("Cancelled.")
                return 1
            policy = "replace" if choice == "current" else "keep"
        if copy_applets and plan.applet_conflicts:
            print("Existing applets will be skipped: " + ", ".join(plan.applet_conflicts))
        if copy_modules and plan.module_conflicts:
            print("Existing modules will be skipped: " + ", ".join(plan.module_conflicts))
        if not _confirm("Migrate runtime? Existing source files will be retained."):
            print("Cancelled.")
            return 1
        _save(config)
        result = migrate_source_runtime(plan, copy_applets=copy_applets, copy_modules=copy_modules,
                                        config_policy=policy, skip_component_conflicts=True)
        print(f"Migration completed: {result.target_mode}; configuration {result.config_action}.")
        print(f"Copied applets: {len(result.copied_applets)}; modules: {len(result.copied_modules)}.")
        print("Launch LinSpectacles to use the new runtime.")
        return 0
