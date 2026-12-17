"""PC Cleaner: remove unneeded games, installed programs and .exe files from a PC.

Made for computer science teachers (school PCs).
Run as administrator. Requires Python 3 with Tkinter (+ optional sv-ttk for the
Windows 11 look), or the packaged .exe.
Interface: Ukrainian or English, light or dark theme (settings panel).
"""

import glob
import hashlib
import json
import locale
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
import tkinter as tk
import webbrowser
from dataclasses import dataclass, field
from datetime import datetime
from tkinter import filedialog, font as tkfont, messagebox, simpledialog, ttk
from typing import Optional

try:
    import winreg
except ImportError:  # not Windows
    winreg = None

try:
    import sv_ttk  # Windows 11 (Sun Valley) theme
except ImportError:
    sv_ttk = None

# ---------- Settings ----------
APP_VERSION = "2.1.0"
REPO_URL = "https://github.com/whyuxavier/pc-cleaner"

# SHA-256 hash of the administrator password. Empty string = no password.
# To create a hash: python -c "import hashlib;print(hashlib.sha256('your_password'.encode()).hexdigest())"
PASSWORD_HASH = ""

# How many items a category shows before "Open the whole list"
VISIBLE_ROWS = 8

# Personal files: what counts as a duplicate, large or old file
DUP_MIN_SIZE = 10 * 1024
BIG_SIZE = 200 * 1024 * 1024
OLD_DAYS = 365
OLD_MIN_SIZE = 1024 * 1024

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
GROUP_ORDER = ["g_installed", "g_steam", "g_rclient", "g_rstudio", "g_shortcuts", "g_exe",
               "g_dup", "g_big", "g_work", "g_temp"]
# These groups are people's own files: they can go to the Recycle Bin instead of being erased
FILE_GROUPS = {"g_exe", "g_dup", "g_big", "g_work"}
LOG_FILE = os.path.join(os.path.dirname(os.path.abspath(sys.argv[0])), "cleanup_log.txt")
SETTINGS_FILE = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"),
                             "PC Cleaner", "settings.json")
NO_WINDOW = 0x08000000  # keeps console tools from opening a window

# ---------- Translations ----------
STR = {
    "uk": {
        "title": "PC Cleaner: очищення ПК",
        "heading": "Оберіть, що видалити",
        "no_admin": "Програму запущено без прав адміністратора. Видалення буде заблоковано.",
        "delete": "Видалити вибране",
        "clear": "Скасувати виділення",
        "select_all": "Обрати все",
        "show_all": "Відкрити весь список · ще {n}",
        "collapse": "Згорнути список",
        "scanning": "Сканування… Це може зайняти хвилину.",
        "found": "Знайдено: {n} · {size}",
        "selected": "Вибрано: {n} · {size}",
        "none_selected": "Нічого не вибрано",
        "nothing": "Нічого не знайдено.",
        "scan_error": "Не вдалося просканувати: {e}",
        "pick_folder": "Оберіть папку для пошуку .exe",
        "pw_title": "Пароль",
        "pw_prompt": "Введіть пароль адміністратора:",
        "pw_wrong": "Невірний пароль.",
        "need_admin_title": "Потрібні права адміністратора",
        "need_admin": "Запустіть програму від імені адміністратора.",
        "confirm_title": "Підтвердження",
        "confirm": "Буде видалено БЕЗПОВОРОТНО:\n\n{names}{note}\n\nПродовжити?",
        "more": "… та ще {n}",
        "note_uninstall": "Для встановлених програм запуститься їхній деінсталятор. Підтверджуйте його вікна.",
        "note_portable": "Портативні програми буде закрито, а їхні папки видалено.",
        "note_kill": "Steam і Roblox буде закрито.",
        "note_shortcuts": "Ярлики видалених програм теж буде прибрано.",
        "deleting": "Видалення…",
        "blocked": "заблоковано",
        "partial": "частково",
        "done_err_title": "Готово з помилками",
        "done_err": "Не вдалося видалити:\n{items}",
        "done_title": "Готово",
        "done": "Вибране оброблено.",
        "done_shortcuts": "Прибрано ярликів: {n}.",
        "system": "системна",
        "client": "клієнт",
        "studio": "Studio",
        "version": "версія",
        "unfinished": "Незавершені завантаження",
        "portable": "портативна",
        "place_desktop": "робочий стіл",
        "place_start": "меню «Пуск»",
        "g_installed": "Встановлені програми",
        "g_steam": "Steam",
        "g_rclient": "Roblox клієнт",
        "g_rstudio": "Roblox Studio",
        "g_shortcuts": "Ярлики, що нікуди не ведуть",
        "g_exe": "Файли .exe",
        "g_temp": "Тимчасові файли",
        "g_dup": "Однакові файли",
        "g_big": "Великі та старі файли",
        "g_work": "Робочий стіл і Завантаження",
        "copy_of": "копія, залишиться: {p}",
        "big_old": "не змінювався {n} міс.",
        "last_copy": "лишається остання копія",
        "changed": "файл змінився після сканування",
        "to_bin": "Видаляти файли в Кошик",
        "confirm_bin": "Буде видалено:\n\n{names}{note}\n\nПродовжити?",
        "note_bin": "Файли потраплять у Кошик, місце звільниться після його очищення.",
        "note_forever": "Програми, ігри, ярлики й тимчасові файли видаляються безповоротно.",
        "settings": "Налаштування",
        "s_view": "Вигляд",
        "lang_label": "Мова",
        "theme_label": "Тема",
        "theme_light": "Світла",
        "theme_dark": "Темна",
        "theme_system": "Як у Windows",
        "s_clean": "Очищення",
        "auto_shortcuts": "Прибирати ярлики разом із програмою",
        "exe_dirs": "Додаткові папки для пошуку .exe",
        "no_dirs": "Завжди перевіряються «Завантаження» й «Робочий стіл» кожного користувача.",
        "add": "Додати…",
        "remove": "Прибрати",
        "s_about": "Про програму",
        "about": "PC Cleaner допомагає вчителю швидко прибрати з комп'ютерів кабінету ігри, "
                 "зайві програми, ярлики, однакові, великі й тимчасові файли.",
        "rules": [
            "Запускайте від імені адміністратора.",
            "Позначайте пункти окремо або натискайте «Обрати все» в категорії.",
            "Встановлені програми видаляються їхнім власним деінсталятором, портативні — разом із папкою.",
            "Системні папки Windows програма не чіпає.",
            "Серед однакових файлів одна копія завжди залишається.",
            "Файли йдуть у Кошик, решта видаляється безповоротно. Журнал: cleanup_log.txt.",
        ],
        "github": "GitHub: whyuxavier/pc-cleaner",
        "version_label": "Версія {v}",
        "open_log": "Відкрити журнал",
        "close": "Закрити",
    },
    "en": {
        "title": "PC Cleaner",
        "heading": "Choose what to remove",
        "no_admin": "Not running as administrator. Removal is blocked.",
        "delete": "Delete selected",
        "clear": "Clear selection",
        "select_all": "Select all",
        "show_all": "Open the whole list · {n} more",
        "collapse": "Collapse list",
        "scanning": "Scanning… This can take a minute.",
        "found": "Found: {n} · {size}",
        "selected": "Selected: {n} · {size}",
        "none_selected": "Nothing selected",
        "nothing": "Nothing found.",
        "scan_error": "Scan failed: {e}",
        "pick_folder": "Choose a folder to search for .exe",
        "pw_title": "Password",
        "pw_prompt": "Enter administrator password:",
        "pw_wrong": "Wrong password.",
        "need_admin_title": "Administrator rights required",
        "need_admin": "Run the program as administrator.",
        "confirm_title": "Confirmation",
        "confirm": "The following will be deleted PERMANENTLY:\n\n{names}{note}\n\nContinue?",
        "more": "… and {n} more",
        "note_uninstall": "Each installed program's uninstaller will start. Confirm its windows.",
        "note_portable": "Portable programs will be closed and their folders deleted.",
        "note_kill": "Steam and Roblox will be closed.",
        "note_shortcuts": "Shortcuts of removed programs will be cleaned up too.",
        "deleting": "Deleting…",
        "blocked": "blocked",
        "partial": "partially",
        "done_err_title": "Done with errors",
        "done_err": "Could not remove:\n{items}",
        "done_title": "Done",
        "done": "Selected items processed.",
        "done_shortcuts": "Shortcuts removed: {n}.",
        "system": "system",
        "client": "player",
        "studio": "Studio",
        "version": "version",
        "unfinished": "Unfinished downloads",
        "portable": "portable",
        "place_desktop": "desktop",
        "place_start": "Start menu",
        "g_installed": "Installed programs",
        "g_steam": "Steam",
        "g_rclient": "Roblox player",
        "g_rstudio": "Roblox Studio",
        "g_shortcuts": "Shortcuts that lead nowhere",
        "g_exe": ".exe files",
        "g_temp": "Temporary files",
        "g_dup": "Duplicate files",
        "g_big": "Large and old files",
        "g_work": "Desktop and Downloads",
        "copy_of": "copy, this one stays: {p}",
        "big_old": "unchanged for {n} months",
        "last_copy": "the last copy is kept",
        "changed": "the file changed after the scan",
        "to_bin": "Move files to the Recycle Bin",
        "confirm_bin": "The following will be deleted:\n\n{names}{note}\n\nContinue?",
        "note_bin": "Files go to the Recycle Bin; space is freed once it is emptied.",
        "note_forever": "Programs, games, shortcuts and temporary files are removed permanently.",
        "settings": "Settings",
        "s_view": "Appearance",
        "lang_label": "Language",
        "theme_label": "Theme",
        "theme_light": "Light",
        "theme_dark": "Dark",
        "theme_system": "Same as Windows",
        "s_clean": "Cleaning",
        "auto_shortcuts": "Remove shortcuts together with the program",
        "exe_dirs": "Extra folders to search for .exe",
        "no_dirs": "Every user's Downloads and Desktop are always checked.",
        "add": "Add…",
        "remove": "Remove",
        "s_about": "About",
        "about": "PC Cleaner helps a teacher quickly remove games, unneeded programs, shortcuts, "
                 "duplicate, large and temporary files from classroom computers.",
        "rules": [
            "Run as administrator.",
            "Tick items one by one or use “Select all” in a category.",
            "Installed programs are removed by their own uninstaller, portable ones with their folder.",
            "Windows system folders are never touched.",
            "One copy of duplicate files is always kept.",
            "Files go to the Recycle Bin, everything else is removed permanently. Log: cleanup_log.txt.",
        ],
        "github": "GitHub: whyuxavier/pc-cleaner",
        "version_label": "Version {v}",
        "open_log": "Open log",
        "close": "Close",
    },
}

