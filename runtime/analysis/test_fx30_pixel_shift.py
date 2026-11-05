import collections
import importlib.util
from pathlib import Path
import struct
import sys

import pytest

TOOLS = Path(__file__).resolve().parents[2] / 'tools'
sys.path.insert(0, str(TOOLS))
SPEC = importlib.util.spec_from_file_location('patch_appfw_pixel_shift', TOOLS / 'patch-appfw-pixel-shift.py')
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)

EXPECTED_OFFSETS = tuple(sorted((
    0x37E0894, 0x37E089C, 0x37E08A4, 0x37E09AC, 0x37E0D34, 0x37E0D3C,
    0x436737A, 0x436A5E2, 0x436A67A, 0x436A712,
    *(0x43BE47D + 0x50 * value for value in range(9)),
    *(0x43C1145 + 0x50 * value for value in range(9)),
)))


@pytest.fixture(scope='module')
def original():
    path = Path(__file__).resolve().parent / 'ui-originals/appFw.so'
    if not path.exists():
        pytest.skip('private pinned FX30 original unavailable')
    data = path.read_bytes()
    assert len(data) == 79032104
    assert MODULE.hashlib.sha256(data).hexdigest() == MODULE.APPFW_SHA256
    return data


@pytest.fixture(scope='module')
def patched(original):
    source = bytearray(original)
    result = MODULE.patch_bytes(source)
    assert source == original
    return result


def test_exact_28_byte_patch_has_no_growth_or_other_changes(original, patched):
    output, audit = patched
    assert len(output) == len(original) == 79032104
    differences = tuple(index for index, (before, after) in enumerate(zip(original, output)) if before != after)
    assert differences == EXPECTED_OFFSETS
    assert all(original[offset] == 0 and output[offset] == 1 for offset in differences)
    restored = bytearray(output)
    for offset in differences:
        restored[offset] = 0
    assert restored == original
    assert audit['profile'] == 'appfw-native-pixel-shift-menu-v1'
    assert audit['changed_file_offsets'] == [hex(offset) for offset in EXPECTED_OFFSETS]
    assert audit['changed_byte_count'] == 28 and audit['size_delta'] == 0
    assert audit['input_size'] == audit['output_size'] == 79032104
    assert audit['source_sha256'] == MODULE.APPFW_SHA256
    assert audit['output_sha256'] == MODULE.hashlib.sha256(output).hexdigest()


def test_original_code_callbacks_rules_and_active_relas_survive(original, patched):
    output, audit = patched
    before, after = MODULE.Elf(original), MODULE.Elf(output)
    assert before.e == after.e and before.ph == after.ph and before.sh == after.sh
    assert before.dynamic_entries == after.dynamic_entries
    assert before.rela_bytes == after.rela_bytes
    text = before.sh[before.names.index('.text')]
    assert original[text[4]:text[4] + text[5]] == output[text[4]:text[4] + text[5]]
    # All original exclusion islands and rule rows lie outside the 28 product gates.
    assert original[0x31BBD50:0x37A0000] == output[0x31BBD50:0x37A0000]
    for va, size, _ in MODULE.MENU_PREIMAGES:
        offset = before.file_offset(va, size)
        restored = bytearray(output[offset:offset + size])
        for changed in EXPECTED_OFFSETS:
            if offset <= changed < offset + size:
                restored[changed - offset] = 0
        assert restored == original[offset:offset + size]
    assert audit['menu_relative_slots_checked'] == 56
    for key in ('original_submit_callbacks_preserved', 'resources_preserved', 'runtime_exclusion_preserved',
                'original_rules_preserved', 'elf_layout_preserved', 'rela_bytes_preserved',
                'relocation_overlap_checked'):
        assert audit[key] is True


