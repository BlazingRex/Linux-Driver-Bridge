from pathlib import Path

import pytest

from ldb.exe_extractor import _validate_entries


def test_valid_archive_entries():
    entries = [
        {"Path": "driver.inf", "Size": "100"},
        {"Path": "drivers/driver.sys", "Size": "200"},
    ]

    assert _validate_entries(entries) == 300


def test_rejects_path_traversal():
    entries = [{"Path": "../outside.txt", "Size": "10"}]

    with pytest.raises(ValueError, match="Unsafe archive path"):
        _validate_entries(entries)


def test_rejects_absolute_paths():
    entries = [{"Path": "/etc/passwd", "Size": "10"}]

    with pytest.raises(ValueError, match="Unsafe archive path"):
        _validate_entries(entries)


def test_rejects_windows_drive_paths():
    entries = [{"Path": "C:\\Windows\\system.ini", "Size": "10"}]

    with pytest.raises(ValueError, match="Unsafe archive path"):
        _validate_entries(entries)


def test_rejects_symbolic_links():
    entries = [{
        "Path": "driver.sys",
        "Size": "10",
        "Symbolic Link": "../outside",
    }]

    with pytest.raises(ValueError, match="link rejected"):
        _validate_entries(entries)


def test_rejects_oversized_files():
    entries = [{"Path": "large.bin", "Size": str(200 * 1024 * 1024)}]

    with pytest.raises(ValueError, match="size limit"):
        _validate_entries(entries)


def test_rejects_too_many_files():
    entries = [
        {"Path": f"file_{i}.bin", "Size": "1"}
        for i in range(2001)
    ]

    with pytest.raises(ValueError, match="file limit"):
        _validate_entries(entries)


def test_rejects_empty_archive():
    with pytest.raises(ValueError, match="No extractable"):
        _validate_entries([])
