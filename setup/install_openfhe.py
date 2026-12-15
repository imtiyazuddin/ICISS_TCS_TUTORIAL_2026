#!/usr/bin/env python3
"""Install the OpenFHE Python wheel (OpenFHE 1.6.1) that matches this machine, into the active virtual environment.

OpenFHE publishes its Python wheels on PyPI for Ubuntu on x86-64; each one is built for one Ubuntu release and one
Python version:

    openfhe==1.6.1.1.24.4   Python 3.13, glibc 2.39 or newer (Ubuntu 24.04 and later; tagged manylinux_2_39)
    openfhe==1.6.1.0.24.4   Python 3.12, Ubuntu 24.04
    openfhe==1.6.1.0.22.4   Python 3.10, Ubuntu 22.04

There is no wheel for macOS, Windows or ARM processors (INSTALL.md, "Windows and macOS"). Run it inside the
tutorial's virtual environment:

    source env/bin/activate
    python setup/install_openfhe.py            # choose, install, adjust and test
    python setup/install_openfhe.py --dry-run  # only print the choice (any Python; setup/install.sh uses it)

The wheel bundles its OpenFHE C++ libraries in openfhe/lib, and its module finds them through DT_RUNPATH
($ORIGIN/lib). The dynamic loader searches LD_LIBRARY_PATH before DT_RUNPATH, so another OpenFHE build listed there
(a source build in /usr/local/lib, say) is loaded instead and the import fails with "undefined symbol". This script
therefore turns DT_RUNPATH into DT_RPATH in the wheel's binaries, which the loader searches before LD_LIBRARY_PATH:
the module always loads the libraries it was built with. Nothing outside the environment is changed; reinstalling
the wheel undoes the change, and rerunning this script redoes it.
"""
import importlib
import importlib.util
import os
import platform
import struct
import subprocess
import sys
from pathlib import Path

WHEELS = {
    "py313": "1.6.1.1.24.4",
    "py312-ubuntu2404": "1.6.1.0.24.4",
    "py310-ubuntu2204": "1.6.1.0.22.4",
}


def os_release():
    info = {}
    try:
        for line in open("/etc/os-release"):
            k, _, v = line.strip().partition("=")
            info[k] = v.strip('"')
    except OSError:
        pass
    return info


def glibc():
    name, ver = platform.libc_ver()
    try:
        return tuple(int(x) for x in ver.split(".")[:2]) if name == "glibc" else (0, 0)
    except ValueError:
        return (0, 0)


def choose():
    system, machine = platform.system(), platform.machine().lower()
    py = sys.version_info[:2]
    osr = os_release()
    distro = f"{osr.get('ID', '?')} {osr.get('VERSION_ID', '?')}"
    print(f"system {system} {machine} | {distro} | glibc {'.'.join(map(str, glibc()))} | Python {py[0]}.{py[1]}")
    if system != "Linux" or machine not in ("x86_64", "amd64"):
        return None, ("OpenFHE publishes wheels for Linux on x86-64 only. On Windows use WSL2; on macOS or an ARM "
                      "machine see INSTALL.md, 'Windows and macOS'.")
    if py == (3, 13) and glibc() >= (2, 39):
        return WHEELS["py313"], None
    if py == (3, 12) and (osr.get("VERSION_ID") == "24.04" or glibc() >= (2, 39)):
        note = None if osr.get("VERSION_ID") == "24.04" else "built on Ubuntu 24.04; other distributions may work"
        return WHEELS["py312-ubuntu2404"], note
    if py == (3, 10) and osr.get("VERSION_ID") == "22.04":
        return WHEELS["py310-ubuntu2204"], None
    return None, (f"no OpenFHE wheel for Python {py[0]}.{py[1]} on {distro}. Wheels exist for Ubuntu 24.04 with "
                  "Python 3.12 (its python3) or 3.13, and for Ubuntu 22.04 with Python 3.10 (its python3).")


def in_environment():
    """True inside a virtual environment, or inside an active conda environment."""
    if sys.prefix != sys.base_prefix:
        return True
    conda = os.environ.get("CONDA_PREFIX")
    return bool(conda) and os.path.realpath(conda) == os.path.realpath(sys.prefix)


PT_DYNAMIC, DT_NULL, DT_RPATH, DT_RUNPATH = 2, 0, 15, 29
SMOKE_TEST = ("import openfhe as f; p = f.CCParamsCKKSRNS(); p.SetMultiplicativeDepth(1); p.SetScalingModSize(50); "
              "c = f.GenCryptoContext(p); print('openfhe imports; CKKS ring dimension', c.GetRingDimension())")


def runpath_to_rpath(path):
    """Change DT_RUNPATH to DT_RPATH in place in an ELF64 little-endian object (the path string is kept). Returns
    True if the file changed; False for other files, files without DT_RUNPATH, or files that already have DT_RPATH."""
    with open(path, "r+b") as f:
        hdr = f.read(64)
        if len(hdr) < 64 or hdr[:4] != b"\x7fELF" or hdr[4] != 2 or hdr[5] != 1:    # ELFCLASS64, ELFDATA2LSB
            return False
        e_phoff, = struct.unpack_from("<Q", hdr, 0x20)
        e_phentsize, e_phnum = struct.unpack_from("<HH", hdr, 0x36)
        for i in range(e_phnum):
            f.seek(e_phoff + i * e_phentsize)
            ph = f.read(e_phentsize)
            if struct.unpack_from("<I", ph, 0)[0] != PT_DYNAMIC:
                continue
            p_offset, = struct.unpack_from("<Q", ph, 8)
            p_filesz, = struct.unpack_from("<Q", ph, 32)
            f.seek(p_offset)
            dyn = f.read(p_filesz)
            tags = []
            for j in range(0, len(dyn) - 15, 16):
                tag, = struct.unpack_from("<q", dyn, j)
                if tag == DT_NULL:
                    break
                tags.append(tag)
            if DT_RUNPATH not in tags or DT_RPATH in tags:
                return False
            f.seek(p_offset + 16 * tags.index(DT_RUNPATH))
            f.write(struct.pack("<q", DT_RPATH))
            return True
    return False


