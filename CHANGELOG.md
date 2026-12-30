# Changelog

All notable changes to QEC Auto-Filler are documented here.

---

## [v3.0.0] — 2026-12-30

### Changed
- You sign in on Google's page, because the portal removed its ID/password login. The sign-in is remembered
- No dependencies: Selenium and ChromeDriver are gone
- The browser window is visible, since you sign in there

### Added
- `--dry-run` fills one entry per form and submits nothing
- `--forget` deletes the remembered sign-in
- Dropped connections are retried when loading pages, but the tool never repeats a submission
- GitHub workflow that builds the Windows and Linux files

### Fixed
- Teacher Evaluation: the required course is now selected
- Success is no longer reported while entries are still pending
- `build_linux.sh` works on systems that block global `pip install`

---

## [v2.0.0] — 2026-05-25

### Added
- **Standalone binaries** — no Python or driver installation required for end users
- **Auto ChromeDriver download** — selenium-manager fetches the correct driver on first run
- **Headless mode** — no browser window pops up during form filling
- **Login error detection** — clear message if credentials are wrong instead of silent crash
- **Graceful exit** — "Press Enter to exit" so the window doesn't close instantly on Windows
- `build_windows.bat` — one-click Windows EXE builder
- `build_linux.sh` — one-click Linux binary builder
- `CHANGELOG.md` — this file

### Changed
- Rewrote credential prompt with cleaner UI (clear screen, banner, step labels)
- Improved alert handling — no crash if no alert appears
- Better error messages for Chrome not found

### Fixed
- Non-BMP character stripping for special comment text
- Scroll-and-retry logic for radio buttons hidden behind overlays

---

## [v1.0.0] — 2026-05-23

### Initial Release
- Selenium-based script to fill QEC forms automatically
- Covers Student Course Evaluation, Teacher Evaluation, Online Learning Feedback
- Marks all answers as A (Strongly Agree)
- Secure password prompt (not shown on screen, not saved)
