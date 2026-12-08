# Reproducible demonstration

The repository includes a small synthetic package report and synthetic USB/PCI descriptors. They are test fixtures, not vendor driver packages and not claims about actual devices.

After installing LDB, run:

```bash
./examples/run_demo.sh
```

The script refuses to overwrite an existing output directory. It generates one USB and one PCI scaffold, then runs offline descriptor matching against the example JSON files.

To inspect the generated artifacts:

```bash
find demo-output -maxdepth 2 -type f -print
cat demo-output/usb-demo/ldb-manifest.json
cat demo-output/pci-demo/ldb-manifest.json
```

The virtual tests do not enumerate physical devices. The script does not compile, install or load kernel modules.
