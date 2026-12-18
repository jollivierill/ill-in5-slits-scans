"""Region-of-interest integration of scan data and CSV export."""
from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from . import __version__
from .nexus import ScanData

NORMALISATIONS = ("none", "monitor", "time")


@dataclass
class ROI:
    """Rectangular region in (2theta [deg], height [cm]) coordinates."""

    tt_min: float
    tt_max: float
    h_min: float
    h_max: float
    name: str = "ROI"

    def __post_init__(self):
        self.tt_min, self.tt_max = sorted((float(self.tt_min), float(self.tt_max)))
        self.h_min, self.h_max = sorted((float(self.h_min), float(self.h_max)))

    def masks(self, scan: ScanData) -> tuple[np.ndarray, np.ndarray]:
        """Boolean masks of the tubes and pixels whose centres lie inside the ROI."""
        tubes = (scan.two_theta >= self.tt_min) & (scan.two_theta <= self.tt_max)
        pixels = (scan.height >= self.h_min) & (scan.height <= self.h_max)
        return tubes, pixels

    def describe(self, scan: ScanData | None = None) -> str:
        text = (f"2theta [{self.tt_min:.3f}, {self.tt_max:.3f}] deg, "
                f"height [{self.h_min:.2f}, {self.h_max:.2f}] cm")
        if scan is not None:
            tubes, pixels = self.masks(scan)
            it, ip = np.flatnonzero(tubes), np.flatnonzero(pixels)
            if it.size and ip.size:
                text += (f", tubes {it[0]}-{it[-1]} ({it.size}), "
                         f"pixels {ip[0]}-{ip[-1]} ({ip.size})")
            else:
                text += ", empty"
        return text


def integrate(scan: ScanData, roi: ROI) -> np.ndarray:
    """Summed counts inside ``roi`` for every scan step (shape: n_steps)."""
    tubes, pixels = roi.masks(scan)
    if not tubes.any() or not pixels.any():
        raise ValueError(f"{roi.name} contains no detector pixel ({roi.describe()})")
    sub = scan.counts[:, tubes][:, :, pixels]
    return sub.sum(axis=(1, 2), dtype=np.float64)


def normalise(counts: np.ndarray, scan: ScanData, mode: str = "monitor"):
    """Return (intensity, error, y-axis label) for a normalisation mode.

    Errors are Poisson errors of the counts, sqrt(N), divided by the
    normalisation factor (its own uncertainty is neglected).
    """
    counts = np.asarray(counts, dtype=float)
    err = np.sqrt(counts)
    if mode == "none":
        return counts, err, "Counts"
    if mode == "monitor":
        label, ylabel = scan.monitor_label, "Counts / monitor"
    elif mode == "time":
        label, ylabel = scan.time_label, "Counts / s"
    else:
        raise ValueError(f"unknown normalisation {mode!r}, expected one of {NORMALISATIONS}")
    if label is None:
        raise ValueError(f"no '{mode}' variable in the scanned variables of {scan.path.name}")
    factor = scan.variables[label]
    with np.errstate(divide="ignore", invalid="ignore"):
        good = factor > 0
        y = np.where(good, counts / np.where(good, factor, 1), np.nan)
        e = np.where(good, err / np.where(good, factor, 1), np.nan)
    return y, e, ylabel


def write_csv(path: str | Path | None, scan: ScanData, rois: list[ROI],
              counts: list[np.ndarray], mode: str = "monitor", stream=None) -> None:
    """Write the integrated intensities to a CSV file (or to ``stream``).

    Comment lines starting with ``#`` describe the source file, the ROIs and
    the normalisation; read back e.g. with ``pandas.read_csv(f, comment="#")``.
    """
    labels = [scan.scan_label] + [k for k in scan.variables if k != scan.scan_label]
    header = ["step"] + labels
    columns = [np.arange(scan.n_steps)] + [scan.variables[k] for k in labels]
    for roi, c in zip(rois, counts):
        y, e, _ = normalise(c, scan, mode)
        header += [f"{roi.name}_counts", f"{roi.name}_counts_err"]
        columns += [c, np.sqrt(c)]
        if mode != "none":
            header += [f"{roi.name}_per_{mode}", f"{roi.name}_per_{mode}_err"]
            columns += [y, e]

    def emit(fh):
        fh.write(f"# in5-slits-scans {__version__} - ROI integration\n")
        fh.write(f"# file: {scan.path.resolve()}\n")
        fh.write(f"# run: {scan.run}\n")
        fh.write(f"# title: {scan.title}\n")
        fh.write(f"# scan axis: {scan.axis_label()}\n")
        fh.write(f"# normalisation: {mode}"
                 + {"none": "", "monitor": f" (counts / {scan.monitor_label})",
                    "time": f" (counts / {scan.time_label})"}[mode] + "\n")
        fh.write("# errors: sqrt(counts), divided by the normalisation factor\n")
        for roi in rois:
            fh.write(f"# {roi.name}: {roi.describe(scan)}\n")
        writer = csv.writer(fh, lineterminator="\n")
        writer.writerow(header)
        for row in zip(*columns):
            writer.writerow([f"{v:.10g}" if isinstance(v, (float, np.floating)) else v for v in row])

    if stream is not None:
        emit(stream)
    else:
        with open(path, "w", newline="", encoding="utf-8") as fh:
            emit(fh)
