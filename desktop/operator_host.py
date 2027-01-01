"""Private update and server-directory service. No game login or process launch."""
import argparse
from ipaddress import IPv4Address
import json
import os
from pathlib import Path
import sys
import tempfile

from patch import PRIVATE, PROJECT, linked, preview, read_release, source_file

DEFAULT = {"port": 18762, "gameServerIPv4": None, "useWindowsRelease": False}
HOME = PRIVATE / "Operator"


def server_list(address):
    if address is None:
        return {"ok": False, "ini": ""}
    if not isinstance(address, str):
        raise ValueError("Expected the operator's game server IPv4 address.")
    ip = IPv4Address(address)
    if ip.is_multicast or ip.is_unspecified or ip.is_reserved or ip.is_link_local or ip.is_loopback:
        raise ValueError("Expected a LAN or Internet game server address.")
    ini = "\r\n".join([
        "[List]", "RegionCount=1", "Region_0=<color=green>JX2 Immortal<color>",
        "AdviceRegion=0", "AdviceSvr=0-0", "[Region_0]", "Count=1",
        "0_Title=JX2 Immortal", f"0_Address={ip}", "0_GroupName=1",
        "[TopServers]", "Count=1", "0_Title=<color=green>JX2 Immortal<color>",
        "0_Server=0,0", "",
    ])
    return {"ok": True, "ini": ini}


def read_config(root, name):
    file = source_file(root, name)
    if file.stat().st_size > 65536:
        raise ValueError("Unexpected configuration size.")
    doc = json.loads(file.read_text(encoding="utf-8-sig"))
    if not isinstance(doc, dict):
        raise ValueError("Expected a configuration object.")
    return doc


def write_private(path, doc):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temp = Path(stream.name)
        stream.write((json.dumps(doc, indent=2) + "\n").encode())
    try:
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def validate(home, cfg):
    if set(cfg) != set(DEFAULT) or type(cfg["useWindowsRelease"]) is not bool:
        raise ValueError("Invalid operator settings.")
    port = cfg["port"]
    if type(port) is not int or not 1024 <= port <= 65535:
        raise ValueError("Expected a port from 1024 through 65535.")
    directory = server_list(cfg["gameServerIPv4"])
    release = None
    if cfg["useWindowsRelease"]:
        release = home / "WindowsRelease"
        if read_release(release)["platform"] != "windows":
            raise ValueError("The operator update endpoint expects a Windows release.")
    return port, directory, release


def configure(home, ip, selected):
    if linked(home):
        raise ValueError("Use a private folder without links.")
    cfg = read_config(home, "settings.json")
    cfg.update(gameServerIPv4=ip, useWindowsRelease=selected)
    validate(home, cfg)
    write_private(home / "settings.json", cfg)


def setup(home=HOME, project=PROJECT):
    """Keep the original launcher intact. Generate local configuration separately."""
    home, project = Path(home), Path(project)
    if home.resolve() == project.resolve() or home.resolve() == (project / "runtime").resolve():
        raise ValueError("Operator configuration must be separate from the launcher.")
    for directory in (home.parent, home):
        directory.mkdir(parents=True, mode=0o700, exist_ok=True)
        if linked(directory):
            raise ValueError("Use a private folder without links.")
    settings = home / "settings.json"
    if not os.path.lexists(settings):
        handle = os.open(settings, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(handle, "w", encoding="utf-8") as out:
            json.dump(DEFAULT, out, indent=2)
            out.write("\n")
    port, directory, release = validate(home, read_config(home, "settings.json"))
    original = read_config(project, "launcher.json") if (project / "launcher.json").is_file() else {}
    count = original.get("clientCount", 1)
    if type(count) is not int or count < 1:
        raise ValueError("Invalid client count.")
    origin = f"http://127.0.0.1:{port}"
    profile = {
        "gameRoot": r"C:\Games\JX2Immortal",
        "manifestUrl": origin + "/manifest.json",
        "clientApiOrigin": origin,
        "clientCount": count,
    }
    # This is an input for a compatible launcher, not proof that the stock
    # executable honors these URLs. Never put it in the original game folder.
    write_private(home / "launcher.json", profile)
    return port, directory, release


def local_service(home=HOME, project=PROJECT):
    port, directory, release = setup(home, project)
    return preview(release, port, directory=directory)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("setup", "serve"))
    args = cli.parse_args()
    try:
        if args.action == "setup":
            port, directory, release = setup()
            print("Operator settings:", HOME / "settings.json")
            print("Staged profile:", HOME / "launcher.json")
            print(f"Local port {port} | server listed {directory['ok']} | release selected {bool(release)}")
        else:
            with local_service() as httpd:
                print(f"JX2 Immortal update service on http://127.0.0.1:{httpd.server_port}/health", flush=True)
                print("No gameplay or login service. Ctrl+C to stop.", flush=True)
                httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    except (ValueError, OSError) as error:
        sys.exit(f"Operator service stopped. {error}")
