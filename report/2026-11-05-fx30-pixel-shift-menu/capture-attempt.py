#!/usr/bin/env python3
"""One real isolated FX30 input attempt; no hardware ACKs or camera state writes."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import secrets
import struct
import sys
import time

REPO = Path(__file__).resolve().parents[2]
KIT = REPO / 'runtime/analysis'
sys.path.insert(0, str(KIT))
from fx30_qemu import Guest, ppm_to_png

EXTRA = 'fx30.run=1 memrsv=0x00020000@0x41d000000:uc fullsystem.sound-owner=1 memrsv=0x00500000@0x41e100000:uc memrsv=0x00160000@0x41c000000:uc fullsystem.pin-control-memory=1 memrsv=0x00002000@0x500000000:uc'
FAULTS = re.compile(r'Exception>|Kernel panic|kernel BUG at|BUG:|Segmentation fault')
INPUT = re.compile(r'FX30_INPUT_REQUEST raw=(0x[0-9a-f]+) status=([01]) result=(-?[0-9]+)')


def inputs(text, raw, down):
    return [int(result) for code, status, result in INPUT.findall(text)
            if int(code, 16) == raw and int(status) == down]


def still_mode(text):
    values = re.findall(rb'FX30_DRIVE_STATE[^\r\n]*general_shooting_mode=(\d+)', text)
    return int(values[-1]) if values else None


def parse_entries(data):
    entries = []
    for offset in range(0, len(data) - 31, 32):
        row = data[offset:offset+32]
        if row[0] == 0: break
        if row[0] == 0xe5 or row[11] == 0x0f or row[11] & 8: continue
        name = row[:8].decode('ascii', 'replace').rstrip()
        extension = row[8:11].decode('ascii', 'replace').rstrip()
        name += ('.' + extension) if extension else ''
        if name in ('.', '..'): continue
        entries.append({'name': name, 'directory': bool(row[11] & 16),
                        'cluster': struct.unpack_from('<H', row, 26)[0] |
                            (struct.unpack_from('<H', row, 20)[0] << 16),
                        'size': struct.unpack_from('<I', row, 28)[0]})
    return entries


def card_snapshot(vm, folder):
    """Read FAT directory bytes only, without mounting or flushing the live card."""
    cache, budget = {}, 0
    def read_at(offset, size):
        nonlocal budget
        first, end = offset // 512, (offset + size + 511) // 512
        key = (first, end)
        if key not in cache:
            budget += (end-first)*512
            if budget > 262144: raise RuntimeError('bounded directory-read budget exceeded')
            tag = 'FAT_' + secrets.token_hex(8)
            temporary = '/tmp/' + tag + '.bin'
            command = f"dd if=/image_mmca of={temporary} bs=512 skip={first} count={end-first} 2>/dev/null; echo {tag}_BEGIN; od -An -v -tx1 {temporary}; echo {tag}_END; /usr/bin/openssl dgst -sha256 {temporary}; rm -f {temporary}"
            out, rc = vm.run(command, timeout=30)
            text = out.decode(errors='replace').replace('\r', '')
            match = re.search(r'\n'+tag+r'_BEGIN\n(.*?)\n'+tag+r'_END\n', text, re.S)
            if rc or not match: raise RuntimeError('card read command incomplete')
            lines = [x.strip() for x in match[1].splitlines()
                     if re.fullmatch(r'(?:[0-9a-fA-F]{2}\s*){1,16}', x.strip())]
            raw = bytes.fromhex(' '.join(lines))
            if len(raw) != (end-first)*512: raise RuntimeError('interleaved or short card read')
            digests = re.findall(r'(?:SHA256|SHA2-256)\('+re.escape(temporary)+r'\)=\s*([0-9a-fA-F]{64})', text)
            if not digests or hashlib.sha256(raw).hexdigest() != digests[-1].lower():
                raise RuntimeError('card block SHA readback mismatch')
            cache[key] = raw
        return cache[key][offset-first*512:offset-first*512+size]
    boot = read_at(0, 512)
    if boot[510:512] != b'\x55\xaa': raise RuntimeError('card boot signature mismatch')
    sector = struct.unpack_from('<H', boot, 11)[0]
    spc, reserved, fats, roots = boot[13], struct.unpack_from('<H', boot, 14)[0], boot[16], struct.unpack_from('<H', boot, 17)[0]
    total = struct.unpack_from('<H', boot, 19)[0] or struct.unpack_from('<I', boot, 32)[0]
    spf = struct.unpack_from('<H', boot, 22)[0] or struct.unpack_from('<I', boot, 36)[0]
    if sector != 512 or not spc or not spf: raise RuntimeError('unsupported card BPB')
    root_start = reserved + fats*spf
    root_sectors = (roots*32 + sector-1)//sector
    data_start = root_start + root_sectors
    clusters = (total-data_start)//spc
    kind = 16 if 4085 <= clusters < 65525 else 32 if clusters >= 65525 else 12
    if kind not in (16, 32): raise RuntimeError('FAT12 not supported by this bounded snapshot')
    visited, files = set(), []
    def chain(cluster):
        result = bytearray(); seen = set()
        while 2 <= cluster < clusters+2:
            if cluster in seen or len(seen) >= 128: raise RuntimeError('invalid directory chain')
            seen.add(cluster)
            result.extend(read_at((data_start+(cluster-2)*spc)*sector, spc*sector))
            width = kind//8
            value = int.from_bytes(read_at(reserved*sector+cluster*width, width), 'little')
            cluster = value & (0x0fffffff if kind == 32 else 0xffff)
            if cluster >= (0x0ffffff8 if kind == 32 else 0xfff8): break
        return bytes(result)
    def walk(data, parent='', depth=0):
        if depth > 10 or len(files) > 512: raise RuntimeError('bounded directory traversal exceeded')
        for entry in parse_entries(data):
            path = parent + '/' + entry.pop('name')
            files.append({'path': path, **entry})
            if entry['directory'] and entry['cluster'] >= 2:
                if entry['cluster'] in visited: raise RuntimeError('repeated directory cluster')
                visited.add(entry['cluster']); walk(chain(entry['cluster']), path, depth+1)
    root = read_at(root_start*sector, root_sectors*sector) if kind == 16 else chain(struct.unpack_from('<I', boot, 44)[0])
    walk(root)
    result = {'fat': kind, 'directory_read_bytes': budget, 'entries': files,
              'snapshot_only_not_flush_barrier': True,
              'media': [x for x in files if not x['directory'] and x['path'].upper().endswith(('.JPG','.JPEG','.ARW','.HIF','.MP4','.MOV','.MTS'))]}
    folder.write_text(json.dumps(result, indent=2)+'\n')
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--name', default='pixel-shift-4shot-real-trigger')
    parser.add_argument('--boot-seconds', type=int, default=25)
    parser.add_argument('--self-check', action='store_true')
    args = parser.parse_args()
    if args.self_check:
        assert inputs('FX30_INPUT_REQUEST raw=0xa7 status=1 result=-22\n',0xa7,1)==[-22]
        assert still_mode(b'FX30_DRIVE_STATE general_shooting_mode=1\nFX30_DRIVE_STATE general_shooting_mode=0\n') == 0
        assert still_mode(b'FX30_DRIVE_STATE general=0\n') is None
        row=bytearray(64);row[:11]=b'DSC00001JPG';row[11]=32;struct.pack_into('<I',row,28,123)
        assert parse_entries(row)[0]['name']=='DSC00001.JPG'
        import tempfile
        disk=bytearray(5000*512)
        struct.pack_into('<H',disk,11,512);disk[13]=1;struct.pack_into('<H',disk,14,1)
        disk[16]=1;struct.pack_into('<H',disk,17,16);struct.pack_into('<H',disk,19,5000)
        struct.pack_into('<H',disk,22,17);disk[510:512]=b'\x55\xaa'
        disk[18*512:18*512+32]=row[:32]
        class FakeCard:
            corrupt=False
            def run(self,command,timeout):
                first=int(re.search(r'skip=(\d+)',command)[1]);count=int(re.search(r'count=(\d+)',command)[1])
                tag=re.search(r'echo (FAT_[0-9a-f]+)_BEGIN',command)[1]
                raw=bytes(disk[first*512:(first+count)*512]);shown=bytearray(raw)
                if self.corrupt:shown[0]^=1
                lines=[' '.join(f'{x:02x}' for x in shown[i:i+16]) for i in range(0,len(shown),16)]
                return ('\n'+tag+'_BEGIN\nOBS unrelated output\n'+'\n'.join(lines)+'\n'+tag+'_END\nSHA256(/tmp/'+tag+'.bin)= '+hashlib.sha256(raw).hexdigest()+'\n').encode(),0
        with tempfile.TemporaryDirectory() as directory:
            fake=FakeCard();snap=card_snapshot(fake,Path(directory)/'valid.json')
            assert snap['media'][0]['path']=='/DSC00001.JPG'
            fake.corrupt=True
            try:card_snapshot(fake,Path(directory)/'invalid.json')
            except RuntimeError as error:assert 'SHA' in str(error)
            else:raise AssertionError('corrupt card block accepted')
        print('PROBE_SELF_CHECK_OK');return
    assets=json.loads((KIT/'ui-assets.json').read_text());cpio=KIT/'ui.cpio'
    if not assets.get('appfw_pixel_shift',{}).get('enabled'):raise RuntimeError('requires the explicitly staged pixel-shift profile')
    if cpio.stat().st_size != assets['cpio']['size']:raise RuntimeError('CPIO size mismatch')
    with cpio.open('rb') as stream:
        if hashlib.file_digest(stream,'sha256').hexdigest()!=assets['cpio']['sha256']:raise RuntimeError('CPIO digest mismatch')
    run=KIT/'menu-runs'/(time.strftime('%Y%m%d-%H%M%S-')+args.name);run.mkdir(parents=True)
    (run/'ui-assets.json').write_text(json.dumps(assets,indent=2)+'\n')
    (run/'probe-source.py').write_bytes(Path(__file__).read_bytes())
    result={'run':str(run),'events':[],'capture_verified':False,'recording_verified':False,'pixel_shift_verified':False}
    print('RUN_DIRECTORY',run,flush=True)
    with Guest(run,cpio,smp=1,extra_cmdline=EXTRA) as vm:
        result['qemu_pid']=vm.proc.pid;vm.wait_ready(180)
        print('GUEST_READY',flush=True);time.sleep(args.boot_seconds)
        last_input=''
        def screenshot(name):
            vm.screendump(run/(name+'.ppm'));ppm_to_png(run/(name+'.ppm'),run/(name+'.png'))
        def log_inputs():
            out,rc=vm.run("grep -E 'FX30_INPUT_(REQUEST|CALLBACK_RETURNED|WORKER)' /tmp/im.log",timeout=15)
            return out.decode(errors='replace')
        def event(name,raw,down,hold=.4):
            nonlocal last_input
            previous=inputs(last_input,raw,down);offset=vm.console.stat().st_size
            command=f"echo '{raw:x} {down}' > /tmp/fx30-key.request.new; mv /tmp/fx30-key.request.new /tmp/fx30-key.request; sleep {hold}; tries=0; while test -e /tmp/fx30-key.request && test $tries -lt 50; do sleep 0.1; tries=$((tries+1)); done; test ! -e /tmp/fx30-key.request"
            out,rc=vm.run(command,timeout=15);last_input=log_inputs()
            current=inputs(last_input,raw,down)
            bridge=current[-1] if len(current)>len(previous) else None
            record={'name':name,'raw':hex(raw),'status':down,'mailbox_rc':rc,'bridge_result':bridge,'console_offset':offset}
            result['events'].append(record);(run/(name+'-input.log')).write_text(last_input)
            print('INPUT_EVENT',json.dumps(record),flush=True)
            if rc or bridge!=0:raise RuntimeError('original input bridge did not confirm callback: '+str(record))
            if FAULTS.search(vm.console.read_text(errors='replace')):raise RuntimeError('firmware/kernel fault; raw console retained')
        try:
            if FAULTS.search(vm.console.read_text(errors='replace')):raise RuntimeError('fault before capture input')
            screenshot('00-startup');last_input=log_inputs()
            out,rc=vm.run('LD_PRELOAD= /usr/bin/openssl dgst -sha256 /usr/lib/appFw.so',timeout=30)
            (run/'guest-appfw-sha256.log').write_bytes(out)
            expected=assets['appfw_pixel_shift']['output_sha256']
            if rc or expected.encode() not in out:raise RuntimeError('actual guest appFw SHA mismatch')
            result['guest_appfw_sha256']=expected
            native=['ENTER','MENU','MENU','EXPOSURE_MODE','UP','ENTER','MENU','LEFT','DOWN','RIGHT','LEFT','DOWN','DOWN','DOWN','DOWN','RIGHT','DOWN','DOWN','DOWN','ENTER','DOWN','ENTER','MENU']
            codes={'ENTER':0x1ac,'MENU':0x1ab,'LEFT':0x15,'RIGHT':0x1af,'DOWN':0x30,'UP':0x3,'EXPOSURE_MODE':0x71c7}
            for number,name in enumerate(native):
                event('menu-%02d-%s-down'%(number,name),codes[name],1,.15)
                event('menu-%02d-%s-up'%(number,name),codes[name],0,.15)
                time.sleep(.5)
                screenshot('menu-%02d-%s'%(number,name))
            out,rc=vm.run('P=$(pidof im.elf); /simulation/menu-readmem /proc/$P/mem 0x831ed44 4 appFw.so',timeout=15)
            (run/'selected-pixel-mode.log').write_bytes(out)
            rows=re.findall(rb'^[0-9a-f]{16}:((?: [0-9a-f]{2})+)\r?$',out,re.M)
            mode=bytes.fromhex(rows[-1].decode()) if rows else b''
            if rc or mode!=b'\x01\0\0\0':raise RuntimeError('natural menu did not select original mode1')
            result['original_pixel_shift_mode_before_shutter']=1
            out,rc=vm.run("grep -E 'FX30_DRIVE_STATE|FX30_STILL_REQUEST|FX30_EXPOSURE_MODE' /tmp/menu-load.log /tmp/im.log",timeout=15)
            (run/'before-state.log').write_bytes(out)
            result['original_general_mode_before_shutter']=still_mode(out)
            if still_mode(out) != 0:raise RuntimeError('original getter has not confirmed still mode')
            try:result['card_before']=card_snapshot(vm,run/'card-before.json')
            except Exception as error:result['card_before_error']=str(error)
            screenshot('04-before-shutter')
            event('half-down',0x1f1,1,.6);screenshot('05-half-pressed')
            event('full-down',0xa7,1,.8);screenshot('06-full-pressed')
            event('full-up',0xa7,0,.3);event('half-up',0x1f1,0,.3)
            time.sleep(8);screenshot('07-after-shutter')
            try:result['card_after']=card_snapshot(vm,run/'card-after.json')
            except Exception as error:result['card_after_error']=str(error)
            result['inputs_completed']=True
        except Exception as error:
            result['error']=str(error);print('ATTEMPT_ERROR',repr(error),flush=True)
        finally:
            try:
                out,rc=vm.run("echo CAPTURE_FINAL_DIAG; grep -E 'FX30_|assert|Assert|ASSERT|Exception|ERROR|Error|FAIL|4036|4038|4039|CAPTURE|Capture|MPR|ENCODE|FSYS' /tmp/im.log /tmp/menu-load.log; P=$(pidof im.elf); echo THREADS; for t in /proc/$P/task/*; do read N < $t/comm; read W < $t/wchan; echo $t $N $W; done; echo CARD; ls -l /image_mmca; echo DIAG_END",timeout=30)
                (run/'final-diag.log').write_bytes(out);result['diag_rc']=rc;screenshot('screen')
            except Exception as error:result['diag_error']=str(error)
            result['final_console_bytes']=vm.console.stat().st_size
            (run/'result.json').write_text(json.dumps(result,indent=2)+'\n')
    result['qmp_closed']=vm.proc.poll() is not None;result['qemu_returncode']=vm.proc.returncode
    (run/'result.json').write_text(json.dumps(result,indent=2)+'\n')
    print('ATTEMPT_RESULT',json.dumps(result),flush=True)
    return 1 if result.get('error') or result.get('diag_error') else 0


if __name__=='__main__':raise SystemExit(main())
