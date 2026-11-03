import hashlib
import importlib.util
import struct
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location(
    "fx30_burst_config", Path(__file__).resolve().parents[2] / "tools/fx30-burst-config.py")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def source_image():
    data = bytearray(0x91700)
    data[0x0C:0x10] = b"BK4\0"
    struct.pack_into("<II", data, 0x18, 0x30, len(data) - 0x30)
    struct.pack_into("<I", data, 0x20, MODULE.checksum(data))
    return data


def test_pair_checksum_and_source_independence():
    source = source_image()
    before = bytes(source)
    output, audit = MODULE.make_burst_backup(source, hashlib.sha256(source).hexdigest())
    assert bytes(source) == before
    assert output is not source
    assert [output[offset] for offset in MODULE.OFFSETS] == [1, 1]
    assert struct.unpack_from("<I", output, 0x20)[0] == MODULE.checksum(output)
    changed = {index for index, (a, b) in enumerate(zip(source, output)) if a != b}
    assert changed == set(MODULE.OFFSETS) | {index for index in range(0x20, 0x24)
                                               if source[index] != output[index]}
    assert audit["capture_verified"] is False
    assert MODULE.banks(output)[0][:2] == (0, len(output))


def test_bad_checksum_or_source_identity_is_rejected():
    source = source_image()
    source[0x100] = 1
    with pytest.raises(ValueError, match="checksum"):
        MODULE.make_burst_backup(source)
    with pytest.raises(ValueError, match="identity"):
        MODULE.make_burst_backup(source_image(), "00" * 32)


def test_out_of_bank_pair_is_rejected():
    source = bytearray(0x100)
    source[0x0C:0x10] = b"BK4\0"
    struct.pack_into("<II", source, 0x18, 0x30, len(source) - 0x30)
    struct.pack_into("<I", source, 0x20, MODULE.checksum(source))
    with pytest.raises(ValueError, match="drive-mode byte"):
        MODULE.make_burst_backup(source)
