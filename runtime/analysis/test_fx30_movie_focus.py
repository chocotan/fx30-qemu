import collections
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import struct
import sys

import pytest

TOOLS = Path(__file__).resolve().parents[2] / 'tools'
sys.path.insert(0, str(TOOLS))
SPEC = importlib.util.spec_from_file_location('patch_appfw_movie_focus', TOOLS / 'patch-appfw-movie-focus.py')
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)

EXPECTED_SHA256 = '8d09a190c1eb3da9783f72fa5d1c638e5a3d5a50889b61498e56a34b8c4fe137'
EXPECTED_BURST_OFFSETS = (0x37A963C, 0x37E0CD4, 0x4315DB2, 0x4373295, 0x43732E5, 0x4373335, 0x4373385)
EXPECTED_MODAL_OFFSETS = (0x43695D1, 0x4369669, 0x43698C9)
EXPECTED_OFFSETS = tuple(sorted((*EXPECTED_MODAL_OFFSETS, 0x3DA7A70, 0x3DA7A78, 0xC0DA0)))


@pytest.fixture(scope='module')
def original():
    configured_burst = os.environ.get('FX30_BURST_APPFW')
    if configured_burst is not None:
        data = Path(configured_burst).read_bytes()
    else:
        configured = os.environ.get('FX30_APPFW') or os.environ.get('APPFW_ORIGINAL')
        path = Path(configured) if configured else Path(__file__).resolve().parent / 'ui-originals/appFw.so'
        if not path.exists() and not configured:
            pytest.skip('private pinned FX30 original unavailable; set FX30_BURST_APPFW, FX30_APPFW or APPFW_ORIGINAL')
        stock = path.read_bytes()
        assert len(stock) == 79032104
        assert hashlib.sha256(stock).hexdigest() == MODULE.ORIGINAL_APPFW_SHA256
        spec = importlib.util.spec_from_file_location('patch_appfw_burst_fixture', TOOLS / 'patch-appfw-burst.py')
        burst_module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(burst_module)
        data, audit = burst_module.patch_bytes(stock)
        assert audit['changed_file_offsets'] == [hex(offset) for offset in EXPECTED_BURST_OFFSETS]
    assert len(data) == 79032104
    assert hashlib.sha256(data).hexdigest() == MODULE.APPFW_SHA256
    assert all(data[offset] == 1 for offset in EXPECTED_BURST_OFFSETS)
    return data


@pytest.fixture(scope='module')
def elf(original):
    return MODULE.Elf(original)


@pytest.fixture(scope='module')
def patched(original):
    source = bytearray(original)
    result = MODULE.patch_bytes(source)
    assert source == original
    return result


def test_exact_6_byte_patch_restores_the_same_source(original, patched):
    output, audit = patched
    assert len(output) == len(original) == 79032104
    differences = tuple(i for i, (before, after) in enumerate(zip(original, output)) if before != after)
    assert differences == EXPECTED_OFFSETS
    assert all(original[offset] == 0 and output[offset] == 1 for offset in EXPECTED_MODAL_OFFSETS)
    restored = bytearray(output)
    for offset in differences:
        restored[offset] = original[offset]
    assert restored == original
    assert audit['profile'] == 'appfw-native-burst-v7-movie-focus-mode-v3'
    assert audit['mode_only'] is True
    assert audit['source_sha256'] == MODULE.APPFW_SHA256
    assert audit['original_source_sha256'] == MODULE.ORIGINAL_APPFW_SHA256
    assert audit['restore_sha256'] == MODULE.APPFW_SHA256
    assert audit['direction'] == 'apply' and audit['size'] == 79032104
    assert audit['original_changed_byte_count'] == 13
    assert audit['preserved_burst_offsets'] == [hex(offset) for offset in EXPECTED_BURST_OFFSETS]
    assert audit['output_sha256'] == hashlib.sha256(output).hexdigest() == EXPECTED_SHA256
    assert audit['input_size'] == audit['output_size'] == 79032104
    assert audit['size_delta'] == 0 and audit['changed_byte_count'] == 6
    assert audit['changed_file_offsets'] == [hex(offset) for offset in EXPECTED_OFFSETS]


