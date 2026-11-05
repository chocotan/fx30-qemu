#!/usr/bin/env python3
"""Verify fixed FX30 Pixel Shift source contracts; never runs or patches firmware."""
from pathlib import Path
import argparse
import hashlib
import json
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
from fx30_elf import Elf, RELA

IDENTITIES = {
    'appfw': (79032104, '72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883'),
    'cp': (17220776, '2877ba56332e9157bfea7610b2ac8561e6edfbea9c26ff8bafa0531f8fe3a247'),
    'mpr': (3517008, '2ba4e927c2f9eef19802c46adbce8de3902536af300a9827b22356658924e9ce'),
}
ROW = struct.Struct('<BBHii')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify(appfw, cp, mpr):
    images = {'appfw': appfw, 'cp': cp, 'mpr': mpr}
    for name, data in images.items():
        size, digest = IDENTITIES[name]
        require(len(data) == size and hashlib.sha256(data).hexdigest() == digest, 'wrong original ' + name)
    app, library = Elf(appfw), Elf(mpr)

    def read(elf, va, size):
        offset = elf.file_offset(va, size)
        return elf.data[offset:offset + size]

    def au32(va):
        return struct.unpack('<I', read(app, va, 4))[0]

    relatives = {slot: value for slot, kind, value in RELA.iter_unpack(app.rela_bytes)
                 if kind == app.relative_type and 0x4300000 <= slot < 0x4900000}

    def pointer(slot, expected):
        require(struct.unpack('<Q', read(app, slot, 8))[0] == relatives.get(slot) == expected,
                'active RELATIVE mismatch: ' + hex(slot))

    gates = [0x4377348 + 0x32]
    pointer(0x4377348 + 0x38, 0x437A5C0)
    require(au32(0x4377348 + 0x34) == 3 and au32(0x4377348 + 0x44) == 0x435, 'mode parent')
    for slot, target in [(0x58, 0x1E20B0C), (0x60, 0x1E37D34), (0x68, 0x1E4CC88)]:
        pointer(0x4377348 + slot, target)
    for index, base in enumerate([0x437A5C0, 0x437A658, 0x437A6F0]):
        require((au32(base), au32(base + 0x40), au32(base + 0x44)) == (0x2BA + index, index, 0x435), 'mode identity')
        pointer(base + 0x38, 0x1E34708)
        gates.append(base + 0x22)
    for mode, base, parameter in [(0x437A658, 0x43CE468, 0x676), (0x437A6F0, 0x43D1130, 0x677)]:
        require(au32(mode + 0x8C) == 9, 'interval count')
        pointer(mode + 0x90, base)
        for index in range(9):
            row = base + index * 0x50
            require((au32(row + 0x44), au32(row + 0x48)) == (index, parameter), 'interval model')
            pointer(row + 0x28, 0x1E34708)
            gates.append(row + 0x15)
    whole = {0x435: 0x37E09AC, 0x676: 0x37E0D34, 0x677: 0x37E0D3C}
    raw_type = {0x387: 0x37E0894, 0x38D: 0x37E089C, 0x393: 0x37E08A4}
    for pid, va in (whole | raw_type).items():
        require((au32(va - 4), au32(va)) == (pid, 0), 'whole-parameter rejection')
    gates += list(whole.values())
    require(len(set(gates)) == 25 and all(read(app, va, 1) == b'\0' for va in gates), 'known product gates')

    # Fixed-value restrictions plus parameter locks, for each of the two active modes.
    rules = [
        (0x252, 0x219F, 0x3254750, 0x3256358), (0x253, 0x21A5, 0x3257678, 0x3258578),
        (0x271, 0x2297, 0x325E918, 0x325FFD8), (0x272, 0x229B, 0x3262350, 0x3264D58),
        (0x273, 0x22A2, 0x325E930, 0x325FFF0), (0x274, 0x22A6, 0x3262368, 0x3264D70),
        (0x285, 0x2344, 0x3254438, 0x3255730), (0x29C, 0x23D8, 0x324D1F0, 0x324F6D0),
        (0x29E, 0x23E1, 0x3256410, 0x3257690), (0x4C7, 0x333D, 0x325D1A0, 0x325E988),
        (0x4C8, 0x3342, 0x3248950, 0x324B930), (0x574, 0x35A5, 0x3253670, 0x3254898),
        (0x63E, 0x3AC7, 0x3257010, 0x3258050), (0x65B, 0x3B3F, 0x3262338, 0x3264D20),
        (0x66B, 0x3BAE, 0x325B820, 0x325DEC8), (0x66C, 0x3BAF, 0x3255578, 0x3257038),
    ]
    for exclusion, value, first, second in rules:
        for va in [first, second]:
            expected = [(1, 0, 0, -2147483648, value), (6, 2, 0, exclusion, exclusion)]
            require(list(ROW.iter_unpack(read(app, va, 24))) == expected, 'original rule pair ' + hex(va))

    def bl(elf, va):
        word = struct.unpack('<I', read(elf, va, 4))[0]
        require(word & 0xFC000000 == 0x94000000, 'expected A64 BL')
        immediate = word & 0x3FFFFFF
        return va + ((immediate ^ 0x2000000) - 0x2000000) * 4

    edges = {0x2DD818C: 0x2E33F20, 0x2D16900: 0x2DD8164, 0x2D252D8: 0x2DD8164,
             0x2D9EEA4: 0x2DD8164, 0x2DB5490: 0x2DD81A4, 0x2DD81CC: 0x2E33EB4,
             0x2DC3DDC: 0x2DB7D48, 0x2DC3DEC: 0x2DB7974, 0x2DC3DF8: 0x2DB7C1C,
             0x2DB773C: 0x2DD6764, 0x2DB77D4: 0x2DD6764, 0x2DD678C: 0x2E35928,
             0x2DBA25C: 0x2DDACA4, 0x2DBA304: 0x2DDAD24, 0x2DBA364: 0x2DD87E4,
             0x2DB73CC: 0x2DD8764, 0x2DAE198: 0x2DD8724, 0x2DCD4A0: 0x2DD87A4}
    require(all(bl(app, va) == target for va, target in edges.items()), 'AP direct call edge')
    require(au32(0x2DB7F3C) == 0x52800080 and au32(0x2DB8068) == 0x52800200, '4/16 count assignments')

    def cpread(va, size):
        offset = va - 0x108000
        require(0 <= offset and offset + size <= len(cp), 'CP source range')
        return cp[offset:offset + size]

    require(struct.unpack('<5I', cpread(0x1036E40, 20)) == (0x40EE, 0x312B71, 0, 0, 0x31D359), 'CP configure table')
    require(struct.unpack('<5I', cpread(0x1036E54, 20)) == (0x40EF, 0x312BBD, 0, 0, 0x821781), 'CP clear table')
    require(cpread(0x312B70, 14).hex() == '017a46f63870c0f21f10c0f87c11', 'CP configure byte load / original state store')
    require(struct.unpack('<I', read(library, 0x276DBC, 4))[0] == 0x528405E1, 'MakerNote tag 0x202f')
    require(struct.unpack('<I', read(library, 0x276DB4, 4))[0] == 0x528000C3, 'MakerNote six-byte limit')
    require(bl(library, 0x276DC0) == 0xC63D8, 'actual MakerNote reader call')
    return {'status': 'PASS_static_contracts', 'sources_sha256': {k: v[1] for k, v in IDENTITIES.items()},
            'known_product_rejection_bytes': 25, 'separate_raw_type_rejections': 3,
            'fixed_targets_for_each_active_mode': 16, 'original_rule_rows_checked': 64,
            'ap_direct_call_edges_checked': len(edges), 'cp_tables': ['0x40ee', '0x40ef'],
            'makernote_tag_read_side_only': '0x202f', 'firmware_executed': False,
            'physical_device_operations': False, 'pixel_shift_verified': False, 'capture_verified': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in IDENTITIES:
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    result = verify(*(getattr(args, name).read_bytes() for name in IDENTITIES))
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
