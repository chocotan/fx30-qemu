"""Read-only FX30 input; candidates exist only as host byte strings, never loaded."""
import os
from pathlib import Path
import struct
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import fx30_hevc_menu as menu
from fx30_elf import Chunk, Elf, Ref, Relative, RELA, extend
from fx30_elf_edits import apply_existing


@pytest.fixture(scope="module")
def original():
    path = Path(os.environ.get("FX30_APPFW", Path(__file__).resolve().parents[4]
                              / "scratch/fx30-qemu-work/usr/lib/appFw.so"))
    if not path.is_file():
        pytest.skip("set FX30_APPFW to the pinned, privately acquired FX30 original")
    return path.read_bytes()


def build(original, extras=(), external_chunks=(), external_rels=()):
    chunks, relatives = menu.prepare(original, extra_registry=extras)
    stored, layout = extend(original, [*chunks, *external_chunks], [*relatives, *external_rels])
    edits, retargets = menu.connect(original, layout)
    candidate, records = apply_existing(original, stored, layout, edits, retargets)
    return candidate, layout, records


@pytest.fixture(scope="module")
def built(original):
    return build(original)


def read(data, va, size):
    elf = Elf(data)
    offset = elf.file_offset(va, size)
    return data[offset:offset + size]


def test_whole_component_and_original_rows(original, built):
    candidate, layout, records = built
    result = menu.verify(original, candidate, layout)
    assert result["status"] == "PASS"
    assert result["registry_capacity"] == 0x104A
    assert not result["menu_runtime_verified"] and not result["capture_verified"]
    rows = read(candidate, layout["chunks"][menu.NAMES["rows"]]["va"], 8 * 0x98)
    assert [struct.unpack_from("<I", rows, i * 0x98 + 0x40)[0] for i in range(8)] == [0, 1, 2, 3, 4, 5, 6, 8]
    for old_index, new_index in enumerate((0, 1, 4, 5, 6, 7)):
        assert rows[new_index * 0x98:(new_index + 1) * 0x98] == read(original, menu.ROWS + old_index * 0x98, 0x98)
    for new_index in (2, 3):
        assert struct.unpack_from("<II", rows, new_index * 0x98 + 0x44) == (0x39C, 0x173D)
        assert rows[new_index * 0x98 + 0x1B:new_index * 0x98 + 0x24] == bytes((1, 0, 1, 1, 0, 1, 1, 1, 1))
    assert len(records) == 14  # six direct edits plus four raw/active-RELA retarget pairs


def test_reserved_lookup_owner_and_cache_boundary(original, built):
    candidate, layout, _ = built
    registry = layout["chunks"][menu.NAMES["registry"]]
    owners = layout["chunks"][menu.NAMES["owners"]]
    pointers = struct.unpack("<" + "Q" * 0x104A, read(candidate, registry["va"], registry["size"]))
    owner_values = struct.unpack("<" + "I" * 0x104A, read(candidate, owners["va"], owners["size"]))
    for key in (0x1046, 0x1047):
        assert pointers[key] == menu.DUMMY
        assert owner_values[key] == 0x4BA
    assert owner_values[0x1048:] == (0x21, 0x21)
    # Sentinel 1047 still takes the original early rejection; max1045 has grown.
    assert candidate[0x1DC7494:0x1DC74A8] == original[0x1DC7494:0x1DC74A8]
    assert struct.unpack_from("<I", candidate, menu.LOOKUP_LIMIT)[0] == 0x52800000 | (0x1049 << 5)
    cache = layout["chunks"][menu.NAMES["cache"]]
    assert cache["size"] == 0x104A * 24
    assert cache["va"] > 0x78A7EE0
    assert read(candidate, 0x308CC10, 1208 * 4) == read(original, 0x308CC10, 1208 * 4)