def test_apply_restore_round_trip_preserves_all_seven_burst_bytes(original, patched):
    output, apply_audit = patched
    restored, audit = MODULE.restore_bytes(output)
    assert restored == original
    assert hashlib.sha256(restored).hexdigest() == MODULE.APPFW_SHA256
    assert all(output[offset] == restored[offset] == 1 for offset in EXPECTED_BURST_OFFSETS)
    assert set(EXPECTED_BURST_OFFSETS).isdisjoint(EXPECTED_OFFSETS)
    assert audit['direction'] == 'restore' and audit['profile'] == MODULE.PROFILE
    assert audit['source_sha256'] == EXPECTED_SHA256
    assert audit['output_sha256'] == audit['restore_sha256'] == MODULE.APPFW_SHA256
    assert audit['original_source_sha256'] == MODULE.ORIGINAL_APPFW_SHA256
    assert audit['input_size'] == audit['output_size'] == audit['size'] == 79032104
    assert audit['changed_byte_count'] == 6 and audit['original_changed_byte_count'] == 7
    assert audit['changed_file_offsets'] == apply_audit['changed_file_offsets']
    assert audit['preserved_burst_offsets'] == [hex(offset) for offset in EXPECTED_BURST_OFFSETS]
    assert audit['patches'] == [dict(entry, before=entry['after'], after=entry['before'])
                                for entry in apply_audit['patches']]
    assert all(value is False for key, value in audit.items() if key.endswith('_verified'))


def test_stock_source_is_rejected_and_combo_changes_exactly_thirteen_stock_bytes(original, patched):
    stock = bytearray(original)
    for offset in EXPECTED_BURST_OFFSETS:
        stock[offset] = 0
    assert hashlib.sha256(stock).hexdigest() == MODULE.ORIGINAL_APPFW_SHA256
    with pytest.raises(ValueError, match='identity'):
        MODULE.patch_bytes(stock)
    with pytest.raises(ValueError, match='burst-v7 byte preimage'):
        MODULE.patch_bytes(stock, expected_sha256=None)
    differences = tuple(i for i, (before, after) in enumerate(zip(stock, patched[0])) if before != after)
    assert differences == tuple(sorted((*EXPECTED_BURST_OFFSETS, *EXPECTED_OFFSETS)))
    assert len(differences) == 13


@pytest.mark.parametrize('offset', EXPECTED_BURST_OFFSETS)
def test_test_only_hash_bypass_still_requires_each_burst_byte(original, offset):
    source = bytearray(original)
    source[offset] = 0
    with pytest.raises(ValueError, match='burst-v7 byte preimage'):
        MODULE.patch_bytes(source, expected_sha256=None)


def test_full_source_validation_checks_stock_reconstruction(original):
    source = bytearray(original)
    source[0] ^= 1
    with pytest.raises(ValueError, match='pinned stock identity'):
        MODULE.patch_bytes(source, expected_sha256=hashlib.sha256(source).hexdigest())


@pytest.mark.parametrize('kind', ['stock', 'burst', 'stock-focus', 'tampered', 'truncated'])
def test_restore_rejects_any_noncanonical_source(original, patched, kind):
    source = bytearray(original if kind in ('stock', 'burst') else patched[0])
    if kind in ('stock', 'stock-focus'):
        for offset in EXPECTED_BURST_OFFSETS:
            source[offset] = 0
    elif kind == 'tampered':
        source[0] ^= 1
    elif kind == 'truncated':
        del source[-1:]
    with pytest.raises(ValueError, match='restore source identity'):
        MODULE.restore_bytes(source)


