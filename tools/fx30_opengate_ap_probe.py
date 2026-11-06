#!/usr/bin/env python3
"""Read-only FX30 AP aspect/CP evidence; never loads or modifies Sony code."""
from __future__ import annotations

import argparse
import json
import struct
from pathlib import Path

from fx30_elf import Elf, RELA, sha256

APPFW_SHA256 = "72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883"
PRM_NAMES, META, MODEL_DECL = 0x411B7B0, 0x31BBD50, 0x40A2DF0
ASPECT_GUARD = 0x2E42094


def require(condition, reason):
    if not condition:
        raise ValueError("FX30 open gate AP evidence: " + reason)


def movie_aspect_target(code: bytes, value: int, pc: int = ASPECT_GUARD) -> int:
    """Decode the original two CMP/BEQ pairs; return leaf or assertion block."""
    require(len(code) == 20 and type(value) is int and 0 <= value <= 0xFFFFFFFF,
            "guard requires 20 bytes and a u32 aspect")
    words = struct.unpack("<5I", code)
    require(words[0] == 0xB9401260, "aspect must be loaded from input+0x10")
    for index in (1, 3):
        compare, branch = words[index:index + 2]
        require(compare & 0xFFC003FF == 0x7100001F
                and branch & 0xFF00001F == 0x54000000, "unexpected CMP w0 / B.EQ")
        if value == (compare >> 10) & 0xFFF:
            delta = (branch >> 5) & 0x7FFFF
            delta = (delta ^ (1 << 18)) - (1 << 18)
            return pc + (index + 1) * 4 + delta * 4
    return pc + 20


