#!/usr/bin/env python3
"""Run one documented original-UI check after explicitly staging its profile."""
import argparse
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[2]
BASE=['ENTER','MENU','LEFT','LEFT','DOWN','RIGHT','RIGHT','ENTER','UP','UP','ENTER','DOWN','ENTER','ENTER','DOWN','ENTER']
CASES={
    'ntsc-roundtrip': (True, BASE+['ENTER','UP','ENTER','ENTER','DOWN','ENTER','MENU','MENU','MENU','ENTER','ENTER']),
    'ntsc-format-reentry': (True, BASE+['MENU','UP','ENTER','DOWN','DOWN','ENTER','ENTER','UP','UP','ENTER','DOWN','ENTER','ENTER']),
    'ntsc-140m': (True, BASE+['DOWN','ENTER','UP','UP','ENTER','ENTER','MENU','MENU','MENU','ENTER','UP','DOWN','ENTER']),
    'ntsc-100m': (True, BASE+['DOWN','ENTER','UP','ENTER','MENU','MENU']),
    'ntsc-50m': (True, BASE+['MENU','MENU']),
    'ntsc-30m': (True, BASE+['DOWN','ENTER','DOWN','ENTER','MENU','MENU']),
    'ntsc-24p-normalization': (True, BASE+['DOWN','ENTER','UP','UP','ENTER','ENTER','UP','ENTER','DOWN','ENTER','ENTER','ENTER','UP','ENTER','ENTER','MENU','MENU']),
    'pal-roundtrip': (False, BASE+['ENTER','UP','ENTER','ENTER','DOWN','ENTER','MENU','MENU','MENU','ENTER','ENTER']),
    'pal-140m': (False, BASE+['DOWN','ENTER','UP','UP','ENTER','ENTER','MENU','MENU']),
}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('case',choices=CASES)
    args=parser.parse_args()
    ntsc,keys=CASES[args.case]
    command=[sys.executable,str(ROOT/'tools/run-ui.py'),'--hevc30','--seconds','20',
             '--hold-ms','150','--settle-ms','500','--name','hevc30-'+args.case]
    if ntsc:command.append('--ntsc')
    for key in keys:command+=['--key',key]
    return subprocess.run(command,cwd=ROOT).returncode


if __name__=='__main__':
    raise SystemExit(main())
