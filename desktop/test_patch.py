"""Synthetic contents only. No launcher, game files, or server credentials are used."""
import errno
import hashlib
import http.client
import json
import os
from pathlib import Path
import tempfile
import threading
import unittest
import zipfile
from unittest.mock import patch as mock_patch

from patch import LoopbackServer, REQUIRED, byte_range, inspect, preview, stage


class DesktopTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.source = Path(directory.name) / "input"
        self.target = Path(directory.name) / "output"
        self.source.mkdir()
        self.payloads = {name: ("test-only " + name).encode() for name in REQUIRED}
        self.payloads["data/Demo Pack.pak"] = b"0123456789"
        self.build("windows")

    def build(self, platform):
        self.records = []
        for name, data in self.payloads.items():
            source = self.source / "files" / name
            source.parent.mkdir(parents=True, exist_ok=True)
            source.write_bytes(data)
            self.records.append(dict(path=name, sha256=hashlib.sha256(data).hexdigest(), size=len(data)))
        self.write_manifest(platform)

    def write_manifest(self, platform="windows"):
        (self.source / "release.json").write_text(json.dumps(
            dict(version="1.0-test", platform=platform, files=self.records, private="DO NOT SEND")), encoding="utf-8")

    def test_zip_does_not_merge_incomplete_installs(self):
        path = self.source / "launcher.zip"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("A/jx2game.exe",b"launcher")
            for i,name in enumerate(REQUIRED):
                archive.writestr(("A/" if i else "B/")+name,b"test only")
        result = inspect(path)
        self.assertTrue(result["windowsLauncher"])
        self.assertEqual(result["windowsMissing"], [REQUIRED[0]])
        self.assertFalse(result["macAppLayout"])
        self.assertEqual(inspect(self.source / "files")["windowsMissing"], [])

    def test_reject_launcher_only(self):
        self.payloads = {"jx2game.exe":b"fixture"}
        self.build("windows")
        with self.assertRaisesRegex(ValueError,"incomplete"):
            stage(self.source,self.target)

    def test_macos_requires_its_own_package(self):
        self.write_manifest("macos")
        with self.assertRaisesRegex(ValueError,"macOS"):
            stage(self.source,self.target)
        self.payloads = {"Demo.pkg": b"synthetic, never run"}
        self.build("macos")
        self.assertTrue(inspect(self.source / "files")["macInstallerName"])
        release = stage(self.source,self.target)
        self.assertEqual(release["platform"], "macos")
        self.assertEqual(list(self.target.iterdir()),[self.target / "Demo.pkg"])

    def test_modified_file_refused(self):
        (self.source / "files/data/Demo Pack.pak").write_bytes(b"9876543210")
        with self.assertRaisesRegex(ValueError,"verification failed"):
            stage(self.source,self.target)

    def test_missing_and_unsafe_files_refused(self):
        for name in ("../secret", "/absolute", "C:\\private", ".env", "files/.hidden", "users.db",
                     "bin/GameServer/config", "data//asset", "bin/JXBI.EXE", "private.pem", "NUL.txt"):
            self.records[-1]["path"]=name
            self.write_manifest()
            with self.subTest(name=name), self.assertRaises(ValueError):
                stage(self.source,self.target)
        self.build("windows")
        (self.source / "files" / REQUIRED[0]).unlink()
        with self.assertRaises(FileNotFoundError):
            stage(self.source,self.target)

    def test_no_links(self):
        file = self.source / "files" / REQUIRED[0]
        os.link(file,self.source / "another-name")
        with self.assertRaisesRegex(ValueError,"type mismatch"):
            stage(self.source,self.target)

    def test_only_allowlisted_snapshot(self):
        excluded = self.source / "files"/ "not-announced.txt"
        excluded.write_text("private")
        manifest = stage(self.source,self.target)
        self.assertNotIn("private",manifest)
        self.assertFalse((self.target / "not-announced.txt").exists())
        for row in manifest["files"]:
            self.assertEqual((self.target / row["path"]).read_bytes(), self.payloads[row["path"]])

    def test_resume(self):
        for header, expected in [(None,(0,10)),("bytes=4-",(4,10)),("bytes=1-3",(1,4)),
                                 ("bytes=-4",(6,10)),("bytes=2-14",(2,10))]:
            self.assertEqual(byte_range(header,10),expected)
        for header in ("bytes=10-","bytes=-","bytes=1-0","bytes=0-1,5-6","bytes=-0"):
            with self.assertRaises(ValueError):
                byte_range(header,10)

    def test_preview_binding_does_not_resolve_hostnames(self):
        address = ("127.0.0.1", 18321)
        with LoopbackServer(address, None, bind_and_activate=False) as server:
            with mock_patch("socketserver.TCPServer.server_bind") as bind, \
                    mock_patch("socket.getfqdn", side_effect=AssertionError("unexpected DNS query")):
                server.server_bind()
                bind.assert_called_once_with(server)
                self.assertEqual((server.server_name, server.server_port), address)

    def test_actual_local_http_update_and_resume(self):
        try:
            with mock_patch("socket.getfqdn", side_effect=AssertionError("unexpected DNS query")):
                server = self.enterContext(preview(self.source))
        except OSError as e:
            if e.errno not in (errno.EPERM,errno.EACCES) or os.environ.get("CI"):
                raise
            self.skipTest("loopback not permitted in this local environment")
        worker = threading.Thread(target=server.serve_forever,daemon=True)
        worker.start()
        self.addCleanup(worker.join)
        self.addCleanup(server.shutdown)
        def get(path,status=200,method="GET",**headers):
            client = http.client.HTTPConnection("127.0.0.1",server.server_port,timeout=4)
            try:
                client.request(method,path,headers=headers)
                response=client.getresponse()
                self.assertEqual(response.status,status)
                return response.read(), response.headers
            finally:
                client.close()

        result=json.loads(get("/manifest.json?t=1")[0])
        self.assertEqual(result["baseUrl"],f"http://127.0.0.1:{server.server_port}/files/")
        self.assertEqual(result["files"],self.records)
        path="/files/data/Demo%20Pack.pak"
        (self.source / "files/data/Demo Pack.pak").write_bytes(b"changed")
        first,headers=get(path,206,Range="bytes=0-3")
        self.assertEqual(headers["Content-Range"], "bytes 0-3/10")
        rest=get(path,206,Range="bytes=4-")[0]
        self.assertEqual(hashlib.sha256(first+rest).hexdigest(),self.records[-1]["sha256"])
        self.assertEqual(get(path)[0],first+rest)
        self.assertEqual(get(path,method="HEAD")[0],b"")
        get(path,416,Range="bytes=11-")
        get("/manifest.json",400,Host="example.invalid")
        for hidden in ("/release.json","/files/%2e%2e/release.json","/api/client/server-list","/files/.env"):
            get(hidden,404)


if __name__ == "__main__":
    unittest.main()
