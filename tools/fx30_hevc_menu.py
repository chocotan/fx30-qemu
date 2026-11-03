"""Offline FX30 6.01 HS30/25 menu component; never loads Sony code.

Spec: preserve the six HS rows, add values 2/3 as IDs 1048/1049, retain
1046/1047 as fallback slots, relocate the dense registry, owner array and
24-byte primary cache together. Parent/secondary grouping and caches stay
at their original addresses. Quality policy/dispatch belongs to the caller.

prepare(original, extra_registry=()) -> chunks, relatives
connect(original, layout) -> edits, retargets
verify(original, candidate, layout, extra_registry=()) -> evidence

extra_registry entries are (id, parent_owner, Ref). New IDs start at 104a;
existing IDs may be redirected to a component's copied rows, retaining their
original owner. Pass the same entries to prepare and verify. Merge all
components before extend, then apply all connect results in one apply_existing.
"""
from __future__ import annotations

import struct

from fx30_elf import Chunk, Elf, Ref, Relative, RELA, a64_b, sha256
from fx30_elf_edits import APPFW_SHA256

PARENT, ROWS, S4K_ROWS = 0x43DD5A8, 0x43DF420, 0x43DB120
STRIDE, MODEL, COMMAND = 0x98, 0x39C, 0x173D
OLD_COUNT, NEW_IDS = 0x1046, (0x1048, 0x1049)
OLD_POSITIONS = (0, 1, 4, 5, 6, 7)
NEW_POSITIONS = (2, 3)
OLD_IDS = tuple(range(0x79, 0x7F))
REGISTRY, OWNER, CACHE = 0x4806EC0, 0x308DEF0, 0x788F1C0
REGISTRY_GOT, OWNER_GOT, CACHE_GOT = 0x46FAB70, 0x478F5F8, 0x47546A0
DUMMY, PARENT_REGISTRY, HS_OWNER, PARENT_COUNT = 0x431BB10, 0x480FE10, 0x21, 0x4B8
FALLBACK_OWNER = 0x4BA
LOOKUP_LIMIT, CACHE_COUNT = 0x1DBCF14, 0x1DD1728
CALLBACK, CALLBACK_SIZE, FOLLOWUP = 0x1E2F588, 0x38, 0x1E55C84
LOCK, DECL, UNLOCK = 0x2AA1B44, 0x29349B4, 0x2AA1750
SUPPORT = (0x37E5FAC, 0x37E5FB4)
PREFIX = "hevc_menu_"
NAMES = {key: PREFIX + key for key in ("rows", "callbacks", "registry", "owners", "cache")}
CALLBACK_BYTES = bytes.fromhex(
    "fd7bbda9fd030091f35301a9b3a30091e00313aa6ac9319405152c94"
    "14344039e00313aa69c83194e003142af35341a9fd7bc3a8c0035fd6")


def _require(condition, reason):
    if not condition:
        raise ValueError("FX30 HEVC menu: " + reason)


def _read(elf, va, size):
    offset = elf.file_offset(va, size)
    return elf.data[offset:offset + size]


def _u32(elf, va):
    return struct.unpack("<I", _read(elf, va, 4))[0]


def _original(data):
    _require(sha256(data) == APPFW_SHA256, "unsupported original SHA-256")
    return Elf(data)


def _relatives(elf):
    result = {}
    for slot, info, target in RELA.iter_unpack(elf.rela_bytes):
        if info == elf.relative_type:
            _require(slot not in result, "duplicate RELATIVE slot")
            result[slot] = target
    return result


def _extras(elf, entries):
    result = {}
    for key, owner, target in entries:
        _require(type(key) is int and 0 <= key < 0xFFFF
                 and (key < OLD_COUNT or key >= 0x104A), "invalid/reserved extra ID")
        _require(key not in result and key not in OLD_IDS, "duplicate or owned extra ID")
        _require(type(owner) is int and 0 <= owner < PARENT_COUNT, "invalid extra parent owner")
        _require(isinstance(target, Ref) and not target.chunk.startswith(PREFIX)
                 and type(target.offset) is int and target.offset >= 0, "extra target must be an external Ref")
        if key < OLD_COUNT:
            _require(owner == _u32(elf, OWNER + key * 4), "existing extra ID must retain its owner")
        result[key] = (owner, target)
    return result


