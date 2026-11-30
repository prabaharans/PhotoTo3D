#!/usr/bin/env bash
# Photo to 3D Wallpaper - uninstall on macOS and Linux
# Usage: ./uninstall.sh [--purge] [--yes]
set -uo pipefail

APP="PhotoTo3D"
NAME="Photo to 3D Wallpaper"
OS="${PHOTO3D_FORCE_OS:-$(uname -s)}"
PURGE=0; YES=0

while [ $# -gt 0 ]; do
  case "$1" in
    --purge) PURGE=1 ;;
    --yes|-y) YES=1 ;;
    -h|--help)
      echo "Usage: $0 [--purge] [--yes]"
      echo "  --purge  also delete saved settings and the downloaded AI models"
      echo "  --yes    do not ask for confirmation"
      exit 0 ;;
    *) echo "unknown option: $1" >&2; exit 1 ;;
  esac
  shift
done

FOUND=0
FAILED=0

rm_file() {
  if [ -e "$1" ] || [ -L "$1" ]; then
    if rm -f "$1" 2>/dev/null; then echo "  removed $1"; else echo "  could not remove $1 (try sudo)"; FAILED=1; fi
    FOUND=1
  fi
}

rm_app_dir() {   # only ever deletes a folder named PhotoTo3D or PhotoTo3D.app
  [ -d "$1" ] || return 0
  case "$(basename "$1")" in
    "$APP"|"$APP.app") ;;
    *) echo "  refusing to delete unexpected folder: $1"; FAILED=1; return 0 ;;
  esac
  FOUND=1
  if rm -rf "$1" 2>/dev/null && [ ! -e "$1" ]; then echo "  removed $1"; else echo "  could not remove $1 (try sudo)"; FAILED=1; fi
}

# ---- what is installed? ----
if [ "$OS" = "Darwin" ]; then
  APPDIRS=("$HOME/Applications/$APP.app" "/Applications/$APP.app")
  CONFIG="$HOME/Library/Application Support/$APP"
else
  DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
  APPDIRS=("$DATA/$APP" "/opt/$APP")
  CONFIG="${XDG_CONFIG_HOME:-$HOME/.config}/$APP"
fi

PRESENT=0
for d in "${APPDIRS[@]}"; do [ -d "$d" ] && PRESENT=1; done
if [ "$PRESENT" = 0 ]; then
  echo "$NAME is not installed by install.sh."
  echo "If you used a .dmg, drag the app from Applications to the Trash."
  exit 1
fi

if [ "$YES" = 0 ]; then
  printf 'Remove %s now? [y/N] ' "$NAME"
  read -r ans || ans=""
  case "$ans" in y|Y|yes|YES) ;; *) echo "Cancelled. Nothing was removed."; exit 0 ;; esac
fi

pkill -x "$APP" 2>/dev/null || true

echo "Removing the app..."
for d in "${APPDIRS[@]}"; do rm_app_dir "$d"; done

if [ "$OS" = "Darwin" ]; then
  link="$HOME/Desktop/$NAME"
  if [ -L "$link" ] && readlink "$link" | grep -q "$APP.app"; then rm_file "$link"; fi
else
  echo "Removing menu entries, shortcuts and right-click actions..."
  rm_file "$HOME/.local/bin/phototo3d"
  rm_file "/usr/local/bin/phototo3d"
  rm_file "$DATA/applications/phototo3d.desktop"
  rm_file "/usr/share/applications/phototo3d.desktop"
  rm_file "$DATA/nautilus/scripts/Convert to 3D wallpaper"
  rm_file "$DATA/kio/servicemenus/phototo3d.desktop"
  rm_file "$DATA/nemo/actions/phototo3d.nemo_action"
  desk="$(xdg-user-dir DESKTOP 2>/dev/null || true)"
  [ -n "$desk" ] || desk="$HOME/Desktop"
  rm_file "$desk/$NAME.desktop"
  command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$DATA/applications" 2>/dev/null || true
fi

if [ "$PURGE" = 1 ]; then
  echo "Deleting saved settings and downloaded AI models..."
  rm_app_dir "$CONFIG"
  if [ -n "${HUGGINGFACE_HUB_CACHE:-}" ]; then HUB="$HUGGINGFACE_HUB_CACHE"
  elif [ -n "${HF_HOME:-}" ]; then HUB="$HF_HOME/hub"
  else HUB="$HOME/.cache/huggingface/hub"; fi
  for size in Small Base Large; do
    m="$HUB/models--depth-anything--Depth-Anything-V2-$size-hf"
    if [ -d "$m" ]; then rm -rf "$m" && echo "  removed $m"; fi
  done
fi

echo
if [ "$FAILED" = 0 ]; then
  echo "UNINSTALLED. Your converted videos and photos were not touched."
else
  echo "Finished with problems - see the messages above."
  exit 1
fi
