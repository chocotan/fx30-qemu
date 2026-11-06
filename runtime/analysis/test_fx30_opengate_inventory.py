"""Normal-movie inventory is a source check, never an open-gate success claim."""
import importlib.util
import os
from pathlib import Path
import sys

import pytest

TOOLS = Path(__file__).resolve().parents[2] / 'tools'
sys.path.insert(0, str(TOOLS))
SPEC = importlib.util.spec_from_file_location('inspect_opengate', TOOLS / 'inspect-opengate.py')
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_opengate_inventory_rejects_unpinned_input_before_elf(monkeypatch):
    def forbidden(*args):
        raise AssertionError('wrong source must fail before reading ELF')
    monkeypatch.setattr(MODULE, 'Elf', forbidden)
    with pytest.raises(ValueError, match='identity'):
        MODULE.inspect_bytes(b'not the pinned MPR')


def test_pinned_mpr_inventory_preserves_source_and_distinguishes_generic_8k():
    default = Path(__file__).resolve().parents[4] / 'scratch/fx30-qemu-work/usr/lib/libmpr.so'
    path = Path(os.environ.get('FX30_LIBMPR', default))
    if not path.is_file():
        pytest.skip('set FX30_LIBMPR to the privately acquired original')
    source = bytearray(path.read_bytes())
    original = bytes(source)
    report = MODULE.inspect_bytes(source)
    assert source == original
    assert report['symbol_size'] == 312 and report['row_size'] == 24
    assert len(report['rows']) == 13
    assert {(row['width'], row['height']) for row in report['rows']} == {
        (3840, 2160), (1920, 1080), (7680, 4320), (1280, 720), (4096, 2160)}
    assert report['three_by_two_normal_video_ids'] == []
    assert report['hevc_geometry_ids'] == [4, 5, 6, 7, 8]
    assert report['rows'][4]['width'] == 7680
    assert report['rows'][4]['pixel_ratio'] == [16, 9]
    assert report['rows'][12]['pixel_ratio'] == [256, 135]
    assert all(row['stored_aspect_code'] in (1, 5) for row in report['rows'])
    assert report['firmware_executed'] is False
    assert report['source_modified'] is False
    assert not any(report[key] for key in ('opengate_verified', 'capture_verified', 'recording_verified'))
