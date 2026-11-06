"""Equal-length CP experiments keep original images and all other branches intact."""
import importlib.util
import json
import os
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[2] / 'tools'
SPEC = importlib.util.spec_from_file_location('patch_cp_opengate', TOOLS / 'patch-cp-opengate.py')
P = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(P)


@pytest.fixture(scope='module')
def source_path():
    default = Path(__file__).resolve().parents[4] / 'scratch/fx30-qemu-work/menu-root/cp/cpapp-b.bin'
    path = Path(os.environ.get('FX30_CP', default))
    if not path.is_file():
        pytest.skip('set FX30_CP to the privately acquired original CP')
    return path


def test_unknown_source_is_rejected():
    with pytest.raises(ValueError, match='identity'):
        P.patch_bytes(b'not a pinned CP image')


def test_patch_changes_both_query_and_return_and_preserves_every_other_byte(source_path):
    source = source_path.read_bytes()
    original = bytes(source)
    candidate, audit = P.patch_bytes(source)
    assert source == original and P.digest(source_path.read_bytes()) == P.SOURCE_SHA256
    changed = [i for i, (a, b) in enumerate(zip(source, candidate)) if a != b]
    assert changed == list(range(0x363D64, 0x363D6C))
    assert candidate[0x363D64:0x363D6C].hex() == '45f2020145f20206'
    assert len(candidate) == len(source) == 17220776
    assert candidate[0x20000:0x2017C] == source[0x20000:0x2017C]
    assert candidate[0xD10D68 - P.CP_BASE:0xD10D68 - P.CP_BASE + 124] == \
        source[0xD10D68 - P.CP_BASE:0xD10D68 - P.CP_BASE + 124]
    assert audit['capability_query_and_fallback_preserved'] is True
    assert audit['wire2_aware'] is False and audit['ap_ui_integrated'] is False
    assert not any(audit[k] for k in ('opengate_verified', 'capture_verified', 'recording_verified'))
    changed_source = bytearray(source)
    changed_source[P.PATCH_OFFSET] ^= 1
    with pytest.raises(ValueError, match='identity'):
        P.patch_bytes(changed_source)


def test_canonical_candidate_is_consumed_by_original_cp_instructions(source_path, monkeypatch):
    pytest.importorskip('unicorn', reason='optional local CP CPU verification tool')
    path = TOOLS.parent / 'report/2026-11-04-fx30-opengate/verify-cp.py'
    spec = importlib.util.spec_from_file_location('verify_cp_experiment', path)
    verifier = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(verifier)
    source = source_path.read_bytes()
    candidate, _ = P.patch_bytes(source)
    result = verifier.verify(source, candidate)
    assert result['cp_patch_cpu_verified'] is True
    assert result['mapper_derived']['mode_id'] == 0x5002
    assert result['derived_original_fallback']['mode_id'] == 0x820
    assert result['staging'][1]['controller_mode'] == 0x5002
    assert result['changed_staged_descriptors'] > 0
    assert result['opengate_verified'] is False and result['recording_verified'] is False

    def forbidden(*args, **kwargs):
        raise AssertionError('noncanonical CP must fail before CPU execution')
    monkeypatch.setattr(verifier, 'CpCpu', forbidden)
    changed = bytearray(candidate)
    changed[-1] ^= 1
    with pytest.raises(ValueError, match='canonical'):
        verifier.verify(source, bytes(changed))


def test_cli_canonical_readback_and_tamper_rejection(source_path, tmp_path, capsys):
    output, manifest = tmp_path / 'cp-derived.bin', tmp_path / 'audit.json'
    P.main(['--input', str(source_path), '--output', str(output), '--manifest', str(manifest)])
    audit = json.loads(capsys.readouterr().out)
    assert json.loads(manifest.read_text()) == audit
    assert P.digest(output.read_bytes()) == audit['output_sha256']
    P.main(['--input', str(source_path), '--verify', str(output)])
    capsys.readouterr()
    with pytest.raises(ValueError, match='exists'):
        P.main(['--input', str(source_path), '--output', str(output)])
    P.main(['--input', str(source_path), '--output', str(output), '--force'])
    capsys.readouterr()
    changed = bytearray(output.read_bytes())
    changed[-1] = 1
    output.write_bytes(changed)
    with pytest.raises(ValueError, match='canonical'):
        P.main(['--input', str(source_path), '--verify', str(output)])
    assert P.digest(source_path.read_bytes()) == P.SOURCE_SHA256


@pytest.mark.parametrize('alias', ['same', 'symlink', 'hardlink'])
def test_output_alias_refused_before_source_read(tmp_path, alias):
    source, output = tmp_path / 'original.bin', tmp_path / 'out.bin'
    source.write_bytes(b'original sentinel')
    if alias == 'same':
        output = source
    elif alias == 'symlink':
        output.symlink_to(source)
    else:
        os.link(source, output)
    with pytest.raises(ValueError, match='alias|hardlink'):
        P.main(['--input', str(source), '--output', str(output), '--force'])
    assert source.read_bytes() == b'original sentinel'


@pytest.mark.parametrize('target', ['input', 'output', 'verify', 'symlink', 'hardlink'])
def test_manifest_cannot_replace_firmware(tmp_path, target):
    source, output, manifest = [tmp_path / name for name in ('source.bin', 'out.bin', 'audit.json')]
    source.write_bytes(b'original sentinel')
    action = ['--output', str(output)]
    if target == 'input':
        manifest = source
    elif target == 'output':
        manifest = output
    elif target == 'verify':
        output.write_bytes(b'candidate sentinel')
        manifest = output
        action = ['--verify', str(output)]
    elif target == 'symlink':
        manifest.symlink_to(source)
    else:
        os.link(source, manifest)
    with pytest.raises(ValueError, match='alias|hardlink|symlink'):
        P.main(['--input', str(source), *action, '--manifest', str(manifest)])
    assert source.read_bytes() == b'original sentinel'
