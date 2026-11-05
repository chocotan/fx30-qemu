#!/usr/bin/env python3
"""Bounded native-menu acceptance using the existing guarded QEMU runner."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
KIT = ROOT / 'runtime/analysis'
# TACT_EXPOSURE_MODE is an original subscribed input, not a physical-button wiring claim.
# The pinned seed opens this original chooser at Movie=5; the observed preceding item is M=4.
NAVIGATION = ['ENTER','MENU','MENU','EXPOSURE_MODE','UP','ENTER'] + [
              'MENU','LEFT','DOWN','RIGHT','LEFT','DOWN','DOWN','DOWN','DOWN','RIGHT',
              'DOWN','DOWN','DOWN','ENTER']


def states(text):
    result = []
    for line in re.findall(r'FX30_PIXEL_SHIFT_STATE [^\r\n]*', text):
        fields = {name: int(value) for name, value in re.findall(
            r'\b(mode|interval4|interval16|state|rawtype|exposure|format|shutter)=(\d+)', line)}
        if len(fields) >= 5:
            result.append(fields)
    return result


def check_trace(observed, mode):
    active = 1 if mode == 4 else 2
    field = 'interval4' if mode == 4 else 'interval16'
    targets = [0, 8] if mode == 4 else [8, 6]
    missing = [value for value in targets if not any(
        row['mode'] == active and row[field] == value and row['rawtype'] == 0
        and row.get('exposure') == 4 and row.get('format') == 0 and row.get('shutter') == 1
        for row in observed)]
    if missing:
        raise RuntimeError('original mode/interval/Uncompressed getters did not confirm: ' + str(missing))
    if not observed or observed[-1]['mode'] != 0:
        raise RuntimeError('original getter did not confirm final Off restoration')
    return {'mode': mode, 'confirmed_interval_values': targets, 'final_mode': 0,
            'manual_exposure_current_confirmed': True, 'raw_format_current_confirmed': True,
            'electronic_shutter_current_confirmed': True, 'uncompressed_current_confirmed': True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', type=int, choices=(4,16), default=4)
    parser.add_argument('--self-check', action='store_true')
    args = parser.parse_args()
    if args.self_check:
        trace = states('FX30_PIXEL_SHIFT_STATE mode=1 interval4=0 interval16=0 state=1 rawtype=0 exposure=4 format=0 shutter=1\n'
                       'FX30_PIXEL_SHIFT_STATE mode=1 interval4=8 interval16=0 state=1 rawtype=0 exposure=4 format=0 shutter=1\n'
                       'FX30_PIXEL_SHIFT_STATE mode=0 interval4=8 interval16=0 state=0 rawtype=0 exposure=4 format=0 shutter=1\n')
        assert len(trace) == 3 and check_trace(trace,4)['confirmed_interval_values'] == [0,8]
        for invalid in [[], trace[:1], [{**row,'rawtype':5} for row in trace],
                        [{**row,'exposure':0} for row in trace]]:
            try:
                check_trace(invalid,4)
            except RuntimeError:
                pass
            else:
                raise AssertionError('incomplete/current-format trace accepted')
        print('PIXEL_MENU_TRACE_SELF_CHECK_PASS')
        return
    keys = list(NAVIGATION)
    if args.mode == 4:
        keys += ['DOWN','ENTER','MENU','MENU','ENTER'] + ['RIGHT']*8 + ['ENTER']
        keys += ['MENU','MENU','ENTER','UP','ENTER','MENU']
    else:
        keys += ['DOWN','DOWN'] + ['RIGHT']*8 + ['ENTER','MENU','MENU','ENTER']
        keys += ['LEFT']*2 + ['ENTER','MENU','MENU','ENTER','UP','UP','ENTER','MENU']
    command = [sys.executable, str(ROOT/'tools/run-ui.py'), '--pixel-shift', '--seconds','25',
               '--hold-ms','150','--settle-ms','500','--name','pixel-shift-v1-%d-shots'%args.mode]
    for key in keys:
        command += ['--key',key]
    folder = KIT/'menu-runs/pixel-shift-acceptance'
    folder.mkdir(parents=True,exist_ok=True)
    token = time.strftime('%Y%m%d-%H%M%S-') + str(args.mode)
    completed = subprocess.run(command,cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    (folder/(token+'.log')).write_bytes(completed.stdout)
    print(completed.stdout.decode(errors='replace'),end='',flush=True)
    result = {'mode':args.mode,'runner_rc':completed.returncode,'keys':keys,'menu_verified':False,
              'pixel_shift_verified':False,'capture_verified':False,'recording_verified':False}
    try:
        if completed.returncode:
            raise RuntimeError('original firmware runner failed; raw failure retained')
        frames = re.findall(r'^FRAME (.+)/screen\.png\s*$',completed.stdout.decode(errors='replace'),re.M)
        if len(frames) != 1:
            raise RuntimeError('missing unique original frame/run directory')
        run = Path(frames[0])
        result['run'] = str(run)
        observed = states((run/'ui-log.txt').read_text(errors='replace'))
        result['original_getters'] = observed
        result['readback'] = check_trace(observed,args.mode)
        result['menu_verified'] = True
        print('PIXEL_MENU_READBACK_PASS',json.dumps(result['readback']),flush=True)
    except Exception as error:
        result['error'] = str(error)
        print('PIXEL_MENU_ACCEPTANCE_FAILED',error,flush=True)
    (folder/(token+'.json')).write_text(json.dumps(result,indent=2)+'\n')
    raise SystemExit(0 if result['menu_verified'] else 1)


if __name__ == '__main__':
    main()
