#!/usr/bin/env bash
# Install everything the notebooks need, on Linux (Ubuntu 24.04 or 22.04, x86-64), without sudo:
#
#   cd ICISS_TCS_Tutorial
#   python3 -m venv env && source env/bin/activate      # INSTALL.md, step 2 (created here too if missing)
#   bash setup/install.sh
#
# Every step installs into this folder: the virtual environment env/ and tools/mp-spdz.
#   1. Python packages of requirements.txt
#   2. OpenFHE 1.6.1, the wheel built for this Ubuntu release and Python version (setup/install_openfhe.py)
#   3. PyTorch, CPU build (used by L4_mpc and L5_mpc only)
#   4. MP-SPDZ 0.4.4 binaries (setup/install_mpspdz.sh)
#   5. MNIST into data/ (setup/get_data.py)
#   6. the check (setup/check_install.py)
# A failed step is reported at the end while the others still run; a rerun skips what is already installed.
# The system packages of INSTALL.md, step 1, must be present: the script checks them and prints the apt command.
#
# Options, as environment variables:
#   PYTHON=python3.10                 interpreter for a new env/ (default: python3, the system's default)
#   SKIP_OPENFHE=1                    no OpenFHE (MPC lane only)
#   SKIP_TORCH=1                      no PyTorch (L4_mpc and L5_mpc then skip their PyTorch parts)
#   MPSPDZ_URL=file:///path/to/mp-spdz-0.4.4.tar.xz     MP-SPDZ from a copied archive instead of a download
if [ -z "${BASH_VERSION:-}" ]; then echo "Run it with bash:  bash setup/install.sh" >&2; exit 1; fi
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT" || exit 1
PY="${PYTHON:-python3}"
FAILED=()

banner() { printf '\n==== %s\n' "$*"; }
step() {                                   # step "name" command [args...]: run it, record a failure, carry on
  local name="$1"; shift
  banner "$name"
  if "$@"; then
    echo "---- $name: done"
  else
    echo "---- $name: FAILED (see the messages above)"
    FAILED+=("$name")
  fi
}

# ---- 0. system ------------------------------------------------------------------------------------------------
banner "Checking the system"
echo "tutorial folder: $ROOT"
if [ "$(uname -s)" != "Linux" ]; then
  echo "This script is for Linux. Windows: use WSL2; macOS: see INSTALL.md, 'Windows and macOS'." >&2
  exit 1
fi
need=()
command -v "$PY" >/dev/null 2>&1 || need+=("python3 ($PY not found)")
command -v curl >/dev/null 2>&1 || need+=(curl)
command -v xz >/dev/null 2>&1 || need+=(xz-utils)
{ command -v openssl && command -v c_rehash; } >/dev/null 2>&1 || need+=(openssl)
if command -v ldconfig >/dev/null 2>&1; then       # no "| grep -q" here: with pipefail, its early exit fails the pipe
  case "$(ldconfig -p 2>/dev/null)" in *libgomp.so.1*) ;; *) need+=(libgomp1) ;; esac
