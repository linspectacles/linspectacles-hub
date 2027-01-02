"""Generate CLI launch aliases from discovered logical applet IDs only."""
import re

from .applets import normalize_applet_id


def applet_alias(applet_id):
    """First three characters of the first and last ID particles."""
    logical = normalize_applet_id(applet_id)
    particles = [part for part in re.split(r"[-_.]+", logical) if part]
    return particles[0][:3] + particles[-1][:3]


def alias_index(manifests):
    """Physical User/Package-managed copies do not create alias collisions."""
    by_alias = {}
    for logical in sorted({m.applet_id for m in manifests}):
        by_alias.setdefault(applet_alias(logical), []).append(logical)
    return by_alias


def resolve_launch_id(registry, identifier):
    """Resolve only launch arguments; full and source-qualified IDs win."""
    requested = identifier.strip()
    if requested in registry.manifests:
        return requested
    if ":" in requested:
        raise ValueError(f"No installed applet with ID {identifier!r}.")
    logical = normalize_applet_id(requested)
    if registry.manifests_for(logical):
        return logical
    matches = alias_index(registry.manifests.values()).get(requested, [])
    if len(matches) > 1:
        raise ValueError(f"Ambiguous applet alias {requested!r}: {', '.join(matches)}. Use a full applet ID.")
    if matches:
        return matches[0]
    raise ValueError(f"No installed applet with ID or alias {identifier!r}.")