def test_legacy_23_byte_combo_and_stock_focus_reject_apply_and_restore(patched):
    legacy = bytearray(patched[0])
    for offset in (0x4317EE9, *(0x43DA0A5 + i * 0x50 for i in range(7)),
                   *(0x4341489 + i * 0x98 for i in range(7))):
        legacy[offset] = 1
    legacy[0x3DB54D8] = legacy[0x3DBEC78] = 0
    assert hashlib.sha256(legacy).hexdigest() == '8fcddf1a80b9facaf8c69f3281cb1f9b2fd8cd0cec72f7711dda3b54cfcb2f39'
    for stock_focus in (False, True):
        if stock_focus:
            for offset in EXPECTED_BURST_OFFSETS:
                legacy[offset] = 0
            assert hashlib.sha256(legacy).hexdigest() == 'b6475e55b48ae4df41c9dc8a4e71a97ec3659dd9bf400496f51e8ad5d0e4f136'
        for transform in (MODULE.patch_bytes, MODULE.restore_bytes):
            with pytest.raises(ValueError, match='identity'):
                transform(legacy)


def test_configured_burst_fixture_is_strict_and_takes_precedence(tmp_path, monkeypatch, original):
    burst = tmp_path / 'burst.so'
    burst.write_bytes(original)
    monkeypatch.setenv('FX30_BURST_APPFW', str(burst))
    monkeypatch.setenv('FX30_APPFW', str(tmp_path / 'missing-stock.so'))
    assert globals()['original'].__wrapped__() == original
    burst.write_bytes(b'wrong configured burst')
    with pytest.raises(AssertionError):
        globals()['original'].__wrapped__()


def test_movie_mode_pointer_active_rela_and_value_boundaries(original, elf, patched):
    output, audit = patched
    header = elf.file_offset(0x3DB7A70, 16)
    assert struct.unpack_from('<QII', original, header) == (0x324E050, 4, 0)
    assert struct.unpack_from('<QII', output, header) == (0x324E068, 1, 0)
    changes = [(i, before, after) for i, (before, after) in enumerate(zip(
        MODULE.RELA.iter_unpack(elf.rela_bytes), MODULE.RELA.iter_unpack(MODULE.Elf(output).rela_bytes)))
        if before != after]
    assert changes == [((0xC0D90 - elf.rela_off) // 24,
                        (0x3DB7A70, 1027, 0x324E050), (0x3DB7A70, 1027, 0x324E068))]
    active = {slot: target for slot, kind, target in MODULE.RELA.iter_unpack(MODULE.Elf(output).rela_bytes)
              if kind == 1027 and slot in (0x3DB7A70, 0x49AD850)}
    assert active == {0x3DB7A70: 0x324E068, 0x49AD850: 0x3DB7A70}
    assert MODULE.ROW.unpack_from(output, elf.file_offset(active[0x3DB7A70], 12)) == (3, 0, 0, 0x3008, 0x3009)
    # Payload rows are preserved, including the removed AF-S/AF-A/DMF causes and STILL conversion.
    assert output[0x324E050:0x324E08C] == original[0x324E050:0x324E08C]
    for item, value, va in ((0x651, 0, 0x43795B8), (0x652, 1, 0x4379650), (0x656, 4, 0x43798B0)):
        offset = elf.file_offset(va, 0x98)
        assert struct.unpack_from('<I', output, offset) == (item,)
        assert struct.unpack_from('<II', output, offset + 0x40) == (value, 0x4AD)
        assert original[offset + 0x22] == output[offset + 0x22] == 1
    for va in (0x43796E8, 0x4379780, 0x4379818, 0x4379948, 0x43799E0):
        offset = elf.file_offset(va, 0x98)
        assert output[offset:offset + 0x98] == original[offset:offset + 0x98]
    assert audit['movie_mode_exclusion_values_removed'] == [0, 1, 4]


