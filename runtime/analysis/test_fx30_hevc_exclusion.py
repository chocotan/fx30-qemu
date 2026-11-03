import os
import struct
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
import fx30_hevc_exclusion as exclusion
from fx30_elf import Elf, extend, verify_extension
from fx30_elf_edits import apply_existing


@pytest.fixture(scope='module')
def linked():
    default = Path(__file__).resolve().parents[4] / 'scratch/fx30-qemu-work/usr/lib/appFw.so'
    path = Path(os.environ.get('FX30_APPFW', default))
    if not path.is_file():
        pytest.skip('set FX30_APPFW to the pinned original for rule integration checks')
    original = path.read_bytes()
    chunks, relatives = exclusion.prepare(original)
    stored, layout = extend(original, chunks, relatives)
    edits, retargets = exclusion.connect(original, layout)
    candidate, records = apply_existing(original, stored, layout, edits, retargets)
    return original, candidate, layout, records


def test_rejects_wrong_original_before_reading_tables():
    with pytest.raises(ValueError, match='identity'):
        exclusion.prepare(b'wrong original')


def test_rules_keep_old_adjacency_and_restore_storage_protection(linked):
    original, candidate, layout, records = linked
    assert exclusion.verify(original, candidate, layout)['status'] == 'PASS'
    restored = bytearray(candidate)
    for edit in records:
        before = bytes.fromhex(edit['before'])
        restored[edit['offset']:edit['offset'] + len(before)] = before
    verify_extension(original, bytes(restored), layout)
    elf = Elf(candidate)
    positions = layout['chunks']
    def body(name):
        pos = positions[name]
        return candidate[pos['offset']:pos['offset'] + pos['size']]
    assert list(exclusion.ROW.iter_unpack(body('hevc_quality_normalization_30'))) == [
        (0, 0, 0, exclusion.QUALITY_VALUES + 16, exclusion.QUALITY_VALUES + 14),
        (0, 0, 0, exclusion.QUALITY_VALUES + 23, exclusion.QUALITY_VALUES + 24)]
    assert list(exclusion.ROW.iter_unpack(body('hevc_quality_normalization_24'))) == [
        (0, 0, 0, exclusion.QUALITY_VALUES + 14, exclusion.QUALITY_VALUES + 16)]
    states = body('hevc_quality_normalization_states')
    assert struct.unpack_from('<Q', states, 16)[0] == struct.unpack_from('<Q', states, 24)[0]
    assert all(struct.unpack_from('<Q', states, v * 8)[0] == 0 for v in (0, 1, 5, 6, 7, 8, 9))
    assert positions['hevc_quality_normalization_island']['va'] >= max(h[3] + h[6] for h in Elf(original).loads)


def test_verifier_rejects_wrong_normalization_header(linked):
    original, candidate, layout, _ = linked
    changed = bytearray(candidate)
    offset = Elf(candidate).file_offset(exclusion.STANDARD_HEADERS[0][0] + 8, 4)
    struct.pack_into('<I', changed, offset, 0)
    with pytest.raises(ValueError, match='count'):
        exclusion.verify(original, bytes(changed), layout)
