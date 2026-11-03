"""Derive the FX30 NTSC QEMU seed; never write the original BK4 or a device."""
import hashlib
import struct

BACKUP_SHA256 = 'e92ace0c72d9720691c3a997d02bc12f25982bcddfd0813dbb5ff580826656a6'
PROPERTY_ID = 0x010704FD
PROPERTY_OFFSET = 0x6EA10
BANK_END = 0xD2560
CP_START = 0xD3000


def make_ntsc_backup(source, expected_sha256=BACKUP_SHA256):
    source = bytes(source)
    if expected_sha256 and hashlib.sha256(source).hexdigest() != expected_sha256:
        raise ValueError('NTSC BK4 source identity mismatch')
    if len(source) != 0x2262FC or source[0x0C:0x10] != b'BK4\0':
        raise ValueError('unsupported FX30 BK4 layout')
    start, size = struct.unpack_from('<II', source, 0x18)
    if start + size != BANK_END or source[PROPERTY_OFFSET:PROPERTY_OFFSET + 2] != b'\0\0':
        raise ValueError('unsupported FX30 NTSC property layout')
    stored = struct.unpack_from('<I', source, 0x20)[0]
    calculated = (sum(source[:0x20]) + sum(source[0x24:BANK_END])) & 0xFFFFFFFF
    if stored != calculated:
        raise ValueError('NTSC source bank checksum mismatch')
    output = bytearray(source)
    output[PROPERTY_OFFSET] = 1
    struct.pack_into('<I', output, 0x20, (calculated + 1) & 0xFFFFFFFF)
    changed = [i for i, (before, after) in enumerate(zip(source, output)) if before != after]
    if any(i != PROPERTY_OFFSET and not 0x20 <= i < 0x24 for i in changed):
        raise ValueError('NTSC patch escaped its whitelist')
    if output[CP_START:] != source[CP_START:]:
        raise ValueError('NTSC patch changed CP bank')
    return bytes(output), {
        'profile': 'fx30-ntsc-seed-v1', 'source_sha256': hashlib.sha256(source).hexdigest(),
        'output_sha256': hashlib.sha256(output).hexdigest(), 'property_id': hex(PROPERTY_ID),
        'property_offset': hex(PROPERTY_OFFSET), 'backup_value': 1, 'model_value': 0,
        'checksum_before': stored, 'checksum_after': (calculated + 1) & 0xFFFFFFFF,
        'changed_file_offsets': [hex(i) for i in changed], 'cp_bank_preserved': True,
        'runtime_verified': False,
    }
