"""Read-only inspection of Windows driver package directories."""

from pathlib import Path
from collections import Counter


FILE_TYPES = {
    ".inf": "Installation metadata",
    ".sys": "Windows driver binary",
    ".dll": "Windows library",
    ".cat": "Security catalogue",
    ".exe": "Executable",
    ".bin": "Binary / firmware",
    ".dat": "Data file",
    ".fw": "Firmware",
    ".rom": "Firmware / ROM",
    ".cab": "Cabinet archive",
    ".zip": "ZIP archive",
    ".msi": "Installer package",
    ".xml": "XML metadata",
    ".json": "JSON metadata",
    ".txt": "Text documentation",
}


def inspect_package(directory: str | Path) -> dict:
    """Inventory a Windows driver package without executing its contents."""

    root = Path(directory).expanduser().resolve()

    if not root.exists():
        raise FileNotFoundError(f"Package directory does not exist: {root}")

    if not root.is_dir():
        raise ValueError(f"Expected a directory: {root}")

    files = []
    warnings = []
    counts = Counter()
    total_size = 0

    for path in sorted(root.rglob("*")):
        if path.is_symlink() or not path.is_file():
            continue

        try:
            size = path.stat().st_size
        except OSError as exc:
            warnings.append(f"Could not inspect {path.name}: {exc}")
            continue

        extension = path.suffix.lower()
        category = FILE_TYPES.get(extension, "Other file")

        files.append({
            "name": path.name,
            "relative_path": str(path.relative_to(root)),
            "extension": extension or "(no extension)",
            "category": category,
            "size_bytes": size,
        })

        counts[category] += 1
        total_size += size

    inf_files = [
        item for item in files if item["extension"] == ".inf"
    ]
    sys_files = [
        item for item in files if item["extension"] == ".sys"
    ]
    dll_files = [
        item for item in files if item["extension"] == ".dll"
    ]
    executable_files = [
        item for item in files if item["extension"] == ".exe"
    ]

    if not inf_files:
        warnings.append("No INF installation file was found.")

    if not sys_files:
        warnings.append("No SYS driver binary was found.")

    if executable_files:
        warnings.append(
            "Executable files were found. They will not be executed."
        )

    return {
        "package": root.name,
        "directory": str(root),
        "file_count": len(files),
        "total_size_bytes": total_size,
        "file_categories": dict(sorted(counts.items())),
        "inf_count": len(inf_files),
        "sys_count": len(sys_files),
        "dll_count": len(dll_files),
        "files": files,
        "warnings": warnings,
        "inspection_mode": "read-only",
    }


def resolve_package_dependencies(directory: str | Path, inf_data: dict) -> dict:
    """Resolve INF file references against files present in a package."""

    root = Path(directory).expanduser().resolve()

    if not root.is_dir():
        raise ValueError(f"Expected a package directory: {root}")

    # Index package files by case-insensitive basename.
    file_index = {}
    for path in root.rglob("*"):
        if path.is_symlink() or not path.is_file():
            continue
        file_index.setdefault(path.name.casefold(), []).append(
            str(path.relative_to(root))
        )

    def resolve_reference(name: str) -> dict:
        # INF paths use Windows separators, even when inspected on Linux.
        basename = name.strip().strip('"').replace("\\", "/").split("/")[-1]
        matches = file_index.get(basename.casefold(), [])

        return {
            "reference": name,
            "status": "found_in_package" if matches else "not_found_in_package",
            "matches": sorted(matches),
        }

    includes = [
        {
            **resolve_reference(item["file"]),
            "source_section": item.get("source_section"),
            "source_sections": item.get("source_sections", []),
        }
        for item in inf_data.get("includes", [])
        if item.get("file")
    ]

    referenced_names = sorted({
        str(name)
        for name in (
            inf_data.get("referenced_files", [])
            + inf_data.get("copy_files", [])
        )
        if name
    }, key=str.casefold)

    referenced_files = [
        resolve_reference(name) for name in referenced_names
    ]

    return {
        "package_directory": str(root),
        "includes": includes,
        "referenced_files": referenced_files,
        "summary": {
            "includes_found": sum(
                item["status"] == "found_in_package" for item in includes
            ),
            "includes_not_found": sum(
                item["status"] == "not_found_in_package" for item in includes
            ),
            "files_found": sum(
                item["status"] == "found_in_package"
                for item in referenced_files
            ),
            "files_not_found": sum(
                item["status"] == "not_found_in_package"
                for item in referenced_files
            ),
        },
    }