LANG = "uk"
LANG_NAMES = {"uk": "Українська", "en": "English"}


def T(key, **kw):
    text = STR[LANG].get(key) or STR["en"][key]
    return text.format(**kw) if kw else text


def default_language():
    code = (locale.getlocale()[0] or "").lower()
    return "uk" if code.startswith("uk") or code.startswith("ukrainian") else "en"


def load_settings():
    data = {"lang": None, "theme": "system", "auto_shortcuts": True, "to_bin": True, "extra_dirs": []}
    try:
        with open(SETTINGS_FILE, encoding="utf-8") as f:
            data.update(json.load(f))
    except (OSError, ValueError):
        pass
    return data


def save_settings(data):
    try:
        os.makedirs(os.path.dirname(SETTINGS_FILE), exist_ok=True)
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except OSError:
        pass


@dataclass
class Item:
    group: str                       # group key, e.g. "g_steam"
    label: str
    paths: list = field(default_factory=list)
    size: int = 0
    uninstall: Optional[str] = None  # uninstall command from the registry
    home: Optional[str] = None       # program folder (for shortcut cleanup)
    appid: Optional[str] = None      # Steam app id
    portable: bool = False
    kill: list = field(default_factory=list)  # processes to close before deleting
    note: str = ""                   # muted text after the name
    keeper: Optional[str] = None     # for a duplicate: the copy that stays
    stamp: Optional[tuple] = None    # for a duplicate: (size, mtime) of it and of the copy that stays

    @property
    def key(self):
        return (self.group, self.label, self.note, tuple(self.paths))


@dataclass
class Shortcut:
    path: str
    target: str = ""   # target of a .lnk
    appid: str = ""    # Steam game id of a .url
    place: str = ""    # "desktop" or "start"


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


def total_size(items):
    """Size of the items together. A file shown in several categories counts once."""
    paths = {norm(p) for it in items for p in it.paths}
    total, counted = 0, set()
    for it in items:
        keys = [norm(p) for p in it.paths]
        if len(keys) == 1:
            key = keys[0]
            parent = os.path.dirname(key)
            inside = False
            while parent and parent != os.path.dirname(parent):
                if parent in paths:
                    inside = True
                    break
                parent = os.path.dirname(parent)
            if inside or key in counted:
                continue
            counted.add(key)
        total += it.size
    return total


def norm(p):
    return os.path.normcase(os.path.abspath(p)).rstrip("\\/") if p else ""


def is_under(p, root):
    p, root = norm(p), norm(root)
    return bool(p and root) and (p == root or p.startswith(root + os.sep))


def is_system_path(p):
    return os.path.abspath(p).lower().startswith(SYSTEM_PREFIXES)


def user_profiles():
    skip = {"Public", "Default", "Default User", "All Users"}
    for p in glob.glob(r"C:\Users\*"):
        name = os.path.basename(p)
        if os.path.isdir(p) and name not in skip:
            yield name, p


def user_of(path):
    m = re.match(r"^[a-z]:\\users\\([^\\]+)\\", norm(path) + "\\")
    if not m or m.group(1) == "public":
        return ""
    for name, p in user_profiles():
        if norm(p) == norm(os.path.join(r"C:\Users", m.group(1))):
            return name
    return m.group(1)


_PROTECTED = None


def protected_dirs():
    """Folders that are never deleted as a whole."""
    global _PROTECTED
    if _PROTECTED is None:
        s = {r"C:\Windows", r"C:\Program Files", r"C:\Program Files (x86)", r"C:\ProgramData",
             r"C:\Users", r"C:\Users\Public", r"C:\Users\Public\Desktop",
             r"C:\Program Files\Common Files", r"C:\Program Files (x86)\Common Files",
             r"C:\Program Files\WindowsApps"}
        for _, prof in user_profiles():
            s.add(prof)
            for sub in ("AppData", r"AppData\Local", r"AppData\Roaming", r"AppData\LocalLow",
                        r"AppData\Local\Programs", r"AppData\Local\Temp", "Desktop", "Downloads",
                        "Documents", "OneDrive", "Music", "Pictures", "Videos"):
                s.add(os.path.join(prof, sub))
        _PROTECTED = {norm(p) for p in s}
    return _PROTECTED


def is_protected_dir(p):
    n = norm(p)
    return len(n) <= 3 or n in protected_dirs()


def exe_from_command(cmd):
    cmd = (cmd or "").strip()
    if cmd.startswith('"'):
        end = cmd.find('"', 1)
        return cmd[1:end] if end > 0 else None
    m = re.match(r"^(.*?\.exe)\b", cmd, re.IGNORECASE)
    return m.group(1) if m else None


def guess_home(location, icon, uninstall):
    """Best guess of a registered program's folder."""
    cands = []
    if location:
        cands.append(str(location).strip().strip('"'))
    for raw in (icon, uninstall):
        exe = exe_from_command(str(raw).split(",")[0]) if raw else None
        if exe and not re.search(r"(msiexec|rundll32)\.exe$", exe, re.IGNORECASE):
            folder = os.path.dirname(exe)
            if os.path.basename(folder).lower() in ("uninstall", "uninst", "_uninst", "uninstaller"):
                folder = os.path.dirname(folder)
            cands.append(folder)
    for c in cands:
        c = os.path.expandvars(c)
        if c and os.path.isdir(c) and not is_protected_dir(c) and not is_under(c, r"C:\Windows"):
            return c
    return None


def simple_name(s):
    return re.sub(r"[^0-9a-zа-яіїєґ]", "", (s or "").lower())


# ---------- Registry ----------
UNINSTALL_SUBKEYS = (
    r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall",
    r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall",
)


def _reg_value(key, name):
    try:
        return winreg.QueryValueEx(key, name)[0]
    except OSError:
        return None


def _subkeys(key):
    i = 0
    while True:
        try:
            yield winreg.EnumKey(key, i)
        except OSError:
            return
        i += 1


