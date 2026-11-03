"""Offline FX30 ordinary HS30/25 quality menu; no firmware execution or writes.

The parent owns menu ID/owner/cache registration and all MPR producer changes.
Pass EXTRA_REGISTRY to that one registry component before extending storage.
"""
from __future__ import annotations

import struct

from fx30_elf import Chunk, Elf, Ref, Relative, RELA, a64_b, a64_getter, sha256
from fx30_elf_edits import APPFW_SHA256

PARENT = 0x43ECE98
ROWS = 0x43EDB40
TEMPLATE140 = 0x43F4F50
STRIDE = 0x98
NEW_ID = 0x104A
MODELS = (14, 16, 17, 23, 24, 27, 30)
ROWS_CHUNK = "hevc_quality_rows"
CODE_CHUNK = "hevc_quality_code"
NEW_RATE, OLD_VISIBLE, INHIBITION = 0, 0x80, 0xA0
GATE, FRAME_CONFIRM, FORMAT_CONFIRM = 0xE0, 0x120, 0x170
INVALID_VISIBLE, CODE_SIZE = 0x1A0, 0x1E0
LOCK, UNLOCK = 0x2AA1B44, 0x2AA1750
DECL_GETTER = 0x294E2C0  # PID134a: STILL=0, MOVIE=1, SQ=2.
FORMAT_GETTER, EFFECTIVE_RATE = 0x1DCCFBC, 0x1DCD00C
INHIBITION_SOURCE = 0x1E2E868
GATE_HOOK, FRAME_HOOK, FORMAT_HOOK = 0x1DE507C, 0x1E55CAC, 0x1E55B3C
SUPPORT = 0x37E6240
API_TABLE, SCREEN_TABLE = 0x379B1B4, 0x30D774C
ENTER_TABLE = 0x3086A20  # 1dc0914: raw2/3 originally select parent4ba, not HS24 parent2a.

# The shared registry must move these six old IDs as well as add the new ID.
registration_rows = {NEW_ID: Ref(ROWS_CHUNK)} | {
    0xAE + i: Ref(ROWS_CHUNK, (i + 1) * STRIDE) for i in range(6)
}
QUALITY_OWNER = 0x2A
EXTRA_REGISTRY = tuple((key, QUALITY_OWNER, ref)
                       for key, ref in registration_rows.items())


def _require(condition, message):
    if not condition:
        raise ValueError(f"FX30 HEVC quality: {message}")


def _read(elf, va, size):
    off = elf.file_offset(va, size)
    return elf.data[off:off + size]


def _source(original):
    _require(sha256(original) == APPFW_SHA256, "original SHA-256 mismatch")
    old = Elf(original)
    _require(old.e[2] == 183, "requires AArch64")
    for va, expected in {
        GATE_HOOK: bytes.fromhex("1f100071f4179f1a"),
        FRAME_HOOK: bytes.fromhex("7f42007180000054"),
        FORMAT_HOOK: bytes.fromhex("9f42007140050054"),
        API_TABLE: bytes.fromhex("00001e1e0a1414"),
        SCREEN_TABLE: bytes.fromhex("00000a0a0c1616"),
        ENTER_TABLE: bytes.fromhex("0000f3f3050707"),
        SUPPORT + 14 * 8: struct.pack("<II", 14, 0),
    }.items():
        _require(_read(old, va, len(expected)) == expected, f"preimage {va:#x}")
    _require(struct.unpack("<I", _read(old, PARENT + 0x54, 4))[0] == 6,
             "HS24 parent count")
    for offset, target in ((0x58, ROWS), (0x70, 0x1DE4FE4),
                           (0x78, 0x1DE76B4), (0x80, 0x1E4A654),
                           (0x88, 0x1E4FCC8)):
        _require(struct.unpack("<Q", _read(old, PARENT + offset, 8))[0] == target,
                 "HS24 parent interface")
    _require([struct.unpack("<III", _read(old, ROWS + i * STRIDE + 0x40, 12))
              for i in range(6)] == [(q, 0x3A5, 0x1E71) for q in MODELS[1:]],
             "HS24 row models/PID/command")
    _require(struct.unpack("<III", _read(old, TEMPLATE140 + 0x40, 12)) ==
             (14, 0x3A8, 0x1E71), "native S4K140 template")
    _require([struct.unpack("<I", _read(old, 0x308DEF0 + key * 4, 4))[0]
              for key in range(0xAE, 0xB4)] == [QUALITY_OWNER] * 6,
             "original quality owners")
    return old


