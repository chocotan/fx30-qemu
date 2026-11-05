#!/usr/bin/env python3
"""Collect bounded original-AP readback/PNG receipts; never run a VM or device.

Args: baseline-run candidate-run unsupported-lens-run image-pair.json
Use --self-test to check the serial hex parser without any private inputs.
"""
from pathlib import Path
import hashlib
import json
import re
import struct
import sys

HERE = Path(__file__).resolve().parent
BURST = 'ab0333be5f3b467ea80ed0b6eb1aa635b7103a10f5c18710941e5a2ff8b79886'
CANDIDATE = '8d09a190c1eb3da9783f72fa5d1c638e5a3d5a50889b61498e56a34b8c4fe137'


def readmem(text):
    headers = list(re.finditer(r'READMEM /proc/\d+/mem address=([0-9a-f]+) bytes=(\d+)', text))
    if len(headers) != 1:
        raise ValueError('expected exactly one readback header')
    address, size = int(headers[0][1], 16), int(headers[0][2])
    data = {}
    # A kernel warning may follow the final hex byte without a newline.
    for row in re.finditer(r'(?m)^([0-9a-f]{16}):((?: [0-9a-f]{2}){16})(?! [0-9a-f]{2})', text):
        at = int(row[1], 16)
        for i, value in enumerate(bytes.fromhex(row[2])):
            if at + i in data:
                raise ValueError('duplicate readback byte')
            data[at + i] = value
    if size % 16 or len(data) != size or any(address + i not in data for i in range(size)):
        raise ValueError('incomplete or out-of-range readback; no inferred bytes permitted')
    return bytes(data[address + i] for i in range(size))


def state(path):
    raw = readmem(path.read_text(errors='replace'))
    if len(raw) != 32:
        raise ValueError('unexpected FocusMode readback size')
    live, snapshot = struct.unpack_from('<II', raw)
    return {'live': live, 'snapshot': snapshot, 'whole_inhibit': raw[12],
            'value_inhibit_0_through_6': list(raw[13:20]), 'raw_32_bytes': raw.hex()}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def receipt(directory, expected):
    record = json.loads((directory / 'result.json').read_text())
    if (record.get('error') or not record.get('explicit_quit') or record.get('qmp_shutdown_rc') != 0
            or record.get('diagnostic_rc') != 0 or not record.get('guest_appfw_sha256_verified')
            or record['expected_appfw_sha256'] != expected):
        raise ValueError('run did not complete with the expected original-AP identity and QMP quit')
    text = (directory / 'appfw-readback.log').read_text(errors='replace')
    if not re.search(r'SHA(?:2-)?256\(/usr/lib/appFw\.so\)\s*=\s*' + expected, text):
        raise ValueError('missing independent guest whole-file SHA readback')
    if any(event['rc'] for item in record['requests'] for event in item['input']):
        raise ValueError('input was not consumed')
    return {'run_id': directory.name, 'appfw_sha256': expected, 'qmp_shutdown_rc': 0,
            'input_events': sum(len(item['input']) for item in record['requests']),
            'result_json_sha256': digest(directory / 'result.json'),
            'appfw_readback_log_sha256': digest(directory / 'appfw-readback.log')}


