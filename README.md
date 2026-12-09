# PC Cleaner

**English** · [Українська](README.uk.md)

A tool for computer science teachers: quickly remove unneeded games, programs and `.exe` files from school PCs.

**Features**
- Steam games, Roblox player and Roblox Studio (for all Windows accounts).
- Installed programs (e.g. browsers) via their official uninstaller.
- Search for `.exe` files in Downloads, Desktop and any folder you choose.
- Temporary files.
- Administrator password and confirmation before deleting. Actions are logged to `cleanup_log.txt`.
- Ukrainian and English interface (switch in the top bar).

**Warning.** Deletion is permanent. Check the list first and test on one computer.
System folders (`C:\Windows`, `Program Files`, `ProgramData`) are never touched.

## Screenshots

| Main window | Choosing items |
|---|---|
| ![Main window](screenshots/en-main.png) | ![Choosing items](screenshots/en-select.png) |
| **Delete confirmation** | **Done** |
| ![Confirmation](screenshots/en-confirm.png) | ![Done](screenshots/en-done.png) |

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
pip install pyinstaller
pyinstaller --onefile --noconsole --uac-admin --name PC-Cleaner pc_cleaner.py
```

The `.exe` appears in the `dist` folder.

## Releases

Creating a version tag builds the `.exe` automatically and attaches it to a GitHub release:

```
git tag v1.0.0
git push origin v1.0.0
```

## License

MIT, see [LICENSE](LICENSE).
