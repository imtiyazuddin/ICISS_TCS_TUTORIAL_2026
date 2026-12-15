"""CKKS helpers shared by the FHE notebooks (OpenFHE Python, tested API surface of OpenFHE 1.6.1).

Every OpenFHE call made here also appears written out in full in at least one notebook (L0_fhe shows
context creation by hand), so the helpers shorten code without hiding the cryptography.
"""
import math
import sys
import numpy as np

try:
    import openfhe as fhe
except ImportError as exc:                                     # pragma: no cover
    if "undefined symbol" in str(exc):
        raise ImportError("openfhe loads another OpenFHE build (listed on LD_LIBRARY_PATH) instead of the libraries "
                          "bundled with the wheel. Run `python setup/install_openfhe.py` in the tutorial's "
                          "environment, which makes the wheel load its own copies first, then restart the kernel "
                          "(see INSTALL.md, Troubleshooting).") from exc
    raise ImportError(f"openfhe is not installed for this Python ({sys.executable}). Start Jupyter from the "
                      "tutorial's virtual environment (source env/bin/activate, then jupyter lab), or install "
                      "OpenFHE into it with `python setup/install_openfhe.py` (see INSTALL.md).") from exc

# HomomorphicEncryption.org security tables for ternary secrets: largest log2(QP) per ring dimension.
HESTD = {
    "HEStd_128_classic": {2**12: 109, 2**13: 218, 2**14: 438, 2**15: 881, 2**16: 1747, 2**17: 3523},
    "HEStd_128_quantum": {2**12: 101, 2**13: 202, 2**14: 411, 2**15: 827, 2**16: 1663, 2**17: 3350},
}

# Depth OpenFHE's EvalChebyshevFunction / EvalLogistic consume, by largest degree in the range.
CHEB_DEPTH = [(5, 4), (13, 5), (27, 6), (59, 7), (119, 8), (247, 9), (495, 10), (1007, 11), (2031, 12)]


def cheb_depth(degree):
    for bound, depth in CHEB_DEPTH:
        if degree <= bound:
            return depth
    raise ValueError(f"degree {degree} is beyond OpenFHE's table")


def ckks_context(depth, scale_bits=50, first_bits=60, batch=0, security="HEStd_128_classic",
                 technique="FLEXIBLEAUTO", features=("PKE", "KEYSWITCH", "LEVELEDSHE"), ring_dim=0,
                 secret="UNIFORM_TERNARY", verbose=True):
    """Create a CKKS context. OpenFHE picks the smallest secure N for log2(QP) unless ring_dim is set."""
    p = fhe.CCParamsCKKSRNS()
    p.SetMultiplicativeDepth(depth)
    p.SetScalingModSize(scale_bits)
    p.SetFirstModSize(first_bits)
    p.SetSecurityLevel(getattr(fhe.SecurityLevel, security))
    p.SetScalingTechnique(getattr(fhe.ScalingTechnique, technique))
    p.SetSecretKeyDist(getattr(fhe.SecretKeyDist, secret))
    if batch:
        p.SetBatchSize(batch)
    if ring_dim:
        p.SetRingDim(ring_dim)
    cc = fhe.GenCryptoContext(p)
    for f in features:
        cc.Enable(getattr(fhe.PKESchemeFeature, f))
    if verbose:
        n = cc.GetRingDimension()
        print(f"CKKS context: N = 2^{int(math.log2(n))} = {n:,}, slots = {batch or n // 2:,}, depth = {depth}, "
              f"log2(Δ) = {scale_bits}, log2(q0) = {first_bits}, log2(Q) ≈ {first_bits + depth * scale_bits}, "
              f"security = {security}")
    return cc


def encrypt(cc, pk, values, level=0):
    return cc.Encrypt(pk, cc.MakeCKKSPackedPlaintext([float(v) for v in values], 1, level))


class DecryptionFailed(RuntimeError):
    """OpenFHE refused to decode: the CKKS error exceeded what the scale can absorb."""


def decrypt(cc, sk, ct, n):
    """Decrypt and return the first n slots as a NumPy array (real parts)."""
    try:
        pt = cc.Decrypt(ct, sk)
    except RuntimeError as exc:
        msg = str(exc)
        if "approximation error" in msg or "decryption failed" in msg.lower():
            raise DecryptionFailed(msg.strip().splitlines()[0]) from exc
        raise
    pt.SetLength(n)
    return np.array(pt.GetRealPackedValue())


def levels_used(ct):
    """Levels consumed so far. FLEXIBLEAUTO rescales lazily, so a ciphertext straight out of a
    multiplication still carries scale degree 2: count that pending rescale."""
    deg = getattr(ct, "GetNoiseScaleDeg", lambda: 1)()
    return ct.GetLevel() + max(0, deg - 1)


