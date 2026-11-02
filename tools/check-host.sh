#!/usr/bin/env bash
# Report missing host tools needed by prepare/boot (does not install anything).
set -u
missing=0
for tool in python3 debugfs cpio find sha256sum; do
  if command -v "$tool" >/dev/null; then
    printf 'ok      %s\n' "$tool"
  else
    printf 'MISSING %s\n' "$tool"; missing=1
  fi
done
if python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)'; then
  printf 'ok      python>=3.12 (%s)\n' "$(python3 -V 2>&1)"
else
  printf 'MISSING python>=3.12 (%s)\n' "$(python3 -V 2>&1)"; missing=1
fi
here="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
for binary in runtime/sources/qemu-11.1.2/build-sony-ui/qemu-system-aarch64 \
              runtime/sources/qemu-tools/usr/lib/libfdt.so.1 \
              runtime/sources/qemu-tools/usr/bin/dtc; do
  if [[ -x "$here/$binary" || -f "$here/$binary" ]]; then
    printf 'ok      %s\n' "$binary"
  else
    printf 'MISSING %s (run ./build-qemu.sh)\n' "$binary"; missing=1
  fi
done
exit "$missing"
