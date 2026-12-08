# Changelog

## 0.6.1

- Refreshed the desktop GUI with a compact Rufus-inspired light-grey palette and restrained blue accents.
- Simplified navigation and grouped the driver-package workflow into a clearer single tab.
- Improved table sizing, output readability and control spacing.
- Removed duplicate insertion of the tab widget in the main window layout.


## 0.6.0

- Improved PCI ID reconstruction by preserving Windows `SUBSYS` values and generating subsystem-specific `PCI_DEVICE_SUB` entries when present.
- Added stricter validation for generated project manifests and synthetic descriptors.
- Hardened build validation against symlinked manifest/source/build files and report missing kernel headers explicitly.
- Improved timeout output handling and CLI exit status for unavailable build prerequisites.
- Added pytest source-path configuration so tests run directly from a fresh checkout.
- Added reproducible sample reports, a guided demo, contribution/security guidance and portfolio presentation notes.
- Expanded CI to validate GUI construction in an offscreen environment and build a distributable wheel.


## 0.5.0

- Added non-binding PCI kernel-module scaffold generation from selected INF model sections.
- Added offline synthetic descriptor matching for generated USB and PCI projects.
- Added guarded build-only validation with manifest checks, Makefile verification, alternate makefile rejection and timeout handling.
- Added CLI `test-driver` command with `virtual` and `build` modes.
- Expanded the GUI with USB/PCI generation, offline synthetic testing and background build validation.
- Added synthetic USB descriptor example and expanded architecture, safety and usage documentation.
- Added automated tests for PCI generation, virtual matching, build safeguards and CLI validation.

## 0.4.0

- Added conservative Linux-native USB kernel-module scaffold generation from package inspection reports.
- Added model installation-section listing and selection to the CLI.
- Added GUI workflow for generating a scaffold from an imported driver package.
- Added generated C source, build Makefile, README and machine-readable manifest.
- Added a non-binding probe that deliberately returns `-ENODEV`; no module is installed or loaded.
- Added generator and CLI tests, architecture documentation, safety notes and CI workflow.

## 0.3.0

- Added read-only Linux driver candidate discovery using the running kernel's `modules.alias` database and sysfs modalias values.
- Added candidate module firmware metadata lookup through `modinfo` when available.
- Added conservative USB interface-class hints, including USB HID, audio, video, mass storage, UAS and Bluetooth.
- Added the `ldb drivers` command and JSON output support.
- Added tests for modalias matching and class-based fallback hints.

## 0.2.0

- Added USB interface-level driver detection and interface metadata.

## 0.1.0

- Added PCI/USB hardware inventory, Windows INF inspection, hardware ID matching and JSON reports.
