#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# LinSpectacles - Linux Inspection Suite
# Copyright (C) 2026 brunonlinespace
# GPL-3.0-or-later

"""Version-aware, rollback-protected replacement of runtime-owned User components."""

import re
import shutil
import stat
import tempfile
import zipfile
from itertools import zip_longest
from pathlib import Path, PurePosixPath

_VERSION = re.compile(r"^(\d+(?:\.\d+)*)(?:-((?:(?:exp|rc|r)\d+(?:\.\d+)?)(?:-(?:(?:exp|rc|r)\d+(?:\.\d+)?))*))?$")
_SUFFIX = re.compile(r"(exp|rc|r)(\d+(?:\.\d+)?)$")


def _version_parts(text):
    match = _VERSION.fullmatch(str(text).strip())
    if match is None:
        raise ValueError(f"Cannot safely order component version {text!r}; installation unchanged.")
    base = tuple(int(n) for n in match.group(1).split("."))
    tags = [_SUFFIX.fullmatch(tag) for tag in (match.group(2) or "").split("-") if tag]
    if any(tag is None for tag in tags):
        raise ValueError(f"Cannot safely order component version {text!r}; installation unchanged.")
    # Release revisions (-rN) advance their parent release. Experimental and
    # release-candidate versions remain below the corresponding final release.
    if tags and tags[0].group(1) in {"exp", "rc"}:
        stage = 0 if tags[0].group(1) == "exp" else 1
        stage_number = tuple(int(n) for n in tags[0].group(2).split("."))
        tail = tags[1:]
    else:
        stage = 2
        stage_number = ()
        tail = tags
    if any(tag.group(1) != "r" for tag in tail):
        raise ValueError(f"Cannot safely order component version {text!r}; installation unchanged.")
    revisions = tuple(tuple(int(n) for n in tag.group(2).split(".")) for tag in tail)
    return base, stage, stage_number, revisions


def _compare_number_series(a, b):
    for left, right in zip_longest(a, b, fillvalue=0):
        if left != right:
            return (left > right) - (left < right)
    return 0


def compare_component_versions(incoming, installed):
    """Return 1/0/-1; reject formats without a reliable release ordering."""
    new_base, new_stage, new_stage_n, new_revs = _version_parts(incoming)
    old_base, old_stage, old_stage_n, old_revs = _version_parts(installed)
    comparison = _compare_number_series(new_base, old_base)
    if comparison:
        return comparison
    if new_stage != old_stage:
        return (new_stage > old_stage) - (new_stage < old_stage)
    comparison = _compare_number_series(new_stage_n, old_stage_n)
    if comparison:
        return comparison
    for new_revision, old_revision in zip_longest(new_revs, old_revs, fillvalue=()):
        comparison = _compare_number_series(new_revision, old_revision)
        if comparison:
            return comparison
    return 0


def user_copy(registry, component_id, id_field):
    registry.discover()
    candidates = [m for m in registry.manifests.values()
                  if m.origin == "manual" and getattr(m, id_field) == component_id]
    if len(candidates) > 1:
        raise ValueError("Multiple User copies have this component ID; update refused.")
    return candidates[0] if candidates else None


def _extract_staged(zip_path, staging, root):
    """Reject unsafe member types/paths before extracting an update archive."""
    with zipfile.ZipFile(zip_path) as archive:
        seen = set()
        for entry in archive.infolist():
            name = entry.filename
            relative = PurePosixPath(name)
            if (not name or name.startswith("/") or "\\" in name
                    or not relative.parts or relative.parts[0] != root
                    or any(part in {".", ".."} for part in name.split("/"))
                    or name.rstrip("/") in seen):
                raise ValueError("Component ZIP has an unsafe or duplicate archive member.")
            seen.add(name.rstrip("/"))
            mode = entry.external_attr >> 16
            file_type = stat.S_IFMT(mode)
            if file_type not in (0, stat.S_IFDIR, stat.S_IFREG):
                raise ValueError("Component ZIP contains an unsupported filesystem entry.")
            if entry.is_dir() and file_type == stat.S_IFREG:
                raise ValueError("Component ZIP contains an invalid directory entry.")
            if not entry.is_dir() and file_type == stat.S_IFDIR:
                raise ValueError("Component ZIP contains an invalid file entry.")
        archive.extractall(staging)


def update_user_component(registry, zip_path, root, component_id, kind):
    """Stage and validate new files, then rename old->backup and staged->live.

    On a failed swap, restore the original User directory; do not touch RPM
    installations or user configuration (which lives outside the component).
    """
    id_field = "applet_id" if kind == "applet" else "module_id"
    old = user_copy(registry, component_id, id_field)
    if old is None:
        raise FileNotFoundError(f"No installed User {kind} with ID {component_id!r} to update.")
    if not old.removable or not registry._inside(registry.store, old.directory):
        raise ValueError("Only components owned by the runtime User store can be updated.")
    store = Path(registry.store)
    original = Path(old.directory)
    destination = store / root
    if destination != original and (destination.exists() or destination.is_symlink()):
        raise FileExistsError(f"Destination folder already exists: {destination.name}")

    temporary = Path(tempfile.mkdtemp(prefix=".linspectacles-update-", dir=store))
    backup = temporary / "previous"
    swapped = False
    completed = False
    try:
        _extract_staged(zip_path, temporary, root)
        staged = temporary / root
        # Validate the extracted package through the same manifest-only
        # discovery contract used by normal installed components.
        shadow = type(registry)(
            registry.program_root, store=temporary, system_store=None,
            primary_source=registry.primary_source, primary_key=registry.primary_key,
        )
        shadow.discover()
        staged_manifest = shadow.manifests.get(f"{registry.primary_key}:{component_id}")
        if (staged_manifest is None or staged_manifest.directory != staged.resolve()
                or getattr(staged_manifest, id_field) != component_id):
            raise ValueError("The staged ZIP is not a valid component installation.")
        if compare_component_versions(staged_manifest.version, old.version) <= 0:
            raise ValueError(
                f"Update refused: installed {old.version}, incoming {staged_manifest.version}. "
                "Only a newer version may replace a User component."
            )

        # Both moves stay on the same filesystem. Keep the previous directory
        # intact until the new component is installed and rediscovered.
        original.rename(backup)
        try:
            staged.rename(destination)
            swapped = True
            registry.discover()
            installed = registry.manifests.get(f"{registry.primary_key}:{component_id}")
            if installed is None or installed.directory != destination.resolve():
                raise ValueError("Updated component did not pass installed discovery.")
        except Exception:
            try:
                if swapped:
                    shutil.rmtree(destination)
                backup.rename(original)
                registry.discover()
            except Exception as rollback_error:
                raise RuntimeError(
                    f"Component update failed and automatic restoration failed; "
                    f"previous files remain at {backup}. Restore them before retrying."
                ) from rollback_error
            raise
        completed = True
        return installed
    finally:
        # On a rollback failure keep the previous files in the backup folder;
        # only a successful update may delete that backup.
        if completed or not backup.exists():
            shutil.rmtree(temporary, ignore_errors=True)