def package_dir():
    """The installed openfhe package folder, found without importing it."""
    importlib.invalidate_caches()
    spec = importlib.util.find_spec("openfhe")
    if spec is None or not spec.submodule_search_locations:
        return None
    return Path(list(spec.submodule_search_locations)[0])


def prefer_bundled_libraries(pkg):
    """DT_RUNPATH -> DT_RPATH in the module and the bundled libraries; returns the files changed."""
    if not (pkg / "lib").is_dir():
        return []
    changed = []
    for f in sorted(pkg.glob("*.so")) + sorted((pkg / "lib").glob("*.so*")):
        try:
            if f.is_file() and not f.is_symlink() and runpath_to_rpath(f):
                changed.append(f.name)
        except OSError as exc:
            print(f"warning: could not adjust {f}: {exc}")
    return changed


def other_openfhe_dirs():
    """Folders on LD_LIBRARY_PATH that hold an OpenFHE C++ build."""
    return [d for d in os.environ.get("LD_LIBRARY_PATH", "").split(":") if d and any(Path(d).glob("libOPENFHE*.so*"))]


def resolved_libraries(pkg):
    """ldd's view of which libOPENFHE files the module would load, under the current LD_LIBRARY_PATH."""
    lines = []
    for ext in sorted(pkg.glob("*.so")):
        try:
            out = subprocess.run(["ldd", str(ext)], capture_output=True, text=True, timeout=60).stdout
        except (OSError, subprocess.SubprocessError):
            continue
        lines += [line.strip() for line in out.splitlines() if "OPENFHE" in line]
    return lines


def smoke_test():
    p = subprocess.run([sys.executable, "-c", SMOKE_TEST], capture_output=True, text=True)
    if p.returncode == 0:
        print(p.stdout.strip())
        return True, ""
    return False, (p.stderr.strip().splitlines() or ["(no message)"])[-1]


def installed_version():
    from importlib.metadata import PackageNotFoundError, version
    try:
        return version("openfhe")
    except PackageNotFoundError:
        return None


def main():
    version, note = choose()
    if version is None:
        print("ERROR:", note)
        sys.exit(1)
    print(f"selected openfhe=={version}" + (f"  ({note})" if note else ""))
    if "--dry-run" in sys.argv:
        return
    if not in_environment():
        print(f"ERROR: no virtual environment is active (this Python is {sys.executable}).\n"
              "       In the tutorial folder, first run:\n"
              "         python3 -m venv env        # once\n"
              "         source env/bin/activate    # in every new terminal\n"
              "       then rerun:  python setup/install_openfhe.py")
        sys.exit(1)
    have = installed_version()
    if have == version:
        print(f"openfhe {have} is already installed in {sys.prefix}")
    else:
        try:
            subprocess.check_call([sys.executable, "-m", "pip", "install", f"openfhe=={version}"])
        except subprocess.CalledProcessError:
            print(f"ERROR: pip could not install openfhe=={version} (no network access to PyPI?); see the messages above.")
            sys.exit(1)
    pkg = package_dir()
    if pkg is None:
        print("ERROR: pip reported success, but this Python cannot find the openfhe package.")
        sys.exit(1)
    changed = prefer_bundled_libraries(pkg)
    others = other_openfhe_dirs()
    if changed:
        print(f"adjusted {', '.join(changed)}: the module now loads the OpenFHE libraries bundled in {pkg / 'lib'} "
              "ahead of LD_LIBRARY_PATH (DT_RUNPATH -> DT_RPATH)")
    ok, err = smoke_test()
    if ok and others:
        print(f"note: LD_LIBRARY_PATH lists another OpenFHE build ({', '.join(others)}); the wheel's module ignores it")
    if not ok:
        print(f"ERROR: openfhe is installed but does not load:\n  {err}")
        libs = resolved_libraries(pkg)
        if libs:
            print("The module resolves its OpenFHE libraries to:\n  " + "\n  ".join(libs))
        if others:
            print(f"LD_LIBRARY_PATH lists another OpenFHE build: {', '.join(others)}")
        if "GLIBC_" in err:
            print("This wheel was built for a newer Ubuntu release than this system's (INSTALL.md, step 3: the table "
                  "of wheels).")
        elif "undefined symbol" in err:
            print("Another OpenFHE build is loaded instead of the wheel's own libraries. Start Python with that "
                  "folder removed from LD_LIBRARY_PATH, or reinstall:  pip install --force-reinstall "
                  f"openfhe=={version} && python setup/install_openfhe.py  (INSTALL.md, Troubleshooting).")
        sys.exit(1)
    print("OpenFHE is ready. Next: bash setup/install_mpspdz.sh, then python setup/check_install.py")


if __name__ == "__main__":
    main()
