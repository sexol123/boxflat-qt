# qBoxflat

[![GitHub Release](https://img.shields.io/github/v/release/sexol123/qBoxflat)](https://github.com/sexol123/qBoxflat/releases)

**qBoxflat** is the standalone **Qt6 / KDE Plasma** edition of [Boxflat](https://github.com/Lawstorant/boxflat), a configuration application for Moza Racing sim-racing hardware. It is a GPL-3.0-only fork that reuses the upstream Moza Racing protocol backend and all 14 device panels while shipping a native KDE Plasma 6 user interface.

See [GitHub Releases](https://github.com/sexol123/qBoxflat/releases) for the current qBoxflat version and downloads. The upstream core version is tracked separately in `data/version`.

<img alt="qBoxflat Base settings panel" src="screens-qt/2.png">

## Features

- **Native KDE Plasma 6 / Breeze UI:** Builds on system Qt6 Widgets (`QPalette`, Breeze `QStyle`, `QIcon.fromTheme`) and automatically follows Breeze Light, Breeze Dark, and custom KDE colour schemes and accent colours.
- **Native tray and Wayland integration:** Uses `QSystemTrayIcon` (KDE StatusNotifierItem) and the `io.github.sexol123.qBoxflat` desktop identity for proper Wayland taskbar icons, notifications, and a right-click preset switcher that follows active Base/Game filters.
- **Full Moza hardware support:** All 14 upstream panels are included — Home, Base, Dash, Wheel, Wheel Old, Pedals, H-Pattern Shifter, Sequential Shifter, Handbrake, Multifunction Stalks, Universal Hub, Presets, Generic Devices, and Other settings.
- **Presets:** Bundled `Default`, `Moza R3 - ETS2`, and 30+ Moza R3/R5/R9/R12/R16/R21 game presets (including ETS2/ATS 2026), Base and Game filters in the preset list, persistent last-selected preset across restarts, unique one-preset-per-game automatic switching, and preset import from `.yml`/`.yaml` files.
- **Manual update check:** Native builds include an on-demand **Check for updates** button in the About tab (Snap and Flatpak builds stay sandboxed without network access and point to their store updaters).
- **Qt-only installation:** The installer and Flatpak bundle ship only the Qt/KDE frontend, with no upstream UI toolkit dependencies installed or required.
- **Existing settings are preserved:** The native configuration path remains `~/.config/boxflat`, so existing settings and user presets carry over without migration.
- **Conflict-safe coexistence:** qBoxflat checks for running classic upstream Boxflat processes, its `io.github.lawstorant.boxflat` D-Bus name, and conflicting autostart entries. Native installs offer one-click cleanup; inside Flatpak it only warns, since host cleanup is disabled there.

## Screenshots

<img alt="qBoxflat Home panel" src="screens-qt/1.png">

<img alt="qBoxflat Dash settings panel" src="screens-qt/3.png">

<img alt="qBoxflat Wheel settings panel" src="screens-qt/4.png">

<img alt="qBoxflat Pedals panel" src="screens-qt/5.png">

<img alt="qBoxflat About panel" src="screens-qt/6.png">

## Dependencies

qBoxflat requires Python 3.11+ and the Python packages below. On KDE Plasma, install the distribution's **system** PyQt6 packages rather than PyPI Qt wheels so Qt loads KDE's native platform theme and Breeze style.

### Debian / Ubuntu / PikaOS

```bash
sudo apt install python3-pyqt6 python3-pyqt6.qtsvg python3-serial python3-yaml python3-evdev python3-psutil
```

### Arch Linux

```bash
sudo pacman -S python-pyqt6 qt6-svg python-pyserial python-yaml python-evdev python-psutil
```

### Fedora

```bash
sudo dnf install python3-pyqt6 python3-pyserial python3-pyyaml python3-evdev python3-psutil
```

`pkexec` is optional and only used for native udev rule installation/updates. Flatpak and Snap builds never call `pkexec`; they check device access and show copyable host setup commands instead.

## Installation

### Quick install

Run this as your regular user. The script installs dependencies through your distribution's package manager, downloads the latest qBoxflat source from `main`, installs it, and starts the app:

```bash
curl -fsSL https://raw.githubusercontent.com/sexol123/qBoxflat/main/quick-install.sh | bash
```

It supports Debian/Ubuntu/PikaOS (`apt`), Fedora (`dnf`), and Arch Linux (`pacman`). It asks for `sudo` when system packages or qBoxflat itself need installation.

The interface is fully translated into English, German, French, Spanish, Italian, Russian, Ukrainian, Polish, Brazilian Portuguese, Dutch, Romanian, Greek, Simplified Chinese, Traditional Chinese, Japanese, Korean, Tatar, Kazakh, Belarusian, Moldovan, Turkish, Czech, Slovak, Hungarian, Swedish, Danish, Finnish, Norwegian Bokmål, Bulgarian, Croatian, Serbian, Slovenian, Lithuanian, Latvian, Estonian, Indonesian, Vietnamese, Thai, Hindi, Azerbaijani, Uzbek, Georgian, Armenian, Kyrgyz, Catalan, Albanian, Icelandic, Macedonian, Arabic, Hebrew, Persian, Pre-revolutionary Russian, Classical Latin, Swabian, and Pirate English.

### Debian package

GitHub Releases include an architecture-independent `.deb` package for Debian-based distributions, including Debian Sid, PikaOS, and Ubuntu. Download the package, then install it with Discover or run:

```bash
curl -fsSL https://sexol123.github.io/qBoxflat/apt/qboxflat-archive-keyring.gpg | sudo tee /usr/share/keyrings/qboxflat-archive-keyring.gpg >/dev/null
echo "deb [signed-by=/usr/share/keyrings/qboxflat-archive-keyring.gpg] https://sexol123.github.io/qBoxflat/apt stable main" | sudo tee /etc/apt/sources.list.d/qboxflat.list >/dev/null
sudo apt update && sudo apt install qboxflat
```

Or download `qboxflat_*_all.deb` from [GitHub Releases](https://github.com/sexol123/qBoxflat/releases) and install it manually:

```bash
sudo apt install ./qboxflat_*_all.deb
```

APT installs the required Qt and Python packages and sets up the launcher, desktop entry, AppStream metadata, and udev rule. The package is smoke-tested in CI on Debian Sid, Ubuntu 26.04 LTS, and Ubuntu 26.10; PikaOS uses a Debian Sid base.

### Fedora and openSUSE RPM

Add the signed RPM repository for automatic updates via DNF, Zypper, and Discover:

```bash
# Fedora
sudo dnf config-manager addrepo --from-repofile=https://sexol123.github.io/qBoxflat/rpm/fedora/qboxflat.repo
sudo dnf install qboxflat

# openSUSE Tumbleweed
sudo zypper addrepo https://sexol123.github.io/qBoxflat/rpm/opensuse/qboxflat.repo
sudo zypper refresh && sudo zypper install qboxflat
```

Or download `.rpm` packages manually from [GitHub Releases](https://github.com/sexol123/qBoxflat/releases):

```bash
sudo dnf install ./qboxflat-*.rpm
# or on openSUSE
sudo zypper install ./qboxflat-*.rpm
```

The release RPMs are signed; import the attached `RPM-GPG-KEY-QBOXFLAT` key before installing (`sudo rpm --import RPM-GPG-KEY-QBOXFLAT`). Unsigned CI test RPMs can be installed with `--nogpgcheck` (`dnf`) or `--no-gpg-checks` (`zypper`).

### Arch Linux

Install from the self-hosted `pacman` repository (signed with the project GPG key):

```bash
curl -fsSL https://sexol123.github.io/qBoxflat/arch/x86_64/RPM-GPG-KEY-QBOXFLAT | sudo pacman-key --add -
sudo pacman-key --lsign-key 9FB5C0098171A6C5
printf '\n[qboxflat]\nSigLevel = Required DatabaseOptional\nServer = https://sexol123.github.io/qBoxflat/arch/$arch\n' | sudo tee -a /etc/pacman.conf >/dev/null
sudo pacman -Syu qboxflat
```

A `qboxflat-git` `PKGBUILD` is also included in this repository (and smoke-tested in an Arch Linux container in CI) for building directly with `makepkg -si`.

### Snap

[![qboxflat](https://snapcraft.io/qboxflat/badge.svg)](https://snapcraft.io/qboxflat)

GitHub Releases include a strict-confined Snap package. Install the downloaded asset and connect the required hardware interfaces:

```bash
sudo snap install --dangerous ./qboxflat-<version>.snap
sudo snap connect qboxflat:raw-usb && sudo snap connect qboxflat:hardware-observe && sudo snap connect qboxflat:joystick
```

Also install the [host udev rule](#flatpak-udev-rule) if it is not already present; on startup qBoxflat checks which interfaces or device nodes are missing and shows a copyable setup command.

### Native installation with `install.sh`

Download the source archive from GitHub Releases and extract it, or use a git checkout. From the extracted directory, run:

```bash
./install.sh
qboxflat
```

For native install and uninstall, the script requests `sudo` automatically. Staging with `add-prefix` does not request elevation.

`install.sh` installs qBoxflat only:

- `/usr/bin/qboxflat` — launcher
- `/usr/share/qboxflat/` — application backend, Qt UI, data, bundled presets, and icons
- `/usr/share/applications/io.github.sexol123.qBoxflat.desktop`
- `/usr/share/metainfo/io.github.sexol123.qBoxflat.metainfo.xml`
- `/usr/share/icons/hicolor/scalable/apps/io.github.sexol123.qBoxflat.svg`
- `/usr/lib/udev/rules.d/99-boxflat.rules`
- `/usr/share/doc/qboxflat/` — license and documentation

The installer never installs or removes upstream Boxflat. Old Boxflat-Qt fork paths (`/usr/share/boxflat-qt`, `/usr/bin/boxflat-qt`, old app-ID desktop/icon/metainfo files) are cleaned up during install/remove. If an older Qt-only preview layout is found under `/usr/share/boxflat` without an upstream `/usr/bin/boxflat` installation, it is migrated safely to `/usr/share/qboxflat`; upstream installations are left untouched.

To uninstall qBoxflat:

```bash
./install.sh remove
```

For packaging or staging into a temporary root without touching host udev:

```bash
./install.sh add-prefix /tmp/boxflat-stage no-udev
```

### Flatpak

Release assets include a prebuilt Flatpak bundle. For a one-command user installation of the latest release, copy and run:

```bash
python3 -c 'import json,urllib.request; r=json.load(urllib.request.urlopen("https://api.github.com/repos/sexol123/qBoxflat/releases/latest")); a=next(x for x in r["assets"] if x["name"].endswith(".flatpak")); urllib.request.urlretrieve(a["browser_download_url"],"/tmp/qboxflat-latest.flatpak")' && flatpak install --user -y /tmp/qboxflat-latest.flatpak && flatpak run io.github.sexol123.qBoxflat
```

This installs the app for the current user and does not require `sudo`. You can also download the `.flatpak` asset from GitHub Releases and open it in Discover.

The Flatpak uses the KDE runtime (`org.kde.Platform` / `org.kde.Sdk` 6.11) and `com.riverbankcomputing.PyQt.BaseApp` 6.11 so PyQt6 matches the KDE runtime and keeps KDE/Breeze theming.

To uninstall:

```bash
flatpak uninstall io.github.sexol123.qBoxflat
```

The Flatpak manifest is kept Flathub-ready in `flatpak/io.github.sexol123.qBoxflat.yml`, but the app is currently distributed through GitHub Releases only. Flatpak builds run in GitHub Actions (see [README-QT.md](./README-QT.md) for local build instructions).

In Flatpak, persistent configuration lives inside the sandbox at `~/.var/app/io.github.sexol123.qBoxflat/.config/boxflat` (mapped to `~/.config/boxflat` via `--persist=.config`). Use the Presets panel's **Import** action to bring in preset files from the host; file dialogs use the XDG desktop portal.

## Flatpak udev rule

Flatpak applications cannot install host udev rules themselves. On startup qBoxflat checks read/write access to `/dev/uinput` and every connected Moza `/dev/ttyACM*` device; if access is missing it shows the host command below with a **Copy** button (never `pkexec`). The rule covers both Moza serial devices and virtual `uinput` devices used by detection fixes:

```bash
sudo tee /etc/udev/rules.d/99-boxflat.rules >/dev/null <<'EOF'
SUBSYSTEM=="tty", KERNEL=="ttyACM*", ATTRS{idVendor}=="346e", ACTION=="add|change", MODE="0666", TAG+="uaccess"
SUBSYSTEM=="misc", KERNEL=="uinput", OPTIONS+="static_node=uinput", TAG+="uaccess"
EOF
sudo udevadm control --reload-rules
sudo udevadm trigger
```

Unplug and replug your Moza device, or reboot, after installing or updating the rule.

Inside Snap, qBoxflat similarly checks `raw-usb`, `hardware-observe`, and `joystick` interface connections via `snapctl` along with `/dev/ttyACM*` access, and shows only the missing setup commands with a **Copy** button.

## Running from source

```bash
# Run the Qt/KDE UI from the repository checkout
python3 entrypoint.py --local --ui qt

# Preview all panels without connected Moza hardware
python3 entrypoint.py --local --ui qt --dry-run --demo
```

The Qt/KDE frontend is the default and only installed UI; no additional UI runtime is required.

### Configuration and migration

- Native configuration directory: `~/.config/boxflat` (settings and `presets/`).
- The path is intentionally unchanged from classic Boxflat so existing presets and settings are preserved.
- Flatpak configuration is sandboxed under `~/.var/app/io.github.sexol123.qBoxflat/.config/boxflat`.
- Snap configuration is sandboxed under `~/snap/qboxflat/current/.config/boxflat`; autostart uses `snap userd --autostart` with `~/snap/qboxflat/current/.config/autostart/qboxflat.desktop`.
- Bundled presets are copied into the presets directory on first start without overwriting user files.

## Testing and verification

Before finishing a source change, report upstream policy and baseline status without fetching:

```bash
python3 tools/upstream_sync.py --no-fetch
```

Then run the mandatory project verification gate (static checks, metadata consistency, URL audit, and the full headless test suite):

```bash
python3 tools/check_project.py
```

Run AppStream metadata validation:

```bash
appstreamcli validate --no-net io.github.sexol123.qBoxflat.metainfo.xml
```

Tests use `QT_QPA_PLATFORM=offscreen` and require no Moza hardware or display server. See [README-QT.md](./README-QT.md) for development, packaging (Snap, DEB, RPM, AUR, Flatpak), release, and upstream-sync workflows.

## Troubleshooting

- **`Error getting authority` when installing udev rules (native):** make sure the D-Bus system service is running, or install `udev/99-boxflat.rules` manually as shown above.
- **Wheelbase not detected:** check `ls /dev/ttyACM*`; if nothing appears, verify the kernel's CDC ACM serial driver is available and that the udev rule is installed. If the wheelbase was already plugged in before installing the package or udev rule, unplug and replug it or run `sudo udevadm trigger --action=add`.
- **No force feedback:** if torque is set to 100%, try 95%, then power-cycle the wheelbase. On older kernels check the [universal-pidff](https://github.com/JacKeTUs/universal-pidff) driver; it is not needed on Linux 6.15+ or backports to 6.14.3 / 6.13.12 / 6.12.24.
- **Conflicting instance warning:** close upstream Boxflat (`boxflat`) or remove its `~/.config/autostart/*.desktop` entry. Native qBoxflat can clean this up from its conflict dialog; inside Flatpak/Snap qBoxflat only warns and does not touch host processes or autostart.
- **Flatpak cannot open a device or game process list:** confirm the host udev rule and permissions are installed, then restart the Flatpak app.
- **Snap cannot open a device or autostart on login:** connect the required Snap interfaces (`sudo snap connect qboxflat:raw-usb && sudo snap connect qboxflat:hardware-observe && sudo snap connect qboxflat:joystick`), install the [host udev rule](#flatpak-udev-rule), replug the device, and restart qBoxflat.
- **RPM `Signature verification failed [6-File is unsigned]`:** CI build artifacts are unsigned; install them with `sudo dnf install --nogpgcheck ./qboxflat-*.rpm` (Fedora) or `sudo zypper --no-gpg-checks install ./qboxflat-*.rpm` (openSUSE), or use signed GitHub Release RPMs with `RPM-GPG-KEY-QBOXFLAT`.

## Credits and license

qBoxflat is developed by Serhii Malieiev and is based on **Boxflat** by Tomasz Pakuła and contributors (upstream: [Lawstorant/boxflat](https://github.com/Lawstorant/boxflat)).

This project is licensed under the **GNU General Public License v3.0 only** (`GPL-3.0-only`). See [LICENSE](./LICENSE) for details. Original upstream copyright and license notices are preserved.
