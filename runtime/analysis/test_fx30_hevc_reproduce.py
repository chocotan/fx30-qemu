import importlib.util
from pathlib import Path
import sys
import types

import pytest

SCRIPT=Path(__file__).resolve().parents[2] / 'report/2026-11-04-fx30-hevc30/reproduce.py'
SPEC=importlib.util.spec_from_file_location('hevc30_reproduce',SCRIPT)
MODULE=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


@pytest.mark.parametrize('case', ['ntsc-roundtrip','ntsc-format-reentry','ntsc-140m','ntsc-100m',
                                  'ntsc-50m','ntsc-30m','ntsc-24p-normalization','pal-roundtrip','pal-140m'])
def test_reproduction_uses_matching_profile_and_preserves_failure(monkeypatch,case):
    calls=[]
    def run(command,cwd):
        calls.append((command,cwd))
        return types.SimpleNamespace(returncode=7)
    monkeypatch.setattr(MODULE.subprocess,'run',run)
    monkeypatch.setattr(sys,'argv',[str(SCRIPT),case])
    assert MODULE.main()==7
    command,cwd=calls[0]
    assert '--hevc30' in command and ('--ntsc' in command)==case.startswith('ntsc-')
    assert cwd==SCRIPT.parents[2]
    assert command.count('--key')>=18
    assert all(command[i+1] in {'ENTER','MENU','UP','DOWN','LEFT','RIGHT'}
               for i,arg in enumerate(command) if arg=='--key')
