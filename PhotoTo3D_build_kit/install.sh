#!/usr/bin/env bash
# Photo to 3D Wallpaper - install on macOS and Linux
# Usage: ./install.sh [--all] [--no-desktop] [--no-context] [--model small|base|large] [--src DIR]
set -euo pipefail

APP="PhotoTo3D"
NAME="Photo to 3D Wallpaper"
OS="${PHOTO3D_FORCE_OS:-$(uname -s)}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ALL=0; DESKTOP=1; CONTEXT=1; MODEL=""; SRC=""

die() { echo "ERROR: $*" >&2; exit 1; }

usage() {
  cat <<EOF
Install $NAME

  --all           install for every user (needs: sudo ./install.sh --all)
  --no-desktop    do not create a desktop shortcut
  --no-context    do not add the right-click menu entry (Linux file managers)
  --model SIZE    also download the AI depth model now: small, base or large
  --src DIR       folder (Linux) or $APP.app (macOS) to install
  -h, --help      show this help
EOF
}

while [ $# -gt 0 ]; do
  case "$1" in
    --all) ALL=1 ;;
    --no-desktop) DESKTOP=0 ;;
    --no-context) CONTEXT=0 ;;
    --model) [ $# -ge 2 ] || die "--model needs small, base or large"; MODEL="$2"; shift ;;
    --src) [ $# -ge 2 ] || die "--src needs a folder"; SRC="$2"; shift ;;
    -h|--help) usage; exit 0 ;;
    *) usage; die "unknown option: $1" ;;
  esac
  shift
done
case "$MODEL" in ""|small|base|large) ;; *) die "unknown model '$MODEL' - use small, base or large" ;; esac

find_src() {
  if [ -n "$SRC" ]; then echo "$SRC"; return 0; fi
  if [ "$OS" = "Darwin" ]; then
    for c in "$HERE/dist/$APP.app" "$HERE/$APP.app"; do
      if [ -d "$c" ]; then echo "$c"; return 0; fi
    done
  else
    for c in "$HERE/dist/$APP" "$HERE/$APP"; do
      if [ -x "$c/$APP" ]; then echo "$c"; return 0; fi
    done
  fi
  return 1
}

write_desktop_entry() {   # $1 = file, uses $DEST
  cat > "$1" <<EOF
[Desktop Entry]
Type=Application
Name=$NAME
Comment=Turn a photo into a 3D parallax wallpaper
Exec="$DEST/$APP" %F
Icon=applications-graphics
Terminal=false
Categories=Graphics;Photography;
MimeType=image/jpeg;image/png;image/webp;image/bmp;
StartupNotify=true
EOF
}

