"""Host-only A64 marshaling/readback checks, never a Sony VM or recording test.

The pinned private sample is optional in a public checkout: set APPFW_ORIGINAL.
The small interpreters inspect only emitted dispatch/marshaling instructions; the
remote helper call is an ABI-clobber test boundary, not an executed Sony helper.
"""
import os
import struct
import sys
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import fx30_hevc_consumers as C
from fx30_elf import Elf, extend
from fx30_elf_edits import apply_existing

IDS = {2: 0x1048, 3: 0x1049}  # Mainline allocation; host tests do not verify menu registration.


def signed(value, bits):
    return value - (1 << bits) if value & (1 << (bits - 1)) else value


def run_quality(code, base, rate, quality):
    """Execute the emitted arithmetic/branches until reaching original code."""
    registers = [0xABCD00000000 + i for i in range(32)]
    registers[27] = rate
    before = registers[:]
    pc, zero, carry = base, False, False
    for _ in range(32):
        if not base <= pc < base + len(code):
            return pc, registers, before
        word, = struct.unpack_from("<I", code, pc - base)
        next_pc = pc + 4
        if word == 0xB940B7A0:
            registers[0] = quality & 0xFFFFFFFF
        elif word == 0x51000B61:
            registers[1] = (registers[27] - 2) & 0xFFFFFFFF
        elif word & 0xFFC0001F == 0x7100001F:
            left, right = registers[(word >> 5) & 31] & 0xFFFFFFFF, (word >> 10) & 0xFFF
            zero, carry = left == right, left >= right
        elif word & 0xFF000010 == 0x54000000:
            condition = word & 15
            take = {1: not zero, 8: carry and not zero}[condition]
            if take:
                next_pc = pc + signed((word >> 5) & 0x7FFFF, 19) * 4
        elif word & 0xFC000000 == 0x14000000:
            next_pc = pc + signed(word & 0x3FFFFFF, 26) * 4
        elif word != 0xD503201F:
            raise AssertionError(f"unexpected dispatcher instruction {word:#x}")
        pc = next_pc
    raise AssertionError("dispatcher did not leave its bounded code")


def run_remote(code, base, raw):
    """Interpret the isolated stack builder; record the call without executing helper."""
    registers = [0x10000000 + 0x10000 * i for i in range(32)]
    original_sp = 0x70001000
    registers[31] = original_sp
    saved = registers[:]
    memory = {original_sp + i: 0xA5 for i in range(128)}
    helper_rows = None
    pc = base

    def read(address, size):
        if base <= address and address + size <= base + len(code):
            return code[address - base:address - base + size]
        return bytes(memory[address + i] for i in range(size))

    for _ in range(40):
        word, = struct.unpack_from("<I", code, pc - base)
        next_pc = pc + 4
        if word == 0xD101C3FF:
            registers[31] -= 112
        elif word & 0x9F000000 == 0x90000000:
            imm = ((word >> 5) & 0x7FFFF) * 4 + ((word >> 29) & 3)
            registers[word & 31] = (pc & ~0xFFF) + signed(imm, 21) * 4096
        elif word & 0xFFC00000 == 0x91000000:
            registers[word & 31] = registers[(word >> 5) & 31] + ((word >> 10) & 0xFFF)
        elif word & 0xFFC00000 in (0xA9400000, 0xA9000000):
            first, second, rn = word & 31, (word >> 10) & 31, (word >> 5) & 31
            address = registers[rn] + signed((word >> 15) & 0x7F, 7) * 8
            if word & 0xFFC00000 == 0xA9400000:
                registers[first], registers[second] = struct.unpack("<QQ", read(address, 16))
            else:
                assert original_sp - 112 <= address and address + 16 <= original_sp
                for i, value in enumerate(struct.pack("<QQ", registers[first], registers[second])):
                    memory[address + i] = value
        elif word == 0xB9469A61:
            registers[1] = raw & 0xFFFFFFFF
        elif word & 0xFFE0FFE0 == 0xAA0003E0:
            registers[word & 31] = registers[(word >> 16) & 31]
        elif word & 0xFFC00000 == 0xD2800000:
            registers[word & 31] = (word >> 5) & 0xFFFF
        elif word & 0xFC000000 == 0x94000000:
            target = pc + signed(word & 0x3FFFFFF, 26) * 4
            assert target == C.REMOTE_HELPER
            assert registers[0] == saved[20] and registers[1] == raw
            assert registers[2] == original_sp - 112 and registers[3] == 7
            assert registers[4] == saved[21]
            helper_rows = list(struct.iter_unpack("<IIII", read(registers[2], 112)))
            # Simulate permitted caller-saved clobbers; no Sony helper or success ACK runs.
            registers[:19] = [0xDEAD0000 + i for i in range(19)]
            registers[30] = pc + 4
        elif word & 0xFC000000 == 0x14000000:
            target = pc + signed(word & 0x3FFFFFF, 26) * 4
            assert target == C.REMOTE_RETURN
            assert registers[31] == original_sp
            assert registers[19:30] == saved[19:30]
            assert read(original_sp, 128) == b"\xA5" * 128
            return helper_rows
        else:
            raise AssertionError(f"unexpected remote instruction {word:#x}")
        pc = next_pc
    raise AssertionError("remote builder did not return")


