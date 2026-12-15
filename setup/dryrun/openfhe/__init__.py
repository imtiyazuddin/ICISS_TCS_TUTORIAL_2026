"""
Dry-run stand-in for the subset of openfhe-python (1.6.x API) used by the ICISS 2026 notebooks.

THIS IS NOT CRYPTOGRAPHY. Ciphertexts hold cleartext slot vectors. The module exists so that
the notebooks can be executed end to end on a machine without OpenFHE, to check:
  * slot layouts, rotation directions and rotation-key sets (a missing key raises, as in OpenFHE);
  * multiplicative-depth accounting (exceeding the depth raises, as in OpenFHE);
  * numerical accuracy against the plaintext models, including CKKS-like approximation error
    and the corruption that follows when a slot value overflows the remaining modulus;
  * the divergence of Chebyshev interpolants outside their interval (the polynomial is
    evaluated, not the target function).

Ring-dimension selection, key sizes, bootstrapping depth and all timings are rough
estimates. Real results come only from OpenFHE (see INSTALL.md).
"""
import math
import os
import numpy as np

DRYRUN = True
__version__ = "dryrun-stand-in"


# ----------------------------------------------------------------------------- enums
class _Enum:
    def __init__(self, name, value):
        self.name, self.value = name, value

    def __repr__(self):
        return self.name

    def __eq__(self, other):
        return isinstance(other, _Enum) and other.name == self.name

    def __hash__(self):
        return hash(self.name)


def _enum(cls_name, names):
    cls = type(cls_name, (), {})
    for i, n in enumerate(names):
        setattr(cls, n, _Enum(n, i))
        globals()[n] = getattr(cls, n)          # module-level export, as pybind11 export_values()
    return cls


SecurityLevel = _enum("SecurityLevel", ["HEStd_128_classic", "HEStd_192_classic", "HEStd_256_classic",
                                        "HEStd_128_quantum", "HEStd_192_quantum", "HEStd_256_quantum",
                                        "HEStd_NotSet"])
ScalingTechnique = _enum("ScalingTechnique", ["FIXEDMANUAL", "FIXEDAUTO", "FLEXIBLEAUTO", "FLEXIBLEAUTOEXT",
                                              "COMPOSITESCALINGAUTO", "NORESCALE"])
SecretKeyDist = _enum("SecretKeyDist", ["GAUSSIAN", "UNIFORM_TERNARY", "SPARSE_TERNARY"])
KeySwitchTechnique = _enum("KeySwitchTechnique", ["BV", "HYBRID"])
PKESchemeFeature = _enum("PKESchemeFeature", ["PKE", "KEYSWITCH", "PRE", "LEVELEDSHE", "ADVANCEDSHE",
                                              "MULTIPARTY", "FHE", "SCHEMESWITCH"])
DecryptionNoiseMode = _enum("DecryptionNoiseMode", ["FIXED_NOISE_DECRYPT", "NOISE_FLOODING_DECRYPT"])
ExecutionMode = _enum("ExecutionMode", ["EXEC_EVALUATION", "EXEC_NOISE_ESTIMATION"])
BINFHE_PARAMSET = _enum("BINFHE_PARAMSET", ["TOY", "MEDIUM", "STD128", "STD192", "STD256", "STD128_LMKCDEY"])
SerType = _enum("SerType", ["BINARY", "JSON"])

# HomomorphicEncryption.org tables (log2 QP limits, ternary secrets), as used by OpenFHE.
_HESTD = {
    "HEStd_128_classic": {2**10: 27, 2**11: 54, 2**12: 109, 2**13: 218, 2**14: 438, 2**15: 881, 2**16: 1747, 2**17: 3523},
    "HEStd_128_quantum": {2**10: 25, 2**11: 51, 2**12: 101, 2**13: 202, 2**14: 411, 2**15: 827, 2**16: 1663, 2**17: 3350},
    "HEStd_192_classic": {2**10: 19, 2**11: 37, 2**12: 75, 2**13: 152, 2**14: 305, 2**15: 611, 2**16: 1228, 2**17: 2468},
    "HEStd_256_classic": {2**10: 14, 2**11: 29, 2**12: 58, 2**13: 118, 2**14: 237, 2**15: 476, 2**16: 956, 2**17: 1921},
}


def get_native_int():
    return 64