def collect(baseline, candidate, negative, pair_path):
    pair = json.loads(pair_path.read_text())
    if [row['appfw_sha256'] for row in pair] != [BURST, CANDIDATE]:
        raise ValueError('wrong image pair')
    for key in ('observer_sha256', 'session_sha256', 'test_lens_context_sha256'):
        if pair[0][key] != pair[1][key]:
            raise ValueError('different counterpart: ' + key)
    b = state(baseline / '02-burst-supported-lens-mf-roundtrip-mode.log')
    if (b['live'], b['snapshot'], b['whole_inhibit'], b['value_inhibit_0_through_6']) != (6, 6, 0, [1, 1, 0, 1, 1, 1, 0]):
        raise ValueError('baseline did not retain the original two permitted values and MF roundtrip')
    n = state(negative / '01-mode-v3-lens-negative-mode.log')
    caps = readmem((negative / '01-mode-v3-lens-negative-lens-caps.log').read_text(errors='replace'))
    if n['whole_inhibit'] != 1 or struct.unpack_from('<I', caps, 0x60)[0] != 1 or struct.unpack_from('<I', caps, 0x70)[0] != 1:
        raise ValueError('original unsupported-lens protection was not retained')
    images = [(baseline / '01-burst-supported-lens-focus-mode.png', 'baseline-two-modes.png'),
              (negative / '01-mode-v3-lens-negative.png', 'candidate-unsupported-lens.png')]
    rows = []
    for i, (label, value) in enumerate((('afs', 0), ('afa', 1), ('afc', 2), ('dmf', 4), ('mf', 6)), 1):
        name = f'{i:02d}-mode-v3-{label}-roundtrip'
        observed = state(candidate / (name + '-mode.log'))
        if (observed['live'], observed['snapshot'], observed['whole_inhibit'], observed['value_inhibit_0_through_6']) != (value, value, 0, [0, 0, 0, 1, 0, 1, 0]):
            raise ValueError('original AP roundtrip failed: ' + label)
        caps = readmem((candidate / (name + '-lens-caps.log')).read_text(errors='replace'))
        if struct.unpack_from('<I', caps, 0x60)[0] or struct.unpack_from('<I', caps, 0x70)[0]:
            raise ValueError('declared lens input did not remain supported')
        rows.append({'mode': label.upper(), 'expected_value': value, 'observed': observed})
        images.append((candidate / (name + '.png'), 'candidate-' + label + '.png'))
    receipts = [receipt(baseline, BURST), receipt(candidate, CANDIDATE), receipt(negative, CANDIDATE)]
    image_hashes = {}
    for source, name in images:
        data = source.read_bytes()
        if not data.startswith(b'\x89PNG\r\n\x1a\n') or len(data) > 5_000_000:
            raise ValueError('unexpected original LCD artifact')
        (HERE / name).write_bytes(data)
        image_hashes[name] = hashlib.sha256(data).hexdigest()
    evidence = {'schema': 1, 'date': '2026-11-05', 'profile': 'appfw-native-burst-v7-movie-focus-mode-v3',
                'source_baseline_sha256': BURST, 'candidate_sha256': CANDIDATE,
                'focus_mode_menu_roundtrips_verified': True, 'baseline_mf_roundtrip': b,
                'candidate_roundtrips': rows, 'unsupported_af_a_dmf_lens_negative': n,
                'same_counterpart': {key: pair[0][key] for key in ('observer_sha256', 'session_sha256', 'test_lens_context_sha256')},
                'native_run_receipts': receipts, 'original_lcd_sha256': image_hashes,
                'lens_context': {'profile': 'virtual-af-a-dmf-v1', 'layer': 'AP input models only, original update/notify sequence',
                                 'changed_input_pids': ['0xf7 LensAF_ASupported', '0xf8 LensDMFSupported'],
                                 'values': '0 = supported', 'focus_or_inhibit_output_writes': False,
                                 'physical_CP_lens_protocol_verified': False},
                'physical_device_operations': False, 'physical_deployment_executed': False,
                'autofocus_verified': False, 'physical_lens_motion_verified': False, 'capture_verified': False,
                'recording_verified': False, 'sq_runtime_verified': False,
                'collection_note': 'Initial strict line-end parser rejected a complete row with an appended kernel warning. Exact contiguous 16-byte prefixes are now accepted; duplicate/missing bytes remain rejected; original logs retained privately.'}
    (HERE / 'validation.json').write_text(json.dumps(evidence, indent=2, ensure_ascii=False) + '\n')
    print('NATIVE_MENU_VALIDATION_PASS: five original-AP live/snapshot roundtrips; baseline/negative retained; three normal QMP exits')


def self_test():
    text = ('READMEM /proc/234/mem address=0000000000001000 bytes=32\n'
            '0000000000001000:' + ''.join(f' {i:02x}' for i in range(16)) + '[ kernel warning ]\n'
            '0000000000001010:' + ''.join(f' {i:02x}' for i in range(16, 32)) + '\n')
    assert readmem(text) == bytes(range(32))
    for invalid in (text.rsplit('\n', 2)[0], text + text.splitlines()[1] + '\n'):
        try:
            readmem(invalid)
        except ValueError:
            pass
        else:
            raise AssertionError('incomplete/duplicate readback was accepted')
    print('READBACK_PARSER_SELFTEST_PASS')


if __name__ == '__main__':
    if sys.argv[1:] == ['--self-test']:
        self_test()
    elif len(sys.argv) == 5:
        collect(*(Path(arg).resolve() for arg in sys.argv[1:]))
    else:
        raise SystemExit(__doc__)