@pytest.fixture(scope="module")
def linked():
    default = Path(__file__).resolve().parents[4] / "scratch/fx30-qemu-work/usr/lib/appFw.so"
    path = Path(os.environ.get("APPFW_ORIGINAL", default))
    if not path.is_file():
        pytest.skip("pinned private FX30 sample unavailable; set APPFW_ORIGINAL")
    original = path.read_bytes()
    chunks, relatives = C.prepare(original)
    stored, layout = extend(original, chunks, relatives)
    edits, retargets = C.connect(original, layout, IDS)
    candidate, _ = apply_existing(original, stored, layout, edits, retargets)
    return original, candidate, layout


def test_rejects_unpinned_input_before_elf_parse():
    with pytest.raises(ValueError, match="SHA-256"):
        C.prepare(b"not a Sony ELF")


@pytest.mark.parametrize("ids", [{2: 1}, {2: 1, 3: 1}, {2.0: 130, 3: 131}, {2: 121, 3: 130},
                                  {2: True, 3: 130}, {2: -1, 3: 130},
                                  {2: 0xFFFFFFFF, 3: 130}, {2: 130, 3: 131, 4: 132}])
def test_uid_contract_rejects_missing_colliding_or_invalid_ids(ids):
    with pytest.raises(ValueError, match="UID|new_hs_ids"):
        C._ids(ids)


def test_eleven_quality_dispatchers_preserve_old_rates_and_reject_other_new_qualities():
    allowed = {14: "leaf140", 17: "leaf17", 24: "leaf24", 27: "leaf27"}
    for index, site in enumerate(C.PRODUCERS):
        base = 0x9DD0000 + index * C.QUALITY_STRIDE
        code = C._quality_code(site, base)
        for rate in (*range(10), 0xFFFFFFFF):
            for quality in (*range(33), 0xFFFFFFFF):
                target, regs, before = run_quality(code, base, rate, quality)
                expected = (site[allowed[quality]] if quality in allowed else site["quality_fail"]) \
                    if rate in (2, 3) else site["quality_hook"] + 4
                assert target == expected, (site["name"], rate, quality)
                assert regs[0] == quality and regs[2:] == before[2:]


@pytest.mark.parametrize("raw", [0, 1, 2, 3, 4, 5, 6, 7, 8, 0xFFFFFFFF])
def test_seven_remote_entries_use_private_stack_and_survive_helper_clobbers(raw):
    code = C._remote_code(0x9DD0800, IDS)
    assert run_remote(code, 0x9DD0800, raw) == [
        (0, 33, 121, 3), (1, 33, 122, 4), (2, 33, IDS[2], 5),
        (3, 33, IDS[3], 6), (4, 33, 123, 7), (5, 33, 124, 1), (6, 33, 125, 2)]