# ----------------------------------------------------------------------------- parameters
class CCParamsCKKSRNS:
    def __init__(self):
        self.depth, self.scale_bits, self.first_bits = 1, 50, 60
        self.batch, self.ring_dim = 0, 0
        self.security = SecurityLevel.HEStd_128_classic
        self.technique = ScalingTechnique.FLEXIBLEAUTO
        self.secret = SecretKeyDist.UNIFORM_TERNARY
        self.ks = KeySwitchTechnique.HYBRID
        self.dnum = 0
        self.noise_mode = DecryptionNoiseMode.FIXED_NOISE_DECRYPT
        self.exec_mode = ExecutionMode.EXEC_EVALUATION
        self.noise_estimate = 0.0

    def SetMultiplicativeDepth(self, d): self.depth = int(d)
    def GetMultiplicativeDepth(self): return self.depth
    def SetScalingModSize(self, b): self.scale_bits = int(b)
    def GetScalingModSize(self): return self.scale_bits
    def SetFirstModSize(self, b): self.first_bits = int(b)
    def SetBatchSize(self, b): self.batch = int(b)
    def GetBatchSize(self): return self.batch
    def SetRingDim(self, n): self.ring_dim = int(n)
    def SetSecurityLevel(self, s): self.security = s
    def SetScalingTechnique(self, t): self.technique = t
    def SetSecretKeyDist(self, s): self.secret = s
    def SetKeySwitchTechnique(self, k): self.ks = k
    def SetNumLargeDigits(self, n): self.dnum = int(n)
    def SetDecryptionNoiseMode(self, m): self.noise_mode = m
    def SetExecutionMode(self, m): self.exec_mode = m
    def SetNoiseEstimate(self, e): self.noise_estimate = float(e)
    def SetDesiredPrecision(self, p): self.desired_precision = p
    def SetStatisticalSecurity(self, s): self.statistical_security = s
    def SetNumAdversarialQueries(self, q): self.num_queries = q
    def SetStandardDeviation(self, s): pass


class SchSwchParams:
    def __init__(self):
        self.sec_ckks = SecurityLevel.HEStd_128_classic
        self.sec_fhew = BINFHE_PARAMSET.STD128
        self.num_slots, self.num_values, self.logq = 0, 0, 25

    def SetSecurityLevelCKKS(self, s): self.sec_ckks = s
    def SetSecurityLevelFHEW(self, s): self.sec_fhew = s
    def SetCtxtModSizeFHEWLargePrec(self, b): self.logq = int(b)
    def SetNumSlotsCKKS(self, n): self.num_slots = int(n)
    def SetNumValues(self, n): self.num_values = int(n)
    def SetComputeArgmin(self, b): pass
    def SetUseAltArgmin(self, b): pass


# ----------------------------------------------------------------------------- objects
class KeyPair:
    def __init__(self, cc):
        self.publicKey = ("pk", id(cc))
        self.secretKey = ("sk", id(cc))

    def good(self):
        return True


class Plaintext:
    def __init__(self, values, level, cc):
        self._v = np.asarray(values, dtype=float)
        self._level = level
        self._cc = cc
        self._len = len(self._v)
        self._logerr = None

    def SetLength(self, n): self._len = int(n)
    def GetLength(self): return self._len
    def GetRealPackedValue(self): return list(self._v[: self._len])
    def GetCKKSPackedValue(self): return [complex(x) for x in self._v[: self._len]]
    def GetLevel(self): return self._level
    def GetLogPrecision(self): return float(self._cc.scale_bits - 7)
    def GetLogError(self): return float(self._logerr if self._logerr is not None else -(self._cc.scale_bits - 7))

    def __repr__(self):
        return "(" + ", ".join(f"{x:.6f}" for x in self._v[: min(self._len, 8)]) + ", ... )"


class Ciphertext:
    def __init__(self, v, level, cc, deg=1):
        self.v = np.asarray(v, dtype=float)
        self.level = int(level)
        self.cc = cc
        self.deg = deg

    def GetLevel(self): return self.level
    def GetNoiseScaleDeg(self): return self.deg
    def SetLevel(self, l): self.level = int(l)
    def Clone(self): return Ciphertext(self.v.copy(), self.level, self.cc, self.deg)

    def __add__(self, o): return self.cc.EvalAdd(self, o)
    def __sub__(self, o): return self.cc.EvalSub(self, o)
    def __mul__(self, o): return self.cc.EvalMult(self, o)


class BinFHEContext:
    def __init__(self, paramset):
        self.paramset = paramset

    def GetBeta(self): return 128
    def Getn(self): return 1305 if self.paramset == BINFHE_PARAMSET.STD128 else 32
    def GetMaxPlaintextSpace(self): return 2 ** 20


