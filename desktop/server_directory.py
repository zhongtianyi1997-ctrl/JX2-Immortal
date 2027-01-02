"""Stage the two plain server lists observed in a local installation. No activation."""
from configparser import ConfigParser, Error
from pathlib import Path
import shutil
import struct
import tempfile

from operator_host import server_list
from patch import PRIVATE, installation, linked, read_config, source_file

PATHS = ("bin/data/serverlist_override.pak", "data/serverlist_override.pak")
HEADER = struct.Struct("<4sIII16s")
ENTRY = struct.Struct("<IIII")
LIMIT = 65536


def unpack(data):
    """Only accept two identical, uncompressed INI entries. Keep their local IDs."""
    if not HEADER.size + 2 * ENTRY.size < len(data) <= LIMIT:
        raise ValueError("Unexpected directory size.")
    magic, count, index, start, padding = HEADER.unpack_from(data)
    if (magic != b"EOPI" or count != 2 or start != HEADER.size or padding != bytes(16)
            or index != len(data) - 2 * ENTRY.size or (index - start) % 2):
        raise ValueError("Unsupported directory header.")
    size = (index - start) // 2
    ids = []
    for i in range(2):
        key, offset, length, stored = ENTRY.unpack_from(data, index + i * ENTRY.size)
        if key in ids or (offset, length, stored) != (start + i * size, size, size):
            raise ValueError("Unsupported directory entries.")
        ids.append(key)
    body = data[start:start + size]
    if body != data[start + size:index] or not body.startswith(b"[List]\r\n") or b"\x00" in body:
        raise ValueError("Expected two identical plain server lists.")
    parser = ConfigParser(interpolation=None)
    try:
        parser.read_string(body.decode("ascii"))
        if (parser.sections() != ["List", "Region_0", "TopServers"] or
                parser["List"].get("RegionCount") != "1" or
                not parser["Region_0"].get("0_Address") or not parser["TopServers"].get("0_Server")):
            raise ValueError("Unexpected directory fields.")
    except (Error, UnicodeError):
        raise ValueError("Unsupported directory encoding or layout.") from None
    return tuple(ids), body


def encode(ids, body):
    """Rebuild offsets and lengths. Never include the source server names or addresses."""
    size = len(body)
    start = HEADER.size
    header = HEADER.pack(b"EOPI", 2, start + size * 2, start, bytes(16))
    table = b"".join(ENTRY.pack(key, start + i * size, size, size) for i, key in enumerate(ids))
    return header + body * 2 + table


def read_pair(folder):
    pair = []
    for name in PATHS:
        path = source_file(folder, name)
        with path.open("rb") as stream:
            pair.append(stream.read(LIMIT + 1))
    if pair[0] != pair[1]:
        raise ValueError("The two installed directories differ.")
    return unpack(pair[0])


def stage_directory(private=PRIVATE):
    """Use the same operator-controlled IPv4 as the local directory API."""
    home = private / "Operator"
    if linked(private) or linked(home):
        raise ValueError("Use a private installation without links.")
    settings = read_config(home, "settings.json")
    directory = server_list(settings.get("gameServerIPv4"))
    if not directory["ok"]:
        raise ValueError("No game server address is configured.")
    client, _ = installation(private)
    if client == private / "Client" and (private.parent / PATHS[0]).is_file():
        client = private.parent
    # Check the whole relative path, including intermediate Wine directories.
    if client != private.parent:
        for name in PATHS:
            source_file(private, (client.relative_to(private) / name).as_posix())
    ids, _ = read_pair(client)
    body = directory["ini"].encode("ascii")
    payload = encode(ids, body)
    # Only a new private folder, never an active client path or an existing export.
    target = Path(tempfile.mkdtemp(prefix="directory-", dir=home))
    try:
        for name in PATHS:
            path = target / name
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            with path.open("xb") as stream:
                stream.write(payload)
        if read_pair(target) != (ids, body):
            raise ValueError("The staged server lists did not verify.")
        return target
    except BaseException:
        shutil.rmtree(target, ignore_errors=True)
        raise
