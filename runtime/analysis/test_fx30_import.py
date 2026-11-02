#!/usr/bin/env python3
"""Tests for the FX30 package importer (no firmware image required)."""
import hashlib
import struct
import sys
from pathlib import Path

import pytest

KIT = Path(__file__).resolve().parent
sys.path.insert(0, str(KIT))

import fx30_import


def test_elf_rejects_non_aarch64():
    with pytest.raises(ValueError):
        fx30_import.ELF64(b'\x7fELF\x01\x01' + b'\0' * 64)


def test_init_template_mounts_seeds_and_reports_ready():
    assert 'FX30_GUEST_READY' in fx30_import.INIT_TEMPLATE
    assert 'cp -a /tmp-seed/. /tmp/' in fx30_import.INIT_TEMPLATE
    assert 'cp -a /seed-setting/. /setting/' in fx30_import.INIT_TEMPLATE
    assert 'randomize_va_space' in fx30_import.INIT_TEMPLATE


def test_copy_seed_preserves_symlinks(tmp_path):
    source = tmp_path / 'src'
    source.mkdir()
    (source / 'real.txt').write_text('x')
    (source / 'mtab').symlink_to('../proc/mounts')
    destination = tmp_path / 'dst'
    fx30_import.copy_seed(source, destination)
    assert (destination / 'real.txt').read_text() == 'x'
    assert (destination / 'mtab').is_symlink()
    assert (destination / 'mtab').readlink().as_posix() == '../proc/mounts'


def test_prepared_manifest_declares_identity_and_cleared_services():
    manifest = fx30_import.ANALYSIS / 'native-assets.json'
    if not manifest.is_file():
        pytest.skip('runtime not prepared')
    import json
    data = json.loads(manifest.read_text())
    assert data['model'] == '0x11030082'
    assert data['version'] == '6.01'
    assert data['region'] == 0
    assert set(fx30_import.HARDWARE_ONLY_LIBS) == set(data['removed_libs'])
    ui_manifest = fx30_import.ANALYSIS / 'ui-assets.json'
    expected = data['libimdb_sha256']
    if ui_manifest.is_file():
        ui = json.loads(ui_manifest.read_text())
        assert ui['model'] == data['model'] and ui['version'] == data['version']
        assert ui['source_libimdb_sha256'] == expected
        expected = ui['libimdb_sha256']
        for name, digest in ui['guest_files'].items():
            assert fx30_import.sha256_file(fx30_import.ANALYSIS / 'menu-root' / name) == digest
        assert fx30_import.sha256_file(fx30_import.ANALYSIS / ui['cpio']['path']) == ui['cpio']['sha256']
    assert expected == fx30_import.sha256(
        (fx30_import.ANALYSIS / 'menu-root/usr/lib/libIMDB.so').read_bytes())
    assert data['cpio']['sha256'] == fx30_import.sha256_file(
        fx30_import.ANALYSIS / data['cpio']['path'])
