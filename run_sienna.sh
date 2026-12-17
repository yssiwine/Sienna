#!/bin/sh
# Start Sienna on Linux or macOS. The first start creates .venv and installs the packages.
cd "$(dirname "$0")" || exit 1
if [ ! -x .venv/bin/python ]; then
  python3 -m venv .venv || exit 1
  .venv/bin/python -m pip install --upgrade pip
  NEED=1
fi
if [ -n "$NEED" ] || ! cmp -s requirements.txt .venv/installed-requirements.txt; then
  .venv/bin/python -m pip install -r requirements.txt && cp requirements.txt .venv/installed-requirements.txt || exit 1
fi
exec .venv/bin/python -m sienna "$@"
