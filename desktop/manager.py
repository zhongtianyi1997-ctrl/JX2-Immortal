"""Local desktop package controls. No launcher activation or remote code execution."""
import contextlib
import os
from pathlib import Path
import queue
import sqlite3
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog

from audit import audit, describe
from account_panel import AccountPanel
import cloud_status
from operator_host import configure, local_service, setup
from server_directory import stage_directory
from patch import PRIVATE, inspect, installation, inventory, preview, read_config, read_release
from update import prepare, rollback, state, sync

HOME = PRIVATE / "Managed"
BG, PANEL, JADE, GOLD, PAPER, DIM = "#0b2024", "#133237", "#276c61", "#ebc993", "#faf5e7", "#b6cdcc"


def summary(path):
    info = inspect(path)
    missing = info["windowsMissing"]
    windows = ", ".join(missing) if missing else "រកឃើញឈ្មោះឯកសារទាំង ៣"
    if missing:
        windows = "ខ្វះ " + windows
    mac = "មានកញ្ចប់ត្រូវតេស្ត" if info["macAppLayout"] or info["macInstallerName"] else "រកមិនឃើញ .app / .dmg / .pkg"
    launcher = "មាន" if info["windowsLauncher"] else "មិនឃើញ"
    return (f"{path.name}   ·   {info['fileCount']:,} files   ·   {info['pakCount']:,} PAK\n"
            f"Windows Launcher   {launcher}\nWindows Client   {windows}\nmacOS Client   {mac}\n"
            "ការពិនិត្យឈ្មោះឯកសារមិនអាចបញ្ជាក់ថាចូលលេងបានទេ។")


def current_version(platform):
    folder = HOME / platform
    if not folder.is_dir():
        return "—"
    try:
        active, _ = state(folder)
        if active:
            return read_release(active)["version"]
    except (ValueError, OSError):
        return "ត្រូវពិនិត្យ"
    return "—"


