"""Read-only hardware inventory for Linux Driver Bridge."""
from __future__ import annotations

import glob
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any


def _run(command: list[str]) -> str:
    try:
        result = subprocess.run(
            command, check=False, capture_output=True, text=True, timeout=15
        )
        return result.stdout if result.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def _pci_devices() -> list[dict[str, Any]]:
    output = _run(["lspci", "-Dnn"])
    devices: list[dict[str, Any]] = []
    if not output:
        return devices

    for line in output.splitlines():
        match = re.match(
            r"^(\S+)\s+(.+?)\s+\[([0-9a-fA-F]{4}):([0-9a-fA-F]{4})\](?:\s+\[([0-9a-fA-F]{4}):([0-9a-fA-F]{4})\])?",
            line,
        )
        if not match:
            continue
        address, description, vendor, product, subvendor, subproduct = match.groups()
        sys_device = Path("/sys/bus/pci/devices") / address
        driver_link = sys_device / "driver"
        try:
            driver = driver_link.resolve().name if driver_link.exists() else None
        except OSError:
            driver = None
        devices.append({
            "bus": "pci",
            "address": address,
            "description": description.strip(),
            "vendor_id": vendor.lower(),
            "product_id": product.lower(),
            "subsystem_vendor_id": (subvendor or "").lower() or None,
            "subsystem_product_id": (subproduct or "").lower() or None,
            "hardware_id": f"PCI\\VEN_{vendor.upper()}&DEV_{product.upper()}",
            "modalias": _read_text(sys_device / "modalias"),
            "kernel_driver": driver,
            "source": "lspci",
        })
    return devices


def _read_text(path: Path) -> str | None:
    try:
        return path.read_text(errors="replace").strip()
    except OSError:
        return None


def _usb_devices() -> list[dict[str, Any]]:
    devices: list[dict[str, Any]] = []
    for entry in glob.glob("/sys/bus/usb/devices/*"):
        path = Path(entry)
        vendor = _read_text(path / "idVendor")
        product = _read_text(path / "idProduct")
        # Root hubs and interface entries do not always expose both IDs.
        if not vendor or not product:
            continue
        # Most USB function drivers bind to interface entries (for example,
        # 1-2:1.0), not to the parent device entry (1-2).
        driver_link = path / "driver"
        try:
            device_driver = driver_link.resolve().name if driver_link.exists() else None
        except OSError:
            device_driver = None

        interfaces: list[dict[str, Any]] = []
        for interface_path in sorted(path.parent.glob(path.name + ":*")):
            if not (interface_path / "bInterfaceNumber").exists():
                continue
            interface_driver_link = interface_path / "driver"
            try:
                interface_driver = (
                    interface_driver_link.resolve().name
                    if interface_driver_link.exists() else None
                )
            except OSError:
                interface_driver = None
            interfaces.append({
                "address": interface_path.name,
                "number": _read_text(interface_path / "bInterfaceNumber"),
                "class": _read_text(interface_path / "bInterfaceClass"),
                "subclass": _read_text(interface_path / "bInterfaceSubClass"),
                "protocol": _read_text(interface_path / "bInterfaceProtocol"),
                "modalias": _read_text(interface_path / "modalias"),
                "kernel_driver": interface_driver,
            })

        bound_interface_drivers = sorted({
            item["kernel_driver"] for item in interfaces if item["kernel_driver"]
        })
        manufacturer = _read_text(path / "manufacturer")
        product_name = _read_text(path / "product")
        serial = _read_text(path / "serial")
        devices.append({
            "bus": "usb",
            "address": path.name,
            "description": " ".join(x for x in [manufacturer, product_name] if x) or "USB device",
            "vendor_id": vendor.lower(),
            "product_id": product.lower(),
            "hardware_id": f"USB\\VID_{vendor.upper()}&PID_{product.upper()}",
            "kernel_driver": device_driver or (
                bound_interface_drivers[0] if len(bound_interface_drivers) == 1 else None
            ),
            "interface_drivers": bound_interface_drivers,
            "interfaces": interfaces,
            "serial_present": bool(serial),
            "source": "sysfs",
        })
    return devices


def scan_hardware() -> dict[str, Any]:
    """Return device inventory and availability of optional system utilities."""
    devices = _pci_devices() + _usb_devices()
    return {
        "devices": devices,
        "device_count": len(devices),
        "tools": {
            "lspci": shutil.which("lspci") is not None,
            "lsusb": shutil.which("lsusb") is not None,
        },
        "platform": "linux",
    }
