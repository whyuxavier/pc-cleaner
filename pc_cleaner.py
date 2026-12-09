"""PC Cleaner: remove unneeded games, installed programs and .exe files from a PC.

Made for computer science teachers (school PCs).
Run as administrator. Requires Python 3 with Tkinter, or the packaged .exe.
Interface: Ukrainian or English (switch in the top bar).
"""

import glob
import hashlib
import locale
import os
import re
import shutil
import stat
import subprocess
import sys
import tkinter as tk
from dataclasses import dataclass, field
from datetime import datetime
from tkinter import filedialog, messagebox, simpledialog, ttk
from typing import Optional

# ---------- Settings ----------
# SHA-256 hash of the administrator password. Empty string = no password.
# To create a hash: python -c "import hashlib;print(hashlib.sha256('your_password'.encode()).hexdigest())"
PASSWORD_HASH = ""

# Folders in steamapps\common that are never shown or deleted
PROTECTED_STEAM_FOLDERS = {"Steamworks Shared"}

# .exe files under these paths (and their subfolders) are never deleted
SYSTEM_PREFIXES = tuple(p.lower() for p in (
    r"C:\Windows",
    r"C:\Program Files",
    r"C:\Program Files (x86)",
    r"C:\ProgramData",
))

STEAM_PROCESSES = ["steam.exe", "steamwebhelper.exe", "steamservice.exe"]
ROBLOX_PROCESSES = ["RobloxPlayerBeta.exe", "RobloxStudioBeta.exe", "RobloxPlayerLauncher.exe"]

GAME_GROUPS = {"g_steam", "g_rclient", "g_rstudio"}
GROUP_ORDER = ["g_installed", "g_steam", "g_rclient", "g_rstudio", "g_exe", "g_temp"]
LOG_FILE = os.path.join(os.path.dirname(os.path.abspath(sys.argv[0])), "cleanup_log.txt")
NO_WINDOW = 0x08000000  # keeps taskkill from opening a console window

# ---------- Translations ----------
STR = {
    "uk": {
        "title": "PC Cleaner: очищення ПК",
        "heading": "Оберіть, що видалити",
        "refresh": "Оновити список",
        "add_folder": "Папка для пошуку .exe…",
        "lang_label": "Мова:",
        "no_admin": "Програму запущено без прав адміністратора. Видалення буде заблоковано.",
        "delete": "Видалити вибране",
        "scanning": "Сканування…",
        "found": "Знайдено: {n}, разом {size}",
        "nothing": "Нічого не знайдено.",
        "pick_folder": "Оберіть папку для пошуку .exe",
        "pw_title": "Пароль",
        "pw_prompt": "Введіть пароль адміністратора:",
        "pw_wrong": "Невірний пароль.",
        "nothing_sel_title": "Нічого не вибрано",
        "nothing_sel": "Відмітьте, що потрібно видалити.",
        "need_admin_title": "Потрібні права адміністратора",
        "need_admin": "Запустіть програму від імені адміністратора.",
        "confirm_title": "Підтвердження",
        "confirm": "Буде видалено БЕЗПОВОРОТНО:\n\n{names}{note}\n\nПродовжити?",
        "more": "… та ще {n}",
        "note_uninstall": "Для встановлених програм запуститься їхній деінсталятор. Підтверджуйте його вікна.",
        "note_kill": "Steam і Roblox буде закрито.",
        "deleting": "Видалення…",
        "blocked": "заблоковано",
        "partial": "частково",
        "done_err_title": "Готово з помилками",
        "done_err": "Не вдалося видалити:\n{items}",
        "done_title": "Готово",
        "done": "Вибране оброблено.",
        "system": "системна",
        "client": "клієнт",
        "studio": "Studio",
        "version": "версія",
        "unfinished": "Незавершені завантаження",
        "g_installed": "Встановлені програми",
        "g_steam": "Steam",
        "g_rclient": "Roblox клієнт",
        "g_rstudio": "Roblox Studio",
        "g_exe": "Файли .exe",
        "g_temp": "Тимчасові файли",
    },
    "en": {
        "title": "PC Cleaner",
        "heading": "Choose what to remove",
        "refresh": "Refresh list",
        "add_folder": "Folder to search for .exe…",
        "lang_label": "Language:",
        "no_admin": "Not running as administrator. Removal is blocked.",
        "delete": "Delete selected",
        "scanning": "Scanning…",
        "found": "Found: {n}, total {size}",
        "nothing": "Nothing found.",
        "pick_folder": "Choose a folder to search for .exe",
        "pw_title": "Password",
        "pw_prompt": "Enter administrator password:",
        "pw_wrong": "Wrong password.",
        "nothing_sel_title": "Nothing selected",
        "nothing_sel": "Tick the items you want to remove.",
        "need_admin_title": "Administrator rights required",
        "need_admin": "Run the program as administrator.",
        "confirm_title": "Confirmation",
        "confirm": "The following will be deleted PERMANENTLY:\n\n{names}{note}\n\nContinue?",
        "more": "… and {n} more",
        "note_uninstall": "Each installed program's uninstaller will start. Confirm its windows.",
        "note_kill": "Steam and Roblox will be closed.",
        "deleting": "Deleting…",
        "blocked": "blocked",
        "partial": "partially",
        "done_err_title": "Done with errors",
        "done_err": "Could not remove:\n{items}",
        "done_title": "Done",
        "done": "Selected items processed.",
        "system": "system",
        "client": "player",
        "studio": "Studio",
        "version": "version",
        "unfinished": "Unfinished downloads",
        "g_installed": "Installed programs",
        "g_steam": "Steam",
        "g_rclient": "Roblox player",
        "g_rstudio": "Roblox Studio",
        "g_exe": ".exe files",
        "g_temp": "Temporary files",
    },
}

