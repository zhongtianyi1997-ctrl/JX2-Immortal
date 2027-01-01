import errno
import hashlib
import json
import os
from pathlib import Path
import tempfile
import threading
import unittest

from patch import REQUIRED, preview
from update import location, prepare, rollback, state, sync


class ManagedUpdateTest(unittest.TestCase):
    """No real client program, third-party server, or user data is used."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.home = self.base / "managed"
        self.slot = self.home / "windows"
        self.pack = "data/First pack.pak"
        self.win = self.make("windows", "v1")

    def make(self, platform, version):
        root = self.base / (platform + version)
        files = [*REQUIRED, self.pack] if platform == "windows" else ["Demo.pkg"]
        for name in files:
            path = root / "files" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(("fixture " + name + (version if name==self.pack else "")).encode())
        (root / "include.txt").write_text("\n".join(files), encoding="utf-8")
        (root / "files" / "unlisted.txt").write_text("must stay private")
        prepare(root, platform, version)
        return root

    def test_operator_list_and_separate_platforms(self):
        original = (self.win / "release.json").read_bytes()
        with self.assertRaises(FileExistsError):
            prepare(self.win, "windows", "v2")
        self.assertEqual((self.win / "release.json").read_bytes(),original)
        first, count = sync(self.win, self.home)
        self.assertEqual(count,4)
        self.assertFalse((first / "files" / "unlisted.txt").exists())
        mac, count = sync(self.make("macos", "v1"), self.home)
        self.assertEqual(count,1)
        self.assertEqual(state(self.slot), (first, None))
        self.assertEqual(state(self.home / "macos"), (mac,None))
        with self.assertRaises(ValueError):
            rollback(self.home, "windows")

    def test_unchanged_update_one_file_repair_and_rollback(self):
        first, _ = sync(self.win, self.home)
        self.assertEqual(sync(self.win,self.home), (first,0))
        second = self.make("windows","v2")
        active, count = sync(second,self.home)
        self.assertEqual(count,1)
        damaged = active / "files" / self.pack
        damaged.write_bytes(b"X" * damaged.stat().st_size)
        repaired, count = sync(second,self.home)
        self.assertEqual(count,1)
        self.assertEqual((repaired / "files" / self.pack).read_bytes(), (second / "files" / self.pack).read_bytes())
        self.assertEqual(state(self.slot),(repaired,first))
        self.assertEqual(rollback(self.home,"windows"),first)
        self.assertEqual(state(self.slot),(first,repaired))

    def test_bad_snapshot_leaves_active_unchanged(self):
        first, _ = sync(self.win, self.home)
        before = set(self.slot.iterdir())
        src = self.make("windows","v2")
        data = src / "files" / self.pack
        for payload in [b"partial",b"X"*data.stat().st_size,b"X"*(data.stat().st_size+1)]:
            data.write_bytes(payload)
            with self.assertRaises(ValueError):
                sync(src,self.home)
            self.assertEqual(state(self.slot), (first,None))
            self.assertEqual(set(self.slot.iterdir()),before)

    def test_damaged_previous_is_not_restored(self):
        first,_ = sync(self.win,self.home)
        second,_ = sync(self.make("windows","v2"),self.home)
        (first / "files" / self.pack).unlink()
        with self.assertRaises(ValueError):
            rollback(self.home,"windows")
        self.assertEqual(state(self.slot),(second,first))

    def test_refuse_non_operator_urls_and_paths(self):
        for url in ["http://host.invalid", "https://name:password@updates.invalid",
                    "file:///folder", "https://host.invalid/other", "https://host.invalid?a=1"]:
            with self.subTest(url=url),self.assertRaises(ValueError):
                location(url)
        doc = json.loads((self.win / "release.json").read_text())
        doc["files"][-1]["path"] = "../unsafe"
        (self.win / "release.json").write_text(json.dumps(doc))
        with self.assertRaises(ValueError):
            sync(self.win, self.home)
        self.assertFalse(self.home.exists())

    def test_loopback_server_and_client(self):
        try:
            httpd = self.enterContext(preview(self.win))
        except OSError as e:
            if e.errno not in (errno.EPERM,errno.EACCES) or os.environ.get("CI"):
                raise
            self.skipTest("loopback not permitted in this local environment")
        worker = threading.Thread(target=httpd.serve_forever,daemon=True)
        worker.start()
        self.addCleanup(worker.join)
        self.addCleanup(httpd.shutdown)
        url = f"http://127.0.0.1:{httpd.server_port}"
        trusted = self.base / "trusted"
        trusted.mkdir()
        # The downloading side only has the local operator descriptor.
        (trusted / "release.json").write_bytes((self.win / "release.json").read_bytes())
        installed,count = sync(trusted,self.home,url)
        self.assertEqual(count,4)
        (installed / "files" / self.pack).unlink()
        fixed,count = sync(trusted,self.home,url)
        self.assertEqual(count,1)
        self.assertEqual(hashlib.sha256((fixed / "files" / self.pack).read_bytes()).hexdigest(),
                         json.loads((trusted / "release.json").read_text())["files"][-1]["sha256"])
        with self.assertRaises(ValueError):
            sync(self.make("windows","v2"),self.home,url)
        self.assertEqual(state(self.slot)[0],fixed)


if __name__ == "__main__":
    unittest.main()
