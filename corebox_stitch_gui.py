"""
CoreBox Image Stitcher — GUI Edition
=====================================
Single-file tkinter UI for corebox_stitch.py logic.
Package into a standalone .exe with:

    pip install pyinstaller pillow
    pyinstaller --onefile --windowed --name "CoreBox Stitcher" corebox_stitch_gui.py

"""

import re
import threading
import statistics
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
from PIL import Image

# ── Palette ───────────────────────────────────────────────────────────────────
BG        = "#1C1C1E"   # near-black (rock)
SURFACE   = "#2C2C2E"   # raised panels
BORDER    = "#3A3A3C"   # hairline dividers
ACCENT    = "#C8963A"   # ochre / iron-oxide — core-tray colour
TEXT      = "#F5F5F0"   # off-white
SUBTEXT   = "#8E8E93"   # muted label
SUCCESS   = "#34C759"
ERROR_COL = "#FF453A"
FONT      = ("Segoe UI", 10)
FONT_SM   = ("Segoe UI", 9)
FONT_LG   = ("Segoe UI", 13, "bold")


# ── Core stitching logic (unchanged from CLI version) ─────────────────────────

def natural_sort_key(path: Path):
    parts = re.split(r'(\d+)', path.stem)
    return [int(p) if p.isdigit() else p.lower() for p in parts]


def collect_images(folder: Path) -> list:
    extensions = {'.jpg', '.jpeg', '.JPG', '.JPEG'}
    images = [f for f in folder.iterdir() if f.suffix in extensions]
    images.sort(key=natural_sort_key)
    return images


