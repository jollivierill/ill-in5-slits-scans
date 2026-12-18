import io
from pathlib import Path

import h5py
import numpy as np
import pytest

from in5_slits_scans import ROI, integrate, load_scan, normalise, write_csv
from in5_slits_scans.cli import main

DATA = Path(__file__).resolve().parent.parent / "data"


@pytest.fixture
def scan_file(tmp_path):
    """Small synthetic scan file with the IN5 layout (4 steps, 10 tubes, 8 pixels)."""
    n_steps, n_tubes, n_pix = 4, 10, 8
    counts = np.ones((n_steps, n_tubes, n_pix), dtype=np.int32)
    counts[:, 3:5, 2:4] += np.arange(n_steps)[:, None, None] * 10  # "Bragg peak"
    path = tmp_path / "123456.nxs"
    with h5py.File(path, "w") as hf:
        e = hf.create_group("entry0")
        e["run_number"] = np.array([123456], dtype=np.int32)
        e["title"] = np.array([b"synthetic"])
        e["instrument/Detector/azimuthal_angle"] = np.linspace(100, 91, n_tubes).astype(np.float32)
        e["data_scan/detector_data/data"] = counts
        e["data_scan/actual_step"] = np.array([n_steps], dtype=np.int32)
        sv = e.create_group("data_scan/scanned_variables")
        sv["data"] = np.array([np.linspace(30, 27, n_steps),   # slit
                               np.full(n_steps, 10.0),          # time
                               np.full(n_steps, 2.0)])          # monitor
        vn = sv.create_group("variables_names")
        vn["name"] = np.array([b"SlitTop", b"AcquisitionSpy", b"monitor1"], dtype=object)
        vn["property"] = np.array([b"Position", b"Time", b"Monitor"], dtype=object)
        vn["label"] = np.array([b"SlitTop", b"Time", b"Monitor"], dtype=object)
        vn["unit"] = np.array([b"mm", b"", b""], dtype=object)
        vn["axis"] = np.array([1, 0, 0], dtype=np.int32)
        vn["scanned"] = np.array([1, 0, 0], dtype=np.int32)
    return path


def test_load(scan_file):
    scan = load_scan(scan_file)
    assert scan.counts.shape == (4, 10, 8)
    assert scan.scan_label == "SlitTop" and scan.scan_unit == "mm"
    assert scan.monitor_label == "Monitor" and scan.time_label == "Time"
    assert scan.run == "123456"
    np.testing.assert_allclose(scan.height[[0, -1]], [-147.5, 147.5])


def test_integrate_and_normalise(scan_file):
    scan = load_scan(scan_file)
    tt, h = scan.two_theta, scan.height
    # tubes 3-4 and pixels 2-3, limits given in any order
    roi = ROI(tt[4] - 0.1, tt[3] + 0.1, h[3] + 1, h[2] - 1, name="peak")
    tubes, pixels = roi.masks(scan)
    assert np.flatnonzero(tubes).tolist() == [3, 4]
    assert np.flatnonzero(pixels).tolist() == [2, 3]
    c = integrate(scan, roi)
    np.testing.assert_allclose(c, 4 + 40 * np.arange(4))
    y, e, _ = normalise(c, scan, "monitor")
    np.testing.assert_allclose(y, c / 2)
    np.testing.assert_allclose(e, np.sqrt(c) / 2)
    y, _, label = normalise(c, scan, "time")
    np.testing.assert_allclose(y, c / 10)
    assert label == "Counts / s"


def test_empty_roi(scan_file):
    scan = load_scan(scan_file)
    with pytest.raises(ValueError):
        integrate(scan, ROI(0, 1, 0, 1))


def test_csv(scan_file, tmp_path):
    scan = load_scan(scan_file)
    roi = ROI(90, 101, -200, 200, name="all")
    out = tmp_path / "out.csv"
    write_csv(out, scan, [roi], [integrate(scan, roi)], "monitor")
    lines = [ln for ln in out.read_text().splitlines() if not ln.startswith("#")]
    assert lines[0] == ("step,SlitTop,Time,Monitor,all_counts,all_counts_err,"
                        "all_per_monitor,all_per_monitor_err")
    assert len(lines) == 1 + 4
    assert lines[1].split(",")[4] == "80"


def test_cli_batch(scan_file, capsys):
    assert main([str(scan_file), "--roi", "90", "101", "-200", "200", "--name", "all",
                 "--norm", "none", "-o", "-"]) == 0
    text = capsys.readouterr().out
    assert "step,SlitTop,Time,Monitor,all_counts,all_counts_err" in text


@pytest.mark.skipif(not (DATA / "278400.nxs").exists(), reason="example data not available")
def test_real_file():
    scan = load_scan(DATA / "278400.nxs")
    assert scan.counts.shape == (48, 384, 256)
    assert scan.scan_label == "SlitTop"
    full = ROI(-20, 140, -200, 200)
    np.testing.assert_allclose(integrate(scan, full), scan.variables["TotalCount"])
    buf = io.StringIO()
    write_csv(None, scan, [full], [integrate(scan, full)], "time", stream=buf)
    rows = [ln for ln in buf.getvalue().splitlines() if not ln.startswith("#")]
    assert len(rows) == 1 + 48
    assert rows[0].endswith("ROI_per_time,ROI_per_time_err")
