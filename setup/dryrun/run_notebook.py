"""Execute a notebook's code cells in order against the dry-run stand-ins (instructors and CI only).

    python setup/dryrun/run_notebook.py FHE/L1_fhe.ipynb [--log out.txt]

Sets PPML_DRYRUN=1 and PPML_HEADLESS=1, puts setup/dryrun (the NumPy stand-in 'openfhe' package) on
sys.path, runs every code cell in the notebook's own folder, and reports the first failing cell.
Nothing is encrypted and MP-SPDZ runs are emulated in plaintext: this checks the notebook's logic,
slot layouts, rotation-key sets and depth budgets, not the cryptography or the timings.
"""
import io
import os
import sys
import json
import time
import traceback
import contextlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def run(nb_path: Path, log=None):
    os.environ.update(PPML_DRYRUN="1", PPML_HEADLESS="1", MPLBACKEND="Agg")
    sys.path[:0] = [str(ROOT / "setup" / "dryrun"), str(ROOT)]
    os.chdir(nb_path.parent)
    nb = json.loads(nb_path.read_text())
    ns = {"__name__": "__main__"}
    figdir = os.environ.get("PPML_SAVE_FIGS")          # optional: save every figure for a visual check
    if figdir:
        import matplotlib.pyplot as plt
        Path(figdir).mkdir(parents=True, exist_ok=True)
        count = [0]

        def _show(*args, **kwargs):
            count[0] += 1
            plt.gcf().savefig(Path(figdir) / f"{nb_path.stem}_{count[0]:02d}.png", dpi=90, bbox_inches="tight")
            plt.close("all")

        plt.show = _show
    buf = io.StringIO()
    t_all = time.perf_counter()
    for i, cell in enumerate(nb["cells"]):
        if cell["cell_type"] != "code":
            continue
        src = "".join(cell["source"])
        if "no-dryrun" in cell.get("metadata", {}).get("tags", []) or src.lstrip().startswith(("%", "!")):
            buf.write(f"\n[cell {i}] skipped\n")
            continue
        t0 = time.perf_counter()
        buf.write(f"\n----- [cell {i}]\n")
        try:
            with contextlib.redirect_stdout(buf):
                exec(compile(src, f"{nb_path.name}[cell {i}]", "exec"), ns)
        except Exception:
            buf.write(traceback.format_exc())
            text = buf.getvalue()
            if log:
                Path(log).write_text(text)
            print(text[-5000:])
            print(f"FAILED at cell {i} of {nb_path.name}")
            return False
        buf.write(f"[cell {i}] ok in {time.perf_counter() - t0:.2f}s\n")
    text = buf.getvalue()
    if log:
        Path(log).write_text(text)
    print(f"{nb_path.name}: all code cells ran in {time.perf_counter() - t_all:.1f}s")
    return True


if __name__ == "__main__":
    p = Path(sys.argv[1]).resolve()
    log = sys.argv[sys.argv.index("--log") + 1] if "--log" in sys.argv else None
    sys.exit(0 if run(p, log) else 1)
