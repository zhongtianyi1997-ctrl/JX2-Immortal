"""Exercise the real Tk event loop, replacing only the native file pickers."""
import hashlib
import json
import secrets
import tempfile
import time
import tkinter as tk
import zipfile
from pathlib import Path
from unittest.mock import patch

import manager
from server_directory import PATHS, encode, read_pair
from operator_host import server_list
from update import state


def smoke(folder):
    manager.HOME = folder / "JX2-Desktop" / "Managed"
    root = tk.Tk()
    root.withdraw()
    app = manager.Manager(root)
    root.update_idletasks()

    def finish():
        end = time.monotonic() + 20
        while app.busy and time.monotonic() < end:
            root.update()
            time.sleep(0.02)
        assert not app.busy, "manager task did not complete"
        assert not app.message.get().startswith("ការងារបានឈប់"), app.message.get()
        root.update_idletasks()

    try:
        finish()
        assert "Game Server" in app.message.get()
        assert "launcher.json" in app.message.get()
        # Tk discards synthetic mouse events for withdrawn widgets.
        root.deiconify()
        root.update()
        assert app.cloud.winfo_viewable(), "Cloudflare status button is hidden"
        with patch.object(manager.cloud_status, "summary", return_value="Cloudflare API check") as check:
            app.cloud.event_generate("<ButtonRelease-1>", x=5, y=5)
            finish()
            check.assert_called_once_with()
            assert app.message.get() == "Cloudflare API check"
        app.account_button.event_generate("<ButtonRelease-1>", x=5, y=5)
        root.update()
        panel = app.account_panel
        assert panel.window.winfo_viewable() and panel.store.root == manager.HOME.parent
        password = secrets.token_urlsafe(24)
        with patch.object(panel, "ask", side_effect=["TestLocal", password, password, password]):
            panel.create_button.invoke()
            panel.login_button.invoke()
        assert "Session" in panel.notice.get() and len(panel.rows) == 1
        with patch.object(panel, "ask", side_effect=["តារា", password]):
            panel.character_button.invoke()
        root.update()
        assert len(panel.roster) == 1 and panel.tabs.index("current")==1
        character = panel.characters.selection()[0]
        panel.window.destroy()
        app.accounts()
        root.update()
        panel=app.account_panel
        assert panel.roster[character]["display"] == "តារា"
        panel.tabs.select(1)
        panel.characters.selection_set(character)
        root.update()
        with patch.object(panel, "ask", return_value=password):
            panel.login_button.invoke()
        assert "តារា" in panel.notice.get() and "Session" in panel.notice.get()
        panel.host_button.invoke()
        assert panel.host.server and "127.0.0.1" in panel.status.get()
        with patch.object(panel, "ask", return_value=password):
            panel.login_button.invoke()
            assert panel.active and panel.active["character"] == character
            old_lease = panel.active["lease"]
            panel.leave_button.invoke()
            assert not panel.active and not panel.host.call("session", op="heartbeat", lease=old_lease)["ok"]
            panel.characters.selection_set(character)
            panel.login_button.invoke()
            assert panel.active
        panel.tabs.select(0)
        root.update()
        print("Verified private character creation, restart, authenticated selection and logout.")
        with patch.object(manager.messagebox, "askyesno", return_value=True):
            panel.toggle_button.invoke()
            assert panel.store.players()[0]["disabled"]
            assert not panel.active and panel.timer is None
            panel.toggle_button.invoke()
            assert not panel.store.players()[0]["disabled"]
        panel.host_button.invoke()
        assert not panel.host.server
        panel.window.destroy()
        print("Verified private player creation, service login, logout and account suspension.")
        root.withdraw()
        print("Tk", tk.TkVersion, "window", root.winfo_reqwidth(), root.winfo_reqheight(), flush=True)
        archive = folder / "launcher.zip"
        with zipfile.ZipFile(archive, "w") as z:
            z.writestr("demo/jx2game.exe", "sample data only")
        with patch.object(manager.filedialog, "askopenfilename", return_value=str(archive)):
            app.zip_check()
            finish()
            assert "bin/so2game.exe" in app.message.get()
        index = folder / "index.json"
        index.write_text(json.dumps({
            "version": "test-abc", "launcherVersion": "v2",
            "files": [{"path": "bin/demo", "size": 1, "sha256": hashlib.sha256(b"x").hexdigest()}],
        }))
        with patch.object(manager.filedialog, "askopenfilename", return_value=str(index)):
            app.compare()
            finish()
            assert "test-abc" in app.message.get() and "0/1" in app.message.get()
        with patch.object(manager.simpledialog, "askstring", return_value="192.168.1.7"), \
                patch.object(manager.messagebox, "askyesnocancel", return_value=False):
            app.settings()
            finish()
            assert "Operator" in app.message.get() and "launcher.json" in app.message.get()
            client = manager.HOME.parent / "Client"
            sample = encode((101, 102), server_list("192.168.1.11")["ini"].encode("ascii"))
            for name in PATHS:
                (client / name).parent.mkdir(parents=True, exist_ok=True)
                (client / name).write_bytes(sample)
            app.settings()
            finish()
            exports = list((manager.HOME.parent / "Operator").glob("directory-*"))
            assert len(exports) == 1 and exports[0].name in app.message.get()
            assert read_pair(exports[0])[1].decode("ascii") == server_list("192.168.1.7")["ini"]
            assert all((client / name).read_bytes() == sample for name in PATHS)
        app.operate()
        finish()
        assert app.operator and app.local.get().endswith("/health")
        assert app.server[1].server_listed and not app.server[1].update_ready
        assert (manager.HOME.parent / "Operator" / "launcher.json").is_file()
        app.operate()
        finish()
        assert not app.operator and not app.server
        app.platform.set("macos")
        for version in ("v1","v2"):
            source = folder / version
            (source / "files").mkdir(parents=True)
            (source / "include.txt").write_text("Sample.pkg\n")
            (source / "files" / "Sample.pkg").write_text("fixture "+version)
            with patch.object(manager.filedialog,"askdirectory",return_value=str(source)), \
                    patch.object(manager.simpledialog,"askstring",return_value=version):
                app.build()
                finish()
            with patch.object(manager.filedialog,"askopenfilename",return_value=str(source / "release.json")):
                app.toggle()
                finish()
                assert "127.0.0.1:" in app.local.get()
                app.apply()
                finish()
                assert manager.current_version("macos") == version
                current,_ = state(manager.HOME / "macos")
                destination = current / "files" / "Sample.pkg"
                assert destination.read_text() == "fixture "+version
                destination.unlink()
                app.apply()
                finish()
                restored,_ = state(manager.HOME / "macos")
                assert (restored / "files" / "Sample.pkg").read_text() == "fixture "+version
                app.toggle()
                finish()
                assert app.server is None
        with patch.object(manager.messagebox,"askyesno",return_value=True):
            app.undo()
            finish()
            assert manager.current_version("macos") == "v1"
        print("Verified Tk window, update audit, operator service, package scan, prepare, preview, HTTP delivery, repair, rollback and shutdown.")
    finally:
        if app.server:
            app.stop()
        root.destroy()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as target:
        smoke(Path(target))

