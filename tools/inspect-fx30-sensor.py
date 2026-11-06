#!/usr/bin/env python3
"""Read-only FX30 CP mode/descriptor and AV fixed-geometry evidence; no execution.

Run from any directory. Inputs must match the original firmware hashes. JSON goes
only to stdout; this tool has no firmware-write, patch, device, or VM operation.
"""
import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import struct
import sys

from capstone import Cs, CS_ARCH_ARM, CS_ARCH_ARM64, CS_MODE_ARM, CS_MODE_THUMB

PROJECT = Path(__file__).resolve().parents[3]
CP_BASE = 0x108000
AV_BASE = 0xFFFFFFC001000000
SAMPLES = {
    "cp": ("menu-root/cp/cpapp-b.bin", "2877ba56332e9157bfea7610b2ac8561e6edfbea9c26ff8bafa0531f8fe3a247"),
    "av": ("menu-root/system/av-cam.bin", "35a17d2db0131a1c2a83f29a11722b69924ea70eae801ff69d343cecddded8a3"),
    "ap": ("usr/lib/appFw.so", "72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883"),
}
MODE_IDS = [0x7E0, 0x7E2, 0x820, 0x830, 0x880, 0x890, 0x8C0, 0x8D0,
            0xAA0, 0xAE0, 0xB20, 0xBC0, 0x2820, 0x2830, 0x28C0, 0x28D0,
            0x5C0, 0x5D0, 0x5000, 0x5002, 0x5020, 0x5200, 0x5220, 0x5400,
            0x8000, 0xA000, 0xA100, 0xC000, 0xC100, 0xE000, 0xE010]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def region(data, offset, length):
    require(offset >= 0 and length >= 0 and offset + length <= len(data),
            f"out-of-range read: {offset:#x}+{length:#x}")
    return data[offset:offset + length]


def unpack(data, fmt, offset):
    return struct.unpack(fmt, region(data, offset, struct.calcsize(fmt)))


def zstring(data, offset):
    end = data.find(b"\0", offset)
    require(0 <= offset <= end, f"invalid string at {offset:#x}")
    return data[offset:end].decode("ascii")


def pointers(data, offset, base, limit):
    """Bounded, null-terminated raw firmware pointer array."""
    result = []
    for i in range(limit + 1):
        pointer, = unpack(data, "<I", offset + i * 4)
        if pointer == 0:
            return result
        region(data, pointer - base, 4)
        result.append(pointer)
    raise ValueError("pointer table lacks a terminator within its proven bound")


def instructions(data, base, isa, checks):
    decoder = Cs(isa, CS_MODE_THUMB if isa == CS_ARCH_ARM else CS_MODE_ARM)
    result = {}
    for offset, expected in checks.items():
        insn = next(decoder.disasm(region(data, offset, 4), base + offset), None)
        require(insn is not None, f"cannot decode {offset:#x}")
        actual = (insn.mnemonic, insn.op_str)
        require(actual == expected, f"instruction mismatch at {offset:#x}: {actual}")
        result[hex(offset)] = {"va": hex(insn.address), "asm": " ".join(actual),
                               "bytes": insn.bytes.hex()}
    return result


def span(name, data, offset, length):
    return {"name": name, "file_offset": hex(offset), "length": hex(length),
            "sha256": hashlib.sha256(region(data, offset, length)).hexdigest()}


def apply_mode(baseline, patches, column):
    result = dict(baseline)
    for descriptor, values in patches:
        require(descriptor in result and 0 <= column < len(values), "invalid mode patch")
        result[descriptor] = values[column]
    return result


def line_period(record, clock):
    """Exact host arithmetic for CP 0x8e991a; clock units are not assumed."""
    whole, = unpack(record, "<I", 0)
    sign, denominator, numerator = unpack(record, "<bBB", 8)
    require(clock > 0, "zero timing clock")
    correction = Fraction(sign * numerator, denominator) if denominator and numerator else Fraction(0)
    return Fraction(whole, clock) + correction / clock


def rational(value):
    return {"numerator": value.numerator, "denominator": value.denominator,
            "decimal": float(value)}


