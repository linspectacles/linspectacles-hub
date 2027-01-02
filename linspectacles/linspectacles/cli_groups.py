"""Read-only CLI adapter for the installed Applet Organizer's saved layers.

Organizer 0.2.0 has no headless provider API. Read its existing data file and
literal layer model from the preferred installed module, without importing
or executing the module or maintaining a second catalogue of defaults.
"""
import ast
import json

from .applets import normalize_applet_id

ORGANIZER_ID = "applet-organizer"


def _literal_constants(tree):
    wanted = {"DEFAULT_GROUP_ORDER", "ORGANIZATION_MODEL", "OLD_BUILTIN_GROUPS"}
    values = {}
    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue
        for target in node.targets:
            if isinstance(target, ast.Name) and target.id in wanted:
                if target.id in values:
                    raise ValueError(f"Duplicate Organizer declaration: {target.id}")
                try:
                    values[target.id] = ast.literal_eval(node.value)
                except (ValueError, TypeError, SyntaxError) as exc:
                    raise ValueError(f"Unsupported Organizer declaration: {target.id}") from exc
    return values


def _organizer_model(manifest):
    source = (manifest.directory / manifest.entrypoint).resolve()
    if not source.is_relative_to(manifest.directory.resolve()) or not source.is_file():
        raise ValueError("Invalid Applet Organizer entrypoint.")
    try:
        constants = _literal_constants(ast.parse(source.read_text(encoding="utf-8")))
    except SyntaxError as exc:
        raise ValueError("Could not read the installed Applet Organizer layer model.") from exc
    defaults = constants.get("DEFAULT_GROUP_ORDER")
    model = constants.get("ORGANIZATION_MODEL")
    legacy = constants.get("OLD_BUILTIN_GROUPS", ())
    if (not isinstance(defaults, (list, tuple)) or not defaults
            or not all(isinstance(x, str) and x.strip() for x in defaults)
            or model != "layers-v1"
            or not isinstance(legacy, (set, list, tuple))
            or not all(isinstance(x, str) and x.strip() for x in legacy)):
        raise ValueError("Unsupported Applet Organizer layer model; cannot safely identify custom groups.")
    return set(defaults), set(legacy), model


def read_groups(paths, config, registry):
    """Return saved custom layer names and logical applet memberships.

    The module need only be installed. Its settings are logical-module-owned,
    and the same source preference as the Hub selects its implementation.
    """
    copies = registry.manifests_for(ORGANIZER_ID)
    if not copies:
        raise ValueError("Applet Organizer is not installed in the active Hub runtime.")
    preferred = [m for m in copies if m.origin == config.preferred_component_source]
    manifest = (preferred or copies)[0]
    defaults, legacy, model = _organizer_model(manifest)
    file = paths.module_storage_root / manifest.module_id / "organizer.json"
    try:
        raw = json.loads(file.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError, UnicodeError) as exc:
        raise ValueError(f"Could not read saved Applet Organizer groups: {exc}") from exc
    if not isinstance(raw, dict):
        raise ValueError("Applet Organizer settings must be a JSON object.")
    saved_model = raw.get("organization_model")
    if saved_model not in (None, "", model):
        raise ValueError(f"Unsupported saved Organizer model: {saved_model!r}.")
    if saved_model != model:
        # Older saved models must not expose their historical built-in groups.
        defaults |= legacy
    excluded = defaults
    overrides = raw.get("category_overrides", {})
    order = raw.get("group_order", [])
    if (not isinstance(overrides, dict) or not isinstance(order, list)
            or not all(isinstance(name, str) for name in order)
            or not all(isinstance(value, str) for value in overrides.values())):
        raise ValueError("Invalid saved Applet Organizer layer assignments or order.")

    groups = {}
    # The explicit saved order may include a custom layer with no members.
    for name in order:
        name = name.strip()
        if name and name not in excluded:
            groups.setdefault(name, [])
    seen = {}
    for applet_id, name in overrides.items():
        name = name.strip()
        if not name or name in excluded:
            continue
        try:
            logical = normalize_applet_id(applet_id)
        except ValueError as exc:
            raise ValueError(f"Invalid saved group member ID: {applet_id!r}") from exc
        if logical in seen and seen[logical] != name:
            raise ValueError(f"Conflicting saved groups for applet {logical!r}.")
        seen[logical] = name
        members = groups.setdefault(name, [])
        if logical not in members:
            members.append(logical)
    return groups
