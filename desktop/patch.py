"""Inspect desktop packages or preview a private client update. No game execution."""
import argparse
import contextlib
import hashlib
import json
import os
import re
import stat
import sys
import tempfile
import unicodedata
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from socketserver import TCPServer
from urllib.parse import unquote, urlsplit

REQUIRED = ("bin/so2game.exe", "bin/jxbi.exe", "bin/msvcm80.dll")
CHUNK = 1024 * 1024
PROJECT = Path(__file__).resolve().parents[1]
PRIVATE = PROJECT / "JX2-Desktop"


def inspect(source):
    """Inspect names only, even for a password-protected ZIP. Never extract or run."""
    source = Path(source)
    if source.is_file():
        with zipfile.ZipFile(source) as archive:
            names = [e.filename for e in archive.infolist() if not e.is_dir() and e.file_size]
    elif source.is_dir():
        names = []
        for parent, dirs, files in os.walk(source, followlinks=False):
            dirs[:] = [d for d in dirs if d not in (".git", "node_modules", "__pycache__")
                       and not linked(Path(parent) / d)]
            for name in files:
                path = Path(parent) / name
                if not name.startswith(".") and not linked(path) and path.is_file() and path.stat().st_size:
                    names.append(path.relative_to(source).as_posix())
    else:
        raise ValueError("No readable folder or ZIP was selected.")
    files = {p.replace("\\", "/").casefold() for p in names}
    # Check the three files under one root. Do not merge incomplete installations.
    roots = {n[:-len(t)] for n in files for t in REQUIRED if n == t or n.endswith("/" + t)}
    root = min(sorted(roots or {""}), key=lambda r: sum(r + t not in files for t in REQUIRED))
    missing = [name for name in REQUIRED if root + name not in files]
    mac = any(".app/contents/macos/" in p and
              p.split(".app/contents/macos/")[0] + ".app/contents/info.plist" in files for p in files)
    return {"fileCount": len(names), "windowsLauncher": any(p.endswith("/jx2game.exe") or p == "jx2game.exe" for p in files),
            "macInstallerName": any(p.endswith((".dmg", ".pkg")) for p in files),
            "windowsMissing": missing, "macAppLayout": mac,
            "pakCount": sum(p.endswith(".pak") for p in files)}


def linked(path):
    info = path.lstat()
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, "st_file_attributes", 0) & 0x400)


def installation(private):
    """Locate the installed files without walking Wine's drive mappings."""
    mac = private / "Mac/Prefix/drive_c/JX2Immortal"
    for name in ("Launcher", "Client"):
        path = mac / name
        if all((path / f).is_file() for f in REQUIRED):
            return path, mac / "Launcher"
    return private / "Client", private.parent


def read_config(root, name):
    file = source_file(root, name)
    if file.stat().st_size > 65536:
        raise ValueError("Unexpected configuration size.")
    doc = json.loads(file.read_text(encoding="utf-8-sig"))
    if not isinstance(doc, dict):
        raise ValueError("Expected a configuration object.")
    return doc


def profile_summary(private, host):
    """Compare the two files only. Never display arbitrary URLs or claim a connection."""
    def profile(folder):
        try:
            path = (folder / "launcher.json").relative_to(private.parent)
            return read_config(private.parent, path.as_posix())
        except (OSError, ValueError, RecursionError):
            return {}

    installed = profile(host)
    staged = profile(private / "Operator")

    def describe(key, original):
        value = installed.get(key)
        if value == original:
            return "JX2 Return"
        if not isinstance(value, str) or not value.strip():
            return "មិនបញ្ជាក់"
        if value == staged.get(key):
            return "ដូចឯកសារ Operator"
        return "ផ្សេង"

    api = describe("clientApiOrigin", "https://api.jx2return.com")
    update = describe("manifestUrl", "https://cdn.jx2return.com/manifest.json")
    return f"launcher.json   ·   Update   {update}   ·   API   {api}"


def inventory(private=PRIVATE):
    project = private.parent
    client, host = installation(private)
    info = inspect(client) if client.is_dir() else inspect_empty()
    server = private / "GameServer"
    found = server.is_dir() and not linked(server) and any(
        not f.name.startswith(".") and not linked(f) for f in server.iterdir())
    launcher = "មាន jx2game.exe" if (host / "jx2game.exe").is_file() else "មិនឃើញ"
    missing = [] if host == project and all((project / name).is_file() for name in REQUIRED) else info["windowsMissing"]
    windows = "ខ្វះ " + ", ".join(missing) if missing else "មានឯកសារ ៣ ត្រូវផ្ទៀងផ្ទាត់កំណែ"
    mac = "មានកញ្ចប់ត្រូវតេស្ត" if info["macAppLayout"] or info["macInstallerName"] else "មិនឃើញ .app / .dmg / .pkg"
    if host != project:
        complete = (client / ".jx2launcher/install-complete").is_file()
        mac = "Wine · " + ("Update បានចប់" if complete else "រកឃើញ Client។ កំពុងរង់ចាំ Update")
    elif (project / "JX2 Immortal.app/Contents/MacOS/JX2Mac").is_file():
        mac = "មានកម្មវិធីបើក EXE តាម Wine"
    status = "មានឯកសារ ត្រូវពិនិត្យភាពត្រូវគ្នា" if found else "មិនមានកញ្ចប់ក្នុង JX2-Desktop/GameServer/"
    return (f"Launcher   {launcher}\nWindows Client   {windows}\nmacOS Client   {mac}\n"
            f"{profile_summary(private, host)}\nGame Server   {status}\n"
            "បញ្ជីសាកល្បងមិនប្ដូរ Server ក្នុងហ្គេមទេ។ ការពិនិត្យនេះមិនសាក Login ទេ។")


