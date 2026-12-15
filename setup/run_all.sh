#!/usr/bin/env bash
# Execute the notebooks headless, in order (instructors: rehearsal and timing).
#
#   bash setup/run_all.sh          # 00_reference, FHE/L0-L5, MPC/L0-L5, 99_synthesis
#   bash setup/run_all.sh fhe      # 00_reference, FHE lane, 99_synthesis
#   bash setup/run_all.sh mpc      # 00_reference, MPC lane, 99_synthesis
#
# Uses the virtual environment env/ (activated here if it is not active already).
# Executed copies go to executed/; the notebooks themselves stay clean for the students.
# Sliders are replaced by their default values (PPML_HEADLESS=1).
if [ -z "${BASH_VERSION:-}" ]; then echo "Run it with bash:  bash setup/run_all.sh" >&2; exit 1; fi
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.." || exit 1
if [ -z "${VIRTUAL_ENV:-}" ] && [ -f env/bin/activate ]; then
  set +u
  # shellcheck disable=SC1091
  source env/bin/activate
  set -u
fi
if ! python -c "import nbconvert" >/dev/null 2>&1; then
  echo "nbconvert is not installed for $(command -v python): activate the environment (source env/bin/activate)" >&2
  echo "or run bash setup/install.sh first (INSTALL.md)." >&2
  exit 1
fi
export PPML_HEADLESS=1
LANE="${1:-all}"
status=0

run() {
  local nb="$1" t0=$SECONDS
  mkdir -p "executed/$(dirname "$nb")"
  echo "== $nb"
  if python -m nbconvert --to notebook --execute --ExecutePreprocessor.timeout=-1 \
       --output-dir "executed/$(dirname "$nb")" "$nb" >/dev/null 2>"executed/${nb%.ipynb}.log"; then
    echo "   ok in $((SECONDS - t0)) s"
  else
    echo "   FAILED after $((SECONDS - t0)) s: see executed/${nb%.ipynb}.log"
    status=1
  fi
}

run 00_reference.ipynb
if [ "$LANE" = "all" ] || [ "$LANE" = "fhe" ]; then
  for n in 0 1 2 3 4 5; do run "FHE/L${n}_fhe.ipynb"; done
fi
if [ "$LANE" = "all" ] || [ "$LANE" = "mpc" ]; then
  for n in 0 1 2 3 4 5; do run "MPC/L${n}_mpc.ipynb"; done
fi
run 99_synthesis.ipynb
exit $status
