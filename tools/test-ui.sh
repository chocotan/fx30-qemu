#!/usr/bin/env bash
set -euo pipefail
kit="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
src="$kit/guest/ui"
models="$src/device-models"
checks="$(mktemp -d -t fx30-ui-checks.XXXXXXXX)"
trap 'rm -rf -- "$checks"' EXIT
flags=(-O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer -pthread)
cc "${flags[@]}" -DFULL_AUDIO_TEST -DSYSTEM_SOUND_OWNER_LIBRARY \
 "$src/test-fx30-audio.c" "$src/dmm-service.c" "$models/audio-device.c" \
 "$models/audio-capabilities.c" "$models/sound-table.c" "$models/system-sound-owner.c" -o "$checks/audio"
"$checks/audio" "$kit/runtime/analysis/menu-root/cp/SysSound.bin"
cc "${flags[@]}" -DFULL_VEF_TEST "$src/test-fx30-pin-connect.c" "$src/fx30-pin-connect.c" \
 "$models/adf-device.c" "$models/hdmi-pin-device.c" "$models/hdmi-device.c" "$models/pin-registry-core.c" -o "$checks/pin"
"$checks/pin"
cc "${flags[@]}" -DDMM_SERVICE_SELFTEST "$src/dmm-service.c" -o "$checks/dmm"
"$checks/dmm"
cc "${flags[@]}" "$src/test-fx30-gpe.c" "$src/gpe-sprite.c" -o "$checks/gpe"
"$checks/gpe"
cc "${flags[@]}" "$src/test-fx30-osd.c" -o "$checks/osd"
"$checks/osd"
cc "${flags[@]}" -DFX30_DRIVE_MODE_SELFTEST "$src/fx30-drive-mode.c" -o "$checks/drive-mode"
"$checks/drive-mode"
