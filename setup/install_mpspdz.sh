#!/usr/bin/env bash
# Download the MP-SPDZ binary release and prepare it for the MPC notebooks (no sudo needed).
#
#   bash setup/install_mpspdz.sh                 # installs into ICISS_TCS_Tutorial/tools/mp-spdz
#   MPSPDZ_VERSION=0.4.3 bash setup/install_mpspdz.sh
#   MPSPDZ_URL=file:///path/to/mp-spdz-0.4.4.tar.xz bash setup/install_mpspdz.sh   # offline, from a copied archive
#
# The release's binaries are statically linked and run on Linux x86-64 processors with the ADX instructions
# (Intel from 2015, AMD from 2017). Other machines (macOS, ARM) need MP-SPDZ built from source: INSTALL.md,
# "Windows and macOS". Needs curl, tar, xz and openssl (INSTALL.md, step 1).
if [ -z "${BASH_VERSION:-}" ]; then echo "Run it with bash:  bash setup/install_mpspdz.sh" >&2; exit 1; fi
set -euo pipefail

VERSION="${MPSPDZ_VERSION:-0.4.4}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEST="${MPSPDZ_HOME:-$ROOT/tools/mp-spdz}"
URL="${MPSPDZ_URL:-https://github.com/data61/MP-SPDZ/releases/download/v${VERSION}/mp-spdz-${VERSION}.tar.xz}"
SOURCE_DOCS="https://mp-spdz.readthedocs.io/en/latest/readme.html"

if [ -x "$DEST/Scripts/compile-run.py" ] && ls "$DEST"/*-party.x >/dev/null 2>&1; then
  echo "MP-SPDZ already installed in $DEST"
  exit 0
fi

if [ "$(uname -s)" != "Linux" ] || [ "$(uname -m)" != "x86_64" ]; then
  echo "MP-SPDZ's binary release runs on Linux x86-64 only; this is $(uname -s) $(uname -m)." >&2
  echo "Build MP-SPDZ from source instead ($SOURCE_DOCS) and set MPSPDZ_HOME to it." >&2
  exit 1
fi
if ! grep -qw adx /proc/cpuinfo; then
  echo "This processor lacks the ADX instructions that MP-SPDZ's binaries need (Intel before 2015, AMD before 2017)." >&2
  echo "Build MP-SPDZ from source instead ($SOURCE_DOCS) and set MPSPDZ_HOME to it." >&2
  exit 1
fi
missing=""
for tool in curl tar xz openssl c_rehash; do
  command -v "$tool" >/dev/null 2>&1 || missing="$missing $tool"
done
if [ -n "$missing" ]; then
  echo "Missing:$missing. Install the system packages first (INSTALL.md, step 1):" >&2
  echo "  sudo apt install -y curl xz-utils openssl" >&2
  exit 1
fi

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

if [ -f "$DEST/Scripts/tldr.sh" ]; then
  echo "completing the unpacked release in $DEST"            # a previous run stopped after unpacking
elif [ -e "$DEST" ] && [ -n "$(ls -A "$DEST" 2>/dev/null)" ]; then
  echo "$DEST exists, is not empty and holds no MP-SPDZ release; choose a new or empty folder in MPSPDZ_HOME." >&2
  exit 1
else
  echo "downloading $URL"
  if ! curl -fL --retry 3 --progress-bar -o "$TMP/mp-spdz.tar.xz" "$URL"; then
    echo "Download failed. Fetch the release archive from https://github.com/data61/MP-SPDZ/releases" >&2
    echo "and rerun with MPSPDZ_URL=file:///full/path/to/the/archive" >&2
    exit 1
  fi
  mkdir -p "$TMP/x"
  tar -xJf "$TMP/mp-spdz.tar.xz" -C "$TMP/x"
  SRC="$(dirname "$(dirname "$(find "$TMP/x" -path '*/Scripts/tldr.sh' -print -quit)")")"
  mkdir -p "$(dirname "$DEST")"
  rmdir "$DEST" 2>/dev/null || true                           # an empty folder only
  mv "$SRC" "$DEST"
fi

cd "$DEST"
# copy the virtual machines built for this CPU into the top folder
if ! Scripts/tldr.sh >"$TMP/tldr.log" 2>&1; then cat "$TMP/tldr.log" >&2; exit 1; fi
# TLS certificates for up to four local parties
if ! Scripts/setup-ssl.sh 4 >"$TMP/ssl.log" 2>&1; then cat "$TMP/ssl.log" >&2; exit 1; fi
mkdir -p Player-Data Programs/Source

echo "MP-SPDZ $VERSION is ready in $DEST ($(ls ./*-party.x | wc -l) protocol binaries)"
if [ "$DEST" != "$ROOT/tools/mp-spdz" ]; then
  echo "Tell the notebooks where it is:  export MPSPDZ_HOME=$DEST   (before starting Jupyter)"
fi
echo "Next: python setup/check_install.py"
