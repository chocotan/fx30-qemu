"""Local CP CPU evidence; optional Unicorn/private firmware tests skip explicitly."""
import hashlib
import importlib.util
import os
from pathlib import Path
import sys

import pytest

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import fx30_cp_cpu as cp


def test_unpinned_image_rejected_before_optional_engine():
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        cp.CpCpu(b"unknown CP")
    for digest in (None, "", "g" * 64, "A" * 64):
        with pytest.raises(ValueError, match="expected SHA-256"):
            cp.CpCpu(b"unknown CP", expected_sha256=digest)


def test_file_input_rejects_directories_devices_and_wrong_size(tmp_path):
    with pytest.raises(ValueError, match="regular file"):
        cp.CpCpu.from_path(tmp_path)
    if Path("/dev/null").exists():
        with pytest.raises(ValueError, match="regular file"):
            cp.CpCpu.from_path("/dev/null")
    sample = tmp_path / "wrong-cp.bin"
    sample.write_bytes(b"unknown CP")
    with pytest.raises(ValueError, match="file size mismatch"):
        cp.CpCpu.from_path(sample)


def test_memory_range_requires_the_whole_access():
    assert cp.inside(0x1000, 4, [(0x1000, 0x1004)])
    assert not cp.inside(0x1000, 5, [(0x1000, 0x1004)])
    assert not cp.inside(0xFFF, 1, [(0x1000, 0x1004)])
    assert not cp.inside(0x1000, 0, [(0x1000, 0x1004)])


@pytest.fixture(scope="module")
def original():
    default = Path(__file__).resolve().parents[4] / "scratch/fx30-qemu-work/menu-root/cp/cpapp-b.bin"
    path = Path(os.environ.get("FX30_CPAPP", default))
    if not path.is_file():
        pytest.skip("private original CP unavailable; set FX30_CPAPP to cpapp-b.bin")
    image = path.read_bytes()
    assert hashlib.sha256(image).hexdigest() == cp.SOURCE_SHA256
    return image


@pytest.fixture(scope="module")
def engine(original):
    pytest.importorskip("unicorn", reason="optional Unicorn missing; install unicorn==2.1.4 for local CP CPU tests")
    return cp.CpCpu(original)


def test_derived_input_requires_its_own_exact_digest(original):
    changed = bytearray(original)
    changed[-1] ^= 1
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        cp.CpCpu(changed)
    derived = cp.CpCpu(changed, expected_sha256=hashlib.sha256(changed).hexdigest())
    assert derived.sha256 != cp.SOURCE_SHA256
    assert hashlib.sha256(original).hexdigest() == cp.SOURCE_SHA256


def test_wrong_base_or_layout_rejected_even_if_explicitly_pinned(original):
    for address in (cp.CP_BASE + 12, 0x1038904, 0x1038904 + 261 * 4,
                    cp.PATCH_TABLE, cp.MODE_COLUMNS):
        changed = bytearray(original)
        offset = address - cp.CP_BASE
        changed[offset:offset + 4] = b"\xff" * 4
        with pytest.raises(ValueError):
            cp.CpCpu(changed, expected_sha256=hashlib.sha256(changed).hexdigest())


def test_all_original_modes_execute_and_match_existing_host_reconstruction(engine, original):
    pytest.importorskip("capstone", reason="existing sensor inspector uses optional Capstone")
    spec = importlib.util.spec_from_file_location("fx30_sensor_host", TOOLS / "inspect-fx30-sensor.py")
    sensor = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sensor)
    baseline = {va: original[va - cp.CP_BASE + 2] for va in engine.descriptors}
    patches = [(engine.u32(cp.PATCH_TABLE + i * 20) - 2,
                engine._region(cp.PATCH_TABLE + i * 20 + 4, 16)) for i in range(154)]
    assert engine.modes == sensor.MODE_IDS
    for index, mode in enumerate(sensor.MODE_IDS):
        lookup = engine.lookup_mode(mode)
        assert lookup["trap"] == "method_return" and lookup["index"] == index
        assert lookup["executed_ranges"] == [list(cp.LOOKUP)]
        actual = engine.stage_mode(mode)
        assert actual["trap"] == "before_post_patcher_business_call"
        assert actual["stop_va"] == cp.SELECTOR[1]
        assert actual["controller_mode"] == mode and actual["index"] == index
        assert actual["descriptor_write_count"] == 154
        assert actual["executed_ranges"] == [list(cp.LOOKUP), list(cp.PATCHER), list(cp.SELECTOR)]
        assert len(actual["descriptors"]) == 265
        column = engine.u32(cp.MODE_COLUMNS + index * 4)
        expected = sensor.apply_mode(baseline, patches, column)
        for descriptor in actual["descriptors"]:
            va = descriptor["va"]
            source = engine._region(va, 4)
            assert bytes.fromhex(descriptor["raw"]) == source[:2] + bytes([expected[va]]) + source[3:]
        duplicates = [d for d in actual["descriptors"] if d["command"] == 2]
        assert [d["va"] for d in duplicates] == [0x1123DEC, 0x1124208]
        assert sum(d["list"] == "late" for d in actual["descriptors"]) == 4
    assert hashlib.sha256(original).hexdigest() == cp.SOURCE_SHA256


