"""Read-only Linux driver knowledge lookup using the running kernel's aliases."""
from __future__ import annotations

import fnmatch
import os
import re
import subprocess
from functools import lru_cache
from pathlib import Path
from typing import Any


def _modules_alias_path(kernel_release: str | None = None) -> Path:
    release = kernel_release or os.uname().release
    return Path("/lib/modules") / release / "modules.alias"


def load_module_aliases(path: Path) -> list[tuple[str, str]]:
    """Load (modalias pattern, module) entries from a modules.alias file."""
    entries: list[tuple[str, str]] = []
    try:
        lines = path.read_text(errors="replace").splitlines()
    except OSError:
        return entries
    for line in lines:
        parts = line.split()
        if len(parts) == 3 and parts[0] == "alias":
            entries.append((parts[1], parts[2]))
    return entries


@lru_cache(maxsize=4)
def _compile_aliases(
    aliases: tuple[tuple[str, str], ...]
) -> tuple[tuple[re.Pattern[str], str], ...]:
    """Compile kernel alias patterns once and reuse them."""
    return tuple(
        (re.compile(fnmatch.translate(pattern)), module)
        for pattern, module in aliases
    )


def resolve_modalias(modalias: str | None, aliases: list[tuple[str, str]]) -> list[str]:
    """Return unique modules whose kernel alias pattern matches a sysfs modalias."""
    if not modalias:
        return []

    compiled_aliases = _compile_aliases(tuple(aliases))
    matches = {
        module
        for pattern, module in compiled_aliases
        if pattern.match(modalias)
    }
    return sorted(matches)


@lru_cache(maxsize=256)
def _module_firmware(module: str) -> list[str]:
    try:
        result = subprocess.run(
            ["modinfo", "-F", "firmware", module],
            check=False, capture_output=True, text=True, timeout=5,
        )
    except (OSError, subprocess.TimeoutExpired):
        return []
    if result.returncode != 0:
        return []
    return sorted({line.strip() for line in result.stdout.splitlines() if line.strip()})


def _usb_class_hint(interface: dict[str, Any]) -> dict[str, str] | None:
    """Conservative class-level hints; these are not proof of device support."""
    cls = (interface.get("class") or "").lower().zfill(2)
    subclass = (interface.get("subclass") or "").lower().zfill(2)
    protocol = (interface.get("protocol") or "").lower().zfill(2)
    hints = {
        "01": ("snd-usb-audio", "USB Audio Class interface"),
        "03": ("usbhid", "USB Human Interface Device class"),
        "0e": ("uvcvideo", "USB Video Class interface"),
    }
    if cls == "08":
        if subclass == "06" and protocol == "62":
            return {"module": "uas", "explanation": "USB mass-storage interface using the UAS protocol"}
        return {"module": "usb-storage", "explanation": "USB mass-storage class; protocol-specific support may vary"}
    if cls == "e0" and subclass == "01" and protocol in {"01", "02"}:
        return {"module": "btusb", "explanation": "USB Bluetooth wireless-controller interface"}
    if cls not in hints:
        return None
    module, explanation = hints[cls]
    return {"module": module, "explanation": explanation}


def analyse_driver_knowledge(inventory: dict[str, Any], aliases_path: Path | None = None) -> dict[str, Any]:
    """Enrich inventory with modules.alias candidates without changing the system."""
    alias_file = aliases_path or _modules_alias_path()
    aliases = load_module_aliases(alias_file)
    results: list[dict[str, Any]] = []

    for device in inventory.get("devices", []):
        targets: list[dict[str, Any]] = []
        if device.get("bus") == "usb" and device.get("interfaces"):
            targets = [
                {"label": f"USB interface {item.get('number') or item.get('address')}",
                 "modalias": item.get("modalias"), "interface": item}
                for item in device["interfaces"]
            ]
        else:
            targets = [{"label": device.get("description", "Device"),
                        "modalias": device.get("modalias"), "interface": None}]

        target_results = []
        for target in targets:
            modules = resolve_modalias(target["modalias"], aliases)
            hint = _usb_class_hint(target["interface"]) if target["interface"] else None
            if modules:
                candidates = [{"module": module, "source": "running_kernel_modules.alias",
                               "firmware": _module_firmware(module)} for module in modules]
                confidence = "kernel_alias_match"
            elif hint:
                candidates = [{"module": hint["module"], "source": "generic_usb_class_hint",
                               "firmware": [], "note": hint["explanation"]}]
                confidence = "class_hint_only"
            else:
                candidates = []
                confidence = "no_candidate_found"
            target_results.append({
                "target": target["label"],
                "modalias": target["modalias"],
                "candidates": candidates,
                "confidence": confidence,
            })

        results.append({
            "device": device,
            "targets": target_results,
            "bound_driver": device.get("kernel_driver"),
        })

    return {
        "engine": "kernel-module-alias-lookup-v1",
        "kernel_release": os.uname().release,
        "alias_database": str(alias_file),
        "alias_database_available": alias_file.is_file(),
        "device_count": len(results),
        "results": results,
        "warning": (
            "A module alias match is only a candidate. It does not prove that the device works, "
            "that required firmware is installed, or that loading the module is safe or appropriate. "
            "LDB only reads metadata and never loads modules or changes driver bindings."
        ),
    }
