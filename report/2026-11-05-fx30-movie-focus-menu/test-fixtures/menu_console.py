#!/usr/bin/env python3
"""Bounded original-menu UI test with an optional declared lens input context."""
from pathlib import Path
import hashlib
import json
import os
import re
import socket
import sys
import tempfile
import time
import traceback

REPO = Path(__file__).resolve().parents[3]
KIT = REPO / 'runtime/analysis'
sys.path.insert(0, str(KIT))
from fx30_qemu import Guest, ppm_to_png
from export_guest_card import export_guest_card

OUT = KIT / 'menu-runs/movie-focus-context'
OUT.mkdir(parents=True, exist_ok=True)
image = Path(sys.argv[1]).resolve()
expected = sys.argv[2]
assert image.is_file() and re.fullmatch('[0-9a-f]{64}', expected)
assert len(sys.argv) in (3, 4) and (len(sys.argv) == 3 or sys.argv[3] == '--virtual-lens-context')
use_lens_context = len(sys.argv) == 4
run = OUT / time.strftime('menu-%Y%m%d-%H%M%S-')
tag = ('stock' if expected.startswith('72d9136f') else
       'burst-base' if expected.startswith('ab0333be') else 'burst-movie-focus-mode')
run = Path(str(run) + tag)
run.mkdir()
keys = {'MENU': 0x1ab, 'FN': 0x7095, 'MODE': 0x71c7, 'DELETE': 0x1f8, 'ENTER': 0x1ac, 'UP': 3, 'DOWN': 0x30, 'LEFT': 0x15, 'RIGHT': 0x1af}
result = {'run': str(run), 'image': str(image), 'expected_appfw_sha256': expected,
          'requests': [], 'physical_device_operations': False, 'capture_verified': False}
extra = 'fx30.run=1 memrsv=0x00020000@0x41d000000:uc fullsystem.sound-owner=1 memrsv=0x00500000@0x41e100000:uc memrsv=0x00160000@0x41c000000:uc fullsystem.pin-control-memory=1 memrsv=0x00002000@0x500000000:uc'


def receive(connection):
    body = bytearray()
    while b'\n' not in body:
        part = connection.recv(4096 - len(body))
        if not part:
            raise ValueError('incomplete local request')
        body.extend(part)
        if len(body) >= 4096:
            raise ValueError('oversized local request')
    request = json.loads(bytes(body))
    assert isinstance(request, dict) and set(request) <= {'keys', 'name', 'quit', 'state', 'backup', 'export_card'}
    assert isinstance(request.get('backup', False), bool)
    assert not request.get('backup') or request.get('state')
    assert isinstance(request.get('export_card', False), bool)
    assert isinstance(request.get('keys', []), list) and len(request.get('keys', [])) <= 40
    assert all(key in keys for key in request.get('keys', []))
    assert re.fullmatch('[A-Za-z0-9_-]{1,60}', request.get('name', 'frame'))
    return request