LANG = "uk"


def T(key, **kw):
    text = STR[LANG].get(key) or STR["en"][key]
    return text.format(**kw) if kw else text


def default_language():
    code = (locale.getlocale()[0] or "").lower()
    return "uk" if code.startswith("uk") else "en"


@dataclass
class Item:
    group: str                      # group key, e.g. "g_steam"
    label: str
    paths: list = field(default_factory=list)
    size: int = 0
    uninstall: Optional[str] = None  # uninstall command from the registry


# ---------- Helpers ----------
def log(line):
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} {line}\n")
    except OSError:
        pass


def is_admin():
    try:
        import ctypes
        return ctypes.windll.shell32.IsUserAnAdmin() != 0
    except Exception:
        return False


def fmt_size(n):
    size = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024:
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} TB"


def path_size(p):
    if os.path.isfile(p):
        try:
            return os.path.getsize(p)
        except OSError:
            return 0
    total = 0
    for root, _, files in os.walk(p):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return total


def is_system_path(p):
    return os.path.abspath(p).lower().startswith(SYSTEM_PREFIXES)


def user_profiles():
    skip = {"Public", "Default", "Default User", "All Users"}
    for p in glob.glob(r"C:\Users\*"):
        name = os.path.basename(p)
        if os.path.isdir(p) and name not in skip:
            yield name, p


# ---------- Installed programs (Windows registry) ----------
def scan_installed_programs():
    import winreg

    roots = [
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
    ]
    items, seen = [], set()
    for hive, sub in roots:
        try:
            root_key = winreg.OpenKey(hive, sub)
        except OSError:
            continue
        with root_key:
            i = 0
            while True:
                try:
                    name = winreg.EnumKey(root_key, i)
                except OSError:
                    break
                i += 1
                try:
                    with winreg.OpenKey(root_key, name) as app:
                        def val(n):
                            try:
                                return winreg.QueryValueEx(app, n)[0]
                            except OSError:
                                return None

                        dname = val("DisplayName")
                        ustr = val("UninstallString")
                        if not dname or not ustr:
                            continue
                        if val("SystemComponent") == 1 or val("ParentKeyName"):
                            continue
                        # Steam games are removed through Steam, they appear in the Steam group
                        if "steam://" in str(ustr).lower():
                            continue
                        if dname in seen:
                            continue
                        seen.add(dname)
                        size_kb = val("EstimatedSize") or 0
                        items.append(Item("g_installed", str(dname), [],
                                          int(size_kb) * 1024, uninstall=str(ustr)))
                except OSError:
                    continue
    return items


