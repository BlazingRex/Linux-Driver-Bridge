import json

import pytest

from ldb.source_generator import generate_usb_driver, get_install_sections


def sample_report():
    return {"inf_analysis": [{"file": "sample.inf", "inf": {"models": [
        {"install_section": "Wireless.Install", "hardware_ids": [
            r"USB\VID_148F&PID_2870", r"USB\VID_0E8D&PID_7650&MI_02"]},
        {"install_section": "Other.Install", "hardware_ids": [r"USB\VID_167B&PID_4001"]},
    ]}}]}


def test_generates_usb_driver_scaffold(tmp_path):
    output = tmp_path / "generated"
    result = generate_usb_driver(sample_report(), output, install_section="Wireless.Install")
    assert result["device_id_count"] == 2
    assert result["status"] == "scaffold_generated"
    assert {"sample.c", "Makefile", "README.md", "ldb-manifest.json"} == set(result["files"])
    source = (output / "sample.c").read_text()
    assert "USB_DEVICE(0x148F, 0x2870)" in source
    assert "0x0E8D, 0x7650" in source
    assert "return -ENODEV;" in source


def test_only_selected_install_section_is_generated(tmp_path):
    generate_usb_driver(sample_report(), tmp_path / "generated", install_section="Wireless.Install")
    source = (tmp_path / "generated" / "sample.c").read_text()
    assert "0x167B" not in source
    assert "0x148F" in source


def test_unknown_install_section_is_rejected(tmp_path):
    with pytest.raises(ValueError, match="No USB hardware IDs"):
        generate_usb_driver(sample_report(), tmp_path / "generated", install_section="Does.Not.Exist")


def test_existing_output_directory_is_not_overwritten(tmp_path):
    output = tmp_path / "generated"
    output.mkdir()
    marker = output / "keep.txt"
    marker.write_text("keep")
    with pytest.raises(ValueError, match="already exists"):
        generate_usb_driver(sample_report(), output, install_section="Wireless.Install")
    assert marker.read_text() == "keep"


def test_manifest_marks_scaffold_as_non_binding(tmp_path):
    output = tmp_path / "generated"
    generate_usb_driver(sample_report(), output, install_section="Wireless.Install")
    manifest = json.loads((output / "ldb-manifest.json").read_text())
    assert manifest["hardware_communication_implemented"] is False
    assert manifest["probe_claims_device"] is False
    assert manifest["build_only"] is True


def test_get_install_sections_supports_gui_metadata_key():
    report = {"inf_analysis": [{"file": "x.inf", "metadata": {"models": [
        {"install_section": "B"}, {"install_section": "A"}, {"install_section": "A"}
    ]}}]}
    assert get_install_sections(report) == ["A", "B"]


def test_multiple_inf_files_require_selection():
    report = sample_report()
    report["inf_analysis"].append({"file": "other.inf", "inf": {"models": []}})
    with pytest.raises(ValueError, match="multiple INF"):
        get_install_sections(report)


def test_module_name_is_sanitized_and_limited(tmp_path):
    result = generate_usb_driver(
        sample_report(), tmp_path / "generated", install_section="Wireless.Install",
        module_name="123 strange name " + "x" * 100,
    )
    assert result["module_name"].startswith("ldb_123_strange_name")
    assert len(result["module_name"]) <= 48


def test_inf_selection_accepts_windows_separators(tmp_path):
    report = sample_report()
    report["inf_analysis"][0]["file"] = r"drivers\wifi\sample.inf"
    result = generate_usb_driver(
        report, tmp_path / "generated", inf_file="wifi/sample.inf",
        install_section="Wireless.Install",
    )
    assert result["status"] == "scaffold_generated"


def test_generates_nonbinding_pci_scaffold(tmp_path):
    from ldb.source_generator import generate_pci_driver

    report = {"inf_analysis": [{"file": "chip.inf", "inf": {"models": [
        {"install_section": "Chip.Install", "hardware_ids": [
            r"PCI\VEN_8086&DEV_1234&SUBSYS_00000001",
            r"PCI\VEN_10EC&DEV_8168",
        ]},
    ]}}]}
    output = tmp_path / "pci-driver"
    result = generate_pci_driver(report, output, install_section="Chip.Install")
    source = (output / "chip.c").read_text()
    manifest = json.loads((output / "ldb-manifest.json").read_text())
    assert result["bus"] == "pci"
    assert "PCI_DEVICE_SUB(0x8086, 0x1234, 0x0000, 0x0001)" in source
    assert "return -ENODEV;" in source
    assert manifest["generation_type"] == "pci_kernel_module_scaffold"
    assert manifest["probe_claims_device"] is False


def test_pci_subsystem_ids_are_preserved_and_specific(tmp_path):
    from ldb.source_generator import generate_pci_driver

    report = {"inf_analysis": [{"file": "chip.inf", "inf": {"models": [{
        "install_section": "Chip.Install",
        "hardware_ids": [r"PCI\VEN_8086&DEV_1234&SUBSYS_56781234"],
    }]}}]}
    output = tmp_path / "pci-specific"
    generate_pci_driver(report, output, install_section="Chip.Install")
    source = (output / "chip.c").read_text()
    manifest = json.loads((output / "ldb-manifest.json").read_text())
    assert "PCI_DEVICE_SUB(0x8086, 0x1234, 0x5678, 0x1234)" in source
    assert manifest["device_ids"][0]["subsystem_vendor_id"] == "5678"
    assert manifest["device_ids"][0]["subsystem_device_id"] == "1234"


def test_generator_rejects_non_object_report(tmp_path):
    with pytest.raises(ValueError, match="JSON object"):
        generate_usb_driver([], tmp_path / "generated", install_section="Wireless.Install")


def test_generator_rejects_malformed_model_list(tmp_path):
    report = {"inf_analysis": [{"file": "bad.inf", "inf": {"models": "not-a-list"}}]}
    with pytest.raises(ValueError, match="models list"):
        generate_usb_driver(report, tmp_path / "generated", install_section="Wireless.Install")
