"""Stage this operator's verified launcher in a private, disposable Windows installation."""
import hashlib
import json
from pathlib import Path
import shutil
import tempfile

ROOT = Path(__file__).resolve().parents[2]
MAC = ROOT / "JX2-Desktop" / "Mac"
PINNED = {
    "jx2game.exe": "9891106a5903a8ab86855563cfc5a98b43120916af4c9f1670b9c0f9e1f6f0c2",
    "launcher.json": "84343927786ca6004842d4c3c88c4349fcc4d4da5a957e19c055e98940ec6e09",
}
RUNTIME = "35bf6c7c7c3132d20070f36c3a6cb4ee5f98a5b0ea70974ed6f941c17a1db240"


def digest(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Missing file or link in source package.")
    with path.open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()


def verify(root):
    for name, expected in PINNED.items():
        if digest(root / name) != expected:
            raise ValueError("This build requires the original 1.0.86 launcher package.")
    runtime = root / "runtime"
    entries = sorted(runtime.rglob("*"))
    if runtime.is_symlink() or any(p.is_symlink() for p in entries):
        raise ValueError("Unexpected links in runtime.")
    files = [p.relative_to(root) for p in entries if p.is_file() and p.name != ".DS_Store"]
    inventory = "".join(f"{p.as_posix()} {digest(root / p)}\n" for p in files)
    if len(files) != 241 or hashlib.sha256(inventory.encode()).hexdigest() != RUNTIME:
        raise ValueError("Unexpected launcher runtime. Existing files have not been replaced.")
    return files


def prepare(source=ROOT, mac=MAC):
    source, mac = Path(source), Path(mac)
    parent = mac / "Prefix" / "drive_c" / "JX2Immortal"
    for directory in (mac.parent, mac, mac / "Prefix", parent.parent, parent):
        if directory.is_symlink():
            raise ValueError("Use a real folder for the Mac installation.")
        directory.mkdir(mode=0o700, exist_ok=True)
    target = parent / "Launcher"
    if target.is_symlink() or target.exists():
        raise FileExistsError("A private launcher already exists. It was left untouched.")
    files = verify(source)
    with tempfile.TemporaryDirectory(dir=parent, prefix="setup-") as work:
        stage = Path(work) / "Launcher"
        for name in [*PINNED, *files]:
            dest = stage / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source / name, dest)
        verify(stage)
        profile = stage / "launcher.json"
        config = json.loads(profile.read_bytes())
        # Deliberately keep the original service and the vendor's normal Play/Update flow.
        config["gameRoot"] = r"C:\JX2Immortal\Launcher"
        profile.write_bytes((json.dumps(config, indent=2) + "\n").replace("\n", "\r\n").encode())
        stage.rename(target)
    return target


if __name__ == "__main__":
    print(prepare())
