import copy
import importlib.util
from pathlib import Path
import sys

import pytest

TOOLS = Path(__file__).resolve().parents[2] / 'tools'
sys.path.insert(0, str(TOOLS))
SPEC = importlib.util.spec_from_file_location('patch_appfw_combined', TOOLS / 'patch-appfw-combined.py')
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


@pytest.fixture(scope='module')
def inputs():
    analysis = Path(__file__).resolve().parent
    original, hevc = analysis / 'ui-originals/appFw.so', analysis / 'appfw-hevc30/appFw.so'
    if not original.exists() or not hevc.exists():
        pytest.skip('private pinned FX30 inputs unavailable')
    return original.read_bytes(), hevc.read_bytes()


@pytest.fixture(scope='module')
def combined(inputs):
    return MODULE.patch_bytes(*inputs)


def test_canonical_hevc_and_burst_combine_without_other_changes(inputs, combined):
    original, hevc = inputs
    output, audit = combined
    assert MODULE.sha256(original) == MODULE.APPFW_SHA256
    assert MODULE.sha256(hevc) == MODULE.HEVC_SHA256
    assert len(output) == len(hevc) == 101963344
    expected = (0x37a963c, 0x37e0cd4, 0x4315db2,
                0x4373295, 0x43732e5, 0x4373335, 0x4373385)
    assert MODULE.BURST_OFFSETS == expected
    restored = bytearray(output)
    for offset in expected:
        assert original[offset] == hevc[offset] == 0 and output[offset] == 1
        restored[offset] = 0
    assert restored == hevc
    assert MODULE.sha256(restored) == MODULE.HEVC_SHA256
    assert audit['hevc_semantic_edit_count'] == len(audit['hevc']['semantic_edits']) == 93
    assert all(check['status'] == 'PASS' for check in audit['hevc']['static_checks'].values())
    assert audit['original_load_mappings_preserved'] and audit['relocation_overlap_checked']
    assert audit['seven_byte_reversal_verified'] and audit['hevc_canonical_rebuild_verified']
    assert not any(audit[key] for key in ('runtime_verified', 'capture_verified', 'recording_verified'))
    assert MODULE.sha256(output) == audit['output_sha256']


def test_wrong_original_stops_before_hevc_rebuild(monkeypatch):
    def forbidden(*args):
        raise AssertionError('wrong identity reached the HEVC builder')
    monkeypatch.setattr(MODULE.hevc, 'patch_bytes', forbidden)
    with pytest.raises(ValueError, match='original identity'):
        MODULE.patch_bytes(b'wrong original', b'wrong HEVC')


def test_wrong_hevc_stops_before_rebuild(inputs, monkeypatch):
    def forbidden(*args):
        raise AssertionError('wrong HEVC reached the builder')
    monkeypatch.setattr(MODULE.hevc, 'patch_bytes', forbidden)
    with pytest.raises(ValueError, match='HEVC input identity'):
        MODULE.patch_bytes(inputs[0], b'wrong HEVC')


def test_semantic_conflict_is_rejected(inputs, combined, monkeypatch):
    audit = copy.deepcopy(combined[1]['hevc'])
    audit['semantic_edits'].append({'offset': MODULE.BURST_OFFSETS[0], 'before': '00', 'after': '01'})
    monkeypatch.setattr(MODULE.hevc, 'patch_bytes', lambda original: (inputs[1], audit))
    with pytest.raises(ValueError, match='overlaps a HEVC edit'):
        MODULE.patch_bytes(*inputs)


def test_relocation_overwrite_is_rejected(inputs, combined, monkeypatch):
    monkeypatch.setattr(MODULE.hevc, 'patch_bytes', lambda original: (inputs[1], combined[1]['hevc']))
    class OverlappingRela:
        @staticmethod
        def iter_unpack(data):
            return iter([(MODULE.BURST_OFFSETS[0], 1027, 0)])
    monkeypatch.setattr(MODULE, 'RELA', OverlappingRela)
    with pytest.raises(ValueError, match='relocation overwrites'):
        MODULE.patch_bytes(*inputs)


@pytest.mark.parametrize('kind,first,second', [
    ('same', 'original', 'input'), ('same', 'original', 'output'), ('same', 'input', 'output'),
    ('same', 'original', 'manifest'), ('same', 'input', 'manifest'), ('same', 'output', 'manifest'),
    ('symlink', 'original', None), ('symlink', 'input', None),
    ('symlink', 'output', None), ('symlink', 'manifest', None),
    ('hardlink', 'original', 'input'), ('hardlink', 'original', 'output'),
    ('hardlink', 'original', 'manifest'), ('hardlink', 'input', 'output'),
    ('hardlink', 'input', 'manifest'), ('hardlink', 'output', 'manifest'),
])
def test_cli_rejects_aliases_before_building(tmp_path, monkeypatch, kind, first, second):
    paths = {role: tmp_path / (role + '.bin') for role in ('original', 'input', 'output', 'manifest')}
    for role, path in paths.items():
        path.write_bytes(role.encode())
    if kind == 'same':
        paths[second] = paths[first]
    elif kind == 'hardlink':
        paths[second].unlink()
        paths[second].hardlink_to(paths[first])
    else:
        target = tmp_path / 'target.bin'
        target.write_bytes(b'protected symlink target')
        paths[first].unlink()
        paths[first].symlink_to(target)
    before = {path: path.read_bytes() for path in tmp_path.iterdir()}
    argv = ['patch-appfw-combined.py', '--force']
    for role, path in paths.items():
        argv += ['--' + role, str(path)]
    monkeypatch.setattr(sys, 'argv', argv)
    def forbidden(*args):
        raise AssertionError('an aliased path reached the builder')
    monkeypatch.setattr(MODULE, 'patch_bytes', forbidden)
    with pytest.raises(ValueError, match='alias|symlink'):
        MODULE.main()
    assert all(path.read_bytes() == data for path, data in before.items())


def test_atomic_output_and_manifest_readback(tmp_path, inputs, combined, monkeypatch):
    original, hevc = tmp_path / 'original.so', tmp_path / 'hevc.so'
    original.write_bytes(inputs[0])
    hevc.write_bytes(inputs[1])
    output, manifest = tmp_path / 'out/appFw.so', tmp_path / 'out/manifest.json'
    monkeypatch.setattr(MODULE, 'patch_bytes', lambda *args: combined)
    monkeypatch.setattr(sys, 'argv', ['patch-appfw-combined.py', '--original', str(original),
                                   '--input', str(hevc), '--output', str(output),
                                   '--manifest', str(manifest)])
    assert MODULE.main() == 0
    assert output.read_bytes() == combined[0]
    assert MODULE.json.loads(manifest.read_text()) == MODULE.json.loads(MODULE.json.dumps(combined[1]))
    assert original.read_bytes() == inputs[0] and hevc.read_bytes() == inputs[1]
    with pytest.raises(ValueError, match='output exists'):
        MODULE.main()