with tempfile.TemporaryDirectory(prefix='fx30-menu-') as short:
    path = str(Path(short) / 'host.sock')
    server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    server.bind(path)
    os.chmod(path, 0o600)
    server.listen(1)
    server.settimeout(600)
    vm = Guest(run, image, smp=1, extra_cmdline=extra)
    try:
        vm.wait_ready(180)
        ready_wait = "tries=0; while ! busybox grep -q FX30_INPUT_READY /tmp/im.log && test $tries -lt 40; do sleep 0.5; tries=$((tries + 1)); done; if busybox grep -q FX30_INPUT_READY /tmp/im.log; then echo ORIGINAL_INPUT_READY; else echo ORIGINAL_INPUT_NOT_READY; false; fi"
        data, rc = vm.run(ready_wait, timeout=40)
        (run / 'original-input-ready.log').write_bytes(data)
        assert rc == 0 and b'ORIGINAL_INPUT_READY' in data
        gpio_readback = run / 'initial-gpio-c3-rdata.bin'
        vm.qmp('pmemsave', {'val': 0xf102e010, 'size': 4, 'filename': str(gpio_readback)})
        assert gpio_readback.read_bytes() == (1 << 18).to_bytes(4, 'little')
        result['virtual_c3_initial_gpio_released'] = True
        result['synthetic_c3_edge_sent'] = False
        time.sleep(2)
        data, rc = vm.run('LD_PRELOAD= /usr/bin/openssl dgst -sha256 /usr/lib/appFw.so', timeout=25)
        (run / 'appfw-readback.log').write_bytes(data)
        assert rc == 0 and expected.encode() in data
        result['guest_appfw_sha256_verified'] = True
        if use_lens_context:
            command = "rm -f /tmp/fx30-test-lens-context.result; echo virtual-af-a-dmf-v1 > /tmp/fx30-test-lens-context.request.new; mv /tmp/fx30-test-lens-context.request.new /tmp/fx30-test-lens-context.request; tries=0; while test -e /tmp/fx30-test-lens-context.request && test $tries -lt 100; do sleep 0.1; tries=$((tries + 1)); done; cat /tmp/fx30-test-lens-context.result; busybox grep -q '^VIRTUAL_LENS_CONTEXT_RESULT=0$' /tmp/fx30-test-lens-context.result"
            data, rc = vm.run(command, timeout=25)
            (run / 'virtual-lens-context-input.log').write_bytes(data)
            assert rc == 0 and b'VIRTUAL_LENS_CONTEXT_RESULT=0' in data
            result['lens_capability_input_context'] = 'virtual-af-a-dmf-v1; original update/notify; no inhibit writes or physical AF claim'
        descriptor = {'socket': path, 'run': str(run), 'pid': vm.proc.pid, 'expected_sha256': expected}
        (OUT / 'active-menu.json').write_text(json.dumps(descriptor, indent=2) + '\n')
        print('MENU_CONSOLE_READY', json.dumps(descriptor), flush=True)
        end = time.monotonic() + 900
        while time.monotonic() < end:
            server.settimeout(max(0.1, min(30, end - time.monotonic())))
            try:
                connection, _ = server.accept()
            except socket.timeout:
                continue
            with connection:
                connection.settimeout(10)
                request = receive(connection)
                index = len(result['requests'])
                entry = {'request': request, 'input': []}
                for key in request.get('keys', []):
                    raw = keys[key]
                    for down in (1, 0):
                        if key in ('DELETE', 'MODE'):
                            # Use the original Infra20 receiver for these physical-key subscriptions.
                            command = 'LD_PRELOAD= /simulation/inject-key 0x807a0020 0x92840747 %#x 0 %d 0 1' % (raw, down)
                        else:
                            command = "echo '%x %d' > /tmp/fx30-key.request.new; mv /tmp/fx30-key.request.new /tmp/fx30-key.request; sleep 0.15; tries=0; while test -e /tmp/fx30-key.request && test $tries -lt 50; do sleep 0.1; tries=$((tries + 1)); done; test ! -e /tmp/fx30-key.request" % (raw, down)
                        data, rc = vm.run(command, timeout=15)
                        entry['input'].append({'key': key, 'raw': hex(raw), 'status': down, 'rc': rc})
                        (run / ('request-%02d-input-%02d.log' % (index, len(entry['input'])))).write_bytes(data)
                        assert rc == 0, 'input mailbox not consumed'
                        time.sleep(0.15)
                    time.sleep(0.6)
                name = '%02d-%s' % (index, request.get('name', 'frame'))
                vm.screendump(run / (name + '.ppm'))
                ppm_to_png(run / (name + '.ppm'), run / (name + '.png'))
                entry['frame'] = str(run / (name + '.png'))
                if request.get('state'):
                    for label, address, size in (('shooting-general', 0x83224fc, 32), ('direct-rec', 0x822edd8, 32),
                                                 ('shoot-mode-selection', 0x83214ac, 32), ('shooting-exposure', 0x83229cc, 32),
                                                 ('mode', 0x831f780, 32), ('area', 0x831f868, 32),
                                                 ('spot-tracking', 0x83219c8, 48), ('limits', 0x8229a70, 224),
                                                 ('lens-type', 0x8228248, 80), ('lens-caps', 0x8229c8c, 192),
                                                 ('fn-mode-guard', 0x822f630, 32), ('fn-selector-guard', 0x822ae98, 32),
                                                 ('fn-other-guard', 0x8229b80, 32), ('fn-operation-enable', 0x8375c98, 32),
                                                 ('fn-ee-start-enable', 0x8229eec, 32), ('first-setup-date-status', 0x822b360, 32),
                                                 ('first-setup-trigger', 0x8369c98, 32), ('boot-factor', 0x822b2a0, 64),
                                                 ('boot-sensor-barrier', 0x8320cfc, 32), ('pixel-notification-setting', 0x8320d1c, 32),
                                                 ('selecting-item-and-element', 0x8231408, 48)):
                        data, rc = vm.run('P=$(pidof im.elf); LD_PRELOAD= /simulation/menu-readmem /proc/$P/mem %#x %d appFw.so' % (address, size), timeout=15)
                        (run / (name + '-' + label + '.log')).write_bytes(data)
                        assert rc == 0
                    if request.get('backup'):
                        for key in (*range(0x02cf139c, 0x02cf13a3), 0x02cf1464):
                            data, rc = vm.run('LD_PRELOAD= /simulation/backup-dump %#x 4' % key, timeout=10)
                            (run / (name + '-backup-%08x.log' % key)).write_bytes(data)
                            assert rc == 0
                    data, rc = vm.run('if test -f /tmp/fx30-fn-trace.log; then cat /tmp/fx30-fn-trace.log; fi', timeout=10)
                    (run / (name + '-fn-trace.log')).write_bytes(data)
                    assert rc == 0
                    vm.qmp('pmemsave', {'val': 0xf102e010, 'size': 4,
                                       'filename': str(run / (name + '-gpio-c3-rdata.bin'))})
                if request.get('export_card'):
                    entry['card_export'] = export_guest_card(vm, run, name)
                text = vm.console.read_text(errors='replace')
                assert 'Exception>' not in text and 'Kernel panic' not in text
                result['requests'].append(entry)
                (run / 'requests.json').write_text(json.dumps(result, indent=2) + '\n')
                connection.sendall((json.dumps(entry) + '\n').encode())
                print('MENU_REQUEST_COMPLETE', index, name, flush=True)
                if request.get('quit'):
                    result['explicit_quit'] = True
                    break
        else:
            result['error'] = 'bounded menu console deadline reached'
    except Exception as error:
        result['error'] = type(error).__name__ + ': ' + str(error)
        (run / 'failure-traceback.txt').write_text(traceback.format_exc())
        print('MENU_CONSOLE_ERROR', result['error'], flush=True)
    finally:
        try:
            data, rc = vm.run('echo FINAL_UI_OWNER; pidof im.elf; cat /tmp/ramfb-viewer.status', timeout=15)
            (run / 'final-ui.log').write_bytes(data)
            result['diagnostic_rc'] = rc
            data, rc = vm.run('set -- $(ls -ln /tmp/im.log); n=$5; s=0; if test "$n" -gt 8192; then s=$((n - 8192)); fi; dd if=/tmp/im.log bs=1 skip=$s count=8192', timeout=15)
            (run / 'final-im-tail.log').write_bytes(data)
            result['app_log_tail_rc'] = rc
        except Exception as error:
            result['diagnostic_error'] = type(error).__name__ + ': ' + str(error)
            result.setdefault('error', result['diagnostic_error'])
        finally:
            vm.stop()
            result['qmp_shutdown_rc'] = vm.proc.returncode
            server.close()
            (run / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
            (OUT / 'active-menu.json').unlink(missing_ok=True)
print('MENU_CONSOLE_CLOSED', run, flush=True)
raise SystemExit(1 if 'error' in result else 0)
