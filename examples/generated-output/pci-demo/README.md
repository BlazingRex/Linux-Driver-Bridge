# demo_pci

Generated from `demo-pci.inf` / `DemoPci.Install.NT`.

This is a PCI kernel-module scaffold, not a functional driver. It registers PCI IDs but the probe deliberately returns `-ENODEV` and declines binding. It does not implement register access, DMA, interrupts, firmware, or device protocols. Build with matching kernel headers using `make`; this does not install or load the module.