# ---------- Steam ----------
def find_steam_path():
    try:
        import winreg
        for sub in (r"SOFTWARE\WOW6432Node\Valve\Steam", r"SOFTWARE\Valve\Steam"):
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, sub) as key:
                    path, _ = winreg.QueryValueEx(key, "InstallPath")
                    if os.path.isdir(path):
                        return path
            except OSError:
                continue
    except ImportError:
        pass
    return r"C:\Program Files (x86)\Steam"


def manifest_field(path, field_name):
    try:
        with open(path, encoding="utf-8", errors="ignore") as f:
            text = f.read()
    except OSError:
        return None
    m = re.search(r'"' + field_name + r'"\s+"([^"]*)"', text)
    return m.group(1) if m else None


def scan_steam(steam_path):
    items = []
    lib = os.path.join(steam_path, "steamapps")
    common = os.path.join(lib, "common")
    if not os.path.isdir(common):
        return items

    manifests = glob.glob(os.path.join(lib, "appmanifest_*.acf"))
    for name in sorted(os.listdir(common), key=str.lower):
        folder = os.path.join(common, name)
        if name in PROTECTED_STEAM_FOLDERS or not os.path.isdir(folder):
            continue
        mans = [m for m in manifests if manifest_field(m, "installdir") == name]
        title = name
        for m in mans:
            n = manifest_field(m, "name")
            if n:
                title = n
                break
        paths = [folder] + mans
        items.append(Item("g_steam", title, paths, sum(path_size(p) for p in paths)))

    for sub in ("downloading", "temp"):
        p = os.path.join(lib, sub)
        if os.path.isdir(p):
            items.append(Item("g_steam", f"{T('unfinished')} ({sub})", [p], path_size(p)))
    return items


# ---------- Roblox ----------
def scan_roblox():
    items = []
    for user, profile in user_profiles():
        versions = os.path.join(profile, "AppData", "Local", "Roblox", "Versions")
        if not os.path.isdir(versions):
            continue
        for v in sorted(os.listdir(versions)):
            vp = os.path.join(versions, v)
            if not os.path.isdir(vp):
                continue
            if os.path.exists(os.path.join(vp, "RobloxStudioBeta.exe")):
                group, kind = "g_rstudio", T("studio")
            elif os.path.exists(os.path.join(vp, "RobloxPlayerBeta.exe")):
                group, kind = "g_rclient", T("client")
            else:
                continue
            items.append(Item(group, f"{user}: {kind}, {T('version')} {v}", [vp], path_size(vp)))
    return items


# ---------- .exe files ----------
def default_exe_dirs():
    dirs = []
    for _, profile in user_profiles():
        dirs += [os.path.join(profile, "Downloads"), os.path.join(profile, "Desktop")]
    return dirs


def scan_exe(dirs):
    items, seen = [], set()
    for d in dirs:
        if not os.path.isdir(d) or is_system_path(d):
            continue
        for root, subdirs, files in os.walk(d):
            subdirs[:] = [s for s in subdirs if not is_system_path(os.path.join(root, s))]
            for f in files:
                if not f.lower().endswith(".exe"):
                    continue
                full = os.path.join(root, f)
                key = os.path.abspath(full).lower()
                if key in seen:
                    continue
                seen.add(key)
                try:
                    size = os.path.getsize(full)
                except OSError:
                    size = 0
                items.append(Item("g_exe", full, [full], size))
    return items


