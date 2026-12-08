from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .compatibility import analyse
from .driver_database import analyse_driver_knowledge
from .hardware import scan_hardware
from .inf_parser import parse_inf
from .reporting import write_json
from .package_inspector import inspect_package, resolve_package_dependencies
from .source_generator import (
    generate_usb_driver, generate_pci_driver, get_install_sections,
)
from .virtual_testing import virtual_test, build_test


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="ldb",
        description="Linux Driver Bridge — hardware compatibility assistant",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    scan = sub.add_parser("scan", help="Inventory PCI and USB hardware")
    scan.add_argument("--json", metavar="FILE", help="Write inventory JSON to FILE")

    inspect = sub.add_parser("inspect-inf", help="Inspect a Windows INF text file")
    inspect.add_argument("inf")
    package = sub.add_parser(
        "inspect-package",
        help="Inspect a Windows driver package directory and resolve dependencies",
    )
    package.add_argument("directory", help="Windows driver package directory")
    package.add_argument("--json", metavar="FILE", help="Write report JSON to FILE")

    analysis = sub.add_parser("analyse", help="Compare an INF package with detected hardware")
    analysis.add_argument("inf", nargs="?", help="Optional Windows INF file")
    analysis.add_argument("--json", metavar="FILE", help="Write analysis JSON to FILE")

    generate = sub.add_parser(
        "generate-driver",
        help="Generate a conservative Linux USB/PCI driver scaffold from a package report",
    )
    generate.add_argument("report", help="JSON report created by inspect-package")
    generate.add_argument("--output", help="New output directory for the generated project")
    generate.add_argument("--inf", help="INF file path/name if the report contains multiple INF files")
    generate.add_argument("--install-section", help="INF model installation section to target")
    generate.add_argument("--name", help="Optional Linux module name")
    generate.add_argument("--bus", choices=("usb", "pci"), default="usb", help="Hardware bus scaffold to generate (default: usb)")
    generate.add_argument(
        "--list-sections", action="store_true",
        help="List available model installation sections instead of generating source",
    )

    test_driver = sub.add_parser(
        "test-driver",
        help="Run offline virtual-ID tests or compile a generated module (never load it)",
    )
    test_driver.add_argument("project", help="Generated LDB driver project directory")
    test_driver.add_argument("--mode", choices=("virtual", "build"), default="virtual")
    test_driver.add_argument("--devices", help="JSON file containing synthetic device descriptors")
    test_driver.add_argument("--timeout", type=int, default=120, help="Build timeout in seconds")

    drivers = sub.add_parser("drivers", help="Find candidate Linux drivers from kernel metadata")
    drivers.add_argument("--json", metavar="FILE", help="Write driver knowledge JSON to FILE")

    args = parser.parse_args()

    try:
        if args.command == "scan":
            data = scan_hardware()
            rendered = write_json(data, args.json)
            if not args.json:
                print(rendered)
            else:
                print(f"Inventory written to {args.json} ({data['device_count']} devices).")
            return 0

        if args.command == "inspect-inf":
            print(write_json(parse_inf(args.inf)))
            return 0

        if args.command == "analyse":
            inventory = scan_hardware()
            inf = parse_inf(args.inf) if args.inf else None
            data = analyse(inventory, inf)
            rendered = write_json(data, args.json)
            if not args.json:
                print(rendered)
            else:
                print(f"Analysis written to {args.json} ({data['device_count']} devices).")
            return 0

        if args.command == "inspect-package":
            package_data = inspect_package(args.directory)
            inf_results = []

            for item in package_data["files"]:
                if item["extension"] != ".inf":
                    continue

                inf_path = Path(package_data["directory"]) / item["relative_path"]
                inf_data = parse_inf(str(inf_path))
                dependencies = resolve_package_dependencies(
                    args.directory,
                    inf_data,
                )

                inf_results.append({
                    "file": item["relative_path"],
                    "inf": inf_data,
                    "dependencies": dependencies,
                })

            data = {
                "package": package_data,
                "inf_analysis": inf_results,
                "summary": {
                    "inf_files_analysed": len(inf_results),
                    "total_files": package_data["file_count"],
                },
            }

            rendered = write_json(data, args.json)

            if not args.json:
                print(rendered)
            else:
                print(
                    f"Package report written to {args.json} "
                    f"({len(inf_results)} INF files analysed)."
                )

            return 0

        if args.command == "generate-driver":
            report_path = Path(args.report).expanduser()
            with report_path.open("r", encoding="utf-8") as handle:
                report = json.load(handle)

            if args.list_sections:
                sections = get_install_sections(report, args.inf)
                print(json.dumps({"install_sections": sections}, indent=2))
                return 0

            if not args.output or not args.install_section:
                raise ValueError(
                    "generate-driver requires --output and --install-section "
                    "unless --list-sections is used"
                )

            generator = generate_usb_driver if args.bus == "usb" else generate_pci_driver
            result = generator(
                report,
                args.output,
                inf_file=args.inf,
                install_section=args.install_section,
                module_name=args.name,
            )
            print(
                f"Generated {result['module_name']} scaffold in "
                f"{result['output_directory']} "
                f"({result['device_id_count']} {args.bus.upper()} ID entries)."
            )
            print("The generated probe declines device binding; no driver was installed or loaded.")
            return 0

        if args.command == "test-driver":
            if args.mode == "virtual":
                devices = []
                if args.devices:
                    with Path(args.devices).expanduser().open("r", encoding="utf-8") as handle:
                        devices = json.load(handle)
                result = virtual_test(args.project, devices)
            else:
                result = build_test(args.project, timeout=args.timeout)
            print(json.dumps(result, indent=2))
            return 0 if result.get("status") not in {"build_failed", "build_error", "timeout", "tool_missing", "kernel_headers_missing"} else 1

        if args.command == "drivers":
            data = analyse_driver_knowledge(scan_hardware())
            rendered = write_json(data, args.json)
            if not args.json:
                print(rendered)
            else:
                print(f"Driver knowledge written to {args.json} ({data['device_count']} devices).")
            return 0
    except (OSError, ValueError) as exc:
        print(f"ldb: error: {exc}", file=sys.stderr)
        return 2
    return 1
