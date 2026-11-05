#!/usr/bin/env python3
"""Collect the original first-setup/Fn receipts; never start a VM or write guest state."""
from pathlib import Path
import hashlib
import importlib.util
import json
import re
import struct
import sys

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('focus_validation', HERE / 'collect-validation.py')
focus = importlib.util.module_from_spec(spec)
spec.loader.exec_module(focus)
sys.path.insert(0, str(HERE / 'test-fixtures'))
from export_guest_card import decode_export

CANDIDATE = focus.CANDIDATE
OFFICIAL_BACKUP = 'e92ace0c72d9720691c3a997d02bc12f25982bcddfd0813dbb5ff580826656a6'


def backup_value(text, key, size):
    if re.findall(r'BACKUP_DUMP id=(0x[0-9a-f]+) datasize=(\d+)', text) != [(hex(key), str(size))]:
        raise ValueError('unexpected Backup header')
    if re.findall(r'BACKUP_DUMP read=(-?\d+)', text) != [str(size)]:
        raise ValueError('incomplete original Backup read')
    pattern = r'(?m)^00000000:((?: [0-9a-f]{2}){%d})(?! [0-9a-f]{2})' % size
    rows = re.findall(pattern, text)
    if len(rows) != 1 or re.findall(r'BACKUP_DUMP_DONE shown=(\d+)', text) != [str(size)]:
        raise ValueError('missing or duplicate Backup row')
    return bytes.fromhex(rows[0])


