"""Command line entry point: ``in5-roi``.

Without ``-o`` the graphical interface is started; with ``-o`` the ROIs given
with ``--roi`` are integrated without any window and written as CSV.
"""
from __future__ import annotations

import argparse
import sys

from . import __version__
from .roi import NORMALISATIONS, ROI


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="in5-roi",
        description="Integrate regions of interest (2theta x height) of IN5 scan-mode "
                    "NeXus files versus the scanned variable.",
        epilog="Examples:\n"
               "  in5-roi data/278400.nxs                       # interactive\n"
               "  in5-roi data/278400.nxs --roi 72 74 30 60 -o out.csv\n"
               "  in5-roi data/278400.nxs --roi 72 74 30 60 --roi 60 62 30 60 -o -",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("file", nargs="?", help="NeXus scan file (.nxs)")
    p.add_argument("--roi", nargs=4, type=float, action="append", default=[],
                   metavar=("TT_MIN", "TT_MAX", "H_MIN", "H_MAX"),
                   help="ROI limits: 2theta (deg) and height (cm); may be repeated")
    p.add_argument("--name", action="append", default=[],
                   help="name of the corresponding --roi (repeat in the same order)")
    p.add_argument("--norm", choices=NORMALISATIONS, default="monitor",
                   help="normalisation of the intensities (default: monitor)")
    p.add_argument("--font-size", type=int, metavar="PT",
                   help="font size of the interface and plots (default: last value used, 10)")
    p.add_argument("-o", "--output", metavar="CSV",
                   help="batch mode: write the CSV here ('-' for stdout) instead of opening the GUI")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    names = args.name + [f"ROI{i + 1}" for i in range(len(args.name), len(args.roi))]
    rois = [ROI(*lims, name=name) for lims, name in zip(args.roi, names)]

    if args.output is None:
        from .gui import run_gui  # imported here so batch mode does not need Tk
        run_gui(args.file, rois, args.norm, font_size=args.font_size)
        return 0

    if not args.file or not rois:
        build_parser().error("batch mode (-o) needs a FILE and at least one --roi")

    from .nexus import load_scan
    from .roi import integrate, write_csv

    try:
        scan = load_scan(args.file)
        counts = [integrate(scan, roi) for roi in rois]
        if args.output == "-":
            write_csv(None, scan, rois, counts, args.norm, stream=sys.stdout)
        else:
            write_csv(args.output, scan, rois, counts, args.norm)
            print(f"wrote {args.output}", file=sys.stderr)
    except (OSError, KeyError, ValueError) as exc:
        print(f"in5-roi: error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
