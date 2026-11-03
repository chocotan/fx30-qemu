"""Expose the existing FX30 continuous-drive row in a derived appFw.so.

The original continuous row owns its icon, text, four speed options and submit
commands. Expose that row and enable only Drive value 1 in the product support
map, together with the original speed parameter's product support bit.
Keep the original validity callbacks and runtime exclusion engine intact.
"""
import argparse
import hashlib
import json
import os
import struct
import tempfile
from pathlib import Path

APPFW_SHA256 = "72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883"
ITEM0_FLAGS = 0x4315D10
ITEM1 = 0x4315D90
ITEM1_FLAGS = ITEM1 + 0x18
SINGLE_VISIBLE = bytes.fromhex("010000010101010101010101")
CONTINUOUS_HIDDEN = bytes.fromhex("010001010001010001010001")
FX30_PRODUCT_COLUMN = 7
VISIBILITY_SUPPORT = ITEM1 + 0x1B + FX30_PRODUCT_COLUMN
CONTINUOUS_ICON = bytes.fromhex("0b11000256090002ffffffff")
SPEED_ROWS = 0x4373280
SPEED_VISIBILITY = [SPEED_ROWS + value * 0x50 + 0x0E + FX30_PRODUCT_COLUMN for value in range(4)]
SPEED_FLAGS = bytes.fromhex("010001000101000101000100")
SPEED_CALLBACKS = (0x1E25684, 0x1E36B28, 0x1E51D88)
SPEED_VALIDITY = (0x1E2564C, 0x1E25614, 0x1E255DC, 0x1E255A4)
PRODUCT_VALUES = 0x37A9630  # This read-only PT_LOAD has file offset equal to VA.
PRODUCT_SUPPORT = PRODUCT_VALUES + 8 + 4
SPEED_PARAMETER = 0x37E0CD0
SPEED_PARAMETER_SUPPORT = SPEED_PARAMETER + 4
PRODUCT_BEFORE = b"".join(struct.pack("<II", value, int(value in (0, 5, 9, 11, 12)))
                          for value in range(17))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def patch_bytes(source, expected_sha256=APPFW_SHA256):
    source = bytes(source)
    if expected_sha256:
        require(hashlib.sha256(source).hexdigest() == expected_sha256, "appFw source identity mismatch")
    require(len(source) >= SPEED_ROWS + 4 * 0x50, "truncated appFw")
    require(source[ITEM0_FLAGS:ITEM0_FLAGS + 12] == SINGLE_VISIBLE, "single-row visibility layout mismatch")
    require(source[ITEM1_FLAGS:ITEM1_FLAGS + 12] == CONTINUOUS_HIDDEN, "continuous-row visibility layout mismatch")
    require(source[ITEM1 + 0x24:ITEM1 + 0x30] == CONTINUOUS_ICON, "continuous icon/description mismatch")
    require(struct.unpack_from("<II", source, ITEM1) == (0x274, 0x021C6A32), "continuous row identity mismatch")
    require(struct.unpack_from("<III", source, ITEM1 + 0x40) == (1, 0x421, 0x16B0),
            "continuous value/parameter/command mismatch")
    require(struct.unpack_from("<Q", source, ITEM1 + 0x38)[0] == 0x1E34708, "continuous visibility callback mismatch")
    require(struct.unpack_from("<QQQ", source, ITEM1 + 0x50) == SPEED_CALLBACKS,
            "continuous speed callbacks mismatch")
    require(struct.unpack_from("<Q", source, ITEM1 + 0x78)[0] == 0x1E2318C,
            "continuous validity callback mismatch")
    require(struct.unpack_from("<IQ", source, ITEM1 + 0x8C) == (4, 0x4383280),
            "continuous speed table mismatch")
    for value in range(4):
        row = SPEED_ROWS + value * 0x50
        require(struct.unpack_from("<I", source, row)[0] == 0x3E + value and
                struct.unpack_from("<III", source, row + 0x44) == (value, 0x666, 0x16B0),
                "speed value/parameter/command mismatch")
        require(struct.unpack_from("<QQ", source, row + 0x28) == (0x1E34708, SPEED_VALIDITY[value]),
                "speed visibility/validity callback mismatch")
        require(source[row + 0x0C:row + 0x18] == SPEED_FLAGS, "speed visibility layout mismatch")
    for parent in (0x4313378, 0x431DCC0):
        require(struct.unpack_from("<I", source, parent + 0x54)[0] == 20, "Drive parent count mismatch")
        require(struct.unpack_from("<Q", source, parent + 0x58)[0] == 0x4325CF8, "Drive parent items mismatch")
        require(struct.unpack_from("<QQ", source, parent + 0x78) == (0x1E231FC, 0x1E36A9C),
                "Drive parent getter/setter mismatch")
    require(source[PRODUCT_VALUES:PRODUCT_VALUES + len(PRODUCT_BEFORE)] == PRODUCT_BEFORE,
            "Drive product support table mismatch")
    require(struct.unpack_from("<II", source, SPEED_PARAMETER) == (0x666, 0),
            "speed parameter product support mismatch")
    output = bytearray(source)
    output[VISIBILITY_SUPPORT] = 1
    output[PRODUCT_SUPPORT] = 1
    output[SPEED_PARAMETER_SUPPORT] = 1
    for offset in SPEED_VISIBILITY:
        output[offset] = 1
    changed = [index for index, (before, after) in enumerate(zip(source, output)) if before != after]
    require(changed == [PRODUCT_SUPPORT, SPEED_PARAMETER_SUPPORT, VISIBILITY_SUPPORT, *SPEED_VISIBILITY],
            "patch escaped the approved bytes")
    require(output[ITEM1 + 0x24:ITEM1 + 0x30] == CONTINUOUS_ICON, "continuous resources were modified")
    return bytes(output), {
        "profile": "appfw-native-burst-menu-v7-seven-byte-speed",
        "source_sha256": hashlib.sha256(source).hexdigest(),
        "output_sha256": hashlib.sha256(output).hexdigest(),
        "item_va": "0x4325d90",
        "visibility_file_offset": hex(VISIBILITY_SUPPORT),
        "visibility_size": 1,
        "visibility_product_column": FX30_PRODUCT_COLUMN,
        "before": "00",
        "after": "01",
        "changed_file_offsets": [hex(index) for index in changed],
        "model_value": 1,
        "parameter_id": "0x421",
        "command_id": "0x16b0",
        "speed_parameter_id": "0x666",
        "speed_values": [0, 1, 2, 3],
        "speed_visibility_file_offsets": [hex(offset) for offset in SPEED_VISIBILITY],
        "speed_parameter_support_file_offset": hex(SPEED_PARAMETER_SUPPORT),
        "speed_parameter_support_before": 0,
        "speed_parameter_support_after": 1,
        "speed_submenu_enabled": True,
        "product_support_file_offset": hex(PRODUCT_SUPPORT),
        "product_support_before": 0,
        "product_support_after": 1,
        "runtime_exclusion_preserved": True,
        "resources_preserved": True,
        "original_submit_callbacks_preserved": True,
        "selectable_verified": False,
        "capture_verified": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    require(args.input.resolve() != args.output.resolve(), "refusing to patch the input in place")
    require(not args.output.is_symlink(), "refusing a symlink output")
    require(args.force or not args.output.exists(), "output exists; use --force for a generated copy")
    if args.output.exists():
        require((args.input.stat().st_dev, args.input.stat().st_ino) !=
                (args.output.stat().st_dev, args.output.stat().st_ino), "output is a hardlink to input")
    if args.manifest:
        require(not args.manifest.is_symlink(), "refusing a symlink manifest")
        for protected in (args.input, args.output):
            require(args.manifest.resolve() != protected.resolve(), "manifest aliases a firmware file")
            if args.manifest.exists() and protected.exists():
                require(not args.manifest.samefile(protected), "manifest is a firmware hardlink")
    patched, audit = patch_bytes(args.input.read_bytes())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=args.output.name + ".tmp.", dir=args.output.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(patched)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, args.output)
    except BaseException:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass
        raise
    require(args.output.read_bytes() == patched, "output readback mismatch")
    if args.manifest:
        args.manifest.write_text(json.dumps(audit, indent=2, sort_keys=True) + "\n")
    print(json.dumps(audit, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
