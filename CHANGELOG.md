# Changelog

All notable changes to `ill-in5-slits-scans` (the `in5-roi` tool) are listed
here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and the project uses [semantic versioning](https://semver.org/).

## [Unreleased]

### Added

- This changelog, linked from the README.

### Changed

- The repository is public: the installation instructions no longer require
  an invitation or a GitHub login, and show how to install without Git, from
  the ZIP archive of the repository (README and user guide, section 3).

## [0.1.0] - 2026-12-18

First version.

### Added

- **Graphical interface** (`in5-roi`, Tk + matplotlib):
  - detector image of any scan step, or the sum of all steps, in 2θ (deg) ×
    height (cm);
  - ROI selection with the mouse (rectangle that can be moved and resized), or
    by typing its limits; number of pixels and counts of the selection shown;
  - several named ROIs, drawn in their own colour, kept when another file is
    opened;
  - integration of all the ROIs over every step with one button, plotted
    against the scanned variable with √N error bars;
  - normalisation: none, monitor or time (counts/s);
  - CSV export, with the source file, scan axis, normalisation and ROI limits
    (degrees, cm, tube and pixel ranges) in `#` comment lines.
- **Display settings**:
  - 2θ = 0 on the right by default, as on IN5 (option to reverse);
  - linear colour scale by default, logarithmic as an option;
  - colour maps viridis, gray, jet, coolwarm, inferno and hot, each with a
    *Reversed* toggle;
  - adjustable font size for the controls and the plots, also from the
    command line (`--font-size`);
  - settings saved when the window is closed and reused at the next start
    (`~/.config/in5-roi/settings.json`);
  - control panel with a scroll bar when it does not fit in the window.
- **Batch mode**: `in5-roi FILE --roi TT_MIN TT_MAX H_MIN H_MAX [--name NAME]
  [--norm none|monitor|time] -o result.csv` (`-o -` for the standard output);
  `python -m in5_slits_scans`.
- **Python API**: `load_scan`, `ROI`, `integrate`, `normalise`, `write_csv`.
- **Reading of IN5 scan-mode NeXus files**: scan axis from the `axis` (or
  `scanned`) flags, monitor and time found among the scanned variables, only
  the steps actually recorded (`actual_step`) used, so that interrupted scans
  can be analysed.
- Installable with `pip` from GitHub (`pyproject.toml`); MIT licence.
- README, beginner user guide with screenshots (`docs/user-guide.md`),
  example data (slit scans 278400 and 278401), tests (`pytest`).

[Unreleased]: https://github.com/jollivierill/ill-in5-slits-scans/compare/31479ff...HEAD
[0.1.0]: https://github.com/jollivierill/ill-in5-slits-scans/tree/31479ff