def test_pinned_component_integrates_and_protects_original_leaves(linked):
    original, candidate, layout = linked
    result = C.verify(original, candidate, layout, IDS)
    assert result["producer_count"] == 11 and result["recording_verified"] is False
    old, new = Elf(original), Elf(candidate)
    pos = layout["chunks"][C.QUALITY_CHUNK]
    for index, site in enumerate(C.PRODUCERS):
        assert candidate[site["frame_table"]:site["frame_table"] + 7] == bytes((20,18,15,13,10,22,21))
        assert candidate[site["frame"]:site["frame"] + 8] == original[site["frame"]:site["frame"] + 8]
        for quality, key in ((14,"leaf140"), (17,"leaf17"), (24,"leaf24"), (27,"leaf27")):
            at = site[key]
            first, = struct.unpack_from("<I", candidate, at)
            assert first & 0xFFE0001F == 0x52800000
            assert (first >> 5) & 0xFFFF == {14:15,17:13,24:8,27:5}[quality]
            assert candidate[at:at + 20] == original[at:at + 20]
        code = candidate[pos["offset"] + index * C.QUALITY_STRIDE:
                         pos["offset"] + (index + 1) * C.QUALITY_STRIDE]
        target, _, _ = run_quality(code, pos["va"] + index * C.QUALITY_STRIDE, 2, 14)
        assert target == site["leaf140"]
    remote = layout["chunks"][C.REMOTE_CHUNK]
    run_remote(candidate[remote["offset"]:remote["offset"] + remote["size"]], remote["va"], 2)
    assert new.loads[:len(old.loads)] == old.loads


@pytest.mark.parametrize("where", ["frame_guard", "sq_table", "old24_guard", "remote_current", "new_uid", "new_dispatch"])
def test_readback_rejects_corrupted_guards_sq_current_or_new_code(linked, where):
    original, candidate, layout = linked
    site = C.PRODUCERS[0]
    offsets = {"frame_guard": site["frame"], "sq_table": site["frame_table"] + 0x8C,
               "old24_guard": site["quality_hook"] + 4, "remote_current": 0x312208E,
               "new_uid": layout["chunks"][C.REMOTE_CHUNK]["offset"] + C.REMOTE_TABLE_OFFSET + 40,
               "new_dispatch": layout["chunks"][C.QUALITY_CHUNK]["offset"] + 4}
    broken = bytearray(candidate)
    broken[offsets[where]] ^= 1
    with pytest.raises(ValueError, match="readback|protected"):
        C.verify(original, bytes(broken), layout, IDS)


def test_component_allows_independent_menu_support_edits(linked):
    original, candidate, layout = linked
    changed = bytearray(candidate)
    struct.pack_into("<I", changed, 0x37E5FAC, 1)  # Integration owns HS30 model support.
    assert C.verify(original, bytes(changed), layout, IDS)["status"] == "PASS"


def test_layout_permission_and_supplied_uid_mismatches_fail_closed(linked):
    original, candidate, layout = linked
    bad = dict(layout, chunks=dict(layout["chunks"]))
    bad["chunks"][C.REMOTE_CHUNK] = dict(bad["chunks"][C.REMOTE_CHUNK], permission="RW")
    with pytest.raises(ValueError, match="allocation"):
        C.connect(original, bad, IDS)
    with pytest.raises(ValueError, match="readback"):
        C.verify(original, candidate, layout, {2: IDS[2] + 2, 3: IDS[3] + 2})
    bad["chunks"][C.REMOTE_CHUNK] = dict(layout["chunks"][C.REMOTE_CHUNK], va=0x8000000)
    with pytest.raises(ValueError, match="allocation"):
        C.connect(original, bad, IDS)
