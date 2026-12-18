"""Tk / matplotlib application to select ROIs on the detector image and
integrate them over all steps of a scan."""
from __future__ import annotations

import json
import os
import sys
import tkinter as tk
import tkinter.font as tkfont
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import matplotlib
import numpy as np
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib.colors import LogNorm, Normalize
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle
from matplotlib.text import Text
from matplotlib.widgets import RectangleSelector

from . import __version__
from .nexus import ScanData, load_scan
from .roi import ROI, integrate, normalise, write_csv

COLORS = matplotlib.colormaps["tab10"].colors
NEXUS_TYPES = [("NeXus files", "*.nxs *.nx5 *.hdf *.h5 *.hdf5"), ("All files", "*")]
COLORMAPS = ("viridis", "gray", "jet", "coolwarm", "inferno", "hot")
FONT_SIZES = (6, 30)

DEFAULT_SETTINGS = {
    "font_size": 10,         # points, used for the controls and the plots
    "colormap": "viridis",
    "reverse_colormap": False,
    "log_scale": False,
    "zero_on_right": True,   # IN5 view: scattering to the left, 2theta = 0 on the right
}


def settings_path() -> Path:
    if sys.platform.startswith("win"):
        base = Path(os.environ.get("APPDATA", Path.home()))
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return base / "in5-roi" / "settings.json"


def load_settings() -> dict:
    settings = dict(DEFAULT_SETTINGS)
    try:
        with open(settings_path(), encoding="utf-8") as fh:
            saved = json.load(fh)
        settings.update({k: type(DEFAULT_SETTINGS[k])(v) for k, v in saved.items()
                         if k in DEFAULT_SETTINGS})
    except (OSError, ValueError, TypeError):
        pass
    if settings["colormap"] not in COLORMAPS:
        settings["colormap"] = DEFAULT_SETTINGS["colormap"]
    settings["font_size"] = min(max(settings["font_size"], FONT_SIZES[0]), FONT_SIZES[1])
    return settings


def save_settings(settings: dict) -> None:
    path = settings_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(settings, fh, indent=2)
    except OSError:
        pass  # preferences are a convenience only


def _edges(centres: np.ndarray) -> np.ndarray:
    """Bin edges from (possibly irregular, possibly decreasing) bin centres."""
    c = np.asarray(centres, dtype=float)
    mid = 0.5 * (c[1:] + c[:-1])
    return np.concatenate([[c[0] - (mid[0] - c[0])], mid, [c[-1] + (c[-1] - mid[-1])]])