def test_direct_original_patcher_matches_selector_prefix(engine):
    direct = engine.patch_mode_index(19)
    via_selector = engine.stage_mode(0x5002)
    assert direct["trap"] == "method_return" and direct["descriptor_write_count"] == 154
    assert direct["descriptors"] == via_selector["descriptors"]
    assert via_selector["descriptors"][0]["raw"] == "01000400"
    assert engine.stage_mode(0x880)["descriptors"][0]["data"] == 15
    assert engine.stage_mode(0xA000)["descriptors"][0]["data"] == 1
    assert engine.stage_mode(0xA100)["descriptors"][0]["data"] == 2


def test_cp_data_and_fixtures_default_to_read_only(engine):
    import unicorn as uc

    cpu, _ = engine._execute(cp.SELECTOR[0], cp.CONTROLLER, 0x5002, selector=True, patcher=True)
    regions = list(cpu.mem_regions())

    def permissions(address):
        return next(flags for start, end, flags in regions if start <= address <= end)

    for address in (cp.CP_BASE, cp.MODE_TABLE, cp.MODE_COLUMNS, cp.PATCH_TABLE,
                    cp.PARAMS, cp.REQUEST, cp.RAM + 0x3000):
        assert permissions(address) == uc.UC_PROT_READ
    for start, _ in (cp.LOOKUP, cp.PATCHER, cp.SELECTOR):
        assert permissions(start) == uc.UC_PROT_READ | uc.UC_PROT_EXEC
    assert permissions(cp.DESCRIPTOR_START) == uc.UC_PROT_READ | uc.UC_PROT_WRITE
    assert not any(flags & uc.UC_PROT_EXEC and flags & uc.UC_PROT_WRITE
                   for _, _, flags in regions)


def test_only_descriptor_data_bytes_allow_cpu_writes(original, engine):
    changed = bytearray(original)
    offset = cp.PATCHER[0] - cp.CP_BASE
    changed[offset:offset + 4] = bytes.fromhex("01707047")  # STRB r1,[r0]; BX LR.
    derived = cp.CpCpu(changed, expected_sha256=hashlib.sha256(changed).hexdigest())
    for address in (cp.DESCRIPTOR_START, cp.DESCRIPTOR_END - 4):
        for byte_offset in range(4):
            if byte_offset == 2:
                cpu, result = derived._execute(cp.PATCHER[0], address + byte_offset, 0x5A, patcher=True)
                assert result["trap"] == "method_return"
                assert bytes(cpu.mem_read(address + byte_offset, 1)) == b"\x5a"
            else:
                with pytest.raises(cp.CpExecutionError, match="unexpected memory write"):
                    derived._execute(cp.PATCHER[0], address + byte_offset, 0x5A, patcher=True)
    for address in (cp.CP_BASE, cp.MODE_TABLE, cp.PATCH_TABLE,
                    cp.CONTROLLER + 0x540, 0xF4800340):
        with pytest.raises(cp.CpExecutionError, match="unexpected memory write|unmapped/protected memory"):
            derived._execute(cp.PATCHER[0], address, 0x5A, patcher=True)
    with pytest.raises(cp.CpExecutionError, match="unmapped/protected memory"):
        derived._execute(0xF4800340, 0, 0, patcher=True)


