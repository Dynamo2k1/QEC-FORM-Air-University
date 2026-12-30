<div align="center">

# 🎓 QEC Auto-Filler — Air University

**Automatically fills all QEC evaluation forms on the Air University portal.**
Sign in with Google once. It fills in the rest.

[![Release](https://img.shields.io/github/v/release/Dynamo2k1/QEC-FORM-Air-University?style=flat-square&color=brightgreen)](https://github.com/Dynamo2k1/QEC-FORM-Air-University/releases/latest)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg?style=flat-square)](LICENSE)
[![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20Linux-lightgrey?style=flat-square)](#download)

</div>

---

## ⚡ Run It

It is a command-line tool for Windows and Linux. You need **Chrome, Edge, Brave or Chromium**; there are no pip packages, no virtualenv and no ChromeDriver.

**With Python 3.8+**

```bash
python3 QEC-FORM.py            # Windows: python QEC-FORM.py
```

**Without Python**, download the file for your system from [**Releases**](https://github.com/Dynamo2k1/QEC-FORM-Air-University/releases/latest):

```bash
chmod +x QEC-AutoFiller-Linux
./QEC-AutoFiller-Linux         # Windows: QEC-AutoFiller-Windows.exe
```

1. A browser window opens on the student portal.
2. The first time, sign in with your Air University Google account. Later runs reuse that sign-in until Google asks again.
3. The tool opens **QEC Feedback** and fills and submits every pending form.

| Option | What it does |
|---|---|
| `--dry-run` | Fills one entry per form and submits nothing |
| `--forget` | Deletes the remembered sign-in |

> Releases older than v3.0.0 no longer work, because the portal removed the page they used to log in.

---

## 🤖 What It Does

For each pending entry in **Student Course Evaluation**, **Teacher Evaluation** and **Online Learning Feedback**, it marks every answer **A (Strongly Agree)**, fills in the comments and submits. Then it checks what the portal still lists as pending.

| Output | Meaning |
|---|---|
| `SENT` | Submitted; the portal's own message is shown next to it |
| `UNSURE` | The connection dropped while submitting. The tool does not send it again; see whether a `CHECK` line follows |
| `CHECK` | Still listed as pending, so look at it in the portal |
| `SKIPPED` | A required field could not be filled, so nothing was submitted |

---

## ✏️ Customize Comments

Edit the settings at the top of `QEC-FORM.py`: `RATING` is the answer to every question, and `FORMS` holds the comments (at most 100 characters each).

---

## 🔨 Build It Yourself

Each system builds its own file: the Windows EXE must be built on Windows. The **Build binaries** workflow in the Actions tab builds both.

### 🪟 Windows

**Requirements:** Python 3

```bat
# 1. Clone the repo
git clone https://github.com/Dynamo2k1/QEC-FORM-Air-University.git
cd QEC-FORM-Air-University

# 2. Run the build script (installs everything automatically)
build_windows.bat

# 3. Your EXE is at:
dist\QEC-AutoFiller-Windows.exe
```

### 🐧 Linux

**Requirements:** Python 3 with `venv`

```bash
# 1. Clone the repo
git clone https://github.com/Dynamo2k1/QEC-FORM-Air-University.git
cd QEC-FORM-Air-University

# 2. Run the build script
chmod +x build_linux.sh
./build_linux.sh

# 3. Your binary is at:
dist/QEC-AutoFiller-Linux
```

---

## 📁 Repository Structure

```
QEC-FORM-Air-University/
├── QEC-FORM.py            ← Main script (edit this to customize comments)
├── build_windows.bat      ← Auto-builds Windows EXE
├── build_linux.sh         ← Auto-builds Linux binary
├── CHANGELOG.md           ← Version history
└── README.md              ← This file
```

---

## 🛠️ Troubleshooting

| Problem | Fix |
|---|---|
| `No Chrome, Chromium, Edge or Brave found` | Install one of them |
| QEC does not open after signing in | Click **QEC Feedback** in the portal menu; the tool continues from there |
| `Nothing pending` | Those forms are already done |
| Slow portal / timeout | Raise `PAGE_TIMEOUT` at the top of the script |
| Linux: Permission denied | Run `chmod +x QEC-AutoFiller-Linux` first |

---

## 🔐 Security & Privacy

- You type your password only on Google's own page; the tool never sees it
- Your sign-in is kept in a separate browser profile on your computer; `--forget` deletes it
- Do not use it on a computer that other people are logged in to. While it runs, programs on the same computer can control its browser window through a local port (not reachable from the network)
- The tool itself only works on `portals.au.edu.pk`, and on Google's "Choose an account" page it selects your university account
- Source code is fully open — audit it yourself

---

## 📄 License

MIT License — Not affiliated with Air University or QEC.

---

<div align="center">
Made with ❤️ by <a href="https://github.com/Dynamo2k1">Dynamo2k1</a>
</div>
