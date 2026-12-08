"""Conservative Windows EXE archive detector and extractor."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path, PurePosixPath, PureWindowsPath


MAX_FILES = 2000
MAX_FILE_SIZE = 128 * 1024 * 1024
MAX_TOTAL_SIZE = 512 * 1024 * 1024
TIMEOUT_SECONDS = 60

SUPPORTED_FORMATS = {
    "7z", "zip", "cab", "rar", "gzip", "bzip2",
    "tar", "xz", "wim", "Inno", "Nsis",
    "InstallShield", "Compound",
}


def _run(command: list[str], timeout: int = TIMEOUT_SECONDS):
    return subprocess.run(
        command,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def _parse_listing(output: str):
    blocks = output.split("----------")
    metadata = {}
    entries = []

    for line in blocks[0].splitlines():
        if " = " in line:
            key, value = line.split(" = ", 1)
            metadata[key.strip()] = value.strip()

    for block in blocks[1:]:
        entry = {}
        for line in block.splitlines():
            if " = " in line:
                key, value = line.split(" = ", 1)
                entry[key.strip()] = value.strip()

        if "Path" in entry:
            entries.append(entry)

    return metadata, entries


def _validate_entries(entries):
    if not entries:
        raise ValueError("No extractable archive entries were found.")

    if len(entries) > MAX_FILES:
        raise ValueError(f"Archive exceeds the {MAX_FILES}-file limit.")

    total_size = 0

    for entry in entries:
        name = entry["Path"]
        posix = PurePosixPath(name.replace("\\", "/"))
        windows = PureWindowsPath(name)

        if (
            posix.is_absolute()
            or windows.is_absolute()
            or windows.drive
            or ".." in posix.parts
            or not posix.parts
        ):
            raise ValueError(f"Unsafe archive path rejected: {name}")

        if "Symbolic Link" in entry or "Hard Link" in entry:
            raise ValueError(f"Archive link rejected: {name}")

        size = int(entry.get("Size", "0"))

        if size < 0 or size > MAX_FILE_SIZE:
            raise ValueError(f"File exceeds the size limit: {name}")

        total_size += size

        if total_size > MAX_TOTAL_SIZE:
            raise ValueError("Archive exceeds the total extraction size limit.")

    return total_size


def extract_exe(
    exe_path: str | Path,
    destination: str | Path,
) -> dict:
    """Inspect and safely extract a supported EXE archive without executing it."""
    source = Path(exe_path).expanduser().resolve()
    output = Path(destination).expanduser().resolve()

    if not source.is_file():
        raise FileNotFoundError(f"EXE file not found: {source}")

    if source.suffix.lower() != ".exe":
        raise ValueError("The selected file must have an .exe extension.")

    seven_zip = shutil.which("7z")
    if not seven_zip:
        raise RuntimeError("7-Zip is required. Install it with: sudo apt install 7zip")

    try:
        listing = _run([seven_zip, "l", "-slt", str(source)])
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("EXE inspection timed out.") from exc

    if listing.returncode != 0:
        return {
            "status": "unsupported",
            "file": str(source),
            "reason": "7-Zip could not recognise this EXE as an archive.",
            "extracted": False,
        }

    metadata, entries = _parse_listing(listing.stdout)
    archive_type = metadata.get("Type", "Unknown")

    if archive_type == "PE":
        return {
            "status": "not_an_archive",
            "file": str(source),
            "format": archive_type,
            "reason": (
                "This is a normal Windows PE executable, not a recognised "
                "extractable installer archive."
            ),
            "extracted": False,
        }

    if archive_type not in SUPPORTED_FORMATS:
        return {
            "status": "unsupported",
            "file": str(source),
            "format": archive_type,
            "reason": f"Archive format '{archive_type}' is not supported yet.",
            "extracted": False,
        }

    total_size = _validate_entries(entries)

    if output.exists() and any(output.iterdir()):
        raise ValueError("Extraction destination must be empty.")

    output.mkdir(parents=True, exist_ok=True)

    try:
        extraction = _run([
            seven_zip,
            "x",
            "-y",
            f"-o{output}",
            str(source),
        ])

        if extraction.returncode != 0:
            raise RuntimeError(
                "7-Zip extraction failed: "
                + (extraction.stderr.strip() or extraction.stdout.strip())
            )

        extracted_files = []

        for path in output.rglob("*"):
            if path.is_symlink():
                raise RuntimeError("A symbolic link appeared during extraction.")

            if not path.is_file():
                continue

            resolved = path.resolve()

            if not resolved.is_relative_to(output):
                raise RuntimeError("An extracted file escaped the destination.")

            extracted_files.append(path)

        if len(extracted_files) > MAX_FILES:
            raise RuntimeError("Extracted file count exceeded the safety limit.")

        actual_size = sum(path.stat().st_size for path in extracted_files)

        if actual_size > MAX_TOTAL_SIZE:
            raise RuntimeError("Extracted size exceeded the safety limit.")

        return {
            "status": "success",
            "file": str(source),
            "format": archive_type,
            "output_directory": str(output),
            "file_count": len(extracted_files),
            "total_size_bytes": actual_size,
            "listed_size_bytes": total_size,
            "extracted": True,
            "execution_mode": "archive extraction only; EXE was not executed",
        }

    except Exception:
        for path in output.iterdir():
            if path.is_dir() and not path.is_symlink():
                shutil.rmtree(path)
            else:
                path.unlink(missing_ok=True)
        raise
