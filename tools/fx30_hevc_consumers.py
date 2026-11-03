"""Pinned FX30 ordinary HS30/25 parameter and remote-list edits; never writes files.

Integration: chunks, relatives = prepare(original); extend with the other components;
connect(original, layout, {2: actual_hs30_uid, 3: actual_hs25_uid}); apply_existing;
verify(original, candidate, layout, the_same_ids). Menu registration is the caller's job.
Only the eleven identified ordinary producers are covered. No system-frequency patch,
S&Q extension, encoder acceptance, or VM/recording verification is implied.
"""
from __future__ import annotations

import struct
from collections.abc import Mapping

from fx30_elf import Chunk, Elf, a64_b, sha256
from fx30_elf_edits import APPFW_SHA256, add_low, adrp

QUALITY_CHUNK = "fx30_hevc_consumers_quality"
REMOTE_CHUNK = "fx30_hevc_consumers_remote"
QUALITY_STRIDE = 0x50
REMOTE_TABLE_OFFSET = 0x80
REMOTE_SIZE = REMOTE_TABLE_OFFSET + 7 * 16
NOP = struct.pack("<I", 0xD503201F)
FRAME_VALUES = bytes((20, 18, 15, 13, 10, 22, 21))
QUALITY_OUTPUTS = {14: (15, 1), 17: (13, 0), 24: (8, 0), 27: (5, 0)}
REMOTE_HOOK, REMOTE_RETURN, REMOTE_HELPER = 0x2319810, 0x2319828, 0x231901C
REMOTE_TABLE = 0x3123648

# Each hook was independently matched to the original pretty-function string and tables.
PRODUCERS = tuple(
    dict(name=name, quality_hook=hook, frame=hook - 0x11A8,
         frame_table=table, quality_rate_table=table + 0x11C,
         entry=hook - 0x1710, name_va=name_va,
         quality_dispatch=hook + 0x23A0, quality_fail=hook + 0x74,
         rate_fail=hook + 0x168, common=hook - 0x2AC,
         leaf140=hook + 0x528, leaf17=hook + 0x3C,
         leaf24=hook + 0x5C, leaf27=hook + 0x68)
    for name, hook, table, name_va in (
        ("sequence_mode_transition", 0x2BD8BA0, 0x3931E8C, 0x3934200),
        ("sequence_set_double_slot_settings", 0x2BDC9C8, 0x3932010, 0x3934710),
        ("sequence_set_movie_format", 0x2BE07F0, 0x3932194, 0x39343B0),
        ("sequence_set_proxy_setting", 0x2BE4618, 0x3932318, 0x3934488),
        ("sequence_boot", 0x2BE8440, 0x393249C, 0x3934068),
        ("sequence_set_movie_rec_param", 0x2BEC268, 0x3932620, 0x3934638),
        ("sequence_set_audio_recording", 0x2BF0090, 0x39327A4, 0x3934560),
        ("sequence_set_external_mic_audio_format", 0x2BF3EB8, 0x3932928, 0x39348D0),
        ("sequence_set_embedded_lut", 0x2BF7CE0, 0x3932AAC, 0x39342D8),
        ("sequence_set_movie_rec_param_meta", 0x2BFBB08, 0x3932C30, 0x39347F0),
        ("sequence_set_eframing", 0x2BFF930, 0x3932DB4, 0x3934130),
    )
)


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _read(elf, va, size):
    off = elf.file_offset(va, size)
    return elf.data[off:off + size]


def _word(value):
    return struct.pack("<I", value)


def _leaf(quality, color):
    code = _word(0x52800000 | (quality << 5))
    if color:
        return code + bytes.fromhex("004b00b920008052004f00b9")
    return code + bytes.fromhex("007f0929")


def _source(original):
    _require(sha256(original) == APPFW_SHA256, "FX30 original SHA-256 mismatch")
    old = Elf(original)
    _require(old.e[2] == 183, "requires AArch64 FX30 ELF")
    for site in PRODUCERS:
        hook, frame = site["quality_hook"], site["frame"]
        name = ("void infra_wrapper_mpr::mpr_SetMovieRecParam_in_t_builder<ModelType>::"
                "determine_frame_rate_and_movie_quality_and_yuv_color_space(ModelType&) "
                f"[with ModelType = model::{site['name']}::scoped_read_model]").encode() + b"\0"
        _require(_read(old, site["name_va"], len(name)) == name,
                 f"{site['name']}: producer identity mismatch")
        _require(_read(old, hook, 16) == bytes.fromhex("a0b740b9014000513f2c007148030054"),
                 f"{site['name']}: original HS24 load/guard mismatch")
        _require(_read(old, frame, 8) == bytes.fromhex("7f1b007148050054") and
                 _read(old, frame + 16, 4) == bytes.fromhex("00487b38") and
                 _read(old, frame + 36, 4) == bytes.fromhex("004300b9"),
                 f"{site['name']}: ordinary frame guard/load/store mismatch")
        _require(_read(old, site["frame_table"], 7) == bytes.fromhex("001b23231d1f21") and
                 _read(old, site["quality_rate_table"], 14) ==
                 bytes.fromhex("daf6daf66af76af710f745f745f7"),
                 f"{site['name']}: ordinary HS dispatch table mismatch")
        for quality, key in ((14, "leaf140"), (17, "leaf17"), (24, "leaf24"), (27, "leaf27")):
            value, color = QUALITY_OUTPUTS[quality]
            prefix = _leaf(value, color)
            at = site[key]
            _require(_read(old, at, len(prefix) + 4) ==
                     prefix + a64_b(at + len(prefix), site["common"]),
                     f"{site['name']}: original quality {quality} leaf mismatch")
    expected_remote = [(0, 33, 121, 3), (1, 33, 122, 4), (4, 33, 123, 7),
                       (5, 33, 124, 1), (6, 33, 125, 2)]
    _require(list(struct.iter_unpack("<IIII", _read(old, REMOTE_TABLE, 80))) == expected_remote,
             "original HS remote entries mismatch")
    _require(_read(old, REMOTE_HOOK, 24) == bytes.fromhex(
        "619a46b9e2031caae40315aae00314aaa30080d2fe fdff97".replace(" ", "")),
        "original HS remote callsite mismatch")
    return old