def normalize_to_target(img: Image.Image, target_w: int, target_h: int) -> Image.Image:
    img_ratio    = img.width  / img.height
    target_ratio = target_w / target_h
    if img_ratio > target_ratio:
        new_w = target_w
        new_h = round(target_w / img_ratio)
    else:
        new_h = target_h
        new_w = round(target_h * img_ratio)
    resized = img.resize((new_w, new_h), Image.LANCZOS)
    canvas  = Image.new("RGB", (target_w, target_h), (255, 255, 255))
    canvas.paste(resized, ((target_w - new_w) // 2, (target_h - new_h) // 2))
    return canvas


def build_canvas(image_paths, rows, gap, border, normalize, progress_cb):
    """
    Same logic as CLI version; progress_cb(current, total, message) called
    periodically so the GUI can update its progress bar.
    """
    total = len(image_paths)
    imgs  = []

    for i, p in enumerate(image_paths):
        progress_cb(i, total, f"Loading {p.name} …")
        imgs.append(Image.open(p))

    if normalize:
        widths  = [im.width  for im in imgs]
        heights = [im.height for im in imgs]
        med_w   = round(statistics.median(widths))
        med_h   = round(statistics.median(heights))
        progress_cb(total * 0.5, total * 1.5, f"Normalising to {med_w}×{med_h} px …")
        imgs = [normalize_to_target(im, med_w, med_h) for im in imgs]

    n_cols = (len(imgs) + rows - 1) // rows

    col_widths, col_heights = [], []
    for c in range(n_cols):
        col_imgs = imgs[c * rows : (c + 1) * rows]
        col_widths.append(max(im.width  for im in col_imgs))
        col_heights.append(sum(im.height for im in col_imgs))

    inner_w  = sum(col_widths) + gap * (n_cols - 1)
    inner_h  = max(col_heights)
    canvas_w = inner_w + 2 * border
    canvas_h = inner_h + 2 * border

    progress_cb(total * 1.2, total * 1.5, f"Building canvas {canvas_w}×{canvas_h} px …")
    canvas = Image.new("RGB", (canvas_w, canvas_h), color=(255, 255, 255))

    x_offset = border
    for c in range(n_cols):
        y_offset = border
        col_imgs = imgs[c * rows : (c + 1) * rows]
        for img in col_imgs:
            canvas.paste(img, (x_offset, y_offset))
            y_offset += img.height
        x_offset += col_widths[c] + gap

    return canvas


# ── GUI ───────────────────────────────────────────────────────────────────────

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("CoreBox Image Stitcher")
        self.resizable(False, False)
        self.configure(bg=BG)

        self._build_ui()
        self.eval('tk::PlaceWindow . center')

    # ── UI construction ──────────────────────────────────────────────────────

    def _build_ui(self):
        pad = dict(padx=18, pady=6)

        # ── Header ──────────────────────────────────────────────────────────
        hdr = tk.Frame(self, bg=ACCENT, height=4)
        hdr.pack(fill="x")

        title_frm = tk.Frame(self, bg=BG)
        title_frm.pack(fill="x", padx=18, pady=(14, 4))
        tk.Label(title_frm, text="CoreBox Image Stitcher",
                 font=FONT_LG, fg=ACCENT, bg=BG).pack(side="left")
        tk.Label(title_frm, text="v2.0 · GUI",
                 font=FONT_SM, fg=SUBTEXT, bg=BG).pack(side="left", padx=8)

        sep(self)

        # ── Input folder ────────────────────────────────────────────────────
        section(self, "INPUT / OUTPUT")
        row = tk.Frame(self, bg=BG)
        row.pack(fill="x", **pad)
        tk.Label(row, text="Image folder", font=FONT, fg=TEXT, bg=BG,
                 width=16, anchor="w").pack(side="left")
        self.var_folder = tk.StringVar()
        entry(row, self.var_folder, width=38).pack(side="left", padx=(0, 6))
        btn(row, "Browse …", self._pick_folder).pack(side="left")

        row2 = tk.Frame(self, bg=BG)
        row2.pack(fill="x", **pad)
        tk.Label(row2, text="Output filename", font=FONT, fg=TEXT, bg=BG,
                 width=16, anchor="w").pack(side="left")
        self.var_output = tk.StringVar(value="corebox_combined.jpg")
        entry(row2, self.var_output, width=38).pack(side="left", padx=(0, 6))
        btn(row2, "Save as …", self._pick_output).pack(side="left")

        sep(self)

        # ── Parameters ──────────────────────────────────────────────────────
        section(self, "LAYOUT PARAMETERS")

        params = [
            ("Rows per column",    "var_rows",    "8",   "images stacked vertically in one column"),
            ("Column gap (px)",    "var_gap",     "300", "white space between columns"),
            ("Border (px)",        "var_border",  "900", "white margin on all four sides"),
            ("JPEG quality (1-95)","var_quality", "70",  "higher = larger file, sharper result"),
        ]
        for label, attr, default, tip in params:
            r = tk.Frame(self, bg=BG)
            r.pack(fill="x", **pad)
            tk.Label(r, text=label, font=FONT, fg=TEXT, bg=BG,
                     width=20, anchor="w").pack(side="left")
            var = tk.StringVar(value=default)
            setattr(self, attr, var)
            entry(r, var, width=8).pack(side="left", padx=(0, 10))
            tk.Label(r, text=tip, font=FONT_SM, fg=SUBTEXT, bg=BG).pack(side="left")

        # ── Normalize toggle ────────────────────────────────────────────────
        r = tk.Frame(self, bg=BG)
        r.pack(fill="x", padx=18, pady=(2, 6))
        self.var_normalize = tk.BooleanVar(value=True)
        chk = tk.Checkbutton(r, text="Median-based size normalisation (recommended)",
                             variable=self.var_normalize,
                             font=FONT, fg=TEXT, bg=BG,
                             selectcolor=SURFACE, activebackground=BG,
                             activeforeground=TEXT, cursor="hand2")
        chk.pack(side="left")

        sep(self)

        # ── Progress ────────────────────────────────────────────────────────
        section(self, "PROGRESS")
        self.var_status = tk.StringVar(value="Ready — choose a folder and press Run.")
        tk.Label(self, textvariable=self.var_status,
                 font=FONT_SM, fg=SUBTEXT, bg=BG,
                 anchor="w").pack(fill="x", padx=18, pady=(0, 6))

        pbar_frame = tk.Frame(self, bg=BG)
        pbar_frame.pack(fill="x", padx=18, pady=(0, 10))

        style = ttk.Style(self)
        style.theme_use("default")
        style.configure("Accent.Horizontal.TProgressbar",
                        troughcolor=SURFACE,
                        background=ACCENT,
                        bordercolor=BORDER,
                        lightcolor=ACCENT,
                        darkcolor=ACCENT)

        self.pbar = ttk.Progressbar(pbar_frame, style="Accent.Horizontal.TProgressbar",
                                    orient="horizontal", length=460, mode="determinate")
        self.pbar.pack(fill="x")

        # ── Run button ──────────────────────────────────────────────────────
        btn_frame = tk.Frame(self, bg=BG)
        btn_frame.pack(pady=(4, 18))
        self.run_btn = tk.Button(
            btn_frame, text="▶  Run Stitcher",
            font=("Segoe UI", 11, "bold"),
            bg=ACCENT, fg="#1C1C1E",
            activebackground="#E0AA50", activeforeground="#1C1C1E",
            relief="flat", cursor="hand2",
            padx=28, pady=8,
            command=self._start,
        )
        self.run_btn.pack()

    # ── Actions ──────────────────────────────────────────────────────────────

    def _pick_folder(self):
        d = filedialog.askdirectory(title="Select folder containing JPG images")
        if d:
            self.var_folder.set(d)
            # Auto-fill output path if blank
            if not self.var_output.get().strip():
                self.var_output.set(str(Path(d) / "corebox_combined.jpg"))

    def _pick_output(self):
        f = filedialog.asksaveasfilename(
            title="Choose output file",
            defaultextension=".jpg",
            filetypes=[("JPEG image", "*.jpg *.jpeg"), ("All files", "*.*")],
        )
        if f:
            self.var_output.set(f)

    def _start(self):
        folder = self.var_folder.get().strip()
        output = self.var_output.get().strip()

        if not folder:
            messagebox.showerror("Missing input", "Please choose an image folder first.")
            return
        if not Path(folder).is_dir():
            messagebox.showerror("Invalid folder", f"'{folder}' is not a valid directory.")
            return
        if not output:
            messagebox.showerror("Missing output", "Please specify an output filename.")
            return

        try:
            rows    = int(self.var_rows.get())
            gap     = int(self.var_gap.get())
            border  = int(self.var_border.get())
            quality = int(self.var_quality.get())
            assert 1 <= quality <= 95
            assert rows >= 1
            assert gap  >= 0
            assert border >= 0
        except Exception:
            messagebox.showerror("Invalid parameters",
                                 "Check that all numeric fields contain valid positive integers\n"
                                 "and JPEG quality is between 1 and 95.")
            return

        normalize = self.var_normalize.get()

        self.run_btn.config(state="disabled")
        self.pbar["value"] = 0
        self._status("Scanning folder …", SUBTEXT)

        threading.Thread(
            target=self._run_worker,
            args=(folder, output, rows, gap, border, quality, normalize),
            daemon=True,
        ).start()

    def _run_worker(self, folder, output, rows, gap, border, quality, normalize):
        try:
            image_paths = collect_images(Path(folder))
            if not image_paths:
                self._done_error("No JPG images found in the selected folder.")
                return

            total_steps = len(image_paths) * (1.5 if normalize else 1.0)

            def progress_cb(current, total, msg):
                pct = min(100, int(current / total * 95))   # reserve 5 % for save
                self.after(0, self._update_progress, pct, msg)

            canvas = build_canvas(image_paths, rows, gap, border, normalize, progress_cb)

            self.after(0, self._update_progress, 97, "Saving JPEG …")

            out_path = Path(output)
            if not out_path.is_absolute():
                out_path = Path(folder) / out_path
            out_path.parent.mkdir(parents=True, exist_ok=True)

            canvas.save(str(out_path), "JPEG", quality=quality, subsampling=0)
            size_mb = out_path.stat().st_size / (1024 * 1024)

            self.after(0, self._done_success,
                       f"Saved → {out_path.name}  ({size_mb:.1f} MB)",
                       str(out_path))

        except Exception as exc:
            self.after(0, self._done_error, str(exc))

    # ── UI state helpers ─────────────────────────────────────────────────────

    def _update_progress(self, pct, msg):
        self.pbar["value"] = pct
        self._status(f"[{pct:3d}%]  {msg}", SUBTEXT)

    def _done_success(self, msg, full_path):
        self.pbar["value"] = 100
        self._status(f"✔  {msg}", SUCCESS)
        self.run_btn.config(state="normal")
        messagebox.showinfo(
            "Done!",
            f"Stitching complete.\n\n{msg}\n\nOpen the output folder to view the result.",
        )

    def _done_error(self, msg):
        self.pbar["value"] = 0
        self._status(f"✖  {msg}", ERROR_COL)
        self.run_btn.config(state="normal")
        messagebox.showerror("Error", msg)

    def _status(self, text, color=SUBTEXT):
        self.var_status.set(text)
        # Find the label widget by scanning children — simpler than storing a ref
        for w in self.winfo_children():
            if isinstance(w, tk.Label) and w.cget("textvariable") == str(self.var_status):
                w.config(fg=color)
                break


# ── Widget helpers ────────────────────────────────────────────────────────────

def sep(parent):
    tk.Frame(parent, bg=BORDER, height=1).pack(fill="x", padx=18, pady=8)


def section(parent, title):
    tk.Label(parent, text=title, font=("Segoe UI", 8, "bold"),
             fg=SUBTEXT, bg=BG).pack(anchor="w", padx=18, pady=(4, 0))


def entry(parent, var, width=20):
    e = tk.Entry(parent, textvariable=var, width=width,
                 bg=SURFACE, fg=TEXT, insertbackground=TEXT,
                 relief="flat", font=FONT,
                 highlightthickness=1, highlightbackground=BORDER,
                 highlightcolor=ACCENT)
    return e


def btn(parent, text, cmd):
    return tk.Button(parent, text=text, command=cmd,
                     bg=SURFACE, fg=TEXT,
                     activebackground=BORDER, activeforeground=TEXT,
                     relief="flat", font=FONT_SM,
                     cursor="hand2", padx=10, pady=3)


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    app = App()
    app.mainloop()