def test_manifest_classifies_every_byte_and_keeps_runtime_claims_false(patched):
    _, audit = patched
    gates = audit['product_gates']
    assert [int(entry['file_offset'], 16) for entry in gates] == list(EXPECTED_OFFSETS)
    assert all((entry['before'], entry['after']) == ('00', '01') for entry in gates)
    assert collections.Counter(entry['category'] for entry in gates) == {
        'parent_visibility': 1, 'mode_visibility': 3, 'interval_visibility': 18,
        'pixel_shift_parameter_support': 3, 'raw_type_parameter_support': 3,
    }
    for entry in gates:
        delta = 0x10000 if entry['category'].endswith('visibility') else 0
        assert int(entry['va'], 16) - int(entry['file_offset'], 16) == delta
    assert audit['known_pixel_shift_product_gate_count'] == 25
    assert audit['raw_type_product_gate_count'] == 3
    assert 'whole-parameter' in audit['raw_type_support_scope']
    assert 'per-value support unverified' in audit['raw_type_support_scope']
    assert {entry['parameter_id'] for entry in gates if entry['category'] == 'raw_type_parameter_support'} == {
        '0x387', '0x38d', '0x393'}
    assert audit['mode_values'] == [0, 1, 2] and audit['mode_shot_counts'] == [0, 4, 16]
    assert audit['interval_values'] == list(range(9))
    assert audit['interval_seconds'] == [0, 1, 2, 3, 4, 5, 10, 15, 30]
    assert audit['interval_zero_label'] == 'Shortest'
    assert audit['visibility_product_column'] == 7
    assert all(audit[key] is False for key in ('selectable_verified', 'pixel_shift_verified', 'capture_verified'))


def test_wrong_identity_is_rejected_before_parsing(monkeypatch):
    def forbidden(*args):
        raise AssertionError('unidentified bytes reached the ELF parser')
    monkeypatch.setattr(MODULE, 'Elf', forbidden)
    with pytest.raises(ValueError, match='identity'):
        MODULE.patch_bytes(b'not FX30')
    with pytest.raises(ValueError, match='identity'):
        MODULE.patch_bytes(b'not FX30', expected_sha256='00' * 32)


@pytest.mark.parametrize('offset', [0, 0x1E20B0C, 0x3254750, 0x4367348, 0x43BE46C])
def test_default_identity_rejects_tampered_firmware(original, offset):
    source = bytearray(original)
    source[offset] ^= 1
    with pytest.raises(ValueError, match='identity'):
        MODULE.patch_bytes(source)


@pytest.mark.parametrize('offset', [
    0x4367348, 0x4367348 + 0x34, 0x4367348 + 0x58,
    0x436A5C0, 0x436A658 + 0x44, 0x436A6F0 + 0x90,
    0x43BE468 + 4, 0x43BE468 + 0x30, 0x43C1130 + 0x44,
])
def test_test_only_hash_bypass_still_requires_complete_menu_preimages(original, offset):
    source = bytearray(original)
    source[offset] ^= 1
    with pytest.raises(ValueError, match='preimage'):
        MODULE.patch_bytes(source, expected_sha256=None)


@pytest.mark.parametrize('offset', [0x37E0890, 0x37E0894, 0x37E09A8, 0x37E0D34, 0x37E0D38])
def test_test_only_hash_bypass_keeps_whole_parameter_preimages(original, offset):
    source = bytearray(original)
    source[offset] ^= 1
    with pytest.raises(ValueError, match='whole-parameter'):
        MODULE.patch_bytes(source, expected_sha256=None)


def test_truncation_and_repeat_patch_are_rejected(original, patched):
    with pytest.raises(ValueError, match='wrong-size'):
        MODULE.patch_bytes(original[:-1], expected_sha256=None)
    with pytest.raises(ValueError, match='identity'):
        MODULE.patch_bytes(patched[0])
    with pytest.raises(ValueError, match='preimage'):
        MODULE.patch_bytes(patched[0], expected_sha256=None)


@pytest.mark.parametrize('damage', ['target', 'missing', 'duplicate', 'gate-overlap'])
def test_active_relative_shape_is_required_even_without_identity(original, damage):
    elf = MODULE.Elf(original)
    source = bytearray(original)
    slots = [0x4377348 + 0x58, 0x4377348 + 0x60]
    entries = {slot: (index, kind, target)
               for index, (slot, kind, target) in enumerate(MODULE.RELA.iter_unpack(elf.rela_bytes))
               if slot in slots}
    index, kind, target = entries[slots[0]]
    if damage == 'target':
        slot, target = slots[0], target + 4
    elif damage == 'missing':
        slot = 0x100
    elif damage == 'duplicate':
        slot, (_, kind, target) = slots[1], entries[slots[1]]
    else:
        slot = 0x4377348 + 0x30  # Overlaps the product byte at +0x32.
    MODULE.RELA.pack_into(source, elf.rela_off + index * MODULE.RELA.size, slot, kind, target)
    with pytest.raises(ValueError, match='RELATIVE|relocation overwrites'):
        MODULE.patch_bytes(source, expected_sha256=None)