def prepare(original):
    """Return two RX allocations; all scratch is private to each remote call's stack."""
    _source(original)
    return [Chunk(QUALITY_CHUNK, NOP * (len(PRODUCERS) * QUALITY_STRIDE // 4), "RX", 16),
            Chunk(REMOTE_CHUNK, NOP * (REMOTE_SIZE // 4), "RX", 16)], []


def _positions(old, layout):
    _require(layout.get("input_sha256") == APPFW_SHA256, "consumer layout source mismatch")
    result = []
    for name, size in ((QUALITY_CHUNK, len(PRODUCERS) * QUALITY_STRIDE),
                       (REMOTE_CHUNK, REMOTE_SIZE)):
        pos = layout.get("chunks", {}).get(name)
        _require(isinstance(pos, dict), f"missing consumer allocation {name}")
        _require(pos.get("permission") == "RX" and pos.get("size") == size and
                 type(pos.get("va")) is int and type(pos.get("offset")) is int and
                 pos["offset"] >= len(old.data) and pos["va"] % 16 == 0 and
                 pos["offset"] % 16 == 0 and
                 max(h[3] + h[6] for h in old.loads) <= pos["va"] < (1 << 63),
                 f"invalid consumer allocation {name}")
        result.append(pos)
    a, b = result
    _require(a["va"] + a["size"] <= b["va"] or b["va"] + b["size"] <= a["va"],
             "consumer allocations overlap in memory")
    _require(a["offset"] + a["size"] <= b["offset"] or
             b["offset"] + b["size"] <= a["offset"], "consumer allocations overlap in file")
    return result


def _ids(new_hs_ids):
    _require(isinstance(new_hs_ids, Mapping) and set(new_hs_ids) == {2, 3} and
             all(type(raw) is int for raw in new_hs_ids),
             "new_hs_ids must map raw 2 and 3 to actual HS menu UIDs")
    values = tuple(new_hs_ids[r] for r in (2, 3))
    _require(all(type(v) is int and 0 < v < 0xFFFFFFFF and v not in range(121, 126)
                 for v in values) and len(set(values)) == 2,
             "HS30/25 UIDs must be distinct new u32 values")
    return dict(zip((2, 3), values))


def _quality_code(site, base):
    # Execute the original load once; other rates resume at the original SUB/guard.
    words = [0xB940B7A0, 0x51000B61, 0x7100043F, 0]
    for quality, key in ((14, "leaf140"), (17, "leaf17"), (24, "leaf24"), (27, "leaf27")):
        words += [0x7100001F | (quality << 10), 0x54000041, 0]  # B.ne PC+8
        pc = base + (len(words) - 1) * 4
        words[-1] = struct.unpack("<I", a64_b(pc, site[key]))[0]
    words += [struct.unpack("<I", a64_b(base + len(words) * 4, site["quality_fail"]))[0]]
    old = base + len(words) * 4
    words += [struct.unpack("<I", a64_b(old, site["quality_hook"] + 4))[0]]
    delta = old - (base + 12)
    words[3] = 0x54000008 | ((delta // 4) << 5)  # B.hi: u32(rate-2) > 1
    code = struct.pack(f"<{len(words)}I", *words)
    _require(len(code) <= QUALITY_STRIDE, "quality dispatcher exceeds allocation")
    return code + NOP * ((QUALITY_STRIDE - len(code)) // 4)


def _remote_code(base, ids):
    table_va = base + REMOTE_TABLE_OFFSET
    # This arena lies below the original SP; no existing x29-relative local is overwritten.
    code = _word(0xD101C3FF)  # SUB SP,SP,#0x70
    code += adrp(_word(0x90000005), base + 4, table_va)
    code += add_low(_word(0x910000A5), table_va)
    for row in range(7):
        code += _word(0xA9401CA6 | ((row * 2) << 15))  # LDP X6,X7,[X5,#row*16]
        code += _word(0xA9001FE6 | ((row * 2) << 15))  # STP X6,X7,[SP,#row*16]
    code += bytes.fromhex("619a46b9e2030091e40315aae00314aae30080d2")
    pc = base + len(code)
    code += _word(struct.unpack("<I", a64_b(pc, REMOTE_HELPER))[0] | 0x80000000)
    code += _word(0x9101C3FF)  # ADD SP,SP,#0x70
    code += a64_b(base + len(code), REMOTE_RETURN)
    _require(len(code) <= REMOTE_TABLE_OFFSET, "remote code overlaps literal entries")
    code += NOP * ((REMOTE_TABLE_OFFSET - len(code)) // 4)
    rows = [(0, 33, 121, 3), (1, 33, 122, 4), (2, 33, ids[2], 5),
            (3, 33, ids[3], 6), (4, 33, 123, 7), (5, 33, 124, 1), (6, 33, 125, 2)]
    return code + b"".join(struct.pack("<IIII", *row) for row in rows)


def connect(original, layout, new_hs_ids):
    """Return explicit file edits and no RELATIVE retargets; all references are PC-relative."""
    old = _source(original)
    quality_pos, remote_pos = _positions(old, layout)
    ids = _ids(new_hs_ids)
    edits, quality = [], bytearray()
    for index, site in enumerate(PRODUCERS):
        base = quality_pos["va"] + index * QUALITY_STRIDE
        frame, hook = site["frame"], site["quality_hook"]
        quality += _quality_code(site, base)
        edits += [
            (f"{site['name']}: ordinary HS AP frame codes", old.file_offset(site["frame_table"], 7),
             FRAME_VALUES),
            (f"{site['name']}: own frame store", old.file_offset(frame + 20, 12),
             a64_b(frame + 20, frame + 36) + NOP * 2),
            (f"{site['name']}: raw2/3 to own HS24 quality", old.file_offset(site["quality_rate_table"] + 4, 4),
             _read(old, site["quality_rate_table"] + 8, 2) * 2),
            (f"{site['name']}: ordinary rate-aware quality", old.file_offset(hook, 4), a64_b(hook, base)),
        ]
    edits += [("link eleven ordinary HS quality dispatchers", quality_pos["offset"], bytes(quality)),
              ("link HS remote entries and private stack builder", remote_pos["offset"],
               _remote_code(remote_pos["va"], ids)),
              ("HS remote seven entries via original helper", old.file_offset(REMOTE_HOOK, 4),
               a64_b(REMOTE_HOOK, remote_pos["va"]))]
    return edits, {}


def verify(original, candidate, layout, new_hs_ids):
    """Finite component readback; other components may edit unrelated original bytes."""
    edits, retargets = connect(original, layout, new_hs_ids)
    old, new = Elf(original), Elf(candidate)
    _require(len(candidate) >= len(original) and new.loads[:len(old.loads)] == old.loads,
             "candidate changed an original LOAD mapping")
    _require(not retargets, "unexpected consumer pointer retarget")
    for reason, off, replacement in edits:
        _require(candidate[off:off + len(replacement)] == replacement, f"consumer readback: {reason}")
    for pos in _positions(old, layout):
        _require(new.file_offset(pos["va"], pos["size"]) == pos["offset"] and
                 any(h[1] == 5 and h[3] <= pos["va"] and
                     pos["va"] + pos["size"] <= h[3] + h[5] for h in new.loads),
                 "consumer code/literal allocation is not RX file-backed")
    protected = [(site["entry"], site["entry"] + 0x3B78) for site in PRODUCERS]
    protected += [(s["frame_table"] - 16, s["frame_table"] + 0x174) for s in PRODUCERS]
    protected += [(0x2319604, 0x2319A20), (REMOTE_HELPER, 0x231918C),
                  (0x22E8448, 0x22E853C), (0x2301F38, 0x2302180),
                  (0x312208C, 0x3122094), (REMOTE_TABLE, REMOTE_TABLE + 80)]
    for start, end in protected:
        off = old.file_offset(start, end - start)
        restored = bytearray(candidate[off:off + end - start])
        for _, edit, replacement in edits:
            lo, hi = max(off, edit), min(off + len(restored), edit + len(replacement))
            if lo < hi:
                restored[lo - off:hi - off] = original[lo:hi]
        _require(restored == original[off:off + len(restored)],
                 f"protected ordinary/SQ/remote bytes changed at {start:#x}")
    return {"status": "PASS", "component": "FX30 ordinary HS30/25 consumers",
            "producer_count": len(PRODUCERS), "producers": [s["name"] for s in PRODUCERS],
            "quality_outputs": dict(QUALITY_OUTPUTS), "remote_owner": 33,
            "remote_new_hs_ids": _ids(new_hs_ids), "remote_stack_bytes": 112,
            "system_frequency": "unlocated; not patched", "recording_verified": False,
            "runtime": "not started", "uncovered": ["system-frequency callback",
            "other producer shapes", "shared query/encoder parameter matching", "VM and recorded output"]}
