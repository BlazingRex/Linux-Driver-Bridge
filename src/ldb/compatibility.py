"""Conservative compatibility assessment rules."""
from __future__ import annotations

from typing import Any


def _normalise(value: str) -> str:
    return value.replace("/", "\\").strip().upper()


def analyse(inventory: dict[str, Any], inf: dict[str, Any] | None = None) -> dict[str, Any]:
    devices = inventory.get("devices", [])
    inf_ids = {_normalise(x) for x in (inf or {}).get("hardware_ids", [])}
    results = []

    for device in devices:
        hid = _normalise(device.get("hardware_id", ""))
        matched = bool(hid and any(hid in candidate or candidate in hid for candidate in inf_ids))
        driver = device.get("kernel_driver")
        interface_drivers = device.get("interface_drivers", [])
        bound_drivers = sorted(set(([driver] if driver else []) + interface_drivers))
        if bound_drivers:
            status = "kernel_driver_bound"
            driver_summary = ", ".join(bound_drivers)
            explanation = f"Linux reports the device or one of its interfaces bound to '{driver_summary}'. This does not prove every device function works."
            next_step = "Test the device's actual functions and inspect system logs if anything is missing."
        elif matched:
            status = "windows_inf_id_match"
            explanation = "The imported INF contains a matching or related hardware ID. This is not evidence that its Windows kernel driver can run on Linux."
            next_step = "Identify the device protocol and search for a native Linux driver, firmware, or a documented userspace interface."
        else:
            status = "no_bound_driver_detected"
            explanation = "No bound driver was found by this inventory method, or the device is not covered by the available scanner."
            next_step = "Check kernel logs, device class, vendor documentation, and Linux driver support."
        results.append({
            "device": device,
            "inf_match": matched if inf else None,
            "status": status,
            "explanation": explanation,
            "next_step": next_step,
        })

    return {
        "engine": "conservative-rules-v1",
        "device_count": len(results),
        "inf_supplied": inf is not None,
        "results": results,
        "global_warning": (
            "Windows .sys drivers are not Linux kernel modules. LDB does not load, execute, "
            "convert, or install Windows drivers."
        ),
    }
