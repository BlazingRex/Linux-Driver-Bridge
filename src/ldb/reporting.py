"""JSON report output."""
import json
from pathlib import Path
from typing import Any


def write_json(data: dict[str, Any], destination: str | None = None) -> str:
    rendered = json.dumps(data, indent=2, sort_keys=True)
    if destination:
        Path(destination).write_text(rendered + "\n", encoding="utf-8")
    return rendered