def inspect(work):
    identity = {}
    images = {}
    for key, (relative, expected) in SAMPLES.items():
        path = work / relative
        if key == "ap":
            digest = hashlib.sha256()
            with path.open("rb") as source:
                for block in iter(lambda: source.read(1024 * 1024), b""):
                    digest.update(block)
            actual = digest.hexdigest()
        else:
            images[key] = path.read_bytes()
            actual = hashlib.sha256(images[key]).hexdigest()
        require(actual == expected, f"unexpected {key} image SHA-256: {actual}")
        identity[key] = {"path": str(path), "sha256": actual}
    cp, av = images["cp"], images["av"]
    u16 = lambda va: unpack(cp, "<H", va - CP_BASE)[0]
    u32 = lambda va: unpack(cp, "<I", va - CP_BASE)[0]
    require(u32(CP_BASE + 12) == CP_BASE + 12, "CP entry literal/base mismatch")
    require(unpack(av, "<Q", 0)[0] == AV_BASE + 0x58, "AV vector/base mismatch")
    controller = "N6Camera6Imager6IMX68419C_ImagerCtrl_IMX684E"
    params = "N6Camera6Imager21ImagerDrvParam_IMX684E"
    require(zstring(cp, 0xB07EF0) == controller, "controller RTTI mismatch")
    require(zstring(cp, 0xB07F20) == params, "parameter RTTI mismatch")
    require(u32(0xD12068) == 0xC0FEF0 and u32(0xD10C48) == 0xD12064,
            "controller typeinfo/vtable chain mismatch")
    require(u32(0xD120A4) == 0xC0FF20 and u32(0xD12074) == 0xD120A0,
            "parameter typeinfo/vtable chain mismatch")
    require([u32(0xD10D68 + i * 4) for i in range(31)] == MODE_IDS,
            "FX30 mode IDs mismatch")
    require(u32(0xD10C4C + 0x20) == 0x8E8A4F and
            u32(0xD10C4C + 0xF4) == 0x352C25 and
            u32(0xD10C4C + 0xF8) == 0x8E8219 and
            u32(0xD10C4C + 0x40) == 0x35388D,
            "mode/read virtual dispatch mismatch")

    send = pointers(cp, 0x1038904 - CP_BASE, CP_BASE, 261)
    late = pointers(cp, 0x10388F0 - CP_BASE, CP_BASE, 4)
    require(len(send) == 261 and len(late) == 4, "send-array bound mismatch")
    ordered = send + late
    require(len(set(ordered)) == 265, "descriptor pointer lists unexpectedly overlap")
    # Command 0002 occurs twice; descriptor addresses preserve both occurrences.
    baseline = {va: region(cp, va - CP_BASE + 2, 1)[0] for va in ordered}
    repeated = Counter(u16(va) for va in ordered)
    require({key: count for key, count in repeated.items() if count > 1} == {2: 2},
            "repeated command inventory mismatch")
    columns = [u32(0x1039938 + i * 4) for i in range(31)]
    require(set(columns) == set(range(14)), "unexpected used mode columns")
    patches = []
    for i in range(155):
        va = 0x1038D1C + i * 20
        pointer = u32(va)
        if pointer == 0:
            break
        require(pointer - 2 in baseline, f"patch target not in either send array: {pointer:#x}")
        patches.append((pointer - 2, region(cp, va - CP_BASE + 4, 16)))
    require(len(patches) == 154 and pointer == 0, "patch-table bound mismatch")
    require(len({command for command, _ in patches}) == 154, "duplicate patch target")

    modes, staged = [], {}
    for i, mode in enumerate(MODE_IDS):
        va = 0xE0278A + i * 0x26
        width, height = u16(va + 8), u16(va + 0x1A)
        commands = apply_mode(baseline, patches, columns[i])
        staged[mode] = commands
        command_0001 = commands[0x1123DE8]
        modes.append({"index": i, "mode_id": f"0x{mode:04x}", "main_frame_va": hex(va),
                      "width": width, "height": height, "exact_3_to_2": width * 2 == height * 3,
                      "patch_column": columns[i], "staged_command_0001": command_0001,
                      "raw_cs_record": region(cp, 0xD11050 - CP_BASE + i * 28, 28).hex(),
                      "raw_timing_pair": region(cp, 0xD11528 - CP_BASE + i * 24, 24).hex()})
    require([(modes[i]["width"], modes[i]["height"]) for i in (19, 25, 26)] ==
            [(3096, 2064), (6192, 4128), (6192, 4128)], "3:2 frame records mismatch")
    require([staged[m][0x1123DE8] for m in (0x880, 0x5002, 0xA000, 0xA100)] == [15, 4, 1, 2],
            "mode command reconstruction mismatch")
    differences = {}
    for before, after, count in [(0x880, 0xA000, 109), (0xA000, 0xA100, 95), (0x5002, 0xA000, 108)]:
        diff = {f"0x{u16(key):04x}": [staged[before][key], staged[after][key]]
                for key in ordered if staged[before][key] != staged[after][key]}
        require(len(diff) == count, "mode-difference reconstruction mismatch")
        differences[f"0x{before:04x}_to_0x{after:04x}"] = {"count": count, "commands": diff}

    candidate_index = MODE_IDS.index(0x5002)
    sampling = {}
    for mode in (0x5002, 0xA000, 0xA100):
        index = MODE_IDS.index(mode)
        cs_record = region(cp, 0xD11050 - CP_BASE + index * 28, 28)
        sampling[hex(mode)] = {"cs_source_va": hex(0xD11050 + index * 28),
            "axis_0_pair_in_drv_record": [cs_record[4], 1],
            "axis_1_pair_in_drv_record": [cs_record[5], 1],
            "full_fov_physical_semantics_verified": False}
    timing_banks = []
    clock = u16(0xE02786 + 2)
    require(clock == 72, "unexpected source timing clock value")
    for bank, address in enumerate((0xD11528, 0xD11810)):
        va = address + candidate_index * 24
        record = region(cp, va - CP_BASE, 12)
        require(record == region(cp, va - CP_BASE + 12, 12), "timing pair halves differ")
        vertical_count = unpack(record, "<I", 4)[0]
        cycle = line_period(record, clock)
        frame = cycle * vertical_count
        timing_banks.append({"bank": bank, "source_va": hex(va), "raw_half": record.hex(),
            "whole": unpack(record, "<I", 0)[0], "vertical_count": vertical_count,
            "signed_adjust": unpack(record, "<b", 8)[0], "denominator": record[9], "numerator": record[10],
            "source_clock_field": clock, "source_clock_va": "0xe02788",
            "line_period_in_source_clock_units": rational(cycle),
            "frame_period_in_source_clock_units": rational(frame),
            "rate_if_source_units_are_microseconds": rational(Fraction(1000000, 1) / frame),
            "physical_units_and_runtime_cadence_verified": False})
    require([x["frame_period_in_source_clock_units"] for x in timing_banks] ==
            [rational(Fraction(50050, 3)), rational(Fraction(20000, 1))], "5002 nominal timing mismatch")
    candidate_commands = {}
    for label, table in (("main", send), ("late", late)):
        candidate_commands[label] = [{"descriptor_va": hex(va), "command": f"0x{u16(va):04x}",
            "data": staged[0x5002][va], "extra": region(cp, va - CP_BASE + 3, 1)[0]} for va in table]

    cp_checks = instructions(cp, CP_BASE, CS_ARCH_ARM, {
        0x8E78B6 - CP_BASE: ("movs", "r1, #0x1f"),
        0x8E5AD4 - CP_BASE: ("ldr", "r2, [r1, #0x20]"),
        0x352C70 - CP_BASE: ("ldr.w", "r2, [r0, #0xf8]"),
        0x8E822C - CP_BASE: ("ldr.w", "r1, [r2, r1, lsl #2]"),
        0x8E823C - CP_BASE: ("strb", "r3, [r0]"),
        0x354266 - CP_BASE: ("mla", "r2, r4, r0, sb"),
        0x8E98DE - CP_BASE: ("movs", "r2, #0x26"),
        0x8E98E2 - CP_BASE: ("add.w", "r0, sb, #0x28"),
        0x8E8124 - CP_BASE: ("ldrb", "r2, [r1, #2]"),
        0x8E8126 - CP_BASE: ("ldrh", "r1, [r1]"),
        0x8E8618 - CP_BASE: ("strb", "r1, [r3]"),
        0x8E861E - CP_BASE: ("strb.w", "r2, [ip]"),
        0x352658 - CP_BASE: ("bl", "#0x8e76ba"),
        0x8E76CC - CP_BASE: ("movw", "r2, #0x340"),
        0x8E76D0 - CP_BASE: ("movt", "r2, #0xf480"),
        0x8E76DA - CP_BASE: ("str", "r3, [r2], #4"),
        0x8E6A96 - CP_BASE: ("cmp.w", "r0, #0xa000"),
        0x354E08 - CP_BASE: ("ldrb", "r2, [r1, #4]"),
        0x354E12 - CP_BASE: ("strb", "r2, [r0, #6]"),
        0x8E991A - CP_BASE: ("ldrh.w", "ip, [r1, #2]"),
        0x8E9928 - CP_BASE: ("ldrsb.w", "r0, [r0, #8]"),
        0x8E995A - CP_BASE: ("vdiv.f64", "d0, d0, d2"),
        0x8E996E - CP_BASE: ("vmla.f64", "d1, d2, d0"),
        0x8E9972 - CP_BASE: ("vdiv.f64", "d0, d1, d3"),
    })
    av_checks = instructions(av, AV_BASE, CS_ARCH_ARM64, {
        0x2245AC: ("mov", "w16, #0x90"),
        0x2245B8: ("add", "x18, x18, #0x758"),
        0x224630: ("ldrh", "w5, [x5, #0x7e]"),
        0x224640: ("ldrh", "w5, [x5, #0x80]"),
        0x2246D4: ("cmp", "x0, #0x2b1"),
    })
    dimensions, stream_types, three_to_two = Counter(), Counter(), []
    for i in range(689):
        row = 0x392758 + i * 0x90
        stream, = unpack(av, "<I", row)
        width, height = unpack(av, "<HH", row + 0x7E)
        type_pointer, = unpack(av, "<Q", 0x3303D0 + stream * 8)
        stream_name = zstring(av, type_pointer - AV_BASE)
        dimensions[f"{width}x{height}"] += 1
        stream_types[stream_name] += 1
        if width and height and width * 2 == height * 3:
            three_to_two.append({"index": i, "stream": stream_name, "width": width, "height": height})
    require(not three_to_two, "unexpected fixed 3:2 encoder row")

    ranges = {
        "cp": [span(name, cp, va - CP_BASE, size) for name, va, size in [
            ("sensor_rtti", 0xC0FEF0, 0x56), ("controller_vtable_and_modes", 0xD10C44, 0x1A0),
            ("sensor_constructor", 0x8E7806, 0xB6), ("main_frame_records", 0xE0278A, 31 * 0x26),
            ("raw_cs_records", 0xD11050, 31 * 28), ("raw_timing_pairs", 0xD11528, 31 * 24),
            ("setmode_async", 0x8E5ABC, 0x3A), ("mode_selector", 0x352C24, 0x110),
            ("patcher", 0x8E8218, 0x30), ("main_send_array_with_null", 0x1038904, 262 * 4),
            ("late_send_array_with_null", 0x10388F0, 5 * 4),
            ("patch_array_with_null", 0x1038D1C, 154 * 20 + 4), ("mode_columns", 0x1039938, 31 * 4),
            ("initial_descriptors", 0x1123DE8, 0x424), ("read_commit", 0x35388C, 0x252),
            ("descriptor_consumer", 0x8E80D8, 0x6E), ("packet_encoder", 0x8E857C, 0xBC),
            ("p2s_request", 0x3525EC, 0xCC), ("p2s_payload_writer", 0x8E76BA, 0x2A),
            ("geometry_builder", 0x354204, 0x19E), ("geometry_copy", 0x8E98B4, 0x66),
            ("cs_sampling_copy", 0x354DF8, 0x6C), ("line_period_formula", 0x8E991A, 0x78),
            ("second_timing_bank", 0xD11810, 31 * 24), ("source_clock_pair", 0xE02786, 4)]],
        "av": [span(name, av, offset, size) for name, offset, size in [
            ("createch_matcher", 0x224490, 0x270), ("createch_fixed_rows", 0x392758, 689 * 0x90),
            ("createch_caller", 0x21D3AC, 0x354), ("stream_name_getter", 0x27BBC4, 0x24)]],
    }
    return {"evidence_type": "offline original bytes, instruction checks, host reconstruction",
            "samples": identity, "cp_base": hex(CP_BASE), "av_base": hex(AV_BASE),
            "controller_rtti": controller, "parameter_rtti": params, "modes": modes,
            "descriptor_reconstruction": {"main_send_entries": 261, "late_send_entries": 4,
                "main_send_array_va": "0x1038904", "late_send_array_va": "0x10388f0",
                "repeated_command": {"command": "0x0002", "descriptor_vas": ["0x1123dec", "0x1124208"]},
                "patch_entries": 154, "patch_stride": 20, "column_bytes": 16, "used_columns": 14,
                "runtime_exposure_read_transition_debug_overrides_included": False},
            "candidate_5002": {"status": "static 3K full-FOV sampling candidate; no continuous frame execution",
                "sampling": sampling, "timing_banks": timing_banks,
                "ordered_staged_commands": candidate_commands,
                "ordering": "main list, original wait, late list; runtime overrides and packetization excluded",
                "continuous_preview_or_movie_verified": False},
            "staged_command_differences": differences, "instruction_checks": {"cp": cp_checks, "av": av_checks},
            "av_fixed_createch_table": {"file_offset": "0x392758", "rows": 689, "stride": 144,
                "geometry_member_offsets": ["0x7e", "0x80"], "dimensions": dimensions,
                "stream_types": stream_types, "three_to_two_rows": three_to_two,
                "scope": "fixed matcher table only; excludes dynamic/still bypasses and hardware acceptance"},
            "range_sha256": ranges,
            "claims": {"original_6192x4128_main_frame_records_verified": True,
                "mode_dependent_descriptor_mechanism_static_verified": True,
                "physical_sensor_part_number_verified": False, "full_effective_array_bounds_verified": False,
                "continuous_6192x4128_readout_verified": False, "opengate_framerate_verified": False,
                "uncropped_3_to_2_isp_frames_verified": False, "encoder_hardware_acceptance_verified": False,
                "firmware_saved_opengate_video_verified": False, "opengate_verified": False,
                "recording_verified": False, "capture_verified": False}}


