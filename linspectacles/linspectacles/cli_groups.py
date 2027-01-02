"""Read-only CLI adapter for the installed Applet Organizer's effective layers.

Organizer 0.2.0 has no headless provider API. Read its existing data file and
literal default layer model and applet catalogue from the preferred installed module, without importing
or executing the module or maintaining a second catalogue of defaults.
"""
import ast
import json

from .applets import normalize_applet_id

ORGANIZER_ID = "applet-organizer"


def _literal_constants(tree):
    wanted = {"DEFAULT_GROUP_ORDER", "APPLET_CATALOG", "ORGANIZATION_MODEL", "OLD_BUILTIN_GROUPS"}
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
    catalog = constants.get("APPLET_CATALOG")
    model = constants.get("ORGANIZATION_MODEL")
    legacy = constants.get("OLD_BUILTIN_GROUPS", ())
    if (not isinstance(defaults, (list, tuple)) or not defaults
            or not all(isinstance(x, str) and x.strip() for x in defaults)
            or "Unsorted" not in defaults
            or not isinstance(catalog, dict)
            or not all(isinstance(key, str) and isinstance(entry, (list, tuple))
                       and len(entry) >= 2 and isinstance(entry[1], str) and entry[1].strip()
                       for key, entry in catalog.items())
            or model != "layers-v1"
            or not isinstance(legacy, (set, list, tuple))
            or not all(isinstance(x, str) and x.strip() for x in legacy)):
        raise ValueError("Unsupported Applet Organizer layer model; cannot safely resolve groups.")
    return list(defaults), {key: entry[1].strip() for key, entry in catalog.items()}, set(legacy), model


def read_groups(paths, config, registry, applets):
    """Return effective layer names and deduplicated logical applet memberships.

    The module need only be installed. Its settings are logical-module-owned,
    and the same source preference as the Hub selects its implementation.
    """
    copies = registry.manifests_for(ORGANIZER_ID)
    if not copies:
        raise ValueError("Applet Organizer is not installed in the active Hub runtime.")
    preferred = [m for m in copies if m.origin == config.preferred_component_source]
    manifest = (preferred or copies)[0]
    defaults, catalog, legacy, model = _organizer_model(manifest)
    file = paths.module_storage_root / manifest.module_id / "organizer.json"
    try:
        raw = json.loads(file.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raw = {}
    except (OSError, ValueError, UnicodeError) as exc:
        raise ValueError(f"Could not read saved Applet Organizer groups: {exc}") from exc
    if not isinstance(raw, dict):
        raise ValueError("Applet Organizer settings must be a JSON object.")
    saved_model = raw.get("organization_model")
    if saved_model not in (None, "", model):
        raise ValueError(f"Unsupported saved Organizer model: {saved_model!r}.")
    overrides = raw.get("category_overrides", {})
    order = raw.get("group_order", [])
    if (not isinstance(overrides, dict) or not isinstance(order, list)
            or not all(isinstance(name, str) for name in order)
            or not all(isinstance(value, str) for value in overrides.values())):
        raise ValueError("Invalid saved Applet Organizer layer assignments or order.")

    # A saved assignment replaces, rather than supplements, the catalogue
    # assignment. Legacy built-in labels map back to the Organizer's current
    # default; the file itself is never migrated or written by this command.
    assignments = {}
    for applet_id, name in overrides.items():
        name = name.strip()
        if not name:
            continue
        try:
            logical = normalize_applet_id(applet_id)
        except ValueError as exc:
            raise ValueError(f"Invalid saved group member ID: {applet_id!r}") from exc
        if saved_model != model and name in legacy:
            name = catalog.get(logical, "Unsorted")
        if logical in assignments and assignments[logical] != name:
            raise ValueError(f"Conflicting saved groups for applet {logical!r}.")
        assignments[logical] = name

    # Preserve the configured layer order, including intentionally empty
    # groups. Ensure default layers remain available even without settings.
    order = list(dict.fromkeys(name.strip() for name in order if name.strip()))
    if saved_model != model:
        # The Organizer's older model is interpreted in the current layer
        # order, without exposing superseded built-in category names.
        order = []
    if not order:
        order = list(defaults)
    for name in defaults:
        if name not in order:
            order.append(name)

    groups = {name: [] for name in order}
    installed = sorted({manifest.applet_id for manifest in applets.manifests.values()})
    # Only installed applets receive inferred/default membership. Retain
    # explicitly saved members that are missing, so launch reports them
    # rather than silently dropping a user's assignment.
    members = installed + sorted(set(assignments) - set(installed))
    for logical in members:
        name = assignments.get(logical, catalog.get(logical, "Unsorted"))
        if name not in groups:
            # The Organizer places newly discovered layers before Unsorted.
            index = order.index("Unsorted") if "Unsorted" in order else len(order)
            order.insert(index, name)
            groups[name] = []
        groups[name].append(logical)
    return {name: groups[name] for name in order}
