# Installation

The notebooks run on **Linux**. The steps below assume Ubuntu 24.04 or 22.04 on a 64-bit x86 machine: a laptop, a
lab server, or Ubuntu inside WSL2 on Windows. Pointers for Windows and macOS are at the end.

| Requirement | Details |
|---|---|
| Operating system | Ubuntu 24.04 (Python 3.12, or 3.13) or Ubuntu 22.04 (Python 3.10), x86-64 |
| Processor | x86-64 with the ADX instructions (Intel from 2015, AMD from 2017), required by MP-SPDZ's binaries |
| Memory | 8 GB; 16 GB for the optional 128-bit bootstrapping cell of `L5_fhe` |
| Disk | about 3 GB free, all of it inside the tutorial folder |
| Network | during the installation only |

Everything except the system packages of step 1 installs inside the tutorial folder, without `sudo`: the Python
packages into the virtual environment `env/`, MP-SPDZ into `tools/mp-spdz`, MNIST into `data/`.

---

## 1. System packages (once, with sudo)

```bash
sudo apt update
sudo apt install -y python3-venv curl xz-utils openssl libgomp1
```

`python3-venv` lets `python3 -m venv` create environments (without it, step 2 stops with "ensurepip is not
available"). `curl`, `xz-utils` and `openssl` download and unpack MP-SPDZ and create the certificates of its local
parties. `libgomp1` is the OpenMP runtime used by OpenFHE. MP-SPDZ's release binaries are statically linked, so no
further libraries are needed. On a shared server without `sudo`, ask the administrator for these packages; no later
step needs `sudo`.

## 2. Create and activate the virtual environment

Unzip (or clone) the tutorial, enter its folder, and create the environment there:

```bash
cd ICISS_TCS_Tutorial
python3 -m venv env
source env/bin/activate
python -m pip install --upgrade pip
```

The prompt now starts with `(env)`, and `which python` prints `…/ICISS_TCS_Tutorial/env/bin/python`. Packages
installed now go into `env/` and leave the system's Python untouched (on Ubuntu 24.04 the system's Python refuses
`pip install` anyway, with `externally-managed-environment`). Deleting the folder removes everything.

> **Every new terminal starts outside the environment.** Before `pip`, `python setup/…` or `jupyter lab`, run
> `source env/bin/activate` in the tutorial folder. Packages in `env/` are invisible to the system's Python: when
> `check_install.py` reports installed packages as missing, the environment is not active in that terminal.

## 3. Install the packages, OpenFHE, MP-SPDZ and MNIST

With the environment active:

```bash
bash setup/install.sh
```

The script runs the steps below in order, reports any step that failed (the others still run) and ends with the
check of step 4. It is safe to rerun: finished steps are skipped. It also works when the environment is not active,
creating or reusing `env/` itself.

| Step | Command, to run it by hand | What it installs |
|---|---|---|
| Python packages | `pip install -r requirements.txt` | NumPy, SciPy, scikit-learn, Matplotlib, pandas, JupyterLab, ipywidgets |
| OpenFHE 1.6.1 | `python setup/install_openfhe.py` | the wheel built for this Ubuntu release and Python version, then a CKKS test |
| PyTorch (CPU) | `pip install torch --index-url https://download.pytorch.org/whl/cpu` | used by `L4_mpc` and `L5_mpc` only |
| MP-SPDZ 0.4.4 | `bash setup/install_mpspdz.sh` | the binary release, unpacked into `tools/mp-spdz` |
| MNIST | `python setup/get_data.py` | `data/mnist.npz` (11 MB, checksum verified) |

OpenFHE publishes one wheel per Ubuntu release and Python version; `install_openfhe.py` picks it:

| Ubuntu | Python | Wheel |
|---|---|---|
| 24.04 | 3.12 (its `python3`) | `openfhe==1.6.1.0.24.4` |
| 24.04 or newer (glibc 2.39+) | 3.13 | `openfhe==1.6.1.1.24.4` |
| 22.04 | 3.10 (its `python3`) | `openfhe==1.6.1.0.22.4` |

Other pairs have no wheel. Create `env/` with the system's own `python3` (remove a wrong one first with
`rm -rf env`), or name the interpreter: `PYTHON=python3.12 bash setup/install.sh`.