def test_extra_quality_identity_and_old_quality_redirect(original):
    elf = Elf(original)
    old_rows = read(original, 0x43EDB40, 6 * 0x98)
    new_row = bytearray(old_rows[:0x98])
    struct.pack_into("<I", new_row, 0, 0x104A)
    struct.pack_into("<I", new_row, 0x40, 14)
    external = Chunk("hevc_quality_rows", bytes(new_row) + old_rows, "RW")
    extra_rels = []
    for slot, info, target in RELA.iter_unpack(elf.rela_bytes):
        if 0x43EDB40 <= slot < 0x43EDB40 + len(old_rows):
            assert info == elf.relative_type
            extra_rels.append(Relative(external.name, slot - 0x43EDB40 + 0x98, target))
            if slot < 0x43EDBD8:
                extra_rels.append(Relative(external.name, slot - 0x43EDB40, target))
    extras = [(key, 0x2A, Ref(external.name, (key - 0xAE + 1) * 0x98))
              for key in range(0xAE, 0xB4)]
    extras.append((0x104A, 0x2A, Ref(external.name)))
    candidate, layout, _ = build(original, extras, [external], extra_rels)
    result = menu.verify(original, candidate, layout, extra_registry=extras)
    assert result["registry_capacity"] == 0x104B
    assert result["extra_ids"] == [*range(0xAE, 0xB4), 0x104A]
    owners = layout["chunks"][menu.NAMES["owners"]]
    assert struct.unpack("<I", read(candidate, owners["va"] + 0x104A * 4, 4))[0] == 0x2A
    with pytest.raises(ValueError, match="extra registry/capacity"):
        menu.verify(original, candidate, layout)
    wrong = [*extras[:-1], (0x104A, 0x21, Ref(external.name))]
    candidate, layout, _ = build(original, wrong, [external], extra_rels)
    with pytest.raises(ValueError, match="identity/model/owner"):
        menu.verify(original, candidate, layout, extra_registry=wrong)


@pytest.mark.parametrize("entries", [
    [(0x1046, 0x21, Ref("external"))],
    [(0x1047, 0x21, Ref("external"))],
    [(0x1048, 0x21, Ref("external"))],
    [(0x79, 0x21, Ref("external"))],
    [(0x104A, 0x21, Ref("external")), (0x104A, 0x21, Ref("external"))],
    [(0xAE, 0x21, Ref("external"))],
    [(0x104A, 0x4BA, Ref("external"))],
    [(0x104A, True, Ref("external"))],
    [(0x104A, 0x21, Ref("hevc_menu_rows"))],
    [(0x104A, 0x21, Ref("external", -1))],
    [(0x104A, 0x21, 1234)],
])
def test_extra_registration_rejects_collisions_or_wrong_namespace(original, entries):
    with pytest.raises(ValueError):
        menu.prepare(original, entries)


def test_wrong_input_is_rejected(original):
    with pytest.raises(ValueError, match="SHA-256"):
        menu.prepare(original[:-1])


def retarget_in_candidate(candidate, slot, target):
    elf = Elf(candidate)
    struct.pack_into("<Q", candidate, elf.file_offset(slot, 8), target)
    for index, (address, _, _) in enumerate(RELA.iter_unpack(elf.rela_bytes)):
        if address == slot:
            struct.pack_into("<q", candidate, elf.rela_off + index * RELA.size + 16, target)
            return
    raise AssertionError("missing relocation in test fixture")


@pytest.mark.parametrize("field", ["row", "owner", "reserved", "registry_rela", "cache", "callback", "support", "limit", "count", "got"])
def test_verifier_rejects_semantic_corruption(original, built, field):
    candidate, layout, _ = built
    changed = bytearray(candidate)
    pos = layout["chunks"]
    if field == "row":
        changed[pos[menu.NAMES["rows"]]["offset"] + 2 * 0x98 + 0x44] ^= 1
    elif field == "owner":
        changed[pos[menu.NAMES["owners"]]["offset"] + 0x1048 * 4] ^= 1
    elif field == "reserved":
        retarget_in_candidate(changed, pos[menu.NAMES["registry"]]["va"] + 0x1046 * 8, menu.ROWS)
    elif field == "registry_rela":
        retarget_in_candidate(changed, pos[menu.NAMES["registry"]]["va"] + 0x1048 * 8, menu.S4K_ROWS)
    elif field == "cache":
        changed[pos[menu.NAMES["cache"]]["offset"] + 17] = 1
    elif field == "callback":
        struct.pack_into("<I", changed, pos[menu.NAMES["callbacks"]]["offset"] + 0x1C, 0x52800014)
    elif field == "support":
        changed[menu.SUPPORT[0]] = 0
    elif field == "limit":
        changed[menu.LOOKUP_LIMIT] ^= 1
    elif field == "count":
        changed[menu.CACHE_COUNT] ^= 1
    else:
        retarget_in_candidate(changed, menu.CACHE_GOT, menu.CACHE)
    with pytest.raises(ValueError):
        menu.verify(original, changed, layout)