def self_test():
    data = struct.pack("<4I", 0x100C, 0, 0, 0xABCD)
    assert pointers(data, 0, 0x1000, 1) == [0x100C]
    for invalid in [lambda: region(data, -1, 1), lambda: region(data, 15, 2),
                    lambda: pointers(struct.pack("<I", 0x1000), 0, 0x1000, 0),
                    lambda: pointers(struct.pack("<I", 0x2000), 0, 0x1000, 1)]:
        try:
            invalid()
        except ValueError:
            continue
        raise AssertionError("invalid input was accepted")
    baseline = {0x100C: 0x14, 0x1010: 0x14}
    assert apply_mode(baseline, [(0x100C, bytes([4, 8]))], 1) == {0x100C: 8, 0x1010: 0x14}
    assert baseline == {0x100C: 0x14, 0x1010: 0x14}
    ntsc = struct.pack("<IIbBBB", 326, 3680, 1, 46, 19, 0)
    pal = struct.pack("<IIbBBB", 326, 4416, 1, 23, 2, 0)
    assert line_period(ntsc, 72) * 3680 == Fraction(50050, 3)
    assert line_period(pal, 72) * 4416 == 20000
    assert line_period(struct.pack("<IIbBBB", 1040, 4362, 0, 0, 0, 0), 72) == Fraction(130, 9)
    print(json.dumps({"self_test": "passed", "checks": 10}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, default=PROJECT / "scratch/fx30-qemu-work")
    parser.add_argument("--self-test", action="store_true", help="test bounds/terminator checks without firmware")
    args = parser.parse_args()
    if args.self_test:
        self_test()
    else:
        print(json.dumps(inspect(args.work), indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, struct.error) as error:
        sys.exit(f"inspection failed: {error}")
