<img src="assets/logo.png" width="72" alt="">

# PC Cleaner

**English** · [Українська](README.uk.md)

A tool for computer science teachers: quickly remove unneeded games, programs and `.exe` files from school PCs.

**Features**
- Steam games (from every library on every drive), Roblox player and Roblox Studio — for all Windows accounts.
- Installed programs via their official uninstaller, including ones installed "for this user only" in student accounts.
- Portable programs without an installer (from GitHub, archives) — found through shortcuts and `AppData\Local\Programs`, removed with their folder.
- Shortcuts: removes shortcuts of deleted programs from the desktop and Start menu and lists shortcuts that lead nowhere.
- Related files: choosing a program or game also ticks its leftovers in `AppData` (of every user), installers in Downloads and on the Desktop, and its shortcuts. They are listed under the program and each can be unticked. Leftovers are deleted only once the uninstaller has really removed the program.
- Search for `.exe` files in Downloads, Desktop and any folders you choose.
- Duplicate files: compares content inside each user's folders (Desktop, Downloads, Documents, Pictures, Videos, Music). One copy is always kept, and files of different users are never compared.
- Large and old files: 200 MB and more, or unchanged for over a year.
- Desktop and Downloads: files and folders left after lessons.
- Temporary files.
- "Select all" in every category, "Clear selection", long lists collapsed to 8 items.
- Settings panel: language (Ukrainian / English), light, dark or system theme, extra folders, about.
- Administrator password and confirmation before deleting. Actions are logged to `cleanup_log.txt`.

**Warning.** Users' files go to the Recycle Bin (can be turned off in settings); space is freed once it is emptied. The bin belongs to the account that runs the program. Programs, games, shortcuts and temporary files are removed permanently. If a file does not fit in the bin, Windows asks whether to delete it for good. Check the list first and test on one computer.
Windows system folders (`C:\Windows`, `ProgramData`) are never touched; in `Program Files` only the programs you select are removed.

## Screenshots

| Scanning | Main window, related files |
|---|---|
| ![Scanning](screenshots/en-scan.png) | ![Main window](screenshots/en-main.png) |
| **Dark theme, items selected** | **Settings** |
| ![Dark theme](screenshots/en-select.png) | ![Settings](screenshots/en-settings.png) |
| **Delete confirmation** | |
| ![Confirmation](screenshots/en-confirm.png) | |

## Installation

1. Open the **Releases** page and download `PC-Cleaner.exe`.
2. Right-click it and choose *Run as administrator*.
3. Windows SmartScreen may warn about an unknown publisher: *More info → Run anyway*.

## Password

Set `PASSWORD_HASH` in `pc_cleaner.py` before building (leave empty for no password):

```
python -c "import hashlib;print(hashlib.sha256('your_password'.encode()).hexdigest())"
```

## Build yourself

```
pip install pyinstaller sv-ttk
pyinstaller --onefile --noconsole --uac-admin --collect-data sv_ttk --icon assets/logo.ico --name PC-Cleaner pc_cleaner.py
```

To run from source, `pip install sv-ttk` is enough (Windows 11 theme; the program also works without it).

The `.exe` appears in the `dist` folder.

## Releases

Creating a version tag builds the `.exe` automatically and attaches it to a GitHub release:

```
git tag v1.0.0
git push origin v1.0.0
```

## License

MIT, see [LICENSE](LICENSE).
