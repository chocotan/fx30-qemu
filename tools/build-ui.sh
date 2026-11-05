#!/usr/bin/env bash
set -euo pipefail
kit="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
src="$kit/guest/ui"
out="$kit/runtime/analysis/ui"
root="$kit/runtime/analysis/menu-root"
mkdir -p "$out"
lib="$root/lib"
common=(--target=aarch64-linux-gnu -fuse-ld=lld -nostdlib -O2 -mno-outline-atomics -Wl,--no-undefined -isystem /usr/aarch64-linux-gnu/include)
libraries=("$lib/libc-2.25.so" "$lib/libdl-2.25.so" "$lib/libpthread-2.25.so" "$lib/ld-2.25.so")
files=(menu-observe fx30-pin-connect fx30-input fx30-drive-mode fx30-hdmi-service fx30-startup-service capid-service sa-address-service hdmi-format-service dmm-service gpe-raster gpe-sprite sony-lz77 headless-osd infrabb-registry osdpin-registry dig-level-device dmm-unit-config rm-file-device gui-model-wire gui-model-store)
for device in vdf-device hdmi-device hdmi-pin-device audio-device audio-capabilities sound-table vef-device pinmem-device scalar-device adf-device pin-registry-core pin-connection pin-buffer-owner pin-buffer-guest pin-buffer-wire pin-format cp-sync-resources cp-cold-control cp-background-device; do
 files+=("device-models/$device")
done
args=()
for file in "${files[@]}"; do args+=("$src/$file.c"); done
clang "${common[@]}" -shared -fPIC -DSYSTEM_SOUND_OWNER_LIBRARY "${args[@]}" "$src/device-models/system-sound-owner.c" "${libraries[@]}" -o "$out/menu-observe.so"
for helper in ramfb-viewer seed-date-clock seed-power-on inject-key menu-readmem backup-dump; do
 extra=()
 if [[ "$helper" != ramfb-viewer && "$helper" != menu-readmem ]]; then
  extra=(-Wl,--no-as-needed "$root/usr/lib/libbackup.so" "$root/usr/lib/libosal_uipc.so" "$root/usr/lib/libosal_utm.so" -Wl,--allow-shlib-undefined)
 fi
 clang "${common[@]}" -Wl,-e,_start -Wl,--dynamic-linker=/lib/ld-linux-aarch64.so.1 "$src/$helper.c" "${extra[@]}" "${libraries[@]}" -o "$out/$helper"
done
clang "${common[@]}" -Wl,-e,_start -Wl,--dynamic-linker=/lib/ld-linux-aarch64.so.1 "$src/device-models/system-sound-owner.c" "${libraries[@]}" -o "$out/system-sound-owner"
clang "${common[@]}" -shared -fPIC "$src/file-media-config.c" "${libraries[@]}" -o "$out/file-media-config.so"
printf 'Built FX30 UI core and helpers in %s\n' "$out"
