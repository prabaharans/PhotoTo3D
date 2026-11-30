#!/usr/bin/env python3
"""Build Photo to 3D Wallpaper for the current OS and package it into ./release.

    python build.py                 build + package for this OS
    python build.py --dry-run       print what would happen
    python build.py --skip-build    only package an existing ./dist (used by tests)
    python build.py --light         skip the huge AI libraries (smoke tests only)

Outputs (in ./release):
    Windows : PhotoTo3D-windows-x64.zip  (+ PhotoTo3D_Setup.exe when Inno Setup is installed)
    macOS   : PhotoTo3D-macos-arm64.dmg / PhotoTo3D-macos-x64.dmg
    Linux   : PhotoTo3D-linux-x64.tar.gz / PhotoTo3D-linux-arm64.tar.gz
"""
import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import zipfile

ROOT = os.path.dirname(os.path.abspath(__file__))
APP = "PhotoTo3D"
ENTRY = "photo_to_3d_gui.py"
HEAVY = ["transformers", "torch", "tokenizers", "safetensors"]
ALWAYS = ["imageio_ffmpeg", "imageio"]

_ARCH = {"amd64": "x64", "x86_64": "x64", "x64": "x64", "arm64": "arm64", "aarch64": "arm64"}


def target(system=None, machine=None):
    """e.g. 'windows-x64', 'macos-arm64', 'linux-arm64'."""
    system = (system or platform.system()).lower()
    machine = (machine or platform.machine()).lower()
    name = {"windows": "windows", "darwin": "macos", "linux": "linux"}.get(system, system)
    return f"{name}-{_ARCH.get(machine, machine)}"


def pyinstaller_command(system=None, light=False):
    system = (system or platform.system()).lower()
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
           "--onedir", "--windowed", "--name", APP]
    for pkg in ALWAYS + ([] if light else HEAVY):
        cmd += ["--collect-all", pkg]
    if system == "darwin":
        cmd += ["--osx-bundle-identifier", "com.phototo3d.app"]
    cmd.append(ENTRY)
    return cmd


def _copy(src, dst):
    if os.path.isdir(src):
        shutil.copytree(src, dst, symlinks=True)
    else:
        shutil.copy2(src, dst)


def _extras(names, dest):
    for n in names:
        p = os.path.join(ROOT, n)
        if os.path.exists(p):
            _copy(p, os.path.join(dest, n))


def package_windows(release, tgt):
    dist = os.path.join(ROOT, "dist", APP)
    out = []
    zpath = os.path.join(release, f"{APP}-{tgt}.zip")
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for base, _, files in os.walk(dist):
            for f in files:
                full = os.path.join(base, f)
                z.write(full, os.path.join(APP, os.path.relpath(full, dist)))
        for n in ("install.bat", "uninstall.bat", "README.md"):
            if os.path.exists(os.path.join(ROOT, n)):
                z.write(os.path.join(ROOT, n), n)
        docs = os.path.join(ROOT, "docs")
        for base, _, files in os.walk(docs):
            for f in files:
                full = os.path.join(base, f)
                z.write(full, os.path.join("docs", os.path.relpath(full, docs)))
    out.append(zpath)
    iscc = None
    for c in (os.path.join(os.environ.get("ProgramFiles(x86)", ""), "Inno Setup 6", "ISCC.exe"),
              os.path.join(os.environ.get("ProgramFiles", ""), "Inno Setup 6", "ISCC.exe"),
              os.path.join(os.environ.get("LocalAppData", ""), "Programs", "Inno Setup 6", "ISCC.exe"),
              shutil.which("iscc") or ""):
        if c and os.path.exists(c):
            iscc = c
            break
    if iscc:
        subprocess.check_call([iscc, os.path.join(ROOT, "installer.iss")], cwd=ROOT)
        setup = os.path.join(ROOT, "installer", "PhotoTo3D_Setup.exe")
        if os.path.exists(setup):
            shutil.copy2(setup, release)
            out.append(os.path.join(release, "PhotoTo3D_Setup.exe"))
    else:
        print("Inno Setup not found - skipping PhotoTo3D_Setup.exe (the zip is still complete).")
    return out


def stage_macos(release):
    """Folder that becomes the .dmg: the app plus an Applications shortcut for drag-install."""
    stage = os.path.join(release, "_dmg")
    shutil.rmtree(stage, ignore_errors=True)
    os.makedirs(stage)
    _copy(os.path.join(ROOT, "dist", APP + ".app"), os.path.join(stage, APP + ".app"))
    os.symlink("/Applications", os.path.join(stage, "Applications"))
    _extras(["README.md"], stage)
    if os.path.isdir(os.path.join(ROOT, "docs")):
        _copy(os.path.join(ROOT, "docs"), os.path.join(stage, "Documentation"))
    return stage


def package_macos(release, tgt):
    app = os.path.join(ROOT, "dist", APP + ".app")
    if shutil.which("codesign"):   # ad-hoc signature: required to launch on Apple Silicon
        subprocess.call(["codesign", "--force", "--deep", "--sign", "-", app])
    stage = stage_macos(release)
    dmg = os.path.join(release, f"{APP}-{tgt}.dmg")
    if os.path.exists(dmg):
        os.remove(dmg)
    subprocess.check_call(["hdiutil", "create", "-volname", "Photo to 3D Wallpaper",
                           "-srcfolder", stage, "-ov", "-format", "UDZO", dmg])
    shutil.rmtree(stage, ignore_errors=True)
    return [dmg]


def package_linux(release, tgt):
    name = f"{APP}-{tgt}"
    stage = os.path.join(release, name)
    shutil.rmtree(stage, ignore_errors=True)
    os.makedirs(stage)
    _copy(os.path.join(ROOT, "dist", APP), os.path.join(stage, APP))
    _extras(["install.sh", "uninstall.sh", "README.md", "docs"], stage)
    for n in ("install.sh", "uninstall.sh"):
        p = os.path.join(stage, n)
        if os.path.exists(p):
            os.chmod(p, 0o755)
    tpath = os.path.join(release, name + ".tar.gz")
    with tarfile.open(tpath, "w:gz") as t:
        t.add(stage, arcname=name)
    shutil.rmtree(stage, ignore_errors=True)
    return [tpath]


def package(system=None, machine=None):
    system = (system or platform.system()).lower()
    tgt = target(system, machine)
    release = os.path.join(ROOT, "release")
    os.makedirs(release, exist_ok=True)
    fn = {"windows": package_windows, "darwin": package_macos, "linux": package_linux}.get(system)
    if fn is None:
        raise SystemExit(f"Unsupported system: {system}")
    return fn(release, tgt)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--skip-build", action="store_true")
    ap.add_argument("--light", action="store_true")
    a = ap.parse_args(argv)

    cmd = pyinstaller_command(light=a.light)
    tgt = target()
    if a.dry_run:
        print(json.dumps({"target": tgt, "command": cmd}, indent=2))
        return 0
    if not a.skip_build:
        print("Building", tgt, "...")
        subprocess.check_call(cmd, cwd=ROOT)
    for f in package():
        print("Created:", f)
    return 0


if __name__ == "__main__":
    sys.exit(main())