def user_hives():
    """Yield (user name, key under HKEY_USERS) for every real Windows account.

    Programs installed "for this user only" (many browsers, Discord, VS Code…)
    live in that user's registry. When the cleaner runs elevated, HKCU is the
    administrator's hive, so every user's hive is read here. Hives of accounts
    that are not signed in are loaded temporarily.
    """
    profiles = {}
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                            r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\ProfileList") as pl:
            for sid in list(_subkeys(pl)):
                if not sid.startswith("S-1-5-21-"):
                    continue
                with winreg.OpenKey(pl, sid) as k:
                    path = _reg_value(k, "ProfileImagePath")
                if path:
                    profiles[sid] = os.path.expandvars(path)
    except OSError:
        return
    loaded = set(_subkeys(winreg.HKEY_USERS))
    for sid, path in profiles.items():
        name = os.path.basename(path)
        if sid in loaded:
            yield name, sid
            continue
        hive = os.path.join(path, "NTUSER.DAT")
        if not os.path.isfile(hive) or not is_admin():
            continue
        mount = "PCC_" + sid.replace("-", "_")
        r = subprocess.run(["reg", "load", "HKU\\" + mount, hive],
                           capture_output=True, creationflags=NO_WINDOW)
        if r.returncode != 0:
            continue
        try:
            yield name, mount
        finally:
            subprocess.run(["reg", "unload", "HKU\\" + mount],
                           capture_output=True, creationflags=NO_WINDOW)


def _read_uninstall(root, sub, user, items, seen, homes, names):
    try:
        root_key = winreg.OpenKey(root, sub)
    except OSError:
        return
    with root_key:
        for name in list(_subkeys(root_key)):
            try:
                with winreg.OpenKey(root_key, name) as app:
                    dname = _reg_value(app, "DisplayName")
                    ustr = _reg_value(app, "UninstallString")
                    if not dname:
                        continue
                    home = guess_home(_reg_value(app, "InstallLocation"),
                                      _reg_value(app, "DisplayIcon"), ustr)
                    if home:
                        homes.add(norm(home))
                    names.add(simple_name(str(dname)))
                    if not ustr:
                        continue
                    if _reg_value(app, "SystemComponent") == 1 or _reg_value(app, "ParentKeyName"):
                        continue
                    # Steam games are removed through Steam, they appear in the Steam group
                    if "steam://" in str(ustr).lower():
                        continue
                    key = (str(dname).lower(), user)
                    if key in seen:
                        continue
                    seen.add(key)
                    size_kb = _reg_value(app, "EstimatedSize") or 0
                    try:
                        size = int(size_kb) * 1024
                    except (TypeError, ValueError):
                        size = 0
                    items.append(Item("g_installed", str(dname), [], size,
                                      uninstall=str(ustr), home=home, note=user))
            except OSError:
                continue


def scan_installed_programs():
    """Returns (items, folders of registered programs, simplified program names)."""
    items, seen, homes, names = [], set(), set(), set()
    for sub in UNINSTALL_SUBKEYS:
        _read_uninstall(winreg.HKEY_LOCAL_MACHINE, sub, "", items, seen, homes, names)
    try:
        for user, hive in user_hives():
            for sub in UNINSTALL_SUBKEYS:
                _read_uninstall(winreg.HKEY_USERS, hive + "\\" + sub, user,
                                items, seen, homes, names)
    except OSError:
        pass
    return items, homes, names


# ---------- Steam ----------
def find_steam_path():
    try:
        for sub in (r"SOFTWARE\WOW6432Node\Valve\Steam", r"SOFTWARE\Valve\Steam"):
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, sub) as key:
                    path, _ = winreg.QueryValueEx(key, "InstallPath")
                    if os.path.isdir(path):
                        return path
            except OSError:
                continue
    except AttributeError:
        pass
    return r"C:\Program Files (x86)\Steam"


def steam_libraries(steam_path):
    libs = [steam_path]
    vdf = os.path.join(steam_path, "steamapps", "libraryfolders.vdf")
    try:
        with open(vdf, encoding="utf-8", errors="ignore") as f:
            text = f.read()
    except OSError:
        text = ""
    for m in re.finditer(r'"path"\s+"([^"]+)"', text):
        p = m.group(1).replace("\\\\", "\\")
        if os.path.isdir(p) and all(norm(p) != norm(lib) for lib in libs):
            libs.append(p)
    return libs


def manifest_field(path, field_name):
    try:
        with open(path, encoding="utf-8", errors="ignore") as f:
            text = f.read()
    except OSError:
        return None
    m = re.search(r'"' + field_name + r'"\s+"([^"]*)"', text)
    return m.group(1) if m else None


def scan_steam(steam_path):
    """Returns (items, installed app ids, library folders)."""
    items, appids = [], set()
    libs = steam_libraries(steam_path)
    for lib_root in libs:
        lib = os.path.join(lib_root, "steamapps")
        common = os.path.join(lib, "common")
        manifests = glob.glob(os.path.join(glob.escape(lib), "appmanifest_*.acf"))
        for m in manifests:
            mid = re.search(r"appmanifest_(\d+)\.acf$", m, re.IGNORECASE)
            if mid:
                appids.add(mid.group(1))
        note = "" if lib_root == steam_path else lib_root
        if os.path.isdir(common):
            for name in sorted(os.listdir(common), key=str.lower):
                folder = os.path.join(common, name)
                if name in PROTECTED_STEAM_FOLDERS or not os.path.isdir(folder):
                    continue
                mans = [m for m in manifests if manifest_field(m, "installdir") == name]
                title, appid = name, None
                for m in mans:
                    n = manifest_field(m, "name")
                    if n:
                        title = n
                    mid = re.search(r"appmanifest_(\d+)\.acf$", m, re.IGNORECASE)
                    if mid:
                        appid = mid.group(1)
                    break
                paths = [folder] + mans
                items.append(Item("g_steam", title, paths, sum(path_size(p) for p in paths),
                                  appid=appid, home=folder, note=note))
        for sub in ("downloading", "temp"):
            p = os.path.join(lib, sub)
            if os.path.isdir(p):
                items.append(Item("g_steam", f"{T('unfinished')} ({sub})", [p], path_size(p),
                                  note=note))
    return items, appids, libs


# ---------- Roblox ----------
def roblox_dirs():
    return [os.path.join(p, "AppData", "Local", "Roblox") for _, p in user_profiles()]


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
            items.append(Item(group, f"{user}: {kind}, {T('version')} {v}", [vp],
                              path_size(vp), home=vp))
    return items


# ---------- Shortcuts ----------
def shortcut_dirs():
    """(folder, recursive, place) where shortcuts live."""
    dirs = [(r"C:\Users\Public\Desktop", False, "desktop"),
            (r"C:\ProgramData\Microsoft\Windows\Start Menu\Programs", True, "start")]
    for _, prof in user_profiles():
        dirs.append((os.path.join(prof, "Desktop"), False, "desktop"))
        for od in glob.glob(os.path.join(glob.escape(prof), "OneDrive*")):
            for sub in ("Desktop", "Робочий стіл", "Рабочий стол"):
                dirs.append((os.path.join(od, sub), False, "desktop"))
        dirs.append((os.path.join(prof, r"AppData\Roaming\Microsoft\Windows\Start Menu\Programs"),
                     True, "start"))
    return [d for d in dirs if os.path.isdir(d[0])]


def steam_appid_from_url(path):
    try:
        with open(path, encoding="utf-8", errors="ignore") as f:
            text = f.read(4096)
    except OSError:
        return ""
    m = re.search(r"steam://rungameid/(\d+)", text, re.IGNORECASE)
    if m and int(m.group(1)) < 2 ** 32:  # bigger ids are non-Steam game shortcuts
        return m.group(1)
    return ""


def resolve_lnk_targets(paths):
    """Ask Windows (WScript.Shell) for the target of each .lnk file."""
    if not paths:
        return {}
    fd, listing = tempfile.mkstemp(suffix=".txt", prefix="pcc_")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write("\n".join(paths))
    script = (
        "[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
        "$s=New-Object -ComObject WScript.Shell;"
        "Get-Content -LiteralPath '" + listing.replace("'", "''") + "' -Encoding UTF8 | "
        "ForEach-Object { try { $t=$s.CreateShortcut($_).TargetPath } catch { $t='' }; "
        "$_ + [char]9 + $t }"
    )
    result = {}
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive",
                            "-ExecutionPolicy", "Bypass", "-Command", script],
                           capture_output=True, creationflags=NO_WINDOW, timeout=90)
        for line in r.stdout.decode("utf-8", errors="replace").splitlines():
            if "\t" in line:
                p, t = line.split("\t", 1)
                result[p.lstrip("\ufeff").strip()] = t.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    finally:
        try:
            os.remove(listing)
        except OSError:
            pass
    return result


