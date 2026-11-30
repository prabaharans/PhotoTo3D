#!/usr/bin/env bash
# Run Photo to 3D Wallpaper straight from the Python source (macOS, Linux, Raspberry Pi, Chromebook Linux...)
# No build needed. First run installs the dependencies into ./srcenv
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

PY=""
for c in python3.12 python3.11 python3.13 python3.10 python3; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(0 if (3,10)<=sys.version_info[:2]<=(3,13) else 1)' 2>/dev/null; then PY="$c"; break; fi
done
[ -n "$PY" ] || { echo "Python 3.10-3.13 is needed. Run ./build_all.sh --yes to install it, or install it yourself."; exit 1; }
"$PY" -c 'import tkinter' 2>/dev/null || { echo "tkinter is missing. Debian/Ubuntu: sudo apt install python3-tk   Fedora: sudo dnf install python3-tkinter   macOS: brew install python-tk"; exit 1; }

if [ ! -x srcenv/bin/python ]; then "$PY" -m venv srcenv; fi
if [ ! -f srcenv/.deps_ok ]; then
  srcenv/bin/python -m pip install --upgrade pip
  if [ "$(uname -s)" = "Linux" ] && [ "${PHOTO3D_CUDA:-0}" != "1" ]; then
    srcenv/bin/python -m pip install torch --index-url https://download.pytorch.org/whl/cpu
  fi
  srcenv/bin/python -m pip install -r requirements.txt
  touch srcenv/.deps_ok
fi
exec srcenv/bin/python photo_to_3d_gui.py "$@"
