"""Offline, manifest-driven validation for generated LDB driver projects.

Virtual tests operate only on supplied JSON descriptors. They never enumerate,
open, claim, bind, unbind, or otherwise interact with physical hardware.
"""
from __future__ import annotations

import json
import os
import platform
import re
import string
import shutil
import subprocess
from pathlib import Path
from typing import Any


def load_project(project_dir: str | Path) -> tuple[Path, dict[str, Any]]:
    root = Path(project_dir).expanduser().resolve()
    if not root.is_dir():
        raise ValueError(f"Driver project directory does not exist: {root}")
    manifest_path = root / "ldb-manifest.json"
    if not manifest_path.is_file():
        raise ValueError("Missing ldb-manifest.json; this is not a recognised LDB project.")
    if manifest_path.is_symlink():
        raise ValueError("Project manifest must not be a symbolic link.")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Cannot read project manifest: {exc}") from exc
    if not isinstance(manifest, dict):
        raise ValueError("Project manifest must contain a JSON object.")
    if manifest.get("generator") != "Linux Driver Bridge":
        raise ValueError("Project manifest was not created by Linux Driver Bridge.")
    if manifest.get("generation_type") not in {
        "usb_kernel_module_scaffold", "pci_kernel_module_scaffold"
    }:
        raise ValueError("Unsupported generated project type.")
    device_ids = manifest.get("device_ids")
    if not isinstance(device_ids, list) or any(
        not isinstance(item, dict)
        or not isinstance(item.get("vendor_id"), str)
        or not isinstance(item.get("product_id"), str)
        for item in device_ids
    ):
        raise ValueError("Project manifest has no valid device ID list.")
    module_name = manifest.get("module_name")
    if not isinstance(module_name, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,47}", module_name):
        raise ValueError("Project manifest has no valid module name.")
    for item in device_ids:
        if not re.fullmatch(r"[0-9A-Fa-f]{4}", item["vendor_id"]):
            raise ValueError("Project manifest contains an invalid vendor ID.")
        if not re.fullmatch(r"[0-9A-Fa-f]{4}", item["product_id"]):
            raise ValueError("Project manifest contains an invalid product ID.")
        interface = item.get("interface")
        if interface is not None and (
            manifest["generation_type"] != "usb_kernel_module_scaffold"
            or not re.fullmatch(r"[0-9A-Fa-f]{2}", str(interface))
        ):
            raise ValueError("Project manifest contains an invalid interface number.")
        subsystem_vendor = item.get("subsystem_vendor_id")
        subsystem_device = item.get("subsystem_device_id")
        if (subsystem_vendor is None) != (subsystem_device is None):
            raise ValueError("Project manifest contains an incomplete PCI subsystem ID.")
        if subsystem_vendor is not None and (
            manifest["generation_type"] != "pci_kernel_module_scaffold"
            or not re.fullmatch(r"[0-9A-Fa-f]{4}", str(subsystem_vendor))
            or not re.fullmatch(r"[0-9A-Fa-f]{4}", str(subsystem_device))
        ):
            raise ValueError("Project manifest contains an invalid PCI subsystem ID.")
    return root, manifest


def _normalise_descriptor(
    bus: str, item: dict[str, Any]
) -> tuple[str, str, str | None, str | None, str | None] | None:
    try:
        vendor = str(item["vendor_id"]).upper().removeprefix("0X").zfill(4)
        product = str(item["product_id"]).upper().removeprefix("0X").zfill(4)
    except (KeyError, TypeError):
        return None
    if (len(vendor) != 4 or len(product) != 4
            or any(char not in string.hexdigits for char in vendor + product)):
        return None
    interface = item.get("interface")
    if interface is not None:
        if bus != "usb":
            return None
        interface = str(interface).strip().upper().removeprefix("0X").zfill(2)
        if len(interface) != 2 or any(char not in string.hexdigits for char in interface):
            return None
    subsystem_vendor = item.get("subsystem_vendor_id")
    subsystem_device = item.get("subsystem_device_id")
    if (subsystem_vendor is None) != (subsystem_device is None):
        return None
    if subsystem_vendor is not None:
        if bus != "pci":
            return None
        subsystem_vendor = str(subsystem_vendor).strip().upper().removeprefix("0X").zfill(4)
        subsystem_device = str(subsystem_device).strip().upper().removeprefix("0X").zfill(4)
        if any(
            len(value) != 4 or any(char not in string.hexdigits for char in value)
            for value in (subsystem_vendor, subsystem_device)
        ):
            return None
    return vendor, product, interface, subsystem_vendor, subsystem_device


