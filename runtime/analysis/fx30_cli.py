#!/usr/bin/env python3
"""Command line entry point for the FX30 QEMU runtime."""
import argparse
import json
import shutil
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True
KIT = Path(__file__).resolve().parent
ROOT = KIT.parent.parent
sys.path.insert(0, str(KIT))

import fx30_import
import fx30_qemu
import fx30_session


def default_bodydata():
    for candidate in (ROOT / 'incoming/bodydata/BODYDATA.DAT',
                      ROOT / 'BODYDATA.DAT', Path.cwd() / 'BODYDATA.DAT'):
        if candidate.is_file():
            return candidate
    return None


def need_prepared():
    rootfs = fx30_import.ANALYSIS / 'menu-root'
    cpio = fx30_import.ANALYSIS / 'menu-root.cpio'
    if not (rootfs / 'init').is_file() or not cpio.is_file():
        raise SystemExit('runtime not prepared; run: ./start.sh prepare --bodydata <BODYDATA.DAT>')
    return rootfs, cpio


def cmd_prepare(args):
    bodydata = args.bodydata or default_bodydata()
    if bodydata is None:
        raise SystemExit('BODYDATA.DAT not found; pass --bodydata')
    if args.check:
        return fx30_import.main.__globals__['read_package']
    manifest = fx30_import.prepare(Path(bodydata), fx30_import.ANALYSIS / 'native-assets.json')
    return manifest


def cmd_shell(args):
    rootfs, cpio = need_prepared()
    run_dir = fx30_import.ANALYSIS / 'menu-runs' / time.strftime('shell-%Y%m%d-%H%M%S')
    extra = args.extra_cmdline or ''
    if getattr(args, 'autostart', False):
        extra = (extra + ' fx30.run=1').strip()
    if getattr(args, 'tap', False):
        extra = (extra + ' fx30.tap=1').strip()
    display = args.display or ('gtk,gl=off' if args.window else 'none')
    with fx30_qemu.Guest(run_dir, cpio, smp=args.smp, extra_cmdline=extra, display=display,
                         kemco_include=[x for x in (args.kemco_include or '').split(',') if x]) as guest:
        guest.wait_ready(timeout=args.timeout)
        print('GUEST_READY ' + str(run_dir), flush=True)
        for command in args.command:
            output, rc = guest.run(command, timeout=args.timeout)
            sys.stdout.write(output.decode('utf-8', 'replace'))
            sys.stdout.flush()
            print('[rc=%d]' % rc, flush=True)


def take_screenshot(guest, run_dir, target):
    ppm = Path(run_dir) / 'screen.ppm'
    guest.screendump(ppm)
    png = fx30_qemu.ppm_to_png(ppm, target)
    print('SCREENSHOT %s (%d bytes PPM)' % (png, ppm.stat().st_size))
    return png


def cmd_app(args):
    rootfs, cpio = need_prepared()
    stamp = time.strftime('app-%Y%m%d-%H%M%S')
    run_dir = fx30_import.ANALYSIS / 'menu-runs' / stamp
    run_dir.mkdir(parents=True, exist_ok=True)
    result = {'run_dir': str(run_dir), 'profile': 'device-modules', 'modules': [], 'app': {},
              'bootin': {'target': args.target, 'dmode': args.dmode}}
    extra = args.extra_cmdline or ''
    if getattr(args, 'autostart', False):
        extra = (extra + ' fx30.run=1').strip()
    if getattr(args, 'tap', False):
        extra = (extra + ' fx30.tap=1').strip()
    display = args.display or ('gtk,gl=off' if args.window else 'none')
    with fx30_qemu.Guest(run_dir, cpio, smp=args.smp, extra_cmdline=extra, display=display,
                         kemco_include=[x for x in (args.kemco_include or '').split(',') if x]) as guest:
        guest.wait_ready(timeout=args.timeout)
        commands = [] if args.autostart else fx30_session.setup_commands(include_missing=args.try_missing)
        for command in commands:
            output, rc = guest.run(command, timeout=args.timeout)
            name = command.split()[1] if len(command.split()) > 1 else command
            result['modules'].append({'command': command, 'rc': rc})
            if rc:
                sys.stdout.write(output.decode('utf-8', 'replace'))
        if args.autostart:
            stream = fx30_session.watch(guest, seconds=args.seconds)
        else:
            stream = fx30_session.run_app(guest, seconds=args.seconds,
                                          command=fx30_session.app_command(args.target, args.dmode, args.tap))
        shot = None
        if args.screenshot or args.window:
            target = Path(args.screenshot) if args.screenshot else run_dir / 'screen.png'
            shot = take_screenshot(guest, run_dir, target)
        facts = fx30_session.evidence(stream)
        if shot:
            facts['screenshot'] = str(shot)
        result['app'] = facts
        result['console_sha256'] = fx30_qemu.sha256_file(run_dir / 'console.log')
        fx30_session.write_evidence(run_dir / 'evidence.json', facts, {'run': result})
    print(json.dumps({k: result['app'][k] for k in
                      ('has_grm_area', 'has_uipc_warning', 'has_liro_symbol_error',
                       'has_crash_dump', 'has_abort_or_fault', 'bytes')}, indent=2))
    print('EVIDENCE ' + str(run_dir / 'evidence.json'))