def scan_shortcuts():
    lnks, result = [], []
    for folder, recursive, place in shortcut_dirs():
        pattern = os.path.join(glob.escape(folder), "**", "*") if recursive \
            else os.path.join(glob.escape(folder), "*")
        for p in glob.glob(pattern, recursive=recursive):
            low = p.lower()
            if low.endswith(".lnk"):
                lnks.append((p, place))
            elif low.endswith(".url"):
                appid = steam_appid_from_url(p)
                if appid:
                    result.append(Shortcut(p, appid=appid, place=place))
    targets = resolve_lnk_targets([p for p, _ in lnks])
    for p, place in lnks:
        result.append(Shortcut(p, target=targets.get(p, ""), place=place))
    return result


def shortcut_target(s):
    return os.path.expandvars(s.target) if s.target else ""


def shortcut_note(s):
    user = user_of(s.path)
    place = T("place_" + s.place)
    return f"{place}, {user}" if user else place


def scan_broken_shortcuts(shortcuts, steam_appids):
    items = []
    for s in shortcuts:
        broken = False
        if s.appid:
            broken = s.appid not in steam_appids
        else:
            t = shortcut_target(s)
            if t.lower().endswith(".exe") and not t.startswith("\\\\"):
                drive = os.path.splitdrive(t)[0]
                broken = bool(drive) and os.path.isdir(drive + "\\") and not os.path.exists(t)
        if broken:
            name = os.path.splitext(os.path.basename(s.path))[0]
            items.append(Item("g_shortcuts", name, [s.path], path_size(s.path),
                              note=shortcut_note(s)))
    return items


def remove_empty_start_dirs(path):
    folder = os.path.dirname(path)
    while "\\start menu\\programs\\" in norm(folder) + "\\" and \
            not norm(folder).endswith("\\start menu\\programs"):
        try:
            if os.listdir(folder):
                break
            os.rmdir(folder)
        except OSError:
            break
        folder = os.path.dirname(folder)


def delete_shortcuts_for(shortcuts, roots, appids):
    """Delete shortcuts whose target was inside one of the removed folders."""
    removed = []
    for s in shortcuts:
        if not os.path.lexists(s.path):
            continue
        if s.appid:
            hit = s.appid in appids
        else:
            t = shortcut_target(s)
            hit = bool(t) and any(is_under(t, r) for r in roots) and not os.path.exists(t)
        if hit:
            try:
                os.remove(s.path)
                removed.append(s.path)
                remove_empty_start_dirs(s.path)
            except OSError:
                pass
    return removed


# ---------- Portable programs (no installer: GitHub, zip archives…) ----------
PROGRAM_FILES = (r"C:\Program Files", r"C:\Program Files (x86)")


def portable_root(exe):
    """Folder of the program that owns this .exe."""
    for pf in PROGRAM_FILES:
        if is_under(exe, pf):
            top = os.path.relpath(exe, pf).split(os.sep)[0]
            if top.lower().startswith(("microsoft", "windows", "common files", "internet explorer")):
                return None
            return os.path.join(pf, top)
    for _, prof in user_profiles():
        programs = os.path.join(prof, r"AppData\Local\Programs")
        if is_under(exe, programs):
            return os.path.join(programs, os.path.relpath(exe, programs).split(os.sep)[0])
    root = os.path.dirname(exe)
    while os.path.basename(root).lower() in ("bin", "bin64", "x64", "x86", "win64", "win32", "binaries"):
        root = os.path.dirname(root)
    return root


def scan_portable(shortcuts, homes, names, skip_roots):
    found = {}

    def registered(root, name):
        r = norm(root)
        if any(h == r or h.startswith(r + os.sep) or r.startswith(h + os.sep) for h in homes):
            return True
        for n in (simple_name(os.path.basename(root)), simple_name(name)):
            if len(n) >= 4 and any(n in rn or (len(rn) >= 4 and rn in n) for rn in names):
                return True
        return False

    def add(root, name, exe=None):
        if not root or is_protected_dir(root) or is_under(root, r"C:\Windows") \
                or is_under(root, r"C:\ProgramData"):
            return
        if any(is_under(root, s) or is_under(s, root) for s in skip_roots):
            return
        if registered(root, name):
            return
        entry = found.setdefault(norm(root), {"root": root, "name": name, "kill": set()})
        if exe:
            entry["kill"].add(os.path.basename(exe))

    for s in shortcuts:
        t = shortcut_target(s)
        if not t.lower().endswith(".exe") or t.startswith("\\\\") or not os.path.isfile(t):
            continue
        if "\\windowsapps\\" in norm(t):
            continue
        add(portable_root(t), os.path.splitext(os.path.basename(s.path))[0], t)

    for _, prof in user_profiles():
        programs = os.path.join(prof, r"AppData\Local\Programs")
        if os.path.isdir(programs):
            for d in os.listdir(programs):
                full = os.path.join(programs, d)
                if os.path.isdir(full) and d.lower() != "common":
                    add(full, d)

    items = []
    for e in found.values():
        user = user_of(e["root"])
        note = f"{T('portable')}, {user}" if user else T("portable")
        items.append(Item("g_installed", e["name"], [e["root"]], path_size(e["root"]),
                          home=e["root"], portable=True, kill=sorted(e["kill"]), note=note))
    return items


# ---------- .exe files ----------
def default_exe_dirs():
    dirs = []
    for _, profile in user_profiles():
        dirs += [os.path.join(profile, "Downloads"), os.path.join(profile, "Desktop")]
    return dirs


def scan_exe(dirs, skip_roots=()):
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
                if key in seen or any(is_under(full, s) for s in skip_roots):
                    continue
                seen.add(key)
                try:
                    size = os.path.getsize(full)
                except OSError:
                    size = 0
                items.append(Item("g_exe", full, [full], size))
    return items


# ---------- Personal files ----------
USER_FOLDERS = (("Desktop", "Робочий стіл"), ("Downloads", "Завантаження"), ("Documents", "Документи"),
                ("Pictures", "Зображення"), ("Videos", "Відео"), ("Music", "Музика"))
SKIP_DIRS = {"node_modules", "__pycache__", "venv", "$recycle.bin"}
ATTR_HIDDEN_SYSTEM = 0x2 | 0x4
ATTR_REPARSE = 0x400
ATTR_CLOUD = 0x1000 | 0x40000 | 0x400000  # OneDrive files that are not on this disk


@dataclass
class FileInfo:
    path: str
    size: int
    mtime: float
    newest: float  # changed or copied to this PC, whichever is later
    ident: tuple

    @property
    def stamp(self):
        return self.size, self.mtime


def user_folders(profile, names=USER_FOLDERS):
    """Desktop, Downloads and so on, including the ones moved into OneDrive."""
    found, seen = [], set()
    for base in [profile] + sorted(glob.glob(os.path.join(glob.escape(profile), "OneDrive*"))):
        for variants in names:
            for name in variants:
                d = os.path.join(base, name)
                if os.path.isdir(d) and norm(d) not in seen and not _is_reparse(d):
                    seen.add(norm(d))
                    found.append(d)
    return found


def _attrs(st):
    return getattr(st, "st_file_attributes", 0)


def _is_reparse(path):
    """Junctions and links. OneDrive folders are reparse points too, but not links."""
    try:
        st = os.lstat(path)
    except OSError:
        return True
    if stat.S_ISLNK(st.st_mode):
        return True
    return bool(_attrs(st) & ATTR_REPARSE) and getattr(st, "st_reparse_tag", 0) == 0xA0000003


def own_files():
    """The program itself and its log are never offered for deletion."""
    return {norm(sys.argv[0]), norm(sys.executable), norm(LOG_FILE)}


def list_user_files(profile):
    files, own = [], own_files()
    for folder in user_folders(profile):
        for root, subdirs, names in os.walk(folder):
            subdirs[:] = [d for d in subdirs if not d.startswith(".") and d.lower() not in SKIP_DIRS
                          and not _is_reparse(os.path.join(root, d))]
            for name in names:
                full = os.path.join(root, name)
                try:
                    st = os.lstat(full)
                except OSError:
                    continue
                if (not stat.S_ISREG(st.st_mode) or _attrs(st) & (ATTR_HIDDEN_SYSTEM | ATTR_CLOUD)
                        or norm(full) in own):
                    continue
                files.append(FileInfo(full, st.st_size, st.st_mtime,
                                      max(st.st_mtime, st.st_ctime), (st.st_dev, st.st_ino)))
    return files


