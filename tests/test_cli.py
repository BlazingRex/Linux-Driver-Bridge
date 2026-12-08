import json

from ldb.cli import main


def _report():
    return {
        "inf_analysis": [{
            "file": "wifi.inf",
            "inf": {"models": [{
                "install_section": "Wifi.Install",
                "hardware_ids": [r"USB\VID_1234&PID_ABCD"],
            }]},
        }]
    }


def test_generate_driver_cli_lists_sections(tmp_path, monkeypatch, capsys):
    report_path = tmp_path / "report.json"
    report_path.write_text(json.dumps(_report()))
    monkeypatch.setattr("sys.argv", ["ldb", "generate-driver", str(report_path), "--list-sections"])
    assert main() == 0
    assert "Wifi.Install" in capsys.readouterr().out


def test_generate_driver_cli_creates_scaffold(tmp_path, monkeypatch, capsys):
    report_path = tmp_path / "report.json"
    report_path.write_text(json.dumps(_report()))
    output = tmp_path / "generated"
    monkeypatch.setattr("sys.argv", [
        "ldb", "generate-driver", str(report_path), "--output", str(output),
        "--install-section", "Wifi.Install",
    ])
    assert main() == 0
    assert (output / "wifi.c").is_file()
    assert "1 USB ID entries" in capsys.readouterr().out


def test_generate_driver_cli_requires_output_and_section(tmp_path, monkeypatch, capsys):
    report_path = tmp_path / "report.json"
    report_path.write_text(json.dumps(_report()))
    monkeypatch.setattr("sys.argv", ["ldb", "generate-driver", str(report_path)])
    assert main() == 2
    assert "requires --output and --install-section" in capsys.readouterr().err


def test_test_driver_cli_runs_offline_virtual_mode(tmp_path, monkeypatch, capsys):
    project = tmp_path / "project"
    project.mkdir()
    (project / "demo.c").write_text("/* source */")
    (project / "Makefile").write_text("obj-m += demo.o\n")
    (project / "ldb-manifest.json").write_text(json.dumps({
        "generator": "Linux Driver Bridge",
        "generation_type": "usb_kernel_module_scaffold",
        "module_name": "demo",
        "device_ids": [{"vendor_id": "1234", "product_id": "ABCD", "interface": None}],
        "build_only": True,
        "probe_claims_device": False,
    }))
    monkeypatch.setattr("sys.argv", ["ldb", "test-driver", str(project)])
    assert main() == 0
    output = json.loads(capsys.readouterr().out)
    assert output["simulated_only"] is True
    assert output["physical_devices_accessed"] is False


def test_generate_driver_cli_supports_pci_bus(tmp_path, monkeypatch, capsys):
    report = {
        "inf_analysis": [{"file": "chip.inf", "inf": {"models": [{
            "install_section": "Chip.Install",
            "hardware_ids": [r"PCI\VEN_8086&DEV_1234"],
        }]}}]
    }
    report_path = tmp_path / "pci-report.json"
    report_path.write_text(json.dumps(report))
    output = tmp_path / "pci-generated"
    monkeypatch.setattr("sys.argv", [
        "ldb", "generate-driver", str(report_path), "--bus", "pci",
        "--install-section", "Chip.Install", "--output", str(output),
    ])
    assert main() == 0
    assert "PCI_DEVICE(0x8086, 0x1234)" in (output / "chip.c").read_text()
    assert "1 PCI ID entries" in capsys.readouterr().out
