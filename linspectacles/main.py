#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# LinSpectacles - Linux Inspection Suite
# Copyright (C) 2026 brunonlinespace
# GPL-3.0-or-later

import argparse
import json
import sys
import zipfile
from pathlib import Path

PROGRAM_ROOT = Path(__file__).resolve().parent

HELP_TEXT = """LinSpectacles Hub — Linux Inspection Suite
Expose. Explore. Explain.

Usage: linspectacles [OPTIONS]

HUB
  -d,  --diagnostics                 Read-only diagnostics, runtime and paths
  -l,  --launch                      Launch Dashboard (also the default)
  -r,  --refresh                     Rediscover installed components in running Hub
  -rs, --restart                     Restart the running Hub (not Linux)
  -v,  --version                     Show Hub version

CONFIG
  -c,  --config                      Open Hub Configuration
       --config set-lazy [on|off]    Set lazy loading; omit value to offer toggle
       --config set-source [user|package]
                                     Set source preference; omit value to offer toggle
       --config user-folder          Open the active user configuration folder
  -cm, --config-migration [portable|integrated]
                                     Migrate Source runtime; omit target to offer switch
       -copy-applets                 Copy User applets during migration
       -copy-modules                 Copy User modules during migration

APPLETS
  -a,  --applet                      List installed applets
       --applet set-on APPLET_ID     Enable installed applet
       --applet set-off APPLET_ID    Disable installed applet
       --applet user-folder          Open User applets folder
       --applet APPLET_ID            Open applet in Hub
  -aa, --applet-add FILEPATH.zip     Install or update a User applet
  -ag, --applet-group [GROUP]        List effective groups or launch a group standalone
  -al, --applet-list                 List installed applets
  -ar, --applet-remove APPLET_ID     Remove only the User applet copy
  -as, --applet-standalone APPLET_ID Launch standalone, without opening Hub
  -o,  --open APPLET_ID              Open applet in Hub
  -og, --open-group [GROUP]          Same as --applet-group
  -os, --open-standalone APPLET_ID   Launch standalone, without opening Hub
  -g,  --group [GROUP]               Same as --applet-group
  -s,  --standalone APPLET_ID        Launch standalone, without opening Hub

MODULES
  -m,  --module                      List installed Hub Modules
       --module set-on MODULE_ID     Enable logical module
       --module set-off MODULE_ID    Disable logical module
       --module user-folder          Open User modules folder
  -ma, --module-add FILEPATH.zip     Install or update a User module
  -ml, --module-list                 List installed modules
  -mr, --module-remove MODULE_ID     Remove only the User module copy

HELP
  -h,  --help                        Show terminal help
       --help readme                 Open public README
       --help tour                   Open Quick Tour dialog
       --help shortcuts              List built-in Hub keyboard shortcuts

INTEGRATION
       --component-info              Print Suite Pythoine component JSON
       --suite-pythoine              Use Suite Pythoine launch context

Close the Hub before terminal changes to settings, components or runtime.
Add/remove and migration require confirmation. Package-managed files are read-only.
Logical applet IDs enable/disable all copies; source-qualified IDs address one.
Standalone launch respects preferred source, independently of Hub enablement.
Opening applets accepts full IDs or generated aliases (first three characters
of the first and last ID particles; e.g. problem-finder -> profin).
Use full IDs if aliases collide. Group commands use Applet Organizer layers, with saved user assignments
overriding defaults; quote group names containing spaces.

Repository:
  https://github.com/linspectacles/linspectacles-hub"""


class HubArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, f"linspectacles: error: {message}\nTry 'linspectacles --help' for usage.\n")


def component_info():
    from linspectacles.distribution import DESCRIPTOR, distribution_root
    path = distribution_root(PROGRAM_ROOT) / DESCRIPTOR
    return json.loads(path.read_text(encoding="utf-8"))


def _parse(argv):
    parser = HubArgumentParser(prog="linspectacles", add_help=False, allow_abbrev=False)
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("-h", "--help", nargs="?", choices=("readme", "tour", "shortcuts"), const=True)
    actions.add_argument("-v", "--version", action="store_true")
    actions.add_argument("--component-info", action="store_true")
    actions.add_argument("-d", "--diagnostics", action="store_true")
    actions.add_argument("-l", "--launch", action="store_true")
    actions.add_argument("-r", "--refresh", action="store_true")
    actions.add_argument("-rs", "--restart", action="store_true")
    actions.add_argument("-c", "--config", nargs="*")
    actions.add_argument("-cm", "--config-migration", nargs="?", const=True,
                         choices=("portable", "integrated"))
    actions.add_argument("-a", "--applet", nargs="*")
    actions.add_argument("-aa", "--applet-add")
    actions.add_argument("-al", "--applet-list", "--list-applets", action="store_true")
    actions.add_argument("-ar", "--applet-remove")
    actions.add_argument("-as", "--applet-standalone", "-os", "--open-standalone",
                         "-s", "--standalone", dest="standalone")
    actions.add_argument("-ag", "--applet-group", "-og", "--open-group",
                         "-g", "--group", dest="group", nargs="?", const=True)
    actions.add_argument("-o", "--open", dest="open_applet")
    actions.add_argument("-m", "--module", nargs="*")
    actions.add_argument("-ma", "--module-add")
    actions.add_argument("-ml", "--module-list", "--list-modules", action="store_true")
    actions.add_argument("-mr", "--module-remove")
    # Existing runtime output remains available for compatibility; paths are
    # now part of diagnostics rather than a separate command.
    actions.add_argument("--runtime", action="store_true")
    parser.add_argument("--suite-pythoine", action="store_true")
    parser.add_argument("-copy-applets", action="store_true")
    parser.add_argument("-copy-modules", action="store_true")
    o = parser.parse_args(argv)
    if (o.copy_applets or o.copy_modules) and o.config_migration is None:
        parser.error("copy options require --config-migration")
    if o.config:
        action, *args = o.config
        allowed = {"set-lazy": ("on", "off"), "set-source": ("user", "package"), "user-folder": ()}
        if action not in allowed or len(args) > 1 or (args and args[0] not in allowed[action]):
            parser.error("invalid --config action or value; see --help")
    for kind in ("applet", "module"):
        values = getattr(o, kind)
        if not values:
            continue
        action, *args = values
        if action in ("set-on", "set-off"):
            if len(args) != 1 or not args[0].strip():
                parser.error(f"--{kind} {action} requires one component ID")
        elif action == "user-folder":
            if args:
                parser.error(f"--{kind} user-folder requires no extra arguments")
        elif kind == "applet" and not args and action.strip():
            o.open_applet = action
        else:
            parser.error(f"invalid --{kind} action; see --help")
    for value in (o.open_applet, o.standalone, o.applet_add, o.applet_remove, o.module_add, o.module_remove):
        if value is not None and not value.strip():
            parser.error("a nonempty component ID or file path is required")
    if isinstance(o.group, str) and not o.group.strip():
        parser.error("a nonempty group name is required")
    return o