def test_lookup_missing_mode_runs_original_ff_return(engine):
    for mode in (0, 1, 0x1234, 0xFFFFFFFF):
        assert engine.lookup_mode(mode)["index"] == 0xFF
        with pytest.raises(ValueError, match="must exist"):
            engine.stage_mode(mode)
    for mode in (-1, 1 << 32, True, "0x5002"):
        with pytest.raises(ValueError, match="u32"):
            engine.lookup_mode(mode)
    for index in (-1, 31, True):
        with pytest.raises(ValueError, match="index outside"):
            engine.patch_mode_index(index)


@pytest.fixture(scope="module")
def movie_derived(original, engine):
    changed = bytearray(original)
    offset = 0x46BD64 - cp.CP_BASE
    assert changed[offset:offset + 8] == bytes.fromhex("4ff408614ff40866")
    changed[offset:offset + 8] = bytes.fromhex("45f2020145f20206")
    return cp.CpCpu(changed, expected_sha256=hashlib.sha256(changed).hexdigest())


@pytest.mark.parametrize("a1", [2, 3])
def test_movie_patch_changes_real_capability_query_and_return(engine, movie_derived, original, a1):
    source = engine.movie_mapper(0, a1, 0, 0)
    derived = movie_derived.movie_mapper(0, a1, 0, 0)
    for actual, expected in ((source, 0x880), (derived, 0x5002)):
        assert actual["trap"] == "method_return" and actual["stop_va"] == cp.RETURN_TRAP
        assert actual["mode_id"] == expected
        assert actual["capability_queries"] == [expected]
        assert actual["descriptor_write_count"] == 0
        assert actual["blocked_mode"] == 0
        assert actual["executed_ranges"] == [list(bounds) for bounds in
            (cp.LOOKUP, cp.MOVIE_MAPPER, cp.CONTROLLER_GETTER, cp.CAPABILITY_WRAPPER, cp.CAPABILITY)]
    assert hashlib.sha256(original).hexdigest() == cp.SOURCE_SHA256


def test_movie_original_capability_keeps_debug_block_and_fallback(engine, movie_derived):
    blocked = movie_derived.movie_mapper(0, 2, 0, 0, blocked_mode=0x5002)
    assert blocked["trap"] == "method_return" and blocked["mode_id"] == 0x820
    assert blocked["blocked_mode"] == 0x5002
    assert blocked["capability_queries"] == [0x5002, 0x820]
    original = engine.movie_mapper(0, 2, 0, 0, blocked_mode=0x880)
    assert original["mode_id"] == 0x820 and original["capability_queries"] == [0x880, 0x820]
    assert engine.movie_mapper(0, 2, 0, 0, blocked_mode=0x5002)["mode_id"] == 0x880
    assert movie_derived.movie_mapper(0, 2, 0, 0)["mode_id"] == 0x5002


@pytest.mark.parametrize("args", [(0, 1, 0, 0), (0, 4, 0, 0), (0, 2, 0, 2)])
def test_movie_patch_preserves_other_branches(engine, movie_derived, args):
    source = engine.movie_mapper(*args)
    derived = movie_derived.movie_mapper(*args)
    assert source == derived
    assert 0x5002 not in source["capability_queries"]


@pytest.mark.parametrize("args,prefix", [
    ((1, 2, 0, 0), [0x581, 0x521, 0x881, 0x821]),
    ((0, 2, 1, 0), [0x524]),
    ((0, 2, 2, 0), [0x525]),
])
def test_movie_unavailable_early_candidates_fall_through_to_patched_branch(engine, movie_derived, args, prefix):
    source = engine.movie_mapper(*args)
    derived = movie_derived.movie_mapper(*args)
    assert source["capability_queries"] == prefix + [0x880]
    assert derived["capability_queries"] == prefix + [0x5002]
    assert source["mode_id"] == 0x880 and derived["mode_id"] == 0x5002
    assert source["trap"] == derived["trap"] == "method_return"


def test_movie_rejection_stops_before_logger_without_a_fabricated_mode(engine, movie_derived):
    for harness in (engine, movie_derived):
        rejected = harness.movie_mapper(0, 0, 0, 0)
        assert rejected["trap"] == "movie_mapper_rejected"
        assert rejected["stop_va"] == cp.MOVIE_REJECT
        assert rejected["mode_id"] is None and rejected["capability_queries"] == []
        assert rejected["descriptor_write_count"] == 0


