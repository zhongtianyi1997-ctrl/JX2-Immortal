"""Local operator controls. No game credentials, browser, or external requests."""
import contextlib
import http.client
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from time import localtime, strftime
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

from accounts import Accounts, character_name, operator_root
from private_host import PrivateHost, login_character

ACTIONS = {
    'created':'បង្កើតគណនី', 'login':'ចូលប្រើ', 'reset':'ប្ដូរពាក្យសម្ងាត់',
    'revoke':'ដកសិទ្ធិចូល', 'enable':'បើកគណនី', 'disable':'ផ្អាកគណនី',
    'throttled':'ផ្អាកការសាកចូល ៦០ វិនាទី',
    'character-created':'បង្កើតតួអង្គ', 'character-selected':'ជ្រើសតួអង្គ',
    'session-started':'បើកវគ្គឯកជន', 'session-ended':'បញ្ចប់វគ្គឯកជន'
}


def test_login(root, name, password, *, display=None, character=None):
    """Use one short local session. Never leave a test selection active."""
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
            try:
                checked = call(op="validate", token=token)
                if not (checked.get("ok") and checked["id"] == result["id"] and checked["name"] == name):
                    return False
                if display is not None:
                    entry = call(op="character.create", token=token, display=display)
                    if not entry.get("ok"):
                        raise ValueError("character-create")
                    character = entry["character"]
                if character is not None:
                    choice = call(op="character.select", token=token, character=character)
                    if not choice.get("ok") or choice["character"] != character:
                        raise ValueError("character-select")
            finally:
                call(op="logout", token=token)
            if call(op="validate", token=token).get("ok") is not False:
                return False
            return character or True
        finally:
            proc.stdin.close()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()


