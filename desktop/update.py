"""Operator-managed desktop deliveries. Never execute a package or change the original game folder."""
import argparse
import contextlib
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
from urllib.parse import quote, urlsplit

from patch import CHUNK, PRIVATE, linked, read_release, release_metadata, release_path, source_file


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def prepare(root, platform, version):
    """Create a descriptor only for paths a release operator explicitly selected."""
    root = Path(root)
    if linked(root):
        raise ValueError("Select a real release folder.")
    include = source_file(root, "include.txt")
    if include.stat().st_size > 2 * CHUNK:
        raise ValueError("File list is too large.")
    rows = []
    for name in include.read_text(encoding="utf-8-sig").splitlines():
        if not name.strip():
            continue
        src = source_file(root / "files", name)
        rows.append(dict(path=name, size=src.stat().st_size, sha256=digest(src)))
    result = release_metadata(dict(platform=platform, version=version, files=rows))
    encoded = json.dumps(result, ensure_ascii=False, indent=2).encode("utf-8")
    if len(encoded) > 8 * CHUNK:
        raise ValueError("Release is too large for a single descriptor.")
    with (root / "release.json").open("xb") as handle:
        handle.write(encoded)
    return result


def location(url):
    """Only an explicit operator HTTPS origin, or a loopback HTTP preview."""
    parsed = urlsplit(url)
    if (not parsed.hostname or parsed.username is not None or parsed.password is not None or
            parsed.query or parsed.fragment or parsed.path not in ("", "/") or
            (parsed.scheme != "https" and not (parsed.scheme == "http" and parsed.hostname == "127.0.0.1"))):
        raise ValueError("Use the base HTTPS origin without a path, or HTTP on 127.0.0.1.")
    return parsed


@contextlib.contextmanager
def stream_for(root, row, url):
    if not url:
        with source_file(root / "files", row["path"]).open("rb") as stream:
            yield stream
        return
    origin = location(url)
    connection = http.client.HTTPSConnection if origin.scheme == "https" else http.client.HTTPConnection
    client = connection(origin.hostname, origin.port, timeout=30)
    try:
        # Trust only the local release descriptor. Never follow a redirect or a CDN URL in a file.
        client.request("GET", "/files/" + quote(row["path"], safe="/"))
        reply = client.getresponse()
        if reply.status != 200 or reply.getheader("Content-Length") != str(row["size"]):
            raise ValueError(f"Unexpected download response ({reply.status}).")
        with reply:
            yield reply
    finally:
        client.close()


def copy_verified(stream, path, row):
    check = hashlib.sha256()
    left = row["size"]
    with path.open("xb") as out:
        while left:
            chunk = stream.read(min(left, CHUNK))
            if not chunk:
                raise ValueError("Incomplete file.")
            left -= len(chunk)
            out.write(chunk)
            check.update(chunk)
        if stream.read(1) or check.hexdigest() != row["sha256"]:
            raise ValueError("Content does not match the selected release.")


def valid_copy(root, row):
    try:
        path = source_file(root / "files", row["path"])
        if path.stat().st_size == row["size"] and digest(path) == row["sha256"]:
            return path
    except (FileNotFoundError, NotADirectoryError, ValueError):
        pass
    return None


def managed_folder(home, platform):
    if platform not in ("windows", "macos"):
        raise ValueError("Unsupported platform.")
    for directory in [home, home / platform]:
        directory.mkdir(parents=True, mode=0o700, exist_ok=True)
        if linked(directory) or not directory.is_dir():
            raise ValueError("Invalid private storage.")
    return home / platform


def state(folder):
    pointer = folder / "active.json"
    if not os.path.lexists(pointer):
        return None, None
    doc = json.loads(source_file(folder, "active.json").read_text(encoding="utf-8"))
    if not isinstance(doc, dict) or not doc.get("current"):
        raise ValueError("Missing current version.")
    def resolve(key):
        name = doc.get(key)
        if name is None:
            return None
        if not isinstance(name, str) or not re.fullmatch(r"build-[a-z0-9_-]{6,32}", name):
            raise ValueError("Unexpected build name.")
        child = folder / name
        if not child.is_dir() or linked(child):
            raise ValueError("Invalid build folder.")
        return child
    return resolve("current"), resolve("previous")


def activate(folder, current, previous):
    payload = {"current": current.name, "previous": previous.name if previous else None}
    with tempfile.NamedTemporaryFile(dir=folder, delete=False) as out:
        temporary = Path(out.name)
        out.write(json.dumps(payload).encode())
        out.flush()
        os.fsync(out.fileno())
    try:
        os.replace(temporary, folder / "active.json")
    finally:
        temporary.unlink(missing_ok=True)


def sync(release, home, url=None):
    root = Path(release)
    desc = read_release(root)
    if url:
        location(url)
    folder = managed_folder(Path(home), desc["platform"])
    current, previous = state(folder)
    # A repair of the same release must never demote a damaged copy into the rollback slot.
    same = current is not None and read_release(current) == desc
    usable = {row["path"]:valid_copy(current, row) if current else None for row in desc["files"]}
    if same and all(usable.values()):
        return current, 0
    required = sum(row["size"] for row in desc["files"])
    if shutil.disk_usage(folder).free < required:
        raise ValueError("Not enough room for a separate copy.")
    build = Path(tempfile.mkdtemp(dir=folder, prefix="build-"))
    fetched = 0
    try:
        for row in desc["files"]:
            name = row["path"]
            dest = build / "files" / release_path(name)
            dest.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            if usable[name]:
                stream = usable[name].open("rb")
            else:
                stream = stream_for(root, row, url)
                fetched += 1
            with stream as src:
                copy_verified(src, dest, row)
        (build / "release.json").write_text(json.dumps(desc, ensure_ascii=False), encoding="utf-8")
        activate(folder, build, previous if same else current)
    except BaseException:
        # Clean only this attempt. Never remove a version that became active.
        if state(folder)[0] != build:
            shutil.rmtree(build)
        raise
    return build, fetched


def rollback(home, platform):
    folder = managed_folder(Path(home), platform)
    current, previous = state(folder)
    if previous is None:
        raise ValueError("No previous build is available.")
    desc = read_release(previous)
    if desc["platform"] != platform or not all(valid_copy(previous, row) for row in desc["files"]):
        raise ValueError("Previous build failed verification.")
    activate(folder, previous, current)
    return previous


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="mode", required=True)
    make = commands.add_parser("prepare")
    make.add_argument("platform", choices=("windows", "macos"))
    make.add_argument("version")
    make.add_argument("release", type=Path)
    install = commands.add_parser("sync")
    install.add_argument("release", type=Path)
    install.add_argument("--origin", help="Optional trusted operator update server")
    back = commands.add_parser("rollback")
    back.add_argument("platform", choices=("windows", "macos"))
    options = cli.parse_args()
    home = PRIVATE / "Managed"
    if options.mode == "prepare":
        data = prepare(options.release, options.platform, options.version)
        print(f"Prepared {len(data['files'])} entries in release.json")
    elif options.mode == "sync":
        path, count = sync(options.release, home, options.origin)
        print(f"Verified private copy, {count} files fetched. Folder: {path / 'files'}")
    else:
        print("Restored private copy:", rollback(home, options.platform) / "files")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, http.client.HTTPException) as error:
        sys.exit(f"Desktop update stopped. {error}")