def test_movie_arguments_reject_non_u32_and_non_u16_values(engine):
    for invalid in (-1, 1 << 32, True, "2"):
        for index in range(4):
            args = [0, 2, 0, 0]
            args[index] = invalid
            with pytest.raises(ValueError, match="four u32"):
                engine.movie_mapper(*args)
    for invalid in (-1, 1 << 16, True, "5002"):
        with pytest.raises(ValueError, match="u16"):
            engine.movie_mapper(0, 2, 0, 0, blocked_mode=invalid)


def test_movie_fixtures_and_code_remain_read_only_to_cpu(engine):
    import unicorn as uc

    cpu, result = engine._execute(cp.MOVIE_MAPPER[0], 0, 2, movie=True, blocked_mode=0x880)
    regions = list(cpu.mem_regions())
    for address in (cp.CONTROLLER_SLOT, cp.BLOCKED_MODE, cp.CONTROLLER, cp.PARAMS, cp.MODE_TABLE):
        assert next(flags for start, end, flags in regions if start <= address <= end) == uc.UC_PROT_READ
    assert not any(flags & uc.UC_PROT_EXEC and flags & uc.UC_PROT_WRITE
                   for _, _, flags in regions)
    assert result["r0"] == 0x820
    assert bytes(cpu.mem_read(cp.CONTROLLER_SLOT, 4)) == cp.CONTROLLER.to_bytes(4, "little")
    assert bytes(cpu.mem_read(cp.BLOCKED_MODE, 2)) == b"\x80\x08"


@pytest.mark.parametrize("address,code,reason", [
    (cp.CAPABILITY[0], "0160", "unexpected memory write"),
    (cp.CAPABILITY[0], "8068", "unexpected memory read"),
    (cp.CAPABILITY[0], "4df8441d", "unexpected memory write"),
    (cp.CAPABILITY[0], "fee7", "instruction budget exhausted"),
    (cp.MOVIE_REJECT, "fee7", None),
])
def test_movie_execution_keeps_memory_and_instruction_contract(original, engine, address, code, reason):
    changed = bytearray(original)
    offset = address - cp.CP_BASE
    replacement = bytes.fromhex(code)
    changed[offset:offset + len(replacement)] = replacement
    derived = cp.CpCpu(changed, expected_sha256=hashlib.sha256(changed).hexdigest(), instruction_limit=128)
    if reason:
        with pytest.raises(cp.CpExecutionError, match=reason):
            derived.movie_mapper(0, 2, 0, 0)
    else:
        assert derived.movie_mapper(0, 0, 0, 0)["trap"] == "movie_mapper_rejected"


def test_movie_virtual_dispatch_is_checked(original, engine):
    changed = bytearray(original)
    offset = cp.VTABLE + 0xBC - cp.CP_BASE
    changed[offset:offset + 4] = (cp.LOOKUP[0] | 1).to_bytes(4, "little")
    derived = cp.CpCpu(changed, expected_sha256=hashlib.sha256(changed).hexdigest())
    with pytest.raises(ValueError, match="capability virtual dispatch"):
        derived.movie_mapper(0, 2, 0, 0)


@pytest.mark.parametrize("code,reason", [
    (bytes.fromhex("16e0"), "unexpected PC/ISA"),  # Branch just beyond the permitted patcher.
    (bytes.fromhex("0068"), "unexpected memory read"),
    (bytes.fromhex("0160"), "unexpected memory write"),
    (bytes.fromhex("00200068"), "unmapped/protected memory"),
    (bytes.fromhex("7847"), "unexpected PC/ISA"),  # BX PC would enter ARM mode.
    (bytes.fromhex("fee7"), "instruction budget exhausted"),
])
def test_explicit_derived_faults_fail_without_stubs(original, engine, code, reason):
    changed = bytearray(original)
    offset = cp.PATCHER[0] - cp.CP_BASE
    changed[offset:offset + len(code)] = code
    derived = cp.CpCpu(changed, expected_sha256=hashlib.sha256(changed).hexdigest(), instruction_limit=8)
    with pytest.raises(cp.CpExecutionError, match=reason):
        derived.patch_mode_index(19)
    assert hashlib.sha256(original).hexdigest() == cp.SOURCE_SHA256