def audit(data: bytes) -> dict:
    require(sha256(data) == APPFW_SHA256, "unsupported original SHA-256")
    elf = Elf(data)
    relatives = {slot: target for slot, info, target in RELA.iter_unpack(elf.rela_bytes)
                 if info == elf.relative_type}

    def read(va, size):
        offset = elf.file_offset(va, size)
        return data[offset:offset + size]

    def u32(va):
        return struct.unpack("<I", read(va, 4))[0]

    def pointer(va):
        value = struct.unpack("<Q", read(va, 8))[0]
        require(relatives.get(va) == value, f"raw/RELATIVE mismatch at {va:#x}")
        return value

    def text(va):
        offset = elf.file_offset(va)
        end = data.find(b"\0", offset)
        require(end >= offset, "unterminated name")
        return data[offset:end].decode("ascii")

    def words(va, expected):
        require(read(va, len(expected) * 4) == struct.pack("<" + "I" * len(expected), *expected),
                f"instruction preimage at {va:#x}")

    models = []
    for name, pid, exclusion, slot, kind, type_id in (
        ("setting_aspect_ratio", 0x398, 0x489, 0x417DF70, 0, 21),
        ("movie_image_aspect", 0x146, None, 0x417A7C0, 4, 19),
        ("imager_frame_size", 0xBC, 0x1FD, 0x4179AD0, 0, 18),
        ("extern_menu_movie_rec_aspect_xavc", 0x10A5, None, 0x41918A8, 0, 34),
    ):
        require(struct.unpack("<4I", read(slot - 16, 16)) == (kind, pid, type_id, 0)
                and text(pointer(slot)) == name, "model metadata " + name)
        descriptor_slot = MODEL_DECL + pid * 16
        require(u32(descriptor_slot) == pid, "model descriptor identity")
        descriptor = pointer(descriptor_slot + 8)
        if exclusion is not None:
            require(text(pointer(PRM_NAMES + exclusion * 8)) == "PRM_" + name
                    and struct.unpack("<II", read(META + exclusion * 8, 8)) == (0, pid),
                    "exclusion/model namespace " + name)
        models.append({"name": name, "model_pid": pid, "exclusion_id": exclusion,
                       "metadata_kind": kind, "type_id": type_id,
                       "decl_descriptor": descriptor, "decl_flags": pointer(descriptor),
                       "decl_value_count": u32(descriptor + 8)})

    imager_map = list(struct.iter_unpack("<II", read(0x31B7760, 16)))
    require(imager_map == [(0, 0x2057), (1, 0x2058)]
            and [text(pointer(PRM_NAMES + value_id * 8)) for _, value_id in imager_map]
            == ["VAL_imager_frame_size_IMAGER_FRAME_SIZE_FULL",
                "VAL_imager_frame_size_IMAGER_FRAME_SIZE_APSC"], "imager enum mapping")
    aspect_map = list(struct.iter_unpack("<II", read(0x31BAAE0, 32)))
    require(aspect_map == [(2, 0x308F), (1, 0x3090), (0, 0x3091), (3, 0x3092)],
            "setting aspect enum mapping")
    enums = [{"raw": raw, "name": text(pointer(PRM_NAMES + value_id * 8))}
             for raw, value_id in aspect_map]
    parent, rows = 0x4391528, 0x432E3C0
    require(u32(parent + 0x54) == 4 and u32(parent + 0x64) == 0x398
            and pointer(parent + 0x58) == rows, "aspect menu parent")
    require([(u32(rows + i * 0x98), u32(rows + i * 0x98 + 0x40),
              u32(rows + i * 0x98 + 0x44)) for i in range(4)]
            == [(0x64 + i, i, 0x398) for i in range(4)], "four aspect menu rows")
    require(read(0x3953B98, 3) == bytes([2, 1, 4]), "still to image_aspect mapping")
    for va in (0x282AFE8, 0x282B608):
        words(va, [0x52800021])  # Both original initialization sites pass value 1.
    words(0x2D892C8, [0xF100081F])
    words(0x2D89318, [0xF1000C1F, 0x52800013])
    # Current and declared movie aspect are separate u32 cells, not a pixel rectangle.
    require(read(0x292FEC8, 20).hex() == "80c702b0011895d2000015910000018bc0035fd6"
            and read(0x292FEDC, 20).hex() == "80c702b0811895d2000015910000018bc0035fd6",
            "movie aspect getters")
    words(0x2C24428, [0xB9083E60])
    words(0x2D1352C, [0xB9483E60, 0xB90073A0])
    words(0x2CA1D64, [0xB9037A60])
    words(0x2D81940, [0xB9437A60, 0xB90073A0])
    words(0x2D8F3EC, [0xB941C660, 0xB9448663, 0xB900ABA0])
    words(0x2D92880, [0xB941C680])
    words(0x2D9288C, [0xB90093A0])

    guard = read(ASPECT_GUARD, 20)
    targets = {str(value): movie_aspect_target(guard, value)
               for value in (0, 1, 2, 3, 4, 0xFFFFFFFF)}
    require(targets == {"0": 0x2E420A8, "1": 0x2E42230, "2": 0x2E422E8,
                        "3": 0x2E420A8, "4": 0x2E420A8, "4294967295": 0x2E420A8},
            "movie aspect branch destinations")
    words(0x2E420C0, [0x528448C2])
    words(0x2E42230, [0x3901A3BF])
    words(0x2E422E8, [0x52800020, 0x3901A3A0])
    words(0x2E41E00, [0x52880001])  # PID 0x4000.
    words(0x2E4232C, [0xD2800282])  # Total message length 20.

    words(0x2E39E1C, [0x52881462])  # PID 0x40a3.
    words(0x2E39E34, [0x34000080, 0x7100041F, 0x540003C1, 0x390123A0])
    words(0x2E39E90, [0xD2800182])
    words(0x2E2F5EC, [0x52800FA0])  # AP notify event 0x7d.
    words(0x2E2F610, [0x39402260, 0x340000A0, 0x7100041F, 0x540000E0])
    words(0x2A8E078, [0xB9400681, 0xAA1303E0, 0x52800002])
    event_delta = struct.unpack("<i", read(0x3800F90 + 0x7D * 4, 4))[0]
    require(0x2A7A3F8 + event_delta * 4 == 0x2A8E070, "notify event 0x7d dispatch")
    return {
        "status": "PASS", "sha256": APPFW_SHA256, "source_bytes": len(data),
        "models": models, "setting_aspect_enum": enums,
        "setting_to_image_aspect": [0, 2, 1, 4],
        "movie_aspect": {"current_getter": 0x292FEC8, "decl_getter": 0x292FEDC,
                         "current": 0x822AE00, "decl": 0x822AE04,
                         "initial_value": 1, "ap_3_2_value": 0,
                         "cp_guard_targets": targets, "cp_assert_line": 0x2246,
                         "cp_pid": 0x4000, "message_bytes": 20,
                         "wire_payload_offset": 8, "aspect_offset_in_message": 16,
                         "original_wire_values": {"1": 0, "2": 1}},
        "imager_frame_size": {"model_pid": 0xBC, "cp_pid": 0x40A3,
                              "message_bytes": 12, "field_offset": 8, "field_bytes": 1,
                              "accepted_values": [0, 1], "enum_names": ["FULL", "APSC"],
                              "cp_nid": 0x2054,
                              "ap_notify_event": 0x7D, "ap_event_bytes": 8,
                              "notify_handler": 0x2A8E070,
                              "model_change_api": 0x2847690},
        "native_cmos_mode_verified": False, "capture_verified": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("appfw", type=Path, help="pinned original FX30 appFw.so")
    args = parser.parse_args()
    print(json.dumps(audit(args.appfw.read_bytes()), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