def _row(elf, ordinal):
    """S4K visual structure, with explicit HS model/command/product semantics."""
    row = bytearray(_read(elf, S4K_ROWS + (ordinal + 2) * STRIDE, STRIDE))
    struct.pack_into("<I", row, 0, NEW_IDS[ordinal])
    row[0x1B:0x24] = _read(elf, ROWS + 2 * STRIDE + 0x1B, 9)
    struct.pack_into("<III", row, 0x40, ordinal + 2, MODEL, COMMAND)
    struct.pack_into("<Q", row, 0x70, FOLLOWUP)
    return row


def _callbacks(original, va):
    _require(original[CALLBACK:CALLBACK + CALLBACK_SIZE] == CALLBACK_BYTES,
             "HS24 inhibition preimage")
    code = bytearray(CALLBACK_BYTES * 2)
    for ordinal, flag in enumerate((11, 12)):
        base = ordinal * CALLBACK_SIZE
        for offset, target in ((0x14, LOCK), (0x18, DECL), (0x24, UNLOCK)):
            word, = struct.unpack("<I", a64_b(va + base + offset, target))
            struct.pack_into("<I", code, base + offset, word | 0x80000000)
        struct.pack_into("<I", code, base + 0x1C, 0x39400014 | (flag << 10))
    return bytes(code)


def prepare(original: bytes, extra_registry=()):
    elf = _original(original)
    extras = _extras(elf, extra_registry)
    count = max((*NEW_IDS, *extras)) + 1
    rels = _relatives(elf)
    _require(_u32(elf, PARENT + 0x54) == 6 and _u32(elf, PARENT + 0x64) == MODEL,
             "HS parent identity/count")
    sources = dict(zip(OLD_POSITIONS, (ROWS + i * STRIDE for i in range(6))))
    sources.update({2: S4K_ROWS + 2 * STRIDE, 3: S4K_ROWS + 3 * STRIDE})
    rows = bytearray().join(_read(elf, sources[i], STRIDE) for i in range(8))
    relative = []
    for position, source in sources.items():
        if position in NEW_POSITIONS:
            ordinal = position - 2
            rows[position * STRIDE:(position + 1) * STRIDE] = _row(elf, ordinal)
        for offset in range(0, STRIDE, 8):
            target = rels.get(source + offset)
            if position in NEW_POSITIONS and offset == 0x70:
                target = FOLLOWUP
            if position in NEW_POSITIONS and offset == 0x78:
                target = Ref(NAMES["callbacks"], (position - 2) * CALLBACK_SIZE)
            if target is not None:
                relative.append(Relative(NAMES["rows"], position * STRIDE + offset, target))
    targets = [rels[REGISTRY + key * 8] for key in range(OLD_COUNT)]
    targets.extend([DUMMY] * (count - OLD_COUNT))
    for key, position in zip(OLD_IDS, OLD_POSITIONS):
        targets[key] = Ref(NAMES["rows"], position * STRIDE)
    for key, position in zip(NEW_IDS, NEW_POSITIONS):
        targets[key] = Ref(NAMES["rows"], position * STRIDE)
    owners = bytearray(_read(elf, OWNER, OLD_COUNT * 4))
    owners.extend(struct.pack("<I", FALLBACK_OWNER) * (count - OLD_COUNT))
    for key in NEW_IDS:
        struct.pack_into("<I", owners, key * 4, HS_OWNER)
    for key, (owner, target) in extras.items():
        targets[key] = target
        struct.pack_into("<I", owners, key * 4, owner)
    relative.extend(Relative(NAMES["registry"], key * 8, target)
                    for key, target in enumerate(targets))
    chunks = [Chunk(NAMES["rows"], bytes(rows), "RW"),
              Chunk(NAMES["callbacks"], CALLBACK_BYTES * 2, "RX", 4),
              Chunk(NAMES["registry"], bytes(count * 8), "RW"),
              Chunk(NAMES["owners"], bytes(owners), "R", 4),
              Chunk(NAMES["cache"], bytes(count * 24), "RW")]
    return chunks, relative


