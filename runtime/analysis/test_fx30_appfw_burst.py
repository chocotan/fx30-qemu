import importlib.util
import struct
import sys
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location(
    "patch_appfw_burst", Path(__file__).resolve().parents[2] / "tools/patch-appfw-burst.py")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def source_image():
    data = bytearray(0x431DCC0 + 0x88)
    data[MODULE.ITEM0_FLAGS:MODULE.ITEM0_FLAGS + 12] = MODULE.SINGLE_VISIBLE
    data[MODULE.ITEM1_FLAGS:MODULE.ITEM1_FLAGS + 12] = MODULE.CONTINUOUS_HIDDEN
    data[MODULE.ITEM1 + 0x24:MODULE.ITEM1 + 0x30] = MODULE.CONTINUOUS_ICON
    struct.pack_into("<II", data, MODULE.ITEM1, 0x275, 0x021C6A32)
    struct.pack_into("<III", data, MODULE.ITEM1 + 0x40, 1, 0x421, 0x1E71)
    struct.pack_into("<Q", data, MODULE.ITEM1 + 0x38, 0x1E34708)
    struct.pack_into("<QQQ", data, MODULE.ITEM1 + 0x50, 0, 0, 0)
    data[MODULE.PRODUCT_VALUES:MODULE.PRODUCT_VALUES + len(MODULE.PRODUCT_BEFORE)] = MODULE.PRODUCT_BEFORE
    for parent in (0x4313378, 0x431DCC0):
        struct.pack_into("<I", data, parent + 0x54, 20)
        struct.pack_into("<Q", data, parent + 0x58, 0x4325CF8)
        struct.pack_into("<QQ", data, parent + 0x78, 0x1E231FC, 0x1E36A9C)
    return data


def test_only_visibility_and_one_product_bit_change_and_callbacks_survive():
    source = source_image()
    before = bytes(source)
    output, audit = MODULE.patch_bytes(source, None)
    assert bytes(source) == before
    changed = [index for index, (a, b) in enumerate(zip(source, output)) if a != b]
    assert [hex(index) for index in changed] == audit["changed_file_offsets"]
    assert changed == [MODULE.PRODUCT_SUPPORT, MODULE.VISIBILITY_SUPPORT]
    expected_flags = bytearray(MODULE.CONTINUOUS_HIDDEN)
    expected_flags[0x1B + MODULE.FX30_PRODUCT_COLUMN - 0x18] = 1
    assert output[MODULE.ITEM1_FLAGS:MODULE.ITEM1_FLAGS + 12] == expected_flags
    assert output[MODULE.PRODUCT_SUPPORT] == 1
    assert output[MODULE.PRODUCT_VALUES:MODULE.PRODUCT_SUPPORT] == source[MODULE.PRODUCT_VALUES:MODULE.PRODUCT_SUPPORT]
    end = MODULE.PRODUCT_VALUES + len(MODULE.PRODUCT_BEFORE)
    assert output[MODULE.PRODUCT_SUPPORT + 1:end] == source[MODULE.PRODUCT_SUPPORT + 1:end]
    assert audit["runtime_exclusion_preserved"] is True
    assert output[MODULE.ITEM1 + 0x24:MODULE.ITEM1 + 0x30] == MODULE.CONTINUOUS_ICON
    assert struct.unpack_from("<III", output, MODULE.ITEM1 + 0x40) == (1, 0x421, 0x1E71)
    assert struct.unpack_from("<QQQ", output, MODULE.ITEM1 + 0x50) == (0, 0, 0)
    assert audit["selectable_verified"] is False
    assert audit["capture_verified"] is False


def test_wrong_identity_or_layout_is_rejected():
    with pytest.raises(ValueError, match="identity"):
        MODULE.patch_bytes(b"", "00" * 32)
    source = source_image()
    source[MODULE.ITEM1 + 0x24] ^= 1
    with pytest.raises(ValueError, match="icon"):
        MODULE.patch_bytes(source, None)
    source = source_image()
    source[MODULE.PRODUCT_VALUES + 4] ^= 1
    with pytest.raises(ValueError, match="product support table"):
        MODULE.patch_bytes(source, None)


@pytest.mark.parametrize("alias_kind", ["same-path", "symlink", "hardlink", "manifest"])
def test_cli_rejects_firmware_aliases_before_writing(tmp_path, monkeypatch, alias_kind):
    original = tmp_path / "original.so"
    original.write_bytes(b"pristine firmware")
    output = tmp_path / "derived.so"
    if alias_kind == "same-path":
        output = original
    elif alias_kind == "symlink":
        output.symlink_to(original)
    elif alias_kind == "hardlink":
        output.hardlink_to(original)
    argv = ["patch-appfw-burst.py", "--input", str(original), "--output", str(output), "--force"]
    if alias_kind == "manifest":
        argv += ["--manifest", str(original)]
    monkeypatch.setattr(sys, "argv", argv)
    with pytest.raises(ValueError, match="in place|symlink|hardlink|aliases"):
        MODULE.main()
    assert original.read_bytes() == b"pristine firmware"
