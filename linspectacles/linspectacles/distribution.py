"""Locate the published descriptor and README across source and RPM layouts."""
from pathlib import Path

DESCRIPTOR = "suite-pythoine-component.json"


def distribution_root(program_root):
    root = Path(program_root).resolve()
    if (root / DESCRIPTOR).is_file():
        return root
    parent = root.parent
    if (parent / "linspectacles").resolve() == root and (parent / DESCRIPTOR).is_file():
        return parent
    return root


def readme_path(program_root):
    return distribution_root(program_root) / "README.md"


def launch_targets(program_root):
    root = Path(program_root).resolve()
    return {root / "main.py", distribution_root(root) / "main.py"}
