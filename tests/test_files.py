"""Checks duplicates, large/old files, work folders and the Recycle Bin on throwaway files."""
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import pc_cleaner as app

app.LANG = "en"
app.BIG_SIZE = 1024 * 1024
root = Path(tempfile.mkdtemp(dir=Path.home()))
ann, bob = root / "Ann", root / "Bob"
app.user_profiles = lambda: [("Ann", str(ann)), ("Bob", str(bob))]


def put(path, data, age_days=0):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    t = time.time() - age_days * 86400
    os.utime(path, (t, t))
    return str(path)


essay = os.urandom(20000)
original = put(ann / "Documents/essay.docx", essay, 1)
copy1 = put(ann / "Downloads/essay (1).docx", essay, 5)      # older, but its name says "copy"
copy2 = put(ann / "Desktop/Урок & робота/essay — копія.docx", essay)
put(bob / "Documents/essay.docx", essay)                     # another user: not a duplicate
put(ann / "Documents/same_size.docx", os.urandom(20000))     # same size, other content
put(ann / "Documents/tail.bin", essay[:-1] + bytes([essay[-1] ^ 1]))
put(ann / "Documents/small_a.txt", b"x" * 100)
put(ann / "Documents/small_b.txt", b"x" * 100)               # too small
put(ann / "Documents/.git/blob", essay)                      # project internals
video = put(ann / "Videos/film.mp4", os.urandom(1024 * 1024 + 1))
put(ann / "Desktop/game.exe", b"MZ")
put(ann / "Desktop/link.lnk", b"L")

items = app.scan_personal()
by = lambda g: {i.paths[0]: i for i in items if i.group == g}
dup = by("g_dup")
assert set(dup) == {copy1, copy2}, dup.keys()
assert all(i.keeper == original for i in dup.values())
assert set(by("g_big")) == {video}
assert set(by("g_work")) == {copy1, str(ann / "Desktop/Урок & робота")}, by("g_work").keys()

# a file shown in several categories is counted once
both = [dup[copy2], by("g_work")[str(ann / "Desktop/Урок & робота")]]
assert app.total_size(both) == len(essay)
assert app.total_size([dup[copy1], by("g_work")[copy1]]) == len(essay)

# the last copy is never deleted
assert app.duplicate_problem(dup[copy1], [copy1]) == ""
assert app.duplicate_problem(dup[copy1], [copy1, original]) == "last_copy"
assert app.duplicate_problem(dup[copy1], [copy1, str(ann / "Documents")]) == "last_copy"
put(Path(original), b"edited after the scan")
assert app.duplicate_problem(dup[copy1], [copy1]) == "changed"
os.remove(original)
assert app.duplicate_problem(dup[copy1], [copy1]) == "last_copy"

if os.name == "nt":
    import ctypes

    class Info(ctypes.Structure):
        _fields_ = [("cb", ctypes.c_uint32), ("size", ctypes.c_int64), ("count", ctypes.c_int64)]

    def in_bin():
        info = Info(ctypes.sizeof(Info))
        ctypes.windll.shell32.SHQueryRecycleBinW(str(root)[:3], ctypes.byref(info))
        return info.count

    before = in_bin()
    folder = str(ann / "Desktop/Урок & робота")
    assert app.recycle_paths([copy1, folder, str(root / "missing.txt")]) == []
    assert not os.path.exists(copy1) and not os.path.exists(folder)
    assert in_bin() == before + 2, (before, in_bin())
    with open(video, "rb"):  # a busy file is reported, not lost
        assert app.recycle_paths([video]) and os.path.exists(video)
# related files: AppData leftovers, installers and shortcuts are attached to their program
zen_home = put(ann / "AppData/Local/Programs/zen/zen.exe", b"MZ")
zen_data = ann / "AppData/Roaming/zen"
put(zen_data / "profiles.ini", b"x")
fox_data = ann / "AppData/Roaming/Mozilla/Firefox"
put(fox_data / "profiles.ini", b"x")
put(ann / "AppData/Roaming/Mozilla/Extensions/a.txt", b"x")        # Mozilla itself is not Firefox
put(ann / "AppData/Local/Microsoft/zen/x.txt", b"x")               # Windows folders are never offered
setup = put(ann / "Downloads/ZenSetup-1.2_x64.exe", b"MZ")
fox_setup = put(ann / "Downloads/Firefox Installer.exe", b"MZ")
put(ann / "Downloads/notes.zip", b"PK")                              # fits nobody
link = put(ann / "Desktop/Zen.lnk", b"L")
zen = app.Item("g_installed", "Zen Browser", [os.path.dirname(zen_home)], 1,
               home=os.path.dirname(zen_home), portable=True)
fox = app.Item("g_installed", "Mozilla Firefox (x64 uk)", [], 1, uninstall="x")
exe_items = app.scan_exe([str(ann / "Downloads")])
app.scan_related([zen, fox], [app.Shortcut(link, target=zen_home, place="desktop")], exe_items)
got = lambda p: {(c.group, c.paths[0]) for c in p.related}
assert got(zen) == {("r_appdata", str(zen_data)), ("g_exe", setup), ("r_shortcut", link)}, got(zen)
assert got(fox) == {("r_appdata", str(fox_data)), ("g_exe", fox_setup)}, got(fox)
assert next(c for c in zen.related if c.paths[0] == setup) in exe_items  # same item, same tick box
assert all(c.parent is zen for c in zen.related if c.group in app.RELATED_GROUPS)
assert app.name_key("ZenSetup-1.2_x64") == "zen" and app.name_key("GIMP 2.10.38") == "gimp"
assert app.program_gone(zen) is False
app.delete_paths([os.path.dirname(zen_home)])
assert app.program_gone(zen) is True

app.delete_paths([str(root)])
print("OK")
