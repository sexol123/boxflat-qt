# Copyright (c) 2026, Serhii Malieiev (qBoxflat)
"""Flatpak device-access checks and host udev command helpers."""

from __future__ import annotations

import glob
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any, Callable, Iterable

MOZA_USB_VENDOR_ID = "346e"
UINPUT_PATH = "/dev/uinput"
TTY_DEVICE_GLOB = "/dev/ttyACM*"
SYSFS_TTY_ROOT = "/sys/class/tty"
HOST_UDEV_RULES_PATH = "/etc/udev/rules.d/99-boxflat.rules"
SNAP_DEFAULT_NAME = "qboxflat"
SNAP_REQUIRED_PLUGS = ("raw-usb", "hardware-observe", "joystick")

DEFAULT_UDEV_RULES_TEXT = (
    'SUBSYSTEM=="tty", KERNEL=="ttyACM*", ATTRS{idVendor}=="346e", ACTION=="add", '
    'MODE="0666", TAG+="uaccess"\n'
    'SUBSYSTEM=="misc", KERNEL=="uinput", OPTIONS+="static_node=uinput", TAG+="uaccess"'
)


def _read_tty_vendor_id(tty_name: str, sysfs_root: str | Path = SYSFS_TTY_ROOT) -> str:
    tty_dir = Path(sysfs_root) / tty_name
    for candidate in (
        tty_dir / "device" / ".." / "idVendor",
        tty_dir / "device" / "idVendor",
    ):
        try:
            return candidate.read_text(encoding="utf-8").strip().lower()
        except OSError:
            continue
    return ""


def connected_moza_tty_devices(
    dev_glob: str = TTY_DEVICE_GLOB,
    sysfs_root: str | Path = SYSFS_TTY_ROOT,
    vendor_id: str = MOZA_USB_VENDOR_ID,
) -> list[str]:
    """Return connected /dev/ttyACM* paths belonging to Moza devices.

    If sysfs vendor metadata is unavailable, the device is treated as a
    potential Moza device so missing permissions are still reported.
    """
    devices: list[str] = []
    for device in sorted(glob.glob(dev_glob)):
        vendor = _read_tty_vendor_id(os.path.basename(device), sysfs_root)
        if vendor and vendor != vendor_id.lower():
            continue
        devices.append(device)
    return devices


def _is_read_write_accessible(path: str) -> bool:
    return os.path.exists(path) and os.access(path, os.R_OK | os.W_OK)


def find_inaccessible_device_paths(
    *,
    uinput_path: str = UINPUT_PATH,
    include_uinput: bool = True,
    tty_devices: Iterable[str] | None = None,
    tty_glob: str = TTY_DEVICE_GLOB,
    sysfs_root: str | Path = SYSFS_TTY_ROOT,
    checker: Callable[[str], bool] | None = None,
) -> list[str]:
    """Return required device paths missing read/write access.

    Checks /dev/uinput (when *include_uinput* is True) and every connected
    Moza /dev/ttyACM* device. When no Moza serial device is connected and
    *include_uinput* is True, only /dev/uinput is checked.
    """
    if tty_devices is None:
        tty_devices = connected_moza_tty_devices(dev_glob=tty_glob, sysfs_root=sysfs_root)
    check = checker or _is_read_write_accessible
    required = [uinput_path, *tty_devices] if include_uinput else list(tty_devices)
    return [path for path in required if not check(path)]


def build_flatpak_udev_command(rules_text: str = DEFAULT_UDEV_RULES_TEXT) -> str:
    """Build the copyable host command that installs the udev rule."""
    rules = (rules_text or DEFAULT_UDEV_RULES_TEXT).strip()
    return (
        f"sudo tee {HOST_UDEV_RULES_PATH} >/dev/null <<'EOF'\n"
        f"{rules}\n"
        "EOF\n"
        "sudo udevadm control --reload-rules\n"
        "sudo udevadm trigger"
    )


def find_disconnected_snap_plugs(
    plugs: Iterable[str] = SNAP_REQUIRED_PLUGS,
    *,
    which: Callable[[str], str | None] | None = None,
    runner: Callable[..., Any] | None = None,
) -> list[str]:
    """Return required Snap plugs that are not currently connected."""
    which_fn = which or shutil.which
    if not which_fn("snapctl"):
        return []
    run_fn = runner or subprocess.run
    disconnected: list[str] = []
    for plug in plugs:
        try:
            proc = run_fn(
                ["snapctl", "is-connected", plug],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
            if proc.returncode != 0:
                disconnected.append(plug)
        except OSError:
            continue
    return disconnected


def _compact_udev_rules(rules_text: str) -> str:
    """Strip comments and blank lines from udev rules for compact copyable commands."""
    lines = [
        line.strip()
        for line in (rules_text or DEFAULT_UDEV_RULES_TEXT).splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    return "\n".join(lines) if lines else DEFAULT_UDEV_RULES_TEXT


def build_snap_udev_command(
    rules_text: str = DEFAULT_UDEV_RULES_TEXT,
    snap_name: str = SNAP_DEFAULT_NAME,
    *,
    plugs: Iterable[str] | None = None,
    include_udev: bool = True,
) -> str:
    """Build the minimal copyable host command for missing Snap plugs and/or udev rules."""
    name = (snap_name or SNAP_DEFAULT_NAME).strip() or SNAP_DEFAULT_NAME
    selected_plugs = list(SNAP_REQUIRED_PLUGS if plugs is None else plugs)
    sections: list[str] = []
    if selected_plugs:
        sections.append(
            " && ".join(f"sudo snap connect {name}:{plug}" for plug in selected_plugs)
        )
    if include_udev:
        compact_rules = _compact_udev_rules(rules_text)
        sections.append(
            f"sudo tee {HOST_UDEV_RULES_PATH} >/dev/null <<'EOF'\n"
            f"{compact_rules}\n"
            "EOF\n"
            "sudo udevadm control --reload-rules && sudo udevadm trigger"
        )
    return "\n".join(sections)


def load_bundled_udev_rules(data_path: str | os.PathLike[str]) -> str:
    """Read the bundled udev rule text next to an installed/custom data path."""
    candidates = [
        Path(data_path).resolve().parent / "udev" / "99-boxflat.rules",
        Path(__file__).resolve().parents[2] / "udev" / "99-boxflat.rules",
    ]
    for candidate in candidates:
        try:
            return candidate.read_text(encoding="utf-8")
        except OSError:
            continue
    return DEFAULT_UDEV_RULES_TEXT