@pytest.mark.parametrize('kind,first,second', [
    ('same', 'input', 'output'), ('same', 'input', 'manifest'), ('same', 'output', 'manifest'),
    ('hardlink', 'input', 'output'), ('hardlink', 'input', 'manifest'), ('hardlink', 'output', 'manifest'),
    ('symlink', 'input', None), ('symlink', 'output', None), ('symlink', 'manifest', None),
    ('broken-symlink', 'output', None), ('broken-symlink', 'manifest', None),
])
def test_cli_rejects_aliases_before_building(tmp_path, monkeypatch, kind, first, second):
    paths = {role: tmp_path / (role + '.bin') for role in ('input', 'output', 'manifest')}
    for role, path in paths.items():
        path.write_bytes(role.encode())
    if kind == 'same':
        paths[second] = paths[first]
    elif kind == 'hardlink':
        paths[second].unlink()
        paths[second].hardlink_to(paths[first])
    else:
        target = tmp_path / 'target.bin'
        if kind == 'symlink':
            target.write_bytes(b'protected target')
        paths[first].unlink()
        paths[first].symlink_to(target)
    before = {path: path.read_bytes() for path in tmp_path.iterdir() if not path.is_symlink()}
    argv = ['patch-appfw-pixel-shift.py', '--force']
    for role, path in paths.items():
        argv += ['--' + role, str(path)]
    monkeypatch.setattr(sys, 'argv', argv)
    def forbidden(*args):
        raise AssertionError('an alias reached the builder')
    monkeypatch.setattr(MODULE, 'patch_bytes', forbidden)
    with pytest.raises(ValueError, match='alias|symlink|in-place'):
        MODULE.main()
    assert all(path.read_bytes() == data for path, data in before.items())


def test_cli_never_disables_the_pinned_identity(tmp_path, monkeypatch):
    source, output = tmp_path / 'wrong.so', tmp_path / 'derived.so'
    source.write_bytes(b'unknown firmware')
    monkeypatch.setattr(sys, 'argv', ['patch-appfw-pixel-shift.py', '--input', str(source), '--output', str(output)])
    with pytest.raises(ValueError, match='identity'):
        MODULE.main()
    assert source.read_bytes() == b'unknown firmware'
    assert not output.exists()


def test_cli_atomic_output_manifest_and_source_readback(tmp_path, monkeypatch, original, patched):
    source = tmp_path / 'original.so'
    source.write_bytes(original)
    output, manifest = tmp_path / 'out/appFw.so', tmp_path / 'audit/manifest.json'
    monkeypatch.setattr(sys, 'argv', ['patch-appfw-pixel-shift.py', '--input', str(source), '--output', str(output),
                                   '--manifest', str(manifest)])
    monkeypatch.setattr(MODULE, 'patch_bytes', lambda data: patched if data == original else None)
    assert MODULE.main() == 0
    assert output.read_bytes() == patched[0]
    assert MODULE.json.loads(manifest.read_text()) == patched[1]
    assert source.read_bytes() == original
    with pytest.raises(ValueError, match='output exists'):
        MODULE.main()


@pytest.mark.parametrize('role', ['output', 'manifest'])
def test_cli_refuses_unrelated_hardlinked_outputs(tmp_path, monkeypatch, role):
    source = tmp_path / 'original.so'
    source.write_bytes(b'original')
    output, manifest = tmp_path / 'output.so', tmp_path / 'manifest.json'
    other = tmp_path / 'preserve.bin'
    other.write_bytes(b'preserve')
    (output if role == 'output' else manifest).hardlink_to(other)
    monkeypatch.setattr(sys, 'argv', ['patch-appfw-pixel-shift.py', '--input', str(source), '--output', str(output),
                                   '--manifest', str(manifest), '--force'])
    with pytest.raises(ValueError, match='hardlink'):
        MODULE.main()
    assert source.read_bytes() == b'original' and other.read_bytes() == b'preserve'


def test_atomic_write_failure_preserves_existing_file_and_removes_temporary(tmp_path, monkeypatch):
    output = tmp_path / 'derived.so'
    output.write_bytes(b'keep existing')
    def fail(*args):
        raise OSError('simulated fsync failure')
    monkeypatch.setattr(MODULE.os, 'fsync', fail)
    with pytest.raises(OSError, match='fsync failure'):
        MODULE._write_atomic(output, b'new candidate')
    assert output.read_bytes() == b'keep existing'
    assert list(tmp_path.iterdir()) == [output]
