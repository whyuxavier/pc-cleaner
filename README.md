# PC Cleaner

**English** · [Українська](README.uk.md)

A tool for computer science teachers: quickly remove unneeded games, programs and `.exe` files from school PCs.

**Features**
- Steam games (from every library on every drive), Roblox player and Roblox Studio — for all Windows accounts.
- Installed programs via their official uninstaller, including ones installed "for this user only" in student accounts.
- Portable programs without an installer (from GitHub, archives) — found through shortcuts and `AppData\Local\Programs`, removed with their folder.
- Shortcuts: removes shortcuts of deleted programs from the desktop and Start menu and lists shortcuts that lead nowhere.
- Search for `.exe` files in Downloads, Desktop and any folders you choose.
- Temporary files.
- "Select all" in every category, "Clear selection", long lists collapsed to 8 items.
- Settings panel: language (Ukrainian / English), light, dark or system theme, extra folders, about.
- Administrator password and confirmation before deleting. Actions are logged to `cleanup_log.txt`.

**Warning.** Deletion is permanent. Check the list first and test on one computer.
Windows system folders (`C:\Windows`, `ProgramData`) are never touched; in `Program Files` only the programs you select are removed.

## Screenshots

| Main window | Dark theme, items selected |
|---|---|
| ![Main window](screenshots/en-main.png) | ![Dark theme](screenshots/en-select.png) |
| **Settings** | **Delete confirmation** |
| ![Settings](screenshots/en-settings.png) | ![Confirmation](screenshots/en-confirm.png) |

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
pyinstaller --onefile --noconsole --uac-admin --collect-data sv_ttk --name PC-Cleaner pc_cleaner.py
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
