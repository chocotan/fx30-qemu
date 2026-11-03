"""Pinned FX30 ordinary HS30/25 shared-query edits; no file or VM operations.

This repairs convert2MovieMainParams, independently of the eleven producers and
remote component. Actual encoder tuple matching and recorded output are unverified.
"""
from __future__ import annotations

import struct

from fx30_elf import Chunk, Elf, a64_b, sha256
from fx30_elf_edits import APPFW_SHA256

CHUNK = "fx30_hevc_matching_query"
CODE_SIZE = 0x50
NOP = struct.pack("<I", 0xD503201F)
ENTRY, END = 0x2E6B004, 0x2E6CEAC
RATE_TABLE, HOOK = 0x398D64C, 0x2E6C178
RATE_FAIL, QUALITY_FAIL = 0x2E6C19C, 0x2E6C228
HS24_LOAD, HS422_TAIL = 0x2E6C2B8, 0x2E6C2D0
BITRATE_SEED, BITRATE_SEED_END = 0x398D950, 0x398DA20
# quality model -> (Mbps, original VideoParamComb, normalized DefStruct::VQuality)
QUERY_OUTPUTS = {14: (140, 7, 0x25), 17: (100, 5, 0x0C),
                 24: (50, 5, 0x0E), 27: (30, 5, 0x29)}
SOURCE_RANGES = (
    (ENTRY, END, "52eb2b2cebe3fd2c25956c3cc46008364a7e4729af66d1f4ff6bb1b20b581934"),
    (0x398D564, 0x398D66C, "d99a8a6e3525391bef644d83fd24df422b3d33c90f3bf14492d361d0f52407bc"),
    (BITRATE_SEED, BITRATE_SEED_END, "550088a1d41bf382ab863e5b1873ca2ad097fb36b6bd9d87f3c44cd56dcfe206"),
    (0x2E6AFCC, ENTRY, "7c3c5ec90dc2088be36e4c52ece2b09f6000ec13a2eabf7ba1c41e0e8c2c78a5"),
)


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _read(elf, va, size):
    offset = elf.file_offset(va, size)
    return elf.data[offset:offset + size]


def _source(original):
    _require(sha256(original) == APPFW_SHA256, "FX30 matching original SHA-256 mismatch")
    old = Elf(original)
    _require(old.e[2] == 183, "requires AArch64 FX30 ELF")
    for start, end, digest in SOURCE_RANGES:
        _require(sha256(_read(old, start, end - start)) == digest,
                 f"shared query source range mismatch at {start:#x}")
    _require(_read(old, RATE_TABLE, 7) == bytes.fromhex("53530a0a510000") and
             _read(old, HOOK, 4) == bytes.fromhex("00100051") and
             _read(old, HS24_LOAD, 8) == bytes.fromhex("a0a340b9afffff17"),
             "ordinary HS rate/quality preimage mismatch")
    _require(_read(old, HS422_TAIL, 24) == bytes.fromhex(
        "20cc1fb8004103f000402c913cfbff97000c40b9800200b9"),
        "original HS422 bitrate lookup tail mismatch")
    seed = dict(struct.iter_unpack("<ii", _read(old, BITRATE_SEED, BITRATE_SEED_END - BITRATE_SEED)))
    _require(all(seed.get(mbps) == quality for mbps, _, quality in QUERY_OUTPUTS.values()),
             "original Mbps to DefStruct::VQuality seed mismatch")
    return old