# ----------------------------------------------------------------------------- context
def _cheb_depth(degree):
    """Depth OpenFHE spends in EvalChebyshevSeries for a given degree (general interval)."""
    for bound, depth in ((5, 4), (13, 5), (27, 6), (59, 7), (119, 8), (247, 9), (495, 10), (1007, 11), (2031, 12)):
        if degree <= bound:
            return depth
    raise ValueError("degree too large")


def _cheb_coeffs(func, a, b, degree):
    n = degree + 1
    k = np.arange(n)
    nodes = np.cos(np.pi * (k + 0.5) / n)
    fx = np.array([func(float((b - a) / 2 * t + (a + b) / 2)) for t in nodes])
    coeffs = np.array([2.0 / n * np.sum(fx * np.cos(j * np.pi * (k + 0.5) / n)) for j in range(n)])
    coeffs[0] /= 2.0
    return coeffs


def _cheb_eval(coeffs, x, a, b):
    y = (2.0 * x - (a + b)) / (b - a)
    t0, t1 = np.ones_like(y), y
    out = coeffs[0] * t0 + (coeffs[1] * t1 if len(coeffs) > 1 else 0.0)
    for c in coeffs[2:]:
        t0, t1 = t1, 2.0 * y * t1 - t0
        out = out + c * t1
    return out


