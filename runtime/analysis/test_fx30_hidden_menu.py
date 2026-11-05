"""Pinned-source canaries for the read-only hidden-menu inventory."""
from pathlib import Path
import os
import runpy
import struct
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
SCAN = runpy.run_path(str(ROOT / 'tools/inspect-hidden-menu.py'))


def encoded(key, text):
    value = struct.pack('<I', key) + text + b'\0'
    return value + b'\0' * (-len(value) % 4)


def container(payload):
    return b'uxc\x07' + b'\0' * 12 + payload


def test_complete_utf8_stream_and_resource_identity():
    data = container(encoded(0x1E000001, 'Hi+\ue660'.encode()) + encoded(0x1E000002, b''))
    result = SCAN['text_stream'](data, 16)
    assert result[1] == {'key': '0x1e000001', 'offset': '0x10', 'text': 'Hi+\ue660'}
    assert result[2]['text'] == ''


@pytest.mark.parametrize('payload', [
    encoded(0x1E000001, b'A') * 2,
    encoded(0x1A000001, b'A'),
    struct.pack('<I', 0x1E000001) + b'unterminated',
    encoded(0x1E000001, b'\xff'),
    encoded(0x1E000001, b'\x08'),
    struct.pack('<I', 0x1E000001) + b'A\0\x01\0',
    encoded(0x1E000001, b'A') + b'\0',
])
def test_bad_records_rejected_without_accepting_suffix(payload):
    with pytest.raises(ValueError):
        SCAN['text_stream'](container(payload), 16)


def test_wrong_container_rejected():
    with pytest.raises(ValueError):
        SCAN['text_stream'](b'bad\x07' + b'\0' * 12 + encoded(0x1E000001, b'A'), 16)


def test_product_filter_excludes_all_products_disabled_and_current_open():
    assert SCAN['hidden']([1, 0, 0, 0, 0, 0, 0, 0, 0])
    assert not SCAN['hidden']([0] * 9)
    assert not SCAN['hidden']([1] * 9)
    with pytest.raises(ValueError):
        SCAN['hidden']([0] * 8)
    with pytest.raises(ValueError):
        SCAN['hidden']([2] + [0] * 8)


@pytest.fixture(scope='module')
def original_inventory():
    app = Path(os.environ.get('FX30_APPFW', ROOT / 'runtime/analysis/ui-originals/appFw.so'))
    resources = Path(os.environ.get('FX30_RESOURCES', ROOT.parents[1] / 'scratch/fx30-qemu-work/usr/share/app'))
    if not app.is_file() or not resources.is_dir():
        pytest.skip('requires privately supplied fixed original FX30 appFw and resources')
    return SCAN['inventory'](app.read_bytes(), resources)


def test_registered_inventory_not_string_search(original_inventory):
    j = original_inventory
    assert j['counts'] == {'primary': 4166, 'primary_product_hidden': 500,
                           'parents': 1208, 'parent_records': 1124, 'parents_product_hidden': 183,
                           'subitems': 420, 'subitems_product_hidden': 137}
    assert not j['capture_verified'] and not j['recording_verified'] and not j['physical_device_operations']
    assert all(r['id'] == index for index, r in enumerate(j['primary']))
    assert j['primary'][0x274]['label']['text'] == 'Cont. Shooting'
    assert j['primary'][0x280]['label']['text'] == 'Focus Bracket'
    assert j['primary'][0x280]['product_hidden']
    assert j['product_parameter_support'][0x666] == {'value': 0, 'file_offset': '0x37e0cd4'}


def test_parent_offset_and_shared_drive_alias(original_inventory):
    j = original_inventory
    assert j['parents'][8] is None
    assert j['parents'][0xD3]['va'] == '0x4323398'
    assert j['parents'][0xD3]['product_hidden']
    assert j['parents'][0xD2]['product_flags_raw'][7] == 1
    drive = j['primary'][0x274]
    assert set(drive['referencing_parents']) == {0xD2, 0xD3}
    assert drive['product_open_referencing_parents'] == [0xD2]
    assert drive['product_open_same_model_value_alternatives'] == []
    # +0x2a would falsely classify these actually supported parents as hidden.
    assert not j['parents'][0x19A]['product_hidden']  # Focus Map
    assert not j['parents'][0x30F]['product_hidden']  # Screen Reader


def test_existing_product_specific_alternatives_are_retained(original_inventory):
    j = original_inventory
    assert j['primary'][0x27F]['product_open_same_model_value_alternatives'] == [0x27E]
    assert j['primary'][0x736]['product_open_same_model_value_alternatives'] == [0x734]
    assert j['primary'][0x214]['product_open_same_model_value_alternatives'] == [0xA10]
    assert j['parents'][0x209]['product_open_same_parameter_alternatives'] == [0x257]
    assert j['primary'][0x6B2]['product_open_same_model_value_alternatives'] == []
    assert j['primary'][0x6B2]['model_value'] == 4  # Insect


def test_wrong_firmware_rejected_before_resource_io(tmp_path):
    with pytest.raises(ValueError, match='requires original'):
        SCAN['inventory'](b'not firmware', tmp_path)