Options of `install.sh`, as environment variables: `SKIP_TORCH=1` leaves out PyTorch (the two MPC notebooks then skip
their PyTorch parts); `SKIP_OPENFHE=1` installs the MPC lane only. If MP-SPDZ is already installed elsewhere,
`export MPSPDZ_HOME=/path/to/mp-spdz` before running the script and before starting Jupyter. If GitHub cannot be
reached, copy the release archive `mp-spdz-0.4.4.tar.xz` from <https://github.com/data61/MP-SPDZ/releases> by other
means and run `MPSPDZ_URL=file:///full/path/to/mp-spdz-0.4.4.tar.xz bash setup/install.sh`.

## 4. Check

```bash
python setup/check_install.py
```

The check names the Python it runs under and whether `env/` is active, imports every package, runs a small CKKS
computation with OpenFHE, runs the three-salary program under MP-SPDZ with three local parties (expected winner:
index 1, Bob) and looks for MNIST. Each line ends in PASS, WARN (an optional part is missing, such as PyTorch) or
FAIL (fix before the session). Please complete steps 1–4 **before** the tutorial: the installation downloads a few
hundred megabytes, and the venue's network is shared.

## 5. Run the notebooks

```bash
cd ICISS_TCS_Tutorial
source env/bin/activate
jupyter lab
```

`bash setup/start_jupyter.sh` does the same in one command. JupyterLab opens in the browser; if it does not, open the
`http://localhost:8888/lab?token=…` address it prints. Run **`00_reference.ipynb`** first (about a minute: it writes
the models every other notebook loads), then `FHE/L0_fhe` to `FHE/L5_fhe` in Session 1, `MPC/L0_mpc` to
`MPC/L5_mpc` in Session 2, and `99_synthesis.ipynb` at the end. Stop Jupyter with Ctrl+C in its terminal; leave the
environment with `deactivate`.

In VS Code, open the folder and select `env/bin/python` as the notebook kernel (Select Kernel → Python
Environments).

To uninstall, delete the `ICISS_TCS_Tutorial` folder: the environment, MP-SPDZ and the data all live inside it.

---

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `ensurepip is not available` while creating `env` | `sudo apt install python3-venv` (for another Python version: `python3.X-venv`), then `rm -rf env` and repeat step 2 |
| `error: externally-managed-environment` | `pip` ran outside the environment: `source env/bin/activate`, then repeat |
| `check_install.py` reports installed packages as missing | Same cause: the environment is not active in this terminal; `which python` must print a path inside `env/` |
| `source env/bin/activate` has no effect, or the check reports a moved environment | `env/` was created in another folder and moved; an environment cannot be moved: `rm -rf env`, then `bash setup/install.sh` |
| A notebook reports `openfhe is not installed for this Python (…)` while the check passes | The notebook's kernel is not `env/bin/python`: start Jupyter from the activated environment (or `bash setup/start_jupyter.sh`); in VS Code, select that kernel |
| `install_openfhe.py`: `no OpenFHE wheel for Python …` | Unsupported Python and Ubuntu pair (table in step 3): recreate `env/` with the system's `python3` |
| `undefined symbol: _ZNK8lbcrypto…` on `import openfhe` | Another OpenFHE build (for example a source build in `/usr/local/lib` listed in `LD_LIBRARY_PATH`) is loaded instead of the libraries bundled with the wheel, because the loader searches `LD_LIBRARY_PATH` before the wheel's `RUNPATH`. Rerun `python setup/install_openfhe.py` inside `env/`: it switches the wheel's binaries to `RPATH`, so they load their own copies first (no system file is changed) |
| `GLIBC_… not found` on `import openfhe` | Wheel built for a newer Ubuntu release: rerun `python setup/install_openfhe.py` inside `env/`, which picks the wheel for this release |
| `install_mpspdz.sh`: the processor lacks ADX | MP-SPDZ's binaries cannot run here: use another machine, or build MP-SPDZ from source and set `MPSPDZ_HOME` |
| MP-SPDZ download fails | Copy the archive by other means and use `MPSPDZ_URL=file:///…` (step 3) |
| `MP-SPDZ not found` in a notebook | `bash setup/install_mpspdz.sh`, or `export MPSPDZ_HOME=…` before starting Jupyter |
| MP-SPDZ hangs on start | A previous run left parties behind: `pkill -f party.x`, then rerun the cell |
| The kernel dies in `L5_fhe` | Out of memory: keep `RUN_SECURE = False` and close other notebooks (WSL2: see the memory note below) |
| Sliders are missing | `pip install ipywidgets` inside `env/` and restart the kernel; every cell also runs with its default values |