class CryptoContext:
    def __init__(self, p: CCParamsCKKSRNS):
        self.depth = p.depth
        self.scale_bits = p.scale_bits
        self.first_bits = p.first_bits
        self.technique = p.technique
        self.secret = p.secret
        self.security = p.security
        self.noise_mode = p.noise_mode
        self.features = set()
        self.rot_keys = set()
        self.has_mult_key = False
        self.boot = None
        self.sch = None
        self.rng = np.random.default_rng(1234)
        extra = 1 if p.technique == ScalingTechnique.FLEXIBLEAUTOEXT else 0
        self.log2Q = self.first_bits + (self.depth + extra) * self.scale_bits
        dnum = p.dnum or (3 if self.depth > 3 else 2)
        digit = math.ceil(self.log2Q / dnum)
        self.log2P = 60 * math.ceil(digit / 60) if p.ks == KeySwitchTechnique.HYBRID else 0
        if p.security == SecurityLevel.HEStd_NotSet:
            if not p.ring_dim:
                raise ValueError("HEStd_NotSet requires SetRingDim")
            self.N = p.ring_dim
        else:
            table = _HESTD[p.security.name]
            need = self.log2Q + self.log2P
            cands = [n for n in sorted(table) if table[n] >= need]
            if not cands:
                raise RuntimeError(f"log2(QP)={need} exceeds the security tables")
            self.N = max(cands[0], p.ring_dim or 0)
            if p.ring_dim and p.ring_dim < cands[0]:
                raise RuntimeError("ring dimension too small for the requested security level")
        self.batch = p.batch or self.N // 2
        if self.batch > self.N // 2:
            raise ValueError("batch size exceeds N/2")

    # ---- descriptors
    def GetRingDimension(self): return self.N
    def GetCyclotomicOrder(self): return 2 * self.N
    def GetBatchSize(self): return self.batch
    def Enable(self, f): self.features.add(f.name if isinstance(f, _Enum) else str(f))

    # ---- keys
    def KeyGen(self): return KeyPair(self)
    def EvalMultKeyGen(self, sk): self.has_mult_key = True
    def EvalRotateKeyGen(self, sk, idx, pk=None):
        for i in idx:
            self.rot_keys.add(int(i) % self.batch)
    def EvalSumKeyGen(self, sk, pk=None):
        k = 1
        while k < self.batch:
            self.rot_keys.add(k)
            k *= 2

    def ClearEvalMultKeys(self): self.has_mult_key = False

    # ---- encoding / encryption
    def MakeCKKSPackedPlaintext(self, values, scaleDeg=1, level=0, params=None, slots=0):
        v = np.zeros(self.batch)
        vals = np.asarray([complex(x).real for x in values], dtype=float)
        if len(vals) > self.batch:
            raise ValueError(f"vector of length {len(vals)} exceeds the batch size {self.batch}")
        v[: len(vals)] = vals
        if self.batch > len(vals) and len(vals) > 0 and self.batch % len(vals) == 0 and len(vals) & (len(vals) - 1) == 0:
            pass  # OpenFHE zero-pads; no replication for full batch
        return Plaintext(v, int(level), self)

    def Encrypt(self, key, pt: Plaintext):
        noise = self.rng.normal(0, 2.0 ** -(self.scale_bits - 6), self.batch)
        return Ciphertext(pt._v + noise, pt._level, self)

    def Decrypt(self, a, b):
        ct = a if isinstance(a, Ciphertext) else b
        vmax = np.max(np.abs(ct.v)) if ct.v.size else 0.0
        remaining = max(0, self.depth - ct.level)          # primes left above q0
        headroom = 2.0 ** (self.first_bits + self.scale_bits * remaining - self.scale_bits - 1)
        v = ct.v.copy()
        if vmax >= headroom:
            # A value this large wraps modulo q0: every slot is corrupted and OpenFHE's decoder refuses.
            raise RuntimeError("The decryption failed because the approximation error is too high. "
                               "Check the parameters.")
        pt = Plaintext(v, ct.level, self)
        pt._logerr = -(self.scale_bits - 7)
        return pt

    # ---- arithmetic
    def _lvl(self, *cts):
        return max(c.level for c in cts if isinstance(c, Ciphertext))

    def _check(self, lvl):
        if lvl > self.depth:
            raise RuntimeError(f"dry-run: multiplicative depth {self.depth} exhausted (level {lvl})")

    def _val(self, o):
        if isinstance(o, Ciphertext):
            return o.v
        if isinstance(o, Plaintext):
            return o._v
        return float(o)

    def EvalAdd(self, a, b):
        return Ciphertext(self._val(a) + self._val(b), self._lvl(a, b), self, getattr(a, "deg", 1))

    def EvalAddInPlace(self, a, b):
        a.v = a.v + self._val(b)
        a.level = self._lvl(a, b)

    def EvalSub(self, a, b):
        return Ciphertext(self._val(a) - self._val(b), self._lvl(a, b), self)

    def EvalNegate(self, a):
        return Ciphertext(-a.v, a.level, self)

    def _mult_level(self, a, b):
        lvl = self._lvl(a, b)
        if self.technique == ScalingTechnique.FIXEDMANUAL:
            if isinstance(a, Ciphertext) and a.deg > 1 or isinstance(b, Ciphertext) and b.deg > 1:
                raise RuntimeError("dry-run: FIXEDMANUAL requires Rescale before the next multiplication")
            return lvl, 2
        lvl += 1
        self._check(lvl)
        return lvl, 1

    def EvalMult(self, a, b):
        if isinstance(a, Ciphertext) and isinstance(b, Ciphertext) and not self.has_mult_key:
            raise RuntimeError("dry-run: EvalMultKeyGen was not called")
        lvl, deg = self._mult_level(a, b)
        v = self._val(a) * self._val(b)
        v = v + self.rng.normal(0, 2.0 ** -(self.scale_bits - 5), self.batch)
        return Ciphertext(v, lvl, self, deg)

    def EvalSquare(self, a):
        return self.EvalMult(a, a)

    def Rescale(self, a):
        if self.technique != ScalingTechnique.FIXEDMANUAL:
            return a.Clone()
        lvl = a.level + 1
        self._check(lvl)
        return Ciphertext(a.v.copy(), lvl, self, 1)

    def ModReduce(self, a):
        return self.Rescale(a)

    def LevelReduce(self, a, evalKey=None, levels=1):
        lvl = a.level + levels
        self._check(lvl)
        return Ciphertext(a.v.copy(), lvl, self, a.deg)

    def EvalRotate(self, a, k):
        kk = int(k) % self.batch
        if kk != 0 and kk not in self.rot_keys:
            raise RuntimeError(f"dry-run: EvalKey for index {int(k)} is not found")
        v = np.roll(a.v, -int(k)) + self.rng.normal(0, 2.0 ** -(self.scale_bits - 4), self.batch)
        return Ciphertext(v, a.level, self, a.deg)

    def EvalAtIndex(self, a, k):
        return self.EvalRotate(a, k)

    def EvalSum(self, a, batchSize):
        out = a
        k = 1
        while k < batchSize:
            out = self.EvalAdd(out, self.EvalRotate(out, k))
            k *= 2
        return out

    def EvalInnerProduct(self, a, b, batchSize):
        return self.EvalSum(self.EvalMult(a, b), batchSize)

    def EvalLinearWSum(self, cts, weights):
        acc = None
        for c, w in zip(cts, weights):
            t = self.EvalMult(c, float(w))
            acc = t if acc is None else self.EvalAdd(acc, t)
        return acc

    # ---- function evaluation
    def EvalChebyshevCoefficients(self, func, a, b, degree):
        return list(_cheb_coeffs(func, a, b, degree))

    def EvalChebyshevFunction(self, func, ct, a, b, degree):
        c = _cheb_coeffs(func, a, b, degree)
        lvl = ct.level + _cheb_depth(degree)
        self._check(lvl)
        v = _cheb_eval(c, ct.v, a, b) + self.rng.normal(0, 2.0 ** -(self.scale_bits - 8), self.batch)
        return Ciphertext(v, lvl, self)

    def EvalChebyshevSeries(self, ct, coeffs, a, b):
        degree = len(coeffs) - 1
        lvl = ct.level + _cheb_depth(degree)
        self._check(lvl)
        return Ciphertext(_cheb_eval(np.asarray(coeffs), ct.v, a, b), lvl, self)

    def EvalLogistic(self, ct, a, b, degree):
        return self.EvalChebyshevFunction(lambda x: 1.0 / (1.0 + math.exp(-x)), ct, a, b, degree)

    # ---- bootstrapping
    def EvalBootstrapSetup(self, levelBudget=(5, 4), dim1=(0, 0), slots=0, correctionFactor=0, precompute=True):
        if "FHE" not in self.features:
            raise RuntimeError("dry-run: enable FHE before EvalBootstrapSetup")
        self.boot = {"budget": list(levelBudget), "slots": slots or self.batch}

    def EvalBootstrapKeyGen(self, sk, slots):
        k = 1
        while k < self.N // 2:
            self.rot_keys.add(k % self.batch)
            k *= 2

    def EvalBootstrap(self, ct, numIterations=1, precision=0):
        if self.boot is None:
            raise RuntimeError("dry-run: EvalBootstrapSetup was not called")
        bdepth = CryptoContext.GetBootstrapDepth(self.boot["budget"], self.secret)
        if np.max(np.abs(ct.v)) > 64:
            raise RuntimeError("dry-run: bootstrapping input magnitude too large for EvalMod")
        v = ct.v + self.rng.normal(0, 2.0 ** -20 * max(1.0, float(np.max(np.abs(ct.v)))), self.batch)
        return Ciphertext(v, bdepth, self)

    # ---- scheme switching (CKKS -> FHEW comparison)
    def EvalSchemeSwitchingSetup(self, params: SchSwchParams):
        if "SCHEMESWITCH" not in self.features:
            raise RuntimeError("dry-run: enable SCHEMESWITCH first")
        self.sch = params
        self._bincc = BinFHEContext(params.sec_fhew)
        return ("fhew-sk",)

    def GetBinCCForSchemeSwitch(self):
        return self._bincc

    def EvalSchemeSwitchingKeyGen(self, keys, skFHEW):
        self.sch_keys = True

    def EvalCompareSwitchPrecompute(self, pLWE, scaleSign=1.0, unit=False):
        self.sch_p = (pLWE, scaleSign)

    def EvalCompareSchemeSwitching(self, c1, c2, numCtxts=0, numSlots=0, pLWE=0, scaleSign=1.0, unit=False):
        n = numCtxts or self.batch
        out = np.zeros(self.batch)
        out[:n] = (c1.v[:n] < c2.v[:n]).astype(float)
        return Ciphertext(out, self.depth - 1, self)

    @staticmethod
    def GetBootstrapDepth(levelBudget, secretKeyDist=SecretKeyDist.UNIFORM_TERNARY):
        approx_mod = 9 if secretKeyDist == SecretKeyDist.UNIFORM_TERNARY else 8
        return approx_mod + int(levelBudget[0]) + int(levelBudget[1])

    # ---- serialization (key-size estimates only)
    def SerializeEvalMultKey(self, filename, sertype, *args):
        _write_dummy(filename, self._ks_key_bytes())
        return True

    def SerializeEvalAutomorphismKey(self, filename, sertype, *args):
        _write_dummy(filename, self._ks_key_bytes() * max(1, len(self.rot_keys)))
        return True

    def _ks_key_bytes(self):
        towers = (self.log2Q + self.log2P) // 55 + 1
        return 2 * 3 * towers * self.N * 8


