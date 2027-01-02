<p align="center">
  <img src="linspectacles/assets/linspectacles-logo.png" alt="LinSpectacles penguin X-ray roundel" width="180">
</p>

# LinSpectacles Hub

**Linux Inspection Suite — Expose. Explore. Explain.**

LinSpectacles is a modular Linux inspection ecosystem built around focused, read-only inspection utilities. While standalone-capable **[Applets](https://github.com/linspectacles/)** inspect Linux subsystems independently, **LinSpectacles Hub** provides an optional integrated workbench for discovering, organizing and using them together, with optional **Hub Modules** available to extend the workbench itself.

Current release: **0.4.2**

Repository: <https://github.com/linspectacles/linspectacles-hub>

### What is LinSpectacles Hub?

LinSpectacles Hub is the integrated workbench for the LinSpectacles applet family. It is useful when several inspectors are installed, but it is deliberately **not required** for an applet to run.

The Hub provides the Dashboard, sidebar navigation, configuration, applet discovery/loading, Hub Module infrastructure, common presentation settings and integration points. Each applet retains its own inspection logic, runtime requirements and standalone launcher.

The Hub source release is deliberately **Hub-only**: applet and Hub Module payloads are released separately and can follow their own version and packaging cadence.

<p align="center">
  <a href="https://linspectacles.github.io/screenshots/hub/linspectacles-hub.png">
    <img
      src="https://linspectacles.github.io/screenshots/hub/linspectacles-hub.png"
      alt="LinSpectacles Hub screenshot"
      width="900"
    >
  </a>
</p>

> **Applets inspect. The Hub connects, organizes and contextualizes them.**

### Highlights

- Optional integrated **LinSpectacles Hub** with a dark interface.
- Standalone-capable applets remain independently usable outside the Hub.
- **Launch Standalone...** for the active embedded applet.
- Right-click an applet in the sidebar for **Options...**, where supported.
- Manifest-first discovery: applet/module metadata is read without importing component Python code.
- ZIP installation and version-aware updates for User applets and Hub Modules through Configuration or Dashboard/sidebar drag-and-drop.
- Optional **lazy loading** so enabled applets are imported only when first opened.
- Built-in **Dashboard** reports host-known state without triggering applet scans.
- **Inspection Coverage** with Enabled Only and Loaded Only filters.
- Independent **[Hub Modules](https://github.com/linspectacles/linspectacles.github.io/tree/main/modules)** for workbench capabilities that are not standalone inspectors.
- **Module API 8**, with compatibility for earlier Module APIs.
- Logical-module **Enabled** and **Dashboard** controls.
- Permissive offline module nue: uncatalogued installed modules remain valid.
- Runtime mode owns the single **User** component location: Source Portable uses the Hub tree; Source Integrated and Packaged use XDG user data. The known **Package-managed/system** source is discovered separately; duplicate physical copies remain visible in Configuration while ordinary navigation follows the user's User/Package-managed preference.
- RPM-managed system components are visible to the Hub but remain owned by DNF/RPM.
- Portable integration metadata for **[Suite Pythoine](https://github.com/pythoine/suite/)**.
- The Hub itself remains unprivileged.
- No automatic/background network access is required by the Hub.

---

## Setting up LinSpectacles Hub

There are three ways in which LinSpectacles Hub can launch:

- Run it directly from source
- Install it as a **[Suite Pythoine](https://github.com/pythoine/suite/)** component
- Install it as a System Package from **[COPR](https://copr.fedorainfracloud.org/coprs/brunonlinespace/linspectacles/)** (Fedora-only, for now)

LinSpectacles Hub should run on any Linux system provided the required dependencies are installed.

### Running from source

LinSpectacles Hub requires **Python 3** and **PyQt6**.

From the source root:

```bash
python3 main.py
```

Useful launch forms:

```bash
python3 main.py --suite-pythoine
python3 main.py --component-info
```

Applet-specific dependencies belong to the individual applets rather than to the Hub.

### As a managed Suite Pythoine component

Drag-and-drop the ```.zip``` file directly onto the **[Suite Pythoine](https://github.com/pythoine/suite/)** Dashboard. The descriptor identifies LinSpectacles Hub as an **Extension**, with no file-routing or new-file role.

### Installing as a system package (Fedora-only, for now)

LinSpectacles packages are published through **[COPR](https://copr.fedorainfracloud.org/coprs/brunonlinespace/linspectacles/)**. Enable the repository:

```bash
sudo dnf copr enable brunonlinespace/linspectacles
```

Install only the Hub:

```bash
sudo dnf install linspectacles-hub
```

Install the Hub with the recommended official Hub Modules:

```bash
sudo dnf install linspectacles
```

Install the complete official applet collection without the Hub:

```bash
sudo dnf install linspectacles-applets
```

Install the complete LinSpectacles suite — Hub, official Hub Modules and all official applets:

```bash
sudo dnf install linspectacles-full
```

The dependency-only metapackages are maintained in **[LinSpectacles Metapackages](https://github.com/linspectacles/linspectacles.github.io/tree/main/metapackages)**. Individual Hub, module and applet RPMs remain independently installable.

---

## Interface

### The Dashboard

Dashboard is the Hub's only built-in content page. It reports host-known state without opening applets or running their scans.

Built-in surfaces include:

- installed applet count
- enabled applet count
- applets loaded in the current session
- lazy-loading state
- enabled/installed Hub Module state
- **Inspection Coverage** for discovered applets
- **Hub State** for host-level/session information

Inspection Coverage can be filtered with **Enabled Only** and **Loaded Only**. When both are selected, both conditions must be satisfied.

Enabled Hub Modules may contribute Dashboard content, Hub State items and additional Inspection Coverage information. Their Dashboard contributions can be hidden without disabling the module itself.

### The Sidebar

Sidebar is always visible. Dashboard button remains fixed at the top of the sidebar, identified by a house icon.

Enabled applets appear beneath it as inspection views. A green indicator identifies applets loaded into the current Hub session, independently of which applet is selected. An enabled organizer module may provide a richer navigation model while the Hub retains ownership of applet activation and lifecycle.

When an applet is active, **Launch Standalone...** starts its declared standalone launcher as a separate process. The embedded instance remains in place.

Right-clicking an applet offers **Launch Standalone...** and, where supported, **Options...** to open its existing settings dialog. Opening Options does not change the currently selected applet.

### Documentation, Help and Configuration

Hub has been designed to be intuitive, button-driven and with a single source of truth: **F1** opens this documentation directly. **Configuration → About** provides Quick Tour, License, README, Repository and Issues links. Enabled modules may contribute compact contextual actions above **Launch Standalone...**; Encyclopedia's **What's This?** uses this surface.

**Source — Portable** stores host preferences beneath the Hub tree:

```text
config/
```

**Source — Integrated** and **Packaged** use:

```text
${XDG_CONFIG_HOME:-~/.config}/linspectacles/
```

Manual applets/modules likewise follow runtime ownership: internal for Source Portable, XDG user data for Integrated/Packaged. Module data is namespaced within the active configuration model so one module cannot accidentally share another module's state.

### Hub shortcuts

| Shortcut | Action |
| --- | --- |
| `Ctrl+.` | Next applet |
| `Ctrl+,` | Previous applet |
| `Ctrl+W` | Dashboard |
| `Ctrl+Shift+/` | Open Configuration... |
| `Ctrl+Shift+F` | Focus applet search |
| `F1` | Hub documentation |
| `F5` | Launch active applet standalone |
| `Shift+F1` | What's This? when provided by Encyclopedia |

---

## Applets

An **applet** is a focused inspection application that can run independently or integrate into LinSpectacles Hub. Applets do not depend on the Hub to function standalone.

Full applet index is available here: <https://github.com/linspectacles/>

### Applet discovery

LinSpectacles discovers applets from exactly two sources:

1. the runtime-owned **User** component location; and
2. the known **Package-managed/system** location.

User storage is not an independent folder preference:

- **Source — Portable:** `<Hub>/applets/`
- **Source — Integrated:** `${XDG_DATA_HOME:-~/.local/share}/linspectacles/applets/`
- **Packaged:** `${XDG_DATA_HOME:-~/.local/share}/linspectacles/applets/`

The current Fedora package-managed provider reads RPM applets from `/usr/libexec/linspectacles/applets/` (or the packaged system root). LinSpectacles does not silently scan other manual stores.

If User and Package-managed sources both contain the same logical applet ID, **both copies remain discovered and visible in Configuration**. Ordinary sidebar navigation shows the enabled copy from the global **Prefer User / Prefer Package-managed** setting. If only one enabled copy exists, that copy is shown regardless of preference. Version numbers do not determine which installed copy is used, and no persistent applet registry is created.

A normal User applet with a nested implementation looks like:

```text
<user-root>/applets/my_applet/
  applet.json
  __init__.py
  standalone.py
  my_applet/
    __init__.py
    applet.py
```

### Applet management

Use **Configuration... → Applets** to inspect discovered copies and manage the runtime-owned User source. The Hub-owned page includes permanent applet search; `Ctrl+Shift+F` focuses search, and type-to-search works from Dashboard/sidebar navigation contexts without requiring Applet Organizer.

**Add Applet...**, ZIP drag-and-drop installation and updates, **Remove**, and **Open User Applets Folder** operate only on the active User source. Package-managed applets remain visible but are package-provider owned and cannot be replaced or deleted by LinSpectacles.

Applet and Hub Module ZIP archives can be installed or updated by dragging them onto the Hub Dashboard or sidebar, without opening Configuration. The corresponding **Configuration → Applets** and **Configuration → Modules** pages also accept ZIP drops, alongside **Add Applet...** and **Add Module...**.

When the same logical component is already installed in the User store, only a newer incoming version can be offered as an update; equal or older versions are refused. After confirmation, the Hub validates and stages the archive before replacing the User copy, retains Hub settings and attempts rollback if replacement fails. Restart the Hub to activate updated code. Package-managed copies are never replaced.

For source builds, **Configuration → Runtime** can migrate the Hub between Portable and Integrated. Configuration is copied to the target runtime; manual applets/modules may be copied optionally; existing destination component folders are never overwritten; the old side is left intact; desktop integration is removed/created as appropriate; and the Hub restarts using the target paths.

---

## Command-line options

The installed Hub command is `linspectacles`. Run it without arguments to launch Dashboard. From an extracted source release, use `python3 main.py` instead.

### Hub

| Short | Long | Behaviour |
| --- | --- | --- |
| `-d` | `--diagnostics` | Read-only diagnostics, runtime and configuration/component paths |
| `-l` | `--launch` | Launch Dashboard |
| `-r` | `--refresh` | Rediscover components in the running Hub, without scanning Linux |
| `-rs` | `--restart` | Gracefully restart the running Hub, not the operating system |
| `-v` | `--version` | Show the Hub version |

### Configuration

| Command | Behaviour |
| --- | --- |
| `-c`, `--config` | Open Hub Configuration (reuse the running Hub where available) |
| `--config set-lazy on/off` | Set lazy loading; omit the value to offer a change to the opposite state |
| `--config set-source user/package` | Set preferred component source; omit the value to offer a switch |
| `--config user-folder` | Open the active user configuration folder |
| `-cm`, `--config-migration portable/integrated` | Migrate a Source runtime; omit the target to offer the alternative mode |

Migration accepts `-copy-applets` and/or `-copy-modules` to copy the corresponding User components. Without these flags only configuration and runtime integration are migrated. Existing component directories are skipped, not overwritten; an existing target configuration requires an explicit choice. Migration cannot change a Packaged runtime. Launch the Hub again after terminal migration.

### Applets

| Short | Long | Behaviour |
| --- | --- | --- |
| `-a` | `--applet` | List applets if no argument is supplied |
| | `--applet set-on APPLET_ID` | Enable installed applet |
| | `--applet set-off APPLET_ID` | Disable installed applet |
| | `--applet user-folder` | Open the runtime-owned User applet folder |
| `-aa` | `--applet-add FILEPATH.zip` | Install or update a User applet |
| `-ag` | `--applet-group [GROUP]` | List effective Applet Organizer groups, or launch each member standalone |
| `-al` | `--applet-list` | List applets, sources, versions and enablement |
| `-ar` | `--applet-remove APPLET_ID` | Remove only the User copy |
| `-as` | `--applet-standalone APPLET_ID` | Launch the selected installed applet standalone, without starting the Hub |
| `-o` | `--open APPLET_ID` | Open an enabled applet in the Hub; equivalent to `--applet APPLET_ID` |
| `-og` | `--open-group [GROUP]` | Equivalent to `--applet-group` |
| `-os` | `--open-standalone APPLET_ID` | Equivalent to `--applet-standalone APPLET_ID` |
| `-g` | `--group [GROUP]` | Equivalent to `--applet-group` |
| `-s` | `--standalone APPLET_ID` | Equivalent to `--applet-standalone APPLET_ID` |

Logical applet IDs enable/disable all installed copies; source-qualified instance IDs can address a particular copy. Standalone launch follows the preferred component source and is independent of Hub enablement.

Applet launch commands accept a full ID, a source-qualified instance ID or an automatically generated alias: the first three characters of the first and last logical ID particles (for example, `problem-finder` → `profin` and `power-thermal-inspector` → `powins`). Full IDs take priority; if an alias is ambiguous, use a full ID. Aliases are not accepted for component-management operations.

Group commands require the Applet Organizer module to be installed. They use the installed Organizer’s default and user-defined layers, with saved applet assignments overriding defaults. Unknown installed applets without an override use the Organizer’s Unsorted layer. Each logical applet is assigned to one layer, regardless of Hub enablement; favourites remain a separate navigation preference. Run `linspectacles -g` to list them or `linspectacles -g "My Group"` to open the installed members in separate standalone windows. Missing or unlaunchable members are reported without preventing the remaining members from launching.

### Hub Modules

| Short | Long | Behaviour |
| --- | --- | --- |
| `-m` | `--module` | List Hub Modules if no argument is supplied |
| | `--module set-on MODULE_ID` | Enable the logical module |
| | `--module set-off MODULE_ID` | Disable the logical module |
| | `--module user-folder` | Open the runtime-owned User module folder |
| `-ma` | `--module-add FILEPATH.zip` | Install or update a User module |
| `-ml` | `--module-list` | List modules, sources, versions and enablement |
| `-mr` | `--module-remove MODULE_ID` | Remove only the User copy |

### Help

| Command | Behaviour |
| --- | --- |
| `-h`, `--help` | Terminal help |
| `--help readme` | Open the public root README |
| `--help tour` | Open the offline Quick Tour dialog |
| `-h shortcuts`, `--help shortcuts` | List built-in Hub keyboard shortcuts |

The Quick Tour opens on demand; it does not change startup behaviour or contextual applet help.

Both short and long forms accept the same arguments. Terminal settings changes, component changes and runtime migration require the Hub to be closed; close older Hub versions sharing the same stores as well. Installation, removal and migration require confirmation. Add commands update only newer versions of an existing User component, preserving Hub settings. Package-managed component files are never installed, replaced or removed through these commands.

`--component-info` prints the Suite Pythoine identity descriptor. `--suite-pythoine` supplies the Suite Pythoine launch context (Source Integrated unless an explicit runtime setting overrides it). It is not a separate application or a connection to Suite Pythoine.

Unsupported arguments report an error and suggest `--help`.

---

## Branding

The approved LinSpectacles mark is stored under `assets/` and is used for application identity and About presentation.

Project identity:

```text
LinSpectacles
Linux Inspection Suite
Expose. Explore. Explain.
```

Host identity:

```text
LinSpectacles Hub
```

Technical organisation ID:

```text
linspectacles
```

Publisher/editor identity:

```text
brunonlinespace
```

## License

LinSpectacles Hub is licensed under the **GNU General Public License v3.0 or later**.

See `LICENSE` for the complete license text.

Copyright © 2026 Bruno G. Machado (**[brunonlinespace](https://github.com/brunonlinespace/)**).

## Links

- LinSpectacles Hub: <https://github.com/linspectacles/linspectacles-hub>
- LinSpectacles Hub Issues: <https://github.com/linspectacles/linspectacles-hub/issues>
- LinSpectacles Hub Modules: <https://github.com/linspectacles/linspectacles.github.io/tree/main/modules>
- LinSpectacles Applet Index: <https://github.com/linspectacles>
- LinSpectacles Metapackages: <https://github.com/linspectacles/linspectacles.github.io/tree/main/metapackages>
- LinSpectacles Website: <https://linspectacles.neocities.org>
- Publisher: <https://github.com/brunonlinespace>
