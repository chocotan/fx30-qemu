"""Pinned original plus legacy/compact pointer graphs; no firmware execution."""
import importlib.util
import os
from pathlib import Path
import sys

import pytest

TOOLS = Path(__file__).resolve().parents[2] / 'tools'
sys.path.insert(0, str(TOOLS))
import fx30_elf as elf

SPEC = importlib.util.spec_from_file_location('hevc_compact_builder', TOOLS / 'patch-appfw-hevc30.py')
builder = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(builder)


@pytest.fixture(scope='module')
def built():
    path = Path(os.environ.get('FX30_APPFW', TOOLS.parent / 'runtime/analysis/ui-originals/appFw.so'))
    if not path.is_file():
        pytest.skip('set FX30_APPFW to the pinned privately acquired original')
    original = path.read_bytes()
    legacy, old_audit = builder.patch_bytes(original)
    compact, audit = builder.patch_bytes(original, compact=True)
    assert path.read_bytes() == original
    return original, legacy, old_audit, compact, audit


def test_compact_removes_the_old_table_copy_without_changing_original_mappings(built):
    original, legacy, old_audit, compact, audit = built
    old, new = elf.Elf(original), elf.Elf(compact)
    assert elf.sha256(legacy) == '8f3960ef9d1171ca5f2bb5354db59dea6f8f76d807ea5b26598757f67509e50b'
    assert len(compact) == 79349864 and len(compact) - len(original) == 317760
    assert len(legacy) - len(compact) == 22613480
    assert new.loads[:len(old.loads)] == old.loads and new.sh == old.sh
    for tag in (elf.DT_RELA, elf.DT_RELASZ, elf.DT_RELAENT, elf.DT_RELACOUNT):
        assert new.tags[tag] == old.tags[tag]
    assert audit['profile'] == 'fx30-hevc30-menu-model-v4-compact-init'
    assert len(audit['semantic_edits']) == len(old_audit['semantic_edits']) == 93
    assert all(check['status'] == 'PASS' for check in audit['static_checks'].values())
    assert not audit['runtime_verified'] and not audit['recording_verified']


def test_existing_rela_changes_are_exactly_the_eleven_authorized_addends(built):
    original, _, _, compact, audit = built
    old = elf.Elf(original)
    records = [r for r in audit['semantic_edits'] if r['reason'].startswith('active RELA addend')]
    assert len(records) == 11
    restored = bytearray(compact[old.rela_off:old.rela_off + old.rela_size])
    for record in records:
        offset = record['offset'] - old.rela_off
        assert offset % 24 == 16 and len(bytes.fromhex(record['before'])) == 8
        assert original[record['offset']:record['offset'] + 8].hex() == record['before']
        restored[offset:offset + 8] = bytes.fromhex(record['before'])
    assert restored == old.rela_bytes


def test_all_effective_pointer_targets_and_business_edits_equal_legacy(built):
    _, legacy, old_audit, compact, audit = built
    assert elf.relative_targets(elf.Elf(legacy)) == elf.relative_targets(elf.Elf(compact), audit['storage'])
    old_edits = [r for r in old_audit['semantic_edits'] if not r['reason'].startswith('active RELA addend')]
    new_edits = [r for r in audit['semantic_edits'] if not r['reason'].startswith('active RELA addend')]
    assert old_edits == new_edits
    for name, before in old_audit['storage']['chunks'].items():
        after = audit['storage']['chunks'][name]
        assert {key: before[key] for key in ('offset', 'va', 'size', 'permission')} == {
            key: after[key] for key in ('offset', 'va', 'size', 'permission')}
        assert legacy[before['offset']:before['offset'] + before['size']] == compact[
            after['offset']:after['offset'] + after['size']]
    assert len(audit['storage']['relative_relocations']) == 4232
    assert audit['storage']['chunks'][elf.INIT_FIXUPS]['size'] == 4232 * 8
    assert audit['storage']['chunks'][elf.INIT_CODE]['size'] == 80
    # The added initializer changes no existing callback, model or instruction patch.
    assert old_audit['frame_rates'] == audit['frame_rates']
    assert old_audit['quality_models'] == audit['quality_models']
