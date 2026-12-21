#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import importlib.util
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
FOLDER_DIR = ROOT_DIR / "linspectacles"
TARGET_MAIN = FOLDER_DIR / "main.py"


def _load_target_main():
    if not TARGET_MAIN.is_file():
        raise FileNotFoundError(f"Target entry point not found: {TARGET_MAIN}")

    # Import the inner application package ahead of the outer wrapper.
    sys.dont_write_bytecode = True
    for candidate in (str(ROOT_DIR), str(FOLDER_DIR)):
        if candidate in sys.path:
            sys.path.remove(candidate)
        sys.path.insert(0, candidate)

    spec = importlib.util.spec_from_file_location("linspectacles_folder_main", TARGET_MAIN)
    if spec is None or spec.loader is None:
        raise ImportError(f"Unable to load module spec from: {TARGET_MAIN}")

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main() -> int:
    target = _load_target_main()

    # Keep PROGRAM_ROOT pointing where linspectacles / extension JSON actually live.
    if hasattr(target, "PROGRAM_ROOT"):
        if (FOLDER_DIR / "linspectacles").is_dir() or (FOLDER_DIR / "suite-pythoine-component.json").is_file():
            target.PROGRAM_ROOT = FOLDER_DIR
        else:
            target.PROGRAM_ROOT = ROOT_DIR

    if not hasattr(target, "main"):
        raise AttributeError(f"{TARGET_MAIN} does not define a main() function")
    return target.main()


if __name__ == "__main__":
    raise SystemExit(main())