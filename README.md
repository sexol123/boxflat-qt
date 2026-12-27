# Boxflat-Qt

**Boxflat-Qt** is the standalone **Qt6 / KDE Plasma** edition of [Boxflat](https://github.com/Lawstorant/boxflat), a configuration application for Moza Racing sim-racing hardware. It is a GPL-3.0-only fork that reuses the upstream Moza Racing protocol backend and all 14 device panels while shipping a native KDE Plasma 6 user interface.

Current release: **v0.2.0** (upstream core: **v1.37.2**).

<img alt="Boxflat-Qt Base settings panel" src="screens-qt/5.png">

## Features

- **Native KDE Plasma 6 / Breeze UI:** Builds on system Qt6 Widgets (`QPalette`, Breeze `QStyle`, `QIcon.fromTheme`) and automatically follows Breeze Light, Breeze Dark, and custom KDE colour schemes and accent colours.
- **Native tray and Wayland integration:** Uses `QSystemTrayIcon` (KDE StatusNotifierItem) and the `io.github.sexol123.boxflat-qt` desktop identity for proper Wayland taskbar icons, notifications, and a right-click preset switcher.
- **Full Moza hardware support:** All 14 upstream panels are included — Home, Base, Dash, Wheel, Wheel Old, Pedals, H-Pattern Shifter, Sequential Shifter, Handbrake, Multifunction Stalks, Universal Hub, Presets, Generic Devices, and Other settings.
- **Presets:** Bundled `Default` and `Moza R3 - ETS2` presets, automatic per-game preset switching, and preset import from `.yml`/`.yaml` files.
- **Qt-only installation:** The installer and Flatpak bundle ship only the Qt/KDE frontend. GTK4 source files remain in the repository for clean upstream merges but are not installed or required.
- **Existing settings are preserved:** The native configuration path remains `~/.config/boxflat`, so existing settings and user presets carry over without migration.
- **Conflict-safe coexistence:** If classic GTK Boxflat is running or configured to autostart alongside Boxflat-Qt, the app detects the conflict and offers one-click cleanup so both frontends never fight over `/dev/ttyACM*`.

## Screenshots

<img alt="Boxflat-Qt Home panel" src="screens-qt/1.png">

<img alt="Boxflat-Qt Pedals panel" src="screens-qt/2.png">

<img alt="Boxflat-Qt Presets panel" src="screens-qt/3.png">

<img alt="Boxflat-Qt Other settings panel" src="screens-qt/4.png">

## Dependencies

Boxflat-Qt requires Python 3.11+ and the Python packages below. On KDE Plasma, install the distribution's **system** PyQt6 packages rather than PyPI Qt wheels so Qt loads KDE's native platform theme and Breeze style.

### Debian / Ubuntu / PikaOS

```bash
sudo apt install python3-pyqt6 python3-serial python3-yaml python3-evdev python3-psutil
```

### Arch Linux

```bash
sudo pacman -S python-pyqt6 python-pyserial python-yaml python-evdev python-psutil
```

### Fedora

```bash
sudo dnf install python3-pyqt6 python3-pyserial python3-pyyaml python3-evdev python3-psutil
```

`pkexec` is optional and only used when Boxflat-Qt offers to install udev rules from the application.

## Installation

### Native installation with `install.sh`

Download the source archive `boxflat-qt-0.2.0.tar.gz` from the GitHub Releases page, or use a git checkout:

```bash
tar -xzf boxflat-qt-0.2.0.tar.gz
cd boxflat-qt-0.2.0
sudo ./install.sh
boxflat-qt
```

`install.sh` installs Boxflat-Qt only:

- `/usr/bin/boxflat-qt` — launcher
- `/usr/share/boxflat-qt/` — application backend, Qt UI, data, bundled presets, and icons
- `/usr/share/applications/io.github.sexol123.boxflat-qt.desktop`
- `/usr/share/metainfo/io.github.sexol123.boxflat-qt.metainfo.xml`
- `/usr/share/icons/hicolor/scalable/apps/io.github.sexol123.boxflat-qt.svg`
- `/usr/lib/udev/rules.d/99-boxflat.rules`
- `/usr/share/doc/boxflat-qt/` — license and documentation

The installer never installs or removes classic GTK Boxflat. If an older Qt-only preview layout is found under `/usr/share/boxflat` without a classic `/usr/bin/boxflat` installation, it is migrated safely to `/usr/share/boxflat-qt`; classic GTK installations are left untouched.

To uninstall Boxflat-Qt:

```bash
sudo ./install.sh remove
```

For packaging or staging into a temporary root without touching host udev:

```bash
./install.sh add-prefix /tmp/boxflat-stage no-udev
```

### Flatpak

Release assets include a prebuilt Flatpak bundle:

```bash
flatpak install --user ./boxflat-qt-0.2.0.flatpak
flatpak run io.github.sexol123.boxflat-qt
```

The Flatpak uses the KDE runtime (`org.kde.Platform` / `org.kde.Sdk` 6.11) and `com.riverbankcomputing.PyQt.BaseApp` 6.11 so PyQt6 matches the KDE runtime and keeps KDE/Breeze theming.

To uninstall:

```bash
flatpak uninstall io.github.sexol123.boxflat-qt
```

The Flatpak manifest is kept Flathub-ready in `flatpak/io.github.sexol123.boxflat-qt.yml`, but the app is currently distributed through GitHub Releases only. Flatpak builds run in GitHub Actions (see [README-QT.md](./README-QT.md) for local build instructions).

In Flatpak, persistent configuration lives inside the sandbox at `~/.var/app/io.github.sexol123.boxflat-qt/.config/boxflat` (mapped to `~/.config/boxflat` via `--persist=.config`). Use the Presets panel's **Import** action to bring in preset files from the host; file dialogs use the XDG desktop portal.

## Flatpak udev rule

Flatpak applications cannot install host udev rules themselves. Install the Boxflat udev rule on the host, covering both Moza serial devices and virtual `uinput` devices used by detection fixes:

```bash
sudo tee /etc/udev/rules.d/99-boxflat.rules >/dev/null <<'EOF'
SUBSYSTEM=="tty", KERNEL=="ttyACM*", ATTRS{idVendor}=="346e", ACTION=="add", MODE="0666", TAG+="uaccess"
SUBSYSTEM=="misc", KERNEL=="uinput", OPTIONS+="static_node=uinput", TAG+="uaccess"
EOF
sudo udevadm control --reload-rules
sudo udevadm trigger
```

Unplug and replug your Moza device, or reboot, after installing or updating the rule.

## Running from source

```bash
# Run the Qt/KDE UI from the repository checkout
python3 entrypoint.py --local --ui qt

# Preview all panels without connected Moza hardware
python3 entrypoint.py --local --ui qt --dry-run --demo
```

The default UI is Qt. The `gtk` value for `--ui` (`--ui gtk`) remains available only for upstream GTK development and requires the upstream GTK4/libadwaita dependencies; it is not installed by `install.sh` or the Flatpak bundle.

### Configuration and migration

- Native configuration directory: `~/.config/boxflat` (settings and `presets/`).
- The path is intentionally unchanged from classic Boxflat so existing presets and settings are preserved.
- Flatpak configuration is sandboxed under `~/.var/app/io.github.sexol123.boxflat-qt/.config/boxflat`.
- Bundled presets are copied into the presets directory on first start without overwriting user files.

## Testing and verification

Run the mandatory project verification gate (static checks, metadata consistency, URL audit, and the full headless test suite):

```bash
python3 tools/check_project.py
```

Run AppStream metadata validation:

```bash
appstreamcli validate --no-net io.github.sexol123.boxflat-qt.metainfo.xml
```

Tests use `QT_QPA_PLATFORM=offscreen` and require no Moza hardware or display server. See [README-QT.md](./README-QT.md) for development, Flatpak build, release, and upstream-sync workflows.

## Troubleshooting

- **`Error getting authority` when installing udev rules:** make sure the D-Bus system service is running, or install `udev/99-boxflat.rules` manually as shown above.
- **Wheelbase not detected:** check `ls /dev/ttyACM*`; if nothing appears, verify the kernel's CDC ACM serial driver is available and that the udev rule is installed.
- **No force feedback:** if torque is set to 100%, try 95%, then power-cycle the wheelbase. On older kernels check the [universal-pidff](https://github.com/JacKeTUs/universal-pidff) driver; it is not needed on Linux 6.15+ or backports to 6.14.3 / 6.13.12 / 6.12.24.
- **Conflicting instance warning:** close classic GTK Boxflat (`boxflat`) or remove its `~/.config/autostart/*.desktop` entry; Boxflat-Qt can clean this up from its conflict dialog.
- **Flatpak cannot open a device or game process list:** confirm the host udev rule and permissions are installed, then restart the Flatpak app.

## Credits and license

Boxflat-Qt is developed by Serhii Malieiev and is based on **Boxflat** by Tomasz Pakuła and contributors (upstream: [Lawstorant/boxflat](https://github.com/Lawstorant/boxflat)).

This project is licensed under the **GNU General Public License v3.0 only** (`GPL-3.0-only`). See [LICENSE](./LICENSE) for details. Original upstream copyright and license notices are preserved.
