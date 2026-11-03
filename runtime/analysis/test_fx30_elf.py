"""Test appended mappings with the host loader, independently of Sony firmware."""
import ctypes
import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location('fx30_elf', Path(__file__).resolve().parents[2] / 'tools/fx30_elf.py')
ELF = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = ELF
SPEC.loader.exec_module(ELF)


@pytest.fixture
def original(tmp_path):
    compiler = shutil.which('cc')
    if not compiler:
        pytest.skip('host C compiler unavailable')
    source = tmp_path / 'fixture.c'
    source.write_text('static long value=17; long *pointer=&value; long get(void){return *pointer;}\n')
    library = tmp_path / 'original.so'
    subprocess.run([compiler, '-shared', '-fPIC', '-Wl,--hash-style=gnu', '-o', str(library), str(source)], check=True)
    return library.read_bytes()


def test_storage_preserves_original_loader_and_new_relative_slot(original, tmp_path):
    data = (23).to_bytes(8, 'little') + bytes(8)
    candidate, audit = ELF.extend(original, [ELF.Chunk('data', data, 'RW')],
                                  [ELF.Relative('data', 8, ELF.Ref('data'))])
    ELF.verify_extension(original, candidate, audit)
    path = tmp_path / 'extended.so'
    path.write_bytes(candidate)
    library = ctypes.CDLL(str(path))
    library.get.restype = ctypes.c_long
    assert library.get() == 17
    # Resolve load bias from an original symbol's ELF value using readelf.
    symbols = subprocess.check_output(['readelf', '-Ws', str(path)], text=True)
    get_va = int(next(line.split()[1] for line in symbols.splitlines() if line.split()[-1:] == ['get']), 16)
    bias = ctypes.cast(library.get, ctypes.c_void_p).value - get_va
    new_va = audit['chunks']['data']['va']
    pointer = ctypes.c_void_p.from_address(bias + new_va + 8).value
    assert pointer == bias + new_va
    assert ctypes.c_long.from_address(pointer).value == 23


def test_storage_rejects_unapproved_original_change_and_bad_fixup(original):
    candidate, audit = ELF.extend(original, [ELF.Chunk('data', bytes(8), 'RW')])
    changed = bytearray(candidate)
    changed[64] ^= 1
    changed_audit = dict(audit, output_sha256=ELF.sha256(changed))
    with pytest.raises(ValueError):
        ELF.verify_extension(original, bytes(changed), changed_audit)
    with pytest.raises(ValueError, match='permission mismatch'):
        ELF.extend(original, [ELF.Chunk('data', bytes(8), 'R')],
                   [ELF.Relative('data', 0, ELF.Ref('data'))])
