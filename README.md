# Privacy-Preserving Machine Learning with FHE and MPC: hands-on notebooks

**ICISS 2026 tutorial, Sessions 1 and 2** · Chennai Mathematical Institute · 16 December 2026
Imtiyazuddin Shaik, TCS Research (Cybersecurity and Privacy)

The same machine-learning ladder is climbed twice: with fully homomorphic encryption (FHE, OpenFHE, CKKS) in
Session 1, and with secure multiparty computation (MPC, MP-SPDZ) in Session 2. Every rung uses the same data and
the same plaintext model in both lanes, so the two technologies can be compared on equal terms: what each must
approximate, what it costs, and what it still leaks.

## Contents

```
ICISS_TCS_Tutorial/
├── README.md               this file
├── INSTALL.md              installation on Linux (virtual environment, install script); Windows and macOS pointers
├── requirements.txt        Python packages (OpenFHE and PyTorch are installed separately, see INSTALL.md)
├── 00_reference.ipynb      run first: plaintext models, data splits, the numbers both lanes must reproduce
├── FHE/                    Session 1: L0_fhe … L5_fhe (OpenFHE, CKKS) and the lane's README
├── MPC/                    Session 2: L0_mpc … L5_mpc (MP-SPDZ), the lane's README, programs/*.mpc
├── 99_synthesis.ipynb      after both lanes: FHE and MPC side by side, and how to choose
├── ppml_utils/             small shared helpers (paths, plots, sliders, MP-SPDZ driver, packing)
├── setup/                  install.sh (all steps), install_openfhe.py, install_mpspdz.sh, get_data.py,
│                           check_install.py, start_jupyter.sh, run_all.sh
├── data/  models/  results/   filled while the notebooks run
└── env/  tools/            created by the installation: the virtual environment and MP-SPDZ
```

## The ladder

| Rung | FHE lane (Session 1) | MPC lane (Session 2) | Minutes |
|---|---|---|---|
| L0 building blocks | `L0_fhe`: one bit under LWE; CKKS scale, rescaling, slots, rotations; security sets $N$ | `L0_mpc`: additive, Shamir and replicated sharing; Beaver products; fixed point; three salaries | 15 |
| L1 linear regression | `L1_fhe`: ridge inference at depth 1; slot packing; model extraction | `L1_mpc`: three data owners train ridge (SGD and conjugate gradient) | 10–12 |
| L2 logistic regression | `L2_fhe`: logit, probability (`EvalLogistic`) or label (CKKS → FHEW) | `L2_mpc`: training under three trust models | 8–13 |
| L3 non-linearity | `L3_fhe`: Taylor, least squares, Chebyshev; range audit; sign and ReLU | `L3_mpc`: exact comparisons, paid in rounds | 5–15 |
| L4 shallow inference | `L4_fhe`: 64–32–10 MLP with $x^2$, baby-step giant-step rotations | `L4_mpc`: the same MLP on shares, exact ReLU | 10 |
| L5 deep inference | `L5_fhe`: CryptoNets-style CNN, bootstrapping, the state of the art | `L5_mpc`: the same CNN, and LeNet with ReLU and max-pooling | 10 |

Each notebook states its threat model and ends with a **privacy gap**: what the cryptography leaves exposed and
which mitigation applies. *Explore* cells have sliders; *Your turn* cells hold short exercises that check the
answer, with the solution folded underneath.

## Quick start

1. **Install** on Linux (Ubuntu 24.04 or 22.04, x86-64), as detailed in [INSTALL.md](INSTALL.md):

   ```bash
   sudo apt install -y python3-venv curl xz-utils openssl libgomp1   # once
   cd ICISS_TCS_Tutorial
   python3 -m venv env               # the virtual environment, inside this folder
   source env/bin/activate           # in every new terminal
   bash setup/install.sh             # packages, OpenFHE, PyTorch (CPU), MP-SPDZ, MNIST, then the check
   ```

   Windows: WSL2 with Ubuntu 24.04. macOS: see the pointers at the end of INSTALL.md.
2. **Check** the machine, in the activated environment: `python setup/check_install.py`. Every line should read
   PASS; WARN marks an optional part. Packages reported missing usually mean the environment is not active.
3. **Start Jupyter** from the activated environment (`jupyter lab`, or `bash setup/start_jupyter.sh`) and run
   **`00_reference.ipynb`** once. It takes about a minute and writes the models every other notebook loads.