class Manager:
    def __init__(self, root):
        self.root = root
        self.work = queue.Queue()
        self.busy = False
        self.server = None
        self.operator = False
        self.account_panel = None
        self.buttons = []
        self.platform = tk.StringVar(root, "windows")
        self.message = tk.StringVar(root, "ជ្រើសរើស ZIP ឬថតដំឡើង ដើម្បីពិនិត្យឯកសារលើម៉ាស៊ីន។")
        self.version = tk.StringVar(root)
        self.local = tk.StringVar(root, "Update preview   ·   បិទ")
        root.title("JX2 Immortal   •   Desktop Manager")
        root.configure(bg=BG)
        root.minsize(860, 650)
        root.geometry("920x710")
        root.protocol("WM_DELETE_WINDOW", self.close)
        body = tk.Frame(root,bg=BG,padx=28,pady=22)
        body.pack(fill="both",expand=True)
        font = "Khmer Sangam MN" if os.name != "nt" else "Leelawadee UI"

        def label(parent, text, size=13, color=PAPER, variable=None, **opts):
            return tk.Label(parent, text=text, textvariable=variable, font=(font,size),
                            fg=color, bg=parent["bg"], anchor="w", justify="left", **opts)

        def button(parent, title, action, primary=False):
            # Use a flat label for consistent contrast on both Aqua and Windows.
            item = tk.Label(parent, text=title, font=(font,13), fg=BG if primary else PAPER,
                            bg=GOLD if primary else JADE, padx=14, pady=8, cursor="hand2",
                            takefocus=1, highlightthickness=2, highlightbackground=parent["bg"],
                            highlightcolor="#fff5d7", disabledforeground="#8eabab")
            def activate(_event):
                if not self.busy:
                    action()
            for event in ("<ButtonRelease-1>", "<Return>", "<space>"):
                item.bind(event, activate)
            item.pack(side="left",padx=(0,8))
            self.buttons.append(item)
            return item

        def line():
            row = tk.Frame(body,bg=BG)
            row.pack(fill="x",pady=(4,13))
            return row

        label(body,"JX2 IMMORTAL     /     DESKTOP MANAGER",12,GOLD).pack(fill="x")
        title = tk.Frame(body,bg=BG)
        title.pack(fill="x",pady=(2,3))
        label(title,"គ្រប់គ្រងកញ្ចប់ហ្គេម",23).pack(side="left",fill="x",expand=True)
        self.cloud = button(title,"ពិនិត្យ Cloudflare API",lambda: self.run(cloud_status.summary))
        self.account_button = button(title,"គណនីឯកជន",self.accounts)
        label(body,"សម្រាប់ពិនិត្យ និងសាកល្បង Update ក្នុងម៉ាស៊ីន។ កម្មវិធីនេះមិនបើកហ្គេម ឬ Game Server ទេ។",
              13,DIM,wraplength=690).pack(fill="x",pady=(0,8))
        row = line()
        button(row,"ពិនិត្យ ZIP",self.zip_check,True)
        button(row,"ពិនិត្យថត Client",self.folder_check)
        button(row,"ពិនិត្យ Client និង Server",self.original)
        button(row,"ផ្ទៀងផ្ទាត់ Update",self.compare)
        panel = tk.Frame(body,bg=PANEL,padx=16,pady=12)
        panel.pack(fill="both",expand=True,pady=(1,8))
        label(panel,"",13,PAPER,self.message,wraplength=665).pack(fill="both",expand=True)
        label(body,"",12,GOLD,self.version,wraplength=685).pack(fill="x")
        row=line()
        for title, value in (("Windows","windows"),("macOS","macos")):
            tk.Radiobutton(row,text=title,variable=self.platform,value=value,indicatoron=True,
                           selectcolor=JADE,background=BG,foreground=PAPER,activeforeground=GOLD,
                           activebackground=BG,font=(font,13),padx=6).pack(side="left")
        button(row,"រៀបចំកញ្ចប់",self.build)
        button(row,"Update / Repair",self.apply,True)
        button(row,"ត្រឡប់កំណែមុន",self.undo)
        row=line()
        self.switch = button(row,"សាកល្បង HTTP",self.toggle)
        self.host = button(row,"បើកសេវា Update",self.operate)
        self.controls = button(row,"បញ្ជី Server សាកល្បង",self.settings)
        label(row,"",12,DIM,self.local,wraplength=320).pack(side="left",fill="x",expand=True)
        label(body,"ឯកសារដើមនៅដដែល។ ច្បាប់ចម្លងថ្មីរក្សាទុកក្នុង JX2-Desktop/Managed/។",12,DIM).pack(fill="x")
        self.refresh()
        root.after(80,self.poll)
        self.original()

    def refresh(self):
        self.version.set("Windows   "+current_version("windows")+"        •        macOS   "+current_version("macos"))

    def run(self, task):
        if self.busy:
            return
        self.busy = True
        self.message.set("កំពុងផ្ទៀងផ្ទាត់ឯកសារ…")
        for item in self.buttons:
            item.configure(state="disabled")
        def worker():
            try:
                self.work.put(task())
            except Exception as error:
                self.work.put("ការងារបានឈប់។\n"+str(error))
        threading.Thread(target=worker).start()

    def poll(self):
        try:
            result = self.work.get_nowait()
        except queue.Empty:
            pass
        else:
            self.busy = False
            for item in self.buttons:
                item.configure(state="normal")
            self.message.set(result)
            self.refresh()
            self.switch.configure(text="បិទ HTTP" if self.server and not self.operator else "សាកល្បង HTTP",
                                  state="disabled" if self.operator else "normal")
            self.host.configure(text="បិទសេវា Update" if self.operator else "បើកសេវា Update",
                                state="disabled" if self.server and not self.operator else "normal")
            self.controls.configure(state="disabled" if self.server else "normal")
            endpoint = "health" if self.operator else "manifest.json"
            self.local.set(f"http://127.0.0.1:{self.server[1].server_port}/{endpoint}" if self.server
                           else "Update preview   ·   បិទ")
        self.root.after(80,self.poll)

    def original(self):
        self.run(lambda: inventory(HOME.parent))

    def accounts(self):
        panel = self.account_panel
        if panel and panel.window.winfo_exists():
            panel.window.deiconify()
            panel.window.lift()
            return
        try:
            self.account_panel = AccountPanel(self.root, HOME.parent)
        except (OSError, ValueError, sqlite3.Error):
            self.message.set("មិនអាចបើកទិន្នន័យគណនីឯកជនក្នុង JX2-Desktop/Accounts បានទេ។")

    def compare(self):
        base = HOME.parent
        name = filedialog.askopenfilename(parent=self.root, filetypes=[("Update index","*.json")],
                                          initialdir=str(base / "Analysis"))
        if name:
            self.run(lambda: describe(audit(Path(name), *installation(base))))

    def zip_check(self):
        selected = filedialog.askopenfilename(parent=self.root,filetypes=[("ZIP","*.zip")])
        if selected:
            self.run(lambda:summary(Path(selected)))

    def folder_check(self):
        path = filedialog.askdirectory(parent=self.root,mustexist=True)
        if path:
            self.run(lambda:summary(Path(path)))

    def build(self):
        path = filedialog.askdirectory(parent=self.root,mustexist=True,title="Select folder with files/ and include.txt")
        if not path:
            return
        root, platform = Path(path), self.platform.get()
        if not (root / "include.txt").is_file() or not (root / "files").is_dir():
            self.message.set("ជ្រើសថតដែលមាន files/ និង include.txt។\nក្នុង include.txt ដាក់ឈ្មោះឯកសារដែលត្រូវចែកចាយមួយក្នុងមួយបន្ទាត់។\nកុំបញ្ចូលទិន្នន័យគណនី ឬឯកសារ Server។")
            return
        version=simpledialog.askstring("JX2 Immortal","លេខកំណែ   ·   "+platform,parent=self.root)
        if version:
            def task():
                data=prepare(root,platform,version)
                return f"បានបង្កើត release.json សម្រាប់ {platform}   ·   {len(data['files'])} files\n{root}"
            self.run(task)

    def choose_release(self):
        file = filedialog.askopenfilename(parent=self.root,title="Choose a trusted release.json",
                                          filetypes=[("Release","*.json")])
        if file and Path(file).name == "release.json":
            return Path(file).parent
        if file:
            self.message.set("សូមជ្រើសឯកសារ release.json។")

    def apply(self):
        if self.operator and self.platform.get() != "windows":
            self.message.set("សេវា Update នេះសម្រាប់ Windows។ សូមបិទសេវាមុនប្រើកញ្ចប់ Mac។")
            return
        path = self.choose_release()
        if not path:
            return
        platform=self.platform.get()
        origin=f"http://127.0.0.1:{self.server[1].server_port}" if self.server else None
        def task():
            if read_release(path)["platform"]!=platform:
                raise ValueError("សូមជ្រើសប្រព័ន្ធឱ្យត្រូវនឹង release.json។")
            folder,count=sync(path,HOME,origin)
            return f"បានផ្ទៀងផ្ទាត់ច្បាប់ចម្លង   ·   {count} files updated\n{folder / 'files'}"
        self.run(task)

    def undo(self):
        platform = self.platform.get()
        if messagebox.askyesno("JX2 Immortal","ត្រឡប់ទៅកំណែមុនសម្រាប់ "+platform+"?",parent=self.root):
            self.run(lambda:"បានត្រឡប់ទៅកំណែមុន\n"+str(rollback(HOME,platform) / "files"))

    def start_http(self, service, operator=False):
        with contextlib.ExitStack() as stack:
            server = stack.enter_context(service)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            self.server = (stack.pop_all(), server, thread)
            self.operator = operator

    def settings(self):
        if self.server:
            return
        home = HOME.parent / "Operator"
        try:
            if not (home / "settings.json").exists():
                setup(home, HOME.parent.parent)
            current = read_config(home, "settings.json")
        except (ValueError, OSError) as exc:
            self.message.set("ការងារបានឈប់។\n" + str(exc))
            return
        address = simpledialog.askstring("JX2 Immortal", "IPv4 សម្រាប់បញ្ជីសាកល្បង។ ទុកទំនេរបើមិនទាន់មាន។\n"
                                         "បើមាន IP កម្មវិធីនឹងបង្កើតបញ្ជី PAK ក្នុង Operator ដាច់ពីហ្គេមដើម។",
                                         parent=self.root, initialvalue=current.get("gameServerIPv4") or "")
        if address is None:
            return
        selected = messagebox.askyesnocancel("JX2 Immortal",
            "បើកការចែកចាយកញ្ចប់ Windows ក្នុងម៉ាស៊ីននេះ?\nត្រូវមាន Operator/WindowsRelease/release.json។",
            parent=self.root)
        if selected is None:
            return
        def task():
            ip = address.strip() or None
            configure(home, ip, selected)
            if not ip:
                return "បានបិទបញ្ជីសាកល្បងក្នុង Operator។\n" + inventory(home.parent)
            try:
                export = stage_directory(home.parent)
            except FileNotFoundError:
                return ("បានរក្សាទុក IP ក្នុង Operator។ ខ្វះឯកសារបញ្ជី Server ដើមសម្រាប់បង្កើត PAK។\n"
                        + inventory(home.parent))
            except (OSError, ValueError):
                return ("បានរក្សាទុក IP ក្នុង Operator។ មិនអាចផ្ទៀងផ្ទាត់ឬបង្កើត PAK ទាំងពីរបានទេ។\n"
                        "ហ្គេមដើមនៅដដែល។ សូមផ្ទៀងផ្ទាត់កំណែ Client និងឯកសារបញ្ជី Server។")
            return ("បានបង្កើត និងផ្ទៀងផ្ទាត់បញ្ជី JX2 Immortal ទាំងពីរ។\n"
                    f"JX2-Desktop/Operator/{export.name}/\n"
                    "ច្បាប់សាកល្បងនេះមិនបានប្ដូរ Server ពេលចុច Play ទេ។\n"
                    "មិនទាន់បានសាក Login ឬចូលផែនទីលើ Server នេះទេ។")
        self.run(task)

    def operate(self):
        if self.server:
            if self.operator:
                self.run(self.stop)
            return
        def task():
            home = HOME.parent / "Operator"
            self.start_http(local_service(home, HOME.parent.parent), operator=True)
            httpd = self.server[1]
            update = "មានកញ្ចប់" if httpd.update_ready else "គ្មានកញ្ចប់"
            listed = "បានកំណត់ IP" if httpd.server_listed else "មិនទាន់កំណត់ IP"
            return (f"Update ក្នុងម៉ាស៊ីន   ·   {update}\nបញ្ជី Server   ·   {listed}\n"
                    "សេវានេះមិនទទួល Login ឬបើកហ្គេមទេ។\nបិទសេវាមុនផ្លាស់ប្ដូរការកំណត់។")
        self.run(task)

    def stop(self):
        stack,server,thread=self.server
        server.shutdown()
        thread.join()
        stack.close()
        self.server=None
        self.operator=False
        return "បានបិទការសាកល្បង HTTP។"

    def toggle(self):
        if self.operator:
            return
        if self.server:
            self.run(self.stop)
            return
        path=self.choose_release()
        if not path:
            return
        platform=self.platform.get()
        def task():
            if read_release(path)["platform"]!=platform:
                raise ValueError("សូមជ្រើសប្រព័ន្ធឱ្យត្រូវនឹង release.json។")
            self.start_http(preview(path))
            return "HTTP កំពុងដំណើរការលើម៉ាស៊ីននេះតែប៉ុណ្ណោះ។\nចុច Update / Repair រួចជ្រើស release.json ដដែល ដើម្បីតេស្តការទាញ។"
        self.run(task)

    def close(self):
        if self.busy:
            return
        if self.server:
            self.stop()
        self.root.destroy()


if __name__ == "__main__":
    main = tk.Tk()
    Manager(main)
    main.mainloop()