def test_area_tracking_complete_preimages_and_rules_are_unchanged(original, elf, patched):
    output, audit = patched
    windows = (
        (0x43C4CF0, 0x90), (0x4327BD8, 6 * 0x98),
        (0x43B4AF0, 0x90), (0x4351048, 14 * 0x98),
        (0x43EF5C8, 3 * 0x50), (0x43EA098, 7 * 0x50),
        (0x3DC54D0, 16), (0x3DCEC70, 16),
        (0x3263218, 12), (0x327BB38, 12),
        (0x3D76530, 16), (0x3D82C90, 16),
        (0x486DBA0, 4 * 8), (0x48A3DF0, 4 * 8),
    )
    for va, size in windows:
        offset = elf.file_offset(va, size)
        assert output[offset:offset + size] == original[offset:offset + size], hex(va)
    for header, payload in ((0x3DC54D0, 0x3263218), (0x3DCEC70, 0x327BB38)):
        assert struct.unpack_from('<QII', output, elf.file_offset(header, 16)) == (payload, 1, 0)
    for va in (0x4327ED0 + 0x19, *(0x43EA098 + i * 0x50 + 0x0D for i in range(7)),
               *(0x4351470 + i * 0x98 + 0x19 for i in range(7))):
        assert original[elf.file_offset(va)] == output[elf.file_offset(va)] == 0
    assert audit['focus_area_unchanged'] is audit['tracking_unchanged'] is True
    assert audit['exclusive_movie_header_references'] == {'0x3db7a70': '0x49ad850'}
    assert 'movie_tracking_reasons_removed' not in audit


def test_sq_afmode_lens_limit_setter_and_elf_windows_are_unchanged(original, elf, patched):
    output, audit = patched
    after = MODULE.Elf(output)
    assert elf.e == after.e and elf.ph == after.ph and elf.sh == after.sh
    assert elf.dynamic_entries == after.dynamic_entries
    text = elf.sh[elf.names.index('.text')]
    assert output[text[4]:text[4] + text[5]] == original[text[4]:text[4] + text[5]]
    # Includes every original rule payload and all model/value metadata, not just positive cases.
    assert output[0x31BBD50:0x37A0000] == original[0x31BBD50:0x37A0000]
    windows = (
        (0x3DB3790, 16), (0x3DC28D0, 16), (0x3DCC970, 16),
        (0x3245BF8, 48), (0x325DDE0, 12), (0x3271CD0, 12),
        (0x3258078, 12), (0x3258068, 12), (0x3257050, 12), (0x32555D8, 12),
        (0x326BD58, 12), (0x326BD48, 12), (0x326B068, 12), (0x326A118, 12),
        (0x32A1208, 12), (0x329C1F0, 12), (0x32B8540, 12), (0x32B7C00, 12),
        (0x32A6750, 12), (0x32B05C8, 12), (0x32AC7A8, 24),
        (0x1DF42A8, 0x3BC), (0x1DF5C7C, 0x600), (0x1E0F61C, 0x3A0),
        (0x292EC30, 0x21C), (0x4351048, 7 * 0x98),
        *((va, size) for va, size, _ in MODULE.CODE_PREIMAGES),
    )
    for va, size in windows:
        offset = elf.file_offset(va, size)
        assert output[offset:offset + size] == original[offset:offset + size], hex(va)
    for key in ('machine_code_preserved', 'elf_layout_preserved', 'resources_preserved',
                'original_submit_callbacks_preserved', 'focus_area_limit_behavior_preserved',
                'sq_rules_preserved', 'rule_payloads_preserved', 'other_exclusion_rules_preserved'):
        assert audit[key] is True


def test_audit_covers_each_block_without_runtime_success_claims(original, elf, patched):
    output, audit = patched
    changes = audit['patches']
    assert collections.Counter(entry['category'] for entry in changes) == {
        'mode_movie_modal': 3, 'movie_mode_rule_header': 1, 'movie_mode_rule_rela_addend': 1,
    }
    covered = []
    for entry in changes:
        offset = int(entry['file_offset'], 16)
        va = int(entry['va'], 16)
        before, after = bytes.fromhex(entry['before']), bytes.fromhex(entry['after'])
        assert len(before) == len(after)
        assert elf.file_offset(va, len(before)) == offset
        assert original[offset:offset + len(before)] == before
        assert output[offset:offset + len(after)] == after
        covered.extend(offset + i for i, (a, b) in enumerate(zip(before, after)) if a != b)
    assert tuple(sorted(covered)) == EXPECTED_OFFSETS
    assert audit['active_rela_addends_changed'] == 1 and audit['active_relative_slots_checked'] == 27
    assert audit['modal_byte_count'] == 3 and audit['visibility_product_column'] == 7
    assert all(value is False for key, value in audit.items() if key.endswith('_verified'))
    assert any('grey S&Q' in note and 'not implemented' in note for note in audit['limitations'])
    assert any('Limit' in note and 'persistent' in note for note in audit['limitations'])


