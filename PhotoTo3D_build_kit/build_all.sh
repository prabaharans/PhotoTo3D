#!/usr/bin/env bash
# Photo to 3D Wallpaper - fully automatic build for macOS and Linux
# Usage: ./build_all.sh [--rebuild] [--skip-tests] [--install] [--cuda] [--yes]
#   --rebuild      fresh build even if one exists
#   --skip-tests   do not run the automated tests
#   --install      install the app when the build finishes
#   --cuda         Linux: keep the full NVIDIA CUDA build of PyTorch (much bigger)
#   --yes          do not ask before installing missing system packages
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

OS="$(uname -s)"
REBUILD=0; SKIPTESTS=0; DOINSTALL=0; CUDA=0; ASSUME_YES=0
for a in "$@"; do
  case "$a" in
    --rebuild) REBUILD=1 ;;
    --skip-tests) SKIPTESTS=1 ;;
    --install) DOINSTALL=1 ;;
    --cuda) CUDA=1 ;;
    --yes|-y) ASSUME_YES=1 ;;
    -h|--help) sed -n '2,9p' "$0"; exit 0 ;;
    *) echo "unknown option: $a"; exit 1 ;;
  esac
done

step() { echo; echo "---- $*"; }
fail() { echo; echo "BUILD FAILED: $*" >&2; exit 1; }
SUDO=""; [ "$(id -u)" -ne 0 ] && command -v sudo >/dev/null 2>&1 && SUDO="sudo"

step "1/6 Checking files"
for f in photo_to_3d_gui.py build.py requirements.txt installer.iss; do
  [ -f "$f" ] || fail "missing $f - keep all kit files together"
done
if [ "$SKIPTESTS" = 0 ] && [ ! -f tests/test_photo_to_3d.py ]; then fail "missing tests folder"; fi

# a usable Python is 3.10 - 3.13 with tkinter
find_python() {
  PYEXE=""
  for c in python3.12 python3.11 python3.13 python3.10 python3 python; do
    if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys,tkinter; sys.exit(0 if (3,10)<=sys.version_info[:2]<=(3,13) else 1)' >/dev/null 2>&1; then
      PYEXE="$(command -v "$c")"; return 0
    fi
  done
  return 1
}

ask_install() {
  [ "$ASSUME_YES" = 1 ] && return 0
  printf 'Python 3.10-3.13 with tkinter was not found. Install it now? [Y/n] '
  read -r ans || ans="y"
  case "$ans" in n|N|no|NO) return 1 ;; *) return 0 ;; esac
}

step "2/6 Looking for Python 3.10 to 3.13 (with tkinter)"
if ! find_python; then
  ask_install || fail "Python is required"
  if [ "$OS" = "Darwin" ]; then
    command -v brew >/dev/null 2>&1 || fail "Homebrew is needed to install Python automatically: https://brew.sh  (or install Python 3.12 from python.org)"
    brew install python@3.12 python-tk@3.12
  elif command -v apt-get >/dev/null 2>&1; then
    $SUDO apt-get update && $SUDO apt-get install -y python3 python3-venv python3-pip python3-tk
  elif command -v dnf >/dev/null 2>&1; then
    $SUDO dnf install -y python3 python3-pip python3-tkinter
  elif command -v pacman >/dev/null 2>&1; then
    $SUDO pacman -S --noconfirm python python-pip tk
  elif command -v zypper >/dev/null 2>&1; then
    $SUDO zypper install -y python3 python3-pip python3-tk
  else
    fail "could not install Python automatically - please install Python 3.12 with tkinter"
  fi
  find_python || fail "Python was installed but is not found - open a new terminal and run this again"
fi
echo "Using: $PYEXE ($("$PYEXE" --version))"

step "3/6 Preparing build environment (first time takes several minutes)"
if [ ! -x buildenv/bin/python ]; then
  "$PYEXE" -m venv buildenv || {
    if command -v apt-get >/dev/null 2>&1; then $SUDO apt-get install -y python3-venv && "$PYEXE" -m venv buildenv; else false; fi
  } || fail "could not create a virtual environment"
fi
if [ ! -f buildenv/.deps_ok ]; then
  buildenv/bin/python -m pip install --upgrade pip
  if [ "$OS" = "Linux" ] && [ "$CUDA" = 0 ]; then
    echo "Installing the CPU build of PyTorch (use --cuda for NVIDIA GPU support)..."
    buildenv/bin/python -m pip install torch --index-url https://download.pytorch.org/whl/cpu
  fi
  buildenv/bin/python -m pip install -r requirements-build.txt
  touch buildenv/.deps_ok
fi

step "4/6 Running automated tests"
if [ "$SKIPTESTS" = 1 ]; then
  echo "Skipped because of --skip-tests."
else
  if [ "$OS" = "Linux" ] && [ -z "${DISPLAY:-}" ] && command -v xvfb-run >/dev/null 2>&1; then
    xvfb-run -a buildenv/bin/python -m unittest discover -s tests || fail "tests failed - fix the problem or run with --skip-tests"
  else
    buildenv/bin/python -m unittest discover -s tests || fail "tests failed - fix the problem or run with --skip-tests"
  fi
  echo "All tests passed."
fi

step "5/6 Building the app and packaging it (can take 10+ minutes)"
if [ "$REBUILD" = 0 ] && { [ -x dist/PhotoTo3D/PhotoTo3D ] || [ -d dist/PhotoTo3D.app ]; } && ls release/* >/dev/null 2>&1; then
  echo "Already built, skipping. Use --rebuild to force a fresh build."
else
  buildenv/bin/python build.py
fi

step "6/6 Done"
echo "Packages are in: $(pwd)/release"
ls -1 release 2>/dev/null | sed 's/^/  /'
if [ "$DOINSTALL" = 1 ]; then
  echo; echo "Installing..."
  ./install.sh
fi
echo
echo "SUCCESS"
