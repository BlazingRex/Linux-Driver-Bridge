# Generated example artifacts

These two folders are checked-in outputs from the synthetic sample report and the current LDB source generator. They show the files a user receives from `ldb generate-driver`.

- `usb-demo/`: USB ID table with a whole-device ID and a specific interface ID.
- `pci-demo/`: PCI ID table preserving a subsystem-specific match using `PCI_DEVICE_SUB`.

Both probes deliberately return `-ENODEV`. These examples are scaffolds, not functional drivers.
