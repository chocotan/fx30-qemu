#!/bin/sh
# Host-only build; never runs the helper or accesses camera paths.
set -eu
cd "$(dirname "$0")"
CC=aarch64-linux-gnu-gcc
OUT=fx30-burst-pwrite
FLAGS='-std=c11 -Os -Wall -Wextra -Werror -ffreestanding -fno-builtin -fno-stack-protector -fno-pie -fno-unwind-tables -fno-asynchronous-unwind-tables -nostdlib -nostartfiles -static -no-pie -s -Wl,-e,_start,--build-id=none,-z,max-page-size=4096'
$CC $FLAGS -o "$OUT" fx30-burst-pwrite.c
SIZE=$(wc -c < "$OUT")
[ "$SIZE" -le 16384 ] || { echo "helper exceeds 16 KiB" >&2; exit 1; }
aarch64-linux-gnu-readelf -h "$OUT" | grep -q 'Machine:.*AArch64'
if aarch64-linux-gnu-readelf -l "$OUT" | grep -Eq 'INTERP|DYNAMIC'; then
    echo 'helper unexpectedly requires a loader' >&2
    exit 1
fi
if aarch64-linux-gnu-readelf -Ws "$OUT" | grep -q ' UND '; then
    echo 'helper has undefined symbols' >&2
    exit 1
fi
{
    echo "artifact: $OUT"
    $CC --version | grep -m 1 .
    echo "command: $CC $FLAGS -o $OUT fx30-burst-pwrite.c"
    echo "bytes: $SIZE"
    sha256sum "$OUT"
} > BUILD.txt
cat BUILD.txt