# ---- feature checks, as OpenFHE 1.6.1 makes them (src/pke/lib/schemebase/base-scheme.cpp and base-scheme.h):
# an operation whose feature was not passed to Enable() raises the same RuntimeError as the real library.
# PPML_FEATURE_AUDIT=<file> logs each violation to that file and carries on instead (to list them all in one run).
_LEVELED, _ADVANCED = ("LEVELEDSHE", "KEYSWITCH"), ("ADVANCEDSHE", "LEVELEDSHE", "KEYSWITCH")
_REQUIRES = {
    "KeyGen": ("PKE",), "Encrypt": ("PKE",), "Decrypt": ("PKE",),
    "EvalMultKeyGen": _LEVELED, "EvalRotateKeyGen": _LEVELED, "EvalRotate": _LEVELED, "EvalAtIndex": _LEVELED,
    "EvalMult": _LEVELED, "EvalSquare": ("LEVELEDSHE",), "EvalAdd": ("LEVELEDSHE",), "EvalAddInPlace": ("LEVELEDSHE",),
    "EvalSub": ("LEVELEDSHE",), "EvalNegate": ("LEVELEDSHE",), "Rescale": ("LEVELEDSHE",),
    "ModReduce": ("LEVELEDSHE",), "LevelReduce": ("LEVELEDSHE",),
    "EvalSumKeyGen": _ADVANCED, "EvalSum": _ADVANCED, "EvalInnerProduct": _ADVANCED, "EvalLinearWSum": _ADVANCED,
    "EvalChebyshevSeries": _ADVANCED, "EvalChebyshevFunction": _ADVANCED, "EvalLogistic": _ADVANCED,
    "EvalBootstrapSetup": ("FHE",), "EvalBootstrapKeyGen": ("FHE",), "EvalBootstrap": ("FHE",),
    "EvalSchemeSwitchingSetup": ("SCHEMESWITCH",), "EvalSchemeSwitchingKeyGen": ("SCHEMESWITCH",),
    "EvalCompareSwitchPrecompute": ("SCHEMESWITCH",), "EvalCompareSchemeSwitching": ("SCHEMESWITCH",),
}
_VERIFY = {"PKE": "VerifyPKEEnabled", "KEYSWITCH": "VerifyKeySwitchEnabled", "LEVELEDSHE": "VerifyLeveledSHEEnabled",
           "ADVANCEDSHE": "VerifyAdvancedSHEEnabled", "FHE": "VerifyFHEEnabled",
           "SCHEMESWITCH": "VerifySchemeSwitchEnabled"}
