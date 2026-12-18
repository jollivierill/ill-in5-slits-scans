"""Reading of IN5 (ILL) NeXus files recorded in *scan* mode.

A scan file contains one detector image per scan step in
``/entry0/data_scan/detector_data/data`` (shape: steps x tubes x pixels) and
the values of the scanned variables (the scan axis, but also time, monitor,
temperature, ...) in ``/entry0/data_scan/scanned_variables``.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import h5py
import numpy as np

#: Active length of the IN5 detector tubes, in cm (same convention as
#: ``helpfuncs.loadScans``). Pixel 0 is taken as the bottom of the tube.
DETECTOR_HEIGHT_CM = 295.0


def _strings(values) -> list[str]:
    out = []
    for v in np.atleast_1d(values):
        out.append(v.decode("utf-8", "replace").strip() if isinstance(v, bytes) else str(v).strip())
    return out


def _scalar_str(group: h5py.Group, key: str, default: str = "") -> str:
    if key not in group:
        return default
    value = group[key][()]
    return _strings(value)[0] if np.size(value) else default


@dataclass
class ScanData:
    """Content of one scan file needed to integrate regions of interest."""

    path: Path
    run: str
    title: str
    counts: np.ndarray  #: detector counts, shape (n_steps, n_tubes, n_pixels)
    two_theta: np.ndarray  #: scattering angle of each tube (deg), shape (n_tubes,)
    height: np.ndarray  #: height of each pixel (cm), shape (n_pixels,)
    variables: dict[str, np.ndarray]  #: scanned-variable label -> values per step
    units: dict[str, str] = field(default_factory=dict)
    scan_label: str = ""  #: label of the scan axis (key into ``variables``)
    monitor_label: str | None = None
    time_label: str | None = None

    @property
    def n_steps(self) -> int:
        return self.counts.shape[0]

    @property
    def scan_values(self) -> np.ndarray:
        return self.variables[self.scan_label]

    @property
    def scan_unit(self) -> str:
        return self.units.get(self.scan_label, "")

    def axis_label(self, label: str | None = None) -> str:
        label = label or self.scan_label
        unit = self.units.get(label, "")
        return f"{label} ({unit})" if unit else label


def load_scan(path: str | Path) -> ScanData:
    """Load an IN5 scan-mode NeXus file."""
    path = Path(path)
    with h5py.File(path, "r") as hf:
        entry = hf["entry0"]
        counts = np.asarray(entry["data_scan/detector_data/data"][()])
        if counts.ndim == 2:  # a single step
            counts = counts[np.newaxis]
        two_theta = np.asarray(entry["instrument/Detector/azimuthal_angle"][()], dtype=float)

        sv = entry["data_scan/scanned_variables"]
        values = np.atleast_2d(np.asarray(sv["data"][()], dtype=float))
        vn = sv["variables_names"]
        n_vars = values.shape[0]
        names = _strings(vn["name"][()]) if "name" in vn else [f"var{i}" for i in range(n_vars)]
        props = _strings(vn["property"][()]) if "property" in vn else [""] * n_vars
        labels = _strings(vn["label"][()]) if "label" in vn else list(names)
        units = _strings(vn["unit"][()]) if "unit" in vn else [""] * n_vars
        axis = np.asarray(vn["axis"][()]) if "axis" in vn else np.zeros(n_vars)
        scanned = np.asarray(vn["scanned"][()]) if "scanned" in vn else np.zeros(n_vars)

        n_steps = min(counts.shape[0], values.shape[1])
        if "data_scan/actual_step" in entry:
            n_steps = min(n_steps, int(np.atleast_1d(entry["data_scan/actual_step"][()])[0]))

        run = _scalar_str(entry, "run_number", path.stem)
        title = _scalar_str(entry, "title")

    counts = counts[:n_steps]
    values = values[:, :n_steps]

    # Unique, human readable labels for the scanned variables
    keys: list[str] = []
    for i in range(n_vars):
        key = labels[i] or (f"{names[i]}.{props[i]}" if props[i] else names[i]) or f"var{i}"
        if key in keys:
            key = f"{names[i]}.{props[i]}"
        while key in keys:
            key += "_"
        keys.append(key)

    variables = {k: values[i] for i, k in enumerate(keys)}
    unit_map = {k: units[i] for i, k in enumerate(keys)}

    if np.any(axis):
        scan_idx = int(np.flatnonzero(axis)[0])
    elif np.any(scanned):
        scan_idx = int(np.flatnonzero(scanned)[0])
    else:
        scan_idx = 0

    def find(word: str) -> str | None:
        for i, k in enumerate(keys):
            if word.lower() in (props[i].lower(), labels[i].lower()):
                return k
        return None

    n_pix = counts.shape[2]
    height = np.arange(n_pix) * DETECTOR_HEIGHT_CM / (n_pix - 1) - DETECTOR_HEIGHT_CM / 2.0

    return ScanData(
        path=path,
        run=run,
        title=title,
        counts=counts,
        two_theta=two_theta,
        height=height,
        variables=variables,
        units=unit_map,
        scan_label=keys[scan_idx],
        monitor_label=find("monitor"),
        time_label=find("time"),
    )
