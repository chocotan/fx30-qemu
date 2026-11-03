import importlib.util
from pathlib import Path
import sys

import pytest

TOOLS = Path(__file__).resolve().parents[2] / 'tools'
sys.path.insert(0, str(TOOLS))
SPEC = importlib.util.spec_from_file_location('patch_appfw_hevc30', TOOLS / 'patch-appfw-hevc30.py')
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_builder_rejects_unpinned_input_before_component_execution(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('wrong input must fail before component execution')
    monkeypatch.setattr(MODULE.menu, 'prepare', forbidden)
    with pytest.raises(ValueError, match='identity'):
        MODULE.patch_bytes(b'wrong firmware')


@pytest.mark.parametrize('alias', ['same-path', 'hardlink', 'symlink', 'manifest'])
def test_builder_rejects_output_aliases_before_modifying_original(tmp_path, monkeypatch, alias):
    source = tmp_path / 'original.so'
    source.write_bytes(b'original')
    output = tmp_path / 'candidate.so'
    if alias == 'same-path':
        output = source
    elif alias == 'hardlink':
        output.hardlink_to(source)
    elif alias == 'symlink':
        output.symlink_to(source)
    argv = ['patch-appfw-hevc30.py', '--input', str(source), '--output', str(output), '--force']
    if alias == 'manifest':
        argv += ['--manifest', str(source)]
    monkeypatch.setattr(sys, 'argv', argv)
    with pytest.raises(ValueError, match='alias|hardlink'):
        MODULE.main()
    assert source.read_bytes() == b'original'