# ---------- Temporary files ----------
def scan_temp():
    items = []
    temps = [(r"C:\Windows\Temp", T("system"))]
    for user, profile in user_profiles():
        temps.append((os.path.join(profile, "AppData", "Local", "Temp"), user))

    for path, who in temps:
        if not os.path.isdir(path):
            continue
        try:
            children = [os.path.join(path, c) for c in os.listdir(path)]
        except OSError:
            continue
        if not children:
            continue
        items.append(Item("g_temp", f"Temp: {who}", children,
                          sum(path_size(c) for c in children)))
    return items


# ---------- Deletion ----------
def _clear_readonly(func, path, _exc):
    try:
        os.chmod(path, stat.S_IWRITE)
        func(path)
    except OSError:
        pass


def delete_paths(paths):
    failed = []
    for p in paths:
        try:
            if os.path.isdir(p) and not os.path.islink(p):
                shutil.rmtree(p, onerror=_clear_readonly)
                if os.path.exists(p):
                    failed.append(f"{p} ({T('partial')})")
            elif os.path.lexists(p):
                os.remove(p)
        except OSError as e:
            failed.append(f"{p} ({e.strerror or e})")
    return failed


def run_uninstall(cmd):
    # For MSI packages, replace MsiExec /I (install) with /X (uninstall)
    if "msiexec" in cmd.lower():
        cmd = re.sub(r"/I", "/X", cmd, count=1, flags=re.IGNORECASE)
    subprocess.run(cmd, shell=True)


def kill_processes(names):
    for n in names:
        subprocess.run(["taskkill", "/im", n, "/f"], capture_output=True, creationflags=NO_WINDOW)


