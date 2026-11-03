"""Host-only checks for the isolated HS shared-query patch; never starts a VM."""
import os
import struct
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import fx30_hevc_matching as M
from fx30_elf import extend
from fx30_elf_edits import apply_existing


def signed(value, bits):
    return value - (1 << bits) if value & (1 << (bits - 1)) else value


def run_dispatch(code, base, rate, quality):
    """Bounded integer/branch evaluation until original code is reached."""
    registers = [0xABCD00000000 + i for i in range(32)]
    registers[0], registers[22], registers[29] = quality, rate, 0x70001000
    before = registers[:]
    pc, zero, carry = base, False, False
    for _ in range(24):
        if not base <= pc < base + len(code):
            return pc, registers, before
        word, = struct.unpack_from("<I", code, pc - base)
        next_pc = pc + 4
        if word == 0x51000AC1:
            registers[1] = (registers[22] - 2) & 0xFFFFFFFF
        elif word == 0x51001000:
            registers[0] = (registers[0] - 4) & 0xFFFFFFFF
        elif word & 0xFFC0001F == 0x7100001F:
            left, right = registers[(word >> 5) & 31] & 0xFFFFFFFF, (word >> 10) & 0xFFF
            zero, carry = left == right, left >= right
        elif word & 0xFF000010 == 0x54000000:
            take = {0: zero, 8: carry and not zero}[word & 15]
            if take:
                next_pc = pc + signed((word >> 5) & 0x7FFFF, 19) * 4
        elif word & 0xFC000000 == 0x14000000:
            next_pc = pc + signed(word & 0x3FFFFFF, 26) * 4
        elif word == 0x910203A1:
            registers[1] = registers[29] + 0x80
        elif word == 0x52801180:
            registers[0] = 140
        elif word != 0xD503201F:
            raise AssertionError(f"unexpected query instruction {word:#x}")
        pc = next_pc
    raise AssertionError("query dispatcher did not leave its bounded code")


@pytest.fixture(scope="module")
def linked():
    default = Path(__file__).resolve().parents[4] / "scratch/fx30-qemu-work/usr/lib/appFw.so"
    path = Path(os.environ.get("APPFW_ORIGINAL", default))
    if not path.is_file():
        pytest.skip("pinned private FX30 sample unavailable; set APPFW_ORIGINAL")
    original = path.read_bytes()
    chunks, relatives = M.prepare(original)
    stored, layout = extend(original, chunks, relatives)
    edits, retargets = M.connect(original, layout)
    assert len(edits) == 3 and not retargets
    candidate, _ = apply_existing(original, stored, layout, edits, retargets)
    return original, candidate, layout


def test_rejects_unpinned_source_before_parse():
    with pytest.raises(ValueError, match="SHA-256"):
        M.prepare(b"not the pinned Sony ELF")


def test_out_of_range_long_branches_are_rejected():
    with pytest.raises(ValueError, match="128 MiB"):
        M._code(0x20000000)


def test_new_rate_quality_matrix_and_unchanged_old_sub():
    base = 0x9DD1000
    code = M._code(base)
    assert len(code) == M.CODE_SIZE
    for rate in (*range(10), 0xFFFFFFFF):
        for quality in (*range(33), 0xFFFFFFFF):
            target, regs, before = run_dispatch(code, base, rate, quality)
            assert regs[2:] == before[2:]
            if rate not in (2, 3) or quality in (17, 24, 27):
                assert target == M.HOOK + 4
                assert regs[0] == (quality - 4) & 0xFFFFFFFF
            elif quality == 14:
                assert target == M.HS422_TAIL
                assert regs[0] == 140 and regs[1] == before[29] + 0x80
            else:
                assert target == M.QUALITY_FAIL and regs[0] == quality


