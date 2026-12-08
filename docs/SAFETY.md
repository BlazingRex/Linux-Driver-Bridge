# Safety and scope boundaries

## Read-only inspection

Hardware inventory and driver analysis read system metadata. Package inspection reads files and parses text. The EXE workflow asks 7-Zip to inspect/extract supported archive formats; it never launches the installer program.

## Generated source

Generated source is an experimental scaffold, not a converted Windows driver. USB and PCI probe callbacks return `-ENODEV` so the module declines binding. LDB does not install or load generated modules and does not rebind, unbind or detach physical devices.

## Virtual testing

The virtual test is a pure userspace comparison of a project's manifest against synthetic descriptors supplied as JSON. It does not scan the host, create virtual hardware, send bus requests, load kernel modules or communicate with devices. Its output explicitly records that physical devices were not accessed. A synthetic ID match is not evidence that a driver works.

## Build validation

The build validator checks the project manifest and exact generated Makefile before running `make`, rejects alternate make configuration files, and applies a timeout. It only compiles the generated module against the selected kernel build tree. The validator rejects symlinked source/build-control files and refuses modified make configuration. It does not install, sign, load or bind the module. Do not treat compilation as proof of hardware support.

## Evidence labels

Reports and portfolio material must distinguish:

- device detected;
- kernel driver currently bound;
- candidate module matched by alias;
- INF hardware ID matched;
- source scaffold generated;
- synthetic ID matched;
- module compiled;
- hardware function implemented and tested.

These are separate claims. One must never be inferred from another.
