"""Read-only Windows INF metadata and installation-section parser."""
from __future__ import annotations

import csv
import re
from pathlib import Path
from typing import Any

KEYS = {
    "provider": re.compile(r'^\s*Provider\s*=\s*"?([^";]+)', re.I),
    "class": re.compile(r'^\s*Class\s*=\s*"?([^";]+)', re.I),
    "class_guid": re.compile(r'^\s*ClassGuid\s*=\s*"?([^";]+)', re.I),
    "driver_version": re.compile(r'^\s*DriverVer\s*=\s*([^;]+)', re.I),
    "catalog_file": re.compile(r'^\s*CatalogFile(?:\.NT\S*)?\s*=\s*"?([^";]+)', re.I),
}

ID_PATTERN = re.compile(
    r'(?i)\b(?:PCI|USB|HID|ACPI|ROOT|SWD)\\[A-Z0-9_&.+*?\\-]+'
)

def _decode_inf(path: Path) -> str:
    raw = path.read_bytes()

    # Respect explicit Unicode byte-order marks first.
    if raw.startswith(b"\\xff\\xfe"):
        return raw.decode("utf-16-le")
    if raw.startswith(b"\\xfe\\xff"):
        return raw.decode("utf-16-be")
    if raw.startswith(b"\\xef\\xbb\\xbf"):
        return raw.decode("utf-8-sig")

    # Most INF files without a BOM are UTF-8 or legacy ANSI.
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        pass

    # Detect common BOM-less UTF-16 files using null-byte placement.
    if len(raw) >= 4:
        even_nulls = raw[0::2].count(0)
        odd_nulls = raw[1::2].count(0)

        if odd_nulls > len(raw) // 8 and odd_nulls > even_nulls * 2:
            return raw.decode("utf-16-le")
        if even_nulls > len(raw) // 8 and even_nulls > odd_nulls * 2:
            return raw.decode("utf-16-be")

    try:
        return raw.decode("cp1252")
    except UnicodeDecodeError:
        return raw.decode("latin-1", errors="replace")

def _strip_comment(line: str) -> str:
    quoted = False
    for index, char in enumerate(line):
        if char == '"':
            quoted = not quoted
        elif char == ";" and not quoted:
            return line[:index]
    return line


def _parse_sections(text: str) -> dict[str, list[str]]:
    sections: dict[str, list[str]] = {}
    current = ""
    pending = ""

    for raw_line in text.splitlines():
        line = _strip_comment(raw_line).strip()
        if not line:
            continue

        if line.startswith("[") and line.endswith("]"):
            if pending and current:
                sections[current].append(pending)
            pending = ""
            current = line[1:-1].strip()
            sections.setdefault(current, [])
            continue

        if line.endswith("\\"):
            pending += line[:-1].strip() + " "
            continue

        line = pending + line
        pending = ""
        if current:
            sections[current].append(line.strip())

    if pending and current:
        sections[current].append(pending.strip())

    return sections


def _csv_fields(value: str) -> list[str]:
    try:
        return next(csv.reader([value], skipinitialspace=True))
    except (csv.Error, StopIteration):
        return [part.strip().strip('"') for part in value.split(",")]


def _key_values(lines: list[str]) -> dict[str, str]:
    result = {}
    for line in lines:
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        result[key.strip().casefold()] = value.strip().strip('"')
    return result


def _find_section(
    sections: dict[str, list[str]], requested: str
) -> list[tuple[str, list[str]]]:
    wanted = requested.casefold()
    return [
        (name, lines)
        for name, lines in sections.items()
        if name.casefold() == wanted
        or name.casefold().startswith(wanted + ".")
    ]


