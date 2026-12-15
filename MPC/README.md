# Session 2 · MPC lane (MP-SPDZ)

Run `00_reference.ipynb` (root folder) once before these notebooks. All parties run on the local machine as
separate processes that talk over TLS on localhost; MP-SPDZ reports the time, the data sent and the number of
communication rounds of every run, and the notebooks print those numbers in the layout of the slides' results
tables.

| Notebook | Slides | What runs | Protocols | Time on a laptop |
|---|---|---|---|---|
| `L0_mpc` | *Secret sharing in one slide*, *Whose salary is the largest?*, *Compare on shares, reveal only the winner*, *Shares, products and comparisons* | sharing schemes, Beaver products and fixed point in Python; the same operations and the three-salary program in MP-SPDZ | `ring`, `shamir` | < 1 min |
| `L1_mpc` | *Three data owners train ridge regression* | `ml.SGDLinear`; conjugate gradient on the shared Gram matrix | `ring`, `rep-field` | 1–2 min |
| `L2_mpc` | *Logistic regression under three trust models* | `ml.SGDLogistic`, exact and three-piece sigmoid | `ring`, `mal-rep-ring`, `semi2k` | 2–5 min |
| `L3_mpc` | *Non-linearity is exact, and paid in rounds* | one product, comparison, ReLU, exact and three-piece sigmoid on 1,000 values | `ring` | 1–2 min |
| `L4_mpc` | *The same MLP on shares, with an exact ReLU* | $x^2$ MLP by hand; ReLU MLP via `ml.layers_from_torch` | `ring` | 1–2 min |
| `L5_mpc` | *Deep inference: CryptoNets-style CNN and LeNet* | the FHE lane's CNN on shares; LeNet with ReLU and max-pooling | `ring` (`-Z 3`), `mal-rep-ring` | 3–10 min |

| Protocol | Parties | Adversary | Sharing |
|---|---|---|---|
| `ring` | 3 | semi-honest, honest majority | replicated, $\mathbb Z_{2^{64}}$ |
| `mal-rep-ring` | 3 | malicious, honest majority | replicated with checks, $\mathbb Z_{2^{64}}$ |
| `shamir` | 3 | semi-honest, honest majority | Shamir, prime field |
| `rep-field` | 3 | semi-honest, honest majority | replicated, prime field |
| `semi2k` | 2 | semi-honest, dishonest majority | additive, $\mathbb Z_{2^{64}}$, OT-based triples |

`L4_mpc` (ReLU part) and `L5_mpc` (LeNet part) need PyTorch; without it those parts are skipped and the rest runs.

## The programs

The notebooks write each MP-SPDZ program to `$MPSPDZ_HOME/Programs/Source/` and a copy to `programs/` here, for
reading. To run one by hand, from the MP-SPDZ folder:

```bash
cd tools/mp-spdz                       # or $MPSPDZ_HOME
echo 85 > Player-Data/Input-P0-0; echo 120 > Player-Data/Input-P1-0; echo 97 > Player-Data/Input-P2-0
Scripts/compile-run.py -E ring ppml_l0_salary      # prints ppml:winner 1, then time, data and rounds
```

Programs that load models (`L1`–`L5`) read `models/*.npz` through the environment variable `PPML_ROOT`, which must
point at this tutorial's root folder when compiling by hand: `export PPML_ROOT=/path/to/ICISS_TCS_Tutorial`.

## Exercises

*Your turn* cells: shares held by colluders and the `sfix` range (L0); what the conjugate-gradient program opens
(L1); which protocol survives a dishonest majority (L2); rounds of a comparison (L3); limiting what is revealed (L4);
the cost factor of malicious security (L5).
