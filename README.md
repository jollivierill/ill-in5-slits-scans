# ill-in5-slits-scans

Extract the intensity of one or several **regions of interest (ROI)** of the
IN5 (ILL) detector, e.g. around a Bragg peak, **versus the scanned variable** of
a scan-mode NeXus file (slit scans, temperature scans, …).

Select the ROI with the mouse on the detector image (2θ × height), press one
button to integrate it over every step of the scan, look at the plot, and
export the result to CSV. A command-line batch mode and a small Python API are
also provided.

![Main window](docs/images/03-integrated.png)

📖 **New user? Read the [user guide](docs/user-guide.md)**: installation step
by step, a tutorial with the example data, every control explained, CSV usage,
troubleshooting.

## Installation

Requires Python ≥ 3.9 with Tkinter (included in conda/Miniforge and python.org
installers; Debian/Ubuntu system Python: `sudo apt install python3-tk`).
`numpy`, `h5py` and `matplotlib` are installed automatically.

```bash
pip install git+https://github.com/jollivierill/ill-in5-slits-scans
```

without Git:

```bash
pip install https://github.com/jollivierill/ill-in5-slits-scans/archive/refs/heads/main.zip
```

or from a clone (which also contains the example data):

```bash
git clone https://github.com/jollivierill/ill-in5-slits-scans.git
cd ill-in5-slits-scans
pip install .
```

This installs the command `in5-roi` (also available as `python -m in5_slits_scans`).

## Quick start

```bash
in5-roi data/278400.nxs        # or just: in5-roi, then "Open…"
```

1. The detector image of the first step is shown, 2θ = 0 on the right as on
   IN5. Zoom with the toolbar magnifier if needed (click it again to leave
   zoom mode).
2. **Drag a rectangle** with the left mouse button around the peak (or type its
   limits), give it a name and press **Add ROI**. Add more ROIs (e.g. a
   background) if you wish.
3. Press **Integrate ROIs over all steps**: intensity versus scanned variable,
   with √N error bars.
4. Choose the **normalisation**: none, monitor or time.
5. **Export CSV…** to save the numbers; the toolbar's floppy-disk button
   saves the plot.

ROIs are kept when another file is opened. Display options: step slider, sum
of all steps, log colour scale, 2θ direction, colour map (viridis, gray, jet,
coolwarm, inferno, hot, each reversible) and **font size**, which is saved with
the other display settings in `~/.config/in5-roi/settings.json` for the next
session.

## Batch use

```bash
in5-roi data/278400.nxs --roi 70.4 71.9 5 72 --name Bragg \
                        --roi 66.5 68.0 5 72 --name bkg --norm monitor -o 278400_roi.csv
```

`--roi TT_MIN TT_MAX H_MIN H_MAX` (degrees, cm) may be repeated; `-o -` writes
to the standard output. `in5-roi -h` lists all options.

From Python:

```python
from in5_slits_scans import load_scan, ROI, integrate, normalise
scan = load_scan("data/278400.nxs")
counts = integrate(scan, ROI(70.4, 71.9, 5, 72))
y, err, ylabel = normalise(counts, scan, "monitor")
x = scan.scan_values
```

## CSV format

`#` comment lines record the source file, run, scan axis, normalisation and
each ROI (limits in degrees/cm and the corresponding tube and pixel ranges).
Then one row per scan step: `step`, the scan variable, all other recorded
variables (`TotalCount`, `Time`, `Monitor`, `SampleTemp`, …), and for each ROI
`<name>_counts`, `<name>_counts_err` and, if normalised,
`<name>_per_<norm>`, `<name>_per_<norm>_err`.

```python
import pandas as pd
df = pd.read_csv("278400_roi.csv", comment="#")
```

## Conventions

* 2θ of each tube: `/entry0/instrument/Detector/azimuthal_angle`.
* Height: pixel *i* of 256 → `i × 295/255 − 147.5` cm, pixel 0 at the bottom.
* A pixel belongs to a ROI if its centre lies within the ROI limits.
* Raw counts (no efficiency correction or masking); errors √N divided by the
  normalisation factor, monitor error neglected.
* Only the steps actually recorded (`actual_step`) are used, so interrupted
  scans can be analysed.

## Repository layout

```
src/in5_slits_scans/   nexus.py (file reading), roi.py (integration, CSV),
                       gui.py (window), cli.py (in5-roi command)
tests/                 pytest tests
docs/                  user guide and screenshots
data/                  example scans 278400 (SlitTop) and 278401 (SlitBottom)
```

## Development

```bash
pip install -e ".[test]"
pytest
```

## Changes

See the [changelog](CHANGELOG.md).

## Licence

MIT, see [LICENSE](LICENSE).