4. During the sessions, open the notebooks in `FHE/` (Session 1) and `MPC/` (Session 2) in order, then
   `99_synthesis.ipynb`.

Please complete steps 1–3 **before** the tutorial: the installation downloads a few hundred megabytes, and the
venue's network is shared by everyone.

## Hardware

Any recent x86-64 machine with 8 GB of RAM running Linux (or WSL2 on Windows) runs every default cell; MP-SPDZ's
binaries need a processor with the ADX instructions (Intel from 2015, AMD from 2017). The optional 128-bit
bootstrapping cell in `L5_fhe` (switched off by default) needs at least 16 GB. Neither library ships binaries for
Apple-silicon Macs: INSTALL.md lists the options.

## Security notice

Two demonstrations use **toy parameters that provide no security**, to keep them fast on a laptop: the label mode
of `L2_fhe` (CKKS → FHEW switching) and the live bootstrapping run of `L5_fhe`. Both are labelled in the output,
and both have a switch (`SECURE`, `RUN_SECURE`) for the 128-bit parameter sets. Every other FHE cell uses
`HEStd_128_classic`. The notebooks are teaching material: they are not hardened implementations, and no real
personal data should be processed with them.

## Versions

| Component | Version | Notes |
|---|---|---|
| OpenFHE (Python) | 1.6.1 | PyPI wheels `1.6.1.0.24.4` (Ubuntu 24.04, Python 3.12), `1.6.1.1.24.4` (Python 3.13), `1.6.1.0.22.4` (Ubuntu 22.04) |
| MP-SPDZ | 0.4.4 | binary release (Linux x86-64, statically linked); `MPSPDZ_VERSION` selects another |
| Python | 3.10, 3.12 or 3.13 | must match the OpenFHE wheel; `env/` uses the system's `python3` |
| PyTorch | any recent CPU build | MPC L4 and L5 only |

OpenFHE 1.6 moved `GetBootstrapDepth` from `FHECKKSRNS` to `CryptoContext`; the helper
`ppml_utils.fhe.bootstrap_depth` accepts both, so the notebooks also run on 1.5.x.

## Troubleshooting

| Symptom | Fix |
|---|---|
| Packages reported missing, or `error: externally-managed-environment` | The virtual environment is not active: `source env/bin/activate` in the tutorial folder |
| `openfhe is not installed for this Python (…)` in a notebook | Jupyter was not started from `env/`: activate it and restart Jupyter (or `bash setup/start_jupyter.sh`) |
| A crash on `import openfhe` | The wheel does not match the Ubuntu release or the Python version: rerun `python setup/install_openfhe.py` inside `env/` |
| `MP-SPDZ not found` | Run `bash setup/install_mpspdz.sh`, or set `MPSPDZ_HOME` to an unpacked release |
| Sliders do not appear | `pip install ipywidgets`, restart the kernel; in VS Code, enable widget rendering. Without widgets each cell still runs with its default values |
| A cell runs out of memory | Close other notebooks (each holds its keys in memory); keep `RUN_SECURE = False` and `RUN_2_16 = False` |
| `FileNotFoundError: … run 00_reference.ipynb` | Run `00_reference.ipynb` from the root folder first |
| `data/mnist.npz is missing` | `python setup/get_data.py` |

## For instructors

* `bash setup/run_all.sh` (or `… fhe`, `… mpc`) executes every notebook headless in `env/` and writes executed
  copies and logs to `executed/`; use it to rehearse and to time a machine.
* `setup/dryrun/` contains a NumPy stand-in for the OpenFHE API and a plaintext emulation of the MP-SPDZ programs.
  It checks the notebooks' logic (slot layouts, rotation-key sets, depth budgets, parsing) on machines without
  either library; it is **not** cryptography. See `setup/dryrun/README.md`.

## Data and acknowledgements

Diabetes, Breast Cancer Wisconsin (Diagnostic) and Digits are loaded from scikit-learn. MNIST (LeCun, Cortes and
Burges) is downloaded by `setup/get_data.py` and is made available under the Creative Commons
Attribution-Share Alike 3.0 license. The notebooks build on OpenFHE (openfhe.org) and MP-SPDZ (Keller, ACM CCS 2020);
the papers behind each method are cited where the method appears.

Session 3 (federated learning, Delton Antony) has its own material.