def test_pinned_preimages_and_linked_eight_query_cases(linked):
    original, candidate, layout = linked
    evidence = M.verify(original, candidate, layout)
    assert evidence["query_patch_verified"] is True
    assert evidence["encoder_matching_verified"] is False
    assert evidence["recording_verified"] is False
    assert original[M.RATE_TABLE:M.RATE_TABLE + 7] == bytes.fromhex("53530a0a510000")
    assert candidate[M.RATE_TABLE:M.RATE_TABLE + 7] == bytes.fromhex("53535151510000")
    old_seed = dict(struct.iter_unpack("<ii", original[M.BITRATE_SEED:M.BITRATE_SEED_END]))
    pos = layout["chunks"][M.CHUNK]
    code = candidate[pos["offset"]:pos["offset"] + pos["size"]]
    for rate in (2, 3):
        assert 0x2E6C174 + struct.unpack_from("<b", candidate, M.RATE_TABLE + rate)[0] * 4 == M.HS24_LOAD
        for quality, expected in {14:(140,7,37),17:(100,5,12),24:(50,5,14),27:(30,5,41)}.items():
            target, regs, _ = run_dispatch(code, pos["va"], rate, quality)
            mbps, comb, normalized_quality = expected
            assert old_seed[mbps] == normalized_quality
            if quality == 14:
                assert target == M.HS422_TAIL and regs[0] == mbps
                assert comb == 7
            else:
                assert target == M.HOOK + 4
                delta = struct.unpack_from("<b", candidate, 0x398D654 + regs[0])[0]
                leaf = 0x2E6C19C + delta * 4
                assert leaf == {17:0x2E6C340,24:0x2E6C358,27:0x2E6C364}[quality]
                add, mov, branch = struct.unpack_from("<III", candidate, leaf)
                assert add == 0x910203A1 and mov & 0xFFE0001F == 0x52800000
                assert (mov >> 5) & 0xFFFF == mbps
                assert branch & 0xFC000000 == 0x14000000
                assert leaf + 8 + signed(branch & 0x3FFFFFF, 26) * 4 == 0x2E6C2F8
                assert comb == 5
    # The entire original SQ half and final rational-frame branch remain byte-identical.
    assert candidate[M.ENTRY:0x2E6BF88] == original[M.ENTRY:0x2E6BF88]
    assert candidate[0x2E6CE50:M.END] == original[0x2E6CE50:M.END]


@pytest.mark.parametrize("where", ["rate_guard", "quality_guard", "quality_table", "sq",
                                  "frame_tail", "seed", "hs422_tail", "new_code"])
def test_readback_rejects_guard_sq_frame_or_parameter_data_corruption(linked, where):
    original, candidate, layout = linked
    offsets = {"rate_guard": 0x2E6C154, "quality_guard": M.HOOK + 4,
               "quality_table": 0x398D654, "sq": M.ENTRY + 0x84,
               "frame_tail": 0x2E6CE64, "seed": M.BITRATE_SEED + 11 * 8 + 4,
               "hs422_tail": M.HS422_TAIL + 4,
               "new_code": layout["chunks"][M.CHUNK]["offset"] + 4}
    broken = bytearray(candidate)
    broken[offsets[where]] ^= 1
    with pytest.raises(ValueError, match="readback|protected"):
        M.verify(original, bytes(broken), layout)


def test_verify_allows_independent_producer_component_changes(linked):
    original, candidate, layout = linked
    changed = bytearray(candidate)
    changed[0x3932622] = 15
    assert M.verify(original, bytes(changed), layout)["status"] == "PASS"


def test_layout_rejects_writable_or_old_memory_allocation(linked):
    original, _, layout = linked
    bad = dict(layout, chunks=dict(layout["chunks"]))
    bad["chunks"][M.CHUNK] = dict(layout["chunks"][M.CHUNK], permission="RW")
    with pytest.raises(ValueError, match="allocation"):
        M.connect(original, bad)
    bad["chunks"][M.CHUNK] = dict(layout["chunks"][M.CHUNK], va=0x8000000)
    with pytest.raises(ValueError, match="allocation"):
        M.connect(original, bad)
