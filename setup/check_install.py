#!/usr/bin/env python3
"""Check that this machine is ready for the tutorial. Run it before the session, inside the virtual environment:

    source env/bin/activate
    python setup/check_install.py

Reports which Python runs and whether the tutorial's environment (env/) is active, imports the Python packages, runs a
small CKKS computation with OpenFHE, runs the three-salary program under MP-SPDZ and looks for MNIST. Every line ends
in PASS, WARN (an optional part is missing) or FAIL (fix before the session), with a hint.
"""
import importlib
import os
import platform
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENV = ROOT / "env"
ACTIVATE = f"cd {ROOT} && source env/bin/activate"
sys.path.insert(0, str(ROOT))
rows = []
state = "none"


def report(item, status, detail=""):
    rows.append((item, status, detail))
    print(f"  {status:<5} {item:<28} {detail}")


def environment_state():
    """'tutorial' (env/ active), 'other' (another venv or conda env), 'inactive' (env/ exists but is not the
    running Python) or 'none'."""
    prefix = Path(sys.prefix).resolve()
    conda = os.environ.get("CONDA_PREFIX")
    if sys.prefix != sys.base_prefix and ENV.exists() and prefix == ENV.resolve():
        return "tutorial"
    if sys.prefix != sys.base_prefix or (conda and Path(conda).resolve() == prefix):
        return "other"
    return "inactive" if (ENV / "bin" / "python").exists() else "none"


def check_environment():
    global state
    state = environment_state()
    if state == "tutorial":
        report("virtual environment", "PASS", "env/ is active")
    elif state == "other":
        report("virtual environment", "PASS", f"{sys.prefix} (not this folder's env/; fine if all below passes)")
    elif state == "inactive":
        moved = os.environ.get("VIRTUAL_ENV")
        hint = (f"VIRTUAL_ENV is {moved}, but this is another Python: env/ was moved or copied from elsewhere; "
                "recreate it: rm -rf env && bash setup/install.sh") if moved else f"env/ is not active: {ACTIVATE}"
        report("virtual environment", "FAIL", hint)
    else:
        report("virtual environment", "WARN", "none active; INSTALL.md, step 2: python3 -m venv env && "
                                              "source env/bin/activate")


def package_hint(default):
    if state == "inactive":
        return f"not installed for this Python; activate env/ first: {ACTIVATE}"
    if state == "none":
        return "not installed for this Python; create and activate env/ first (INSTALL.md, step 2)"
    return default


def check_packages():
    for mod, needed in (("numpy", True), ("scipy", True), ("sklearn", True), ("matplotlib", True), ("pandas", True),
                        ("ipywidgets", True), ("ipykernel", True), ("jupyterlab", True), ("nbconvert", False),
                        ("torch", False)):
        try:
            m = importlib.import_module(mod)
            report(mod, "PASS", getattr(m, "__version__", ""))
        except ImportError:
            hint = {"torch": "used by L4_mpc/L5_mpc only: pip install torch --index-url "
                             "https://download.pytorch.org/whl/cpu",
                    "nbconvert": "used by setup/run_all.sh only"}.get(mod, package_hint("pip install -r requirements.txt"))
            report(mod, "FAIL" if needed else "WARN", hint)