def prepare(original):
    """Allocate one RX dispatcher. There are no new pointers or RELATIVE records."""
    _source(original)
    return [Chunk(CHUNK, NOP * (CODE_SIZE // 4), "RX", 16)], []


def _position(old, layout):
    _require(layout.get("input_sha256") == APPFW_SHA256, "matching layout source mismatch")
    pos = layout.get("chunks", {}).get(CHUNK)
    _require(isinstance(pos, dict) and pos.get("permission") == "RX" and
             pos.get("size") == CODE_SIZE and type(pos.get("offset")) is int and
             type(pos.get("va")) is int and pos["offset"] >= len(old.data) and
             pos["offset"] % 16 == 0 and pos["va"] % 16 == 0 and
             max(h[3] + h[6] for h in old.loads) <= pos["va"] < (1 << 63),
             "invalid matching dispatcher allocation")
    return pos


def _code(base):
    # Every conditional target is local; long B instructions use checked a64_b.
    words = [
        0x51000AC1,  # SUB W1,W22,#2: leave the original raw HS rate in W22.
        0x7100043F,  # CMP W1,#1
        0x54000008 | ((15 - 2) << 5),  # B.hi old
        0x7100381F,  # CMP W0,#14
        0x54000000 | ((12 - 4) << 5),  # B.eq q140
        0x7100441F,  # CMP W0,#17
        0x54000000 | ((15 - 6) << 5),  # B.eq old
        0x7100601F,  # CMP W0,#24
        0x54000000 | ((15 - 8) << 5),  # B.eq old
        0x71006C1F,  # CMP W0,#27
        0x54000000 | ((15 - 10) << 5),  # B.eq old
        struct.unpack("<I", a64_b(base + 11 * 4, QUALITY_FAIL))[0],
        0x910203A1,  # q140: ADD X1,X29,#0x80; original tail predecrements by four.
        0x52801180,  # MOV W0,#140
        struct.unpack("<I", a64_b(base + 14 * 4, HS422_TAIL))[0],
        0x51001000,  # old: replay the displaced SUB W0,W0,#4.
        struct.unpack("<I", a64_b(base + 16 * 4, HOOK + 4))[0],
    ]
    code = struct.pack(f"<{len(words)}I", *words)
    return code + NOP * ((CODE_SIZE - len(code)) // 4)


def connect(original, layout):
    """Return explicit FILE-offset edits and no old RELATIVE retargets."""
    old = _source(original)
    pos = _position(old, layout)
    return [
        ("ordinary HS raw2/3 query uses its own HS24 argument",
         old.file_offset(RATE_TABLE + 2, 2), bytes.fromhex("5151")),
        ("ordinary HS raw2/3 rate-aware bitrate query", old.file_offset(HOOK, 4),
         a64_b(HOOK, pos["va"])),
        ("link ordinary HS shared-query dispatcher", pos["offset"], _code(pos["va"])),
    ], {}


def verify(original, candidate, layout):
    """Check only this component; unrelated menu/producer edits are allowed."""
    edits, retargets = connect(original, layout)
    old, new = Elf(original), Elf(candidate)
    pos = _position(old, layout)
    _require(not retargets and len(candidate) >= len(original) and
             new.loads[:len(old.loads)] == old.loads, "original query LOAD mapping changed")
    _require(new.file_offset(pos["va"], CODE_SIZE) == pos["offset"] and
             any(h[1] == 5 and h[3] <= pos["va"] and
                 pos["va"] + CODE_SIZE <= h[3] + h[5] for h in new.loads),
             "matching dispatcher must be RX file-backed")
    for reason, offset, replacement in edits:
        _require(candidate[offset:offset + len(replacement)] == replacement,
                 f"matching readback: {reason}")
    protected = [(start, end) for start, end, _ in SOURCE_RANGES]
    protected.append((0x1693910, 0x1693994))
    for start, end in protected:
        offset = old.file_offset(start, end - start)
        restored = bytearray(candidate[offset:offset + end - start])
        for _, edit, replacement in edits:
            lo, hi = max(offset, edit), min(offset + len(restored), edit + len(replacement))
            if lo < hi:
                restored[lo - offset:hi - offset] = original[lo:hi]
        _require(restored == original[offset:offset + len(restored)],
                 f"protected query/SQ/frame/map bytes changed at {start:#x}")
    return {"status": "PASS", "component": "FX30 ordinary HS30/25 shared query",
            "query_outputs": dict(QUERY_OUTPUTS), "rate_register": "original W22 preserved",
            "old_rates": "original SUB, guards and tables retained",
            "query_patch_verified": True, "encoder_matching_verified": False,
            "recording_verified": False, "runtime": "not started"}