def file_hash(path, limit=None):
    h = hashlib.sha256()
    left = limit
    with open(path, "rb") as f:
        while left is None or left > 0:
            chunk = f.read(1024 * 1024 if left is None else min(left, 1024 * 1024))
            if not chunk:
                break
            h.update(chunk)
            if left is not None:
                left -= len(chunk)
    return h.digest()


COPY_NAME = re.compile(r"(\(\d+\)|[ _-]+(копія|копия|copy)( ?\(\d+\))?)$", re.IGNORECASE)


def _keep_order(f):
    """The original is the file without “(1)” or “copy” in its name, then the oldest one."""
    stem = os.path.splitext(os.path.basename(f.path))[0].strip()
    return bool(COPY_NAME.search(stem)), f.mtime, len(f.path), f.path


def _split(files, key):
    groups = {}
    for f in files:
        try:
            groups.setdefault(key(f), []).append(f)
        except OSError:  # no access or the file is busy
            pass
    return [g for g in groups.values() if len(g) > 1]


def scan_duplicates(files):
    """Files with the same content inside one user's folders. Different users are never compared."""
    unique = list({f.ident: f for f in files}.values())  # hard links are one file, not copies
    items = []
    for same_size in _split([f for f in unique if f.size >= DUP_MIN_SIZE], lambda f: f.size):
        for same_start in _split(same_size, lambda f: file_hash(f.path, 65536)):
            for same in _split(same_start, lambda f: file_hash(f.path)):
                keep, *copies = sorted(same, key=_keep_order)
                for f in copies:
                    items.append(Item("g_dup", f.path, [f.path], f.size,
                                      note=T("copy_of", p=keep.path), keeper=keep.path,
                                      stamp=(f.stamp, keep.stamp)))
    return items


def scan_big_old(files):
    items, now = [], time.time()
    for f in files:
        days = (now - f.newest) / 86400
        old = days > OLD_DAYS and f.size >= OLD_MIN_SIZE
        if old or f.size >= BIG_SIZE:
            items.append(Item("g_big", f.path, [f.path], f.size,
                              note=T("big_old", n=int(days / 30.4)) if old else ""))
    return items


def scan_work(profile):
    """Everything lying on the Desktop and in Downloads, except shortcuts and .exe (they have own groups)."""
    items, own = [], own_files()
    for folder in user_folders(profile, USER_FOLDERS[:2]):
        try:
            names = os.listdir(folder)
        except OSError:
            continue
        for name in names:
            full = os.path.join(folder, name)
            try:
                st = os.lstat(full)
            except OSError:
                continue
            if (name.lower().endswith((".lnk", ".url", ".exe")) or _attrs(st) & ATTR_HIDDEN_SYSTEM
                    or _is_reparse(full) or any(is_under(o, full) for o in own)):
                continue
            items.append(Item("g_work", full, [full], path_size(full)))
    return items


def scan_personal():
    dup, big, work = [], [], []
    for _, profile in user_profiles():
        files = list_user_files(profile)
        dup += scan_duplicates(files)
        big += scan_big_old(files)
        work += scan_work(profile)
    for items in (dup, big, work):
        items.sort(key=lambda i: -i.size)
    return dup + big + work


def duplicate_problem(it, doomed):
    """Why a duplicate must not be deleted now ('' if it is safe). doomed: all paths chosen for deletion."""
    try:
        now = tuple((st.st_size, st.st_mtime) for st in (os.stat(it.paths[0]), os.stat(it.keeper)))
    except OSError:
        return "last_copy"
    if any(is_under(it.keeper, p) for p in doomed):
        return "last_copy"
    return "" if now == it.stamp else "changed"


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


def scan_all(steam_path, extra_dirs):
    installed, homes, names = scan_installed_programs()
    steam_items, appids, libs = scan_steam(steam_path)
    roblox = scan_roblox()
    shortcuts = scan_shortcuts()
    portable = scan_portable(shortcuts, homes, names, libs + [steam_path] + roblox_dirs())
    broken = scan_broken_shortcuts(shortcuts, appids)
    exe = scan_exe(default_exe_dirs() + list(extra_dirs), [p.home for p in portable])
    personal = scan_personal()
    temp = scan_temp()
    programs = sorted(installed + portable, key=lambda i: i.label.lower())
    items = programs + steam_items + roblox + broken + exe + personal + temp
    items.sort(key=lambda i: GROUP_ORDER.index(i.group))
    return items, shortcuts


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
                try:
                    os.remove(p)
                except PermissionError:
                    os.chmod(p, stat.S_IWRITE)
                    os.remove(p)
        except OSError as e:
            failed.append(f"{p} ({e.strerror or e})")
    return failed


def recycle_paths(paths):
    """Moves files to the Recycle Bin. Windows itself asks if something does not fit there."""
    import ctypes
    from ctypes import wintypes

    class FileOp(ctypes.Structure):
        _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT), ("pFrom", wintypes.LPCWSTR),
                    ("pTo", wintypes.LPCWSTR), ("fFlags", ctypes.c_uint16), ("aborted", wintypes.BOOL),
                    ("mappings", ctypes.c_void_p), ("title", wintypes.LPCWSTR)]

    # ALLOWUNDO | NOCONFIRMATION | SILENT | NOERRORUI | WANTNUKEWARNING
    flags = 0x40 | 0x10 | 0x4 | 0x400 | 0x4000
    failed = []
    for p in paths:
        if not os.path.lexists(p):
            continue
        buf = ctypes.create_unicode_buffer(os.path.abspath(p) + "\0")  # the list ends with two zeros
        op = FileOp(None, 3, ctypes.cast(buf, wintypes.LPCWSTR), None, flags, False, None, None)
        code = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
        if code or op.aborted or os.path.lexists(p):
            failed.append(f"{p} ({T('partial') if os.path.isdir(p) else code})")
    return failed


def run_uninstall(cmd):
    # For MSI packages, replace MsiExec /I (install) with /X (uninstall)
    if "msiexec" in cmd.lower():
        cmd = re.sub(r"/I", "/X", cmd, count=1, flags=re.IGNORECASE)
    subprocess.run(cmd, shell=True)


def kill_processes(names):
    for n in names:
        subprocess.run(["taskkill", "/im", n, "/f"], capture_output=True, creationflags=NO_WINDOW)


# ---------- Look and feel ----------
PALETTE = {
    "light": {"bg": "#f3f3f3", "card": "#ffffff", "border": "#e3e3e3", "fg": "#1b1b1b",
              "muted": "#616161", "accent": "#005fb8", "danger": "#c42b1c"},
    "dark": {"bg": "#202020", "card": "#2b2b2b", "border": "#3a3a3a", "fg": "#f3f3f3",
             "muted": "#a8a8a8", "accent": "#60cdff", "danger": "#ff99a4"},
}
FONT = "Segoe UI"


def blend(c1, c2, t):
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b))


def windows_dark_mode():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            return winreg.QueryValueEx(k, "AppsUseLightTheme")[0] == 0
    except (OSError, AttributeError):
        return False


def set_titlebar(win, dark):
    """Dark or light window title bar on Windows 10/11."""
    try:
        import ctypes
        win.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(win.winfo_id())
        value = ctypes.c_int(1 if dark else 0)
        for attr in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE (new / old builds)
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(value), 4) == 0:
                break
    except Exception:
        pass


def app_icon(master, c):
    """Small broom-and-sparkle window icon drawn in code."""
    img = tk.PhotoImage(master=master, width=32, height=32)
    bg, accent = c["card"], c["accent"]
    img.put(bg, to=(0, 0, 32, 32))
    for i in range(16):  # handle
        img.put(c["muted"], to=(22 - i, 4 + i, 25 - i, 6 + i))
    img.put(accent, to=(4, 18, 16, 28))  # brush
    for x in range(4, 16, 3):
        img.put(bg, to=(x, 25, x + 1, 28))
    img.put(accent, to=(24, 20, 26, 28))  # sparkle
    img.put(accent, to=(21, 23, 29, 25))
    return img