def check_private():
    print("JX2 Immortal   /   Desktop")
    print(inventory())


def inspect_empty():
    return {"windowsMissing": list(REQUIRED), "macAppLayout": False, "macInstallerName": False}


def release_path(value):
    if not isinstance(value, str) or not value or len(value) > 768:
        raise ValueError("Invalid file name.")
    for name in value.split("/"):
        if (name.startswith((".", " ")) or name.endswith((".", " ")) or
                not re.fullmatch(r'[\w() +.,@-]+', name) or
                re.fullmatch(r'(con|nul|prn|aux|com[1-9]|lpt[1-9])(\..*)?', name, re.I) or
                name.casefold() in {"gameserver", "server", "accounts", "backups", "userdata", "logs", "runtimeconfig.env"} or
                name.lower().endswith((".sqlite-journal", ".sqlite-wal", ".sqlite-shm")) or
                name.lower().endswith((".env", ".pem", ".pfx", ".key", ".sql", ".db", ".sqlite", ".log"))):
            raise ValueError("Release contains an unsafe or private path.")
    return value


def read_release(root):
    root = Path(root)
    descriptor = root / "release.json"
    if linked(root) or linked(descriptor) or not descriptor.is_file() or descriptor.stat().st_size > 8*CHUNK:
        raise ValueError("Invalid release descriptor.")
    return release_metadata(json.loads(descriptor.read_text(encoding="utf-8-sig")))


def release_metadata(data):
    if not isinstance(data, dict):
        raise ValueError("Expected a release object.")
    version, platform, files = data.get("version"), data.get("platform"), data.get("files")
    if not isinstance(version, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}", version):
        raise ValueError("A release version is required.")
    if platform not in ("windows", "macos") or not isinstance(files, list) or not files:
        raise ValueError("Select one platform and an explicit file list.")
    rows = validate_files(files)
    nonempty = {row["path"].casefold() for row in rows if row["size"]}
    if platform == "windows" and not set(REQUIRED).issubset(nonempty):
        raise ValueError("Windows package is incomplete. A launcher alone cannot be staged.")
    if platform == "macos" and not any(p.endswith((".dmg", ".pkg")) for p in nonempty):
        raise ValueError("Expected a supplied macOS installer (.dmg or .pkg).")
    return dict(version=version, platform=platform, files=rows)


def validate_files(files):
    if not isinstance(files, list):
        raise ValueError("Expected a file list.")
    records = {}
    unique = set()
    for row in files:
        if not isinstance(row, dict):
            raise ValueError("Each entry needs a path, size and SHA-256.")
        rel = release_path(row.get("path"))
        size, digest = row.get("size"), row.get("sha256")
        normalized = unicodedata.normalize("NFC", rel).casefold()
        if normalized in unique or type(size) is not int or size < 0 or not isinstance(digest, str) or not re.fullmatch("[a-f0-9]{64}", digest):
            raise ValueError("Duplicate path, invalid size or invalid SHA-256.")
        unique.add(normalized)
        records[rel] = dict(path=rel, size=size, sha256=digest)
    return list(records.values())


def source_file(root, rel):
    source = Path(root)
    if linked(source):
        raise ValueError("Source root cannot be a link.")
    for part in release_path(rel).split("/"):
        source = source / part
        if linked(source):
            raise ValueError("Links cannot be published.")
    if not source.is_file() or source.stat().st_nlink != 1:
        raise ValueError("File size or type mismatch.")
    return source


def stage(root, target):
    """Stage exactly the files explicitly listed by the operator. Never serve the source directory."""
    root, target = Path(root), Path(target)
    metadata = read_release(root)
    for record in metadata["files"]:
        rel = record["path"]
        source = source_file(root / "files", rel)
        if source.stat().st_size != record["size"]:
            raise ValueError("File size or type mismatch.")
        destination = target / rel
        destination.parent.mkdir(parents=True, exist_ok=True)
        check = hashlib.sha256()
        with source.open("rb") as stream, destination.open("xb") as out:
            while chunk := stream.read(CHUNK):
                check.update(chunk)
                out.write(chunk)
        if check.hexdigest() != record["sha256"] or destination.stat().st_size != record["size"]:
            raise ValueError("Release verification failed.")
    return metadata