def main():
    o = _parse(sys.argv[1:])
    # Information commands should not create __pycache__ in source stores.
    sys.dont_write_bytecode = True
    try:
        return _dispatch(o)
    except (OSError, ValueError, RuntimeError, ImportError, zipfile.BadZipFile, TypeError, AttributeError, KeyboardInterrupt) as exc:
        print(f"linspectacles: {exc}", file=sys.stderr)
        return 1


def _dispatch(o):
    if o.help is True:
        print(HELP_TEXT)
        return 0
    if o.version:
        from linspectacles import VERSION
        print(f"LinSpectacles Hub {VERSION}")
        return 0
    if o.component_info:
        print(json.dumps(component_info(), ensure_ascii=False))
        return 0
    from linspectacles.paths import RuntimePaths
    paths = RuntimePaths.for_program(PROGRAM_ROOT, integrated_source=o.suite_pythoine)

    if o.help == "readme":
        from linspectacles.cli_commands import open_readme
        return open_readme(PROGRAM_ROOT)
    if o.help == "tour":
        from linspectacles.ui.quick_tour import run_quick_tour
        return run_quick_tour(PROGRAM_ROOT)

    info = None
    if o.diagnostics:
        info = "diagnostics"
    elif o.help == "shortcuts":
        info = "list-shortcuts"
    elif o.applet_list or o.applet == []:
        info = "list-applets"
    elif o.module_list or o.module == []:
        info = "list-modules"
    elif o.runtime:
        info = "runtime"
    if info:
        from linspectacles.cli_info import run_information_command
        return run_information_command(PROGRAM_ROOT, info, integrated_source=o.suite_pythoine)

    if o.refresh or o.restart:
        from linspectacles.cli_control import send_command
        try:
            reply = send_command(PROGRAM_ROOT, "refresh" if o.refresh else "restart")
        except (OSError, RuntimeError, ValueError, UnicodeError) as exc:
            print(f"linspectacles: no reachable running Hub instance: {exc}", file=sys.stderr)
            return 1
        print(reply.get("message", "Hub request completed."), file=sys.stdout if reply["ok"] else sys.stderr)
        return 0 if reply["ok"] else 1

    from linspectacles import cli_commands as commands
    if o.standalone is not None:
        return commands.standalone(paths, o.standalone)
    if o.group is not None:
        return commands.applet_group(paths, None if o.group is True else o.group)
    if o.config_migration:
        return commands.migrate(paths, None if o.config_migration is True else o.config_migration,
                                o.copy_applets, o.copy_modules)
    if o.config:
        return commands.config_command(paths, o.config[0], o.config[1] if len(o.config) > 1 else None)
    for kind in ("applet", "module"):
        for operation in ("add", "remove"):
            argument = getattr(o, f"{kind}_{operation}")
            if argument is not None:
                return commands.component_command(paths, kind, operation, argument)
        values = getattr(o, kind)
        if values and (kind == "module" or values[0] in ("set-on", "set-off", "user-folder")):
            return commands.component_command(paths, kind, values[0], values[1] if len(values) > 1 else None)

    if o.config == []:
        from linspectacles.cli_control import send_command
        try:
            reply = send_command(PROGRAM_ROOT, "config")
        except (OSError, RuntimeError, ValueError):
            pass
        else:
            print(reply.get("message", "Hub request completed."), file=sys.stdout if reply["ok"] else sys.stderr)
            return 0 if reply["ok"] else 1

    if o.open_applet is not None:
        o.open_applet = commands.resolve_open_applet(paths, o.open_applet)

    # Qt must not interpret Hub-only arguments.
    sys.argv[:] = [sys.argv[0]]
    from linspectacles.host import run
    from linspectacles.cli_guard import runtime_guard
    with runtime_guard(paths, shared=True):
        return run(PROGRAM_ROOT, integrated_source=o.suite_pythoine,
                   startup_applet_id=o.open_applet, force_dashboard=o.launch,
                   startup_configuration=o.config == [])


if __name__ == "__main__":
    raise SystemExit(main())