install_linux() {
  local src="$1" data bin apps
  if [ "$ALL" = 1 ]; then
    [ "$(id -u)" -eq 0 ] || die "--all needs root: run  sudo ./install.sh --all"
    DEST="/opt/$APP"; bin="/usr/local/bin"; apps="/usr/share/applications"
  else
    data="${XDG_DATA_HOME:-$HOME/.local/share}"
    DEST="$data/$APP"; bin="$HOME/.local/bin"; apps="$data/applications"
  fi
  echo "Installing to: $DEST"

  echo "1/4 Copying files"
  pkill -x "$APP" 2>/dev/null || true
  rm -rf "$DEST"
  mkdir -p "$(dirname "$DEST")"
  cp -a "$src" "$DEST"
  chmod +x "$DEST/$APP"
  [ -f "$HERE/uninstall.sh" ] && cp "$HERE/uninstall.sh" "$DEST/uninstall.sh" && chmod +x "$DEST/uninstall.sh"

  echo "2/4 Adding to the applications menu and command line"
  mkdir -p "$bin" "$apps"
  ln -sf "$DEST/$APP" "$bin/phototo3d"
  write_desktop_entry "$apps/phototo3d.desktop"
  command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$apps" 2>/dev/null || true

  if [ "$ALL" = 1 ]; then
    echo "3/4 Desktop shortcut and right-click menu are per-user - skipped for --all"
  else
    echo "3/4 Desktop shortcut"
    if [ "$DESKTOP" = 1 ]; then
      local desk
      desk="$(xdg-user-dir DESKTOP 2>/dev/null || true)"
      [ -n "$desk" ] || desk="$HOME/Desktop"
      if [ -d "$desk" ]; then
        write_desktop_entry "$desk/$NAME.desktop"
        chmod +x "$desk/$NAME.desktop"
        command -v gio >/dev/null 2>&1 && gio set "$desk/$NAME.desktop" metadata::trusted true 2>/dev/null || true
      fi
    fi
    echo "4/4 Right-click menu (Nautilus, Dolphin, Nemo)"
    if [ "$CONTEXT" = 1 ]; then
      local script
      mkdir -p "$data/nautilus/scripts" "$data/kio/servicemenus" "$data/nemo/actions"
      script='#!/usr/bin/env bash
IFS=$'"'"'\n'"'"'
set -- $NAUTILUS_SCRIPT_SELECTED_FILE_PATHS
exec "__DEST__/PhotoTo3D" "$@"'
      printf '%s\n' "${script//__DEST__/$DEST}" > "$data/nautilus/scripts/Convert to 3D wallpaper"
      chmod +x "$data/nautilus/scripts/Convert to 3D wallpaper"
      cat > "$data/kio/servicemenus/phototo3d.desktop" <<EOF
[Desktop Entry]
Type=Service
ServiceTypes=KonqPopupMenu/Plugin
MimeType=image/jpeg;image/png;image/webp;image/bmp;
Actions=convert3d;
X-KDE-Priority=TopLevel

[Desktop Action convert3d]
Name=Convert to 3D wallpaper
Exec="$DEST/$APP" %F
EOF
      cat > "$data/nemo/actions/phototo3d.nemo_action" <<EOF
[Nemo Action]
Name=Convert to 3D wallpaper
Exec="$DEST/$APP" %F
Selection=Any
Extensions=jpg;jpeg;png;webp;bmp;
EOF
    fi
  fi
  EXE="$DEST/$APP"
  case ":$PATH:" in *":$bin:"*) ;; *) echo "Note: add $bin to your PATH to use the 'phototo3d' command." ;; esac
}

install_macos() {
  local src="$1" dir
  if [ "$ALL" = 1 ]; then dir="/Applications"; else dir="$HOME/Applications"; fi
  DEST="$dir/$APP.app"
  echo "Installing to: $DEST"
  mkdir -p "$dir" || die "cannot create $dir (for --all use: sudo ./install.sh --all)"
  [ -w "$dir" ] || die "$dir is not writable (for --all use: sudo ./install.sh --all)"
  echo "1/2 Copying the app"
  pkill -x "$APP" 2>/dev/null || true
  rm -rf "$DEST"
  cp -R "$src" "$DEST"
  command -v xattr >/dev/null 2>&1 && xattr -dr com.apple.quarantine "$DEST" 2>/dev/null || true
  echo "2/2 Desktop shortcut"
  if [ "$DESKTOP" = 1 ] && [ "$ALL" = 0 ] && [ -d "$HOME/Desktop" ]; then
    ln -sfn "$DEST" "$HOME/Desktop/$NAME"
  fi
  EXE="$DEST/Contents/MacOS/$APP"
  echo "Tip: right-click a photo, choose Open With, then $APP (or drop photos on the app icon)."
}

SRC_DIR="$(find_src)" || die "$APP was not found. Run ./build_all.sh first (it creates dist/), or pass --src."
EXE=""
case "$OS" in
  Darwin) install_macos "$SRC_DIR" ;;
  Linux)  install_linux "$SRC_DIR" ;;
  *) die "unsupported system: $OS (Windows: use install.bat)" ;;
esac

if [ -n "$MODEL" ]; then
  echo "Downloading the AI model '$MODEL' (internet needed, may take a few minutes)..."
  "$EXE" --download-model "$MODEL" || echo "Model download failed - it will download on first use instead."
fi

echo
echo "============================================================"
echo " INSTALLED  -  start it from your applications menu: $NAME"
echo " Remove it later with: ./uninstall.sh   (add --purge to also delete settings and models)"
echo "============================================================"
