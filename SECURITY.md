# Security policy

## Scope

LDB inspects Windows driver-package metadata and generates experimental Linux kernel-module scaffolds. Driver packages, INF files, EXE archives, manifests and synthetic descriptor files must be treated as untrusted input.

## Safe-use guarantees and limits

- LDB does not execute Windows installer programs or Windows driver binaries.
- Hardware inventory is intended to be read-only.
- Generated USB and PCI probe callbacks deliberately return `-ENODEV` and decline device binding.
- Offline virtual tests use only JSON descriptors supplied by the user.
- Build validation is build-only; it does not install or load kernel modules.

Build validation invokes the host compiler and kernel build system. Only build projects you trust, and review generated or modified source before compiling it. The safeguards are defensive checks, not a general-purpose sandbox for arbitrary source code.

## Reporting a vulnerability

Do not publish sensitive exploit details in a public issue. Contact the project maintainer privately through the repository's configured security-reporting channel. A public repository URL and maintainer contact have not yet been assigned in this source distribution.