fi
if [ ${#need[@]} -gt 0 ]; then
  echo "Missing: ${need[*]}. Install the system packages first (INSTALL.md, step 1):" >&2
  echo "  sudo apt update && sudo apt install -y python3-venv curl xz-utils openssl libgomp1" >&2
  exit 1
fi

# ---- 1. which Python, and does OpenFHE have a wheel for it? ----------------------------------------------------
if [ -e env/bin/python ]; then
  if ! env/bin/python -c "import sys" >/dev/null 2>&1; then
    echo "env/ is broken (its Python does not start). Remove it and rerun:  rm -rf env && bash setup/install.sh" >&2
    exit 1
  fi
  CHECKPY=env/bin/python
  echo "virtual environment: reusing env/ ($(env/bin/python -V 2>&1))"
else
  CHECKPY="$PY"
  echo "virtual environment: env/ will be created with $("$PY" -V 2>&1)"
fi
if [ "${SKIP_OPENFHE:-0}" = 1 ]; then
  echo "OpenFHE: skipped (SKIP_OPENFHE=1)"
elif ! "$CHECKPY" setup/install_openfhe.py --dry-run; then
  echo >&2
  if [ "$CHECKPY" = env/bin/python ]; then
    echo "env/ was created with a Python version that has no OpenFHE wheel. Recreate it with the system's python3:" >&2
    echo "  rm -rf env && bash setup/install.sh" >&2
  else
    echo "Use an interpreter that has a wheel, for example:  PYTHON=python3.12 bash setup/install.sh  (Ubuntu 24.04)" >&2
  fi
  echo "or install the MPC lane only:  SKIP_OPENFHE=1 bash setup/install.sh" >&2
  exit 1
fi

# ---- 2. the virtual environment -----------------------------------------------------------------------------------
if [ ! -e env/bin/python ]; then
  banner "Creating the virtual environment env/"
  if ! "$PY" -m venv env; then
    rm -rf env
    echo "Could not create env/. On Ubuntu:  sudo apt install -y python3-venv   (another Python: python3.X-venv)" >&2
    exit 1
  fi
fi
set +u
# shellcheck disable=SC1091
source env/bin/activate
set -u
if ! python - "$ROOT/env" <<'EOF'
import os, sys
sys.exit(0 if os.path.realpath(sys.prefix) == os.path.realpath(sys.argv[1]) else 1)
EOF
then
  echo "env/ was created in another folder and moved here; a virtual environment cannot be moved. Recreate it:" >&2
  echo "  rm -rf env && bash setup/install.sh" >&2
  exit 1
fi
echo "using $(command -v python) ($(python -V 2>&1))"

# ---- 3. the steps -------------------------------------------------------------------------------------------------
banner "pip"
python -m pip install --upgrade pip || echo "(pip could not be upgraded; continuing with $(python -m pip -V | cut -d' ' -f1-2))"

step "Python packages (requirements.txt)" python -m pip install -r requirements.txt

if [ "${SKIP_OPENFHE:-0}" != 1 ]; then
  step "OpenFHE 1.6.1" python setup/install_openfhe.py
fi

if [ "${SKIP_TORCH:-0}" = 1 ]; then
  banner "PyTorch"; echo "skipped (SKIP_TORCH=1): L4_mpc and L5_mpc skip their PyTorch parts"
elif python -c "import torch" >/dev/null 2>&1; then
  banner "PyTorch"; echo "already installed: torch $(python -c 'import torch; print(torch.__version__)')"
else
  step "PyTorch (CPU build)" python -m pip install torch --index-url https://download.pytorch.org/whl/cpu
fi

step "MP-SPDZ" bash setup/install_mpspdz.sh
step "MNIST" python setup/get_data.py

banner "Check"
python setup/check_install.py
check=$?

# ---- 4. summary ---------------------------------------------------------------------------------------------------
banner "Summary"
if [ ${#FAILED[@]} -eq 0 ] && [ $check -eq 0 ]; then
  echo "Everything is installed and the check passed."
else
  if [ ${#FAILED[@]} -gt 0 ]; then
    echo "Failed steps:"
    printf '  - %s\n' "${FAILED[@]}"
    echo "Fix them (INSTALL.md, Troubleshooting) and rerun  bash setup/install.sh  (finished steps are skipped)."
  fi
  [ $check -ne 0 ] && echo "The check reported failures: see its lines marked FAIL above."
fi
cat <<EOF

To work with the notebooks, in every new terminal:
  cd $ROOT
  source env/bin/activate
  jupyter lab
(bash setup/start_jupyter.sh does the last two in one step.) Run 00_reference.ipynb first.
EOF
[ ${#FAILED[@]} -eq 0 ] && [ $check -eq 0 ]
