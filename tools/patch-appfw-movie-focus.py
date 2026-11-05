"""Opt-in ordinary-Movie Focus Mode patch on the pinned FX30 burst-v7 appFw.so.

Changes 6 bytes in an offline burst-v7 copy (13 bytes from stock), with no ELF
growth or instruction changes. --restore removes only Focus Mode and keeps burst-v7.
Focus Area, Tracking, Focus Area Limit, lens and recording protections are
unchanged. This profile does not prove AF, Tracking, recording or capture.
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

ORIGINAL_APPFW_SHA256 = '72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883'
APPFW_SHA256 = 'ab0333be5f3b467ea80ed0b6eb1aa635b7103a10f5c18710941e5a2ff8b79886'
OUTPUT_SHA256 = '8d09a190c1eb3da9783f72fa5d1c638e5a3d5a50889b61498e56a34b8c4fe137'
APPFW_SIZE = 79032104
PROFILE = 'appfw-native-burst-v7-movie-focus-mode-v3'
BURST_OFFSETS = (0x37A963C, 0x37E0CD4, 0x4315DB2, 0x4373295, 0x43732E5, 0x4373335, 0x4373385)
MENU_FILE_DELTA = 0x10000
FX30_PRODUCT_COLUMN = 7
ROW = struct.Struct('<BBHii')
MODE_ROWS = ((0x651, 0, 0x43795B8), (0x652, 1, 0x4379650), (0x656, 4, 0x43798B0))
MODE_HEADER = 0x3DB7A70
MODE_RELA_FILE = 0xC0D90
# Whole records pin resources, product bits, callbacks and untouched alternatives.
MENU_PREIMAGES = (
    (0x4376B28, 0x90, 'ed089e33c556ff6dd0e9ff6ecdb92046f9ec40f61390500761e3ee4759c3bdd0'),
    (0x43795B8, 8 * 0x98, '030b416c7690926bd0bcbc89ebd697b9543d17e6aa44b9fde632a6bc6572a5cb'),
)
# Read-only negative controls: Area/Tracking records, children and Movie headers.
# None of these windows is a patch target, including the user's Focus Area Limit.
UNCHANGED_WINDOWS = (
    (0x43C4CF0, 0x90), (0x4327BD8, 6 * 0x98),
    (0x43B4AF0, 0x90), (0x4351048, 14 * 0x98),
    (0x43EF5C8, 3 * 0x50), (0x43EA098, 7 * 0x50),
    (0x3DC54D0, 16), (0x3DCEC70, 16),
)
CODE_PREIMAGES = (
    (0x2701368, 0x160, '3ef1b73c5647a988135f49a961395ae5caac950a77f3a21b85ac1dd94e437f12'),
    (0x1E3BD30, 0x94, 'd431cbf41f088cd68c01b7bf7425e560c9389b2bc782818dcca4c48b64b47349'),
)
# (header, payload, count, unique state-table slot); SQ uses separate headers.
MOVIE_HEADERS = ((MODE_HEADER, 0x324E050, 4, 0x49AD850),)
SQ_HEADERS = ((0x3DB3790, 0x3245BF8, 4, 0x49AD858),)
MODE_PAYLOAD = bytes.fromhex('000000000630000009300000000000000730000009300000'
                             '030000000830000009300000000000000a30000009300000')
MODAL_VAS = tuple(row + 0x19 for _, _, row in MODE_ROWS)
EXPECTED_CHANGED_OFFSETS = tuple(sorted((*(va - MENU_FILE_DELTA for va in MODAL_VAS),
                                        0x3DA7A70, 0x3DA7A78, MODE_RELA_FILE + 16)))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def patch_bytes(source, expected_sha256=APPFW_SHA256):
    source = bytes(source)
    source_sha256 = hashlib.sha256(source).hexdigest()
    if expected_sha256 is not None:
        require(source_sha256 == expected_sha256, 'appFw source identity mismatch')
    require(len(source) == APPFW_SIZE, 'truncated or wrong-size appFw')
    require(set(BURST_OFFSETS).isdisjoint(EXPECTED_CHANGED_OFFSETS), 'burst/Focus whitelist overlap')
    require(all(source[offset] == 1 for offset in BURST_OFFSETS), 'burst-v7 byte preimage mismatch')
    if expected_sha256 is not None:
        original = bytearray(source)
        for offset in BURST_OFFSETS:
            original[offset] = 0
        require(hashlib.sha256(original).hexdigest() == ORIGINAL_APPFW_SHA256,
                'burst-v7 does not restore the pinned stock identity')
    elf = Elf(source)
    require(elf.e[2] == 183, 'requires the original AArch64 appFw')

    def raw(va, size):
        offset = elf.file_offset(va, size)
        return source[offset:offset + size]

    def read(va, fmt):
        return struct.unpack(fmt, raw(va, struct.calcsize(fmt)))

    for va, size, digest in MENU_PREIMAGES + CODE_PREIMAGES:
        if (va, size, digest) in MENU_PREIMAGES:
            require(elf.file_offset(va, size) == va - MENU_FILE_DELTA, 'menu FILE/VA mapping mismatch')
        require(hashlib.sha256(raw(va, size)).hexdigest() == digest,
                'record/code preimage mismatch: ' + hex(va))
    # The original evaluator reads the rule count at +8.
    require(raw(0x27013F8, 12).hex() == '800b40b9ff0200eb22050054', 'count-loop preimage mismatch')
    require(read(0x31E92B8 + 0x102 * 12, '<III') == (0x1108, 0x110B, 0),
            'Movie/SQ source domain preimage mismatch')
    require(read(0x31BBD50 + 0x46C * 8, '<II') == (0, 0x4AD), 'rule model binding preimage mismatch')

    expected_relocations = {}

    def pointer(va, target):
        require(read(va, '<Q') == (target,), 'pointer preimage mismatch: ' + hex(va))
        expected_relocations[va] = target

    # Pointer fields come only from the whole-record-pinned original menu shapes.
    for slot in (0x38, 0x50, 0x58, 0x60, 0x68, 0x88):
        target, = read(0x4376B28 + slot, '<Q')
        if target:
            pointer(0x4376B28 + slot, target)
    for i in range(8):
        for slot in (0x38, 0x50, 0x58, 0x60, 0x78, 0x90):
            target, = read(0x43795B8 + i * 0x98 + slot, '<Q')
            if target:
                pointer(0x43795B8 + i * 0x98 + slot, target)
    require(read(0x40253F0, '<QII') == (0x49AD840, 0x46C, 0x102), 'Movie island binding preimage mismatch')
    pointer(0x40253F0, 0x49AD840)
    for headers, state in ((MOVIE_HEADERS, 0x110A), (SQ_HEADERS, 0x110B)):
        for header, payload, count, case in headers:
            require(case == 0x49AD840 + (state - 0x1108) * 8, 'Movie/SQ case binding mismatch')
            require(read(header, '<QII') == (payload, count, 0), 'rule header preimage mismatch: ' + hex(header))
            require(raw(payload, count * ROW.size) == MODE_PAYLOAD, 'rule payload preimage mismatch: ' + hex(payload))
            pointer(header, payload)
            pointer(case, header)
    require(raw(0x324E080, 12).hex() == '000000000930000006300000', 'STILL rule preimage mismatch')
    for item, value, row in MODE_ROWS:
        require(read(row, '<I') == (item,) and read(row + 0x40, '<II') == (value, 0x4AD),
                'Focus Mode row binding mismatch')
    for va in MODAL_VAS:
        require(raw(va - 1, 2) == b'\x01\x00', 'modal preimage mismatch: ' + hex(va))
        product_va = va + 0x1B + FX30_PRODUCT_COLUMN - 0x19
        require(raw(product_va, 1) == b'\x01', 'existing product gate mismatch')

    header_vas = {header for header, _, _, _ in MOVIE_HEADERS + SQ_HEADERS}
    protected_vas = sorted((*MODAL_VAS, *(va + i for va in header_vas for i in range(16))))
    incoming = {header: [] for header, _, _, _ in MOVIE_HEADERS}
    observed_relocations = {}
    mode_rela_offset = None
    for index, (slot, kind, target) in enumerate(RELA.iter_unpack(elf.rela_bytes)):
        position = bisect_left(protected_vas, slot)
        overlaps = position < len(protected_vas) and protected_vas[position] < slot + 8
        require(not overlaps or slot in header_vas, 'relocation overwrites a protected field: ' + hex(slot))
        if slot in expected_relocations or any(va <= slot < va + size for va, size, _ in MENU_PREIMAGES):
            require(slot in expected_relocations and slot not in observed_relocations and
                    kind == elf.relative_type and target == expected_relocations[slot],
                    'active RELATIVE shape/target mismatch: ' + hex(slot))
            observed_relocations[slot] = target
        if target in incoming:
            incoming[target].append((slot, kind))
        if slot == MODE_HEADER:
            mode_rela_offset = elf.rela_off + index * RELA.size
    require(observed_relocations == expected_relocations, 'missing active RELATIVE')
    for header, _, _, case in MOVIE_HEADERS:
        require(incoming[header] == [(case, elf.relative_type)],
                'rule header is not an exclusive RELATIVE target: ' + hex(header))
    require(mode_rela_offset == MODE_RELA_FILE and
            RELA.unpack_from(source, mode_rela_offset) == (MODE_HEADER, elf.relative_type, 0x324E050),
            'Movie header active RELA preimage mismatch')

    output = bytearray(source)
    patches = []

    def change(category, va, before, after):
        offset = elf.file_offset(va, len(before))
        require(len(before) == len(after) and source[offset:offset + len(before)] == before,
                'patch block preimage mismatch: ' + hex(va))
        output[offset:offset + len(after)] = after
        patches.append({'category': category, 'va': hex(va), 'file_offset': hex(offset),
                        'before': before.hex(), 'after': after.hex()})

    for va in MODAL_VAS:
        change('mode_movie_modal', va, b'\x00', b'\x01')
    change('movie_mode_rule_header', MODE_HEADER, struct.pack('<QII', 0x324E050, 4, 0),
           struct.pack('<QII', 0x324E068, 1, 0))
    rela_addend_va = elf.rela_va + mode_rela_offset - elf.rela_off + 16
    change('movie_mode_rule_rela_addend', rela_addend_va, struct.pack('<q', 0x324E050), struct.pack('<q', 0x324E068))
    patches.sort(key=lambda entry: int(entry['file_offset'], 16))
    changed = sorted(int(entry['file_offset'], 16) + i for entry in patches
                     for i, (a, b) in enumerate(zip(bytes.fromhex(entry['before']), bytes.fromhex(entry['after']))) if a != b)
    require(tuple(changed) == EXPECTED_CHANGED_OFFSETS and len(changed) == 6, 'unexpected 6-byte whitelist')
    restored = bytearray(output)
    for entry in patches:
        offset = int(entry['file_offset'], 16)
        before = bytes.fromhex(entry['before'])
        restored[offset:offset + len(before)] = before
    require(len(output) == len(source) and restored == source, 'patch escaped the approved bytes')
    restored_rela = bytearray(output[elf.rela_off:elf.rela_off + elf.rela_size])
    addend_offset = mode_rela_offset - elf.rela_off + 16
    restored_rela[addend_offset:addend_offset + 8] = struct.pack('<q', 0x324E050)
    require(restored_rela == elf.rela_bytes, 'an unrelated RELA changed')
    require(struct.unpack_from('<QII', output, elf.file_offset(MODE_HEADER, 16)) == (0x324E068, 1, 0) and
            ROW.unpack_from(output, elf.file_offset(0x324E068, 12)) == (3, 0, 0, 0x3008, 0x3009),
            'Movie mode rule readback mismatch')
    for va, size in UNCHANGED_WINDOWS:
        offset = elf.file_offset(va, size)
        require(output[offset:offset + size] == source[offset:offset + size],
                'read-only Area/Tracking window changed: ' + hex(va))
    require(all(output[offset] == 1 for offset in BURST_OFFSETS), 'burst-v7 bytes changed')
    output_sha256 = hashlib.sha256(output).hexdigest()
    if expected_sha256 is not None:
        require(output_sha256 == OUTPUT_SHA256, 'Focus output identity mismatch')
    return bytes(output), {
        'profile': PROFILE, 'mode_only': True, 'direction': 'apply',
        'source_sha256': source_sha256, 'output_sha256': output_sha256,
        'original_source_sha256': ORIGINAL_APPFW_SHA256, 'restore_sha256': APPFW_SHA256,
        'preserved_burst_offsets': [hex(offset) for offset in BURST_OFFSETS],
        'original_changed_byte_count': len(changed) + len(BURST_OFFSETS), 'size': APPFW_SIZE,
        'input_size': len(source), 'output_size': len(output), 'size_delta': 0,
        'changed_byte_count': len(changed), 'changed_file_offsets': [hex(offset) for offset in changed],
        'patches': patches, 'modal_byte_count': 3, 'mode_parameter_id': '0x4ad', 'mode_values': [0, 1, 4],
        'visibility_product_column': FX30_PRODUCT_COLUMN, 'product_bits_preserved': True,
        'movie_mode_exclusion_values_removed': [0, 1, 4],
        'focus_area_unchanged': True, 'tracking_unchanged': True,
        'active_rela_addends_changed': 1, 'active_relative_slots_checked': len(expected_relocations),
        'exclusive_movie_header_references': {hex(header): hex(case) for header, _, _, case in MOVIE_HEADERS},
        'count_loop_va': '0x27013f8', 'count_loop_bytes': '800b40b9ff0200eb22050054',
        'original_submit_callbacks_preserved': True, 'focus_area_limit_behavior_preserved': True,
        'rule_payloads_preserved': True, 'other_exclusion_rules_preserved': True, 'sq_rules_preserved': True,
        'elf_layout_preserved': True, 'machine_code_preserved': True, 'resources_preserved': True,
        'selectable_verified': False, 'focus_verified': False, 'tracking_verified': False,
        'capture_verified': False, 'recording_verified': False, 'original_ap_verified': False,
        'limitations': [
            'This opt-in ordinary Movie profile removes only the three documented Focus Mode exclusions; other original guards can still reject selection.',
            'Shared second modal flags can expose extra grey S&Q items; original S&Q rules still reject them. S&Q functionality is not implemented.',
            'Focus Area, Tracking and their modal flags, rules, AF-mode, lens and recording restrictions are unchanged.',
            'Wide/Zone/Spot display callbacks and Focus Area Limit parameters 0xcf..0xdc are preserved; this patch neither forces visibility nor changes persistent values.',
            'Preset Focus, Semi Manual, the old 0x654 row, Full Time DMF and STILL rules are unchanged.',
            'Original UI selection, downstream AF/lens consumption, Tracking, recording and capture require separate runtime evidence; no BSS clearing or synthetic acknowledgement is used.',
        ],
    }


def restore_bytes(combo_source):
    combo_source = bytes(combo_source)
    require(hashlib.sha256(combo_source).hexdigest() == OUTPUT_SHA256, 'Focus restore source identity mismatch')
    require(len(combo_source) == APPFW_SIZE, 'truncated or wrong-size Focus restore source')
    require(all(combo_source[offset] == 1 for offset in BURST_OFFSETS), 'restore burst-v7 byte preimage mismatch')
    restored = bytearray(combo_source)
    # Only the 6 changed bytes are reversed; a forward rebuild pins every full block.
    for va in MODAL_VAS:
        restored[va - MENU_FILE_DELTA] = 0
    for offset, value in ((0x3DA7A70, 0x50), (0x3DA7A78, 4), (MODE_RELA_FILE + 16, 0x50)):
        restored[offset] = value
    require(hashlib.sha256(restored).hexdigest() == APPFW_SHA256, 'restored burst-v7 identity mismatch')
    rebuilt, audit = patch_bytes(restored)
    require(rebuilt == combo_source, 'Focus restore forward rebuild mismatch')
    audit.update(direction='restore', source_sha256=OUTPUT_SHA256, output_sha256=APPFW_SHA256,
                 original_changed_byte_count=len(BURST_OFFSETS))
    audit['patches'] = [dict(entry, before=entry['after'], after=entry['before']) for entry in audit['patches']]
    return bytes(restored), audit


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
    readback = path.read_bytes()
    require(readback == data, 'output readback mismatch')
    return hashlib.sha256(readback).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--manifest', type=Path)
    parser.add_argument('--force', action='store_true')
    parser.add_argument('--restore', action='store_true', help='remove only Focus Mode from the canonical v3 combo; keep burst-v7')
    args = parser.parse_args()
    paths = [path for path in (args.input, args.output, args.manifest) if path is not None]
    for index, path in enumerate(paths):
        require(not any(part.is_symlink() for part in (path, *path.parents)), 'refusing a symlink path')
        for other in paths[:index]:
            require(path.resolve() != other.resolve(), 'paths alias each other; refusing in-place patch')
            if path.exists() and other.exists():
                require(not path.samefile(other), 'paths are hardlink aliases')
    for path in (args.output, args.manifest):
        if path is not None and path.exists():
            require(path.is_file() and path.stat().st_nlink == 1, 'refusing a non-file or hardlink output')
            require(args.force, 'output exists; use --force for a generated copy')
    transform = restore_bytes if args.restore else patch_bytes
    input_sha256 = OUTPUT_SHA256 if args.restore else APPFW_SHA256
    patched, audit = transform(args.input.read_bytes())
    require(_write_atomic(args.output, patched) == audit['output_sha256'], 'output SHA readback mismatch')
    require(hashlib.sha256(args.input.read_bytes()).hexdigest() == input_sha256, 'original changed during build')
    if args.manifest:
        _write_atomic(args.manifest, (json.dumps(audit, indent=2, sort_keys=True) + '\n').encode('utf-8'))
    print(json.dumps(audit, indent=2, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
