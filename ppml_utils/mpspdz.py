"""Drive MP-SPDZ from a notebook: write a program, compile and run it under a protocol, read the costs.

Programs go to $MPSPDZ_HOME/Programs/Source (and a copy to MPC/programs/ for reading) and run with
Scripts/compile-run.py -E <protocol>, which compiles with the options the protocol needs and starts
all parties on this machine. Programs print result lines prefixed 'ppml:<key>' so the notebook can
read them back; MP-SPDZ itself prints time, traffic and rounds, which `parse` extracts.
"""
import os
import re
import sys
import time
import subprocess
from pathlib import Path

from . import ROOT, DRYRUN

_CANDIDATES = [os.environ.get("MPSPDZ_HOME"), ROOT / "tools" / "mp-spdz", Path.home() / "mp-spdz"]
HOME = next((Path(c) for c in _CANDIDATES if c and (Path(c) / "Scripts" / "compile-run.py").exists()),
            Path(_CANDIDATES[0] or ROOT / "tools" / "mp-spdz"))
os.environ.setdefault("PPML_ROOT", str(ROOT))           # programs load models/*.npz at compile time
NUM = re.compile(r"-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?")
COPIES = ROOT / "MPC" / "programs"


class MPSPDZError(RuntimeError):
    pass


def available():
    """True when an unpacked MP-SPDZ release with its virtual machines is found."""
    return (HOME / "Scripts" / "compile-run.py").exists() and any(HOME.glob("*-party.x"))


def status():
    if available():
        return f"MP-SPDZ found at {HOME}"
    if DRYRUN:
        return "MP-SPDZ not found: DRY RUN, results are emulated in plaintext (setup/dryrun)"
    return (f"MP-SPDZ not found (looked in {', '.join(str(c) for c in _CANDIDATES if c)}). "
            "Run `bash setup/install_mpspdz.sh` (INSTALL.md, step 3), or set MPSPDZ_HOME before starting Jupyter.")


def write_program(name, source):
    """Save the program where the compiler looks for it, and a copy under MPC/programs/ for reading."""
    COPIES.mkdir(parents=True, exist_ok=True)
    (COPIES / f"{name}.mpc").write_text(source.lstrip("\n"))
    if available():
        (HOME / "Programs" / "Source").mkdir(parents=True, exist_ok=True)
        (HOME / "Programs" / "Source" / f"{name}.mpc").write_text(source.lstrip("\n"))
    return COPIES / f"{name}.mpc"


def set_inputs(lines):
    """Text inputs for sint/sfix.get_input_from: {player: 'whitespace separated values'}."""
    store = HOME / "Player-Data" if available() else COPIES / "Player-Data"
    store.mkdir(parents=True, exist_ok=True)
    for player, text in lines.items():
        (store / f"Input-P{player}-0").write_text(f"{text}\n")


def run(name, protocol="ring", args=(), compile_args=(), timeout=3600):
    """Compile and run `name`; return time, traffic and rounds (party 0 and all parties) and ppml:* values."""
    if not available():
        if DRYRUN:
            return _emulate(name, protocol, args, compile_args)
        raise MPSPDZError(status())
    cmd = [sys.executable, "Scripts/compile-run.py", "-E", protocol, *compile_args, name, *map(str, args)]
    env = dict(os.environ, PPML_ROOT=str(ROOT))
    t0 = time.perf_counter()
    p = subprocess.run(cmd, cwd=HOME, capture_output=True, text=True, timeout=timeout, env=env)
    wall = time.perf_counter() - t0
    log = p.stdout + "\n" + p.stderr
    if p.returncode != 0:
        raise MPSPDZError(f"{' '.join(cmd[1:])} failed (exit {p.returncode}); last lines:\n{log[-2500:]}")
    res = parse(log)
    res.update(protocol=protocol, wall_s=wall, log=log, emulated=False)
    return res


def try_run(name, protocol="ring", **kw):
    """Like run(), but print the error and return None, so one failing protocol does not stop a notebook."""
    try:
        return run(name, protocol, **kw)
    except (MPSPDZError, subprocess.TimeoutExpired) as exc:
        print(f"[{protocol}] {name}: {exc}")
        return None


def parse(log):
    def num(pat):
        m = re.search(pat, log)
        return float(m.group(1)) if m else None

    values = {}
    for line in log.splitlines():
        line = line.strip()
        if line.startswith("ppml:"):
            key, _, rest = line[5:].partition(" ")
            values[key] = [float(x) for x in NUM.findall(rest)]
    return {
        "time_s": num(r"Time = ([0-9.eE+-]+) seconds"),
        "data_mb": num(r"Data sent = ([0-9.eE+-]+) MB"),
        "rounds": num(r"in ~([0-9]+) rounds"),
        "global_mb": num(r"Global data sent = ([0-9.eE+-]+) MB"),
        "values": values,
    }


def _fmt(x, spec):
    return "n/a" if x is None else format(x, spec)


def summary(res):
    if res is None:
        return "no result"
    tag = "  [EMULATED in plaintext: not MPC]" if res.get("emulated") else ""
    return (f"{res['protocol']:>12}: {_fmt(res['time_s'], '.3f')} s, party 0 sent {_fmt(res['data_mb'], '.3f')} MB "
            f"in ~{_fmt(res['rounds'], '.0f')} rounds, all parties {_fmt(res['global_mb'], '.3f')} MB{tag}")


def _emulate(name, protocol, args, compile_args):
    """Dry runs only: the plaintext reference in setup/dryrun/mpspdz_emulator.py stands in for MPC."""
    sys.path.insert(0, str(ROOT / "setup" / "dryrun"))
    import mpspdz_emulator
    values = mpspdz_emulator.emulate(name, protocol, [str(a) for a in args], ROOT)
    return {"time_s": 0.0, "data_mb": 0.0, "rounds": 0.0, "global_mb": 0.0, "values": values,
            "protocol": protocol, "wall_s": 0.0, "log": "emulated", "emulated": True}