def check_openfhe():
    try:
        import openfhe as fhe
    except ImportError as exc:
        msg = str(exc)
        if "undefined symbol" in msg:
            hint = ("another OpenFHE build (on LD_LIBRARY_PATH) is loaded instead of the wheel's own libraries: "
                    "rerun python setup/install_openfhe.py, which makes the wheel load its bundled copies first")
        elif "GLIBC_" in msg:
            hint = "the wheel was built for a newer Ubuntu release: rerun python setup/install_openfhe.py inside env/"
        else:
            hint = package_hint(f"{msg}: run python setup/install_openfhe.py")
        report("openfhe", "FAIL", hint)
        return
    if getattr(fhe, "DRYRUN", False):
        report("openfhe", "WARN", "this is the dry-run stand-in, not OpenFHE")
    try:
        import numpy as np
        t0 = time.perf_counter()
        p = fhe.CCParamsCKKSRNS()
        p.SetMultiplicativeDepth(2)
        p.SetScalingModSize(50)
        p.SetBatchSize(8)
        cc = fhe.GenCryptoContext(p)
        for f in (fhe.PKESchemeFeature.PKE, fhe.PKESchemeFeature.KEYSWITCH, fhe.PKESchemeFeature.LEVELEDSHE):
            cc.Enable(f)
        k = cc.KeyGen()
        cc.EvalMultKeyGen(k.secretKey)
        cc.EvalRotateKeyGen(k.secretKey, [1])
        x = [0.5, -0.25, 1.0, 2.0, 0.0, 0.1, -1.0, 0.75]
        ct = cc.Encrypt(k.publicKey, cc.MakeCKKSPackedPlaintext(x))
        out = cc.EvalRotate(cc.EvalMult(ct, ct), 1)
        pt = cc.Decrypt(out, k.secretKey)
        pt.SetLength(8)
        err = max(abs(a - b) for a, b in zip(pt.GetRealPackedValue(), np.roll(np.square(x), -1)))
        ok = err < 1e-6
        report("openfhe CKKS round trip", "PASS" if ok else "FAIL",
               f"N = {cc.GetRingDimension()}, error {err:.1e}, {time.perf_counter() - t0:.2f} s")
    except Exception as exc:                                        # noqa: BLE001
        report("openfhe CKKS round trip", "FAIL", str(exc).strip().splitlines()[0][:120])
        return
    from ppml_utils.fhe import bootstrap_depth
    try:
        report("openfhe bootstrapping API", "PASS", f"GetBootstrapDepth([4, 4]) = {bootstrap_depth((4, 4))}")
    except Exception as exc:                                        # noqa: BLE001
        report("openfhe bootstrapping API", "WARN", str(exc)[:120])
    report("openfhe scheme switching", "PASS" if hasattr(fhe, "SchSwchParams") else "WARN",
           "" if hasattr(fhe, "SchSwchParams") else "SchSwchParams missing: L2 label mode will be skipped")


def check_mpspdz():
    from ppml_utils import mpspdz
    if not mpspdz.available():
        report("MP-SPDZ", "FAIL", mpspdz.status())
        return
    prog = """a = sint.get_input_from(0)
b = sint.get_input_from(1)
c = sint.get_input_from(2)
ab, ac, bc = a > b, a > c, b > c
wb = (1 - ab) * bc
wc = (1 - ac) * (1 - bc)
print_ln('ppml:winner %s', (wb + 2 * wc).reveal())
"""
    mpspdz.write_program("ppml_check", prog)
    mpspdz.set_inputs({0: "85", 1: "120", 2: "97"})
    try:
        r = mpspdz.run("ppml_check", "ring", timeout=600)
        ok = int(r["values"]["winner"][0]) == 1
        report("MP-SPDZ ring (3 parties)", "PASS" if ok else "FAIL",
               f"{mpspdz.HOME}: winner index {int(r['values']['winner'][0])} (expected 1), "
               f"{r['time_s']} s, {r['global_mb']} MB")
    except Exception as exc:                                        # noqa: BLE001
        report("MP-SPDZ ring (3 parties)", "FAIL", str(exc).strip().splitlines()[0][:160])


def check_data():
    from ppml_utils import mnist_path
    p = mnist_path()
    report("MNIST", "PASS" if p else "WARN", str(p) if p else "run python setup/get_data.py (L5 notebooks need it)")


def main():
    print(f"ICISS 2026 tutorial check | Python {platform.python_version()} ({sys.executable}) | "
          f"{platform.system()} {platform.machine()} | {os.cpu_count()} cores")
    for title, fn in (("Environment", check_environment), ("Python packages", check_packages),
                      ("OpenFHE", check_openfhe), ("MP-SPDZ", check_mpspdz), ("Data", check_data)):
        print(f"\n{title}")
        try:
            fn()
        except Exception as exc:                                    # noqa: BLE001
            report(title, "FAIL", f"{type(exc).__name__}: {str(exc).strip().splitlines()[0][:140]}")
    fails = [r for r in rows if r[1] == "FAIL"]
    warns = [r for r in rows if r[1] == "WARN"]
    print(f"\n{len(rows) - len(fails) - len(warns)} passed, {len(warns)} warnings, {len(fails)} failures")
    if fails:
        if state == "inactive":
            print("These failures come from running outside the tutorial's virtual environment. Run\n"
                  f"  {ACTIVATE}\nand then this check again (python setup/check_install.py).")
        elif state == "none":
            print("No virtual environment is active and env/ does not exist yet. Create it and install (INSTALL.md):\n"
                  f"  cd {ROOT} && python3 -m venv env && source env/bin/activate && bash setup/install.sh")
        else:
            print("Fix the failures (INSTALL.md, Troubleshooting) and run this check again.")
        sys.exit(1)
    print("Ready. Start Jupyter from this environment (jupyter lab, or bash setup/start_jupyter.sh) and run "
          "00_reference.ipynb first.")


if __name__ == "__main__":
    main()