def test_wrong_identity_is_rejected_before_elf_parsing(monkeypatch):
    def forbidden(*args):
        raise AssertionError('unidentified bytes reached the ELF parser')
    monkeypatch.setattr(MODULE, 'Elf', forbidden)
    with pytest.raises(ValueError, match='identity'):
        MODULE.patch_bytes(b'not FX30')


@pytest.mark.parametrize('offset', [0, 0x1E3BD78, 0x324E050, 0x32A6750, 0x43695D1, 0xC0DA0])
def test_pinned_identity_rejects_any_single_byte_change(original, offset):
    source = bytearray(original)
    source[offset] ^= 1
    with pytest.raises(ValueError, match='identity'):
        MODULE.patch_bytes(source)


@pytest.mark.parametrize('va', [
    0x4376B28, 0x43795D1, 0x43795DA, 0x43795F8,
    0x3DB7A70, 0x3DB7A78, 0x3DB7A7C, 0x3DB3790,
    0x324E050, 0x324E068, 0x3245BF8,
    0x27013F8, 0x27013FC, 0x2701400, 0x1E3BD78,
    0x40253F8, 0x31E9ED0, 0x31BE0B0, 0x49AD850,
])
def test_test_only_hash_bypass_keeps_source_preimages(original, elf, va):
    source = bytearray(original)
    source[elf.file_offset(va)] ^= 1
    with pytest.raises(ValueError, match='preimage'):
        MODULE.patch_bytes(source, expected_sha256=None)


@pytest.mark.parametrize('damage', ['addend', 'missing', 'duplicate', 'case-target',
                                    'header-alias', 'modal-overlap', 'count-overlap',
                                    'mode-count-high', 'header-padding'])
def test_active_relocation_tampering_fails_closed_without_hash(original, elf, damage):
    source = bytearray(original)
    mode = (0x3DB7A70, 1027, 0x324E050)
    offset = 0xC0D90
    if damage == 'addend':
        record = (mode[0], 1027, 0x324E068)
    elif damage == 'missing':
        record = (0x100, 1027, mode[2])
    elif damage == 'case-target':
        offset, record = 0x13B1CA8, (0x49AD850, 1027, 0x3DB3790)
    else:
        offset = elf.rela_off
        slot, kind, _ = MODULE.RELA.unpack_from(source, offset)
        record = {
            'duplicate': mode,
            'header-alias': (slot, kind, 0x3DB7A70),
            'modal-overlap': (0x43795CF, 1027, 0x324E050),
            'count-overlap': (0x3DB7A78, 1027, 0x324E050),
            'mode-count-high': (0x3DB7A79, 1027, 0x324E050),
            'header-padding': (0x3DB7A7C, 1027, 0x324E050),
        }[damage]
    MODULE.RELA.pack_into(source, offset, *record)
    with pytest.raises(ValueError, match='RELATIVE|RELA|relocation overwrites'):
        MODULE.patch_bytes(source, expected_sha256=None)


def test_repeat_and_truncated_inputs_fail_closed(original, patched):
    with pytest.raises(ValueError, match='wrong-size'):
        MODULE.patch_bytes(original[:-1], expected_sha256=None)
    with pytest.raises(ValueError, match='identity'):
        MODULE.patch_bytes(patched[0])
    with pytest.raises(ValueError, match='preimage'):
        MODULE.patch_bytes(patched[0], expected_sha256=None)


def argv_for(paths, force=False, restore=False):
    return ['patch-appfw-movie-focus.py', *(['--force'] if force else []), *(['--restore'] if restore else []),
            *(argument for role, path in paths.items() for argument in ('--' + role, str(path)))]


