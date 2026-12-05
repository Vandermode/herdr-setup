#!/bin/sh
set -eu
if [ "$(uname -s)" != Darwin ] || [ "$(uname -m)" != arm64 ]; then
  echo "Use a native Terminal on an Apple silicon Mac. This profile pins arm64 releases." >&2
  exit 1
fi
cd "$(dirname "$0")"
exec /usr/bin/python3 scripts/install.py "$@"