def virtual_test(project_dir: str | Path, devices: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Compare supplied synthetic descriptors with the generated manifest."""
    _, manifest = load_project(project_dir)
    bus = "usb" if manifest["generation_type"].startswith("usb_") else "pci"
    supplied = [] if devices is None else devices
    if not isinstance(supplied, list) or any(not isinstance(x, dict) for x in supplied):
        raise ValueError("Synthetic devices must be a JSON array of objects.")

    expected_items = [
        _normalise_descriptor(bus, item)
        for item in manifest["device_ids"]
    ]
    if any(item is None for item in expected_items):
        raise ValueError("Project manifest contains a malformed device descriptor.")
    expected = set(expected_items)
    results = []
    for index, device in enumerate(supplied):
        if str(device.get("bus", bus)).casefold() != bus:
            results.append({"index": index, "status": "wrong_bus", "matched": False})
            continue
        descriptor = _normalise_descriptor(bus, device)
        if descriptor is None:
            results.append({"index": index, "status": "invalid_descriptor", "matched": False})
            continue
        vendor, product, interface, subsystem_vendor, subsystem_device = descriptor
        matched = descriptor in expected
        # A generic bus ID applies to its interfaces/subsystems; a more-specific
        # interface or PCI subsystem ID requires those fields to match exactly.
        matched = matched or (vendor, product, None, None, None) in expected
        results.append({
            "index": index,
            "status": "simulated_match" if matched else "no_matching_device",
            "matched": matched,
            "vendor_id": vendor,
            "product_id": product,
            "interface": interface,
            "subsystem_vendor_id": subsystem_vendor,
            "subsystem_device_id": subsystem_device,
        })

    return {
        "project": manifest.get("module_name"),
        "test_type": "offline_virtual_descriptor_match",
        "bus": bus,
        "simulated_device_count": len(supplied),
        "match_count": sum(bool(x.get("matched")) for x in results),
        "results": results,
        "simulated_only": True,
        "physical_devices_accessed": False,
        "kernel_module_loaded": False,
        "hardware_communication_tested": False,
        "note": "This validates ID matching only; it does not emulate a kernel, USB/PCI controller, firmware, or device protocol.",
    }


def build_test(project_dir: str | Path, *, timeout: int = 120) -> dict[str, Any]:
    """Build a recognised generated project; never install or load its module."""
    root, manifest = load_project(project_dir)
    if (
        not manifest.get("build_only", False)
        or manifest.get("probe_claims_device") is not False
        or manifest.get("hardware_communication_implemented") is not False
    ):
        raise ValueError("Refusing build: manifest does not declare a non-binding, build-only scaffold.")
    makefile = root / "Makefile"
    source = root / f"{manifest.get('module_name')}.c"
    if makefile.is_symlink() or source.is_symlink():
        raise ValueError("Refusing build because the Makefile or C source is a symbolic link.")
    if not makefile.is_file() or not source.is_file():
        raise ValueError("Generated project is missing its Makefile or C source file.")
    module_name = str(manifest.get("module_name", ""))
    if not module_name or not module_name.replace("_", "").isalnum():
        raise ValueError("Project manifest contains an invalid module name.")
    expected_makefile = (
        f"obj-m += {module_name}.o\n\n"
        "KDIR ?= /lib/modules/$(shell uname -r)/build\n"
        "PWD := $(shell pwd)\n\n"
        ".PHONY: all clean\n"
        "all:\n\t$(MAKE) -C $(KDIR) M=$(PWD) modules\n\n"
        "clean:\n\t$(MAKE) -C $(KDIR) M=$(PWD) clean\n"
    )
    if makefile.read_text(encoding="utf-8") != expected_makefile:
        raise ValueError("Refusing to run a modified Makefile; expected the standard LDB-generated build file.")
    if any((root / name).exists() for name in ("GNUmakefile", "makefile", "Kbuild")):
        raise ValueError("Refusing build because the project contains an additional make configuration file.")
    if not shutil.which("make"):
        return {"status": "tool_missing", "tool": "make", "build_only": True, "kernel_module_loaded": False, "module_installed": False}
    kernel_build = Path(os.environ.get("KDIR", f"/lib/modules/{platform.release()}/build")).expanduser()
    if not kernel_build.exists():
        return {
            "status": "kernel_headers_missing",
            "kernel_build_directory": str(kernel_build),
            "build_only": True,
            "kernel_module_loaded": False,
            "module_installed": False,
            "hint": "Install headers matching the target kernel or set KDIR to a valid kernel build directory.",
        }
    try:
        result = subprocess.run(
            ["make", "-C", str(root)], capture_output=True, text=True,
            timeout=max(1, min(int(timeout), 600)), check=False,
        )
    except subprocess.TimeoutExpired as exc:
        def _text(value):
            if isinstance(value, bytes):
                return value.decode("utf-8", errors="replace")
            return value or ""
        return {
            "status": "timeout", "build_only": True,
            "stdout": _text(exc.stdout)[-12000:],
            "stderr": _text(exc.stderr)[-12000:],
            "kernel_module_loaded": False,
            "module_installed": False,
        }
    except OSError as exc:
        return {"status": "build_error", "error": str(exc), "build_only": True}
    return {
        "status": "build_passed" if result.returncode == 0 else "build_failed",
        "returncode": result.returncode,
        "stdout": result.stdout[-20000:],
        "stderr": result.stderr[-20000:],
        "build_only": True,
        "kernel_module_loaded": False,
        "module_installed": False,
        "hardware_communication_tested": False,
        "kernel_release": platform.release(),
        "kernel_build_directory": str(kernel_build),
    }
