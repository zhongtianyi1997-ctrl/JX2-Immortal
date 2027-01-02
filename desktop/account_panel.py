"""Local operator controls. No game credentials, browser, or external requests."""
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from time import localtime, strftime
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

from accounts import Accounts

ACTIONS = {
    'created':'បង្កើតគណនី', 'login':'ចូលប្រើ', 'reset':'ប្ដូរពាក្យសម្ងាត់',
    'revoke':'ដកសិទ្ធិចូល', 'enable':'បើកគណនី', 'disable':'ផ្អាកគណនី',
    'throttled':'ផ្អាកការសាកចូល ៦០ វិនាទី'
}


def test_login(root, name, password):
    """Use the real private service, verify the issued identity, then revoke the test session."""
    with subprocess.Popen([sys.executable, "-I", "-B", str(Path(__file__).with_name("accounts.py")), "--pipe"],
                          cwd=root, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as proc:
        def call(**data):
            proc.stdin.write(json.dumps(data).encode('ascii') + b'\n')
            proc.stdin.flush()
            return json.loads(proc.stdout.readline(4097))
        try:
            result = call(op="login", name=name, password=password)
            if result.get("ok") is not True:
                return False
            token = result["token"]
            checked = call(op="validate", token=token)
            call(op="logout", token=token)
            revoked = call(op="validate", token=token)
            return (checked.get("ok") is True and checked["id"] == result["id"]
                    and checked["name"] == name and revoked.get("ok") is False)
        finally:
            proc.stdin.close()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()


class AccountPanel:
    def __init__(self, parent, private):
        self.store = Accounts(private)
        window = self.window = tk.Toplevel(parent)
        window.title("JX2 Immortal   •   គណនីឯកជន")
        window.transient(parent)
        window.minsize(700,450)
        window.geometry("780x530")
        window.configure(bg="#0b2024")
        body = tk.Frame(window, bg="#0b2024", padx=22, pady=18)
        body.pack(fill="both", expand=True)
        face = "Leelawadee UI" if os.name=="nt" else "Khmer Sangam MN"
        self.font = (face,13)
        self.notice = tk.StringVar(window, "ចុច «បង្កើតគណនី» ដើម្បីបង្កើតគណនីសាកល្បងថ្មី។")

        def label(text, color, size=13, variable=None):
            tk.Label(body,text=text,fg=color,bg="#0b2024",font=(face,size),anchor="w",
                     justify="left",wraplength=650,textvariable=variable).pack(fill="x",pady=3)

        label("JX2 IMMORTAL    /    គណនីឯកជនក្នុងម៉ាស៊ីន", "#ebc993",16)
        label("គណនីទាំងនេះមិនទាន់ចូលលេង JX2 បានទេ។ ប្រើពាក្យសម្ងាត់ថ្មី ហើយកុំបញ្ចូលព័ត៌មានគណនី JX2 Return។",
              "#faf5e7")
        tools = tk.Frame(body,bg=body["bg"])
        tools.pack(fill="x",pady=(8,10))

        def button(title,action):
            control = tk.Button(tools,text=title,font=self.font,command=lambda: self.run(action))
            control.pack(side="left",padx=(0,5))
            return control

        self.create_button=button("បង្កើតគណនី","create")
        self.login_button=button("សាក Login","login")
        self.toggle_button=button("ផ្អាក / បើក","toggle")
        button("ប្ដូរពាក្យសម្ងាត់","reset")
        button("បញ្ចប់ Session","revoke")
        tabs = ttk.Notebook(body)
        tabs.pack(fill="both", expand=True)
        style=ttk.Style(window)
        style.configure("Private.Treeview",rowheight=32,font=self.font)
        style.configure("Private.Treeview.Heading",font=self.font)
        def table(title, headings):
            frame=ttk.Frame(tabs)
            tabs.add(frame,text=title)
            tree=ttk.Treeview(frame,columns=('a','b','c'),show="headings",selectmode='browse',
                              style="Private.Treeview",height=7)
            for col, title in zip(tree['columns'],headings):
                tree.heading(col,text=title)
                tree.column(col,width=170,minwidth=80,anchor="center")
            bar=ttk.Scrollbar(frame,orient="vertical",command=tree.yview)
            tree.configure(yscrollcommand=bar.set)
            bar.pack(side="right",fill="y")
            tree.pack(fill="both",expand=True)
            return tree
        self.people=table("Players",("Game ID","ស្ថានភាព","ថ្ងៃបង្កើត"))
        self.log=table("History",("Game ID","សកម្មភាព","ពេលវេលា"))
        self.tabs=tabs
        label("", "#ebc993", variable=self.notice)
        self.refresh()

    def refresh(self, selected=None):
        def when(timestamp):
            return strftime("%Y-%m-%d %H:%M",localtime(timestamp))
        for table in (self.people,self.log):
            table.delete(*table.get_children())
        self.rows={p["id"]:p for p in self.store.players()}
        for key,p in self.rows.items():
            self.people.insert("", "end", iid=key, values=(
                p["name"], "ផ្អាក" if p["disabled"] else "បើក", when(p["created"])))
        for e in self.store.history():
            self.log.insert("", "end", values=(e["name"], ACTIONS.get(e["action"],"—"),when(e["occurred"])))
        if selected in self.rows:
            self.people.selection_set(selected)
            self.people.see(selected)

    def ask(self, prompt, hidden=False):
        return simpledialog.askstring("JX2 Immortal", prompt, parent=self.window, show="*" if hidden else "")

    def run(self,action):
        try:
            self.perform(action)
        except ValueError as exc:
            self.notice.set({"name":"Game ID ត្រូវចាប់ផ្ដើមដោយអក្សរឡាតាំង ប្រវែង ៣–២០ តួ។ ប្រើអក្សរ លេខ ឬ _។",
                             "password":"ប្រើពាក្យសម្ងាត់ថ្មីប្រវែង ១២–១២៨ តួ។",
                             "duplicate":"មាន Game ID នេះរួចហើយ។"}.get(str(exc),"មិនអាចបញ្ចប់សកម្មភាពបានទេ។"))
        except (OSError, sqlite3.Error, subprocess.SubprocessError):
            self.notice.set("មិនអាចភ្ជាប់សេវាគណនីក្នុងម៉ាស៊ីនបានទេ។")

    def perform(self,action):
        selected=self.people.selection()
        if action=="create":
            name=self.ask("Game ID ថ្មី   ·   3–20   ·   A–Z, a–z, 0–9, _")
            if name is None:
                return
            name=name.strip()
        elif not selected or self.tabs.index("current")!=0:
            self.notice.set("ជ្រើសគណនីមួយក្នុង Players ជាមុនសិន។")
            return
        else:
            key=selected[0]
            p=self.rows[key]
            name=p["name"]
            if action=="toggle":
                action="enable" if p["disabled"] else "disable"
        if action in ("create","reset","login"):
            pwd=self.ask(name+"   ·   ពាក្យសម្ងាត់ឯកជន ១២–១២៨ តួ",True)
            if pwd is None:
                return
            if action=="login":
                ok=test_login(self.store.root,name,pwd)
                self.notice.set("Login ក្នុងសេវាគណនីឯកជនបានជោគជ័យ។ បានបិទ Session សាកល្បង។" if ok else
                                "Login មិនបានជោគជ័យ។ ពិនិត្យពាក្យសម្ងាត់ និងស្ថានភាពគណនី។")
                self.refresh(key)
                return
            confirm=self.ask(name+"   ·   បញ្ចូលពាក្យសម្ងាត់ថ្មីម្ដងទៀត", True)
            if confirm is None:
                return
            if confirm!=pwd:
                self.notice.set("ពាក្យសម្ងាត់មិនដូចគ្នា។")
                return
        if action=="create":
            key=self.store.create(name,pwd)
            action="created"
        else:
            if not messagebox.askyesno("JX2 Immortal",f"{ACTIONS[action]}   ·   {name}?\nSession ទាំងអស់នៃគណនីនេះនឹងត្រូវបញ្ចប់។",
                                       parent=self.window):
                return
            self.store.manage(key,action,pwd if action=="reset" else None)
        self.tabs.select(0)
        self.refresh(key)
        self.notice.set(f"{name}   ·   {ACTIONS[action]} រួចរាល់។")
