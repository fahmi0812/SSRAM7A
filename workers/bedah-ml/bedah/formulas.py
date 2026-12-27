"""Validate formulas.json. jsonschema is optional; structural checks always run."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "schemas" / "formulas.schema.json"


def load_schema() -> dict:
    return json.loads(SCHEMA.read_text(encoding="utf-8"))


def validate_formulas(path: str | Path) -> dict:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    try:
        import jsonschema

        if SCHEMA.exists():
            jsonschema.validate(payload, load_schema())
    except ImportError:
        pass
    ids = [row["id"] for row in payload.get("formulas") or []]
    if len(ids) != 12 or len(set(ids)) != 12:
        raise ValueError("formulas.json must contain 12 unique formula ids")
    findings = [row["id"] for row in payload.get("findings") or []]
    if len(findings) != 5 or len(set(findings)) != 5:
        raise ValueError("formulas.json must contain 5 unique finding ids")
    return payload


def publish_formulas(path: str | Path) -> Path:
    payload = validate_formulas(path)
    dest = ROOT / "formulas.json"
    dest.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"published {dest} formulas={len(payload['formulas'])}", flush=True)
    return dest