class AccountPanel:
    def __init__(self, parent, private):
        self.store = Accounts(operator_root(private))
        self.host = PrivateHost(self.store)
        self.active = None
        self.timer = None
        window = self.window = tk.Toplevel(parent)
        window.bind("<Destroy>", self.destroy)
        window.title("JX2 Immortal   •   គណនីឯកជន")
        window.transient(parent)
        window.minsize(810,560)
        window.geometry("920x630")
        window.configure(bg="#0b2024")
        body = tk.Frame(window, bg="#0b2024", padx=22, pady=18)
        body.pack(fill="both", expand=True)
        face = "Leelawadee UI" if os.name=="nt" else "Khmer Sangam MN"
        self.font = (face,13)
        self.notice = tk.StringVar(window, "ចុច «បង្កើតគណនី» ដើម្បីបង្កើតគណនីសាកល្បងថ្មី។")

        def label(text, color, size=13, variable=None):
            tk.Label(body,text=text,fg=color,bg="#0b2024",font=(face,size),anchor="w",
                     justify="left",wraplength=650,textvariable=variable).pack(fill="x",pady=3)

        label("JX2 IMMORTAL    /    គណនី និងតួអង្គក្នុងម៉ាស៊ីន", "#ebc993",16)
        label("គណនីទាំងនេះមិនទាន់ចូលលេង JX2 បានទេ។ ប្រើពាក្យសម្ងាត់ថ្មី ហើយកុំបញ្ចូលព័ត៌មានគណនី JX2 Return។",
              "#faf5e7")
        bar = tk.Frame(body, bg=body["bg"])
        bar.pack(fill="x", pady=(5, 0))
        self.host_button = tk.Button(bar, text="បើក Login Server", font=self.font, command=self.toggle_host)
        self.host_button.pack(side="left")
        self.leave_button = tk.Button(bar, text="ចេញពីវគ្គ", font=self.font, command=self.leave, state="disabled")
        self.leave_button.pack(side="left", padx=6)
        self.status = tk.StringVar(window, "Login Server ក្នុងម៉ាស៊ីន   ·   បិទ")
        tk.Label(bar, textvariable=self.status, bg=body["bg"], fg="#ebc993", font=self.font).pack(side="left")
        tools = tk.Frame(body,bg=body["bg"])
        tools.pack(fill="x",pady=(8,10))

        def button(title,action):
            control = tk.Button(tools,text=title,font=self.font,command=lambda: self.run(action))
            control.pack(side="left",padx=(0,5))
            return control

        self.create_button=button("បង្កើតគណនី","create")
        self.character_button=button("បង្កើតតួអង្គ","character")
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
        self.characters=table("Characters",("Game ID","ឈ្មោះតួអង្គ","ថ្ងៃបង្កើត"))
        self.log=table("History",("Game ID","សកម្មភាព","ពេលវេលា"))
        self.tabs=tabs
        tabs.bind("<<NotebookTabChanged>>", self.tab_changed)
        label("", "#ebc993", variable=self.notice)
        self.refresh()

    def destroy(self, event):
        if event.widget == self.window:
            self.disconnect()
            self.host.close()

    def disconnect(self):
        if self.timer is not None:
            self.window.after_cancel(self.timer)
            self.timer = None
        if self.active:
            with contextlib.suppress(OSError, ValueError, http.client.HTTPException):
                self.host.call("session", op="leave", lease=self.active["lease"])
            self.active = None

    def leave(self):
        self.disconnect()
        self.show_host()
        self.refresh()
        self.notice.set("បានបញ្ចប់វគ្គឯកជន។")

    def show_host(self):
        server = self.host.server
        self.host_button.configure(text="បិទ Login Server" if server else "បើក Login Server")
        self.leave_button.configure(state="normal" if self.active else "disabled")
        state = f"127.0.0.1:{server.server_port}" if server else "បិទ"
        if self.active:
            state += "   ·   " + self.active["display"]
        self.status.set("Login Server   ·   " + state)
        self.tab_changed()

    def toggle_host(self):
        if self.host.server:
            self.disconnect()
            self.host.close()
            self.notice.set("បានបិទសេវា Login និងវគ្គឯកជន។")
        else:
            try:
                self.host.start()
            except OSError:
                self.notice.set("មិនអាចបើកសេវា Login ក្នុងម៉ាស៊ីនបានទេ។")
                return
            self.notice.set("ជ្រើសតួអង្គក្នុង Characters ដើម្បីបើកវគ្គ។ សេវានេះមិនទាន់ភ្ជាប់ផែនទី JX2 ទេ។")
        self.show_host()

    def heartbeat(self):
        self.timer = None
        if self.active:
            try:
                ack = self.host.call("session", op="heartbeat", lease=self.active["lease"])
                if ack["ok"] and ack["character"] == self.active["character"]:
                    self.timer = self.window.after(30000, self.heartbeat)
                    return
            except (OSError, ValueError, http.client.HTTPException):
                pass
            self.disconnect()
            self.show_host()
            self.notice.set("វគ្គបានផុតកំណត់ ឬបាត់ការតភ្ជាប់។")

    def tab_changed(self, event=None):
        index = self.tabs.index("current")
        choose = "បើកវគ្គឯកជន" if self.host.server else "សាកជ្រើសតួអង្គ"
        self.login_button.configure(text=choose if index==1 else "សាក Login",
                                    state="disabled" if index==2 else "normal")
        self.character_button.configure(state="normal" if index==0 else "disabled")

    def refresh(self, selected=None, character=None):
        def when(timestamp):
            return strftime("%Y-%m-%d %H:%M",localtime(timestamp))
        for table in (self.people,self.characters,self.log):
            table.delete(*table.get_children())
        self.rows={p["id"]:p for p in self.store.players()}
        for key,p in self.rows.items():
            self.people.insert("", "end", iid=key, values=(
                p["name"], "ផ្អាក" if p["disabled"] else "បើក", when(p["created"])))
        self.roster={c["id"]:c for c in self.store.owner_roster()}
        for cid,c in self.roster.items():
            self.characters.insert("", "end", iid=cid, values=(c["name"],c["display"],when(c["created"])))
        for e in self.store.history():
            self.log.insert("", "end", values=(e["name"], ACTIONS.get(e["action"],"—"),when(e["occurred"])))
        if selected in self.rows:
            self.people.selection_set(selected)
            self.people.see(selected)
        if character in self.roster:
            self.characters.selection_set(character)
            self.characters.see(character)
            self.tabs.select(1)

    def ask(self, prompt, hidden=False):
        return simpledialog.askstring("JX2 Immortal", prompt, parent=self.window, show="*" if hidden else "")

    def run(self,action):
        try:
            self.perform(action)
        except ValueError as exc:
            self.refresh()
            self.notice.set({"name":"Game ID ត្រូវចាប់ផ្ដើមដោយអក្សរឡាតាំង ប្រវែង ៣–២០ តួ។ ប្រើអក្សរ លេខ ឬ _។",
                             "password":"ប្រើពាក្យសម្ងាត់ថ្មីប្រវែង ១២–១២៨ តួ។",
                             "duplicate":"មាន Game ID នេះរួចហើយ។"}.get(str(exc),"មិនអាចបញ្ចប់សកម្មភាពបានទេ។"))
            if str(exc)=="character":
                self.notice.set("ឈ្មោះតួអង្គត្រូវចាប់ផ្ដើមដោយអក្សរ។ អាចប្រើអក្សរ លេខ និង _ រហូតដល់ ២៤ តួ។")
            if str(exc)=="character-create":
                self.notice.set("មិនអាចបង្កើតតួអង្គបានទេ។ សូមពិនិត្យថាឈ្មោះនេះមានអ្នកប្រើរួចឬនៅ។")
            if str(exc)=="character-select":
                self.notice.set("មិនអាចជ្រើសតួអង្គបានទេ។ វាអាចកំពុងប្រើនៅក្នុង Session ផ្សេង។")
        except (OSError, sqlite3.Error, subprocess.SubprocessError, http.client.HTTPException):
            self.notice.set("មិនអាចភ្ជាប់សេវាគណនីក្នុងម៉ាស៊ីនបានទេ។")

    def perform(self,action):
        selected=self.people.selection()
        display = character = None
        if action=="create":
            name=self.ask("Game ID ថ្មី   ·   3–20   ·   A–Z, a–z, 0–9, _")
            if name is None:
                return
            name=name.strip()
        elif action=="login" and self.tabs.index("current")==1:
            if self.active:
                self.notice.set("សូមចេញពីវគ្គបច្ចុប្បន្នមុនជ្រើសតួអង្គម្ដងទៀត។")
                return
            choice=self.characters.selection()
            if not choice:
                self.notice.set("ជ្រើសតួអង្គមួយក្នុង Characters ដើម្បីសាកល្បង។")
                return
            character=choice[0]
            key=self.roster[character]["player"]
            name=self.rows[key]["name"]
        elif not selected or self.tabs.index("current")!=0:
            self.notice.set("ជ្រើសគណនីមួយក្នុង Players ជាមុនសិន។")
            return
        else:
            key=selected[0]
            p=self.rows[key]
            name=p["name"]
            if action=="toggle":
                action="enable" if p["disabled"] else "disable"
        if action=="character":
            title=self.ask(name+"   ·   ឈ្មោះតួអង្គថ្មីក្នុងម៉ាស៊ីន")
            if title is None:
                return
            display=character_name(title.strip())
            action="login"
        if action in ("create","reset","login"):
            pwd=self.ask(name+"   ·   ពាក្យសម្ងាត់ឯកជន ១២–១២៨ តួ",True)
            if pwd is None:
                return
            if action=="login":
                if self.host.server:
                    reply=login_character(self.host.call,name,pwd,display=display,character=character)
                    ok=reply.get("character", True) if reply and reply["ok"] else False
                    if ok and character:
                        self.active=reply
                        self.show_host()
                        self.timer=self.window.after(30000,self.heartbeat)
                        self.refresh(key,character)
                        self.notice.set("Login និងការផ្ទេរសិទ្ធិចូលវគ្គបានជោគជ័យ។ មិនទាន់ចូលផែនទី JX2 ទេ។")
                        return
                else:
                    ok=test_login(self.store.root,name,pwd,display=display,character=character)
                self.refresh(key,ok if isinstance(ok,str) else character)
                if isinstance(ok,str):
                    action_label = "បានបង្កើត" if display else "បានជ្រើស"
                    self.notice.set(f"{action_label}តួអង្គ {self.roster[ok]['display']} ក្នុងម៉ាស៊ីន។ បានបិទ Session សាកល្បង។")
                else:
                    self.notice.set("Login ក្នុងសេវាគណនីឯកជនបានជោគជ័យ។ បានបិទ Session សាកល្បង។" if ok else
                                    "Login មិនបានជោគជ័យ។ ពិនិត្យពាក្យសម្ងាត់ និងស្ថានភាពគណនី។")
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
            if self.active and self.roster[self.active["character"]]["player"] == key:
                self.disconnect()
                self.show_host()
        self.tabs.select(0)
        self.refresh(key)
        self.notice.set(f"{name}   ·   {ACTIONS[action]} រួចរាល់។")
