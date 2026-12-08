# Linux Driver Bridge (LDB)

**Current version:** 0.6.1  
**Project type:** Experimental Linux hardware and driver-development toolkit

Linux Driver Bridge (LDB) inspects Linux hardware and Windows driver packages, identifies useful metadata and Linux driver candidates, and generates conservative Linux-native USB or PCI kernel-module scaffolds. It also provides offline synthetic-ID validation and guarded build-only validation.

LDB does **not** translate Windows `.sys` binaries into Linux modules. Generated source is not a functioning hardware driver: its probe deliberately declines to bind, and device-specific communication is not implemented.

## Capabilities

### Hardware and Linux driver analysis

- Inventories PCI and USB devices using Linux system interfaces and available utilities.
- Reads USB vendor/product IDs, interface details, modaliases and bound kernel drivers.
- Looks up candidate Linux kernel modules using the running kernel's `modules.alias` database.
- Reports candidate module metadata and firmware hints when tools are available.
- Provides conservative USB interface-class hints when exact alias matches are unavailable.
- Distinguishes detected/bound drivers from candidate matches; neither proves complete device functionality.

### Windows driver package inspection

- Parses INF metadata, model sections, hardware IDs, services, filters, copy-file references, `Include` and `Needs` dependencies.
- Inventories package files without executing them.
- Resolves INF file references against files present in the package.
- Can inspect supported installer archives inside EXE files using 7-Zip, subject to extraction limits and path checks. Installer executables are not launched.

### Linux-native scaffold generation

- Generates USB kernel-module scaffolds from selected INF model sections.
- Generates PCI kernel-module scaffolds from selected INF model sections.
- Preserves PCI subsystem vendor/device identifiers using `PCI_DEVICE_SUB` when the INF provides `SUBSYS_XXXXXXXX`.
- Produces C source, a kernel-module Makefile, README and machine-readable LDB manifest.
- Supports USB whole-device VID/PID IDs and interface-number IDs containing `MI_XX`.
- Refuses to overwrite an existing output directory.
- USB and PCI probe callbacks deliberately return `-ENODEV`, declining to bind to matching hardware.
- Does not implement USB transfers, PCI register access, DMA, interrupts, firmware, network/audio functionality or device-specific protocols.

### Offline validation

- Compares generated manifest IDs with synthetic device descriptors supplied in JSON.
- Does not enumerate, open, claim, bind, unbind or communicate with physical devices.
- Can invoke a guarded `make` build for recognised LDB-generated projects.
- Checks the manifest's non-binding/build-only flags, expected source file and standard generated Makefile; rejects alternate make configuration files.
- Applies a build timeout and never installs or loads the resulting module.
- A synthetic match validates ID matching only; a successful build validates compilation only. Neither validates hardware functionality.

### Desktop GUI

The optional PySide6 GUI provides hardware inventory, Linux driver analysis, INF/package import, supported EXE extraction, USB/PCI scaffold generation, offline synthetic-ID tests and build-only validation.

## Requirements

- Linux; Linux Mint is a supported development environment.
- Python 3.10 or newer.
- Optional system utilities: `pciutils`, `usbutils`, `kmod` tools such as `modinfo`, `make`, kernel headers and `7zip` for EXE archive inspection.
- Optional GUI dependency: PySide6 Essentials.
- Matching kernel headers to compile generated modules.

The CLI's Python code has no mandatory third-party runtime dependency.

## Install

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[gui,test]'
```

For CLI-only use, install with `python -m pip install -e '.[test]'` or `python -m pip install -e .`.

## CLI quick start

```bash
# Inventory PCI and USB hardware
ldb scan

# Inspect one INF file
ldb inspect-inf /path/to/driver.inf

# Inspect an extracted Windows driver package and save a report
ldb inspect-package /path/to/driver-package --json package-report.json

# Compare detected hardware with an INF
ldb analyse /path/to/driver.inf --json compatibility-report.json

# Find Linux driver candidates for detected hardware
ldb drivers --json drivers-report.json

# List available INF model installation sections
ldb generate-driver package-report.json --inf driver.inf --list-sections

# Generate a non-binding USB scaffold
ldb generate-driver package-report.json \
  --bus usb --inf driver.inf --install-section 'Model.Install.NT' \
  --output ./generated-usb-driver

# Generate a non-binding PCI scaffold
ldb generate-driver package-report.json \
  --bus pci --inf driver.inf --install-section 'Model.Install.NT' \
  --output ./generated-pci-driver

