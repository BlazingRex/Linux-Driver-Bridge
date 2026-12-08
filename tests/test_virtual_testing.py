import json

import pytest

from ldb.virtual_testing import build_test, load_project, virtual_test


def project(tmp_path, bus="usb"):
    root = tmp_path / "driver"
    root.mkdir()
    (root / "demo.c").write_text("/* source */")
    (root / "Makefile").write_text(
        "obj-m += demo.o\n\n"
        "KDIR ?= /lib/modules/$(shell uname -r)/build\n"
        "PWD := $(shell pwd)\n\n"
        ".PHONY: all clean\n"
        "all:\n\t$(MAKE) -C $(KDIR) M=$(PWD) modules\n\n"
        "clean:\n\t$(MAKE) -C $(KDIR) M=$(PWD) clean\n"
    )
    device_ids = (
        [
            {"vendor_id": "1234", "product_id": "ABCD", "interface": None},
            {"vendor_id": "0E8D", "product_id": "7650", "interface": "02"},
        ] if bus == "usb" else [
            {"vendor_id": "8086", "product_id": "1234",
             "subsystem_vendor_id": "5678", "subsystem_device_id": "1234"},
            {"vendor_id": "10EC", "product_id": "8168"},
        ]
    )
    (root / "ldb-manifest.json").write_text(json.dumps({
        "generator": "Linux Driver Bridge",
        "generation_type": f"{bus}_kernel_module_scaffold",
        "module_name": "demo",
        "device_ids": device_ids,
        "build_only": True,
        "probe_claims_device": False,
        "hardware_communication_implemented": False,
    }))
    return root


def test_virtual_test_matches_device_and_interface(tmp_path):
    root = project(tmp_path)
    result = virtual_test(root, [
        {"vendor_id": "1234", "product_id": "abcd"},
        {"vendor_id": "0e8d", "product_id": "7650", "interface": "02"},
        {"vendor_id": "0e8d", "product_id": "7650", "interface": "01"},
    ])
    assert result["match_count"] == 2
    assert result["results"][2]["status"] == "no_matching_device"
    assert result["physical_devices_accessed"] is False
    assert result["kernel_module_loaded"] is False


def test_virtual_test_empty_inventory_reports_no_match(tmp_path):
    result = virtual_test(project(tmp_path))
    assert result["simulated_device_count"] == 0
    assert result["match_count"] == 0
    assert result["simulated_only"] is True


def test_virtual_test_rejects_non_array(tmp_path):
    with pytest.raises(ValueError, match="JSON array"):
        virtual_test(project(tmp_path), {"vendor_id": "1234"})


def test_load_project_rejects_untrusted_manifest(tmp_path):
    root = project(tmp_path)
    (root / "ldb-manifest.json").write_text('{"generator":"other"}')
    with pytest.raises(ValueError, match="not created"):
        load_project(root)


def test_build_test_refuses_non_nonbinding_manifest(tmp_path):
    root = project(tmp_path)
    manifest = json.loads((root / "ldb-manifest.json").read_text())
    manifest["probe_claims_device"] = True
    (root / "ldb-manifest.json").write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="non-binding"):
        build_test(root)


def test_build_test_runs_make_only_and_never_loads_module(tmp_path, monkeypatch):
    from types import SimpleNamespace
    import ldb.virtual_testing as testing

    root = project(tmp_path)
    monkeypatch.setattr(testing.shutil, "which", lambda name: "/usr/bin/make")
    monkeypatch.setenv("KDIR", str(tmp_path))
    calls = []

    def fake_run(command, **kwargs):
        calls.append((command, kwargs))
        return SimpleNamespace(returncode=0, stdout="compile ok", stderr="")

    monkeypatch.setattr(testing.subprocess, "run", fake_run)
    result = build_test(root)
    assert result["status"] == "build_passed"
    assert result["module_installed"] is False
    assert result["kernel_module_loaded"] is False
    assert calls[0][0][:2] == ["make", "-C"]
    assert calls[0][1]["timeout"] == 120


def test_build_test_rejects_modified_makefile(tmp_path, monkeypatch):
    root = project(tmp_path)
    (root / "Makefile").write_text("all:\n\techo unsafe\n")
    with pytest.raises(ValueError, match="modified Makefile"):
        build_test(root)


def test_load_project_rejects_invalid_manifest_id(tmp_path):
    root = project(tmp_path)
    manifest = json.loads((root / "ldb-manifest.json").read_text())
    manifest["device_ids"][0]["vendor_id"] = "NOTHEX"
    (root / "ldb-manifest.json").write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="invalid vendor ID"):
        load_project(root)


def test_build_test_reports_missing_kernel_headers(tmp_path, monkeypatch):
    import ldb.virtual_testing as testing

    root = project(tmp_path)
    monkeypatch.setattr(testing.shutil, "which", lambda name: "/usr/bin/make")
    monkeypatch.setenv("KDIR", str(tmp_path / "missing-kernel-build"))
    result = build_test(root)
    assert result["status"] == "kernel_headers_missing"
    assert result["module_installed"] is False


def test_build_test_rejects_symlinked_source(tmp_path):
    root = project(tmp_path)
    source = root / "demo.c"
    source.unlink()
    outside = tmp_path / "outside.c"
    outside.write_text("/* outside */")
    source.symlink_to(outside)
    with pytest.raises(ValueError, match="symbolic link"):
        build_test(root)


def test_virtual_pci_matching_respects_subsystem_ids(tmp_path):
    root = project(tmp_path, bus="pci")
    manifest = json.loads((root / "ldb-manifest.json").read_text())
    manifest["device_ids"] = [{
        "vendor_id": "8086",
        "product_id": "1234",
        "subsystem_vendor_id": "5678",
        "subsystem_device_id": "1234",
    }]
    (root / "ldb-manifest.json").write_text(json.dumps(manifest))
    result = virtual_test(root, [
        {"bus": "pci", "vendor_id": "8086", "product_id": "1234",
         "subsystem_vendor_id": "5678", "subsystem_device_id": "1234"},
        {"bus": "pci", "vendor_id": "8086", "product_id": "1234",
         "subsystem_vendor_id": "1111", "subsystem_device_id": "2222"},
        {"bus": "pci", "vendor_id": "8086", "product_id": "1234"},
    ])
    assert result["match_count"] == 1
    assert result["results"][1]["status"] == "no_matching_device"
    assert result["results"][2]["status"] == "no_matching_device"
