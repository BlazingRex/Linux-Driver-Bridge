from pathlib import Path
from ldb.inf_parser import parse_inf


def test_parse_inf_metadata_and_ids(tmp_path: Path):
    inf = tmp_path / "sample.inf"
    inf.write_text(
        '[Version]\nProvider="Example Corp"\nClass=Net\n'
        'DriverVer=01/02/2025,1.2.3.4\n'
        '[Devices]\n%Device%=Install, PCI\\VEN_1234&DEV_ABCD\n',
        encoding="utf-8",
    )
    result = parse_inf(inf)
    assert result["provider"] == "Example Corp"
    assert result["class"] == "Net"
    assert any("PCI\\VEN_1234&DEV_ABCD" in x for x in result["hardware_ids"])


def test_parse_manufacturer_decorated_model_sections(tmp_path: Path):
    inf = tmp_path / "manufacturer.inf"
    inf.write_text(
        """
[Version]
Provider=%Provider%
Class=Net

[Manufacturer]
%Ralink%=Ralink, NTAMD64.6.1

[Ralink.NTAMD64.6.1]
%DeviceDesc%=Install, USB\\VID_148F&PID_2870

[Install.NT.Services]
AddService=netr28ux, 2, Generic.Service

[Generic.Service]
ServiceType=1
StartType=3
ServiceBinary=%12%\\netr28ux.sys

[Strings]
Provider="Ralink"
Ralink="Ralink Technology"
DeviceDesc="Wireless Adapter"
""",
        encoding="utf-8",
    )

    result = parse_inf(inf)

    assert result["provider"] == "Ralink"
    assert any(
        model["models_section"] == "Ralink.NTAMD64.6.1"
        and model["install_section"] == "Install"
        for model in result["models"]
    )
    assert any(
        "USB\\VID_148F&PID_2870" in hardware_id
        for hardware_id in result["hardware_ids"]
    )
    assert any(
        service["name"] == "netr28ux"
        for service in result["services"]
    )


def test_parse_include_and_needs_dependencies(tmp_path: Path):
    inf = tmp_path / "dependencies.inf"
    inf.write_text(
        """
[Version]
Provider="Example"

[Manufacturer]
%Maker%=Models

[Models]
%Device%=Install, USB\\VID_1234&PID_5678

[Install.NT.Services]
Include=netvwifibus.inf
Needs=VWiFiBus.Services

[Install.NT.HW]
Include=netvwifibus.inf
Needs=VWiFiBus.PnPFilterRegistration

[Strings]
Maker="Example"
Device="USB Device"
""",
        encoding="utf-8",
    )

    result = parse_inf(inf)

    assert len(result["includes"]) == 1
    assert result["includes"][0]["file"] == "netvwifibus.inf"
    assert set(result["includes"][0]["source_sections"]) == {
        "Install.NT.Services",
        "Install.NT.HW",
    }

    needs = {
        item["section"]: item
        for item in result["needs"]
    }
    assert "VWiFiBus.Services" in needs
    assert "VWiFiBus.PnPFilterRegistration" in needs
    assert needs["VWiFiBus.Services"]["source_section"] == "Install.NT.Services"
