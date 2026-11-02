#!/usr/bin/env bash
# Build the guest-side diagnostics that run inside the camera root filesystem.
# Requires the aarch64 cross toolchain (aarch64-linux-gnu-gcc).
set -euo pipefail
here="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cc="${CROSS_CC:-aarch64-linux-gnu-gcc}"
command -v "$cc" >/dev/null || { echo "Missing $cc (install gcc-aarch64-linux-gnu)" >&2; exit 2; }
out="$here/runtime/analysis/tap"
mkdir -p "$out"
"$cc" -shared -fPIC -O2 -march=armv8-a -fno-stack-protector -D_FORTIFY_SOURCE=0 \
  -o "$out/fx30_ipc_tap.so" "$here/guest/fx30_ipc_tap.c" -ldl
# The camera userland is glibc 2.25: refuse a build that needs newer symbols.
if readelf -V "$out/fx30_ipc_tap.so" | grep -q 'Name: GLIBC_2\.\(2[6-9]\|[3-9][0-9]\)'; then
  echo 'guest IPC tap requires a newer glibc than the camera provides' >&2; exit 1
fi
printf 'built %s (%s bytes)\n' "$out/fx30_ipc_tap.so" "$(stat -c %s "$out/fx30_ipc_tap.so")"