def parse_inf(path: str | Path) -> dict[str, Any]:
    inf_path = Path(path)
    text = _decode_inf(inf_path)
    sections = _parse_sections(text)

    metadata: dict[str, Any] = {
        "file": str(inf_path),
        "provider": None,
        "class": None,
        "class_guid": None,
        "driver_version": None,
        "catalog_file": None,
        "hardware_ids": [],
        "models": [],
        "install_sections": [],
        "includes": [],
        "needs": [],
        "services": [],
        "filters": [],
        "copy_files": [],
        "referenced_files": [],
        "warnings": [
            "INF parsing extracts text metadata only; it does not validate SYS binaries or Linux compatibility."
        ],
    }

    # Read standard metadata, preferring the Version section.
    version_sections = _find_section(sections, "Version")
    ordered_sections = version_sections + [
        (name, lines)
        for name, lines in sections.items()
        if name.casefold() != "version"
    ]

    for key, pattern in KEYS.items():
        for _, lines in ordered_sections:
            for line in lines:
                match = pattern.match(line)
                if match:
                    metadata[key] = match.group(1).strip().strip('"')
                    break
            if metadata[key] is not None:
                break

    # Resolve basic string tokens such as %Mfg% and %Modem1%.
    strings: dict[str, str] = {}
    for _, lines in _find_section(sections, "Strings"):
        for line in lines:
            if "=" in line:
                key, value = line.split("=", 1)
                strings[key.strip().casefold()] = value.strip().strip('"')

    def expand(value: str) -> str:
        return re.sub(
            r"%([^%]+)%",
            lambda match: strings.get(match.group(1).casefold(), match.group(0)),
            value,
        )

    # Resolve metadata values after loading the Strings section.
    for key in ("provider", "class", "class_guid", "driver_version", "catalog_file"):
        if metadata[key] is not None:
            metadata[key] = expand(metadata[key])

    # Hardware IDs and model-to-install-section relationships.
    all_ids = {match.group(0).upper() for match in ID_PATTERN.finditer(text)}
    models = []
    install_names: set[str] = set()

    # INF section names are case-insensitive.
    exact_sections = {
        name.casefold(): name
        for name in sections
    }

    model_section_names: list[str] = []

    # Modern INF files link model sections through [Manufacturer].
    for _, manufacturer_lines in _find_section(sections, "Manufacturer"):
        for line in manufacturer_lines:
            if "=" not in line:
                continue

            _, value = line.split("=", 1)
            fields = [field.strip().strip('"') for field in _csv_fields(value)]
            if not fields or not fields[0]:
                continue

            base_name = fields[0]
            candidates = []

            if len(fields) > 1:
                decoration = ".".join(
                    field.strip().lstrip(".")
                    for field in fields[1:]
                    if field.strip()
                )
                if decoration:
                    candidates.append(f"{base_name}.{decoration}")

            candidates.append(base_name)

            for candidate in candidates:
                actual_name = exact_sections.get(candidate.casefold())
                if actual_name:
                    if actual_name not in model_section_names:
                        model_section_names.append(actual_name)
                    break

    # Retain support for older INF files using [Models] sections.
    for model_name in sections:
        if model_name.casefold().startswith("models"):
            if model_name not in model_section_names:
                model_section_names.append(model_name)

    # Parse each referenced model section.
    for model_name in model_section_names:
        for line in sections[model_name]:
            if "=" not in line:
                continue

            _, value = line.split("=", 1)
            fields = [expand(field.strip()) for field in _csv_fields(value)]
            if not fields:
                continue

            install_name = fields[0].strip().strip('"')
            model_ids = sorted({
                match.group(0).upper()
                for field in fields[1:]
                for match in ID_PATTERN.finditer(field)
            })

            if install_name:
                install_names.add(install_name)

            all_ids.update(model_ids)
            models.append({
                "models_section": model_name,
                "install_section": install_name,
                "hardware_ids": model_ids,
            })

    metadata["hardware_ids"] = sorted(all_ids)
    metadata["models"] = models

    # Gather the installation sections and their decorated variants.
    install_lines: list[tuple[str, str]] = []
    for install_name in sorted(install_names):
        for actual_name, lines in _find_section(sections, install_name):
            metadata["install_sections"].append(actual_name)
            install_lines.extend((actual_name, line) for line in lines)

    metadata["install_sections"] = sorted(set(metadata["install_sections"]))

    # Extract and consolidate Include and Needs dependencies.
    # Preserve every source section while avoiding duplicate records.
    dependency_records = {
        "includes": {},
        "needs": {},
    }

    for source_section, line in install_lines:
        key, separator, value = line.partition("=")
        if not separator:
            continue

        directive = key.strip().casefold()
        if directive == "include":
            category = "includes"
            field = "file"
        elif directive == "needs":
            category = "needs"
            field = "section"
        else:
            continue

        for item in _csv_fields(value):
            item = expand(item.strip().strip('"'))
            if not item:
                continue

            identity = item.casefold()
            records = dependency_records[category]

            if identity not in records:
                records[identity] = {
                    field: item,
                    "source_section": source_section,
                    "source_sections": [],
                }

            source_sections = records[identity]["source_sections"]
            if source_section not in source_sections:
                source_sections.append(source_section)

    metadata["includes"] = list(dependency_records["includes"].values())
    metadata["needs"] = list(dependency_records["needs"].values())

    # Extract service definitions referenced by AddService.
    # Multiple model-specific sections can reference the same service.
    services_by_key = {}

    for source_section, line in install_lines:
        if not line.casefold().startswith("addservice"):
            continue
        if "=" not in line:
            continue

        _, value = line.split("=", 1)
        fields = _csv_fields(value)
        if not fields:
            continue

        service_name = fields[0].strip().strip('"')
        service_section = fields[2].strip().strip('"') if len(fields) > 2 else ""
        config = {}

        if service_section:
            matching = _find_section(sections, service_section)
            if matching:
                config = _key_values(matching[0][1])

        key = (
            service_name.casefold(),
            service_section.casefold(),
            tuple(sorted(config.items())),
        )

        if key not in services_by_key:
            services_by_key[key] = {
                "name": service_name,
                "source_section": source_section,
                "source_sections": [],
                "service_section": service_section,
                "configuration": config,
            }

        if source_section not in services_by_key[key]["source_sections"]:
            services_by_key[key]["source_sections"].append(source_section)

        binary = config.get("servicebinary")
        if binary:
            metadata["referenced_files"].append(binary)

    metadata["services"] = list(services_by_key.values())

    # Extract AddReg references and identify lower-filter registrations.
    addreg_names: set[str] = set()
    for _, line in install_lines:
        if line.casefold().startswith("addreg") and "=" in line:
            _, value = line.split("=", 1)
            addreg_names.update(
                field.strip().strip('"')
                for field in _csv_fields(value)
                if field.strip()
            )

    filters = []
    for addreg_name in sorted(addreg_names):
        for actual_name, lines in _find_section(sections, addreg_name):
            for line in lines:
                if "lowerfilters" in line.casefold():
                    filters.append({
                        "section": actual_name,
                        "registration": line,
                    })

    metadata["filters"] = filters

    # Extract CopyFiles directives and the files listed by their sections.
    copied_files: set[str] = set()
    for _, line in install_lines:
        if not line.casefold().startswith("copyfiles") or "=" not in line:
            continue

        _, value = line.split("=", 1)
        for item in _csv_fields(value):
            item = item.strip().strip('"')
            if not item:
                continue
            if item.startswith("@"):
                copied_files.add(item[1:])
                continue

            for _, copy_lines in _find_section(sections, item):
                for copy_line in copy_lines:
                    entry = copy_line.split(",", 1)[0].strip().strip('"')
                    if entry and not entry.startswith("%"):
                        copied_files.add(entry)

    metadata["copy_files"] = sorted(copied_files)
    metadata["referenced_files"] = sorted(
        set(metadata["referenced_files"]) | copied_files
    )

    return metadata
