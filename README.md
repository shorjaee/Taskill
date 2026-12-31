<p align="center">
  <img src="assets/taskiill_logo.png" alt="TaskIill Logo" width="110" />
</p>

<h1 align="center">TaskIill</h1>

<p align="center">
  <b>Gaming RAM Booster, Windows Task Manager & Autoruns — with an Always-Visible Live Performance Header</b>
</p>

---

## Why TaskIill?

In Windows Task Manager, you have to switch tabs to see how much RAM is freed when you close background apps. **TaskIill** keeps a live 60-second **Performance Header** (Memory, CPU, Disk, Network, GPU) permanently visible at the top of the window so you can watch your RAM drop in real time the instant you kill background bloat or trim RAM before launching a game.

## Key Features

- **Always-Visible Performance Header**: Live 60-second Task Manager-style graphs for **Memory**, **CPU**, **Disk**, **Network**, and **GPU** right at the top, complete with a Memory composition bar and live `↓ Freed ... RAM` badge.
- **Gaming Boost & Kill All Non-Windows**: Terminate all non-Windows background apps and bloat in one click while automatically protecting critical Windows OS processes and core GPU/audio drivers (`System`, `explorer.exe`, `svchost.exe`, `dwm.exe`, `nvdisplay.container.exe`, etc.).
- **Trim RAM (Empty Working Sets)**: Instantly flush unused cached RAM from running apps via Win32 `EmptyWorkingSet` without closing them.
- **Profiles (`Gaming Mode`, `Work Mode`, `Clean Mode`)**:
  - **Gaming Mode**: Optional `Keep Game Launchers` toggle protects Steam, Epic, Riot/Vanguard, Battle.net, Xbox, and Anti-Cheat while clearing everything else.
  - **Work Mode**: Keeps browsers, IDEs, and Office apps protected.
  - **Clean Mode**: Kills everything non-Windows except manually protected apps.
- **App Grouping (`Group by App`)**: Combines multi-process apps (e.g., `chrome.exe (23)`) into one expandable row with combined RAM/CPU totals.
- **Windows Services Manager**: Stop, start, or disable background services with a `Hide Windows / Microsoft Services` filter and `Stop All Non-Windows` button.
- **Autoruns (Startup Manager)**: Inspect and safely disable, re-enable, or delete Registry (`HKCU`/`HKLM` Run/RunOnce), Startup Folder, and Scheduled Task entries with a `Hide Microsoft / Windows Entries` filter.
- **System Tray + Global Hotkey**: Minimizes to the Windows System Tray with live RAM/CPU tooltip. Press **`Ctrl + Shift + K`** anytime (even in-game) to trigger an instant RAM Trim.
- **Light & Dark Themes**: Toggle between classic Windows Task Manager Light Mode and sleek Dark Mode.

---

## Download (No Python Required)

1. Go to the **[Releases](../../releases)** page.
2. Download **`TaskIill.exe`**.
3. Run it directly (right-click → **Run as administrator** for full Services & HKLM Autoruns control).

---

## Run from Source

Requires **Windows 10/11** and **Python 3.10+**:

```powershell
git clone https://github.com/shorjaee/TaskIill.git
cd TaskIill
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\python main.py
```

## Build Standalone `TaskIill.exe`

```powershell
.\.venv\Scripts\pip install pyinstaller pillow
.\.venv\Scripts\pyinstaller --noconfirm --clean --onefile --windowed --name TaskIill --icon assets\taskiill.ico --add-data "assets;assets" main.py
```

The standalone executable will be generated at `dist\TaskIill.exe`.

---

## License

MIT License — see [LICENSE](LICENSE) for details.
