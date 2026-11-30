# Photo to 3D Wallpaper

Turn any photo into a looping 3D (parallax) video or a still wallpaper. AI depth estimation
(Depth Anything V2) runs **on your own computer** - photos are never uploaded.

## Where it runs

| Device / OS | How to get it | Notes |
|---|---|---|
| **Windows 10/11** (x64) | `PhotoTo3D_Setup.exe` installer, or the `.zip` + `install.bat` | Right-click menu for photos, Start menu, uninstall in Settings |
| **macOS** (Apple Silicon, Intel) | `.dmg`: drag the app to Applications | Apple GPU used automatically. Unsigned app: first time right-click, Open |
| **Linux** (x64, ARM64) | `.tar.gz`, then `./install.sh` | GNOME, KDE, XFCE, Cinnamon, MATE... Raspberry Pi OS 64-bit and Chromebook Linux work too |
| **Any other computer** | `run_from_source.sh` / `run_from_source.bat` | Needs Python 3.10-3.13 with tkinter; no build step |
| **Phones, tablets, anything with a browser** | open `web/index.html` | Runs in the browser (WebGPU when available). Needs internet the first time to fetch the AI model |

## Use it

Open the app, add photos, pick options (format, size, motion, depth model...), press **Convert**.
You get `photo_3d.mp4` (or WebM / GIF), plus optional depth map and still image.
The still image can be set as your desktop wallpaper from inside the app (Windows, macOS, GNOME,
KDE, XFCE, Cinnamon, MATE). Video wallpapers need a player app: Lively / Wallpaper Engine on Windows,
or any live-wallpaper app that accepts video.

## Install / uninstall

| | Install | Uninstall |
|---|---|---|
| Windows | run the Setup, or `install.bat` | Settings > Apps, or `uninstall.bat` (`/purge` also removes settings and models) |
| macOS | drag to Applications, or `./install.sh` | drag to Trash, or `./uninstall.sh` |
| Linux | `./install.sh` (add `--all` with sudo for every user) | `./uninstall.sh` (`--purge` also removes settings and models) |

If a `.sh` file is not executable after unzipping, run `chmod +x *.sh` (or start it with `bash ./install.sh`).

Options: `./install.sh --help` and `install.bat` list every switch (`--model small|base|large`,
`--no-desktop`, `--no-context`, ...).

## Build it yourself

* **Everything, all OSs, automatically:** push this folder to GitHub. `.github/workflows/build.yml`
  builds, tests and packages Windows, macOS and Linux (x64 + ARM64) and publishes a release when you
  push a tag such as `v1.0`.
* **This computer only:** `build_all.bat` (Windows) or `./build_all.sh` (macOS/Linux). Both install what
  is missing, run the tests, build and package. Use `build_all.bat /install` or `./build_all.sh --install`
  to install when done.
* **Just the tests:** `run_tests.bat`, or `python -m unittest discover -s tests -v`.

## Good to know

* Unsigned programs trigger warnings: Windows SmartScreen ("Run anyway"), macOS Gatekeeper
  (right-click > Open). Code-signing certificates are needed to remove those.
* Linux builds use the CPU version of PyTorch to stay small; `./build_all.sh --cuda` keeps NVIDIA support.
* Intel Macs: recent PyTorch has no Intel-Mac wheels, so that build is best-effort - use
  `run_from_source.sh` or the browser edition if it is missing.
* iPhone and iPad only accept pictures as wallpaper, so use "Save still image" there.
