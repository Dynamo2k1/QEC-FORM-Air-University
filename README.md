# QEC Auto-Filler for Air University

Fills and submits all your pending QEC forms: course evaluation, teacher evaluation and online learning feedback. Every answer is marked **A (Strongly Agree)**.

## 1. Download and run

You need Google Chrome (or Edge, Brave, Chromium).

Download the file for your system from [**Releases**](https://github.com/Dynamo2k1/QEC-FORM-Air-University/releases/latest).

**Windows:** double-click `QEC-AutoFiller-Windows.exe`

**Linux:**

```bash
chmod +x QEC-AutoFiller-Linux
./QEC-AutoFiller-Linux
```

A browser window opens. Sign in with your Air University Google account, and it does the rest. It remembers your sign-in for next time.

To test without submitting anything, add `--dry-run`. To delete the saved sign-in, run it with `--forget`. Do not use it on a computer that other people are logged in to.

## 2. Build it yourself

You need Python 3.

```bash
git clone https://github.com/Dynamo2k1/QEC-FORM-Air-University.git
cd QEC-FORM-Air-University
```

**Windows:** run `build_windows.bat`. The file is created in `dist\`.

**Linux:** run `bash build_linux.sh`. The file is created in `dist/`.

Or run it without building: `python3 QEC-FORM.py`

To change the answers or comments, edit the settings at the top of `QEC-FORM.py`.

---

Not affiliated with Air University.