@pytest.mark.parametrize('restore', [False, True])
@pytest.mark.parametrize('kind,first,second', [
    ('same', 'input', 'output'), ('same', 'input', 'manifest'), ('same', 'output', 'manifest'),
    ('hardlink', 'input', 'output'), ('hardlink', 'input', 'manifest'), ('hardlink', 'output', 'manifest'),
    ('symlink', 'input', None), ('symlink', 'output', None), ('symlink', 'manifest', None),
    ('broken-symlink', 'output', None), ('broken-symlink', 'manifest', None),
    ('symlink-parent', 'output', None),
])
def test_cli_path_aliases_never_reach_the_builder(tmp_path, monkeypatch, kind, first, second, restore):
    paths = {role: tmp_path / (role + '.bin') for role in ('input', 'output', 'manifest')}
    for role, path in paths.items():
        path.write_bytes(role.encode())
    if kind == 'same':
        paths[second] = paths[first]
    elif kind == 'hardlink':
        paths[second].unlink()
        paths[second].hardlink_to(paths[first])
    elif kind == 'symlink-parent':
        target = tmp_path / 'real'
        target.mkdir()
        link = tmp_path / 'link'
        link.symlink_to(target, target_is_directory=True)
        paths[first] = link / 'new.so'
    else:
        target = tmp_path / 'target'
        if kind == 'symlink':
            target.write_bytes(b'protected target')
        paths[first].unlink()
        paths[first].symlink_to(target)
    before = {path: path.read_bytes() for path in tmp_path.iterdir() if path.is_file() and not path.is_symlink()}
    monkeypatch.setattr(sys, 'argv', argv_for(paths, force=True, restore=restore))
    def forbidden(*args):
        raise AssertionError('a protected path reached the builder')
    monkeypatch.setattr(MODULE, 'patch_bytes', forbidden)
    monkeypatch.setattr(MODULE, 'restore_bytes', forbidden)
    with pytest.raises(ValueError, match='alias|symlink|in-place'):
        MODULE.main()
    assert all(path.read_bytes() == data for path, data in before.items())


@pytest.mark.parametrize('role', ['output', 'manifest'])
@pytest.mark.parametrize('kind', ['exists', 'hardlink', 'directory'])
def test_cli_existing_outputs_are_guarded(tmp_path, monkeypatch, role, kind):
    paths = {key: tmp_path / (key + '.bin') for key in ('input', 'output', 'manifest')}
    paths['input'].write_bytes(b'keep source')
    target = tmp_path / 'unrelated.bin'
    target.write_bytes(b'keep unrelated')
    if kind == 'directory':
        paths[role].mkdir()
    elif kind == 'hardlink':
        paths[role].hardlink_to(target)
    else:
        paths[role].write_bytes(b'keep generated')
    monkeypatch.setattr(sys, 'argv', argv_for(paths, force=kind != 'exists'))
    with pytest.raises(ValueError, match='output exists|non-file|hardlink'):
        MODULE.main()
    assert paths['input'].read_bytes() == b'keep source' and target.read_bytes() == b'keep unrelated'
    if kind == 'exists':
        assert paths[role].read_bytes() == b'keep generated'


@pytest.mark.parametrize('restore', [False, True])
def test_cli_identity_cannot_be_disabled(tmp_path, monkeypatch, restore):
    paths = {'input': tmp_path / 'wrong.so', 'output': tmp_path / 'copy.so'}
    paths['input'].write_bytes(b'unknown firmware')
    monkeypatch.setattr(sys, 'argv', argv_for(paths, restore=restore))
    with pytest.raises(ValueError, match='identity'):
        MODULE.main()
    assert not paths['output'].exists()
    assert paths['input'].read_bytes() == b'unknown firmware'


def test_cli_atomic_output_sha_manifest_and_force_readback(tmp_path, monkeypatch, original, patched, capsys):
    paths = {'input': tmp_path / 'source.so', 'output': tmp_path / 'out/appFw.so',
             'manifest': tmp_path / 'audit/focus.json'}
    paths['input'].write_bytes(original)
    def build(data):
        assert data == original
        return patched
    monkeypatch.setattr(MODULE, 'patch_bytes', build)
    monkeypatch.setattr(sys, 'argv', argv_for(paths))
    assert MODULE.main() == 0
    assert paths['output'].read_bytes() == patched[0]
    assert hashlib.sha256(paths['output'].read_bytes()).hexdigest() == EXPECTED_SHA256
    assert json.loads(paths['manifest'].read_text()) == patched[1]
    assert json.loads(capsys.readouterr().out) == patched[1]
    assert paths['input'].read_bytes() == original
    with pytest.raises(ValueError, match='output exists'):
        MODULE.main()
    paths['output'].write_bytes(b'old generated copy')
    monkeypatch.setattr(sys, 'argv', argv_for(paths, force=True))
    assert MODULE.main() == 0
    assert paths['output'].read_bytes() == patched[0]
    assert paths['input'].read_bytes() == original
    assert not list(tmp_path.rglob('*.tmp.*'))


