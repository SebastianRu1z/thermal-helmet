"""Packs the helmet program and every library it needs into thermal-helmet-pi.zip, so the Pi never needs internet.
Run on a laptop WITH internet:  python make_pi_zip.py"""
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
FILES = ["thermal_view.py", "check_pi.py", "run_on_pi.sh", "setup_pi.sh", "thermal-helmet.service", "README.md",
         "tests/test_thermal_view.py", "tests/test_backups.py"]
PICTURES = [HERE.parent.parent / "docs" / "wiring.png"]
PYTHONS = ("311", "313")            # the two latest Raspberry Pi OS versions
SYSTEMS = [f"--platform=manylinux{v}_aarch64" for v in ("_2_17", "2014", "_2_24", "_2_27", "_2_28")]

out = Path("thermal-helmet-pi.zip").resolve()
with tempfile.TemporaryDirectory() as folder, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for name in FILES + [str(f.relative_to(HERE)) for f in sorted((HERE / "pi_model").rglob("model.*"))]:
        z.write(HERE / name, "thermal-helmet/" + Path(name).as_posix())
    for picture in PICTURES:
        z.write(picture, "thermal-helmet/" + picture.name)
    for python in PYTHONS:
        get = [sys.executable, "-m", "pip", "download", "-q", "--no-deps", "--only-binary=:all:", *SYSTEMS,
               f"--python-version={python}", "--implementation=cp", f"--abi=cp{python}", "--abi=abi3",
               "-d", f"{folder}/{python}", "ncnn", "numpy", "opencv-python-headless"]
        subprocess.run(get, check=True)
        for wheel in sorted(Path(folder, python).glob("*.whl")):
            place = "any" if "-abi3-" in wheel.name else f"py{python}"
            if f"thermal-helmet/offline/{place}/{wheel.name}" not in z.namelist():
                z.write(wheel, f"thermal-helmet/offline/{place}/{wheel.name}")
print(out, f"{out.stat().st_size / 1e6:.0f} MB")