def _count(layout):
    positions = layout["chunks"]
    count, remainder = divmod(positions[NAMES["registry"]]["size"], 8)
    _require(not remainder and 0x104A <= count <= 0xFFFF, "registry capacity")
    for key, size, permission in (("rows", 8 * STRIDE, "RW"),
                                  ("callbacks", 2 * CALLBACK_SIZE, "RX"),
                                  ("registry", count * 8, "RW"),
                                  ("owners", count * 4, "R"),
                                  ("cache", count * 24, "RW")):
        chunk = positions[NAMES[key]]
        _require(chunk["size"] == size and chunk["permission"] == permission,
                 key + " allocation/permission")
    return count


def connect(original: bytes, layout: dict):
    elf = _original(original)
    count = _count(layout)
    positions = layout["chunks"]
    _require(original[LOOKUP_LIMIT:LOOKUP_LIMIT + 8] == bytes.fromhex("a00882523f00006b"),
             "primary lookup limit preimage")
    _require(original[CACHE_COUNT:CACHE_COUNT + 4] == bytes.fromhex("c00882d2"),
             "primary cache count preimage")
    edits = [("HS menu count 6 to 8", elf.file_offset(PARENT + 0x54, 4), struct.pack("<I", 8)),
             ("primary lookup capacity", LOOKUP_LIMIT, struct.pack("<I", 0x52800000 | ((count - 1) << 5))),
             ("primary cache initialization capacity", CACHE_COUNT, struct.pack("<I", 0xD2800000 | (count << 5))),
             ("HS locked value2/3 inhibition callbacks", positions[NAMES["callbacks"]]["offset"],
              _callbacks(original, positions[NAMES["callbacks"]]["va"]))]
    for slot in SUPPORT:
        _require(original[slot] == 0, "HS support preimage")
        edits.append(("HS value2/3 original support", slot, b"\1"))
    retargets = {PARENT + 0x58: positions[NAMES["rows"]]["va"],
                 REGISTRY_GOT: positions[NAMES["registry"]]["va"],
                 OWNER_GOT: positions[NAMES["owners"]]["va"],
                 CACHE_GOT: positions[NAMES["cache"]]["va"]}
    return edits, retargets


