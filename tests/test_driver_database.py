from pathlib import Path

from ldb.driver_database import analyse_driver_knowledge, load_module_aliases, resolve_modalias


def test_module_alias_matching_is_case_sensitive_and_unique(tmp_path: Path):
    aliases_file = tmp_path / "modules.alias"
    aliases_file.write_text(
        "alias pci:v00008086d00003185* i915\n"
        "alias pci:v00008086d00003185* i915\n"
        "alias pci:v00008086d0000FFFF* other_driver\n"
    )
    aliases = load_module_aliases(aliases_file)
    assert resolve_modalias("pci:v00008086d00003185sv00000000sd00000000bc03sc00i00", aliases) == ["i915"]
    assert resolve_modalias("pci:v00008086d0000abcd", aliases) == []


def test_driver_database_uses_usb_class_hint_when_no_alias(tmp_path: Path):
    aliases_file = tmp_path / "modules.alias"
    aliases_file.write_text("")
    inventory = {"devices": [{
        "bus": "usb", "description": "Test keyboard", "kernel_driver": None,
        "interfaces": [{"number": "00", "class": "03", "modalias": "usb:v0000p0000d0000dc00dsc00dp00ic03isc01ip01in00"}],
    }]}
    result = analyse_driver_knowledge(inventory, aliases_file)
    target = result["results"][0]["targets"][0]
    assert target["confidence"] == "class_hint_only"
    assert target["candidates"][0]["module"] == "usbhid"


def test_driver_database_does_not_invent_candidate_without_match(tmp_path: Path):
    aliases_file = tmp_path / "modules.alias"
    aliases_file.write_text("")
    inventory = {"devices": [{"bus": "pci", "description": "Unknown", "modalias": "", "kernel_driver": None}]}
    result = analyse_driver_knowledge(inventory, aliases_file)
    assert result["results"][0]["targets"][0]["candidates"] == []
    assert result["results"][0]["targets"][0]["confidence"] == "no_candidate_found"


def test_usb_uas_protocol_gets_uas_hint(tmp_path: Path):
    aliases_file = tmp_path / "modules.alias"
    aliases_file.write_text("")
    inventory = {"devices": [{
        "bus": "usb", "description": "USB storage", "kernel_driver": None,
        "interfaces": [{"number": "00", "class": "08", "subclass": "06", "protocol": "62", "modalias": ""}],
    }]}
    result = analyse_driver_knowledge(inventory, aliases_file)
    target = result["results"][0]["targets"][0]
    assert target["candidates"][0]["module"] == "uas"
