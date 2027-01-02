"""Private client inventory and directory tests. No external network or game data."""
import configparser
import errno
import hashlib
import http.client
import json
import os
from pathlib import Path
import struct
import tempfile
import threading
import unittest
from unittest.mock import patch as mock_patch

from audit import audit, describe
from operator_host import DEFAULT, configure, server_list, setup
from patch import REQUIRED, installation, inventory, preview
from server_directory import PATHS, encode, read_pair, stage_directory, unpack
from update import prepare, sync


def record(name, contents):
    return dict(path=name, size=len(contents), sha256=hashlib.sha256(contents).hexdigest())


class OperatorTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.project = Path(temp.name)
        self.home = self.project / "JX2-Desktop" / "Operator"
        self.client = self.home.parent / "Client"
        self.client.mkdir(parents=True)
        self.original = self.project / "launcher.json"
        self.original.write_text(json.dumps({"clientCount": 2, "manifestUrl": "https://example.invalid",
                                             "unrelated": "not for release"}))
        self.index = self.project / "index.json"
        self.data = {
            "version": "v2", "launcherVersion": "1.2.3",
            "baseUrl": "https://example.invalid",
            "files": [dict(record("demo.bin", b"abcd"), parts=[
                record("piece0", b"ab"), record("piece1", b"cd")]),
                record("absent.bin", b"not present")],
            "launcherFiles": [record("launcher.bin", b"new")],
        }

    def directory_fixture(self, root):
        body = (b"[List]\r\nRegionCount=1\r\n[Region_0]\r\n0_Address=192.0.2.19\r\n"
                b"[TopServers]\r\n0_Server=0,0\r\n")
        size = len(body)
        data = (struct.pack("<4sIII16x", b"EOPI", 2, 32 + 2*size, 32) + body + body +
                struct.pack("<8I", 21, 32, size, size, 34, 32 + size, size, size))
        for name in PATHS:
            dest = root / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
        self.assertEqual(encode(*unpack(data)), data)
        return data

    def test_staged_lists_match_local_api_without_changing_client(self):
        setup(self.home, self.project)
        for client in (self.client, self.project, self.home.parent / "Mac/Prefix/drive_c/JX2Immortal/Launcher"):
            with self.subTest(path=client.name):
                original = self.directory_fixture(client)
                for name in REQUIRED:
                    (client / name).write_bytes(b"fixture")
                configure(self.home, "192.168.1.7", False)
                folder = stage_directory(self.home.parent)
                self.assertEqual(folder.parent, self.home)
                ids, result = read_pair(folder)
                self.assertEqual(ids, (21, 34))
                self.assertEqual(result.decode("ascii"), server_list("192.168.1.7")["ini"])
                self.assertNotIn(b"192.0.2.19", result)
                for name in PATHS:
                    self.assertEqual((client / name).read_bytes(), original)
                    self.assertEqual((folder / name).read_bytes().count(b"192.168.1.7"), 2)
                configure(self.home, "10.0.0.14", False)
                later = stage_directory(self.home.parent)
                self.assertNotEqual(folder, later)
                self.assertEqual(read_pair(folder), (ids, result))
                self.assertIn(b"10.0.0.14", read_pair(later)[1])
                for name in PATHS:
                    (client / name).unlink()

    def test_directory_rejects_malformed_tables_and_inconsistent_copies(self):
        setup(self.home, self.project)
        data = self.directory_fixture(self.client)
        with self.assertRaises(ValueError):
            stage_directory(self.home.parent)
        configure(self.home, "192.168.1.7", False)
        for offset in [0, 4, 8, 12, 18, 33, -28, -24, -4]:
            changed = bytearray(data)
            changed[offset] ^= 1
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                unpack(changed)
        for invalid in (b"", data[:-1], data + b"extra", bytes(65537),
                        data.replace(b"[List]", b"ignore"), data[:-16] + data[-32:-28] + data[-12:]):
            with self.assertRaises(ValueError):
                unpack(invalid)
        (self.client / PATHS[1]).write_bytes(data.replace(b".19", b".20"))
        with self.assertRaises(ValueError):
            stage_directory(self.home.parent)
        self.assertFalse(list(self.home.glob("directory-*")))

    def test_failed_directory_export_is_removed(self):
        setup(self.home, self.project)
        self.directory_fixture(self.client)
        configure(self.home, "192.168.1.7", False)
        with mock_patch("server_directory.encode", return_value=b"truncated"), self.assertRaises(ValueError):
            stage_directory(self.home.parent)
        self.assertFalse(list(self.home.glob("directory-*")))

    def test_split_files_missing_and_changed_without_fetch(self):
        self.index.write_text(json.dumps(self.data))
        (self.client / "demo.bin").write_bytes(b"abcd")
        (self.project / "launcher.bin").write_bytes(b"old")
        result = audit(self.index, self.client, self.project)
        self.assertEqual(result["client"]["bytes"], 15)
        self.assertEqual(result["client"]["matched"], 1)
        self.assertEqual(result["client"]["missing"], ["absent.bin"])
        self.assertEqual(result["client"]["parts"], 2)
        self.assertEqual(result["launcher"]["different"], ["launcher.bin"])
        self.assertNotIn("example.invalid", json.dumps(result))

    def test_wine_client_in_launcher_or_separate_folder(self):
        private = self.home.parent
        self.assertEqual(installation(private), (self.client, self.project))
        base = private / "Mac/Prefix/drive_c/JX2Immortal"
        for folder in (base / "Client", base / "Launcher"):
            (folder / "bin").mkdir(parents=True)
            for name in REQUIRED:
                (folder / name).write_bytes(b"fixture")
            self.assertEqual(installation(private), (folder, base / "Launcher"))

    def test_bad_split_size_and_unsafe_names(self):
        row = self.data["files"][0]
        for key, value in (("size", 5), ("path", "../other"), ("path", "ABSENT.bin")):
            original = row[key]
            row[key] = value
            self.index.write_text(json.dumps(self.data))
            with self.assertRaises(ValueError):
                audit(self.index, self.client, self.project)
            row[key] = original

    def test_wine_profile_and_local_server_list_are_separate(self):
        private = self.home.parent
        launcher = private / "Mac/Prefix/drive_c/JX2Immortal/Launcher"
        (launcher / "bin").mkdir(parents=True)
        for name in REQUIRED:
            (launcher / name).write_bytes(b"fixture")
        config = launcher / "launcher.json"
        profile = {"manifestUrl": "https://cdn.jx2return.com/manifest.json",
                   "clientApiOrigin": "https://api.jx2return.com"}
        config.write_text(json.dumps(profile), encoding="utf-8-sig")
        before = config.read_bytes()
        setup(self.home, self.project)
        configure(self.home, "192.168.1.7", False)
        self.assertTrue(setup(self.home, self.project)[1]["ok"])
        self.assertEqual(inventory(private).count("JX2 Return"), 2)
        with self.assertRaises(ValueError):
            setup(launcher, self.project)
        self.assertFalse((launcher / "settings.json").exists())
        self.assertEqual(config.read_bytes(), before)

        # A matching update address says nothing about the API or game login.
        staged = json.loads((self.home / "launcher.json").read_text())
        config.write_text(json.dumps(dict(profile, manifestUrl=staged["manifestUrl"])))
        result = inventory(private)
        self.assertEqual(result.count("JX2 Return"), 1)
        self.assertEqual(result.count("Operator"), 1)
        self.assertNotIn("192.168.1.7", result)

    def test_inventory_does_not_disclose_urls_or_assume_missing_values_match(self):
        self.original.write_text(json.dumps({"clientApiOrigin": "https://secret.example/?key=private"}))
        result = inventory(self.home.parent)
        self.assertNotIn("secret.example", result)
        self.assertNotIn("key=private", result)
        self.assertNotIn("Operator", result)
        self.original.write_text("broken")
        self.assertNotIn("Operator", inventory(self.home.parent))
        self.assertFalse(self.home.exists())

    def test_changed_server_list_is_explained_and_still_counted(self):
        name = "bin/data/serverlist_override.pak"
        path = self.client / name
        path.parent.mkdir(parents=True)
        path.write_bytes(b"changed")
        self.data["files"] = [record(name, b"default")]
        self.index.write_text(json.dumps(self.data))
        result = audit(self.index, self.client, self.project)
        self.assertEqual(result["client"]["different"], [name])
        self.assertEqual(result["client"]["matched"], 0)
        self.assertIn("serverlist_override.pak", describe(result))
        self.assertEqual(path.read_bytes(), b"changed")
        path.write_bytes(b"default")
        self.assertNotIn("serverlist_override.pak", describe(audit(self.index, self.client, self.project)))

    def test_operator_can_regenerate_without_touching_original(self):
        original = self.original.read_bytes()
        port, info, release = setup(self.home, self.project)
        self.assertIsNone(release)
        self.assertFalse(info["ok"])
        config = json.loads((self.home / "launcher.json").read_text())
        self.assertEqual(config["clientCount"], 2)
        self.assertNotIn("unrelated", config)
        self.assertEqual(config["manifestUrl"], f"http://127.0.0.1:{port}/manifest.json")
        self.assertEqual(config["clientApiOrigin"], f"http://127.0.0.1:{port}")
        with self.assertRaises(ValueError):
            setup(self.project, self.project)
        settings = self.home / "settings.json"
        settings.write_text(json.dumps(dict(DEFAULT, port=18763, gameServerIPv4="192.168.1.7")))
        self.assertEqual(setup(self.home, self.project)[0], 18763)
        self.assertEqual(self.original.read_bytes(), original)

    def test_reject_unsafe_address_or_release(self):
        for address in ["invalid", "192.168.0.1\r\nx=x", "0.0.0.0", "224.0.0.1", "127.0.0.1", True]:
            with self.assertRaises(ValueError):
                server_list(address)
        setup(self.home, self.project)
        settings = self.home / "settings.json"
        settings.write_text(json.dumps(dict(DEFAULT, useWindowsRelease=True)))
        with self.assertRaises(FileNotFoundError):
            setup(self.home, self.project)
        folder = self.home / "WindowsRelease"
        (folder / "files").mkdir(parents=True)
        (folder / "files" / "Test.pkg").write_bytes(b"fixture")
        (folder / "include.txt").write_text("Test.pkg")
        prepare(folder, "macos", "v1")
        with self.assertRaises(ValueError):
            setup(self.home, self.project)

    def test_bad_settings_are_not_saved(self):
        setup(self.home, self.project)
        configure(self.home, "192.168.1.7", False)
        settings = self.home / "settings.json"
        saved = settings.read_bytes()
        with self.assertRaises(ValueError):
            configure(self.home, "not an ip", False)
        with self.assertRaises(FileNotFoundError):
            configure(self.home, None, True)
        self.assertEqual(saved, settings.read_bytes())
        configure(self.home, None, False)
        self.assertFalse(setup(self.home, self.project)[1]["ok"])

    def start(self):
        _, data, release = setup(self.home, self.project)
        try:
            host = self.enterContext(preview(release, directory=data))
        except OSError as error:
            if error.errno not in (errno.EACCES,errno.EPERM) or os.environ.get("CI"):
                raise
            self.skipTest("loopback not permitted in this local environment")
        worker = threading.Thread(target=host.serve_forever, daemon=True)
        worker.start()
        self.addCleanup(worker.join)
        self.addCleanup(host.shutdown)
        self.port = host.server_port

    def get(self, path, status):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            conn.request("GET", path)
            response = conn.getresponse()
            self.assertEqual(response.status, status)
            result = response.read()
            return json.loads(result) if status != 404 else None
        finally:
            conn.close()

    def test_empty_operator_does_not_advertise_a_game(self):
        self.start()
        self.assertFalse(self.get("/health",200)["updateReady"])
        self.assertFalse(self.get("/api/client/server-list",503)["ok"])
        self.assertEqual(self.get("/manifest.json",503)["error"],"no_client_release")
        for path in ("/settings.json", "/launcher.json", "/files/launcher.json", "/api/login"):
            self.get(path,404)

    def test_operator_serves_only_the_selected_distribution(self):
        root = self.home / "WindowsRelease"
        for item in REQUIRED:
            target = root / "files" / item
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(b"test text only")
        (root / "include.txt").write_text("\n".join(REQUIRED))
        prepare(root, "windows", "v1")
        (self.home / "settings.json").write_text(json.dumps(dict(
            DEFAULT, useWindowsRelease=True, gameServerIPv4="192.168.1.7")))
        self.start()
        status = self.get("/health",200)
        self.assertTrue(status["serverListed"] and status["updateReady"])
        self.assertFalse(status["gameLoginVerified"])
        data = self.get("/api/client/server-list?t=1", 200)
        self.directory_fixture(self.client)
        folder = stage_directory(self.home.parent)
        self.assertEqual(read_pair(folder)[1].decode("ascii"), data["ini"])
        self.get("/" + folder.name + "/" + PATHS[0], 404)
        ini = configparser.ConfigParser()
        ini.read_string(data["ini"])
        self.assertEqual(ini["Region_0"]["0_Title"], "JX2 Immortal")
        self.assertEqual(ini["Region_0"]["0_Address"], "192.168.1.7")
        origin = f"http://127.0.0.1:{self.port}"
        self.assertEqual(self.get("/manifest.json",200)["baseUrl"], origin+"/files/")
        self.assertEqual(sync(root,self.home.parent/"Managed",origin)[1], len(REQUIRED))