def verify(original: bytes, candidate: bytes, layout: dict, extra_registry=()):
    """Reparse final storage, byte content and active RELA; no Sony execution."""
    old, new = _original(original), Elf(candidate)
    extras = _extras(old, extra_registry)
    count = _count(layout)
    _require(count == max((*NEW_IDS, *extras)) + 1, "extra registry/capacity mismatch")
    pos = layout["chunks"]
    va = {key: pos[name]["va"] for key, name in NAMES.items()}
    for key, name in NAMES.items():
        chunk = pos[name]
        _require(new.file_offset(chunk["va"], chunk["size"]) == chunk["offset"], key + " mapping")
        flags = {"RW": 6, "RX": 5, "R": 4}[chunk["permission"]]
        _require(any(h[1] == flags and h[3] <= chunk["va"]
                     and chunk["va"] + chunk["size"] <= h[3] + h[5]
                     for h in new.loads[len(old.loads):]), key + " segment permission")
    old_rels, new_rels = _relatives(old), _relatives(new)
    needed = {PARENT + 0x58: va["rows"], REGISTRY_GOT: va["registry"],
              OWNER_GOT: va["owners"], CACHE_GOT: va["cache"]}
    # Preserve all other HS parent bytes, including locked getter/setter/command.
    parent = bytearray(_read(old, PARENT, 0xB8))
    struct.pack_into("<I", parent, 0x54, 8)
    struct.pack_into("<Q", parent, 0x58, va["rows"])
    _require(_read(new, PARENT, len(parent)) == parent, "HS parent fields")
    sources = {position: ROWS + ordinal * STRIDE
               for ordinal, position in enumerate(OLD_POSITIONS)}
    sources.update({2: S4K_ROWS + 2 * STRIDE, 3: S4K_ROWS + 3 * STRIDE})
    for position, source in sources.items():
        row = _read(old, source, STRIDE)
        if position in NEW_POSITIONS:
            row = _row(old, position - 2)
            struct.pack_into("<Q", row, 0x78, va["callbacks"] + (position - 2) * CALLBACK_SIZE)
        _require(_read(new, va["rows"] + position * STRIDE, STRIDE) == row,
                 "row bytes at position " + str(position))
        for offset in range(0, STRIDE, 8):
            target = old_rels.get(source + offset)
            if position in NEW_POSITIONS and offset == 0x70:
                target = FOLLOWUP
            if position in NEW_POSITIONS and offset == 0x78:
                target = va["callbacks"] + (position - 2) * CALLBACK_SIZE
            if target is not None:
                needed[va["rows"] + position * STRIDE + offset] = target
    expected = [old_rels[REGISTRY + key * 8] for key in range(OLD_COUNT)]
    expected.extend([DUMMY] * (count - OLD_COUNT))
    for key, position in zip(OLD_IDS + NEW_IDS, OLD_POSITIONS + NEW_POSITIONS):
        expected[key] = va["rows"] + position * STRIDE
    owners = bytearray(_read(old, OWNER, OLD_COUNT * 4))
    owners.extend(struct.pack("<I", FALLBACK_OWNER) * (count - OLD_COUNT))
    for key in NEW_IDS:
        struct.pack_into("<I", owners, key * 4, HS_OWNER)
    for key, (owner, ref) in extras.items():
        chunk = pos[ref.chunk]
        _require(0 <= ref.offset and ref.offset + STRIDE <= chunk["size"], "extra row range")
        target = chunk["va"] + ref.offset
        expected[key] = target
        struct.pack_into("<I", owners, key * 4, owner)
        owner_record = old_rels[PARENT_REGISTRY + owner * 8]
        _require(_u32(new, target) == key
                 and _u32(new, target + 0x44) == _u32(old, owner_record + 0x44),
                 "extra row identity/model/owner")
    for key, target in enumerate(expected):
        needed[va["registry"] + key * 8] = target
    _require(_read(new, va["owners"], count * 4) == owners, "owner array")
    _require(_read(new, va["cache"], count * 24) == bytes(count * 24), "initial primary cache")
    _require(_read(new, va["callbacks"], CALLBACK_SIZE * 2) == _callbacks(original, va["callbacks"]),
             "callback ABI/lock/getter/load/BL bytes")
    for slot, target in needed.items():
        _require(new_rels.get(slot) == target
                 and struct.unpack("<Q", _read(new, slot, 8))[0] == target,
                 "raw/active RELATIVE at " + hex(slot))
    ranges = [(pos[name]["va"], pos[name]["va"] + pos[name]["size"]) for name in NAMES.values()]
    for slot, info, _ in RELA.iter_unpack(new.rela_bytes):
        if any(start <= slot < stop for start, stop in ranges):
            _require(info == new.relative_type and slot in needed,
                     "unexpected component relocation")
    _require(candidate[LOOKUP_LIMIT:LOOKUP_LIMIT + 8]
             == struct.pack("<II", 0x52800000 | ((count - 1) << 5), 0x6B00003F), "lookup limit")
    _require(candidate[CACHE_COUNT:CACHE_COUNT + 4]
             == struct.pack("<I", 0xD2800000 | (count << 5)), "cache loop count")
    _require(all(candidate[slot] == 1 for slot in SUPPORT), "value2/3 support")
    for address, size in ((ROWS, 6 * STRIDE), (S4K_ROWS, 8 * STRIDE),
                          (REGISTRY, OLD_COUNT * 8), (OWNER, OLD_COUNT * 4),
                          (0x308CC10, PARENT_COUNT * 4), (CALLBACK, CALLBACK_SIZE)):
        _require(_read(new, address, size) == _read(old, address, size), "original source/group preservation")
    return {"status": "PASS", "model_pid": MODEL, "exclusion_pid": 0xC2,
            "new_ids": list(NEW_IDS), "old_rows_preserved": 6, "menu_rows": 8,
            "registry_capacity": count, "extra_ids": sorted(extras),
            "reserved_ids": [0x1046, 0x1047], "owner": HS_OWNER,
            "primary_cache_bytes": count * 24, "active_pointers_checked": len(needed),
            "inhibition_decl_offsets": [11, 12], "quality_followup": FOLLOWUP,
            "menu_runtime_verified": False, "capture_verified": False}
