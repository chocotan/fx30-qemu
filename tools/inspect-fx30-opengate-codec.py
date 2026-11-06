#!/usr/bin/env python3
"""Read-only, SHA-pinned FX30 movie tuple/config/DMM inspection; no execution.

Run from any directory with --work-dir pointing to fx30-qemu-work. No file is
created or patched. --candidate W H --rate N D adds host arithmetic only; it
never selects a sensor mode or claims an encoder accepts those parameters.
"""
from __future__ import annotations

import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import struct

BASE = 0xFFFFFFC001000000
ROW_BASE, ROW_COUNT, ROW_SIZE = 0x392758, 689, 0x90
CONFIG_BASE, CONFIG_COUNT = 0x3C20E8, 316
HASHES = {
    "appFw.so": "72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883",
    "libmpr.so": "2ba4e927c2f9eef19802c46adbce8de3902536af300a9827b22356658924e9ce",
    "av-cam.bin": "35a17d2db0131a1c2a83f29a11722b69924ea70eae801ff69d343cecddded8a3",
    "DmmCfg.bin": "0855ee746568af6f64ba178803feae5739c71b1079048c96cd77b53e7f66dc74",
}
# FX30 original records, independently located; not A7C2 capacities/offsets.
DMM = (
    (0x46F, 0xF698, 0x5C5, 0xDC00, 0x4C0000, 0x10000),
    (0x471, 0xF6B8, 0x5C7, 0xDC8C, 0x260000, 0x10000),
    (0x470, 0xF6A8, 0x5C6, 0xDC78, 0x260000, 0x10000),
    (0x473, 0xF6D8, 0x5C9, 0x6838, 0x7FD8000, 0x10F),
    (0x474, 0xF6E8, 0x5CA, 0x6D9C, 0x3070000, 0x10F),
    (0x476, 0xF708, 0x5CC, 0x684C, 0x2408000, 0x10F),
    (0x477, 0xF718, 0x5CD, 0x6D74, 0xD90000, 0x10F),
    (0x479, 0xF738, 0x5CF, 0x6CE8, 0x1229E800, 0x10F),
    (0x47A, 0xF748, 0x5D0, 0x6EB4, 0x8449C00, 0x10F),
    (0x486, 0xF7D8, 0x5DF, 0x6FB8, 0x6020000, 0x10F),
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unpack(data, offset, fmt):
    return struct.unpack_from("<" + fmt, data, offset)


def sha(data):
    return hashlib.sha256(data).hexdigest()



def fat12_member(image, name=b"AV-CAM  BIN"):
    """Read this pinned partition's short-name FAT12 member, without mounting."""
    require(image[510:512] == b"\x55\xaa", "invalid FAT boot signature")
    sector = unpack(image, 11, "H")[0]
    cluster = image[13]
    reserved, fats, entries = unpack(image, 14, "HBH")
    sectors_per_fat = unpack(image, 22, "H")[0]
    require((sector, cluster, reserved, fats, entries, sectors_per_fat) ==
            (512, 32, 32, 2, 512, 32), "unexpected FX30 FAT12 layout")
    root = (reserved + fats * sectors_per_fat) * sector
    require(root + entries * 32 <= len(image), "truncated FAT12 root directory")
    data_start = root + ((entries * 32 + sector - 1) // sector) * sector
    matches = [image[o:o + 32] for o in range(root, root + entries * 32, 32)
               if image[o:o + 11] == name and image[o + 11] == 0x20]
    require(len(matches) == 1, "AV-CAM.BIN root entry not unique")
    entry = matches[0]
    current = unpack(entry, 26, "H")[0]
    size = unpack(entry, 28, "I")[0]
    output, seen = bytearray(), set()
    while current < 0xFF8:
        require(2 <= current < 0xFF0 and current not in seen, "invalid/cyclic FAT12 chain")
        seen.add(current)
        offset = data_start + (current - 2) * cluster * sector
        require(offset + cluster * sector <= len(image), "FAT12 cluster outside image")
        output += image[offset:offset + cluster * sector]
        value = unpack(image, reserved * sector + current * 3 // 2, "H")[0]
        current = value >> 4 if current & 1 else value & 0xFFF
    require(size <= len(output) < size + cluster * sector, "FAT12 chain length mismatch")
    return bytes(output[:size])


def row_at(data, index):
    offset = ROW_BASE + index * ROW_SIZE
    words = unpack(data, offset, "11I")
    width, height = unpack(data, offset + 0x7E, "HH")
    return {"row": index, "raw": hex(offset), "format": words[0],
            "input_rate_bound": words[1], "coding_rate": words[2],
            "scan": words[3], "quality": words[4], "chroma": words[5],
            "bitlen": words[6], "config_id": words[10],
            "cd_override_enabled": bool(data[offset + 0x7A]),
            "cd_override_index": data[offset + 0x78],
            "picture": [width, height]}


def config_at(data, index):
    offset = CONFIG_BASE + index * 0x100
    tick = unpack(data, offset + 0xCE, "H")[0]
    scale = unpack(data, offset + 0xD0, "I")[0]
    rate = Fraction(scale, tick) if tick else None
    return {"index": index, "raw": hex(offset),
            "format": unpack(data, offset, "I")[0],
            "config_id": unpack(data, offset + 0x20, "I")[0],
            "picture_u16": list(unpack(data, offset + 4, "HH")),
            "picture_u32": list(unpack(data, offset + 0x34, "II")),
            "embedded_createch_picture": list(unpack(data, offset + 0x8A, "HH")),
            "config_plus_4c_semantics_unverified": unpack(data, offset + 0x4C, "I")[0],
            "vui_tick": tick, "vui_scale": scale,
            "vui_rate": [rate.numerator, rate.denominator] if rate else None}


def normal_hevc_class(width, height, numeric_rate):
    """FX30 raw21c40c: format14, usecase1, no still/AVC-intra overrides."""
    area = width * height
    pixel_rate = area * numeric_rate
    if area > 33177600 or pixel_rate > 995328000:
        return None
    return 3 if area >= 0x870001 else 2


def candidate_math(width, height, numerator, denominator):
    require(0 < width <= 65535 and 0 < height <= 65535 and 2 * width == 3 * height,
            "candidate must be positive u16 full-picture 3:2 geometry")
    require(numerator > 0 and denominator > 0, "candidate rate must be positive")
    rate = Fraction(numerator, denominator)
    area = width * height
    coding = {Fraction(60000, 1001): (0, 60), Fraction(50): (1, 50),
              Fraction(30000, 1001): (2, 30), Fraction(25): (3, 25),
              Fraction(24): (4, 24), Fraction(24000, 1001): (5, 24),
              Fraction(120000, 1001): (6, 120), Fraction(100): (8, 100)}.get(rate)
    kind = normal_hevc_class(width, height, coding[1]) if coding else None
    return {"picture": [width, height], "rate": [rate.numerator, rate.denominator],
            "area": area, "rational_pixel_rate": str(area * rate),
            "generic_area_gate_passes": area <= 33177600,
            "generic_rational_pixel_rate_gate_passes": area * rate <= 995328000,
            "normal_hevc_usecase1_no_faster_input_rate": {
                "coding_rate": coding[0] if coding else None,
                "numeric_rate": coding[1] if coding else None,
                "resource_class": kind,
                "numeric_pixel_rate": area * coding[1] if coding else None,
                "class_units_before_cd_override": (
                    [0x486, 0x474, 0x477, 0x47A] if kind == 2 else
                    [0, 0x473, 0x476, 0x479] if kind == 3 else None),
                "actual_input_rate_verified": False},
            "linear_storage_models_not_asic_pools": {
                "packed_420_10bit_bytes": (area * 15 + 7) // 8,
                "420_16bit_container_bytes": area * 3,
                "two_bytes_per_pixel_extent_bytes": area * 2},
            "canvas_padding_arithmetic_only": {str(fmt): {
                "canvas_width": ((width + align - 1) // align) * align,
                "visible_picture": [width, height], "alignment": align,
                "unmodified_canvas_width_accepted": width % align == 0}
                for fmt, align in [(4, 8), (5, 32), (13, 64), (14, 32)]},
            "sensor_fullheight_verified": False, "input_layout_accepted": False,
            "buffer_pool_sufficient_verified": False, "encoder_accepted": False}


def inspect(work):
    paths = {"appFw.so": work / "usr/lib/appFw.so", "libmpr.so": work / "usr/lib/libmpr.so",
             "DmmCfg.bin": work / "fw/0800_appli/setting/DmmCfg.bin"}
    data = {name: path.read_bytes() for name, path in paths.items()}
    # Always establish AV identity from the original FAT12 image, not staged VM files.
    data["av-cam.bin"] = fat12_member((work / "fw/0700_part_image/dev/nflasha3").read_bytes())
    for name, blob in data.items():
        require(sha(blob) == HASHES[name], f"{name}: original SHA-256 mismatch")
    av, dmm = data["av-cam.bin"], data["DmmCfg.bin"]
    require(len(av) == 13338064, "unexpected av-cam size")
    # Pin actual matcher bound, width/height loads, and two-level table addressing.
    instructions = {0x2246D4: 0xF10AC41F, 0x21D3E8: 0x52801208,
                    0x21D480: 0x7940FF48, 0x21D4A8: 0x79410348,
                    0x2247D4: 0x9103A16B, 0x2247E4: 0xB94021AF,
                    0x21F4D4: 0x79407EE8, 0x21F50C: 0xB94042E8,
                    0x2202D0: 0x7941C288, 0x220410: 0xB900266A,
                    0x22041C: 0x1AC9090A, 0x2204D0: 0xB9000E68}
    for offset, value in instructions.items():
        require(unpack(av, offset, "I")[0] == value, f"instruction mismatch at {offset:#x}")
    require(av[0x27ADF4:0x27AE18].hex() ==
            "08001c321f610071e803003200019f1ac0035fd608781f121f590071e0179f1ac0035fd6",
            "movie/still/AVC-intra classifier bytes changed")
    numeric_rates = list(unpack(av, 0x330290, "15I"))
    require(numeric_rates == [60, 50, 30, 25, 24, 24, 120, 240, 100, 200, 400, 480, 1000, 10, 10],
            "numeric rate conversion table mismatch")
    rows = [row_at(av, index) for index in range(ROW_COUNT)]
    require(not any((row["format"] & ~1) == 22 for row in rows),
            "still format22/23 unexpectedly present in ordinary tuple table")
    require(all(0 < row["picture"][0] < 10000 and 0 < row["picture"][1] < 10000
                for row in rows), "invalid CreateCh table layout")
    three_two = [row for row in rows if 2 * row["picture"][0] == 3 * row["picture"][1]]
    require(not three_two, "unexpected existing 3:2 tuple")
    configs = [config_at(av, index) for index in range(CONFIG_COUNT)]
    require(unpack(av, CONFIG_BASE + CONFIG_COUNT * 256, "I")[0] == 25,
            "secondary config sentinel mismatch")
    require(all(config["picture_u16"] == config["picture_u32"] ==
                config["embedded_createch_picture"] for config in configs),
            "secondary config geometry copies differ")
    require(not any(2 * c["picture_u16"][0] == 3 * c["picture_u16"][1] for c in configs),
            "unexpected 3:2 HEVC secondary config")
    linked_hevc_rows = 0
    for row in rows:
        if row["format"] != 14:
            continue
        matches = [config for config in configs if config["config_id"] == row["config_id"]]
        require(len(matches) == 1 and matches[0]["format"] == 14 and
                matches[0]["picture_u16"] == row["picture"],
                f"HEVC row{row['row']} has missing/ambiguous/mismatched config")
        linked_hevc_rows += 1
    require(linked_hevc_rows == 222, "HEVC row classification count mismatch")
    templates = []
    for index, cfg_index, size, rate in [(401, 28, [3840, 2160], [30000, 1001]),
            (468, 95, [5760, 3240], [30000, 1001]),
            (469, 96, [5760, 3240], [25, 1]),
            (470, 97, [5760, 3240], [24000, 1001])]:
        row, config = rows[index], configs[cfg_index]
        require(row["format"] == 14 and row["config_id"] == config["config_id"] and
                row["picture"] == config["picture_u16"] == size and config["vui_rate"] == rate,
                f"HEVC template link mismatch: row{index}")
        cd_index = row["cd_override_index"]
        require(row["cd_override_enabled"] and cd_index == (0 if index == 401 else 2),
                "template 2CORE selector mismatch")
        row["selected_cd_unit"] = hex(unpack(av, 0x32B6C0 + 4 * cd_index, "I")[0])
        templates.append({"row": row, "config": config, "fx30_model_support_verified": False})
    resources = {str(kind): list(unpack(av, 0x3926B8 + kind * 16, "4I")) for kind in (2, 3)}
    require(resources == {"2": [0x486, 0x474, 0x477, 0x47A],
                          "3": [0, 0x473, 0x476, 0x479]}, "resource IDs mismatch")
    require(unpack(av, 0x32B6C0, "3I") == (0x470, 0x471, 0x46F), "2CORE override mismatch")
    backing = []
    for unit, unit_off, extent, extent_off, capacity, attr in DMM:
        require(unpack(dmm, unit_off, "4I") == (unit, 0, extent, 0xFFFFFFFF),
                f"DMM unit mapping mismatch: {unit:#x}")
        record = struct.pack("<5I", 0, 15, extent, capacity, attr)
        require(dmm[extent_off:extent_off + 20] == record and dmm.count(record) == 1,
                f"DMM extent record mismatch: {extent:#x}")
        backing.append({"unit": hex(unit), "unit_raw": hex(unit_off), "extent": hex(extent),
                        "extent_raw": hex(extent_off), "capacity": capacity,
                        "capacity_MiB": capacity / (1 << 20), "attr": hex(attr),
                        "actual_allocation_verified": False})
    input_layouts = {}
    for fmt, multiplier, divisor, alignment in [(4, 2, 1, 8), (5, 5, 2, 32),
                                                (13, 5, 4, 64), (14, 3, 2, 32)]:
        record = unpack(av, 0x3ED09C + fmt * 16, "4I")
        require(record == ((14, 6, 4, 32) if fmt == 14 else (fmt, multiplier, divisor, alignment)),
                f"FX30 InputFormat {fmt} restriction mismatch")
        input_layouts[str(fmt)] = {"canvas_width_alignment": alignment,
            "row_bytes_formula": f"canvas_width * {multiplier} // {divisor}",
            "restriction_table_raw": hex(0x3ED09C + fmt * 16)}
    format_names = {4: "AVC_MP4", 14: "HEVC_MP4"}
    summary = {}
    for fmt in sorted({row["format"] for row in rows}):
        sizes = Counter(tuple(row["picture"]) for row in rows if row["format"] == fmt)
        summary[str(fmt)] = {"name": format_names.get(fmt, "other original stream format"),
                             "pictures": {f"{w}x{h}": count for (w, h), count in sorted(sizes.items())}}
    return {"evidence_level": "source bytes and host parsing; no target execution",
            "artifacts": {name: {"sha256": sha(blob), "size": len(blob)} for name, blob in data.items()},
            "avcam_source": "original nflasha3 FAT12 AV-CAM.BIN, read in memory",
            "avcam_va_base": hex(BASE), "createch_table": {"raw": hex(ROW_BASE),
                "stride": ROW_SIZE, "count": ROW_COUNT, "sizes_by_format": summary,
                "all_rows_exclude_still_formats_22_23": True,
                "full_picture_3_2_rows": three_two},
            "hevc_secondary_config": {"raw": hex(CONFIG_BASE), "count": CONFIG_COUNT,
                "all_geometry_copies_equal": True, "all_222_hevc_rows_have_unique_matching_config": True,
                "full_picture_3_2_configs": []},
            "internal_coding_rate_to_numeric_rate": numeric_rates,
            "source_geometry_host_comparisons_not_capture_modes": [
                {"picture": [width, height], "canvas_width_by_format": {
                    str(fmt): ((width + align - 1) // align) * align
                    for fmt, align in [(4, 8), (5, 32), (13, 64), (14, 32)]},
                 "area": width * height, "normal_hevc_usecase1_examples": [
                    {"coding_rate": code, "numeric_rate": numeric_rates[code],
                     "numeric_pixel_rate": width * height * numeric_rates[code],
                     "class": normal_hevc_class(width, height, numeric_rates[code])}
                    for code in (0, 1, 2, 3, 4, 5, 6, 8)]}
                for width, height in [(3096, 2064), (6192, 4128)]],
            "input_layout_rules_from_fx30_bytes": input_layouts,
            "mpr_combinations": "normal MPR inventory owned by mainline; only original identity checked here",
            "hevc_templates_not_model_capability": templates,
            "class_resource_order": ["CD", "LD", "Multi", "ES"], "class_resources": resources,
            "two_core_cd_override_units": ["0x470", "0x471", "0x46f"], "dmm_backing": backing,
            "sensor_geometry_imported_from_a7c2": False, "capacity_imported_from_a7c2": False,
            "actual_vm_consumption_verified": False, "capture_verified": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-dir", type=Path,
                        default=Path(__file__).resolve().parents[3] / "scratch/fx30-qemu-work")
    parser.add_argument("--candidate", type=int, nargs=2, metavar=("WIDTH", "HEIGHT"))
    parser.add_argument("--rate", type=int, nargs=2, metavar=("NUMERATOR", "DENOMINATOR"))
    args = parser.parse_args()
    if bool(args.candidate) != bool(args.rate):
        parser.error("--candidate and --rate must be supplied together; no geometry/rate default")
    try:
        candidate = candidate_math(*args.candidate, *args.rate) if args.candidate else None
        result = inspect(args.work_dir)
        result["candidate_host_arithmetic_only"] = candidate
    except (OSError, ValueError, struct.error) as error:
        parser.exit(1, f"FX30 read-only inspection failed: {error}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
