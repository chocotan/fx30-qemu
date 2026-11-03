#!/usr/bin/env python3
"""Run one bounded original-firmware UI acceptance attempt; retain its console and frame."""
import argparse
import json
import sys
import time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
KIT=ROOT/'runtime/analysis'
sys.path.insert(0,str(KIT))
from fx30_qemu import Guest, ppm_to_png

p=argparse.ArgumentParser()
p.add_argument('--seconds',type=int,default=60)
p.add_argument('--smp',type=int,default=1)
p.add_argument('--name',default='ui')
p.add_argument('--key',action='append',default=[],choices=['MENU','ENTER','UP','DOWN','LEFT','RIGHT','SHUTTER','SHUTTER_HALF'])
p.add_argument('--hold-ms',type=int,default=1000)
p.add_argument('--burst-config',action='store_true',help='use the explicitly staged virtual BK4 burst configuration')
a=p.parse_args()
if not 50 <= a.hold_ms <= 5000: p.error('--hold-ms must be 50..5000')
assets=json.loads((KIT/'ui-assets.json').read_text())
staged=assets.get('burst_config',{}).get('enabled',False)
if staged != a.burst_config:
    p.error('staging/run profile mismatch; run FX30_BURST_CONFIG=%d tools/stage-ui.py first' % a.burst_config)
run=KIT/'menu-runs'/(time.strftime('%Y%m%d-%H%M%S-')+a.name)
with Guest(run, KIT/'ui.cpio', smp=a.smp,extra_cmdline='fx30.run=1 memrsv=0x00020000@0x41d000000:uc fullsystem.sound-owner=1 memrsv=0x00500000@0x41e100000:uc memrsv=0x00160000@0x41c000000:uc fullsystem.pin-control-memory=1 memrsv=0x00002000@0x500000000:uc') as vm:
    vm.wait_ready(180)
    print('GUEST_READY',run,flush=True)
    fault=False
    end=time.monotonic()+a.seconds
    while time.monotonic()<end:
        text=vm.console.read_text(errors='replace')
        if 'Exception>' in text or 'Kernel panic' in text:
            print('FIRMWARE_FAULT',flush=True)
            fault=True
            break
        time.sleep(1)
    for index,key in enumerate(a.key if not fault else []):
        vm.screendump(run/('before-%02d.ppm'%index))
        ppm_to_png(run/('before-%02d.ppm'%index),run/('before-%02d.png'%index))
        codes={'MENU':'1ab','ENTER':'1ac','UP':'3','DOWN':'30','LEFT':'15','RIGHT':'1af','SHUTTER':'a7','SHUTTER_HALF':'1f1'}
        for status in (1,0):
            command=("echo '%s %d' > /tmp/fx30-key.request.new; "
                     "mv /tmp/fx30-key.request.new /tmp/fx30-key.request; "
                     "sleep %s; test ! -e /tmp/fx30-key.request"%(codes[key],status,a.hold_ms/1000))
            out,rc=vm.run(command,timeout=15)
            print('KEY',key,status,'consumed_rc',rc,flush=True)
            if rc: raise RuntimeError('Original input mailbox not consumed')
        time.sleep(2)
        vm.screendump(run/('after-%02d.ppm'%index))
        ppm_to_png(run/('after-%02d.ppm'%index),run/('after-%02d.png'%index))
    try:
        if fault: raise RuntimeError('Firmware exception; original console retained')
        out,rc=vm.run('echo FINAL_DIAG; cat /tmp/menu-load.log; cat /tmp/im.log; cat /tmp/ramfb.log; cat /tmp/ramfb-viewer.status; cat /tmp/ramfb-viewer.log; ls -l /tmp/headless*',timeout=15)
        (run/'ui-log.txt').write_bytes(out)
        print('FINAL_DIAG_RC',rc,flush=True)
    except Exception as exc:
        print('FINAL_DIAG_FAILED',str(exc),flush=True)
    vm.screendump(run/'screen.ppm')
    ppm_to_png(run/'screen.ppm',run/'screen.png')
    print('FRAME',run/'screen.png',flush=True)
if fault: raise SystemExit(1)