def collect(run, image_path, card_receipt_path):
    run = Path(run).resolve()
    result = json.loads((run / 'result.json').read_text())
    if (result.get('error') or not result.get('explicit_quit') or result.get('qmp_shutdown_rc') != 0
            or result.get('diagnostic_rc') != 0 or result.get('app_log_tail_rc') != 0
            or not result.get('guest_appfw_sha256_verified')
            or result.get('expected_appfw_sha256') != CANDIDATE
            or result.get('synthetic_c3_edge_sent') is not False):
        raise ValueError('incomplete original-AP run or unexpected identity/input')
    if any(event['rc'] for entry in result['requests'] for event in entry['input']):
        raise ValueError('original input failed')
    if not re.search(r'SHA(?:2-)?256\(/usr/lib/appFw\.so\)\s*=\s*' + CANDIDATE,
                     (run / 'appfw-readback.log').read_text(errors='replace')):
        raise ValueError('guest whole appFw digest missing')
    if (run / 'initial-gpio-c3-rdata.bin').read_bytes() != (1 << 18).to_bytes(4, 'little'):
        raise ValueError('C3 initial GPIO readback mismatch')
    image = json.loads(Path(image_path).read_text())
    if image['appfw_sha256'] != CANDIDATE or image['backup_sha256'] != OFFICIAL_BACKUP or image['fn_trace_loaded']:
        raise ValueError('wrong first-setup image, accepted seed, or observer loaded')
    card_receipt = json.loads(Path(card_receipt_path).read_text())
    exports = list(Path(card_receipt_path).parent.glob('*-native-card-export.log'))
    if len(exports) != 1 or focus.digest(exports[0]) != card_receipt['source_log_sha256']:
        raise ValueError('original card export log identity mismatch')
    native_card = decode_export(exports[0].read_bytes())
    card_sha = hashlib.sha256(native_card).hexdigest()
    if card_sha != card_receipt['sha256'] or card_sha != image['native_card_sha256']:
        raise ValueError('card continuity does not match original export')

    def frame(name):
        rows = [entry for entry in result['requests'] if entry['request']['name'] == name]
        if len(rows) != 1:
            raise ValueError('missing or duplicate original request: ' + name)
        return run / Path(rows[0]['frame']).name

    privacy = []
    for name, value in [('00-clean-original-language', 0), ('02-clean-original-privacy-accept', 1),
                        ('10-clean-creators-close', 2), ('clean-final-fn-panel-and-privacy', 2)]:
        png = frame(name)
        raw = focus.readmem(png.with_name(png.stem + '-fn-operation-enable.log').read_text(errors='replace'))
        saved = backup_value(png.with_name(png.stem + '-backup-02cf1464.log').read_text(errors='replace'), 0x02cf1464, 1)
        if struct.unpack_from('<II', raw) != (value, value) or saved != bytes([value]):
            raise ValueError('original privacy transition mismatch')
        privacy.append({'request': name, 'live': value, 'snapshot': value, 'backup_hex': saved.hex()})
    modes = []
    for label, value in [('afs', 0), ('afa', 1), ('afc', 2), ('dmf', 4), ('mf', 6)]:
        states = []
        for action in ('commit', 'reopen'):
            png = frame('clean-fn-' + label + '-' + action)
            observed = focus.state(png.with_name(png.stem + '-mode.log'))
            if (observed['live'], observed['snapshot'], observed['whole_inhibit']) != (value, value, 0):
                raise ValueError('Fn FocusMode roundtrip mismatch: ' + label)
            states.append(observed)
        modes.append({'mode': label.upper(), 'value': value, 'commit': states[0], 'reopen': states[1]})
    restored = frame('clean-fn-restore-original-afa')
    restored_state = focus.state(restored.with_name(restored.stem + '-mode.log'))
    if (restored_state['live'], restored_state['snapshot'], restored_state['whole_inhibit']) != (1, 1, 0):
        raise ValueError('initial AF-A selection was not restored')
    images = {
        '00-clean-original-language': 'first-setup-language.png',
        '01-clean-language-english': 'first-setup-privacy.png',
        '12-clean-original-fn-panel': 'fn-panel.png',
        'clean-fn-afs-reopen': 'fn-focus-afs.png',
        'clean-fn-afa-reopen': 'fn-focus-afa.png',
        'clean-fn-afc-reopen': 'fn-focus-afc.png',
        'clean-fn-dmf-reopen': 'fn-focus-dmf.png',
        'clean-fn-mf-reopen': 'fn-focus-mf.png',
        'clean-original-menu-after-fn': 'menu-after-fn.png',
    }
    hashes = {}
    for name, output in images.items():
        raw = frame(name).read_bytes()
        if not raw.startswith(b'\x89PNG\r\n\x1a\n') or len(raw) > 5_000_000:
            raise ValueError('unexpected original LCD artifact')
        (HERE / output).write_bytes(raw)
        hashes[output] = hashlib.sha256(raw).hexdigest()
    receipt = {'schema': 1, 'date': '2026-11-06', 'original_run': run.name,
               'fn_menu_open_verified': True, 'fn_to_focus_verified': True,
               'original_first_setup_completed': True, 'privacy_transitions': privacy,
               'focus_mode_roundtrips': modes, 'appfw_sha256': CANDIDATE,
               'official_unaccepted_backup_sha256': OFFICIAL_BACKUP,
               'native_ap_generated_card_sha256': card_sha, 'native_card_bytes': len(native_card),
               'result_json_sha256': focus.digest(run / 'result.json'), 'input_events': sum(len(x['input']) for x in result['requests']),
               'qmp_shutdown_rc': 0, 'explicit_quit': True, 'synthetic_c3_edge_sent': False,
               'physical_device_operations': False, 'capture_verified': False, 'autofocus_verified': False,
               'image_sha256': hashes, 'validation_boundary': 'original AP GUI and parameters; no physical AF or media capture proof',
               'image_manifest_sha256': focus.digest(Path(image_path)), 'card_export_receipt_sha256': focus.digest(Path(card_receipt_path))}
    (HERE / 'fn-recovery-validation.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print('ORIGINAL_FIRST_SETUP_FN_VALIDATION_PASS: privacy 0->1->2; five Fn live/snapshot roundtrips; normal QMP quit')


def self_test():
    text = 'BACKUP_DUMP id=0x2cf1464 datasize=1\nBACKUP_DUMP read=1\n00000000: 02[ kernel warning ]\nBACKUP_DUMP_DONE shown=1\n'
    assert backup_value(text, 0x2cf1464, 1) == b'\x02'
    for bad in [text.replace('read=1', 'read=0'), text.replace('02[', '02 03['),
                text.replace('00000000: 02', '00000000:'), text + '00000000: 02\n', text.replace('id=0x2cf1464', 'id=0x2cf1465')]:
        try:
            backup_value(bad, 0x2cf1464, 1)
        except ValueError:
            continue
        raise AssertionError('accepted incomplete/ambiguous Backup readback')
    print('FN_BACKUP_READBACK_SELFTEST_PASS')


if __name__ == '__main__':
    if sys.argv[1:] == ['--self-test']:
        self_test()
    elif len(sys.argv) == 4:
        collect(*sys.argv[1:])
    else:
        raise SystemExit('usage: collect-fn-validation.py run image-manifest.json original-card-export.json | --self-test')
