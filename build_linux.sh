#!/usr/bin/env bash
# ============================================================
# build_linux.sh — Build QEC-AutoFiller-Linux ELF binary
# ============================================================
set -e

echo ""
echo " ====================================================="
echo "  QEC Auto-Filler  |  Linux Binary Builder"
echo " ====================================================="
echo ""

if ! command -v python3 &>/dev/null; then
    echo " [ERROR] python3 not found."
    echo " Install: sudo apt install python3 python3-pip"
    exit 1
fi

echo " [1/3] Installing PyInstaller (in a local build folder)..."
python3 -m venv build/venv || {
    echo " [ERROR] Install: sudo apt install python3-venv"
    exit 1
}
build/venv/bin/pip install pyinstaller --quiet

echo " [2/3] Building binary..."
build/venv/bin/pyinstaller --onefile --console \
    --name "QEC-AutoFiller-Linux" QEC-FORM.py

echo " [3/3] Done!"
echo ""
echo " ====================================================="
echo "  Binary ready: dist/QEC-AutoFiller-Linux"
echo " ====================================================="
echo ""
echo " Run with:"
echo "   chmod +x dist/QEC-AutoFiller-Linux"
echo "   ./dist/QEC-AutoFiller-Linux"
echo ""
