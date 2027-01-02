"""Compare a published file list to two local folders. Never fetch or execute files."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

from patch import CHUNK, PRIVATE, installation, linked, source_file, validate_files


def version(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}", value):
        raise ValueError("Invalid index version.")
    return value


def compare(folder, entries):
    """Check installed final files, counting split transfers only once."""
    rows = validate_files(entries)
    result = dict(count=len(rows), bytes=0, matched=0, missing=[], different=[],
                  splitFiles=0, parts=0, missingBytes=0, differentBytes=0)
    for raw, record in zip(entries, rows):
        size = record["size"]
        name = record["path"]
        result["bytes"] += size
        parts = raw.get("parts")
        if parts is not None and parts != []:
            pieces = validate_files(parts)
            if any(not p["size"] for p in pieces) or sum(p["size"] for p in pieces) != size:
                raise ValueError("Split file sizes do not match the complete file.")
            result["splitFiles"] += 1
            result["parts"] += len(pieces)
        try:
            path = source_file(folder, name)
        except FileNotFoundError:
            result["missing"].append(name)
            result["missingBytes"] += size
            continue
        if path.stat().st_size == size:
            with path.open("rb") as handle:
                if hashlib.file_digest(handle, "sha256").hexdigest() == record["sha256"]:
                    result["matched"] += 1
                    continue
        result["different"].append(name)
        result["differentBytes"] += size
    return result


def audit(index, client, launcher):
    if linked(index) or not index.is_file() or index.stat().st_size > 8 * CHUNK:
        raise ValueError("Select a local update JSON file up to 8 MiB.")
    data = json.loads(index.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or not data.get("files"):
        raise ValueError("Empty or invalid update inventory.")
    # Origin and download fields are intentionally ignored. No file is installed.
    return {
        "version": version(data.get("version")),
        "launcherVersion": version(data.get("launcherVersion")),
        "client": compare(client, data["files"]),
        "launcher": compare(launcher, data.get("launcherFiles", [])),
    }


def describe(result):
    client, launcher = result["client"], result["launcher"]
    note = ""
    if "bin/data/serverlist_override.pak" in client["different"]:
        note = "serverlist_override.pak ខុសពីបញ្ជី Update។ ឯកសារនេះអាចផ្លាស់ប្ដូរពេលចុច Play។\n"
    return (
        f'Client {result["version"]}    ·    {client["matched"]}/{client["count"]} ឯកសារត្រូវគ្នា'
        f'    ·    {client["bytes"]/1e9:.2f} GB\n'
        f'ខ្វះ {len(client["missing"])}    ·    ខ្លឹមសារខុសគ្នា {len(client["different"])}'
        f'    ·    {client["splitFiles"]} ឯកសារបែងជា {client["parts"]} ផ្នែក\n'
        f'Launcher {result["launcherVersion"]}    ·    {launcher["matched"]}/{launcher["count"]} ឯកសារត្រូវគ្នា\n'
        f"{note}បានពិនិត្យក្នុងម៉ាស៊ីន។ គ្មានការទាញឯកសារ ឬប្ដូរ EXE ទេ។"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("index", type=Path)
    client, launcher = installation(PRIVATE)
    parser.add_argument("--client", type=Path, default=client)
    parser.add_argument("--launcher", type=Path, default=launcher)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        result = audit(args.index, args.client, args.launcher)
        print(json.dumps(result, indent=2) if args.json else describe(result))
    except (OSError, ValueError) as exc:
        sys.exit(f"Cannot verify update index. {exc}")
