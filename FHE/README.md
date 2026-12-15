# Session 1 · FHE lane (OpenFHE, CKKS)

Run `00_reference.ipynb` (root folder) once before these notebooks. Each notebook is self-contained and loads only
the models written by `00_reference`.

| Notebook | Slides | What runs | Parameters | Time on a laptop |
|---|---|---|---|---|
| `L0_fhe` | *One bit under LWE*, *This tutorial runs on CKKS*, *What the building-blocks notebook shows* | LWE by hand; CKKS add, multiply, rescale, rotate; precision vs $\Delta$; security tables; decryption leakage | depth 3, $\log_2\Delta=50$, $N=2^{14}$ (`FIXEDMANUAL`) | < 1 min |
| `L1_fhe` | *Encrypted ridge inference at depth 1* | 111 Diabetes samples in one ciphertext; 4 rotation keys; model extraction with $d+1$ queries | depth 1, $N=2^{13}$ | seconds |
| `L2_fhe` | *Logistic inference: probability or label*, *Packing decides what the polynomial sees* | logit (depth 1), probability with `EvalLogistic` (depth 7), label via CKKS → FHEW | $N=2^{13}$, $2^{15}$; label mode **toy** | 1–2 min |
| `L3_fhe` | *Two approximations stack*, *Chebyshev*, *The interval must contain the data*, *Non-smooth functions break the budget* | Taylor vs least squares vs Chebyshev; range audit; `EvalChebyshevFunction`; sign and ReLU | depth 8, $N=2^{15}$ | 1–2 min |
| `L4_fhe` | *Shallow inference with the cheapest activation* | 64–32–10 MLP with $x^2$; baby-step giant-step products, 14 rotation keys | depth 3, $\log_2\Delta=45$, $N=2^{14}$ | < 1 min |
| `L5_fhe` | *A CryptoNets-style CNN at depth 5*, *Bootstrapping…*, *Scale today* | CNN on MNIST (62 rotation keys); bootstrapping (**toy** $N=2^{12}$; optional 128-bit); operation latencies; state of the art | depth 5, $\log_2\Delta=45$, $N=2^{14}$ | 1–3 min |

All contexts use `HEStd_128_classic` except the two toy demonstrations, which print "NOT SECURE" and have a switch
(`SECURE` in `L2_fhe`, `RUN_SECURE` in `L5_fhe`) for 128-bit parameters.

## Exercises

Every notebook has two or three *Your turn* cells: replace `None` with an answer and run the cell; the check prints
✔ or ✘ with a hint, and the solution is folded underneath. Topics: decrypting an LWE ciphertext by hand, rotation
amounts, ring dimension for a given depth (L0); slot positions and rotation keys (L1); samples per ciphertext and
the depth of a degree-59 sigmoid (L2); depth for a wider interval, levels for a sign (L3); baby-step giant-step
rotation counts (L4); slots and levels after bootstrapping (L5).

## OpenFHE calls used, Python and C++

| Purpose | Python (`openfhe`) | C++ (`openfhe.h`) |
|---|---|---|
| parameters | `p = CCParamsCKKSRNS(); p.SetMultiplicativeDepth(3)` | `CCParams<CryptoContextCKKSRNS> p; p.SetMultiplicativeDepth(3);` |
| context | `cc = GenCryptoContext(p); cc.Enable(PKESchemeFeature.PKE)` | `auto cc = GenCryptoContext(p); cc->Enable(PKE);` |
| keys | `k = cc.KeyGen(); cc.EvalMultKeyGen(k.secretKey); cc.EvalRotateKeyGen(k.secretKey, [1, 2])` | `auto k = cc->KeyGen(); cc->EvalMultKeyGen(k.secretKey); cc->EvalRotateKeyGen(k.secretKey, {1, 2});` |
| encode, encrypt | `cc.Encrypt(k.publicKey, cc.MakeCKKSPackedPlaintext(x))` | `cc->Encrypt(k.publicKey, cc->MakeCKKSPackedPlaintext(x));` |
| arithmetic | `cc.EvalAdd`, `cc.EvalMult`, `cc.EvalSquare`, `cc.Rescale` | `cc->EvalAdd`, `cc->EvalMult`, `cc->EvalSquare`, `cc->Rescale` |
| rotation | `cc.EvalRotate(ct, r)` | `cc->EvalRotate(ct, r);` |
| functions | `cc.EvalLogistic(ct, a, b, d)`, `cc.EvalChebyshevFunction(f, ct, a, b, d)` | `cc->EvalLogistic(ct, a, b, d);`, `cc->EvalChebyshevFunction(f, ct, a, b, d);` |
| scheme switching | `cc.EvalSchemeSwitchingSetup(SchSwchParams)`, `cc.EvalCompareSchemeSwitching(c1, c2, n, slots)` | same names on `cc->` |
| bootstrapping | `CryptoContext.GetBootstrapDepth(budget, dist)` (1.6; `FHECKKSRNS` before), `cc.EvalBootstrapSetup(budget)`, `cc.EvalBootstrapKeyGen(sk, slots)`, `cc.EvalBootstrap(ct)` | the same `cc->` calls; `GetBootstrapDepth` as in OpenFHE's C++ bootstrapping example |
| decrypt | `pt = cc.Decrypt(ct, k.secretKey); pt.SetLength(n); pt.GetRealPackedValue()` | `cc->Decrypt(k.secretKey, ct, &pt); pt->SetLength(n); pt->GetRealPackedValue();` |

The helper `ppml_utils/fhe.py` wraps context creation, decryption and the packing and diagonal-method routines;
`L0_fhe` builds a context call by call, so nothing in the helpers is hidden cryptography.
