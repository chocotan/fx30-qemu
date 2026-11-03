"""Patch the two FX30 drive-mode enum positions in a disposable BK4 image.

Offsets and semantics: lincan19540/fx30-firmware-research (see SOURCES.md).
This adapted offline implementation is CC BY-NC-SA 4.0; changes: no USB/device I/O,
source identity checks, and an independently generated disposable QEMU image.
This module has no USB, device, firmware-partition, or physical-SD code path.
"""
import hashlib
import struct

OFFSETS = (0x8EF80, 0x91690)
PROPERTY_IDS = (0x02CF013B, 0x02CF02AE)
OFFICIAL_BACKUP_SHA256 = "e92ace0c72d9720691c3a997d02bc12f25982bcddfd0813dbb5ff580826656a6"


def banks(data):
    result = []
    position = 0
    while True:
        magic = data.find(b"BK4\0", position)
        if magic < 0:
            break
        start = magic - 0x0C
        if start < 0 or start + 0x24 > len(data):
            raise ValueError("truncated BK4 header")
        bank_start, size = struct.unpack_from("<II", data, start + 0x18)
        end = start + bank_start + size
        if end > len(data) or end <= start + 0x24:
            raise ValueError("invalid BK4 bank extent")
        stored = struct.unpack_from("<I", data, start + 0x20)[0]
        calculated = checksum(data[start:end])
        if stored != calculated:
            raise ValueError(f"BK4 checksum mismatch at {start:#x}: {stored:#x} != {calculated:#x}")
        result.append((start, end, stored))
        position = end
    if not result:
        raise ValueError("no BK4 bank")
    return result


def checksum(bank):
    return (sum(bank[:0x20]) + sum(bank[0x24:])) & 0xFFFFFFFF


def make_burst_backup(source, expected_sha256=None):
    """Return an independently patched copy and an audit; never mutate source."""
    source = bytes(source)
    if expected_sha256 and hashlib.sha256(source).hexdigest() != expected_sha256:
        raise ValueError("BK4 source identity mismatch")
    original_banks = banks(source)
    locations = []
    for offset in OFFSETS:
        matches = [index for index, (start, end, _) in enumerate(original_banks) if start <= offset < end]
        if len(matches) != 1 or source[offset] not in (0, 1):
            raise ValueError(f"unsupported drive-mode byte at {offset:#x}")
        locations.append(matches[0])
    if locations[0] != locations[1]:
        raise ValueError("drive-mode pair must be in the same bank")
    output = bytearray(source)
    changed = []
    for offset, property_id in zip(OFFSETS, PROPERTY_IDS):
        changed.append({"offset": offset, "property_id": property_id,
                        "before": output[offset], "after": 1})
        output[offset] = 1
    start, end, old_checksum = original_banks[locations[0]]
    new_checksum = checksum(output[start:end])
    struct.pack_into("<I", output, start + 0x20, new_checksum)
    banks(output)
    allowed = set(OFFSETS) | set(range(start + 0x20, start + 0x24))
    assert all(index in allowed for index, (a, b) in enumerate(zip(source, output)) if a != b)
    return bytes(output), {
        "source_sha256": hashlib.sha256(source).hexdigest(),
        "output_sha256": hashlib.sha256(output).hexdigest(),
        "changed": changed,
        "bank_offset": start,
        "checksum_before": old_checksum,
        "checksum_after": new_checksum,
        "profile": "virtual-burst-config-v1",
        "capture_verified": False,
    }
