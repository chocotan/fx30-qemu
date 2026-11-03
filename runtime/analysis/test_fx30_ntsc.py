import hashlib
import struct

import pytest

import fx30_ntsc


def seed():
    data = bytearray(0x2262FC)
    data[0x0C:0x10] = b'BK4\0'
    struct.pack_into('<II', data, 0x18, 0x30, fx30_ntsc.BANK_END - 0x30)
    data[fx30_ntsc.CP_START:] = b'\x5a' * (len(data) - fx30_ntsc.CP_START)
    checksum = sum(data[:0x20]) + sum(data[0x24:fx30_ntsc.BANK_END])
    struct.pack_into('<I', data, 0x20, checksum)
    return data


def test_ntsc_preserves_original_reset_and_cp_bank():
    source = seed()
    original = bytes(source)
    output, audit = fx30_ntsc.make_ntsc_backup(source, hashlib.sha256(source).hexdigest())
    assert source == original
    assert output[fx30_ntsc.PROPERTY_OFFSET:fx30_ntsc.PROPERTY_OFFSET + 2] == b'\x01\x00'
    assert output[fx30_ntsc.CP_START:] == original[fx30_ntsc.CP_START:]
    assert struct.unpack_from('<I', output, 0x20)[0] == sum(output[:0x20]) + sum(output[0x24:fx30_ntsc.BANK_END])
    assert audit['changed_file_offsets'] == ['0x20', '0x6ea10']
    assert not audit['runtime_verified']


def test_ntsc_rejects_wrong_identity_checksum_or_property():
    with pytest.raises(ValueError, match='identity'):
        fx30_ntsc.make_ntsc_backup(b'wrong')
    source = seed()
    source[0x100] ^= 1
    with pytest.raises(ValueError, match='checksum'):
        fx30_ntsc.make_ntsc_backup(source, None)
    source = seed()
    source[fx30_ntsc.PROPERTY_OFFSET + 1] = 1
    with pytest.raises(ValueError, match='property layout'):
        fx30_ntsc.make_ntsc_backup(source, None)
