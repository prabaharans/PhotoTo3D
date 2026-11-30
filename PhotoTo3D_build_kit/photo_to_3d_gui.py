"""Photo to 3D Wallpaper - GUI app with all options."""
import os
import sys
import json
import queue
import threading
import traceback
import ctypes
import shutil
import subprocess
import urllib.parse

# Windowed PyInstaller apps have no stdout/stderr; some libraries expect them.
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w")
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")   # Apple Silicon: fall back to CPU for rare ops

import numpy as np
import cv2
import imageio
from PIL import Image, ImageOps
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

try:  # real pixel sizes on high-DPI screens
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass

APP = "PhotoTo3D"
MODELS = {
    "Small (fast)": "depth-anything/Depth-Anything-V2-Small-hf",
    "Base (balanced)": "depth-anything/Depth-Anything-V2-Base-hf",
    "Large (best quality, slow)": "depth-anything/Depth-Anything-V2-Large-hf",
}
MOTIONS = ["Circle", "Horizontal sway", "Vertical sway", "Figure-8", "Zoom (dolly)"]
FORMATS = ["MP4 (H.264)", "WebM (VP9)", "GIF"]
SIZES = {"1280 px": 1280, "1920 px (Full HD)": 1920, "2560 px (QHD)": 2560, "3840 px (4K)": 3840}
EXTS = {"MP4 (H.264)": ".mp4", "WebM (VP9)": ".webm", "GIF": ".gif"}

DEFAULTS = {
    "format": "MP4 (H.264)", "size": "1920 px (Full HD)", "fps": "30", "duration": 4,
    "quality": 8.0, "crop_screen": False, "out_dir": "",
    "motion": "Circle", "strength": 50.0, "reverse": False, "focus": 0.5,
    "model": "Small (fast)", "invert": False, "gamma": 1.0, "blur": 6.0, "gpu": True,
    "save_depth": True, "save_still": False, "set_wallpaper": False,
    "open_folder": True, "play_video": False,
}


class Cancelled(Exception):
    pass


def platform_name(p=None):
    """'windows', 'macos' or 'linux' (any other Unix counts as linux)."""
    p = p or sys.platform
    if p.startswith("win"):
        return "windows"
    if p == "darwin":
        return "macos"
    return "linux"


def config_dir(platform=None, env=None, home=None):
    plat = platform_name(platform)
    env = os.environ if env is None else env
    home = home or os.path.expanduser("~")
    if plat == "windows":
        base = env.get("APPDATA") or home
    elif plat == "macos":
        base = os.path.join(home, "Library", "Application Support")
    else:
        base = env.get("XDG_CONFIG_HOME") or os.path.join(home, ".config")
    return os.path.join(base, APP)


def settings_path():
    return os.path.join(config_dir(), "settings.json")


def load_settings():
    s = dict(DEFAULTS)
    try:
        with open(settings_path(), "r", encoding="utf-8") as f:
            saved = json.load(f)
        s.update({k: v for k, v in saved.items() if k in DEFAULTS})
    except Exception:
        pass
    return s


def save_settings(s):
    try:
        os.makedirs(os.path.dirname(settings_path()), exist_ok=True)
        with open(settings_path(), "w", encoding="utf-8") as f:
            json.dump(s, f, indent=2)
    except Exception:
        pass


_SCREEN = None   # set by the GUI (main thread) so worker threads never touch Tk


def set_screen_size(w, h):
    global _SCREEN
    _SCREEN = (int(w), int(h))


def screen_size():
    if _SCREEN:
        return _SCREEN
    try:
        u = ctypes.windll.user32
        return u.GetSystemMetrics(0), u.GetSystemMetrics(1)
    except Exception:
        return 1920, 1080


