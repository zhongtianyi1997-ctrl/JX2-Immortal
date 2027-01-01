"""Exercise the real Tk event loop, replacing only the native file pickers."""
import tempfile
import time
import tkinter as tk
import zipfile
from pathlib import Path
from unittest.mock import patch

import manager
from update import state


def smoke(folder):
    manager.HOME = folder / "managed"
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
        print("Tk", tk.TkVersion, "window", root.winfo_reqwidth(), root.winfo_reqheight(), flush=True)
        archive = folder / "launcher.zip"
        with zipfile.ZipFile(archive, "w") as z:
            z.writestr("demo/jx2game.exe", "sample data only")
        with patch.object(manager.filedialog, "askopenfilename", return_value=str(archive)):
            app.zip_check()
            finish()
            assert "bin/so2game.exe" in app.message.get()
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
        print("Verified Tk window, package scan, prepare, preview, HTTP delivery, repair, rollback and shutdown.")
    finally:
        if app.server:
            app.stop()
        root.destroy()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as target:
        smoke(Path(target))