class App(ttk.Frame):
    def __init__(self, master: tk.Tk, path: str | None = None, rois: list[ROI] | None = None,
                 norm: str = "monitor", font_size: int | None = None):
        super().__init__(master)
        self.master = master
        settings = load_settings()
        if font_size is not None:
            settings["font_size"] = min(max(int(font_size), FONT_SIZES[0]), FONT_SIZES[1])
        self.scan: ScanData | None = None
        self.rois: list[ROI] = list(rois or [])
        self.result: tuple[list[ROI], list[np.ndarray]] | None = None  # last integration
        self.mesh = None
        self.colorbar = None
        self.roi_artists: list = []

        self.var_step = tk.IntVar(value=0)
        self.var_sum = tk.BooleanVar(value=False)
        self.var_log = tk.BooleanVar(value=settings["log_scale"])
        self.var_zero_right = tk.BooleanVar(value=settings["zero_on_right"])
        self.var_cmap = tk.StringVar(value=settings["colormap"])
        self.var_reverse = tk.BooleanVar(value=settings["reverse_colormap"])
        self.var_font = tk.IntVar(value=settings["font_size"])
        self.font_size = settings["font_size"]
        self.wrapped_labels: list[ttk.Label] = []
        self.toolbars: list[NavigationToolbar2Tk] = []
        self.var_norm = tk.StringVar(value=norm)
        self.var_name = tk.StringVar(value="")
        self.var_lim = {k: tk.StringVar() for k in ("tt_min", "tt_max", "h_min", "h_max")}
        self.var_status = tk.StringVar(value="Open a scan file to start.")
        self.var_file = tk.StringVar(value="no file")
        self.var_stepinfo = tk.StringVar(value="")

        self._build()
        self._apply_font_size()
        self.pack(fill="both", expand=True)
        self._refresh_roi_list()
        if path:
            self.open_file(path)

    # ------------------------------------------------------------------ layout
    def _build(self):
        self.master.title(f"IN5 scan ROI integration {__version__}")
        side = self._scrollable_side_panel()
        main = ttk.PanedWindow(self, orient="vertical")
        main.pack(side="left", fill="both", expand=True)

        # --- file
        box = ttk.LabelFrame(side, text="Scan file", padding=4)
        box.pack(fill="x", pady=3)
        ttk.Button(box, text="Open…", command=self.ask_open).pack(fill="x")
        lab = ttk.Label(box, textvariable=self.var_file, justify="left")
        lab.pack(fill="x")
        self.wrapped_labels.append(lab)

        # --- image display
        box = ttk.LabelFrame(side, text="Detector image", padding=4)
        box.pack(fill="x", pady=3)
        self.scale = tk.Scale(box, from_=0, to=0, orient="horizontal", variable=self.var_step,
                              label="Scan step", command=lambda _v: self.update_image())
        self.scale.pack(fill="x")
        ttk.Label(box, textvariable=self.var_stepinfo).pack(fill="x")
        ttk.Checkbutton(box, text="Sum of all steps", variable=self.var_sum,
                        command=self.update_image).pack(anchor="w")
        ttk.Checkbutton(box, text="Logarithmic colour scale", variable=self.var_log,
                        command=self.update_image).pack(anchor="w")
        ttk.Checkbutton(box, text="2θ = 0 on the right (IN5 view)", variable=self.var_zero_right,
                        command=self._apply_invert).pack(anchor="w")
        row = ttk.Frame(box)
        row.pack(fill="x", pady=(2, 0))
        ttk.Label(row, text="Colour map").pack(side="left")
        combo = ttk.Combobox(row, textvariable=self.var_cmap, values=COLORMAPS, state="readonly",
                             width=9)
        combo.pack(side="left", padx=4)
        combo.bind("<<ComboboxSelected>>", lambda _e: self.update_image())
        ttk.Checkbutton(row, text="Reversed", variable=self.var_reverse,
                        command=self.update_image).pack(side="left")
        row = ttk.Frame(box)
        row.pack(fill="x", pady=(2, 0))
        ttk.Label(row, text="Font size").pack(side="left")
        spin = ttk.Spinbox(row, from_=FONT_SIZES[0], to=FONT_SIZES[1], increment=1, width=4,
                           textvariable=self.var_font, command=self._apply_font_size)
        spin.pack(side="left", padx=4)
        spin.bind("<Return>", lambda _e: self._apply_font_size())
        spin.bind("<FocusOut>", lambda _e: self._apply_font_size())

        # --- ROI definition
        box = ttk.LabelFrame(side, text="Region of interest (drag on image)", padding=4)
        box.pack(fill="x", pady=3)
        grid = ttk.Frame(box)
        grid.pack(fill="x")
        for row, (lab, lo, hi) in enumerate((("2θ (deg)", "tt_min", "tt_max"),
                                             ("Height (cm)", "h_min", "h_max"))):
            ttk.Label(grid, text=lab).grid(row=row, column=0, sticky="w")
            for col, key in enumerate((lo, hi), start=1):
                ent = ttk.Entry(grid, textvariable=self.var_lim[key], width=9)
                ent.grid(row=row, column=col, padx=2, pady=1)
                ent.bind("<Return>", lambda _e: self._entries_to_selector())
                ent.bind("<FocusOut>", lambda _e: self._entries_to_selector())
        ttk.Label(grid, text="Name").grid(row=2, column=0, sticky="w")
        ttk.Entry(grid, textvariable=self.var_name, width=20).grid(row=2, column=1, columnspan=2,
                                                                   sticky="we", padx=2)
        buttons = ttk.Frame(box)
        buttons.pack(fill="x", pady=2)
        ttk.Button(buttons, text="Add ROI", command=self.add_roi).pack(side="left", expand=True, fill="x")
        ttk.Button(buttons, text="Remove", command=self.remove_roi).pack(side="left", expand=True, fill="x")
        ttk.Button(buttons, text="Clear", command=self.clear_rois).pack(side="left", expand=True, fill="x")
        self.tree = ttk.Treeview(box, columns=("tt", "h", "npix"), height=4, selectmode="browse")
        self.tree.heading("#0", text="Name")
        self.tree.heading("tt", text="2θ (deg)")
        self.tree.heading("h", text="Height (cm)")
        self.tree.heading("npix", text="Pixels")
        self.tree.pack(fill="x")
        self.tree.bind("<<TreeviewSelect>>", self._on_tree_select)

        # --- integration
        box = ttk.LabelFrame(side, text="Integration", padding=4)
        box.pack(fill="x", pady=3)
        ttk.Button(box, text="Integrate ROIs over all steps", command=self.run_integration).pack(fill="x", pady=2)
        ttk.Label(box, text="Normalisation:").pack(anchor="w")
        for value, text in (("none", "None (raw counts)"), ("monitor", "Monitor"), ("time", "Time (counts/s)")):
            ttk.Radiobutton(box, text=text, value=value, variable=self.var_norm,
                            command=self.plot_result).pack(anchor="w")
        ttk.Button(box, text="Export CSV…", command=self.export_csv).pack(fill="x", pady=2)

        lab = ttk.Label(side, textvariable=self.var_status, justify="left", foreground="#444")
        lab.pack(fill="x", pady=6)
        self.wrapped_labels.append(lab)

        # --- figures
        self.fig_img = Figure(figsize=(9, 3.8), layout="constrained")
        self.ax_img = self.fig_img.add_subplot()
        self.fig_res = Figure(figsize=(9, 3.8), layout="constrained")
        self.ax_res = self.fig_res.add_subplot()
        for fig, weight in ((self.fig_img, 1), (self.fig_res, 1)):
            frame = ttk.Frame(main)
            canvas = FigureCanvasTkAgg(fig, master=frame)
            toolbar = NavigationToolbar2Tk(canvas, frame)
            toolbar.update()
            self.toolbars.append(toolbar)
            canvas.get_tk_widget().pack(fill="both", expand=True)
            main.add(frame, weight=weight)
        self.canvas_img = self.fig_img.canvas
        self.canvas_res = self.fig_res.canvas

        self.selector = RectangleSelector(
            self.ax_img, self._on_select, useblit=True, button=[1], interactive=True,
            minspanx=0.05, minspany=0.5, spancoords="data",
            props=dict(facecolor="none", edgecolor="red", linewidth=1.5, linestyle="--"))
        self._empty_plots()

    def _scrollable_side_panel(self) -> ttk.Frame:
        """Control panel with a vertical scroll bar, for large fonts or small screens."""
        outer = ttk.Frame(self)
        outer.pack(side="left", fill="y")
        bg = ttk.Style(self.master).lookup("TFrame", "background") or None
        canvas = tk.Canvas(outer, highlightthickness=0, borderwidth=0, background=bg)
        scrollbar = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="y")
        side = ttk.Frame(canvas, padding=6)
        canvas.create_window((0, 0), window=side, anchor="nw")
        side.bind("<Configure>", lambda _e: canvas.configure(
            scrollregion=canvas.bbox("all"), width=side.winfo_reqwidth()))

        def wheel(event):
            if event.num == 4 or getattr(event, "delta", 0) > 0:
                canvas.yview_scroll(-1, "units")
            else:
                canvas.yview_scroll(1, "units")

        events = ("<MouseWheel>", "<Button-4>", "<Button-5>")
        canvas.bind("<Enter>", lambda _e: [self.bind_all(ev, wheel) for ev in events])
        canvas.bind("<Leave>", lambda _e: [self.unbind_all(ev) for ev in events])
        return side

    def _empty_plots(self):
        self.ax_img.set_xlabel("2θ (deg)")
        self.ax_img.set_ylabel("Height (cm)")
        self.ax_res.set_xlabel("Scanned variable")
        self.ax_res.set_ylabel("Intensity")
        self.ax_res.grid(True, alpha=0.4)
        self._style_figure(self.fig_img)
        self._style_figure(self.fig_res)

    # ------------------------------------------------------------------ file
    def ask_open(self):
        initial = self.scan.path.parent if self.scan else Path.cwd()
        path = filedialog.askopenfilename(parent=self.master, title="Open IN5 scan file",
                                          initialdir=initial, filetypes=NEXUS_TYPES)
        if path:
            self.open_file(path)

    def open_file(self, path):
        self.master.config(cursor="watch")
        self.master.update_idletasks()
        try:
            scan = load_scan(path)
        except Exception as exc:  # noqa: BLE001 - show any reading problem to the user
            messagebox.showerror("Cannot read file", f"{path}\n\n{exc}", parent=self.master)
            return
        finally:
            self.master.config(cursor="")
        self.scan = scan
        self.result = None
        self.var_file.set(f"{scan.path.name}  (run {scan.run})\n{scan.title}\n"
                          f"{scan.n_steps} steps, scan of {scan.axis_label()}")
        self.scale.configure(to=scan.n_steps - 1)
        self.var_step.set(0)
        self._init_image()
        self._refresh_roi_list()
        self.ax_res.clear()
        self._empty_plots()
        self.var_status.set("Drag a rectangle on the image to define a ROI, "
                            "then 'Add ROI' and 'Integrate'.")

    # ------------------------------------------------------------------ image
    def _current_image(self) -> np.ndarray:
        if self.var_sum.get():
            img = self.scan.counts.sum(axis=0)
        else:
            img = self.scan.counts[self.var_step.get()]
        return img.T.astype(float)  # (pixels, tubes)

    def _make_cmap(self):
        name = self.var_cmap.get() + ("_r" if self.var_reverse.get() else "")
        cmap = matplotlib.colormaps[name].copy()
        cmap.set_bad(cmap(0.0))  # zero counts in log scale
        return cmap

    def _make_norm(self, img):
        vmax = max(float(img.max()), 1.0)
        return LogNorm(vmin=1.0, vmax=max(vmax, 10.0)) if self.var_log.get() else Normalize(0.0, vmax)

    def _init_image(self):
        scan = self.scan
        if self.colorbar is not None:
            self.colorbar.remove()
            self.colorbar = None
        if self.mesh is not None:
            self.mesh.remove()
        img = self._current_image()
        self.mesh = self.ax_img.pcolormesh(_edges(scan.two_theta), _edges(scan.height), img,
                                           cmap=self._make_cmap(), norm=self._make_norm(img),
                                           shading="flat")
        self.colorbar = self.fig_img.colorbar(self.mesh, ax=self.ax_img, pad=0.01, label="Counts")
        self.ax_img.set_xlim(scan.two_theta.min() - 0.5, scan.two_theta.max() + 0.5)
        self.ax_img.set_ylim(scan.height.min() - 1, scan.height.max() + 1)
        if self.var_zero_right.get():
            self.ax_img.invert_xaxis()
        self.ax_img.set_title(f"Run {scan.run}")
        self.update_image()

    def update_image(self):
        if self.scan is None:
            return
        img = self._current_image()
        self.mesh.set_array(img)
        self.mesh.set_cmap(self._make_cmap())
        self.mesh.set_norm(self._make_norm(img))
        self.colorbar.update_normal(self.mesh)
        step = self.var_step.get()
        if self.var_sum.get():
            self.var_stepinfo.set("showing the sum of all steps")
            self.ax_img.set_title(f"Run {self.scan.run} – sum of {self.scan.n_steps} steps")
        else:
            value = self.scan.scan_values[step]
            self.var_stepinfo.set(f"{self.scan.scan_label} = {value:g} {self.scan.scan_unit}")
            self.ax_img.set_title(f"Run {self.scan.run} – step {step}: "
                                  f"{self.scan.scan_label} = {value:g} {self.scan.scan_unit}")
        self._draw_rois()
        self._style_figure(self.fig_img)
        self._update_selection_status()

    def _apply_invert(self):
        x0, x1 = self.ax_img.get_xlim()
        if (x0 > x1) != self.var_zero_right.get():
            self.ax_img.set_xlim(x1, x0)
        self.canvas_img.draw_idle()

    def _draw_rois(self):
        for artist in self.roi_artists:
            artist.remove()
        self.roi_artists = []
        for i, roi in enumerate(self.rois):
            color = COLORS[i % len(COLORS)]
            rect = Rectangle((roi.tt_min, roi.h_min), roi.tt_max - roi.tt_min, roi.h_max - roi.h_min,
                             fill=False, edgecolor=color, linewidth=1.5)
            self.ax_img.add_patch(rect)
            txt = self.ax_img.text(roi.tt_min, roi.h_max, f" {roi.name}", color=color,
                                   va="bottom", ha="left", fontsize=max(self.font_size - 1, 5),
                                   fontweight="bold",
                                   clip_on=True)
            self.roi_artists += [rect, txt]
        self.canvas_img.draw_idle()

    # ------------------------------------------------------------------ fonts
    def _apply_font_size(self):
        """Apply the font size (points) to all Tk widgets and to both figures."""
        try:
            size = int(self.var_font.get())
        except (tk.TclError, ValueError):
            size = self.font_size
        size = min(max(size, FONT_SIZES[0]), FONT_SIZES[1])
        self.var_font.set(size)
        self.font_size = size

        for name in tkfont.names(self.master):
            small = name in ("TkSmallCaptionFont", "TkTooltipFont")
            tkfont.nametofont(name, root=self.master).configure(size=size - 1 if small else size)
        font = tkfont.nametofont("TkDefaultFont", root=self.master)
        char = font.measure("0")
        ttk.Style(self.master).configure("Treeview", rowheight=int(font.metrics("linespace") * 1.3))
        for col, nchar in (("#0", 7), ("tt", 12), ("h", 12), ("npix", 6)):
            self.tree.column(col, width=nchar * char, stretch=False)
        for lab in self.wrapped_labels:
            lab.configure(wraplength=34 * char)
        for toolbar in self.toolbars:  # coordinates read-out of the matplotlib toolbars
            label_font = getattr(toolbar, "_label_font", None)
            if label_font is not None:
                label_font.configure(size=size)
        self.update_image()
        self._style_figure(self.fig_img)
        self._style_figure(self.fig_res)

    def _style_figure(self, fig: Figure):
        size = self.font_size
        for ax in fig.axes:
            ax.tick_params(labelsize=size)
            ax.title.set_fontsize(size + 1)
            for axis in (ax.xaxis, ax.yaxis):
                axis.label.set_fontsize(size)
                axis.get_offset_text().set_fontsize(size)
            legend = ax.get_legend()
            if legend is not None:
                for txt in legend.get_texts():
                    txt.set_fontsize(size)
        for txt in self.roi_artists:
            if isinstance(txt, Text):
                txt.set_fontsize(max(size - 1, 5))
        fig.canvas.draw_idle()

    def settings(self) -> dict:
        return {
            "font_size": self.font_size,
            "colormap": self.var_cmap.get(),
            "reverse_colormap": self.var_reverse.get(),
            "log_scale": self.var_log.get(),
            "zero_on_right": self.var_zero_right.get(),
        }

    # ------------------------------------------------------------------ ROI selection
    def _on_select(self, _press, _release):
        xmin, xmax, ymin, ymax = self.selector.extents
        for key, val in zip(("tt_min", "tt_max", "h_min", "h_max"), (xmin, xmax, ymin, ymax)):
            self.var_lim[key].set(f"{val:.3f}" if key.startswith("tt") else f"{val:.2f}")
        self._update_selection_status()

    def _entries_to_selector(self):
        roi = self._roi_from_entries(quiet=True)
        if roi is None:
            return
        self.selector.extents = (roi.tt_min, roi.tt_max, roi.h_min, roi.h_max)
        self.selector.set_visible(True)
        self.canvas_img.draw_idle()
        self._update_selection_status()

    def _roi_from_entries(self, quiet=False) -> ROI | None:
        try:
            vals = [float(self.var_lim[k].get()) for k in ("tt_min", "tt_max", "h_min", "h_max")]
        except ValueError:
            if not quiet:
                messagebox.showwarning("No ROI", "Select a region on the image first "
                                       "(or type its limits).", parent=self.master)
            return None
        name = self.var_name.get().strip() or self._next_name()
        return ROI(*vals, name=name)

    def _next_name(self) -> str:
        used = {r.name for r in self.rois}
        i = len(self.rois) + 1
        while f"ROI{i}" in used:
            i += 1
        return f"ROI{i}"

    def _update_selection_status(self):
        if self.scan is None:
            return
        roi = self._roi_from_entries(quiet=True)
        if roi is None:
            return
        tubes, pixels = roi.masks(self.scan)
        n = int(tubes.sum() * pixels.sum())
        if n == 0:
            self.var_status.set("Current selection contains no pixel.")
            return
        img = self._current_image()
        total = img[np.ix_(pixels, tubes)].sum()
        where = "sum of all steps" if self.var_sum.get() else f"step {self.var_step.get()}"
        self.var_status.set(f"Selection: {tubes.sum()} tubes × {pixels.sum()} pixels = {n} px\n"
                            f"{total:.0f} counts in {where}")

    def add_roi(self):
        roi = self._roi_from_entries()
        if roi is None:
            return
        if any(r.name == roi.name for r in self.rois):
            messagebox.showwarning("Duplicate name", f"A ROI named '{roi.name}' already exists.",
                                   parent=self.master)
            return
        if self.scan is not None:
            tubes, pixels = roi.masks(self.scan)
            if not tubes.any() or not pixels.any():
                messagebox.showwarning("Empty ROI", "This ROI contains no detector pixel.",
                                       parent=self.master)
                return
        self.rois.append(roi)
        self.var_name.set("")
        self._refresh_roi_list()

    def remove_roi(self):
        sel = self.tree.selection()
        if not sel:
            return
        del self.rois[int(sel[0])]
        self._refresh_roi_list()

    def clear_rois(self):
        self.rois.clear()
        self._refresh_roi_list()

    def _on_tree_select(self, _event):
        sel = self.tree.selection()
        if not sel:
            return
        roi = self.rois[int(sel[0])]
        self.var_lim["tt_min"].set(f"{roi.tt_min:.3f}")
        self.var_lim["tt_max"].set(f"{roi.tt_max:.3f}")
        self.var_lim["h_min"].set(f"{roi.h_min:.2f}")
        self.var_lim["h_max"].set(f"{roi.h_max:.2f}")
        self._entries_to_selector()

    def _refresh_roi_list(self):
        self.tree.delete(*self.tree.get_children())
        for i, roi in enumerate(self.rois):
            npix = ""
            if self.scan is not None:
                tubes, pixels = roi.masks(self.scan)
                npix = int(tubes.sum() * pixels.sum())
            self.tree.insert("", "end", iid=str(i), text=roi.name,
                             values=(f"{roi.tt_min:.2f} – {roi.tt_max:.2f}",
                                     f"{roi.h_min:.1f} – {roi.h_max:.1f}", npix),
                             tags=(f"c{i % len(COLORS)}",))
            self.tree.tag_configure(f"c{i % len(COLORS)}",
                                    foreground=matplotlib.colors.to_hex(COLORS[i % len(COLORS)]))
        if self.scan is not None:
            self._draw_rois()

    # ------------------------------------------------------------------ integration
    def run_integration(self):
        if self.scan is None:
            messagebox.showwarning("No data", "Open a scan file first.", parent=self.master)
            return
        if not self.rois:  # integrate the current selection directly
            roi = self._roi_from_entries()
            if roi is None:
                return
            self.rois.append(roi)
            self.var_name.set("")
            self._refresh_roi_list()
        try:
            counts = [integrate(self.scan, roi) for roi in self.rois]
        except ValueError as exc:
            messagebox.showerror("Integration failed", str(exc), parent=self.master)
            return
        self.result = (list(self.rois), counts)
        self.plot_result()
        self.var_status.set(f"Integrated {len(self.rois)} ROI(s) over {self.scan.n_steps} steps.")

    def plot_result(self):
        if self.result is None or self.scan is None:
            return
        rois, counts = self.result
        mode = self.var_norm.get()
        ax = self.ax_res
        ax.clear()
        x = self.scan.scan_values
        ylabel = "Intensity"
        try:
            for roi, c in zip(rois, counts):
                idx = self.rois.index(roi) if roi in self.rois else rois.index(roi)
                y, e, ylabel = normalise(c, self.scan, mode)
                ax.errorbar(x, y, yerr=e, fmt="o-", ms=4, lw=1, capsize=2,
                            color=COLORS[idx % len(COLORS)], label=roi.name)
        except ValueError as exc:
            messagebox.showerror("Normalisation", str(exc), parent=self.master)
            self.var_norm.set("none")
            return self.plot_result()
        ax.set_xlabel(self.scan.axis_label())
        ax.set_ylabel(ylabel)
        ax.set_title(f"Run {self.scan.run} – ROI intensities")
        ax.grid(True, alpha=0.4)
        ax.legend()
        self._style_figure(self.fig_res)

    def export_csv(self):
        if self.result is None:
            messagebox.showwarning("Nothing to export", "Run the integration first.", parent=self.master)
            return
        rois, counts = self.result
        path = filedialog.asksaveasfilename(
            parent=self.master, title="Export ROI intensities", defaultextension=".csv",
            initialdir=self.scan.path.parent, initialfile=f"{self.scan.run}_roi.csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*")])
        if not path:
            return
        try:
            write_csv(path, self.scan, rois, counts, self.var_norm.get())
        except (OSError, ValueError) as exc:
            messagebox.showerror("Export failed", str(exc), parent=self.master)
            return
        self.var_status.set(f"Saved {path}")


def run_gui(path: str | None = None, rois: list[ROI] | None = None, norm: str = "monitor",
            font_size: int | None = None) -> None:
    root = tk.Tk()
    root.geometry("1400x900")
    app = App(root, path=path, rois=rois, norm=norm, font_size=font_size)

    def on_close():
        save_settings(app.settings())
        root.quit()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)
    app.mainloop()
