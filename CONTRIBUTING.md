# Contributing

Thanks for your interest in Linux Driver Bridge (LDB). The project is experimental; accuracy, reproducibility and conservative hardware behaviour are more important than claiming broad driver support.

## Development setup

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
pytest -q
python -m compileall -q src tests
```

## Before opening a change

- Add or update automated tests for behaviour changes.
- Keep hardware inspection read-only.
- Never add automatic module installation, loading, binding or unbinding.
- Keep synthetic tests fully offline and based only on supplied descriptors.
- Do not describe a generated scaffold or ID match as a working driver.
- Preserve Windows package files as untrusted input; do not execute installers or driver binaries.
- Update `CHANGELOG.md` and relevant documentation.

## Pull request checklist

- [ ] Tests pass locally.
- [ ] Python sources compile.
- [ ] CLI help and affected commands behave as documented.
- [ ] Safety boundaries remain intact.
- [ ] Documentation accurately describes limitations.
