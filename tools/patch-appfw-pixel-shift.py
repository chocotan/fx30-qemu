"""Enable fixed FX30 Pixel Shift product gates in an offline appFw.so copy.

This first profile changes 28 bytes without extending the ELF: 25 Pixel Shift
menu/parameter gates and three whole-parameter RAW-type gates required by the
original exclusion rules. It preserves the original callbacks and runtime
protections; per-value support, shutter handling and actual capture are unproven.
"""
import argparse
from bisect import bisect_left
import hashlib
import json
import os
from pathlib import Path
import struct
import tempfile

from fx30_elf import Elf, RELA

APPFW_SHA256 = '72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883'
APPFW_SIZE = 79032104
PROFILE = 'appfw-native-pixel-shift-menu-v1'
FX30_PRODUCT_COLUMN = 7
MENU_FILE_DELTA = 0x10000
PARENT = 0x4377348
MODE_ROWS = (0x437A5C0, 0x437A658, 0x437A6F0)
INTERVAL_ROWS = (0x43CE468, 0x43D1130)
INTERVAL_SECONDS = (0, 1, 2, 3, 4, 5, 10, 15, 30)  # 0 is the original Shortest option.
PIXEL_SHIFT_SUPPORT = ((0x435, 0x37E09AC), (0x676, 0x37E0D34), (0x677, 0x37E0D3C))
RAW_TYPE_SUPPORT = ((0x387, 0x37E0894), (0x38D, 0x37E089C), (0x393, 0x37E08A4))
# Whole-record hashes also pin every resource, flag and unused field when SHA checking is disabled for tests.
MENU_PREIMAGES = (
    (PARENT, 0x90, 'e2a14733052276696e8b6a2d0ceadab6e89d446c17627d38f3da8f19b1c7302e'),
    (MODE_ROWS[0], 0x98, '151927390011805b7e5e4a94b5a6dbdc40a7499fa962bdf2d6e23257cfe94cda'),
    (MODE_ROWS[1], 0x98, '3d0ed4cdea9e76b6bdf4eaa483630d1c5492f63d4c555cfd7eaef02f2088cbc0'),
    (MODE_ROWS[2], 0x98, 'a26c98ba6669d26f80ee723a81d310bbbc70ba9e6a43655bc613333b7181097b'),
    (INTERVAL_ROWS[0], 9 * 0x50, '87bb386e19c7de685c3e831ea9e8cd7d8021ac269a5163d856be3eb77db0c303'),
    (INTERVAL_ROWS[1], 9 * 0x50, '87153abcd1dc8f5bccc90364c704daacb439e45f90de10a765fe5eb8c2f16e7f'),
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def patch_bytes(source, expected_sha256=APPFW_SHA256):
    source = bytes(source)
    source_sha256 = hashlib.sha256(source).hexdigest()
    if expected_sha256 is not None:
        require(source_sha256 == expected_sha256, 'appFw source identity mismatch')
    require(len(source) == APPFW_SIZE, 'truncated or wrong-size appFw')
    elf = Elf(source)
    require(elf.e[2] == 183, 'requires the original AArch64 appFw')

    def read(va, fmt):
        return struct.unpack_from(fmt, source, elf.file_offset(va, struct.calcsize(fmt)))

    expected_relocations = {}

    def pointer(va, target):
        require(read(va, '<Q') == (target,), 'menu callback/table pointer mismatch: ' + hex(va))
        expected_relocations[va] = target

    for va, size, digest in MENU_PREIMAGES:
        offset = elf.file_offset(va, size)
        require(offset == va - MENU_FILE_DELTA, 'menu FILE/VA mapping mismatch')
        require(hashlib.sha256(source[offset:offset + size]).hexdigest() == digest,
                'menu record/resource preimage mismatch: ' + hex(va))
    require(read(PARENT + 0x34, '<I') == (3,) and
            read(PARENT + 0x40, '<III') == (0x02003234, 0x435, 0x1CAA), 'Pixel Shift parent identity mismatch')
    for slot, target in ((0x38, MODE_ROWS[0]), (0x50, 0x1E34708), (0x58, 0x1E20B0C),
                         (0x60, 0x1E37D34), (0x68, 0x1E4CC88), (0x88, 0x1E20A2C)):
        pointer(PARENT + slot, target)
    for value, base in enumerate(MODE_ROWS):
        require(read(base, '<I') == (0x2BA + value,) and
                read(base + 0x40, '<III') == (value, 0x435, (0x1E71, 0x1CAB, 0x1CAC)[value]),
                'Pixel Shift mode identity/model/command mismatch')
        pointer(base + 0x38, 0x1E34708)
        pointer(base + 0x78, (0x1E20AD4, 0x1E20A9C, 0x1E20A64)[value])
        if value:
            callbacks = ((0x1E20F6C, 0x1E37DC0, 0x1E51F48),
                         (0x1E20D3C, 0x1E37E4C, 0x1E51F88))[value - 1]
            for slot, target in zip((0x50, 0x58, 0x60), callbacks):
                pointer(base + slot, target)
            require(read(base + 0x8C, '<I') == (9,), 'Pixel Shift interval count mismatch')
            pointer(base + 0x90, INTERVAL_ROWS[value - 1])
    for mode, base in enumerate(INTERVAL_ROWS):
        for value in range(9):
            row = base + value * 0x50
            require(read(row, '<I') == (0x108 + 9 * mode + value,) and
                    read(row + 0x44, '<III') == (value, 0x676 + mode, 0x1CAB + mode),
                    'interval identity/model/command mismatch')
            pointer(row + 0x28, 0x1E34708)
            pointer(row + 0x30, (0x1E20F34, 0x1E20D04)[mode] - 0x38 * value)

    gates = []

    def gate(category, va, parameter, value=None):
        offset = elf.file_offset(va)
        require(source[offset] == 0, 'product gate is not pristine: ' + hex(va))
        gates.append({'category': category, 'va': hex(va), 'file_offset': hex(offset),
                      'parameter_id': hex(parameter), 'model_value': value, 'before': '00', 'after': '01'})

    gate('parent_visibility', PARENT + 0x2B + FX30_PRODUCT_COLUMN, 0x435)
    for value, base in enumerate(MODE_ROWS):
        gate('mode_visibility', base + 0x1B + FX30_PRODUCT_COLUMN, 0x435, value)
    for mode, base in enumerate(INTERVAL_ROWS):
        for value in range(9):
            gate('interval_visibility', base + value * 0x50 + 0x0E + FX30_PRODUCT_COLUMN, 0x676 + mode, value)
    for category, entries in (('pixel_shift_parameter_support', PIXEL_SHIFT_SUPPORT),
                              ('raw_type_parameter_support', RAW_TYPE_SUPPORT)):
        for parameter, va in entries:
            require(elf.file_offset(va, 4) == va and read(va - 4, '<II') == (parameter, 0),
                    'whole-parameter product support mismatch: ' + hex(parameter))
            gate(category, va, parameter)

    gate_vas = sorted(int(entry['va'], 16) for entry in gates)
    require(len(gates) == len(set(gate_vas)) == 28, 'unexpected product gate whitelist')
    observed_relocations = {}
    for slot, kind, target in RELA.iter_unpack(elf.rela_bytes):
        index = bisect_left(gate_vas, slot)
        require(index == len(gate_vas) or gate_vas[index] >= slot + 8, 'relocation overwrites a product gate')
        if PARENT <= slot < INTERVAL_ROWS[-1] + 9 * 0x50 and any(
                va <= slot < va + size for va, size, _ in MENU_PREIMAGES):
            require(slot in expected_relocations and slot not in observed_relocations and
                    kind == elf.relative_type and target == expected_relocations[slot],
                    'active RELATIVE shape/target mismatch: ' + hex(slot))
            observed_relocations[slot] = target
    require(observed_relocations == expected_relocations, 'missing active menu RELATIVE')

    output = bytearray(source)
    changed = sorted(int(entry['file_offset'], 16) for entry in gates)
    for offset in changed:
        output[offset] = 1
    restored = bytearray(output)
    for offset in changed:
        restored[offset] = 0
    require(len(output) == len(source) and restored == source, 'patch escaped the approved 28 bytes')
    require(output[elf.rela_off:elf.rela_off + elf.rela_size] == elf.rela_bytes, 'RELA bytes changed')
    return bytes(output), {
        'profile': PROFILE, 'source_sha256': source_sha256,
        'output_sha256': hashlib.sha256(output).hexdigest(),
        'input_size': len(source), 'output_size': len(output), 'size_delta': 0,
        'changed_byte_count': 28, 'changed_file_offsets': [hex(offset) for offset in changed],
        'product_gates': sorted(gates, key=lambda entry: int(entry['file_offset'], 16)),
        'known_pixel_shift_product_gate_count': 25, 'raw_type_product_gate_count': 3,
        'visibility_product_column': FX30_PRODUCT_COLUMN, 'mode_values': [0, 1, 2],
        'mode_shot_counts': [0, 4, 16], 'interval_values': list(range(9)),
        'interval_seconds': list(INTERVAL_SECONDS), 'interval_zero_label': 'Shortest',
        'raw_type_support_scope': 'whole-parameter product support only; per-value support unverified',
        'original_submit_callbacks_preserved': True, 'resources_preserved': True,
        'runtime_exclusion_preserved': True, 'original_rules_preserved': True,
        'elf_layout_preserved': True, 'rela_bytes_preserved': True,
        'menu_relative_slots_checked': len(expected_relocations), 'relocation_overlap_checked': True,
        'selectable_verified': False, 'pixel_shift_verified': False, 'capture_verified': False,
        'limitations': [
            'Only the 28 documented product gates are changed; this is not a complete capture enablement claim.',
            'Per-value maps, shutter handling and runtime protections remain unchanged and need original-UI validation.',
            'RAW encoding, CP sensor motion, exposure feedback and a composable 4/16-frame group remain unverified.',
        ],
    }


def _write_atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=path.name + '.tmp.', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise
    require(path.read_bytes() == data, 'output readback mismatch')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--manifest', type=Path)
    parser.add_argument('--force', action='store_true')
    args = parser.parse_args()
    paths = [path for path in (args.input, args.output, args.manifest) if path is not None]
    for index, path in enumerate(paths):
        require(not path.is_symlink(), 'refusing a symlink path')
        for other in paths[:index]:
            require(path.resolve() != other.resolve(), 'paths alias each other; refusing in-place patch')
            if path.exists() and other.exists():
                require(not path.samefile(other), 'paths are hardlink aliases')
    for path in (args.output, args.manifest):
        if path is not None and path.exists():
            require(path.is_file() and path.stat().st_nlink == 1, 'refusing a non-file or hardlink output')
            require(args.force, 'output exists; use --force for a generated copy')
    patched, audit = patch_bytes(args.input.read_bytes())
    _write_atomic(args.output, patched)
    require(hashlib.sha256(args.input.read_bytes()).hexdigest() == APPFW_SHA256, 'original changed during build')
    if args.manifest:
        _write_atomic(args.manifest, (json.dumps(audit, indent=2, sort_keys=True) + '\n').encode('utf-8'))
    print(json.dumps(audit, indent=2, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