_REPORTED_AS = {"EvalLogistic": "EvalChebyshevSeries", "EvalChebyshevFunction": "EvalChebyshevSeries",
                "EvalRotate": "EvalAtIndex", "EvalRotateKeyGen": "EvalAtIndexKeyGen"}


def _guarded(method, op, needs):
    def check(self, *args, **kwargs):
        for feat in needs:
            if feat not in self.features:
                msg = (f"{_VERIFY[feat]}(): {op} operation has not been enabled. Enable({feat}) must be called "
                       "to enable it. [dry-run stand-in, same check as OpenFHE]")
                audit = os.environ.get("PPML_FEATURE_AUDIT")
                if not audit:
                    raise RuntimeError(msg)
                import traceback
                caller = next((f for f in reversed(traceback.extract_stack()[:-1])
                               if "dryrun" not in f.filename), None)
                where = f"{caller.filename}:{caller.lineno}: {caller.line}" if caller else "?"
                with open(audit, "a") as fh:
                    fh.write(f"{method.__name__} needs {feat} | enabled {sorted(self.features)} | {where}\n")
        return method(self, *args, **kwargs)
    check.__name__, check.__doc__ = method.__name__, method.__doc__
    return check


for _name, _needs in _REQUIRES.items():
    if hasattr(CryptoContext, _name):
        setattr(CryptoContext, _name, _guarded(getattr(CryptoContext, _name), _REPORTED_AS.get(_name, _name), _needs))


def _write_dummy(filename, nbytes):
    with open(filename, "wb") as f:
        f.truncate(int(nbytes))


def GenCryptoContext(params):
    if isinstance(params, CCParamsCKKSRNS):
        return CryptoContext(params)
    raise NotImplementedError("dry-run supports CKKS contexts only")


def Serialize(obj, sertype=None):
    if isinstance(obj, Ciphertext):
        towers = (obj.cc.depth - obj.level) + 1
        return b"\0" * (2 * towers * obj.cc.N * 8)
    raise NotImplementedError


def ClearEvalMultKeys():
    pass
