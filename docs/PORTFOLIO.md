# Portfolio presentation guide

## Project summary

**Linux Driver Bridge (LDB)** is an experimental Python/Linux desktop and CLI toolkit for analysing Windows driver packages, relating INF hardware identifiers to Linux driver metadata, and generating conservative Linux kernel-module scaffolds for selected USB and PCI models.

The project demonstrates systems programming concepts across Python, Linux sysfs/procfs metadata, Windows INF parsing, kernel module structure, package inspection, GUI development, test automation and defensive build workflows.

## What is implemented

- Read-only PCI/USB hardware inventory.
- Linux kernel modalias and candidate-module analysis.
- Windows INF and package metadata inspection, including dependency references.
- Bounded archive extraction for supported EXE packages without launching installers.
- USB and PCI source scaffold generation from selected INF model sections.
- Preservation of PCI subsystem IDs using subsystem-specific Linux match entries.
- Offline synthetic ID matching against a generated project manifest.
- Guarded build-only validation with explicit prerequisites and no module loading or installation.
- PySide6 desktop interface and command-line interface.
- Automated tests and GitHub Actions CI for supported Python versions.

## Important technical boundary

LDB does **not** translate Windows `.sys` machine code into Linux code and does **not** currently implement device-specific USB transfers, PCI register operations, DMA, interrupts, firmware, networking, audio or graphics functionality. The generated kernel probes deliberately decline binding with `-ENODEV`. Synthetic tests validate identifier matching only. A successful module build proves compilation only.

This boundary is part of the engineering design: INF identifiers and package metadata are useful evidence, but they are not enough to infer a device's protocol or safely reconstruct a functional driver.

## Suggested portfolio entry

**Linux Driver Bridge — Windows Driver Package Analysis and Linux Driver Scaffold Generator**

Designed and implemented a Python-based Linux toolkit with CLI and PySide6 GUI for inspecting Windows driver packages, parsing INF hardware models and dependencies, comparing hardware identifiers with Linux kernel driver metadata, and generating conservative USB/PCI kernel-module scaffolds. Added offline synthetic-device matching, guarded build-only validation, automated tests and CI. Emphasised safe read-only inspection and explicit separation between metadata matches, generated source, compilation and real hardware support.

## Demo walkthrough

1. Install LDB using the README instructions.
2. Run `examples/run_demo.sh` to create USB and PCI scaffold projects from the included synthetic report.
3. Show the generated `.c`, `Makefile`, `README.md` and `ldb-manifest.json` files.
4. Run `ldb test-driver PROJECT --mode virtual` and explain that this is an offline ID comparison.
5. If matching kernel headers are installed, run `ldb test-driver PROJECT --mode build`; show either the successful compilation or the explicit missing-header diagnostic.
6. Launch `ldb-gui` and demonstrate package import, model selection, scaffold generation and validation.

## Evidence to attach to a portfolio

For the strongest presentation, capture these from a real Linux Mint installation:

- A screenshot of the GUI Hardware tab after a scan (hide any personal device identifiers if desired).
- A screenshot of the package/INF inspection tab.
- A screenshot of the generated USB and PCI source trees.
- A terminal capture showing `pytest -q` and the result of `examples/run_demo.sh`.
- A build result from a machine with matching kernel headers, if available.

Do not claim that the demo proves real hardware functionality. Label build results and synthetic tests accurately.