---

## Windows and macOS: pointers

The tutorial is tested on Linux; each route below ends in the same Linux steps.

### Windows: WSL2 with Ubuntu 24.04

1. In PowerShell, as administrator: `wsl --install -d Ubuntu-24.04` (if it stalls at 0.0 %, add `--web-download`).
   Restart if asked, open "Ubuntu 24.04" from the Start menu and create the Linux user.
2. Keep the tutorial in the Linux home folder, not under `/mnt/c/…`, where file access is much slower; for
   example `cp -r /mnt/c/Users/<you>/Downloads/ICISS_TCS_Tutorial ~/`.
3. Follow steps 1–5 in the Ubuntu terminal, and open the `http://localhost:8888/…` address that `jupyter lab` prints
   in the Windows browser. VS Code opens the folder inside Ubuntu through its WSL extension.
4. WSL2 receives only part of the Windows memory by default. If an L5 notebook runs out of memory, raise `memory=`
   under `[wsl2]` in `%UserProfile%\.wslconfig`, then run `wsl --shutdown` and reopen Ubuntu.

Windows on ARM: as for Apple silicon below.

### macOS

**Intel Mac.** Run Ubuntu 24.04 in a virtual machine, for example with Multipass:

```bash
brew install --cask multipass
multipass launch 24.04 --name iciss --cpus 4 --memory 8G --disk 20G
multipass transfer ICISS_TCS_Tutorial.zip iciss:.
multipass shell iciss
```

Inside the machine, `sudo apt install -y unzip && unzip ICISS_TCS_Tutorial.zip` (or clone the tutorial there), then
steps 1–5. Start Jupyter with `jupyter lab --no-browser --ip 0.0.0.0` and open
`http://<IPv4 address from multipass info iciss>:8888/lab?token=…` on the Mac.

**Apple silicon (M1 and later).** Neither library ships binaries for ARM processors: OpenFHE's wheels are built for
Ubuntu on x86-64, MP-SPDZ's binaries for Linux on x86-64, and a virtual machine on these Macs runs ARM Linux. Two
routes:

* A remote x86-64 Linux machine (next section): the quickest.
* A native build from source, not tested for this tutorial and considerably longer: OpenFHE 1.6.1 (its installation
  guide covers macOS), then openfhe-python built against it (see its README); MP-SPDZ from a `git clone`, where
  `Scripts/tldr.sh` builds it with Homebrew, followed by `Scripts/setup-ssl.sh 4`. Then
  `export MPSPDZ_HOME=/path/to/MP-SPDZ`, and `python3 -m venv env`, `source env/bin/activate`,
  `pip install -r requirements.txt` as in steps 2 and 3.

### Either system: a remote Linux machine

A lab server or a cloud machine with Ubuntu on x86-64 works unchanged: follow steps 1–4 there, then

```bash
# on the server, in the activated environment
jupyter lab --no-browser --port 8888
# on the laptop, in a second terminal (use the port number Jupyter printed)
ssh -N -L 8888:localhost:8888 user@server
```

and open the printed `http://localhost:8888/lab?token=…` address on the laptop. The SSH tunnel keeps the notebook
server off the network.

---

## Links

* OpenFHE Python wrapper (wheels per Ubuntu release; building from source): <https://github.com/openfheorg/openfhe-python>
* OpenFHE installation guide (Linux, macOS, Windows): <https://openfhe-development.readthedocs.io/en/latest/sphinx_rsts/intro/installation/installation.html>
* MP-SPDZ, getting started (binary distribution on Linux, source builds on macOS and ARM): <https://mp-spdz.readthedocs.io/en/latest/readme.html>
* MP-SPDZ releases: <https://github.com/data61/MP-SPDZ/releases>
* Installing WSL: <https://learn.microsoft.com/windows/wsl/install>
* Multipass, creating an instance: <https://canonical.com/multipass/docs/latest/how-to-guides/manage-instances/create-an-instance/>
