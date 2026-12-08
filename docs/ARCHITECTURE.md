# LDB architecture

## Design goals

LDB separates inspection of existing driver information from any attempt to control hardware. Windows package metadata is evidence about device identity and installation intent, not executable Linux driver code. Generated source is deliberately non-binding until real device support is implemented and reviewed.

## Main data flow

```mermaid
flowchart TD
    A[Linux hardware] --> B[Hardware inventory]
    B --> C[Kernel alias and module metadata]
    C --> D[Compatibility and candidate report]
    E[Windows driver package] --> F[Package inventory]
    F --> G[INF parser]
    G --> H[Model and dependency metadata]
    H --> I[Selected USB or PCI model]
    I --> J[Linux scaffold generator]
    J --> K[C source + Makefile + README + manifest]
    K --> L[Offline virtual-ID validation]
    K --> M[Build-only validation]
```

## Modules

- `hardware.py`: read-only PCI/USB inventory and sysfs metadata.
- `driver_database.py`: candidate module lookup from kernel aliases and module metadata.
- `inf_parser.py`: conservative parsing of INF sections, models, IDs and installation references.
- `package_inspector.py`: package file inventory and reference resolution.
- `exe_extractor.py`: bounded archive inspection/extraction through 7-Zip; installer executables are not launched.
- `compatibility.py`: conservative comparison of detected devices with imported INF IDs.
- `source_generator.py`: non-binding USB and PCI kernel-module scaffold generation.
- `virtual_testing.py`: offline matching against caller-supplied synthetic descriptors and guarded build-only validation.
- `cli.py`: command-line entry point.
- `gui.py`: optional PySide6 desktop interface.

## Report shape and model selection

`ldb inspect-package --json report.json` writes a package inventory and an `inf_analysis` list. Each successful INF entry contains the relative INF path, parsed metadata and package-local dependency results. When multiple INF files exist, the caller selects one. A specific model installation section is required so unrelated IDs from the same INF are not merged into one output project.

## Generated module behaviour

USB scaffolds use `USB_DEVICE` for whole-device IDs and `USB_DEVICE_INTERFACE_NUMBER` for IDs containing `MI_XX`. PCI scaffolds use `PCI_DEVICE` entries, or `PCI_DEVICE_SUB` when the INF includes a `SUBSYS_XXXXXXXX` identifier. Both register minimal Linux bus-driver structures, but their probe callback returns `-ENODEV` and declines to bind. Neither generator implements device communication, firmware, DMA, interrupts, endpoint/register handling or a Windows driver API translation.

## Validation layers

### Offline virtual descriptor test

`virtual_testing.py` compares the generated manifest's IDs against a JSON array explicitly supplied by the user. It does not enumerate host devices, create kernel virtual devices, attach a driver, or emulate a USB/PCI controller. A match means only that the IDs match the manifest. It is not a device-function test.

### Build-only validation

The build validator accepts only recognised LDB manifests with the non-binding/build-only safety flags, validated hexadecimal device IDs, a non-symlink generated C source and the standard generated Makefile. It refuses modified or additional make configuration files. It checks for `make` and a kernel build directory, then invokes `make` with a timeout against the selected kernel build tree. It never invokes installation, `insmod`, `modprobe`, DKMS or device binding operations. A successful build demonstrates compilation only.

## Future functional-driver work

A functional USB driver requires protocol research, endpoint discovery, USB transfer handling, firmware support where needed, concurrency/error handling, power management and lifecycle review. PCI drivers additionally require careful BAR/register, DMA, interrupt, reset and power-management work. These are hardware-specific engineering tasks and cannot be inferred from VID/PID metadata alone.
