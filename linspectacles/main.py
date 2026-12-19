#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# LinSpectacles - Linux Inspection Suite
# Copyright (C) 2026 brunonlinespace
# GPL-3.0-or-later

import argparse
import json
import sys
from pathlib import Path

PROGRAM_ROOT = Path(__file__).resolve().parent

HELP_TEXT = """LinSpectacles Hub — Linux Inspection Suite
Expose. Explore. Explain.

Usage: linspectacles [OPTIONS]

Options:
  -h, --help          Show this help message and exit
  -v, --version       Show the installed Hub version
  --component-info    Print Suite Pythoine component JSON
  --suite-pythoine    Launch in Suite Pythoine mode
  --list-applets      List discovered applets and enabled states
  --list-modules      List discovered Hub Modules and enabled states
  --paths             Show Hub configuration and component paths
  --runtime           Show the current Hub runtime mode
  --list-shortcuts    List built-in Hub keyboard shortcuts
  --diagnostics       Check Hub configuration and component manifests (read-only)
  --open APPLET_ID    Open the GUI with the specified enabled applet
  --launch            Launch the GUI directly on Dashboard
  --refresh           Rediscover applets and modules in the running Hub
  --restart           Restart the running Hub application (not Linux)

Run without arguments to launch LinSpectacles Hub.

Documentation:
  Press F1 inside the application to open documentation.

Repository:
  https://github.com/linspectacles/linspectacles-hub"""


class HubArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, f"linspectacles: error: {message}\nTry 'linspectacles --help' for usage.\n")


def component_info():
    path = PROGRAM_ROOT / "suite-pythoine-extension.json"
    return json.loads(path.read_text(encoding="utf-8"))


def main():
    parser = HubArgumentParser(prog="linspectacles", add_help=False)
    parser.add_argument("-h", "--help", action="store_true")
    parser.add_argument("-v", "--version", action="store_true")
    parser.add_argument("--component-info", action="store_true")
    parser.add_argument("--suite-pythoine", action="store_true")
    information = parser.add_mutually_exclusive_group()
    for flag in ("list-applets", "list-modules", "paths", "runtime", "list-shortcuts", "diagnostics"):
        information.add_argument(f"--{flag}", action="store_true")
    information.add_argument("--open", metavar="APPLET_ID")
    information.add_argument("--launch", action="store_true")
    information.add_argument("--refresh", action="store_true")
    information.add_argument("--restart", action="store_true")
    options = parser.parse_args(sys.argv[1:])

    if options.help:
        print(HELP_TEXT)
        return 0
    if options.version:
        from linspectacles import VERSION
        print(f"LinSpectacles Hub {VERSION}")
        return 0
    if options.component_info:
        print(json.dumps(component_info(), ensure_ascii=False))
        return 0

    selected = [flag for flag in ("list-applets", "list-modules", "paths", "runtime", "list-shortcuts", "diagnostics", "refresh", "restart")
                if getattr(options, flag.replace("-", "_"))]
    if selected:
        if options.suite_pythoine:
            parser.error("information commands cannot be combined with --suite-pythoine")
        # -S does not disable bytecode writes. These commands must leave the
        # source and installed user stores untouched, including __pycache__.
        sys.dont_write_bytecode = True
        if selected[0] in ("refresh", "restart"):
            from linspectacles.cli_control import send_command
            try:
                reply = send_command(PROGRAM_ROOT, selected[0])
            except (OSError, RuntimeError, ValueError, UnicodeError) as exc:
                print(f"linspectacles: no reachable running Hub instance: {exc}", file=sys.stderr)
                return 1
            print(reply.get("message", "Hub request completed."), file=sys.stdout if reply["ok"] else sys.stderr)
            return 0 if reply["ok"] else 1
        from linspectacles.cli_info import run_information_command
        return run_information_command(PROGRAM_ROOT, selected[0])

    if (options.open is not None or options.launch) and options.suite_pythoine:
        parser.error("--open/--launch cannot be combined with --suite-pythoine")
    # Qt must not attempt to interpret Hub-only launch options.
    if options.open is not None or options.launch:
        if options.open is not None and not options.open.strip():
            parser.error("--open requires a nonempty applet ID")
        sys.argv[:] = [sys.argv[0]]
    elif options.suite_pythoine:
        sys.argv.remove("--suite-pythoine")
    from linspectacles.host import run
    return run(PROGRAM_ROOT, integrated_source=options.suite_pythoine,
               startup_applet_id=options.open, force_dashboard=options.launch)


if __name__ == "__main__":
    raise SystemExit(main())