def test_cli_restore_writes_canonical_burst_and_reverse_audit(tmp_path, monkeypatch, original, patched, capsys):
    paths = {'input': tmp_path / 'combo.so', 'output': tmp_path / 'out/burst.so',
             'manifest': tmp_path / 'audit/restore.json'}
    paths['input'].write_bytes(patched[0])
    monkeypatch.setattr(sys, 'argv', argv_for(paths, restore=True))
    assert MODULE.main() == 0
    restored = paths['output'].read_bytes()
    assert restored == original and hashlib.sha256(restored).hexdigest() == MODULE.APPFW_SHA256
    audit = json.loads(paths['manifest'].read_text())
    assert json.loads(capsys.readouterr().out) == audit
    assert audit['direction'] == 'restore' and audit['source_sha256'] == EXPECTED_SHA256
    assert audit['output_sha256'] == MODULE.APPFW_SHA256 and audit['changed_byte_count'] == 6
    assert paths['input'].read_bytes() == patched[0]
    assert not list(tmp_path.rglob('*.tmp.*'))


@pytest.mark.parametrize('operation', ['fsync', 'replace'])
def test_atomic_failure_preserves_existing_file_and_cleans_temporary(tmp_path, monkeypatch, operation):
    output = tmp_path / 'output.so'
    output.write_bytes(b'keep existing')
    def fail(*args):
        raise OSError('simulated atomic failure')
    monkeypatch.setattr(MODULE.os, operation, fail)
    with pytest.raises(OSError, match='atomic failure'):
        MODULE._write_atomic(output, b'new candidate')
    assert output.read_bytes() == b'keep existing'
    assert list(tmp_path.iterdir()) == [output]


def test_atomic_success_reads_back_content_and_returns_sha(tmp_path):
    output = tmp_path / 'out/copy.so'
    candidate = b'new candidate'
    assert MODULE._write_atomic(output, candidate) == hashlib.sha256(candidate).hexdigest()
    assert output.read_bytes() == candidate
    assert not list(tmp_path.rglob('*.tmp.*'))


def test_atomic_corrupt_readback_is_an_error(tmp_path, monkeypatch):
    output = tmp_path / 'copy.so'
    replace = MODULE.os.replace
    def corrupt(temporary, destination):
        replace(temporary, destination)
        destination.write_bytes(b'corrupt readback')
    monkeypatch.setattr(MODULE.os, 'replace', corrupt)
    with pytest.raises(ValueError, match='readback'):
        MODULE._write_atomic(output, b'new candidate')


@pytest.mark.parametrize('restore', [False, True])
def test_cli_detects_source_change_before_emitting_audit(tmp_path, monkeypatch, original, patched, capsys, restore):
    paths = {'input': tmp_path / 'source.so', 'output': tmp_path / 'copy.so',
             'manifest': tmp_path / 'manifest.json'}
    source = patched[0] if restore else original
    paths['input'].write_bytes(source)
    def build(data):
        assert data == source
        paths['input'].write_bytes(b'changed concurrently')
        if restore:
            return original, dict(patched[1], source_sha256=EXPECTED_SHA256, output_sha256=MODULE.APPFW_SHA256)
        return patched
    monkeypatch.setattr(MODULE, 'restore_bytes' if restore else 'patch_bytes', build)
    monkeypatch.setattr(sys, 'argv', argv_for(paths, restore=restore))
    with pytest.raises(ValueError, match='original changed'):
        MODULE.main()
    assert not paths['manifest'].exists() and capsys.readouterr().out == ''
