<div align="center">

# ⌨️ TypeFlow

### Smart Desktop AutoTyper

**Write once. Automate repetitive text entry.**

A lightweight Windows desktop application for controlled, reusable text-entry automation, built with Python and Tkinter.

![Version](https://img.shields.io/badge/version-1.0.0-blue?style=for-the-badge)
![Python](https://img.shields.io/badge/Python-3.12%20%7C%203.13-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D4?style=for-the-badge)
![GUI](https://img.shields.io/badge/GUI-Tkinter-555555?style=for-the-badge)

[Download EXE](https://github.com/dsshivamsingh/typeflow/raw/main/dist/TypeFlow.exe) · [Installation](#-installation-from-source) · [Features](#-features) · [Usage](#-getting-started)

</div>

---

## 📖 Overview

TypeFlow turns reusable snippets, test data and documentation into automated text input for authorised Windows applications. It expands a simple PyAutoGUI script into a modular desktop tool with configurable typing speed, Unicode support, safety controls and local preferences.

> **Designed for:** repetitive text entry, software testing, documentation and demonstrations in applications where automation is permitted.

## 🛠️ Tech stack

| Technology | Purpose |
| :--- | :--- |
| Python | Application logic |
| Tkinter | Desktop interface |
| PyAutoGUI | Keyboard automation |
| pyperclip | Unicode clipboard input |
| SQLite | Optional local metadata history |
| Windows API | Global shortcuts and foreground-window checks |
| PyInstaller | Standalone executable packaging |
| GitHub Actions | Automated testing and build workflow |

## ✨ Features

| Feature | Description |
| :--- | :--- |
| 📝 Text editor | Enter, import and save UTF-8 / UTF-8-BOM text files. |
| ⌨️ Smart typing | Adjustable 10–300 WPM, 1–30 second countdown and 0–5 second line delay. |
| 🌐 Unicode support | Paste Hindi, emoji and international text using clipboard mode. |
| 📊 Live statistics | Character, word and line counts, estimated duration and progress. |
| 🎮 Run controls | Start, pause, resume and stop with buttons or global shortcuts. |
| 🛡️ Focus protection | Automatically pause when the destination window changes. |
| 🚨 Emergency stop | PyAutoGUI mouse-corner fail-safe. |
| 🎨 Personalisation | Light/dark themes, saved preferences and optional minimise on start. |
| 🗃️ Local history | Optional SQLite metadata history, CSV export and clear-history controls. |
| ⚙️ Developer friendly | Responsive worker thread, unit tests, PyInstaller build and GitHub Actions CI. |

## 📋 Requirements

- Windows 10 or 11.
- Python 3.12 or 3.13 recommended, with Tkinter (included with standard Windows Python).
- PyAutoGUI and pyperclip. No network calls are made by the application itself.

## 📥 Quick start — Windows executable

A prebuilt Windows executable is included at [`dist/TypeFlow.exe`](dist/TypeFlow.exe). Download it from this repository and run it on Windows; Python does not need to be installed for this packaged application.

The executable is unsigned. Only run it if you trust this project and have verified the file; do not bypass Windows security warnings.

## 💻 Installation from source

Clone the repository and enter its folder, or download and extract the repository ZIP:

```powershell
git clone https://github.com/dsshivamsingh/typeflow.git
cd typeflow
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

Using the virtual environment's executable directly avoids PowerShell activation-policy and interpreter-selection problems. If you prefer activation:

```powershell
.\.venv\Scripts\Activate.ps1
python main.py
```

If activation is blocked, use the first method instead of changing execution policy. In VS Code, select the interpreter at `.venv\Scripts\python.exe` using **Python: Select Interpreter**.

If pip cannot resolve `pypi.org`, fix network/DNS connectivity before installing. Using a package name alone will not resolve a failed network connection.

## 🚀 Getting started

1. Open Windows Notepad with a blank document.
2. Launch TypeFlow.
3. Click **Import .txt**, select the included input.txt, or enter your own text.
4. Select Keyboard mode or Clipboard mode and adjust settings.
5. Click **Start**; when the countdown begins, click inside Notepad.
6. Keep Notepad focused. Keystrokes are sent to its selected text field.
7. Verify the result. Use the global stop shortcut or the mouse-corner fail-safe if necessary.

Keyboard mode preserves spaces, tabs and line breaks in the input stream, but the destination application may interpret Tab/Enter as navigation or submission and may perform auto-indent or auto-correction. Test before entering large amounts of text.

### ⌨️ Keyboard shortcuts

| Shortcut | Action |
| --- | --- |
| Ctrl + Alt + F7 | Start current editor content |
| Ctrl + Alt + F8 | Pause / resume |
| Ctrl + Alt + F9 | Stop |
| Move mouse to a PyAutoGUI fail-safe screen corner | Emergency stop |

Shortcuts are registered with the Windows API, not a key logger. If Windows or another application already uses a combination, TypeFlow reports that the shortcut is unavailable. Use the on-screen controls (and the fail-safe). On laptops you may need the Fn key depending on how F7–F9 are configured.

**Focus pause:** If the destination changes after the countdown, TypeFlow pauses instead of typing into the new window. Return to the original destination and press **Ctrl+Alt+F8** to resume. Alternatively click Resume in TypeFlow, then return to the original destination; no input is sent until that window is focused. Clicking the GUI to pause/stop can itself change focus; keep the global shortcuts available for minimized runs. If the old window is closed, stop and start a fresh run.

### Input modes

| | Keyboard | Clipboard |
| --- | --- | --- |
| Input mechanism | PyAutoGUI per character | pyperclip + Ctrl+V |
| Text support | Printable ASCII, Enter, Tab; keyboard layout dependent | Unicode text (Hindi, emoji, international characters) |
| Speed / line delay | Configurable | Not applicable |
| Progress | Per character sent | 0% or 100% after shortcut sent |
| Clipboard | Unchanged | Replaced by the input text and not restored |
| Pause during input | Between characters | Before paste, not inside a paste |

WPM is estimated with five characters per word. The estimate excludes OS overhead, pauses and destination processing. Clipboard mode's estimate is the initial countdown plus an unspecified paste time.

## 🔒 Data and privacy

Preferences and history live in `%LOCALAPPDATA%\TypeFlow\` on Windows:

- `settings.json` — speed, delay, mode, theme, minimise and history preferences.
- `history.sqlite3` — optional timestamps, mode, selected WPM, status, counts and duration.

No typed text, source paths, window titles or destinations are recorded in history. Disable history via the checkbox, or clear previous history from the History tab. CSV exports are saved only where you choose. Clipboard mode leaves the supplied content on the system clipboard; avoid sensitive content if clipboard history or syncing is enabled. The application does not transmit content over the network. Settings and history are unencrypted local files.

## 🏗️ Project architecture

```
TypeFlow/
├── main.py                     # Desktop entry point
├── input.txt                   # Example input
├── requirements.txt            # Runtime dependencies
├── requirements-build.txt      # Executable-build dependencies
├── build.ps1                   # Build and test on Windows
├── README.md
├── .gitignore
├── .github/
│   └── workflows/
│       └── ci.yml              # Automated tests; manual executable build
├── dist/
│   └── TypeFlow.exe            # Included prebuilt Windows application
├── typeflow/
│   ├── __init__.py             # Version
│   ├── config.py               # Validation, estimates and preferences
│   ├── engine.py               # Countdown, worker job, stop/pause and progress
│   ├── gui.py                  # Tkinter editor, options and history
│   ├── history.py              # SQLite and CSV export
│   └── windows.py              # Keyboard, clipboard, foreground and hotkeys
└── tests/
    ├── test_config.py
    ├── test_engine.py
    └── test_history.py
```

The Tkinter event loop accepts commands and displays worker events from a thread-safe queue. The engine is UI-independent and calls an injected backend. The Windows backend alone sends keyboard input. History is written by the GUI after a job ends.

```mermaid
flowchart TD
  A[Text editor / UTF-8 file] --> B[Validate run settings]
  B --> C[Typing job worker]
  H[Buttons / global shortcuts] --> C
  C --> D[Countdown and destination check]
  D --> E{Input mode}
  E --> F[Character-by-character keyboard]
  E --> G[Unicode clipboard paste]
  F --> I[Focused destination]
  G --> I
  C --> J[GUI progress / status]
  J --> K[Optional metadata-only SQLite history]
```

## 🧪 Testing

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m compileall -q main.py typeflow
```

The unit tests use a fake input backend; they do not send real keyboard input. Test actual Windows integration manually in Notepad on your own machine with the checklist below.

- [ ] Import a UTF-8 sample file and check the editor preserves indentation.
- [ ] Type ASCII text and verify Enter/Tab behave as intended.
- [ ] Move to a different application mid-run; check auto-pause and explicit resume.
- [ ] Stop during the countdown, typing and pause; test mouse-corner fail-safe.
- [ ] Paste a Unicode sample such as नमस्ते 🌏.
- [ ] Check light/dark mode and settings after restarting.
- [ ] Check history privacy toggle, CSV export and clear history.
- [ ] Run the packaged executable and repeat a small Notepad test.

## 📦 Build a standalone Windows EXE

From the project root with the virtual environment already created:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\.venv\Scripts\python.exe -m PyInstaller --clean --noconfirm --onefile --windowed --name TypeFlow main.py
```

The resulting binary should be at `dist\TypeFlow.exe`. Alternatively run `build.ps1` from an authorised PowerShell environment; it also runs the tests. Do not bypass local security policy to execute scripts. PyInstaller packages for its own OS, so build on Windows. The included executable is unsigned, and Windows may flag unsigned downloads.

## 🔄 GitHub Actions

GitHub Actions runs core tests on Python 3.12 and 3.13. Use the **Run workflow** button in Actions to also build a downloadable Windows executable artifact. 

## ⚠️ Limitations and responsible use

- Windows-only desktop backend; unit tests can run on other platforms with Python.
- The foreground guard checks the top-level window, not individual fields. A tab or control change inside the same window may redirect input. A very small race between focus checks and synthetic input is possible.
- PyAutoGUI keyboard behavior depends on the target and keyboard layout. Some applications block automated input, and elevated or secure desktop apps may not accept it. Do not run TypeFlow as administrator just to bypass restrictions.
- Completion reports characters or a paste shortcut sent, not confirmation that the destination accepted or retained the contents.
- Clipboard mode pastes once; it cannot pause or recover individual pasted characters after submission.
- PyAutoGUI fail-safe works at recognised screen corners; use the global stop shortcut as an additional safeguard.
- Use this tool only in applications where you have authorisation to automate text entry. Avoid password fields, live terminals, submission forms and any application that prohibits automation.

This initial version has automated core tests, but requires real Windows GUI/input and packaging validation before production use.


## 📄 License

The supplied README identifies this project as MIT-licensed. See [LICENSE](LICENSE) for details. Ensure the licence file is included in the repository.

---

<div align="center">

**Developed by [Shivam Singh](https://github.com/dsshivamsingh)**

[GitHub profile](https://github.com/dsshivamsingh) · [Report an issue](https://github.com/dsshivamsingh/typeflow/issues)

If you find TypeFlow useful, consider giving the repository a ⭐.

</div>