def open_path(path, platform=None):
    """Open a file or folder with the system default app."""
    plat = platform_name(platform)
    try:
        if plat == "windows":
            os.startfile(path)
        elif plat == "macos":
            subprocess.Popen(["open", path])
        else:
            subprocess.Popen(["xdg-open", path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass


def pick_device(torch, use_gpu):
    """-1 = CPU, 0 = NVIDIA CUDA, 'mps' = Apple Silicon GPU."""
    if not use_gpu:
        return -1
    if torch.cuda.is_available():
        return 0
    mps = getattr(getattr(torch, "backends", None), "mps", None)
    if mps is not None and mps.is_available():
        return "mps"
    return -1


def wallpaper_commands(path, desktop="", platform=None, have=lambda cmd: True):
    """Commands (argv lists) that set the wallpaper on macOS / Linux desktops."""
    plat = platform_name(platform)
    path = os.path.abspath(path)
    if plat == "macos":
        esc = path.replace("\\", "\\\\").replace('"', '\\"')
        script = 'tell application "System Events" to tell every desktop to set picture to POSIX file "%s"' % esc
        return [["osascript", "-e", script]]
    d = (desktop or "").lower()
    uri = "file://" + urllib.parse.quote(path)
    if "kde" in d or "plasma" in d:
        return [["plasma-apply-wallpaperimage", path]]
    if "xfce" in d:
        return [["xfconf-query", "-c", "xfce4-desktop", "-p",
                 "/backdrop/screen0/monitor0/workspace0/last-image", "-s", path]]
    if "mate" in d:
        return [["gsettings", "set", "org.mate.background", "picture-filename", path]]
    if "cinnamon" in d:
        return [["gsettings", "set", "org.cinnamon.desktop.background", "picture-uri", uri]]
    if have("gsettings") and (d == "" or any(k in d for k in ("gnome", "unity", "budgie", "pantheon", "ubuntu", "zorin", "pop", "cosmic"))):
        return [["gsettings", "set", "org.gnome.desktop.background", "picture-uri", uri],
                ["gsettings", "set", "org.gnome.desktop.background", "picture-uri-dark", uri],
                ["gsettings", "set", "org.gnome.desktop.background", "picture-options", "zoom"]]
    if have("feh"):
        return [["feh", "--bg-fill", path]]
    return []


def set_wallpaper(path, platform=None):
    """Set a still image as the desktop wallpaper on Windows, macOS or Linux."""
    plat = platform_name(platform)
    if plat == "windows":
        ctypes.windll.user32.SystemParametersInfoW(20, 0, os.path.abspath(path), 3)
        return
    cmds = wallpaper_commands(path, os.environ.get("XDG_CURRENT_DESKTOP", ""), platform,
                              lambda c: shutil.which(c) is not None)
    if not cmds:
        raise RuntimeError("this desktop is not supported - set the saved still image manually")
    for c in cmds:
        subprocess.run(c, check=True, capture_output=True, timeout=30)


def crop_to_aspect(img, ar):
    w, h = img.size
    if w / h > ar:
        nw = int(h * ar)
        x = (w - nw) // 2
        return img.crop((x, 0, x + nw, h))
    nh = int(w / ar)
    y = (h - nh) // 2
    return img.crop((0, y, w, y + nh))


def unique(p):
    b, e = os.path.splitext(p)
    q, i = p, 1
    while os.path.exists(q):
        i += 1
        q = f"{b}_{i}{e}"
    return q


_pipes = {}


def get_pipe(model_label, use_gpu, log=print):
    import torch
    from transformers import pipeline
    name = MODELS.get(model_label, MODELS["Small (fast)"])
    dev = pick_device(torch, use_gpu)
    key = (name, dev)
    if key not in _pipes:
        log("Loading AI depth model (first time downloads it - internet needed)...")
        _pipes[key] = pipeline("depth-estimation", model=name, device=dev)
    return _pipes[key]


def process(path, o, log, progress, cancel):
    log("Loading photo...")
    img = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    fmt = o["format"]
    maxside = SIZES.get(o["size"], 1920)
    if fmt == "GIF":
        maxside = min(maxside, 960)
    if o["crop_screen"]:
        sw, sh = screen_size()
        img = crop_to_aspect(img, sw / sh)
    w, h = img.size
    k = min(1.0, maxside / max(w, h))
    w, h = max(2, int(w * k) // 2 * 2), max(2, int(h * k) // 2 * 2)
    img = img.resize((w, h), Image.LANCZOS)
    progress(0.02)

    pipe = get_pipe(o["model"], o["gpu"], log)
    if cancel.is_set():
        raise Cancelled()
    log("Estimating depth...")
    d = np.array(pipe(img)["depth"].resize((w, h), Image.BICUBIC), dtype=np.float32)
    d = (d - d.min()) / (d.max() - d.min() + 1e-6)          # 1 = near, 0 = far
    if o["invert"]:
        d = 1.0 - d
    d = np.power(d, float(o["gamma"]))
    if float(o["blur"]) > 0:
        d = cv2.GaussianBlur(d, (0, 0), float(o["blur"]))
    progress(0.25)

    folder = o["out_dir"] or os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)
    stem0 = os.path.join(folder, os.path.splitext(os.path.basename(path))[0] + "_3d")
    video = unique(stem0 + EXTS[fmt])
    stem = os.path.splitext(video)[0]
    result = {"video": video, "folder": folder}

    if o["save_depth"]:
        result["depth"] = stem + "_depth.png"
        cv2.imwrite(result["depth"], (np.clip(d, 0, 1) * 255).astype(np.uint8))
    if o["save_still"] or o["set_wallpaper"]:
        result["still"] = stem + "_still.jpg"
        img.save(result["still"], quality=95)

    log("Rendering 3D motion...")
    fps = int(o["fps"])
    if fmt == "GIF":
        fps = min(fps, 50)   # browsers/viewers treat GIF delays under 20 ms as 100 ms
    n = max(2, int(o["duration"]) * fps)
    strength = float(o["strength"]) / 50.0
    amp = 0.015 * w * strength
    zoom_amp = 0.03 * strength
    sign = -1.0 if o["reverse"] else 1.0
    kdepth = (d - float(o["focus"])) * 2.0
    frame = np.array(img)
    xx, yy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    cx, cy = w / 2.0, h / 2.0
    motion = o["motion"]
    q = int(round(float(o["quality"])))

    writer, frames = None, []
    if fmt == "MP4 (H.264)":
        writer = imageio.get_writer(video, fps=fps, codec="libx264", quality=q,
                                    macro_block_size=None, pixelformat="yuv420p")
    elif fmt == "WebM (VP9)":
        writer = imageio.get_writer(video, fps=fps, codec="libvpx-vp9", quality=q,
                                    macro_block_size=None, pixelformat="yuv420p")
    try:
        for i in range(n):
            if cancel.is_set():
                raise Cancelled()
            a = sign * 2.0 * np.pi * i / n
            if motion == "Zoom (dolly)":
                z = zoom_amp * np.sin(a)
                mx = xx + (xx - cx) * z * kdepth
                my = yy + (yy - cy) * z * kdepth
            else:
                if motion == "Circle":
                    dx, dy = amp * np.cos(a), amp * 0.5 * np.sin(a)
                elif motion == "Horizontal sway":
                    dx, dy = amp * np.sin(a), 0.0
                elif motion == "Vertical sway":
                    dx, dy = 0.0, amp * np.sin(a)
                else:  # Figure-8
                    dx, dy = amp * np.sin(a), amp * 0.5 * np.sin(2 * a)
                mx, my = xx + dx * kdepth, yy + dy * kdepth
            out = cv2.remap(frame, mx.astype(np.float32), my.astype(np.float32),
                            cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
            if writer is not None:
                writer.append_data(out)
            else:
                frames.append(Image.fromarray(out))
            if i % 5 == 0:
                progress(0.25 + 0.70 * (i + 1) / n)
    finally:
        if writer is not None:
            writer.close()
    if fmt == "GIF":
        log("Saving GIF...")
        # GIF delays are in 10 ms steps: spread the rounding so the loop length stays exact
        delays = [int(round((i + 1) * 100 / fps)) * 10 - int(round(i * 100 / fps)) * 10 for i in range(n)]
        frames[0].save(video, save_all=True, append_images=frames[1:], duration=delays, loop=0)

    if o["set_wallpaper"] and "still" in result:
        try:
            set_wallpaper(result["still"])
            log("Still image set as the desktop wallpaper.")
        except Exception as e:
            log(f"Could not set wallpaper: {e}")
    progress(1.0)
    log("Done: " + video)
    return result


class App:
    def __init__(self, root, files):
        self.root = root
        root.title("Photo to 3D Wallpaper")
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        set_screen_size(sw, sh)
        root.geometry("780x%d" % max(560, min(820, sh - 100)))   # fits small laptop screens too
        root.minsize(640, 540)
        if platform_name() == "linux":
            try:
                ttk.Style().theme_use("clam")
            except Exception:
                pass
        self.s = load_settings()
        self.vars = {}
        self.q = queue.Queue()
        self.cancel = threading.Event()
        self.worker = None
        self.files = []
        self.build_ui()
        for f in files:
            self.add_file(f)
        root.protocol("WM_DELETE_WINDOW", self.on_close)
        if platform_name() == "macos":   # photos dropped on the app icon / "Open With"
            try:
                root.createcommand("::tk::mac::OpenDocument", lambda *paths: [self.add_file(p) for p in paths])
            except Exception:
                pass
        self._poll_id = root.after(100, self.poll)

    # ---------- widgets ----------
    def var(self, key, kind):
        cls = {"s": tk.StringVar, "i": tk.IntVar, "d": tk.DoubleVar, "b": tk.BooleanVar}[kind]
        v = cls(value=self.s[key])
        self.vars[key] = v
        return v

    def combo(self, parent, row, label, key, values):
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", padx=8, pady=5)
        ttk.Combobox(parent, textvariable=self.var(key, "s"), values=list(values),
                     state="readonly", width=30).grid(row=row, column=1, sticky="w", padx=8)

    def check(self, parent, row, label, key):
        ttk.Checkbutton(parent, text=label, variable=self.var(key, "b")).grid(
            row=row, column=0, columnspan=3, sticky="w", padx=8, pady=3)

    def slider(self, parent, row, label, key, lo, hi, fmt="{:.0f}"):
        v = self.var(key, "d")
        lab = ttk.Label(parent, width=6)

        def upd(*_):
            lab.config(text=fmt.format(v.get()))
        v.trace_add("write", upd)
        upd()
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", padx=8, pady=5)
        ttk.Scale(parent, from_=lo, to=hi, variable=v, length=280).grid(row=row, column=1, sticky="w", padx=8)
        lab.grid(row=row, column=2, sticky="w")

    def build_ui(self):
        r = self.root
        top = ttk.LabelFrame(r, text="Photos")
        top.pack(fill="x", padx=8, pady=6)
        top.columnconfigure(0, weight=1)
        self.lb = tk.Listbox(top, height=5, selectmode="extended")
        self.lb.grid(row=0, column=0, rowspan=3, sticky="nsew", padx=6, pady=6)
        ttk.Button(top, text="Add photos...", command=self.add_dialog).grid(row=0, column=1, sticky="ew", padx=6, pady=2)
        ttk.Button(top, text="Remove selected", command=self.remove_sel).grid(row=1, column=1, sticky="ew", padx=6, pady=2)
        ttk.Button(top, text="Clear list", command=self.clear).grid(row=2, column=1, sticky="ew", padx=6, pady=2)

        nb = ttk.Notebook(r)
        nb.pack(fill="x", padx=8, pady=4)

        t1 = ttk.Frame(nb)
        nb.add(t1, text="Output")
        self.combo(t1, 0, "Format", "format", FORMATS)
        self.combo(t1, 1, "Max size (longest side)", "size", SIZES.keys())
        self.combo(t1, 2, "Frame rate (fps)", "fps", ["15", "24", "30", "60"])
        ttk.Label(t1, text="Loop length (seconds)").grid(row=3, column=0, sticky="w", padx=8, pady=5)
        ttk.Spinbox(t1, from_=1, to=20, width=6, textvariable=self.var("duration", "i")).grid(row=3, column=1, sticky="w", padx=8)
        self.slider(t1, 4, "Video quality (1-10)", "quality", 1, 10)
        self.check(t1, 5, "Crop photo to my screen's shape (fills wallpaper without bars)", "crop_screen")
        ttk.Label(t1, text="Save to folder").grid(row=6, column=0, sticky="w", padx=8, pady=5)
        ttk.Entry(t1, textvariable=self.var("out_dir", "s"), width=40).grid(row=6, column=1, sticky="w", padx=8)
        ttk.Button(t1, text="Browse...", command=self.pick_dir).grid(row=6, column=2, padx=4)
        ttk.Label(t1, text="(leave empty to save next to each photo)").grid(row=7, column=1, sticky="w", padx=8)

        t2 = ttk.Frame(nb)
        nb.add(t2, text="Motion")
        self.combo(t2, 0, "Motion type", "motion", MOTIONS)
        self.slider(t2, 1, "Motion strength", "strength", 5, 100)
        self.slider(t2, 2, "Focus depth (what stays still)", "focus", 0, 1, "{:.2f}")
        self.check(t2, 3, "Reverse direction", "reverse")

        t3 = ttk.Frame(nb)
        nb.add(t3, text="Depth / AI")
        self.combo(t3, 0, "AI depth model", "model", MODELS.keys())
        self.slider(t3, 1, "Depth contrast (gamma)", "gamma", 0.5, 2.5, "{:.2f}")
        self.slider(t3, 2, "Depth smoothing", "blur", 0, 20)
        self.check(t3, 3, "Invert depth (if near/far looks swapped)", "invert")
        self.check(t3, 4, "Use NVIDIA GPU if available", "gpu")

        t4 = ttk.Frame(nb)
        nb.add(t4, text="After conversion")
        self.check(t4, 0, "Save depth map image", "save_depth")
        self.check(t4, 1, "Save a still image of the photo", "save_still")
        self.check(t4, 2, "Set the still image as my desktop wallpaper", "set_wallpaper")
        self.check(t4, 3, "Open output folder when finished", "open_folder")
        self.check(t4, 4, "Play the result with the default app", "play_video")

        bar = ttk.Frame(r)
        bar.pack(fill="x", padx=8, pady=6)
        self.go = ttk.Button(bar, text="Convert", command=self.start)
        self.go.pack(side="left")
        self.stop = ttk.Button(bar, text="Cancel", command=self.cancel.set, state="disabled")
        self.stop.pack(side="left", padx=6)
        ttk.Button(bar, text="Reset options", command=self.reset).pack(side="right")

        self.pb = ttk.Progressbar(r, maximum=100)
        self.pb.pack(fill="x", padx=8)
        self.log = tk.Text(r, height=10, state="disabled")
        self.log.pack(fill="both", expand=True, padx=8, pady=6)

    # ---------- file list ----------
    def add_file(self, p):
        p = os.path.abspath(p)
        if os.path.isfile(p) and p not in self.files:
            self.files.append(p)
            self.lb.insert("end", p)

    def add_dialog(self):
        for p in filedialog.askopenfilenames(
                title="Choose photos",
                filetypes=[("Images", "*.jpg *.jpeg *.png *.webp *.bmp *.tif *.tiff"), ("All files", "*.*")]):
            self.add_file(p)

    def remove_sel(self):
        for i in reversed(self.lb.curselection()):
            self.lb.delete(i)
            del self.files[i]

    def clear(self):
        self.lb.delete(0, "end")
        self.files.clear()

    def pick_dir(self):
        d = filedialog.askdirectory()
        if d:
            self.vars["out_dir"].set(d)

    def reset(self):
        for k, v in self.vars.items():
            v.set(DEFAULTS[k])

    # ---------- running ----------
    def collect(self):
        return {k: v.get() for k, v in self.vars.items()}

    def write(self, msg):
        self.log.config(state="normal")
        self.log.insert("end", msg + "\n")
        self.log.see("end")
        self.log.config(state="disabled")

    def start(self):
        if not self.files:
            messagebox.showinfo("Photo to 3D", "Add at least one photo first.")
            return
        o = self.collect()
        save_settings(o)
        self.cancel.clear()
        self.go.config(state="disabled")
        self.stop.config(state="normal")
        self.pb["value"] = 0
        self.worker = threading.Thread(target=self.run_batch, args=(list(self.files), o), daemon=True)
        self.worker.start()

    def run_batch(self, files, o):
        results = []
        try:
            for idx, f in enumerate(files):
                if self.cancel.is_set():
                    raise Cancelled()
                self.q.put(("log", f"[{idx + 1}/{len(files)}] {os.path.basename(f)}"))
                res = process(f, o, lambda m: self.q.put(("log", m)),
                              lambda p, idx=idx: self.q.put(("prog", (idx + p) / len(files) * 100)),
                              self.cancel)
                results.append(res)
            self.q.put(("done", (results, o)))
        except Cancelled:
            self.q.put(("log", "Cancelled."))
            self.q.put(("end", None))
        except Exception:
            self.q.put(("log", "Error:\n" + traceback.format_exc()))
            self.q.put(("end", None))

    def poll(self):
        try:
            while True:
                kind, data = self.q.get_nowait()
                if kind == "log":
                    self.write(data)
                elif kind == "prog":
                    self.pb["value"] = data
                elif kind == "done":
                    results, o = data
                    self.finish(results, o)
                elif kind == "end":
                    self.go.config(state="normal")
                    self.stop.config(state="disabled")
        except queue.Empty:
            pass
        self._poll_id = self.root.after(100, self.poll)

    def finish(self, results, o):
        self.go.config(state="normal")
        self.stop.config(state="disabled")
        self.write("All finished.")
        if results:
            if o["open_folder"]:
                open_path(results[-1]["folder"])
            if o["play_video"]:
                open_path(results[-1]["video"])

    def on_close(self):
        save_settings(self.collect())
        try:
            self.root.after_cancel(self._poll_id)
        except Exception:
            pass
        self.root.destroy()


def main():
    # Installer hook:  PhotoTo3D.exe --download-model small|base|large
    if len(sys.argv) >= 3 and sys.argv[1] == "--download-model":
        label = {"small": "Small (fast)", "base": "Base (balanced)",
                 "large": "Large (best quality, slow)"}.get(sys.argv[2].lower(), "Small (fast)")
        try:
            get_pipe(label, False)
        except Exception:
            pass
        return
    root = tk.Tk()
    App(root, [a for a in sys.argv[1:] if not a.startswith("-")])
    root.mainloop()


if __name__ == "__main__":
    main()