def _rows(old):
    data = bytearray(_read(old, ROWS, STRIDE) + _read(old, ROWS, 6 * STRIDE))
    struct.pack_into("<I", data, 0, NEW_ID)
    struct.pack_into("<I", data, 0x40, 14)
    # Keep the HS422 screen/product/modal fields; take only original 140M text.
    data[4:0x14] = _read(old, TEMPLATE140 + 4, 0x10)
    data[0x24:0x30] = _read(old, TEMPLATE140 + 0x24, 0xC)
    return data


def prepare(original):
    """Return only private rows/code and their new RELATIVE pointer slots."""
    old = _source(original)
    rows, relatives = _rows(old), []
    source_slots = {ROWS + i * STRIDE + offset
                    for i in range(6) for offset in (0x38, 0x78)}
    pointers = {}
    for slot, info, target in RELA.iter_unpack(old.rela_bytes):
        if slot in source_slots:
            _require(slot not in pointers and info == old.relative_type,
                     "row pointer requires one RELATIVE")
            _require(_read(old, slot, 8) == struct.pack("<Q", target),
                     "raw row pointer/RELA disagreement")
            pointers[slot] = target
    _require(set(pointers) == source_slots, "incomplete source pointer coverage")
    for i, model in enumerate(MODELS):
        source = ROWS + max(i - 1, 0) * STRIDE
        for offset in (0x38, 0x78):
            target = pointers[source + offset]
            if offset == 0x38 and model in (14, 16, 23):
                target = Ref(CODE_CHUNK, NEW_RATE if model == 14 else OLD_VISIBLE)
            elif offset == 0x38 and model == 30:
                target = Ref(CODE_CHUNK, INVALID_VISIBLE)
            elif offset == 0x78 and model == 14:
                target = Ref(CODE_CHUNK, INHIBITION)
            relatives.append(Relative(ROWS_CHUNK, i * STRIDE + offset, target))
    return [Chunk(ROWS_CHUNK, bytes(rows), "RW"),
            Chunk(CODE_CHUNK, struct.pack("<I", 0xD503201F) * (CODE_SIZE // 4),
                  "RX", 4)], relatives


def _cmp(register, value):
    return 0x7100001F | (register << 5) | (value << 10)


def _assemble(base, items):
    labels, count = {}, 0
    for item in items:
        if isinstance(item, str):
            _require(item not in labels, "duplicate code label")
            labels[item] = base + count * 4
        else:
            far = (isinstance(item, tuple) and item[0] == "bl" and
                   isinstance(item[1], int) and
                   not -(1 << 27) <= item[1] - (base + count * 4) < (1 << 27))
            count += 3 if far else 1
    result = bytearray()
    for item in items:
        if isinstance(item, str):
            continue
        pc = base + len(result)
        if isinstance(item, int):
            word = item
        else:
            kind, target = item
            target = labels[target] if isinstance(target, str) else target
            if kind in ("b", "bl"):
                if kind == "bl" and not -(1 << 27) <= target - pc < (1 << 27):
                    # Original early UI getters sit just outside the appended RX BL range.
                    page, low, _ = struct.unpack("<III", a64_getter(pc, target))
                    result += struct.pack("<III", page | 16, low | (16 << 5) | 16, 0xD63F0200)
                    continue
                word, = struct.unpack("<I", a64_b(pc, target))
                if kind == "bl":
                    word |= 0x80000000
            else:
                delta = target - pc
                _require(kind in ("eq", "ne") and delta % 4 == 0 and
                         -(1 << 20) <= delta < (1 << 20), "conditional branch")
                word = 0x54000000 | (((delta // 4) & 0x7FFFF) << 5) | (kind == "ne")
        result += struct.pack("<I", word)
    return result


def _code(old, base):
    result = bytearray(struct.pack("<I", 0xD503201F) * (CODE_SIZE // 4))

    def put(offset, stop, items):
        data = _assemble(base + offset, items)
        _require(len(data) <= stop - offset, "callback allocation overflow")
        result[offset:offset + len(data)] = data

    # All declarations, format and the original current->decl rate fallback share a lock.
    put(NEW_RATE, OLD_VISIBLE, [
        0xA9BD7BFD, 0x910003FD, 0xA90153F3, 0x9100A3B3, 0xAA1303E0,
        ("bl", LOCK), ("bl", DECL_GETTER), 0xB9400014,
        _cmp(20, 1), ("ne", "false"), ("bl", FORMAT_GETTER),
        _cmp(0, 6), ("ne", "false"), ("bl", EFFECTIVE_RATE),
        0x51000814, _cmp(20, 1), 0x1A9F87F4, ("b", "unlock"),
        "false", 0x52800014, "unlock", 0xAA1303E0, ("bl", UNLOCK),
        0x2A1403E0, 0xA94153F3, 0xA8C37BFD, 0xD65F03C0,
    ])
    put(OLD_VISIBLE, INHIBITION, [
        0xA9BF7BFD, 0x910003FD, ("bl", base + NEW_RATE),
        _cmp(0, 0), 0x1A9F17E0, 0xA8C17BFD, 0xD65F03C0,
    ])
    inhibition = bytearray(_read(old, INHIBITION_SOURCE, 0x38))
    for offset, target in ((0x14, LOCK), (0x18, 0x2934B1C), (0x24, UNLOCK)):
        word, = struct.unpack("<I", a64_b(base + INHIBITION + offset, target))
        struct.pack_into("<I", inhibition, offset, word | 0x80000000)
    word, = struct.unpack_from("<I", inhibition, 0x1C)
    _require(word == 0x39406414, "original HS16 inhibition load")
    struct.pack_into("<I", inhibition, 0x1C, (word & ~(0xFFF << 10)) | (0x17 << 10))
    result[INHIBITION:INHIBITION + len(inhibition)] = inhibition
    # Return the comparison flags expected by the untouched CSET/conditional branch.
    put(GATE, FRAME_CONFIRM, [
        0xA9BE7BFD, 0x910003FD, 0xB90013E0, ("bl", base + NEW_RATE),
        0x2A0003E1, 0xB94013E0, _cmp(1, 1), ("eq", "done"),
        _cmp(0, 4), "done", 0xA8C27BFD, 0xD65F03C0,
    ])
    for offset, stop, register in ((FRAME_CONFIRM, FORMAT_CONFIRM, 19),
                                    (FORMAT_CONFIRM, INVALID_VISIBLE, 20)):
        put(offset, stop, [
            0xA9BF7BFD, 0x910003FD, _cmp(register, 14), ("ne", "old"),
            ("bl", base + NEW_RATE), _cmp(0, 1), ("eq", "done"),
            "old", _cmp(register, 16), "done", 0xA8C17BFD, 0xD65F03C0,
        ])
    put(INVALID_VISIBLE, CODE_SIZE, [
        0xA9BF7BFD, 0x910003FD, ("bl", base + NEW_RATE),
        _cmp(0, 0), ("ne", "hidden"), ("bl", 0x1DE7674), ("b", "done"),
        "hidden", 0x52800000, "done", 0xA8C17BFD, 0xD65F03C0,
    ])
    return bytes(result)


def _positions(layout):
    _require(layout["input_sha256"] == APPFW_SHA256, "layout source mismatch")
    rows, code = (layout["chunks"][name] for name in (ROWS_CHUNK, CODE_CHUNK))
    for pos, size, permission in ((rows, 7 * STRIDE, "RW"),
                                  (code, CODE_SIZE, "RX")):
        _require(pos["size"] == size and pos["permission"] == permission and
                 pos["va"] % (8 if permission == "RW" else 4) == 0,
                 "chunk size/permission/alignment")
    return rows, code


def connect(original, layout):
    """Return semantic FILE-offset edits and the one parent RELATIVE retarget."""
    old = _source(original)
    rows, code = _positions(layout)
    edits = [("ordinary HS30/25 quality setter uses PID3a5",
              old.file_offset(API_TABLE + 2, 2), bytes.fromhex("0a0a")),
             ("ordinary HS30/25 quality follow-up screen",
              old.file_offset(SCREEN_TABLE + 2, 2), bytes.fromhex("0c0c")),
             ("ordinary HS30/25 ENTER uses original HS24 quality parent2a",
              old.file_offset(ENTER_TABLE + 2, 2), bytes.fromhex("0505")),
             ("HS24 model14 product support", old.file_offset(SUPPORT + 14 * 8 + 4), b"\1"),
             ("HS quality parent count6 to7", old.file_offset(PARENT + 0x54, 4),
              struct.pack("<I", 7)),
             ("link guarded quality callbacks", code["offset"], _code(old, code["va"]))]
    for hook, offset, reason in ((GATE_HOOK, GATE, "HS quality parent rate gate"),
                                 (FRAME_HOOK, FRAME_CONFIRM, "HS frame 140M422 confirmation"),
                                 (FORMAT_HOOK, FORMAT_CONFIRM, "HS format 140M422 confirmation")):
        word, = struct.unpack("<I", a64_b(hook, code["va"] + offset))
        edits.append((reason, old.file_offset(hook, 4), struct.pack("<I", word | 0x80000000)))
    return edits, {PARENT + 0x58: rows["va"]}


def verify(original, candidate, layout):
    """Read back this component; registry/producer/runtime verification is parent-owned."""
    old, new = _source(original), Elf(candidate)
    rows, code = _positions(layout)
    for pos, flags in ((rows, 6), (code, 5)):
        _require(new.file_offset(pos["va"], pos["size"]) == pos["offset"], "chunk mapping")
        _require(sum(h[1] == flags and h[3] <= pos["va"] and
                     pos["va"] + pos["size"] <= h[3] + h[5]
                     for h in new.loads) == 1, "actual chunk LOAD permissions")
    edits, retargets = connect(original, layout)
    for reason, off, data in edits:
        _require(candidate[off:off + len(data)] == data, reason)
    chunks, relatives = prepare(original)
    expected = bytearray(chunks[0].data)
    required = {}
    for item in relatives:
        target = (layout["chunks"][item.target.chunk]["va"] + item.target.offset
                  if isinstance(item.target, Ref) else item.target)
        struct.pack_into("<Q", expected, item.offset, target)
        required[rows["va"] + item.offset] = target
    _require(_read(new, rows["va"], rows["size"]) == expected, "all seven complete quality rows")
    required.update(retargets)
    found = {}
    for slot, info, target in RELA.iter_unpack(new.rela_bytes):
        if slot in required:
            _require(slot not in found and info == new.relative_type and target == required[slot],
                     "quality RELATIVE type/target/uniqueness")
            _require(_read(new, slot, 8) == struct.pack("<Q", target), "raw quality pointer")
            found[slot] = target
    _require(found == required, "missing active quality relocation")
    for start, stop, exceptions in (
        (PARENT, PARENT + STRIDE, ((PARENT + 0x54, 4), (PARENT + 0x58, 8))),
        (ROWS, ROWS + 6 * STRIDE, ()),
        (TEMPLATE140, TEMPLATE140 + STRIDE, ()),
        (SUPPORT, SUPPORT + 31 * 8, ((SUPPORT + 14 * 8 + 4, 1),)),
        (API_TABLE, API_TABLE + 7, ((API_TABLE + 2, 2),)),
        (SCREEN_TABLE, SCREEN_TABLE + 7, ((SCREEN_TABLE + 2, 2),)),
        (ENTER_TABLE, ENTER_TABLE + 7, ((ENTER_TABLE + 2, 2),)),
        (0x1DC0914, 0x1DC0B88, ()),
        (0x1DE4FE4, 0x1DE50D4, ((GATE_HOOK, 4),)),
        (0x1E55C84, 0x1E55CD0, ((FRAME_HOOK, 4),)),
        (0x1E55AD4, 0x1E55B4C, ((FORMAT_HOOK, 4),)),
    ):
        before, after = bytearray(_read(old, start, stop - start)), _read(new, start, stop - start)
        for at, size in exceptions:
            before[at - start:at - start + size] = after[at - start:at - start + size]
        _require(before == after, f"protected original range {start:#x}")
    return {"status": "PASS", "quality_models": list(MODELS), "new_row_id": hex(NEW_ID),
            "registration_rows": {hex(k): rows["va"] + v.offset
                                  for k, v in registration_rows.items()},
            "registry_verification": "parent-owned; not claimed here",
            "ordinary_new_rates": [2, 3], "ordinary_new_qualities": [14, 17, 24, 27],
            "old_rate4_qualities": [16, 17, 23, 24, 27],
            "enter_parent_table": hex(ENTER_TABLE), "enter_parent_new_rates": 0x2A,
            "producer_verification": "separate component", "runtime": "not started"}
