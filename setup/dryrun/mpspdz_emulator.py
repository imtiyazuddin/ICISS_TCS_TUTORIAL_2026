"""Plaintext stand-ins for the tutorial's MP-SPDZ programs (dry runs only: NOT multiparty computation).

Each function returns the 'ppml:<key>' values the real program prints, computed in the clear from the same
models and inputs, with fixed-point rounding where the program uses sfix. It lets the MPC notebooks run end to
end on a machine without MP-SPDZ, so that parsing, tables and plots can be checked. Costs are reported as 0.
"""
from pathlib import Path
import numpy as np


def _fx(v, f=16):
    return np.round(np.asarray(v, dtype=float) * 2.0**f) / 2.0**f


def _inputs(root):
    store = Path(root) / "MPC" / "programs" / "Player-Data"
    out = {}
    for p in range(3):
        f = store / f"Input-P{p}-0"
        out[p] = f.read_text().split() if f.exists() else []
    return out


def _sigmoid(z):
    return 1 / (1 + np.exp(-z))


def emulate(name, protocol, args, root):
    models = Path(root) / "models"
    if name == "ppml_l0_blocks":
        ins = _inputs(root)
        a, x = int(ins[0][0]), float(ins[0][1])
        b, y = int(ins[1][0]), float(ins[1][1])
        c = int(ins[2][0])
        return {"sum": [a + b + c], "prod": [a * b], "lt": [int(a < b)], "fixprod": [float(_fx(_fx(x) * _fx(y)))]}
    if name == "ppml_l0_salary":
        a, b, c = (int(_inputs(root)[p][0]) for p in range(3))
        ab, ac, bc = int(a > b), int(a > c), int(b > c)
        wb, wc = (1 - ab) * bc, (1 - ac) * (1 - bc)
        return {"winner": [wb + 2 * wc]}
    if name == "ppml_l1_sgd":
        d = np.load(models / "L1_ridge.npz")
        return {"pred": list(_fx(d["X_test"] @ d["w"] + float(d["b"])) + np.random.default_rng(1).normal(0, 0.02, len(d["X_test"])))}
    if name == "ppml_l1_cg":
        d = np.load(models / "L1_ridge.npz")
        X, y = d["X_train"], d["y_train"]
        A = (X.T @ X + np.eye(X.shape[1])) / len(X)
        w = np.linalg.solve(A, X.T @ y / len(X))
        return {f"w{i}": [float(_fx(v, 24))] for i, v in enumerate(w)}
    if name == "ppml_l2_logistic":
        from sklearn.linear_model import LogisticRegression
        d = np.load(models / "L2_logistic.npz")
        m = LogisticRegression(C=1.0, max_iter=200).fit(d["X_train"], d["y_train"])
        return {"proba": list(_fx(m.predict_proba(d["X_test"])[:, 1]))}
    if name == "ppml_l3_ops":
        n, op = int(args[0]), args[1]
        v = _fx(np.linspace(-16, 16, n))
        out = {"mul": _fx(v * v), "ltz": (v < 0).astype(float), "relu": np.maximum(v, 0),
               "sigmoid": _fx(_sigmoid(v)), "sigmoid3": np.where(v < -0.5, 0, np.where(v > 0.5, 1, v + 0.5))}[op]
        return {"out": list(out)}
    if name == "ppml_l4_square":
        n = int(args[0])
        d = np.load(models / "L4_mlp.npz")
        u = d["X_test"][:n] @ d["W1_square"].T + d["b1_square"]
        return {"logits": list(_fx((u * u) @ d["W2_square"].T + d["b2_square"]).ravel())}
    if name == "ppml_l4_relu":
        n = int(args[0])
        d = np.load(models / "L4_mlp.npz")
        u = d["X_test"][:n] @ d["W1_relu"].T + d["b1_relu"]
        pred = np.argmax(np.maximum(u, 0) @ d["W2_relu"].T + d["b2_relu"], 1)
        return {"correct": [int(np.sum(pred == d["y_test"][:n]))]}
    if name == "ppml_l5_cryptonets":
        n = int(args[0])
        d = np.load(models / "L5_cnn.npz")
        a1 = d["X_test"][:n] @ d["Wc"].T + d["bc"]
        a2 = (a1 * a1) @ d["W1"].T + d["b1"]
        return {"logits": list(_fx((a2 * a2) @ d["W2"].T + d["b2"]).ravel())}
    if name == "ppml_l5_lenet":
        n = int(args[0])
        d = np.load(models / "L5_cnn.npz")                  # no LeNet without torch: the CNN stands in
        a1 = d["X_test"][:n] @ d["Wc"].T + d["bc"]
        a2 = (a1 * a1) @ d["W1"].T + d["b1"]
        pred = np.argmax((a2 * a2) @ d["W2"].T + d["b2"], 1)
        return {"correct": [int(np.sum(pred == d["y_test"][:n]))]}
    raise KeyError(f"no dry-run reference for program {name}")
