# Dry-run harness (instructors and CI only)

**Nothing here is cryptography.** These files let the notebooks run end to end on a machine without OpenFHE or
MP-SPDZ, to check their logic before a session:

* `openfhe/` is a NumPy stand-in for the subset of the openfhe-python 1.6 API that the notebooks call. Ciphertexts
  are plaintext vectors with simulated CKKS noise; it enforces the multiplicative depth, the rotation keys that were
  generated, slot counts and the decryption failure on overflow, and picks ring dimensions from the
  HomomorphicEncryption.org tables. Timings, key sizes and the exact ring dimensions are not meaningful.
* `mpspdz_emulator.py` returns, for each tutorial program, the values the real program prints, computed in the clear
  (with fixed-point rounding where the program uses `sfix`). Costs are reported as zero.
* `run_notebook.py` executes a notebook's code cells in order with both stand-ins:

  ```bash
  python setup/dryrun/run_notebook.py 00_reference.ipynb
  python setup/dryrun/run_notebook.py FHE/L3_fhe.ipynb --log /tmp/L3.log
  PPML_SAVE_FIGS=/tmp/figs python setup/dryrun/run_notebook.py FHE/L1_fhe.ipynb   # also saves every figure
  ```

Every notebook prints a "DRY RUN" banner in this mode, and records written to `results/` are marked, so
`99_synthesis` flags them. Real results come only from `setup/run_all.sh` with OpenFHE and MP-SPDZ installed.
