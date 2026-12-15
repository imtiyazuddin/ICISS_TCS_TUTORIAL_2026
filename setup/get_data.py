#!/usr/bin/env python3
"""Download MNIST (11 MB) for the L5 notebooks and verify its SHA-256 checksum.

    python setup/get_data.py                      # writes data/mnist.npz
    python setup/get_data.py --out /path/to/mnist.npz   # elsewhere; then set MNIST_PATH to that file

The file is the NumPy archive Keras distributes (x_train 60,000 x 28 x 28, y_train, x_test 10,000 x 28 x 28,
y_test). MNIST is made available under the Creative Commons Attribution-Share Alike 3.0 license.
The Diabetes, Breast Cancer and Digits datasets ship with scikit-learn and need no download.
"""
import hashlib
import sys
import urllib.request
from pathlib import Path

URL = "https://storage.googleapis.com/tensorflow/tf-keras-datasets/mnist.npz"
SHA256 = "731c5ac602752760c8e48fbffcf8c3b850d9dc2a2aedcf2cc48468fc17b673d1"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    out = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else \
        Path(__file__).resolve().parents[1] / "data" / "mnist.npz"
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists() and sha256(out) == SHA256:
        print(f"{out} already present and verified")
        return
    print(f"downloading {URL}")
    tmp = out.with_suffix(".part")
    try:
        urllib.request.urlretrieve(URL, tmp)
    except (OSError, ValueError) as exc:                   # URLError is an OSError
        tmp.unlink(missing_ok=True)
        sys.exit(f"Download failed: {getattr(exc, 'reason', exc)}\n"
                 f"Copy mnist.npz (from {URL}) by other means to {out}, or set MNIST_PATH to it;\n"
                 "rerunning this script then verifies its checksum.")
    digest = sha256(tmp)
    if digest != SHA256:
        tmp.unlink()
        sys.exit(f"checksum mismatch ({digest}); the download was not kept")
    tmp.rename(out)
    print(f"saved and verified: {out}")


if __name__ == "__main__":
    main()