# Run an offline synthetic-ID check (no devices supplied = no matches)
ldb test-driver ./generated-usb-driver --mode virtual

# Compare against descriptors in the example JSON file
ldb test-driver ./generated-usb-driver --mode virtual \
  --devices examples/synthetic-usb-devices.json

# Compile only; does not install or load the module
ldb test-driver ./generated-usb-driver --mode build --timeout 120
```

If a report contains more than one INF, specify `--inf`. Select the installation section corresponding to the intended model entry; do not combine unrelated model sections simply because they appear in the same INF.

Synthetic device JSON is an array of objects. USB descriptors use `vendor_id`, `product_id`, and optionally `interface` (for example `"02"`); `bus` can be set to `"usb"`. PCI descriptors use `vendor_id`, `product_id`, and `bus: "pci"`; subsystem-specific entries can additionally include `subsystem_vendor_id` and `subsystem_device_id`. A subsystem-specific match requires both subsystem values to match. These are test inputs, not discovered hardware.

## Build semantics

The generated Makefile uses the current kernel build directory by default. Install matching kernel headers first. `ldb test-driver PROJECT --mode build` invokes `make` only after checking the LDB manifest, source/build-control files and generated Makefile. It checks that `make` and a kernel build directory are available, then compiles the module but does not install, sign, load or bind it. Set `KDIR` if you are building against a non-running target kernel. A successful build is not a driver functionality test.

## GUI

```bash
ldb-gui
```

If the GUI extra is not installed, install it with `python -m pip install -e '.[gui]'`.

## Tests and CI

```bash
pytest -q
python -m compileall -q src tests
```

The automated suite covers INF parsing, package inspection, archive-entry validation, hardware parsing helpers, driver-database matching, USB/PCI source generation, PCI subsystem ID preservation, CLI workflows, synthetic descriptor matching and build-validation safeguards. CI runs the suite on Python 3.10–3.13, performs an offscreen GUI construction smoke test and builds a wheel.

## Safety model

LDB is designed to inspect and generate files without taking control of hardware. It does not:

- execute Windows `.exe`, `.dll` or `.sys` files;
- install or load generated kernel modules;
- write to `/lib/modules`, `/boot` or system configuration;
- rebind, unbind or detach physical devices;
- disable Secure Boot or kernel protections;
- claim that an INF hardware ID proves Linux protocol compatibility.

Generated USB/PCI scaffolds decline binding with `-ENODEV`. The offline test uses only supplied JSON descriptors. Do not remove the non-binding safeguard until a real driver implementation has been reviewed and tested in a separate development environment.

## Project layout

```text
src/ldb/             Python package, CLI, GUI and analysis engines
tests/               Automated tests
docs/                Architecture and safety notes
examples/            Synthetic test inputs
```

## Known limitations

- USB and PCI are the only bus types for which native source scaffolds are currently generated.
- USB/PCI generation maps INF model IDs to Linux bus ID tables; it does not translate Windows driver logic.
- Synthetic validation compares IDs only; it is not a virtual kernel, virtual USB/PCI controller, or protocol emulator.
- Build validation requires `make` and matching kernel headers. This environment could not run a fresh kernel-module build because matching headers were unavailable.
- Functional network, audio, graphics and other device behaviour remains unimplemented and requires device-specific protocol research and engineering.
- Interface-number matching uses the INF `MI_XX` value. The association between the INF model and physical interface must be verified.
- Some installer EXEs are not extractable by 7-Zip or use unsupported installer formats.
- INF syntax is complex; the parser is conservative and cannot interpret every vendor extension or installation directive.
- Kernel aliases and available module metadata depend on the running kernel and installed tools.

## Reproducible demo

After installation, run the included synthetic end-to-end walkthrough:

```bash
./examples/run_demo.sh
```

It creates USB and PCI scaffold examples and performs offline ID matching. It does not access physical hardware, compile modules, install modules or load modules. See [the demo guide](docs/DEMO.md).

## Portfolio notes

See [the portfolio presentation guide](docs/PORTFOLIO.md) for a truthful project summary, suggested demo walkthrough and evidence checklist. The 0.6.1 release summary is in [RELEASE_NOTES.md](RELEASE_NOTES.md). Contribution and security expectations are documented in [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md).

See [architecture notes](docs/ARCHITECTURE.md), [safety notes](docs/SAFETY.md), and [the changelog](CHANGELOG.md).
# Linux-Driver-Bridge
