"""Package lambda_function.py and solver.py into lambda/function.zip."""

import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LAMBDA_DIR = ROOT / "lambda"
SOLVER_DIR = ROOT / "solver"
OUT_ZIP = LAMBDA_DIR / "function.zip"


def build_zip():
    files = [
        (LAMBDA_DIR / "lambda_function.py", "lambda_function.py"),
        (SOLVER_DIR / "solver.py", "solver.py"),
    ]
    with zipfile.ZipFile(OUT_ZIP, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for src, arcname in files:
            zf.write(src, arcname=arcname)
    print(f"Built {OUT_ZIP} ({OUT_ZIP.stat().st_size} bytes)")


if __name__ == "__main__":
    build_zip()