def execute_callback(code, base, byte_values):
    """Finite checker for this 14-instruction ABI, with real BL displacements.

    External calls are stubs that clobber caller-save registers and require
    the original lock/decl/unlock sequence. No ELF or firmware is executed.
    """
    reg = [0x1000000000000000 + i for i in range(31)]
    saved = reg.copy()
    start_sp = sp = 0x10000000
    stack = {}
    held = False
    calls = []
    guard = None
    for index, (word,) in enumerate(struct.iter_unpack("<I", code)):
        pc = base + index * 4
        if word == 0xA9BD7BFD:  # stp x29,x30,[sp,#-48]!
            sp -= 48
            stack[sp], stack[sp + 8] = reg[29], reg[30]
        elif word == 0x910003FD:
            reg[29] = sp
        elif word == 0xA90153F3:
            stack[sp + 16], stack[sp + 24] = reg[19], reg[20]
        elif word == 0x9100A3B3:
            reg[19] = reg[29] + 40
        elif word == 0xAA1303E0:
            reg[0] = reg[19]
        elif word & 0xFC000000 == 0x94000000:
            displacement = word & 0x3FFFFFF
            if displacement & (1 << 25):
                displacement -= 1 << 26
            target = pc + displacement * 4
            assert sp % 16 == 0
            argument = reg[0]
            for r in range(19):
                reg[r] = 0xBADC0000 + r
            reg[30] = pc + 4
            calls.append(target)
            if target == menu.LOCK:
                assert not held
                guard = argument
                assert guard == sp + 40
                held = True
            elif target == menu.DECL:
                assert held
                reg[0] = 0x831DBB8
            else:
                assert target == menu.UNLOCK and held and argument == guard
                held = False
        elif word & ~(0xFFF << 10) == 0x39400014:
            assert held and reg[0] == 0x831DBB8
            reg[20] = byte_values[(word >> 10) & 0xFFF]
        elif word == 0x2A1403E0:
            reg[0] = reg[20] & 0xFFFFFFFF
        elif word == 0xA94153F3:
            reg[19], reg[20] = stack[sp + 16], stack[sp + 24]
        elif word == 0xA8C37BFD:
            reg[29], reg[30] = stack[sp], stack[sp + 8]
            sp += 48
        else:
            assert word == 0xD65F03C0 and index == 13
    assert not held and sp == start_sp
    assert calls == [menu.LOCK, menu.DECL, menu.UNLOCK]
    assert all(reg[i] == saved[i] for i in range(19, 31))
    return reg[0]


@pytest.mark.parametrize("flags", [(0, 255), (1, 0), (127, 128), (255, 1)])
def test_locked_callbacks_read_distinct_hs_flags_and_preserve_abi(original, built, flags):
    candidate, layout, _ = built
    pos = layout["chunks"][menu.NAMES["callbacks"]]
    for ordinal, expected in enumerate(flags):
        code = candidate[pos["offset"] + ordinal * 0x38:pos["offset"] + (ordinal + 1) * 0x38]
        assert execute_callback(code, pos["va"] + ordinal * 0x38, {11: flags[0], 12: flags[1]}) == expected
    # Moving the chunk changes all external BL words, retaining the complete ABI.
    moved = menu._callbacks(original, pos["va"] + 0x1000)
    for ordinal, expected in enumerate(flags):
        assert execute_callback(moved[ordinal * 0x38:(ordinal + 1) * 0x38],
                                pos["va"] + 0x1000 + ordinal * 0x38,
                                {11: flags[0], 12: flags[1]}) == expected
