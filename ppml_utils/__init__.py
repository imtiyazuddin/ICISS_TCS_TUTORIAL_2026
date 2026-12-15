"""Shared helpers for the ICISS 2026 tutorial notebooks (TCS Research).

Paths, a results recorder shared by every notebook, a phase timer, and friendly checks for the
files that 00_reference.ipynb produces. Cryptographic code lives in the notebooks themselves;
the helpers only shorten bookkeeping.
"""
import os
import json
import time
import platform
from pathlib import Path

ROOT = Path(os.environ.get("PPML_ROOT", Path(__file__).resolve().parents[1]))
DATA, MODELS, RESULTS = ROOT / "data", ROOT / "models", ROOT / "results"
for _d in (DATA, MODELS, RESULTS):
    _d.mkdir(exist_ok=True)

DRYRUN = os.environ.get("PPML_DRYRUN") == "1"      # instructors only: NumPy stand-in, see setup/dryrun
HEADLESS = os.environ.get("PPML_HEADLESS") == "1"  # set by setup/run_all.sh: no sliders, defaults only
SEED = 0


def banner(title=None):
    """Print what is running. In a dry run, say loudly that nothing is encrypted."""
    if title:
        print(title)
    try:
        import openfhe
        ver = getattr(openfhe, "__version__", None)
    except ImportError:
        ver = None
    print(f"Python {platform.python_version()} | {platform.system()} {platform.machine()} | "
          f"openfhe {'not installed' if ver is None and not _has('openfhe') else (ver or 'installed')}")
    if DRYRUN:
        print("*** DRY RUN: 'openfhe' is the NumPy stand-in from setup/dryrun and MP-SPDZ runs are emulated. "
              "Nothing is encrypted or secret-shared; timings, ring dimensions and traffic are not meaningful. ***")


def _has(module):
    import importlib.util
    return importlib.util.find_spec(module) is not None


def require(*files, hint="run 00_reference.ipynb (in the tutorial's root folder) first"):
    """Fail early, with a clear message, when an input file is missing."""
    missing = [f for f in files if not Path(f).exists()]
    if missing:
        raise FileNotFoundError(f"missing {', '.join(str(m) for m in missing)}: {hint}")


def mnist_path():
    """MNIST lives in data/mnist.npz, or wherever $MNIST_PATH points."""
    for p in (os.environ.get("MNIST_PATH"), DATA / "mnist.npz"):
        if p and Path(p).exists():
            return Path(p)
    return None


def machine_info():
    ram = None
    try:
        ram = round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30, 1)
    except (ValueError, OSError, AttributeError):
        pass
    return {"cpu": platform.processor() or platform.machine(), "cores": os.cpu_count(), "ram_gb": ram,
            "python": platform.python_version(), "dryrun": DRYRUN}


def record(rung, pet, task, mode, fhe=None, mpc=None, quality=None, cost=None, notes=None):
    """Write one metrics record to results/ (schema shared with 99_synthesis)."""
    rec = {
        "rung": rung, "pet": pet, "task": task, "mode": mode,
        "fhe": {"N": None, "depth": None, "log2_scale": None, "security": None, **(fhe or {})},
        "mpc": {"protocol": None, "parties": None, "f": None, "k": None, **(mpc or {})},
        "quality": {"metric": None, "value": None, "plaintext": None, "max_abs_err": None, **(quality or {})},
        "cost": {"latency_s": {"setup": None, "input": None, "eval": None, "output": None},
                 "bytes_sent": None, "rounds": None, "ciphertext_bytes": None, **(cost or {})},
        "machine": machine_info(),
        "notes": notes,
        "time": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    path = RESULTS / f"{rung}_{pet}_{mode}.json".replace(" ", "_")
    path.write_text(json.dumps(rec, indent=1, default=float))
    return path


class Timer:
    """Accumulate wall-clock time per phase:   with T("eval"): ...   then T.s["eval"]."""

    def __init__(self):
        self.s = {}

    def __call__(self, key):
        timer = self

        class _Phase:
            def __enter__(self_):
                self_.t0 = time.perf_counter()

            def __exit__(self_, *exc):
                timer.s[key] = timer.s.get(key, 0.0) + time.perf_counter() - self_.t0

        return _Phase()

    def table(self):
        return "  ".join(f"{k} {v:.2f}s" for k, v in self.s.items())