# ---------- Interface ----------
LANG_CODES = {"Українська": "uk", "English": "en"}


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.geometry("740x700")
        self.minsize(620, 520)
        self.steam_path = find_steam_path()
        self.extra_dirs = []
        self.entries = []
        self._build()
        self.after(100, self.refresh)

    def _build(self):
        self.title(T("title"))

        header = ttk.Frame(self, padding=(12, 10))
        header.pack(fill="x")
        ttk.Label(header, text=T("heading"),
                  font=("Segoe UI", 14, "bold")).pack(side="left")

        lang_box = ttk.Combobox(header, state="readonly", width=12,
                                values=list(LANG_CODES.keys()))
        lang_box.set("Українська" if LANG == "uk" else "English")
        lang_box.pack(side="right")
        lang_box.bind("<<ComboboxSelected>>", self.on_language)
        ttk.Label(header, text=T("lang_label")).pack(side="right", padx=(0, 4))

        ttk.Button(header, text=T("refresh"), command=self.refresh).pack(side="right", padx=(0, 8))
        ttk.Button(header, text=T("add_folder"),
                   command=self.add_folder).pack(side="right", padx=(0, 8))

        if not is_admin():
            ttk.Label(self, foreground="#b00020", wraplength=700, padding=(12, 0),
                      text=T("no_admin")).pack(fill="x")

        body = ttk.Frame(self)
        body.pack(fill="both", expand=True, padx=12, pady=8)
        self.canvas = tk.Canvas(body, highlightthickness=0, borderwidth=0)
        sb = ttk.Scrollbar(body, orient="vertical", command=self.canvas.yview)
        self.inner = ttk.Frame(self.canvas)
        self.inner.bind("<Configure>",
                        lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.win = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.bind("<Configure>",
                         lambda e: self.canvas.itemconfigure(self.win, width=e.width))
        self.canvas.configure(yscrollcommand=sb.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.bind_all("<MouseWheel>",
                      lambda e: self.canvas.yview_scroll(int(-e.delta / 120), "units"))

        footer = ttk.Frame(self, padding=12)
        footer.pack(fill="x")
        self.status = tk.StringVar()
        ttk.Label(footer, textvariable=self.status).pack(side="left")
        ttk.Button(footer, text=T("delete"), command=self.delete_selected).pack(side="right")

    def on_language(self, event):
        global LANG
        LANG = LANG_CODES[event.widget.get()]
        for w in self.winfo_children():
            w.destroy()
        self._build()
        self.refresh()

    def refresh(self):
        for w in self.inner.winfo_children():
            w.destroy()
        self.entries = []
        self.config(cursor="watch")
        self.status.set(T("scanning"))
        self.update_idletasks()

        items = []
        items += scan_installed_programs()
        items += scan_steam(self.steam_path)
        items += scan_roblox()
        items += scan_exe(default_exe_dirs() + self.extra_dirs)
        items += scan_temp()
        items.sort(key=lambda i: GROUP_ORDER.index(i.group))

        current = None
        for it in items:
            if it.group != current:
                current = it.group
                ttk.Label(self.inner, text=T(current),
                          font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(10, 2))
            var = tk.BooleanVar(value=False)
            ttk.Checkbutton(self.inner, text=f"{it.label}  —  {fmt_size(it.size)}",
                            variable=var).pack(anchor="w", padx=12)
            self.entries.append((var, it))

        if not items:
            ttk.Label(self.inner, text=T("nothing")).pack(anchor="w")
        total = sum(i.size for i in items)
        self.status.set(T("found", n=len(items), size=fmt_size(total)))
        self.config(cursor="")

    def add_folder(self):
        d = filedialog.askdirectory(title=T("pick_folder"), parent=self)
        if d and d not in self.extra_dirs:
            self.extra_dirs.append(d)
            self.refresh()

    def ask_password(self):
        pw = simpledialog.askstring(T("pw_title"), T("pw_prompt"), show="*", parent=self)
        if pw is None:
            return False
        if hashlib.sha256(pw.encode("utf-8")).hexdigest() != PASSWORD_HASH.lower():
            messagebox.showerror(T("pw_title"), T("pw_wrong"), parent=self)
            return False
        return True

    def delete_selected(self):
        chosen = [it for var, it in self.entries if var.get()]
        if not chosen:
            messagebox.showinfo(T("nothing_sel_title"), T("nothing_sel"), parent=self)
            return
        if not is_admin():
            messagebox.showerror(T("need_admin_title"), T("need_admin"), parent=self)
            return
        if PASSWORD_HASH and not self.ask_password():
            return

        names = "\n".join(f"• {it.label}" for it in chosen[:20])
        if len(chosen) > 20:
            names += "\n" + T("more", n=len(chosen) - 20)
        note = ""
        if any(it.uninstall for it in chosen):
            note += "\n\n" + T("note_uninstall")
        if any(it.group in GAME_GROUPS for it in chosen):
            note += "\n\n" + T("note_kill")
        if not messagebox.askyesno(T("confirm_title"),
                                   T("confirm", names=names, note=note),
                                   icon="warning", parent=self):
            return

        self.config(cursor="watch")
        self.status.set(T("deleting"))
        self.update_idletasks()

        if any(it.group in GAME_GROUPS for it in chosen):
            kill_processes(STEAM_PROCESSES + ROBLOX_PROCESSES)

        failed = []
        for it in chosen:
            if it.uninstall:
                run_uninstall(it.uninstall)
            elif it.group == "g_exe":
                for p in it.paths:
                    if is_system_path(p) or not p.lower().endswith(".exe"):
                        failed.append(f"{p} ({T('blocked')})")
                    else:
                        failed += delete_paths([p])
            else:
                failed += delete_paths(it.paths)

        log("Selected: " + "; ".join(it.label for it in chosen))
        if failed:
            log("Failed: " + "; ".join(failed))
        self.config(cursor="")

        if failed:
            messagebox.showwarning(T("done_err_title"),
                                   T("done_err", items="\n".join(failed[:15])), parent=self)
        else:
            messagebox.showinfo(T("done_title"), T("done"), parent=self)
        self.refresh()


if __name__ == "__main__":
    if os.name != "nt":
        print("PC Cleaner runs on Windows only.")
        sys.exit(1)
    LANG = default_language()
    App().mainloop()
