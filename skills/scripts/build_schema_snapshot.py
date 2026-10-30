#!/usr/bin/env python3
"""Build investigate_schemas.json from a dump of the live schema endpoint.

validate_recipes.py checks recipe SQL against column names. Those used to come
only from the MCP server's static schema_*.md files, which lag the API (in
October 2026 they lacked 227 fields and two tables) and name tables by internal
metadata types, so a hand-kept alias map was needed to connect `network.dns` to
`dnsrecordinfo`. This reads the live schemas instead, keyed by the SQL name a
recipe writes after FROM.

Steps
-----
    # 1. in the MCP server repo, with the profile for the tenant you want
    uv run python scripts/dump_investigate_schemas.py --out ~/investigate-schema-dump

    # 2. here
    python skills/scripts/build_schema_snapshot.py --dump ~/investigate-schema-dump

Commit the result. Schemas are global (not per tenant), so any tenant gives the
same answer; rebuild when the API adds fields.

Tables whose SQL name is not confirmed (flowlogs, flowlogs_legacy, dnslogs,
smtp) are left out on purpose: a table absent from the snapshot falls back to
the static files rather than being checked against a guessed name.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

OUT_DEFAULT = Path(__file__).resolve().parent / "investigate_schemas.json"

#: API table name -> SQL name. The API's `o365` category covers both entra.* and
#: m365.* in SQL, so those are explicit. Kept in step with _SQL_NAMES in the MCP
#: server's resources/investigation_resources.py.
SQL_NAMES = {
    "signins": "entra.signins",
    "directory_audits": "entra.directoryaudits",
    "exchange": "m365.exchange",
    "sharepoint": "m365.sharepoint",
    "general": "m365.general",
    "active_directory": "m365.active_directory",
    "operations": "azurecp.operations",
    "cloudtrail": "aws.cloudtrail",
}
NETWORK = {
    "beacon", "dce_rpc", "dhcp", "dns", "http", "isession", "kerberos", "ldap",
    "match", "ntlm", "radius", "rdp", "smb_files", "smb_mapping", "ssh", "ssl",
    "x509",
}
#: Has a schema but is not queryable (TABLE_NOT_FOUND, probed live).
NOT_QUERYABLE = {"smtp"}


def sql_name(table: str) -> str | None:
    if table in NOT_QUERYABLE:
        return None
    if table in SQL_NAMES:
        return SQL_NAMES[table]
    if table in NETWORK:
        return f"network.{table}"
    return None


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--dump", type=Path, required=True,
                   help="output folder of dump_investigate_schemas.py")
    p.add_argument("--out", type=Path, default=OUT_DEFAULT)
    args = p.parse_args()

    dump = args.dump.expanduser()
    files = sorted(dump.glob("schema-*.json"))
    if not files:
        print(f"no schema-*.json files in {dump}", file=sys.stderr)
        return 1

    tables: dict[str, dict[str, bool]] = {}
    skipped: list[str] = []
    for f in files:
        body = json.loads(f.read_text())
        data = body.get("results") or body.get("data") or body
        name = data.get("table_name") or f.stem.replace("schema-", "")
        sql = sql_name(name)
        if sql is None:
            skipped.append(name)
            continue
        fields = data.get("schema") or {}
        # `[]` in a field name marks an array; the validator keeps that as a bool.
        tables[sql] = {k.replace("[]", ""): ("[]" in k) for k in sorted(fields)}

    out = {
        "source": f"live schema endpoint, {date.today().isoformat()}",
        "tables": dict(sorted(tables.items())),
    }
    args.out.write_text(json.dumps(out, indent=1) + "\n")
    print(f"wrote {args.out}: {len(tables)} tables, "
          f"{sum(len(v) for v in tables.values())} fields")
    if skipped:
        print(f"left out (no confirmed SQL name or not queryable): {', '.join(skipped)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