# ---------- Interface ----------
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        global LANG
        self.settings = load_settings()
        LANG = self.settings.get("lang") or default_language()
        self.geometry(f"860x{min(780, self.winfo_screenheight() - 90)}")
        self.minsize(660, 560)
        self.steam_path = find_steam_path()
        self.items, self.shortcuts = [], []
        self.vars, self.group_vars, self.group_boxes, self.cards = {}, {}, {}, {}
        self.expanded = set()
        self._bulk = False
        self._result = None
        self.scanning = False
        self.settings_win = None
        fams = set(tkfont.families(self))
        self.icon_font = next((f for f in ("Segoe Fluent Icons", "Segoe MDL2 Assets") if f in fams), None)
        self.apply_theme()
        self._build()
        self.after(100, self.refresh)

    # ----- theme -----
    def theme_mode(self):
        t = self.settings.get("theme", "system")
        if t == "system":
            return "dark" if windows_dark_mode() else "light"
        return t

    def apply_theme(self):
        mode = self.theme_mode()
        self.dark = mode == "dark"
        c = self.c = dict(PALETTE[mode])
        c["fade1"] = blend(c["fg"], c["card"], 0.45)
        c["fade2"] = blend(c["fg"], c["card"], 0.75)
        style = ttk.Style(self)
        if sv_ttk:
            sv_ttk.set_theme(mode)
        else:
            style.theme_use("clam")
            style.configure(".", background=c["bg"], foreground=c["fg"], fieldbackground=c["card"],
                            bordercolor=c["border"], font=(FONT, 10))
            style.configure("TButton", padding=(12, 6))
            style.configure("Accent.TButton", background=c["accent"],
                            foreground="#000000" if self.dark else "#ffffff")
        self.configure(bg=c["bg"])
        style.configure("App.TFrame", background=c["bg"])
        style.configure("App.TLabel", background=c["bg"], foreground=c["fg"], font=(FONT, 10))
        style.configure("Muted.TLabel", background=c["bg"], foreground=c["muted"], font=(FONT, 10))
        style.configure("Heading.TLabel", background=c["bg"], foreground=c["fg"], font=(FONT, 20, "bold"))
        style.configure("Section.TLabel", background=c["bg"], foreground=c["fg"], font=(FONT, 12, "bold"))
        style.configure("Warn.TLabel", background=c["bg"], foreground=c["danger"], font=(FONT, 10))
        style.configure("App.TCheckbutton", background=c["bg"], foreground=c["fg"])
        style.configure("App.TRadiobutton", background=c["bg"], foreground=c["fg"])
        style.configure("Card.TLabel", background=c["card"], foreground=c["fg"], font=(FONT, 10))
        style.configure("CardMuted.TLabel", background=c["card"], foreground=c["muted"], font=(FONT, 9))
        style.configure("CardTitle.TLabel", background=c["card"], foreground=c["fg"], font=(FONT, 13, "bold"))
        style.configure("Fade1.TLabel", background=c["card"], foreground=c["fade1"], font=(FONT, 10))
        style.configure("Fade2.TLabel", background=c["card"], foreground=c["fade2"], font=(FONT, 10))
        style.configure("Card.TCheckbutton", background=c["card"], foreground=c["fg"])
        style.configure("Icon.TButton", font=(self.icon_font or FONT, 13 if self.icon_font else 14),
                        padding=(8, 6))
        try:
            self._icon = app_icon(self, c)
            self.iconphoto(True, self._icon)
        except tk.TclError:
            pass
        set_titlebar(self, self.dark)

    def glyph(self, name):
        glyphs = {"settings": ("\ue713", "⚙"), "refresh": ("\ue72c", "⟳")}
        return glyphs[name][0 if self.icon_font else 1]

    # ----- layout -----
    def _build(self):
        c = self.c
        self.title(T("title"))

        header = ttk.Frame(self, style="App.TFrame", padding=(24, 18, 24, 6))
        header.pack(fill="x")
        titles = ttk.Frame(header, style="App.TFrame")
        titles.pack(side="left", fill="x", expand=True)
        ttk.Label(titles, text=T("heading"), style="Heading.TLabel").pack(anchor="w")
        self.status = tk.StringVar(value=T("scanning"))
        ttk.Label(titles, textvariable=self.status, style="Muted.TLabel").pack(anchor="w", pady=(2, 0))
        ttk.Button(header, text=self.glyph("settings"), style="Icon.TButton", width=3,
                   command=self.open_settings).pack(side="right")
        ttk.Button(header, text=self.glyph("refresh"), style="Icon.TButton", width=3,
                   command=self.refresh).pack(side="right", padx=(0, 6))

        if not is_admin():
            ttk.Label(self, text=T("no_admin"), style="Warn.TLabel", wraplength=780,
                      padding=(24, 0, 24, 4)).pack(fill="x")

        footer = ttk.Frame(self, style="App.TFrame", padding=(24, 10, 24, 18))
        footer.pack(side="bottom", fill="x")
        self.summary = tk.StringVar(value=T("none_selected"))
        ttk.Label(footer, textvariable=self.summary, style="App.TLabel").pack(side="left")
        self.delete_btn = ttk.Button(footer, text=T("delete"), style="Accent.TButton",
                                     command=self.delete_selected)
        self.delete_btn.pack(side="right")
        self.clear_btn = ttk.Button(footer, text=T("clear"), command=self.clear_selection)
        self.clear_btn.pack(side="right", padx=(0, 8))

        body = ttk.Frame(self, style="App.TFrame")
        body.pack(fill="both", expand=True, padx=(18, 8))
        self.canvas = tk.Canvas(body, highlightthickness=0, borderwidth=0, bg=c["bg"])
        sb = ttk.Scrollbar(body, orient="vertical", command=self.canvas.yview)
        self.inner = tk.Frame(self.canvas, bg=c["bg"])
        self.inner.bind("<Configure>",
                        lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.win = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.bind("<Configure>", self._on_canvas_resize)
        self.canvas.configure(yscrollcommand=sb.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.canvas.bind("<Enter>", lambda e: self.bind_all("<MouseWheel>", self._on_wheel))
        self.canvas.bind("<Leave>", lambda e: self.unbind_all("<MouseWheel>"))
        self.update_summary()

    def _on_canvas_resize(self, event):
        self.canvas.itemconfigure(self.win, width=event.width)

    def _on_wheel(self, event):
        if self.inner.winfo_height() > self.canvas.winfo_height():
            self.canvas.yview_scroll(int(-event.delta / 120), "units")

    def rebuild(self, rescan=False):
        for w in self.winfo_children():
            if w is not self.settings_win:
                w.destroy()
        self.apply_theme()
        self._build()
        if rescan or not self.items:
            self.refresh()
        else:
            self.render()

    # ----- scanning -----
    def refresh(self):
        if self.scanning:
            self.show_loading()
            return
        self.scanning = True
        self._result = None
        self.show_loading()
        extra = list(self.settings.get("extra_dirs", []))

        def work():
            try:
                self._result = scan_all(self.steam_path, extra)
            except Exception as e:  # keep the window alive whatever happens
                self._result = e

        threading.Thread(target=work, daemon=True).start()
        self.after(150, self._poll_scan)

    def show_loading(self):
        for w in self.inner.winfo_children():
            w.destroy()
        box = tk.Frame(self.inner, bg=self.c["bg"])
        box.pack(fill="x", pady=80)
        bar = ttk.Progressbar(box, mode="indeterminate", length=260)
        bar.pack()
        bar.start(12)
        self.status.set(T("scanning"))
        self.config(cursor="watch")

    def _poll_scan(self):
        if self._result is None:
            self.after(150, self._poll_scan)
            return
        res, self._result = self._result, None
        self.scanning = False
        self.config(cursor="")
        if isinstance(res, Exception):
            log(f"Scan error: {res!r}")
            items, shortcuts = [], []
            self.status.set(T("scan_error", e=res))
        else:
            items, shortcuts = res
        old = self.vars
        self.items, self.shortcuts = items, shortcuts
        self.vars = {}
        for it in items:
            var = old.get(it.key)
            if var is None:
                var = tk.BooleanVar(self, value=False)
                var.trace_add("write", lambda *_, g=it.group: self.on_item_toggle(g))
            self.vars[it.key] = var
        self.render()
        if not isinstance(res, Exception):
            self.status.set(T("found", n=len(items), size=fmt_size(total_size(items))))

    # ----- list -----
    def group_items(self, g):
        return [it for it in self.items if it.group == g]

    def render(self):
        for w in self.inner.winfo_children():
            w.destroy()
        self.cards, self.group_boxes = {}, {}
        groups = [g for g in GROUP_ORDER if any(it.group == g for it in self.items)]
        if not groups:
            ttk.Label(self.inner, text=T("nothing"), style="Muted.TLabel").pack(anchor="w", pady=20)
        for g in groups:
            card = tk.Frame(self.inner, bg=self.c["card"], highlightthickness=1,
                            highlightbackground=self.c["border"], padx=18, pady=14)
            card.pack(fill="x", pady=(0, 12), padx=(0, 6))
            self.cards[g] = card
            self.fill_card(g)
        self.update_summary()

    def fill_card(self, g):
        c, card = self.c, self.cards[g]
        for w in card.winfo_children():
            w.destroy()
        items = self.group_items(g)
        expanded = g in self.expanded or len(items) <= VISIBLE_ROWS

        head = tk.Frame(card, bg=c["card"])
        head.pack(fill="x", pady=(0, 8))
        ttk.Label(head, text=T(g), style="CardTitle.TLabel").pack(side="left")
        ttk.Label(head, text=f"{len(items)} · {fmt_size(sum(i.size for i in items))}",
                  style="CardMuted.TLabel").pack(side="left", padx=(10, 0), pady=(3, 0))
        gvar = self.group_vars.get(g) or tk.BooleanVar(self, value=False)
        self.group_vars[g] = gvar
        box = ttk.Checkbutton(head, text=T("select_all"), variable=gvar, style="Card.TCheckbutton",
                              command=lambda: self.toggle_group(g))
        box.pack(side="right")
        self.group_boxes[g] = box
        self.sync_group(g)

        wrap = max(260, self.canvas.winfo_width() - 260)
        shown = items if expanded else items[:VISIBLE_ROWS]
        for idx, it in enumerate(shown):
            fade = ""
            if not expanded and idx == VISIBLE_ROWS - 2:
                fade = "Fade1.TLabel"
            elif not expanded and idx == VISIBLE_ROWS - 1:
                fade = "Fade2.TLabel"
            self._row(card, it, wrap, fade)

        if len(items) > VISIBLE_ROWS:
            text = T("collapse") if g in self.expanded else T("show_all", n=len(items) - VISIBLE_ROWS)
            link = tk.Label(card, text=text, bg=c["card"], fg=c["accent"], cursor="hand2",
                            font=(FONT, 10, "bold"))
            link.pack(pady=(8, 0))
            link.bind("<Button-1>", lambda e: self.toggle_expand(g))

    def _row(self, card, it, wrap, fade):
        var = self.vars[it.key]
        row = tk.Frame(card, bg=self.c["card"])
        row.pack(fill="x", pady=1)
        ttk.Checkbutton(row, variable=var, style="Card.TCheckbutton").pack(side="left", anchor="n")
        ttk.Label(row, text=fmt_size(it.size), style=fade or "CardMuted.TLabel").pack(side="right", anchor="n", pady=(2, 0))
        text = it.label + (f"   ·  {it.note}" if it.note else "")
        name = ttk.Label(row, text=text, style=fade or "Card.TLabel", wraplength=wrap, cursor="hand2")
        name.pack(side="left", fill="x", padx=(2, 8))
        name.bind("<Button-1>", lambda e: var.set(not var.get()))

    def toggle_expand(self, g):
        if g in self.expanded:
            self.expanded.discard(g)
        else:
            self.expanded.add(g)
        self.fill_card(g)
        if g not in self.expanded:  # keep the collapsed card in view
            self.update_idletasks()
            card = self.cards[g]
            total = max(1, self.inner.winfo_height())
            self.canvas.yview_moveto(max(0, card.winfo_y() - 10) / total)

    # ----- selection -----
    def on_item_toggle(self, g):
        if self._bulk:
            return
        self.sync_group(g)
        self.update_summary()

    def sync_group(self, g):
        items = self.group_items(g)
        n = sum(1 for it in items if self.vars[it.key].get())
        gvar, box = self.group_vars.get(g), self.group_boxes.get(g)
        if gvar is None:
            return
        gvar.set(bool(items) and n == len(items))
        if box is not None and box.winfo_exists():
            box.state(["alternate"] if 0 < n < len(items) else ["!alternate"])

    def toggle_group(self, g):
        value = self.group_vars[g].get()
        self._bulk = True
        for it in self.group_items(g):
            self.vars[it.key].set(value)
        self._bulk = False
        self.sync_group(g)
        self.update_summary()

    def clear_selection(self):
        self._bulk = True
        for var in self.vars.values():
            var.set(False)
        self._bulk = False
        for g in list(self.group_vars):
            self.sync_group(g)
        self.update_summary()

    def chosen(self):
        return [it for it in self.items if self.vars[it.key].get()]

    def update_summary(self):
        chosen = self.chosen()
        if chosen:
            self.summary.set(T("selected", n=len(chosen), size=fmt_size(total_size(chosen))))
        else:
            self.summary.set(T("none_selected"))
        state = ["!disabled"] if chosen else ["disabled"]
        self.delete_btn.state(state)
        self.clear_btn.state(state)

    # ----- settings panel -----
    def open_settings(self):
        if self.settings_win is not None and self.settings_win.winfo_exists():
            self.settings_win.lift()
            return
        c = self.c
        w = self.settings_win = tk.Toplevel(self)
        w.title(T("settings"))
        w.configure(bg=c["bg"])
        w.transient(self)
        w.resizable(False, False)
        w.geometry(f"+{max(0, self.winfo_rootx() - 20)}+{self.winfo_rooty() + 40}")
        set_titlebar(w, self.dark)

        page = ttk.Frame(w, style="App.TFrame", padding=(24, 20))
        page.pack(fill="both", expand=True)
        ttk.Label(page, text=T("settings"), style="Heading.TLabel").pack(anchor="w", pady=(0, 6))
        # two columns, so that the window fits a 1366×768 screen
        columns = ttk.Frame(page, style="App.TFrame")
        columns.pack(fill="both", expand=True)
        frm = ttk.Frame(columns, style="App.TFrame")
        frm.pack(side="left", anchor="n")
        about = ttk.Frame(columns, style="App.TFrame")
        about.pack(side="left", anchor="n", padx=(36, 0))

        def section(key, parent=frm):
            ttk.Label(parent, text=T(key), style="Section.TLabel").pack(anchor="w", pady=(14, 6))

        # Appearance
        section("s_view")
        row = ttk.Frame(frm, style="App.TFrame")
        row.pack(fill="x", pady=2)
        ttk.Label(row, text=T("lang_label"), style="App.TLabel", width=10).pack(side="left")
        lang_box = ttk.Combobox(row, state="readonly", width=16, values=list(LANG_NAMES.values()))
        lang_box.set(LANG_NAMES[LANG])
        lang_box.pack(side="left")
        lang_box.bind("<<ComboboxSelected>>", lambda e: self.set_language(lang_box.get()))

        row = ttk.Frame(frm, style="App.TFrame")
        row.pack(fill="x", pady=(8, 2))
        ttk.Label(row, text=T("theme_label"), style="App.TLabel", width=10).pack(side="left")
        theme_var = tk.StringVar(w, value=self.settings.get("theme", "system"))
        for value in ("light", "dark", "system"):
            ttk.Radiobutton(row, text=T("theme_" + value), value=value, variable=theme_var,
                            style="App.TRadiobutton",
                            command=lambda: self.set_theme(theme_var.get())).pack(side="left", padx=(0, 12))

        # Cleaning
        section("s_clean")
        auto_var = tk.BooleanVar(w, value=self.settings.get("auto_shortcuts", True))

        def on_auto():
            self.settings["auto_shortcuts"] = auto_var.get()
            save_settings(self.settings)

        ttk.Checkbutton(frm, text=T("auto_shortcuts"), variable=auto_var, style="App.TCheckbutton",
                        command=on_auto).pack(anchor="w")
        bin_var = tk.BooleanVar(w, value=self.settings.get("to_bin", True))

        def on_bin():
            self.settings["to_bin"] = bin_var.get()
            save_settings(self.settings)

        ttk.Checkbutton(frm, text=T("to_bin"), variable=bin_var, style="App.TCheckbutton",
                        command=on_bin).pack(anchor="w", pady=(4, 0))
        ttk.Label(frm, text=T("exe_dirs"), style="App.TLabel").pack(anchor="w", pady=(10, 2))
        ttk.Label(frm, text=T("no_dirs"), style="Muted.TLabel", wraplength=460).pack(anchor="w")
        lst = tk.Listbox(frm, height=3, width=60, activestyle="none", relief="flat",
                         highlightthickness=1, highlightbackground=c["border"], bg=c["card"],
                         fg=c["fg"], selectbackground=c["accent"],
                         selectforeground="#000000" if self.dark else "#ffffff", font=(FONT, 9))
        lst.pack(fill="x", pady=(6, 6))
        for d in self.settings.get("extra_dirs", []):
            lst.insert("end", d)
        btns = ttk.Frame(frm, style="App.TFrame")
        btns.pack(anchor="w")

        def add_dir():
            d = filedialog.askdirectory(title=T("pick_folder"), parent=w)
            if d and d not in self.settings["extra_dirs"]:
                d = os.path.normpath(d)
                self.settings["extra_dirs"].append(d)
                save_settings(self.settings)
                lst.insert("end", d)
                self.refresh()

        def remove_dir():
            sel = lst.curselection()
            if sel:
                d = lst.get(sel[0])
                lst.delete(sel[0])
                if d in self.settings["extra_dirs"]:
                    self.settings["extra_dirs"].remove(d)
                    save_settings(self.settings)
                    self.refresh()

        ttk.Button(btns, text=T("add"), command=add_dir).pack(side="left")
        ttk.Button(btns, text=T("remove"), command=remove_dir).pack(side="left", padx=(8, 0))

        # About
        section("s_about", about)
        ttk.Label(about, text=T("about"), style="App.TLabel", wraplength=400,
                  justify="left").pack(anchor="w")
        for rule in STR[LANG]["rules"]:
            ttk.Label(about, text="•  " + rule, style="Muted.TLabel", wraplength=390,
                      justify="left").pack(anchor="w", padx=(4, 0), pady=(3, 0))
        gh = tk.Label(about, text="★  " + T("github"), bg=c["bg"], fg=c["accent"], cursor="hand2",
                      font=(FONT, 10, "bold"))
        gh.pack(anchor="w", pady=(12, 0))
        gh.bind("<Button-1>", lambda e: webbrowser.open(REPO_URL))
        bottom = ttk.Frame(page, style="App.TFrame")
        bottom.pack(fill="x", pady=(14, 0))
        ttk.Label(bottom, text=T("version_label", v=APP_VERSION), style="Muted.TLabel").pack(side="left")
        if os.path.exists(LOG_FILE):
            lg = tk.Label(bottom, text=T("open_log"), bg=c["bg"], fg=c["accent"], cursor="hand2",
                          font=(FONT, 9))
            lg.pack(side="left", padx=(14, 0))
            lg.bind("<Button-1>", lambda e: os.startfile(LOG_FILE))
        ttk.Button(bottom, text=T("close"), style="Accent.TButton",
                   command=w.destroy).pack(side="right")
        w.bind("<Escape>", lambda e: w.destroy())

    def _reopen_settings(self):
        if self.settings_win is not None and self.settings_win.winfo_exists():
            self.settings_win.destroy()
        self.settings_win = None
        self.after(50, self.open_settings)

    def set_language(self, name):
        global LANG
        code = next(k for k, v in LANG_NAMES.items() if v == name)
        if code == LANG:
            return
        LANG = code
        self.settings["lang"] = code
        save_settings(self.settings)
        self.rebuild(rescan=True)
        self._reopen_settings()

    def set_theme(self, value):
        self.settings["theme"] = value
        save_settings(self.settings)
        self.rebuild()
        self._reopen_settings()

    # ----- deletion -----
    def ask_password(self):
        pw = simpledialog.askstring(T("pw_title"), T("pw_prompt"), show="*", parent=self)
        if pw is None:
            return False
        if hashlib.sha256(pw.encode("utf-8")).hexdigest() != PASSWORD_HASH.lower():
            messagebox.showerror(T("pw_title"), T("pw_wrong"), parent=self)
            return False
        return True

    def delete_selected(self):
        chosen = self.chosen()
        if not chosen or self.scanning:
            return
        if not is_admin():
            messagebox.showerror(T("need_admin_title"), T("need_admin"), parent=self)
            return
        if PASSWORD_HASH and not self.ask_password():
            return

        names = "\n".join(f"• {it.label}" for it in chosen[:20])
        if len(chosen) > 20:
            names += "\n" + T("more", n=len(chosen) - 20)
        auto = self.settings.get("auto_shortcuts", True)
        note = ""
        if any(it.uninstall for it in chosen):
            note += "\n\n" + T("note_uninstall")
        if any(it.portable for it in chosen):
            note += "\n\n" + T("note_portable")
        if any(it.group in GAME_GROUPS for it in chosen):
            note += "\n\n" + T("note_kill")
        to_bin = self.settings.get("to_bin", True) and any(it.group in FILE_GROUPS for it in chosen)
        if to_bin:
            note += "\n\n" + T("note_bin")
            if any(it.group not in FILE_GROUPS for it in chosen):
                note += "\n\n" + T("note_forever")
        if auto and any(it.group not in FILE_GROUPS - {"g_exe"} | {"g_temp"} for it in chosen):
            note += "\n\n" + T("note_shortcuts")
        if not messagebox.askyesno(T("confirm_title"), T("confirm_bin" if to_bin else "confirm", names=names, note=note),
                                   icon="warning", parent=self):
            return

        self.config(cursor="watch")
        self.status.set(T("deleting"))
        self.update_idletasks()

        if any(it.group in GAME_GROUPS for it in chosen):
            kill_processes(STEAM_PROCESSES + ROBLOX_PROCESSES)

        failed, roots, appids = [], [], set()
        remove_files = recycle_paths if to_bin else delete_paths
        doomed = [p for it in chosen for p in it.paths]
        for it in chosen:
            if it.uninstall:
                run_uninstall(it.uninstall)
                if it.home:
                    roots.append(it.home)
            elif it.portable:
                root = it.paths[0]
                if is_protected_dir(root) or is_under(root, r"C:\Windows"):
                    failed.append(f"{root} ({T('blocked')})")
                    continue
                kill_processes(it.kill)
                failed += delete_paths([root])
                roots.append(root)
            elif it.group == "g_exe":
                for p in it.paths:
                    if is_system_path(p) or not p.lower().endswith(".exe"):
                        failed.append(f"{p} ({T('blocked')})")
                    else:
                        failed += remove_files([p])
                        roots.append(p)
            elif it.group in FILE_GROUPS:
                problem = duplicate_problem(it, doomed) if it.keeper and os.path.lexists(it.paths[0]) else ""
                if problem:
                    failed.append(f"{it.paths[0]} ({T(problem)})")
                elif not any(is_system_path(p) for p in it.paths):
                    failed += remove_files(it.paths)
            else:
                failed += delete_paths(it.paths)
                roots += [p for p in it.paths if it.group != "g_temp"]
                if it.appid:
                    appids.add(it.appid)

        removed_links = []
        if auto:
            self._wait_for_uninstallers([it.home for it in chosen if it.uninstall and it.home])
            removed_links = delete_shortcuts_for(self.shortcuts, roots, appids)

        log("Selected: " + "; ".join(it.label for it in chosen))
        if removed_links:
            log("Shortcuts removed: " + "; ".join(removed_links))
        if failed:
            log("Failed: " + "; ".join(failed))
        self.config(cursor="")

        extra = ("\n\n" + T("done_shortcuts", n=len(removed_links))) if removed_links else ""
        if failed:
            messagebox.showwarning(T("done_err_title"),
                                   T("done_err", items="\n".join(failed[:15])) + extra, parent=self)
        else:
            messagebox.showinfo(T("done_title"), T("done") + extra, parent=self)
        self.clear_selection()
        self.refresh()

    def _wait_for_uninstallers(self, homes, timeout=25):
        """Many uninstallers return at once and keep working in the background.
        Wait a little until the programs' files are gone, so their shortcuts can go too."""
        watched = [shortcut_target(s) for s in self.shortcuts
                   if s.target and any(is_under(shortcut_target(s), h) for h in homes)]
        deadline = time.time() + timeout
        while watched and time.time() < deadline:
            if not any(os.path.exists(t) for t in watched):
                break
            self.update()
            time.sleep(0.3)


if __name__ == "__main__":
    if os.name != "nt":
        print("PC Cleaner runs on Windows only.")
        sys.exit(1)
    try:  # crisp text on high-DPI screens
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    App().mainloop()
