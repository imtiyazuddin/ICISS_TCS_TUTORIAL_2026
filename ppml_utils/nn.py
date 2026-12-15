"""Plaintext models shared by 00_reference and the inference notebooks (NumPy only, no PyTorch).

* 64-32-10 MLP on Digits with a square or ReLU activation (L4).
* CryptoNets-style CNN on MNIST (L5): conv 5x5 stride 2 (5 channels, padding 1) -> x^2 ->
  dense 845->100 -> x^2 -> dense 100->10. The convolution is also exported as an 845 x 784 matrix,
  which is how both the FHE and the MPC notebooks evaluate it.
"""
import numpy as np


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-z))


def _adam(params, grads, state, lr, t, b1=0.9, b2=0.999, eps=1e-8):
    m, v = state
    for i, (p, g) in enumerate(zip(params, grads)):
        m[i] = b1 * m[i] + (1 - b1) * g
        v[i] = b2 * v[i] + (1 - b2) * g * g
        p -= lr * (m[i] / (1 - b1**t)) / (np.sqrt(v[i] / (1 - b2**t)) + eps)


def _softmax_grad(o, Y):
    o = o - o.max(1, keepdims=True)
    p = np.exp(o)
    p /= p.sum(1, keepdims=True)
    loss = -np.mean(np.log(p[np.arange(len(Y)), Y.argmax(1)] + 1e-12))
    return (p - Y) / len(Y), loss


# ------------------------------------------------------------------ 64-32-10 MLP (Digits)
def mlp_train(X, y, act="square", hidden=32, epochs=200, lr=1e-3, wd=1e-2, batch=32, seed=0):
    """Adam on softmax cross-entropy with L2 weight decay; act in {'square', 'relu'}."""
    rng = np.random.default_rng(seed)
    d, k = X.shape[1], int(y.max()) + 1
    P = [rng.normal(0, np.sqrt(1 / d), (hidden, d)), np.zeros(hidden),
         rng.normal(0, np.sqrt(1 / hidden), (k, hidden)), np.zeros(k)]
    state = ([np.zeros_like(p) for p in P], [np.zeros_like(p) for p in P])
    Y, t = np.eye(k)[y], 0
    for _ in range(epochs):
        idx = rng.permutation(len(X))
        for s in range(0, len(idx), batch):
            bi = idx[s:s + batch]
            x, yy = X[bi], Y[bi]
            W1, b1, W2, b2 = P
            u = x @ W1.T + b1
            a = u * u if act == "square" else np.maximum(u, 0)
            g, _ = _softmax_grad(a @ W2.T + b2, yy)
            ga = g @ W2
            gu = ga * 2 * u if act == "square" else ga * (u > 0)
            t += 1
            _adam(P, [gu.T @ x + wd * W1, gu.sum(0), g.T @ a + wd * W2, g.sum(0)], state, lr, t)
    return dict(W1=P[0], b1=P[1], W2=P[2], b2=P[3])


def mlp_forward(m, X, act="square", return_hidden=False):
    u = X @ m["W1"].T + m["b1"]
    a = u * u if act == "square" else np.maximum(u, 0)
    out = a @ m["W2"].T + m["b2"]
    return (out, u) if return_hidden else out


# ------------------------------------------------------------------ CryptoNets-style CNN (MNIST)
H = W_ = 28
K, STRIDE, PAD, COUT = 5, 2, 1, 5
HO = (H + 2 * PAD - K) // STRIDE + 1                     # 13


def _patch_index():
    """Flat indices into the zero-padded 30x30 image for every (output position, kernel tap)."""
    Hp = H + 2 * PAD
    r = np.arange(HO) * STRIDE
    rows = r[:, None, None, None] + np.arange(K)[None, None, :, None]
    cols = r[None, :, None, None] + np.arange(K)[None, None, None, :]
    return (rows * Hp + cols).reshape(HO * HO, K * K)    # [169, 25]


_IDX = _patch_index()


def _patches(X):
    Xp = np.pad(X.reshape(-1, H, W_), ((0, 0), (PAD, PAD), (PAD, PAD))).reshape(len(X), -1)
    return Xp[:, _IDX]                                    # [batch, 169, 25]


def cnn_init(seed=0):
    rng = np.random.default_rng(seed)
    return dict(conv_w=rng.normal(0, 0.3, (COUT, 1, K, K)), conv_b=np.zeros(COUT),
                W1=rng.normal(0, np.sqrt(1 / 845) * 0.5, (100, 845)), b1=np.zeros(100),
                W2=rng.normal(0, np.sqrt(1 / 100), (10, 100)), b2=np.zeros(10))


