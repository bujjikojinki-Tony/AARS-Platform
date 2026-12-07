"""Export operator public-key pins from an AARS task store to a host trust file.

Reads the ``result_operator_pins`` table and writes a JSON trust document containing
only public material (X9.63 public point, key id, pin sha256, workspace/operator ids
and activation state). The private key never leaves the macOS Secure Enclave.
"""
from __future__ import annotations

import argparse
import base64
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def export(db_path: Path, out_path: Path) -> dict:
    if not db_path.is_file():
        raise SystemExit(f"database not found: {db_path}")
    connection = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        connection.row_factory = sqlite3.Row
        rows = connection.execute(
            "SELECT workspace_id, operator_id, key_id, public_point, pin_sha256, active "
            "FROM result_operator_pins ORDER BY workspace_id, operator_id, key_id"
        ).fetchall()
    finally:
        connection.close()

    pins = []
    for row in rows:
        public_point = bytes(row["public_point"])
        pins.append({
            "workspace_id": row["workspace_id"],
            "operator_id": row["operator_id"],
            "key_id": row["key_id"],
            "public_point_base64": base64.b64encode(public_point).decode("ascii"),
            "public_point_hex": public_point.hex(),
            "pin_sha256": row["pin_sha256"],
            "active": bool(row["active"]),
        })

    document = {
        "schema": "aars-operator-trust/1",
        "exported_at_utc": now_iso(),
        "source_db": str(db_path),
        "contains_private_key": False,
        "pins": pins,
    }

    out_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    out_path.write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    out_path.chmod(0o600)
    return document


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True, help="Path to tasks.sqlite")
    parser.add_argument("--out", type=Path,
                        default=Path.home() / ".aars" / "operator" / "trust.json",
                        help="Output trust file (default ~/.aars/operator/trust.json)")
    args = parser.parse_args()
    document = export(args.db, args.out)
    print(f"wrote {len(document['pins'])} pin(s) to {args.out} (mode 0600)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