def byte_range(header, size):
    if header is None:
        return 0, size
    match = re.fullmatch(r"bytes=([0-9]{0,19})-([0-9]{0,19})", header)
    if not match or not any(match.groups()) or not size:
        raise ValueError
    start, last = match.groups()
    if not start:
        if int(last) == 0:
            raise ValueError
        return max(0, size-int(last)), size
    first, end = int(start), min(size, int(last)+1) if last else size
    if first >= end:
        raise ValueError
    return first, end


class LoopbackServer(ThreadingHTTPServer):
    def server_bind(self):
        # The preview uses a literal loopback address. HTTPServer's reverse DNS
        # lookup can block startup on a Mac with an unavailable resolver.
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


@contextlib.contextmanager
def preview(root, port=0, *, directory=None):
    """Loopback update origin. Only explicit operator mode serves a directory."""
    if root is None and directory is None:
        raise ValueError("A release or an operator directory is required.")
    with tempfile.TemporaryDirectory(prefix="jx2-preview-") as folder:
        temp = Path(folder)
        metadata = stage(root, temp) if root is not None else None
        allowed = {"/files/" + row["path"]:row for row in metadata["files"]} if metadata else {}
        responses = {}

        class Preview(BaseHTTPRequestHandler):
            def log_message(self, fmt, *args):
                pass

            def do_GET(self):
                self.send_response_body(True)

            def do_HEAD(self):
                self.send_response_body(False)

            def send_response_body(self, body):
                if self.headers.get("Host") != address:
                    return self.send_error(400)
                try:
                    url = urlsplit(self.path)
                    path = unquote(url.path, errors="strict")
                except ValueError:
                    return self.send_error(400)
                if url.netloc or url.scheme:
                    return self.send_error(400)
                if path in responses:
                    status, payload = responses[path]
                    self.send_response(status)
                    self.send_header("Content-Type","application/json")
                    self.send_header("Content-Length",str(len(payload)))
                    self.send_header("Cache-Control","no-store")
                    self.send_header("X-Content-Type-Options","nosniff")
                    self.end_headers()
                    if body:
                        self.wfile.write(payload)
                    return
                row = allowed.get(path)
                if row is None:
                    return self.send_error(404)
                size = row["size"]
                partial = self.headers.get("Range")
                try:
                    first, end = byte_range(partial, size)
                except ValueError:
                    self.send_response(416)
                    self.send_header("Content-Range", "bytes */" + str(size))
                    self.send_header("Content-Length","0")
                    self.end_headers()
                    return
                self.send_response(206 if partial else 200)
                self.send_header("Content-Type","application/octet-stream")
                self.send_header("X-Content-Type-Options","nosniff")
                self.send_header("Accept-Ranges","bytes")
                self.send_header("Content-Length",str(end-first))
                self.send_header("ETag",'"' + row["sha256"] + '"')
                if partial:
                    self.send_header("Content-Range",f"bytes {first}-{end-1}/{size}")
                self.end_headers()
                if body:
                    with (temp / row["path"]).open("rb") as payload:
                        payload.seek(first)
                        remaining = end-first
                        while remaining:
                            chunk = payload.read(min(CHUNK,remaining))
                            if not chunk:
                                break
                            self.wfile.write(chunk)
                            remaining -= len(chunk)

        with LoopbackServer(("127.0.0.1", port), Preview) as server:
            address = f"127.0.0.1:{server.server_port}"
            server.update_ready = bool(metadata)
            server.server_listed = bool(directory and directory["ok"] is True)
            if metadata:
                metadata["baseUrl"] = "http://" + address + "/files/"
                responses["/manifest.json"] = 200, json.dumps(metadata).encode()
            else:
                responses["/manifest.json"] = 503, b'{"error":"no_client_release"}'
            if directory is not None:
                listed = server.server_listed
                responses["/api/client/server-list"] = (200 if listed else 503), json.dumps(directory).encode()
                responses["/health"] = 200, json.dumps({
                    "service": "JX2 Immortal", "updateReady": server.update_ready,
                    "serverListed": listed, "gameLoginVerified": False,
                }).encode()
            yield server


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="mode",required=True)
    commands.add_parser("check")
    commands.add_parser("inspect").add_argument("package",type=Path)
    run = commands.add_parser("preview")
    run.add_argument("release",type=Path)
    options = cli.parse_args()
    if options.mode == "inspect":
        print(json.dumps(inspect(options.package),indent=2))
    elif options.mode == "check":
        check_private()
    else:
        with preview(options.release) as server:
            print(f"Local update preview only  http://127.0.0.1:{server.server_port}/manifest.json",flush=True)
            server.serve_forever()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (ValueError, OSError, zipfile.BadZipFile) as error:
        sys.exit(f"Cannot prepare desktop package. {error}")

