from pathlib import Path

from ldb.hardware import _usb_devices


def test_usb_scanner_reads_interface_driver(tmp_path, monkeypatch):
    root = tmp_path / "usb"
    device = root / "1-2"
    interface = root / "1-2:1.0"
    device.mkdir(parents=True)
    interface.mkdir()

    (device / "idVendor").write_text("0bda")
    (device / "idProduct").write_text("d723")
    (device / "manufacturer").write_text("Realtek")
    (device / "product").write_text("Wireless Adapter")
    (interface / "bInterfaceNumber").write_text("00")
    (interface / "bInterfaceClass").write_text("ff")
    (interface / "bInterfaceSubClass").write_text("ff")
    (interface / "bInterfaceProtocol").write_text("ff")

    driver = tmp_path / "drivers" / "rtl8xxxu"
    driver.mkdir(parents=True)
    (interface / "driver").symlink_to(driver, target_is_directory=True)

    monkeypatch.setattr("ldb.hardware.glob.glob", lambda pattern: [str(device)])
    result = _usb_devices()

    assert len(result) == 1
    assert result[0]["kernel_driver"] == "rtl8xxxu"
    assert result[0]["interface_drivers"] == ["rtl8xxxu"]
    assert result[0]["interfaces"][0]["number"] == "00"