def bootstrap_depth(level_budget, secret=None):
    """Levels CKKS bootstrapping consumes. OpenFHE 1.6 moved GetBootstrapDepth from FHECKKSRNS
    to CryptoContext; both spellings are tried so the notebooks run on 1.5.x and 1.6.x."""
    secret = secret or fhe.SecretKeyDist.UNIFORM_TERNARY
    for owner in ("CryptoContext", "FHECKKSRNS"):
        f = getattr(getattr(fhe, owner, None), "GetBootstrapDepth", None)
        if f is not None:
            return int(f(list(level_budget), secret))
    raise RuntimeError("GetBootstrapDepth is not exposed by this openfhe build")


def ct_bytes(N, depth, levels_consumed=0):
    """Size of a fresh two-element RNS ciphertext: (depth - consumed + 1) towers of N 64-bit words."""
    return 2 * (depth - levels_consumed + 1) * N * 8


# ----------------------------------------------------------------------------- packing
def pack_row_major(X, block):
    """Sample s occupies slots [s*block, s*block + d): features of one sample are adjacent."""
    m, d = X.shape
    v = np.zeros(m * block)
    for s, row in enumerate(X):
        v[s * block: s * block + d] = row
    return v


def pack_feature_major(X, lanes, B):
    """Lane f holds feature f of every sample: slot f*B + b is feature f of sample b."""
    m, d = X.shape
    assert m <= B and d <= lanes, (m, B, d, lanes)
    v = np.zeros(lanes * B)
    for f in range(d):
        v[f * B: f * B + m] = X[:, f]
    return v


def unpack_feature_major(v, n_out, B, m):
    v = np.asarray(v)
    return np.stack([v[f * B: f * B + m] for f in range(n_out)], axis=1)


# ----------------------------------------------------------------------------- diagonal method
def diagonal(W, i, n):
    """i-th generalized diagonal of W zero-padded to n x n:  d[j] = W[j, (j + i) mod n]."""
    j = np.arange(n)
    rows, cols = j, (j + i) % n
    d = np.zeros(n)
    ok = (rows < W.shape[0]) & (cols < W.shape[1])
    d[ok] = W[rows[ok], cols[ok]]
    return d


def bsgs_rotations(n, k, stride=1):
    """Rotation indices (in slots) the baby-step giant-step diagonal method needs."""
    baby = [b * stride for b in range(1, k)]
    giant = [g * k * stride for g in range(1, math.ceil(n / k))]
    return sorted(set(baby + giant))


def matvec_bsgs(cc, ct, W, n, k, stride=1, bias=None):
    """Encrypted y = W x + bias, x packed feature-major (n lanes of `stride` samples each).

    y = sum_g rot( sum_b rot(diag_{gk+b}(W), -gk) ⊙ rot(x, b), gk ), rotations in units of `stride`.
    One level (plaintext products), k-1 baby-step and ceil(n/k)-1 giant-step rotations; all-zero
    diagonals are skipped and every plaintext is encoded at the ciphertext's level.
    """
    level = ct.GetLevel()
    baby = [ct] + [cc.EvalRotate(ct, b * stride) for b in range(1, k)]
    out = None
    for g in range(math.ceil(n / k)):
        acc = None
        for b in range(k):
            i = g * k + b
            if i >= n:
                break
            d = diagonal(W, i, n)
            if not d.any():
                continue
            pt = cc.MakeCKKSPackedPlaintext(list(np.repeat(np.roll(d, g * k), stride)), 1, level)
            term = cc.EvalMult(baby[b], pt)
            acc = term if acc is None else cc.EvalAdd(acc, term)
        if acc is None:
            continue
        if g:
            acc = cc.EvalRotate(acc, g * k * stride)
        out = acc if out is None else cc.EvalAdd(out, acc)
    if bias is not None:
        bvec = np.zeros(n)
        bvec[: len(bias)] = bias
        out = cc.EvalAdd(out, cc.MakeCKKSPackedPlaintext(list(np.repeat(bvec, stride)), 1, out.GetLevel()))
    return out


def matvec_bsgs_plain(W, x, n, k):
    """The same algorithm on a cleartext vector: checks the index algebra without encryption."""
    rot = lambda v, r: np.roll(v, -r)
    y = np.zeros(n)
    for g in range(math.ceil(n / k)):
        acc = np.zeros(n)
        for b in range(k):
            i = g * k + b
            if i < n:
                acc += np.roll(diagonal(W, i, n), g * k) * rot(x, b)
        y += rot(acc, g * k)
    return y
