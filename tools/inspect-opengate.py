#!/usr/bin/env python3
"""Inspect the pinned FX30 normal-movie geometry; never patch or execute firmware."""
import argparse
import hashlib
import json
from math import gcd
from pathlib import Path
import struct

from fx30_elf import Elf

MPR_SHA256 = '2ba4e927c2f9eef19802c46adbce8de3902536af300a9827b22356658924e9ce'
MPR_SIZE = 3517008
COMBINATIONS = 0x2CB138
COMBINATION_COUNT = 13
COMBINATION = struct.Struct('<IHHIIII')
# Original GetVideoResolution's indexed table; not a dimensions lookup guessed by size.
RESOLUTIONS = 0x2CBBF8
EXPECTED_RESOLUTIONS = bytes((3, 2, 3, 2, 4, 3, 2, 3, 255, 3, 2, 1, 6))
SHT_DYNSYM, SHT_STRTAB = 11, 3
SYMBOL = struct.Struct('<IBBHQQ')
SYMBOL_NAME = b'_ZN3mpr16g_videoParamCombE'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def _symbol(elf):
    """Read the actual exported object, not a coincidental width/height match."""
    found = []
    for section in elf.sh:
        if section[1] != SHT_DYNSYM:
            continue
        require(section[9] == SYMBOL.size and section[5] % SYMBOL.size == 0,
                'unsupported MPR dynamic symbol layout')
        require(section[6] < len(elf.sh), 'bad MPR symbol string table index')
        strings = elf.sh[section[6]]
        require(strings[1] == SHT_STRTAB, 'MPR symbol names are not a string table')
        names = elf.data[strings[4]:strings[4] + strings[5]]
        for offset in range(section[4], section[4] + section[5], SYMBOL.size):
            name, info, _, owner, value, size = SYMBOL.unpack_from(elf.data, offset)
            require(name < len(names), 'MPR symbol name out of range')
            stop = names.find(b'\0', name)
            require(stop >= 0, 'unterminated MPR symbol name')
            if names[name:stop] == SYMBOL_NAME:
                require(info & 15 == 1 and owner != 0, 'MPR combination symbol is not a defined object')
                found.append((value, size))
    require(found == [(COMBINATIONS, COMBINATION_COUNT * COMBINATION.size)],
            'MPR normal video combination symbol changed')
    return found[0]


def inspect_bytes(source):
    source = bytes(source)
    require(len(source) == MPR_SIZE and hashlib.sha256(source).hexdigest() == MPR_SHA256,
            'FX30 libmpr source identity mismatch')
    elf = Elf(source)
    require(elf.e[2] == 183, 'expected AArch64 FX30 libmpr')
    address, size = _symbol(elf)
    file_offset = elf.file_offset(address, size)
    table = source[file_offset:file_offset + size]
    offset = elf.file_offset(RESOLUTIONS, COMBINATION_COUNT)
    require(source[offset:offset + COMBINATION_COUNT] == EXPECTED_RESOLUTIONS,
            'MPR resolution consumer table changed')
    rows = []
    for index, (codec, width, height, aspect, color, depth, gop) in enumerate(COMBINATION.iter_unpack(table)):
        require(width > 0 and height > 0, 'zero-sized normal movie combination')
        divisor = gcd(width, height)
        rows.append({
            'id': index, 'va': hex(address + index * COMBINATION.size),
            'file_offset': hex(file_offset + index * COMBINATION.size),
            'codec_code': codec, 'width': width, 'height': height,
            'pixel_ratio': [width // divisor, height // divisor],
            'stored_aspect_code': aspect, 'color_code': color,
            'bit_depth_code': depth, 'gop_code': gop,
            'resolution_query_code': EXPECTED_RESOLUTIONS[index],
            'square_pixel_three_by_two': width * 2 == height * 3,
        })
    return {
        'schema': 1, 'profile': 'fx30-normal-movie-geometry-readonly-v1',
        'source_sha256': MPR_SHA256, 'source_size': len(source),
        'symbol': SYMBOL_NAME.decode(), 'symbol_va': hex(address),
        'symbol_size': size, 'row_size': COMBINATION.size, 'rows': rows,
        'table_sha256': hashlib.sha256(table).hexdigest(),
        'three_by_two_normal_video_ids': [r['id'] for r in rows if r['square_pixel_three_by_two']],
        'hevc_geometry_ids': [r['id'] for r in rows if r['codec_code'] == 1],
        'firmware_executed': False, 'source_modified': False,
        'opengate_verified': False, 'capture_verified': False, 'recording_verified': False,
        'limits': [
            'Only the named normal-MPR combination table and resolution consumer are inventoried.',
            'A 3:2 pixel tuple alone cannot prove full sensor field of view or continuous readout.',
            'Generic 8K/4K entries are not proof of the FX30 sensor or encoder hardware accepting them.',
            'Sensor modes, ISP/source geometry, buffers, codec channels and original MP4 writeback require independent evidence.',
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--libmpr', type=Path, required=True)
    args = parser.parse_args()
    try:
        report = inspect_bytes(args.libmpr.read_bytes())
    except (OSError, ValueError) as error:
        parser.exit(1, str(error) + '\n')
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
