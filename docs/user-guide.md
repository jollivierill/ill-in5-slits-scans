# IN5 scan ROI integration: user guide

This guide is written for people who have never used this tool, and who are not
necessarily familiar with Python. If you only want a quick summary, see the
[README](../README.md).

**Contents**

1. [What the tool does](#1-what-the-tool-does)
2. [The ideas in five minutes](#2-the-ideas-in-five-minutes)
3. [Installation](#3-installation)
4. [Tutorial: your first ROI integration](#4-tutorial-your-first-roi-integration)
5. [The window, control by control](#5-the-window-control-by-control)
6. [Display settings](#6-display-settings)
7. [Choosing good ROIs](#7-choosing-good-rois)
8. [Using the CSV results](#8-using-the-csv-results)
9. [Command-line (batch) mode](#9-command-line-batch-mode)
10. [Using the tool from Python](#10-using-the-tool-from-python)
11. [Troubleshooting and FAQ](#11-troubleshooting-and-faq)
12. [Conventions and limitations](#12-conventions-and-limitations)
13. [Glossary](#13-glossary)

---

## 1. What the tool does

On IN5 (ILL) a *scan* records one detector image for each value of a variable
that is changed step by step: a slit opening, a temperature, a rotation angle…
All the images of a scan are stored in a single NeXus file (`.nxs`).

Very often you are interested in **one small part of the detector**, for
example a Bragg peak, and you want to know **how its intensity changes along
the scan**. This tool lets you:

1. look at the detector image and **draw a rectangle (the ROI) with the mouse**
   around the feature you are interested in;
2. press one button to **add up the counts inside the rectangle for every step**
   of the scan;
3. see the result as a **plot of intensity versus the scanned variable**, with
   error bars, normalised to the monitor or to the counting time if you wish;
4. **export the numbers to a CSV file** that opens in Excel, LibreOffice,
   Origin, Python, etc.

![Main window after an integration](images/03-integrated.png)

## 2. The ideas in five minutes

**Detector image.** The IN5 detector is made of 384 vertical tubes, each read
out as 256 pixels along its height. Each tube is at a given *scattering angle*
2θ (in degrees) and each pixel at a given *height* (in cm, 0 = the horizontal
plane through the sample, from −147.5 cm to +147.5 cm). The tool shows the
image in these physical coordinates: 2θ horizontally, height vertically.

**Scan.** The file contains one such image per *step*. For each step it also
stores the value of the *scanned variable* (e.g. `SlitTop` in mm), and other
recorded quantities: counting `Time`, `Monitor` counts, `TotalCount` on the
detector, `SampleTemp`…

**ROI (region of interest).** A rectangle defined by a 2θ range and a height
range. A pixel belongs to the ROI if its *centre* lies inside the rectangle.

**Integration.** For each step, the counts of all the pixels in the ROI are
added. This gives one number per step: the ROI intensity.

**Normalisation.** The steps are not always measured for exactly the same
time or the same number of incident neutrons (the last step of an interrupted
scan is usually shorter). To compare steps fairly, the counts can be divided by:

* the **monitor** counts (proportional to the number of neutrons sent on the
  sample: the usual choice), or
* the counting **time** (result in counts per second).

**Error bars.** Neutron counting follows Poisson statistics: a number of counts
*N* has an uncertainty √*N*. After normalisation the error is √*N* divided by
the same factor.

## 3. Installation

### 3.1 What you need

* **Python 3.9 or newer**, with its **Tkinter** module (the graphical toolkit
  delivered with Python). Anaconda, Miniconda, Miniforge and the python.org
  installers all include it.
* **Git** is useful (to download the code directly from GitHub) but not
  required: section 3.4 also shows how to install without it.

The repository, https://github.com/jollivierill/ill-in5-slits-scans, is
**public**: no GitHub account or login is needed to install the tool.
The other ingredients (`numpy`, `h5py`, `matplotlib`) are installed
automatically.

To check whether Git is installed, type `git --version` in a terminal. If it is
not, install it from https://git-scm.com, or with conda:
`conda install git`, or skip it and use the ZIP method below.

### 3.2 Check your Python

Open a terminal (on Windows: the *Anaconda Prompt* or *Miniforge Prompt*) and type:

```bash
python3 --version          # on Windows: python --version
python3 -c "import tkinter; print('Tkinter OK')"
```

If the second command fails, see [No module named tkinter](#no-module-named-tkinter).

### 3.3 Create a separate environment (recommended)

An *environment* keeps the tool and its dependencies apart from your other
Python work, so that nothing gets broken by an update.

With conda / mamba (Anaconda, Miniforge):

```bash
conda create -n in5roi python=3.12
conda activate in5roi
```

Or with the standard `venv` module:

```bash
python3 -m venv ~/venvs/in5roi
source ~/venvs/in5roi/bin/activate      # Windows: %USERPROFILE%\venvs\in5roi\Scripts\activate
```

Remember to **activate the environment** (`conda activate in5roi` or the
`source …/activate` line) each time you open a new terminal to use the tool.

### 3.4 Install the tool

Choose **one** of the three methods below (with your environment activated).

**A. Directly from GitHub** (needs Git), the quickest:

```bash
pip install git+https://github.com/jollivierill/ill-in5-slits-scans
```

**B. Without Git**, from the ZIP archive that GitHub prepares:

```bash
pip install https://github.com/jollivierill/ill-in5-slits-scans/archive/refs/heads/main.zip
```

**C. From a copy of the whole repository**, which also gives you the example
data used in the tutorial (section 4) and this documentation:

```bash
git clone https://github.com/jollivierill/ill-in5-slits-scans.git
cd ill-in5-slits-scans
pip install .
```

Without Git, you can get the same copy from the repository web page: green
**Code** button ▸ **Download ZIP**, unpack it, open a terminal in the unpacked
folder (`ill-in5-slits-scans-main`) and type `pip install .`

### 3.5 Check the installation

```bash
in5-roi --version
```

should print `in5-roi 0.1.0` (or a later version). If the command is not
found, see [`in5-roi: command not found`](#in5-roi-command-not-found).

### 3.6 Update or uninstall

```bash
pip install --upgrade --force-reinstall git+https://github.com/jollivierill/ill-in5-slits-scans
# or, without Git:
pip install --upgrade --force-reinstall https://github.com/jollivierill/ill-in5-slits-scans/archive/refs/heads/main.zip
pip uninstall ill-in5-slits-scans
```

(From a cloned copy: `git pull` then `pip install .`)

## 4. Tutorial: your first ROI integration

This tutorial uses the example file `data/278400.nxs` of the repository: a scan
of the top slit (`SlitTop`) from 35 mm down to 11.5 mm in 48 steps, with a
strong Bragg peak near 2θ = 71°. To follow it, get a copy of the repository
(section 3.4, method C), or use one of your own scan files.

### Step 1: start the program

In a terminal (with your environment activated), go to the repository folder
and type:

```bash
in5-roi data/278400.nxs
```

You can also just type `in5-roi` and then use the **Open…** button.

![Window after opening the file](images/01-file-opened.png)

The left panel holds the controls; on the right the top plot is the detector
image of the **first step** of the scan, and the bottom plot (empty for now)
will show the result. The file name, run number, experiment title, number of
steps and scanned variable are shown at the top left.

As on the instrument, the scattering is towards the left: 2θ = 0 is on the
right of the image.

### Step 2: find the feature you want

The Bragg peak appears as a short bright vertical streak near 2θ = 71°. A
whole 147° wide image makes small features hard to see, so zoom in:

1. click the **magnifier** button of the toolbar under the image;
2. drag a rectangle around the region of interest on the image: the plot
   zooms in;
3. **click the magnifier button again to switch the zoom mode off.** As long as
   the zoom (or the pan, the four-arrow button) mode is active, dragging zooms
   the image instead of drawing a ROI.

The **house** button brings back the full view, the arrows go back/forward in
the zoom history.

Weak features are easier to spot with **Logarithmic colour scale** and with
**Sum of all steps** (see [section 6](#6-display-settings)). The **Scan step**
slider shows the image of any step.

### Step 3: draw the ROI

Press the left mouse button on the image, drag, and release: a red dashed
rectangle appears.

![ROI being selected](images/02-roi-selected.png)

* Its limits are written in the **2θ (deg)** and **Height (cm)** boxes. You can
  also type the limits there and press *Enter*.
* Drag the small squares on its edges and corners to resize it, or the centre
  square to move it.
* At the bottom left you can read how many tubes × pixels it contains and how
  many counts there are inside in the displayed step: a quick check that you
  have caught the peak.

Make the rectangle a bit larger than the peak, and check with the slider (or
with *Sum of all steps*) that the peak stays inside the rectangle during the
whole scan.

### Step 4: name and store the ROI

Type a name in the **Name** box (for example `Bragg`) and press **Add ROI**.
The ROI is added to the list, and drawn on the image in its own colour. If you
leave the name empty it is called `ROI1`, `ROI2`…

### Step 5: add a background ROI (optional, recommended)

Draw a second rectangle of the same size in a place with no peak, close to the
first one, name it `bkg` and press **Add ROI** again. It tells you how much of
the intensity in the first ROI is just background (see
[section 8.3](#83-subtract-the-background)).

### Step 6: integrate

Press **Integrate ROIs over all steps**. The bottom plot shows one curve per ROI:
the summed intensity versus the scanned variable, with error bars.

![Result of the integration](images/03-integrated.png)

(If you press *Integrate* without having stored any ROI, the rectangle currently
drawn is stored and used.)

### Step 7: choose the normalisation

Under **Normalisation** choose:

* **None**: the raw counts;
* **Monitor**: counts divided by the monitor counts (default);
* **Time**: counts per second.

The plot is updated at once. In this example the last step was interrupted
(2.6 s instead of 10 s): its raw counts are low, but it is fine once normalised.

### Step 8: export the result

Press **Export CSV…**, choose a file name (by default `278400_roi.csv`, next to
the data file) and save. Section 8 explains the file contents.

To save a **picture** of a plot, use the **floppy-disk** button of the toolbar
under it (PNG, PDF, SVG…).

### Step 9: another scan with the same ROIs

Press **Open…** and choose another file: the stored ROIs are kept, so you only
have to press *Integrate* and *Export CSV…* again. This is convenient for a
series of scans of the same peak.

## 5. The window, control by control

### Scan file

| Control | Action |
|---|---|
| **Open…** | Choose a scan file (`.nxs`). The text below summarises the file. |

### Detector image

| Control | Action |
|---|---|
| **Scan step** slider | Image of the chosen step; the value of the scanned variable is shown under it. |
| **Sum of all steps** | Shows the sum of all the images, useful to see weak features and the full extent of a peak that moves. |
| **Logarithmic colour scale** | Log colour scale (pixels with 0 count take the lowest colour). Off by default. |
| **2θ = 0 on the right (IN5 view)** | On by default; untick to have 2θ increasing to the right. |
| **Colour map**, **Reversed** | Colours of the image, see section 6. |
| **Font size** | Size of all texts, see section 6. |

### Region of interest

| Control | Action |
|---|---|
| Mouse drag on the image | Draws the current ROI (red dashed rectangle). |
| **2θ (deg)**, **Height (cm)** boxes | Limits of the current ROI; type values and press *Enter* to move the rectangle. |
| **Name** | Name given to the ROI by *Add ROI*. |
| **Add ROI** | Stores the current ROI in the list. |
| **Remove** | Removes the ROI selected in the list. |
| **Clear** | Removes all stored ROIs. |
| ROI list | Name, limits and number of pixels of each stored ROI, in its plot colour. Clicking a line loads its limits into the boxes (handy to modify it: adjust, give a new name, *Add ROI*, then remove the old one). |

### Integration

| Control | Action |
|---|---|
| **Integrate ROIs over all steps** | Computes and plots the intensity of every stored ROI for every step. |
| **Normalisation** | None / Monitor / Time; changes the plot immediately and the exported values. |
| **Export CSV…** | Saves the last integration to a CSV file. |

At the bottom of the panel a status line gives information on the current
selection or on the last action. If the window is too small for the panel (large
fonts, small screen) a scroll bar appears on its right; the mouse wheel also
scrolls it.

### Plot toolbars

Under each plot, the standard matplotlib toolbar: **house** = full view,
**arrows** = previous/next view, **four arrows** = pan, **magnifier** = zoom,
**sliders** = margins, **floppy disk** = save the figure. Pan and zoom modes
stay active until you click their button again.

## 6. Display settings

![Sum of all steps, logarithmic scale, reversed gray colour map](images/04-sum-log-gray.png)

* **Colour map**: choose between `viridis` (default, readable and suitable for
  colour-blind people), `gray`, `jet`, `coolwarm`, `inferno` and `hot`.
  **Reversed** reverses the selected map (for example white = 0 and black =
  high counts with `gray`, as above).
* **Font size**: if the texts are too small or too large on your screen (this
  depends a lot on the screen resolution), change the value with the arrows or
  type it and press *Enter*. It applies to the controls and to the plots. It
  can also be given when starting the program: `in5-roi --font-size 12`.

**The settings are remembered.** When you close the window, the font size,
colour map, *Reversed*, *Logarithmic colour scale* and *2θ = 0 on the right*
choices are saved, and used again the next time. They are stored in the file
`~/.config/in5-roi/settings.json` (on Windows
`%APPDATA%\in5-roi\settings.json`). Delete this file to go back to the default
settings.

## 7. Choosing good ROIs

* **Include the whole peak, at every step.** If the peak moves or broadens
  during the scan, use *Sum of all steps* to see its full extent.
* **Not too large.** Every extra pixel adds background (and its noise).
* **Measure the background** with a second ROI of the same size next to the
  peak, at a similar 2θ (the background depends on the angle).
* **Avoid the gaps between detector panels** and dead or noisy tubes: they
  are visible on the summed image with a logarithmic scale.
* **Check the number of pixels** in the ROI list: two ROIs with the same
  rectangle size can contain a slightly different number of tubes, because the
  gaps between panels make the tube spacing irregular. Compare backgrounds per
  pixel if needed (section 8.3).
* Since ROIs are defined in degrees and centimetres (not in tube numbers), the
  same ROI can be used on all the scans of an experiment.

## 8. Using the CSV results

### 8.1 What is in the file

Example (`Bragg` and `bkg` ROIs, monitor normalisation, numbers shortened):

```text
# in5-slits-scans 0.1.0 - ROI integration
# file: /…/data/278400.nxs
# run: 278400
# title: Neutron scattering study of the Tb2Nb2O7 frustrated magnet
# scan axis: SlitTop (mm)
# normalisation: monitor (counts / Monitor)
# errors: sqrt(counts), divided by the normalisation factor
# Bragg: 2theta [70.400, 71.900] deg, height [5.00, 72.00] cm, tubes 164-167 (4), pixels 132-189 (58)
# bkg: 2theta [66.500, 68.000] deg, height [5.00, 72.00] cm, tubes 175-178 (4), pixels 132-189 (58)
step,SlitTop,TotalCount,Time,Monitor,SampleTemp,Bragg_counts,Bragg_counts_err,Bragg_per_monitor,Bragg_per_monitor_err,bkg_counts,bkg_counts_err,bkg_per_monitor,bkg_per_monitor_err
0,35.04,20779,10,1902,69.2013,3311,57.54,1.7408,0.03025,57,7.550,0.02997,0.003969
1,34.45,20715,10,1843,68.7857,3565,59.71,1.9343,0.03240,43,6.557,0.02333,0.003558
…
```

* The lines starting with `#` are **comments**: they record where the numbers
  come from (file, run, ROI limits in degrees and cm, and the corresponding
  tube and pixel numbers). Keep them: they are your analysis notes.
* Then one **header line** and **one line per scan step**:
  * `step`: step number, starting at 0;
  * the scanned variable (here `SlitTop`), then all the other recorded
    variables (`TotalCount`, `Time`, `Monitor`, `SampleTemp`, …);
  * for each ROI: `<name>_counts` and `<name>_counts_err` (raw counts and √counts),
    and, if a normalisation was chosen, `<name>_per_monitor` (or `_per_time`)
    with its error.

### 8.2 Opening the file

* **LibreOffice Calc**: *File ▸ Open*, choose comma as separator. The comment
  lines appear at the top; the table starts below them.
* **Excel**: *Data ▸ From Text/CSV*; set the number of rows to skip (or delete
  the `#` lines afterwards).
* **Python** (pandas):

  ```python
  import pandas as pd
  df = pd.read_csv("278400_roi.csv", comment="#")
  df.plot(x="SlitTop", y="Bragg_per_monitor", yerr="Bragg_per_monitor_err", marker="o")
  ```

* **Python** (numpy only):

  ```python
  import numpy as np
  lines = [ln for ln in open("278400_roi.csv") if not ln.startswith("#")]
  data = np.genfromtxt(lines, delimiter=",", names=True)
  data["SlitTop"], data["Bragg_per_monitor"]
  ```

### 8.3 Subtract the background

With a background ROI `bkg`, the net peak counts are

```
net = Bragg_counts − r × bkg_counts,   r = (pixels in Bragg) / (pixels in bkg)
error = sqrt(Bragg_counts + r² × bkg_counts)
```

then divide both by the monitor. The numbers of pixels are in the comment lines
(here 4 × 58 = 232 for both, so *r* = 1). In Python:

```python
import numpy as np
import pandas as pd

df = pd.read_csv("278400_roi.csv", comment="#")
r = 232 / 232                     # pixels(Bragg) / pixels(bkg)
net = df.Bragg_counts - r * df.bkg_counts
err = np.sqrt(df.Bragg_counts + r**2 * df.bkg_counts)
df["net_per_monitor"] = net / df.Monitor
df["net_per_monitor_err"] = err / df.Monitor
```

## 9. Command-line (batch) mode

With the `-o` option nothing is displayed: the ROIs given on the command line
are integrated and the CSV file is written. This is useful to treat many files
in the same way, or in scripts.

```bash
in5-roi data/278400.nxs --roi 70.4 71.9 5 72 --name Bragg \
                        --roi 66.5 68.0 5 72 --name bkg  -o 278400_roi.csv
```

| Option | Meaning |
|---|---|
| `FILE` | the scan file |
| `--roi TT_MIN TT_MAX H_MIN H_MAX` | a ROI: 2θ limits (deg) then height limits (cm); repeat for several ROIs |
| `--name NAME` | name of the ROIs, in the same order as the `--roi` options (default `ROI1`, `ROI2`, …) |
| `--norm none\|monitor\|time` | normalisation (default `monitor`) |
| `-o FILE.csv` | output file; `-o -` prints the result in the terminal |
| `--font-size PT` | (interactive mode only) font size |
| `--version`, `-h` | version, help |

To treat all the scans of a folder (Linux/macOS terminal):

```bash
for f in data/*.nxs; do
    in5-roi "$f" --roi 70.4 71.9 5 72 --name Bragg -o "$(basename "$f" .nxs)_roi.csv"
done
```

Without `-o`, the options `--roi`, `--name`, `--norm` pre-fill the graphical
window, e.g. `in5-roi data/278400.nxs --roi 70.4 71.9 5 72`.

`python -m in5_slits_scans` is equivalent to `in5-roi`.

## 10. Using the tool from Python

The functions used by the window can be called from a script or a Jupyter
notebook:

```python
from in5_slits_scans import load_scan, ROI, integrate, normalise, write_csv
import matplotlib.pyplot as plt

scan = load_scan("data/278400.nxs")
print(scan.n_steps, scan.scan_label, scan.scan_unit)   # 48 SlitTop mm
print(list(scan.variables))                            # all recorded variables

peak = ROI(70.4, 71.9, 5, 72, name="Bragg")
counts = integrate(scan, peak)                         # one number per step
y, err, ylabel = normalise(counts, scan, "monitor")

plt.errorbar(scan.scan_values, y, err, fmt="o-")
plt.xlabel(scan.axis_label()); plt.ylabel(ylabel)
plt.show()

write_csv("278400_roi.csv", scan, [peak], [counts], "monitor")
```

`scan.counts` is the full data array (steps × tubes × pixels),
`scan.two_theta` the angle of each tube and `scan.height` the height of each
pixel, if you want to do your own analysis.

## 11. Troubleshooting and FAQ

### `in5-roi: command not found`

The environment in which you installed the tool is not active: run
`conda activate in5roi` (or `source ~/venvs/in5roi/bin/activate`). You can also
start it with `python -m in5_slits_scans`.

### No module named tkinter

Your Python has no Tkinter. On Debian/Ubuntu with the system Python:
`sudo apt install python3-tk`; on Fedora: `sudo dnf install python3-tkinter`.
Simpler: use a conda/Miniforge Python, which includes it.

### `Cannot find command 'git'` during installation

`pip install git+https://…` needs Git. Install Git (section 3.1), or use the
ZIP method B of section 3.4, which does not need it.

### The installation fails behind a proxy or without internet

Download the ZIP archive of the repository on a computer with access
(repository page ▸ **Code** ▸ **Download ZIP**), copy it, and run
`pip install ill-in5-slits-scans-main.zip`. `numpy`, `h5py` and `matplotlib`
must then already be installed, or be reachable by pip.

### I cannot draw a rectangle

The zoom (magnifier) or pan (four arrows) mode of the toolbar is still active:
click its button again to switch it off. Also check that you use the left
mouse button inside the image.

### The texts are too small / too large, the panel does not fit

Change **Font size** (section 6). The panel can be scrolled; the window can be
resized and the border between the two plots can be dragged.

### "ROI contains no detector pixel"

The rectangle is outside the detector or thinner than one tube/pixel. Note
that a pixel counts only if its centre is inside: make the rectangle wider
than about 0.4° (tube spacing) and higher than about 1.2 cm (pixel height).

### "no 'monitor' variable in the scanned variables"

The file does not record the monitor (or the time) as a scanned variable: use
another normalisation. The plot switches back to *None* automatically.

### The file cannot be read

The tool reads IN5 files recorded in *scan* mode (with
`/entry0/data_scan/detector_data/data`). Ordinary single-image or time-of-flight
runs are not scan files.

### The last point looks wrong

An interrupted scan has a shorter last step. Its raw counts are low; use the
Monitor or Time normalisation. Only the steps actually recorded are read.

### The intensities are different from Mantid / LAMP

The tool adds raw counts: no detector efficiency correction, no background
subtraction, no masking of bad pixels. Make sure the same pixels and the same
normalisation are used when comparing.

### Where are my settings? How do I reset them?

`~/.config/in5-roi/settings.json` (Windows: `%APPDATA%\in5-roi\settings.json`).
Delete it to reset.

## 12. Conventions and limitations

* **2θ** of each tube: read from `/entry0/instrument/Detector/azimuthal_angle`.
* **Height**: pixel *i* (0…255) is at `i × 295/255 − 147.5` cm; pixel 0 is
  taken as the **bottom** of the tube.
* A pixel belongs to a ROI if its centre is inside the rectangle (limits
  included).
* **Scanned variable**: the one flagged as scan axis in the file
  (`variables_names/axis`, otherwise `variables_names/scanned`).
* **Errors**: √counts, divided by the normalisation factor; the statistical
  error of the monitor is neglected.
* No efficiency correction, no masking, raw counts only.
* Only the steps actually measured (`actual_step`) are used.

## 13. Glossary

| Term | Meaning |
|---|---|
| **2θ (two-theta)** | Scattering angle, in degrees, between the incident beam and the direction towards a detector tube. |
| **Bragg peak** | Intense, sharp scattering from a crystal at an angle fixed by its lattice. |
| **CSV** | *Comma-separated values*: a plain text table readable by any spreadsheet. |
| **Environment** | An isolated Python installation (conda or venv) for one project. |
| **Monitor** | A detector placed in the incident beam, counting the neutrons sent on the sample. |
| **NeXus (`.nxs`)** | The HDF5-based file format used by ILL for its data. |
| **Normalisation** | Division by the monitor counts or by the time, to compare steps measured differently. |
| **Pixel** | One of the 256 vertical positions along a detector tube. |
| **ROI** | Region of interest: here a rectangle in (2θ, height). |
| **Scan** | A measurement where one variable is changed step by step, with an image recorded at each step. |
| **Step** | One point of a scan (one value of the scanned variable, one image). |
| **Tube** | One of the 384 vertical position-sensitive detector tubes of IN5. |
