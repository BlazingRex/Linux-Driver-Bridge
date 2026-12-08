from pathlib import Path

import pytest

from ldb.package_inspector import inspect_package


def test_package_inventory(tmp_path: Path):
    (tmp_path / "driver.inf").write_text("[Version]\n")
    (tmp_path / "driver.sys").write_bytes(b"test driver")
    (tmp_path / "support.dll").write_bytes(b"test library")
    (tmp_path / "firmware").mkdir()
    (tmp_path / "firmware" / "device.bin").write_bytes(b"firmware")

    result = inspect_package(tmp_path)

    assert result["file_count"] == 4
    assert result["inf_count"] == 1
    assert result["sys_count"] == 1
    assert result["dll_count"] == 1
    assert result["inspection_mode"] == "read-only"
    assert result["total_size_bytes"] > 0


def test_package_without_inf_generates_warning(tmp_path: Path):
    (tmp_path / "driver.sys").write_bytes(b"test")

    result = inspect_package(tmp_path)

    assert result["inf_count"] == 0
    assert any("No INF" in warning for warning in result["warnings"])


def test_missing_directory_is_rejected(tmp_path: Path):
    with pytest.raises(FileNotFoundError):
        inspect_package(tmp_path / "missing")


def test_file_instead_of_directory_is_rejected(tmp_path: Path):
    file_path = tmp_path / "driver.inf"
    file_path.write_text("[Version]\n")

    with pytest.raises(ValueError):
        inspect_package(file_path)


def test_dependency_resolver_finds_package_files(tmp_path: Path):
    from ldb.package_inspector import resolve_package_dependencies

    (tmp_path / "netvwifibus.inf").write_text("[Version]\n")
    (tmp_path / "netr28ux.sys").write_bytes(b"driver")

    inf_data = {
        "includes": [
            {
                "file": "NETVWIFIBUS.INF",
                "source_section": "Install.NT",
                "source_sections": ["Install.NT", "Install.NT.Services"],
            }
        ],
        "referenced_files": [r"%12%\netr28ux.sys"],
        "copy_files": [],
    }

    result = resolve_package_dependencies(tmp_path, inf_data)

    assert result["includes"][0]["status"] == "found_in_package"
    assert result["referenced_files"][0]["status"] == "found_in_package"
    assert result["summary"]["includes_found"] == 1
    assert result["summary"]["files_found"] == 1


def test_dependency_resolver_marks_external_or_unresolved_references(tmp_path: Path):
    from ldb.package_inspector import resolve_package_dependencies

    inf_data = {
        "includes": [{"file": "netvwifibus.inf"}],
        "referenced_files": [r"%12%\CTV1W.sys"],
        "copy_files": [],
    }

    result = resolve_package_dependencies(tmp_path, inf_data)

    assert result["includes"][0]["status"] == "not_found_in_package"
    assert result["referenced_files"][0]["status"] == "not_found_in_package"
    assert result["summary"]["includes_not_found"] == 1
    assert result["summary"]["files_not_found"] == 1