def cnn_forward_train(p, X):
    P_ = _patches(X)                                      # [B, 169, 25]
    Wf = p["conv_w"].reshape(COUT, -1)                    # [5, 25]
    a1 = np.einsum("bpk,ck->bcp", P_, Wf) + p["conv_b"][None, :, None]   # [B, 5, 169], channel-major
    a1 = a1.reshape(len(X), -1)                           # [B, 845] in (channel, row, col) order
    s1 = a1 * a1
    a2 = s1 @ p["W1"].T + p["b1"]
    s2 = a2 * a2
    out = s2 @ p["W2"].T + p["b2"]
    return out, (P_, a1, s1, a2, s2)


def cnn_train(X, y, epochs=5, lr=1e-3, wd=1e-4, batch=128, seed=0, clip=5.0, log=print):
    """Adam on softmax cross-entropy, gradients by hand; gradient-norm clipping keeps the squares stable."""
    rng = np.random.default_rng(seed)
    p = cnn_init(seed)
    keys = ["conv_w", "conv_b", "W1", "b1", "W2", "b2"]
    state = ([np.zeros_like(p[k]) for k in keys], [np.zeros_like(p[k]) for k in keys])
    Y, t = np.eye(10)[y], 0
    for ep in range(epochs):
        idx = rng.permutation(len(X))
        losses = []
        for s in range(0, len(idx), batch):
            bi = idx[s:s + batch]
            out, (P_, a1, s1, a2, s2) = cnn_forward_train(p, X[bi])
            g, loss = _softmax_grad(out, Y[bi])
            losses.append(loss)
            gW2, gb2 = g.T @ s2 + wd * p["W2"], g.sum(0)
            ga2 = (g @ p["W2"]) * 2 * a2
            gW1, gb1 = ga2.T @ s1 + wd * p["W1"], ga2.sum(0)
            ga1 = ((ga2 @ p["W1"]) * 2 * a1).reshape(len(bi), COUT, HO * HO)
            gconv = np.einsum("bcp,bpk->ck", ga1, P_).reshape(p["conv_w"].shape) + wd * p["conv_w"]
            gconvb = ga1.sum((0, 2))
            grads = [gconv, gconvb, gW1, gb1, gW2, gb2]
            norm = np.sqrt(sum(float((gg * gg).sum()) for gg in grads))
            if norm > clip:
                grads = [gg * (clip / norm) for gg in grads]
            t += 1
            _adam([p[k] for k in keys], grads, state, lr, t)
        if log:
            log(f"  epoch {ep + 1}/{epochs}: mean loss {np.mean(losses):.4f}")
    return p


def conv2d_as_matrix(weight, Hin=28, Win=28, stride=2, pad=1):
    """Unroll Conv2d(cin, cout, kh, kw) with zero padding into a dense matrix acting on the flattened
    input (cin*H*W) and producing the flattened output in (channel, row, column) order."""
    cout, cin, kh, kw = weight.shape
    Ho = (Hin + 2 * pad - kh) // stride + 1
    Wo = (Win + 2 * pad - kw) // stride + 1
    M = np.zeros((cout * Ho * Wo, cin * Hin * Win))
    for c in range(cout):
        for r in range(Ho):
            for s in range(Wo):
                row = c * Ho * Wo + r * Wo + s
                for ci in range(cin):
                    for i in range(kh):
                        for j in range(kw):
                            rr, ss = r * stride + i - pad, s * stride + j - pad
                            if 0 <= rr < Hin and 0 <= ss < Win:
                                M[row, ci * Hin * Win + rr * Win + ss] += weight[c, ci, i, j]
    return M, (cout, Ho, Wo)


def cnn_as_matrices(p):
    Wc, shape = conv2d_as_matrix(p["conv_w"])
    return dict(Wc=Wc, bc=np.repeat(p["conv_b"], shape[1] * shape[2]), W1=p["W1"], b1=p["b1"],
                W2=p["W2"], b2=p["b2"])


def cnn_forward(m, X, return_acts=False):
    """X: [batch, 784] in [0, 1]. conv (as a matrix) -> square -> fc1 -> square -> fc2."""
    a1 = X @ m["Wc"].T + m["bc"]
    s1 = a1 * a1
    a2 = s1 @ m["W1"].T + m["b1"]
    s2 = a2 * a2
    out = s2 @ m["W2"].T + m["b2"]
    if return_acts:
        return out, dict(conv=a1, square1=s1, fc1=a2, square2=s2, logits=out)
    return out
