#!/usr/bin/env python3
"""Check FX30 CMOS entry source contracts; never executes or changes firmware."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

HERE = Path(__file__).resolve().parent


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify(cp, appfw):
    evidence = json.loads((HERE / 'cmos-entry-evidence.json').read_text())
    images = {'cp': cp, 'appfw': appfw}
    for name, data in images.items():
        identity = evidence['sources'][name]
        require(len(data) == identity['bytes'] and
                hashlib.sha256(data).hexdigest() == identity['sha256'],
                'wrong original ' + name)

    def cpread(va, size):
        offset = int(va, 16) - 0x108000
        require(0 <= offset and offset + size <= len(cp), 'CP range: ' + va)
        return cp[offset:offset + size]

    contract = evidence['cp_contracts']
    for va, row in contract['bytes'].items():
        expected = bytes.fromhex(row['hex'])
        require(cpread(va, len(expected)) == expected, 'CP byte contract: ' + va)
    for va, pointer in contract['vtable_words'].items():
        require(struct.unpack('<I', cpread(va, 4))[0] == int(pointer, 16),
                'IMX684 vtable: ' + va)
    for va, command in contract['descriptor_commands'].items():
        require(struct.unpack('<H', cpread(va, 2))[0] == int(command, 16),
                'descriptor: ' + va)
    for va, words in contract['command_tables'].items():
        require(list(struct.unpack('<5I', cpread(va, 20))) ==
                [int(word, 16) for word in words], 'command table: ' + va)
    for fragment in evidence['ap_fragments']:
        offset = int(fragment['file_offset'], 16)
        size = fragment['length']
        require(0 <= offset and offset + size <= len(appfw), 'AP fragment range')
        require(hashlib.sha256(appfw[offset:offset + size]).hexdigest() == fragment['sha256'],
                'AP fragment: ' + fragment['name'])
    return {'status': 'PASS_cmos_entry_static_contracts',
            'cp_byte_contracts': len(contract['bytes']),
            'imx684_vtable_slots': len(contract['vtable_words']),
            'descriptor_commands': len(contract['descriptor_commands']),
            'capture_command_tables': len(contract['command_tables']),
            'ap_fragment_hashes': len(evidence['ap_fragments']),
            'dedicated_psms_cmos_entry_verified': False,
            'pixel_shift_to_cmos_path_closed': False,
            'firmware_executed_by_this_check': False,
            'physical_device_operations': False,
            'pixel_shift_verified': False, 'capture_verified': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cp', type=Path, required=True)
    parser.add_argument('--appfw', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(verify(args.cp.read_bytes(), args.appfw.read_bytes()), indent=2))


if __name__ == '__main__':
    main()
