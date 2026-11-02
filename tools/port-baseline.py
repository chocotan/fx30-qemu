#!/usr/bin/env python3
"""Audit FX30 6.01 IMDB; optionally write only WORK/derived/libIMDB-ui.so.

WORK must contain the untouched usr/lib/libIMDB.so extracted from BODYDATA.
This ports A7C2's ten-service mask baseline, not its binary or observer offsets.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'runtime/analysis'))
from fx30_import import ELF64

INPUT_SHA256 = 'dd425502b7b2eec5352f94350aec40b7a8da78d618839f933cdef473907c2daa'
OUTPUT_SHA256 = '7b05def5b62a99094d5c6bac6e1e0c98b0d2e10fa3fd9f2fd8f2aa746d3ea760'
RAW_VA = 0x1dbd0
TABLE_VA = RAW_VA + 0x100
STRIDE = 0x48
SENTINEL_INDEX = 229
# index, type, phase mask, target mask, packed id/bundle selector, init symbol
SERVICES = {
    'libUsbBusPower.so': (43, 0x20000002, 4, 0xffffffbf, 0x121, 'UsbBusPower_Init'),
    'libInfraUsbCmn.so': (44, 0x20000002, 4, 0x7fffffff, 0xe7, 'InfraUsbLib_init'),
    'libsensapi.so': (45, 0x20000002, 4, 0x7fffffff, 0x07fb003d, 'senser_init'),
    'libUsbControl.so': (46, 0x20000002, 4, 0xffffff9f, 0xca, 'UsbControl_Init'),
    'libBusPower.so': (47, 0x20000002, 4, 0xffffff9f, 0x122, 'BusPower_Init'),
    'libInfraCrypt.so': (88, 0x20000002, 4, 0xffffff9f, 0x2ec, 'iCrypt_init'),
    'libHotplug.so': (97, 0x20000002, 4, 0xffffff9f, 0x07fb00c8, 'Hotplug_Init'),
    'libTetheringResource.so': (136, 0x20000002, 4, 0x7fffffff, 0x2cb, 'TetheringResource_Init'),
    'libNetServiceTethering.so': (137, 0x20000002, 4, 0x7fffffff, 0x2ca, 'netservicetethering_init'),
    'libInfraMediaPwrMgr.so': (142, 0x20000003, 2, 0xffffff9f, 0xf8, 'InfraMediaPwrMgr_init'),
}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def patch_imdb(data):
    """Return (derived bytes, audit); refuse any input except the pinned original."""
    # Pin before using the existing ELF reader: no same-name/size or layout guessing.
    if sha256(data) != INPUT_SHA256:
        raise ValueError('expected untouched FX30 6.01 libIMDB.so (SHA-256 mismatch)')
    elf = ELF64(data)
    symbols = {'imdb_raw': RAW_VA, 'IMDB_find_entry': 0x9e00,
               'IMDB_get_entries': 0x9e6c, 'IMDB_find_target_bit': 0x9e7c}
    if any(elf.dynsym_address(name) != va for name, va in symbols.items()):
        raise ValueError('unexpected IMDB API/table symbols')
    out, changes, seen = bytearray(data), [], set()
    for index in range(SENTINEL_INDEX + 1):
        va = TABLE_VA + index * STRIDE
        offset = elf.offset(va, STRIDE)
        if offset is None:
            raise ValueError('unmapped IMDB entry')
        kind, phase, mask, packed_id, filename, init = struct.unpack_from('<4I2Q', data, offset)
        if kind == 40:
            if index != SENTINEL_INDEX:
                raise ValueError('unexpected early IMDB sentinel')
            break
        if index == SENTINEL_INDEX:
            raise ValueError('missing IMDB sentinel')
        name = elf.cstring(filename) if filename else None
        if name not in SERVICES:
            continue
        expected = SERVICES[name]
        actual = (index, kind, phase, mask, packed_id, elf.cstring(init))
        if actual != expected or name in seen:
            raise ValueError('unexpected/duplicate service entry: ' + name)
        seen.add(name)
        struct.pack_into('<I', out, offset + 8, mask & ~7)
        changes.append({'filename': name, 'index': index, 'entry_va': hex(va),
                        'mask_file_offset': hex(offset + 8), 'type': hex(kind),
                        'phase_mask': phase, 'packed_id': hex(packed_id),
                        'init_symbol': expected[-1], 'mask_before': hex(mask),
                        'mask_after': hex(mask & ~7)})
    if seen != set(SERVICES) or sha256(out) != OUTPUT_SHA256:
        raise ValueError('IMDB exact ten-service transformation mismatch')
    differences = [i for i, (a, b) in enumerate(zip(data, out)) if a != b]
    if differences != [int(change['mask_file_offset'], 16) for change in changes]:
        raise ValueError('changes outside the ten target-mask low bytes')
    return bytes(out), {
        'model': 'ILME-FX30', 'version': '6.01', 'input_sha256': INPUT_SHA256,
        'output_sha256': OUTPUT_SHA256, 'size': len(data), 'imdb_raw_va': hex(RAW_VA),
        'entries_va': hex(TABLE_VA), 'stride': STRIDE,
        'sentinel_index': SENTINEL_INDEX, 'sentinel_va': hex(TABLE_VA + SENTINEL_INDEX * STRIDE),
        'clear_mask': 7, 'changed_bytes': len(differences), 'services': changes,
        'libraries_removed': [], 'vm_tested': False, 'ui_verified': False,
    }


def self_test(original, patched, audit):
    assert len(original) == len(patched) == 75632
    assert audit['changed_bytes'] == len(audit['services']) == 10
    assert sha256(original) == INPUT_SHA256 and sha256(patched) == OUTPUT_SHA256
    elf = ELF64(original)
    for change in audit['services']:
        offset = int(change['mask_file_offset'], 16)
        before, after = (struct.unpack_from('<I', data, offset)[0] for data in (original, patched))
        assert before ^ after == 7
        assert after & 7 == 0 and after & ~7 == before & ~7
    for index, name, mask in ((0, 'IMDB:default', 1), (1, 'IMDB:qemu', 6)):
        offset = elf.offset(TABLE_VA + index * STRIDE, STRIDE)
        assert struct.unpack_from('<I', patched, offset + 8)[0] == mask
        assert elf.cstring(struct.unpack_from('<Q', patched, offset + 16)[0]) == name
    wrong = bytearray(original)
    wrong[0] ^= 1
    for invalid in (bytes(wrong), original[:-1], patched):
        try:
            patch_imdb(invalid)
        except ValueError:
            pass
        else:
            raise AssertionError('accepted modified, truncated, or already patched input')


def write_new_or_identical(path, contents):
    if path.is_symlink():
        raise ValueError('refusing symlink output: ' + str(path))
    try:
        with path.open('xb') as output:
            output.write(contents)
    except FileExistsError:
        if not path.is_file() or path.read_bytes() != contents:
            raise ValueError('refusing to replace existing output: ' + str(path))
    if path.read_bytes() != contents:
        raise ValueError('derived file readback mismatch: ' + str(path))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work', type=Path, help='extraction workspace containing usr/lib/libIMDB.so')
    parser.add_argument('--write', action='store_true', help='write fixed derived paths; never install into rootfs')
    parser.add_argument('--self-test', action='store_true', help='check masks, unchanged target rows, and rejection cases')
    args = parser.parse_args()
    work = args.work.resolve()
    source = work / 'usr/lib/libIMDB.so'
    try:
        original = source.read_bytes()
        patched, audit = patch_imdb(original)
        if args.self_test:
            self_test(original, patched, audit)
        if args.write:
            derived = work / 'derived'
            if derived.is_symlink():
                raise ValueError('refusing symlink derived directory')
            derived.mkdir(exist_ok=True)
            write_new_or_identical(derived / 'libIMDB-ui.so', patched)
            write_new_or_identical(derived / 'libIMDB-ui.json',
                                   (json.dumps(audit, indent=2) + '\n').encode('utf-8'))
        if source.read_bytes() != original:
            raise ValueError('source changed during audit')
    except (OSError, ValueError) as error:
        parser.exit(2, 'port-baseline: %s\n' % error)
    print(json.dumps({**audit, 'source': str(source), 'written': args.write,
                      'self_test': 'passed' if args.self_test else 'not run'}, indent=2))


if __name__ == '__main__':
    main()