def cmd_status(args):
    manifest = fx30_import.ANALYSIS / 'native-assets.json'
    if not manifest.is_file():
        raise SystemExit('not prepared yet')
    data = json.loads(manifest.read_text())
    print('model=%s version=%s package_sha256=%s' %
          (data['model'], data['version'], data['package_sha256']))
    print('libimdb_sha256=%s' % data['libimdb_sha256'])
    print('removed_libs=%s' % ', '.join(data['removed_libs']))
    print('cpio=%s bytes=%d sha256=%s' % (data['cpio']['path'], data['cpio']['size'],
                                          data['cpio']['sha256']))


def main():
    parser = argparse.ArgumentParser(description='ILME-FX30 offline QEMU runtime')
    sub = parser.add_subparsers(dest='command', required=True)

    p = sub.add_parser('prepare', help='import the official BODYDATA package')
    p.add_argument('--bodydata', type=Path)
    p.add_argument('--check', action='store_true', help='only verify the package identity')
    p.set_defaults(func=cmd_prepare)

    p = sub.add_parser('shell', help='boot the guest and run shell commands')
    p.add_argument('--command', action='append', default=[])
    p.add_argument('--smp', type=int, default=1)
    p.add_argument('--timeout', type=int, default=300)
    p.set_defaults(func=cmd_shell)

    p = sub.add_parser('app', help='load the camera modules and start bootin.elf')
    p.add_argument('--seconds', type=int, default=45)
    # Two vCPU is the only profile where the firmware reaches its UI engine, and the
    # serial port cannot be used as a shell there, so init runs the bring-up itself.
    p.add_argument('--smp', type=int, default=2)
    p.add_argument('--timeout', type=int, default=300)
    p.add_argument('--try-missing', action='store_true', help='also probe omitted modules')
    p.add_argument('--target', default='qemu', help='bootin.elf target name (default: qemu)')
    p.add_argument('--dmode', type=int, default=3, help='bootin.elf dmode (default: 3)')
    p.add_argument('--tap', action='store_true', help='preload the guest IPC tap (observation only)')
    p.add_argument('--autostart', dest='autostart', action='store_true', default=True,
                   help='let guest init run the bring-up (default; required with --smp 2)')
    p.add_argument('--no-autostart', dest='autostart', action='store_false',
                   help='drive the bring-up over the serial shell instead (single vCPU)')
    p.add_argument('--window', action='store_true', help='open the native QEMU window (GTK)')
    p.add_argument('--display', default='', help='override the QEMU display backend')
    p.add_argument('--screenshot', default='', help='save a PNG frame of the LCD (implies no window)')
    p.add_argument('--extra-cmdline', default='', help='additional guest kernel parameters')
    p.add_argument('--kemco-include', default='', help='comma-separated kemco parameter prefixes to forward')
    p.set_defaults(func=cmd_app)

    p = sub.add_parser('status', help='show the imported runtime identity')
    p.set_defaults(func=cmd_status)

    args = parser.parse_args()
    args.func(args)


if __name__ == '__main__':
    main()
