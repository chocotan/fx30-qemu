#!/usr/bin/env python3
"""Tests for the FX30 board/DTB preparation (no QEMU execution)."""
import sys
from pathlib import Path

import pytest

KIT = Path(__file__).resolve().parent
sys.path.insert(0, str(KIT))

import fx30_qemu


KEMCO = KIT / 'menu-root/seed-setting/kemco.txt'


def test_cmdline_carries_kemco_reservations_and_blacklist():
    if not KEMCO.is_file():
        pytest.skip('runtime not prepared')
    line = fx30_qemu.build_cmdline(KEMCO, 4096 * 1024)
    assert 'console=ttyAMA0' in line
    assert 'rdinit=/init' in line
    assert 'ramdisk_size=4096' in line
    assert 'memrsv=0x00001000@0x400000000' in line
    assert 'tmonitor.' not in line
    assert 'initcall_blacklist=' in line
    assert 'udif_init_udif_hwtimer' not in line
    without = fx30_qemu.build_cmdline(KEMCO, 4096 * 1024, timers=False)
    assert 'udif_init_udif_hwtimer' in without


def test_build_dtb_relocates_ddr_and_adds_iomaps(tmp_path):
    if not fx30_qemu.BASE_DTB.is_file() or not fx30_qemu.LIBFDT.is_file():
        pytest.skip('board DTB or libfdt missing')
    output = tmp_path / 'virt.dtb'
    cmdline = 'console=ttyAMA0 root=/dev/ram0'
    fx30_qemu.build_dtb(fx30_qemu.BASE_DTB, output, cmdline, 0x100000)
    data = output.read_bytes()
    assert len(data) > 0
    # Walk the flattened tree with the same libfdt the runtime uses.
    import ctypes
    import struct
    fdt = ctypes.CDLL(str(fx30_qemu.LIBFDT))
    fdt.fdt_getprop.restype = ctypes.c_void_p
    buffer = ctypes.create_string_buffer(data)
    assert fdt.fdt_check_header(buffer) == 0
    chosen = fdt.fdt_path_offset(buffer, b'/chosen')
    length = ctypes.c_int()
    pointer = fdt.fdt_getprop(buffer, chosen, b'bootargs', ctypes.byref(length))
    assert ctypes.string_at(pointer, length.value).rstrip(b'\0') == cmdline.encode()
    pointer = fdt.fdt_getprop(buffer, chosen, b'linux,initrd-start', ctypes.byref(length))
    assert int.from_bytes(ctypes.string_at(pointer, 8), 'big') == fx30_qemu.INITRD_ADDR
    for name in fx30_qemu.IOMAPS:
        assert fdt.fdt_path_offset(buffer, ('/' + name).encode()) >= 0
    memory = None
    node = fdt.fdt_next_node(buffer, -1, None)
    while node >= 0:
        pointer = fdt.fdt_getprop(buffer, node, b'device_type', ctypes.byref(length))
        if pointer and ctypes.string_at(pointer, length.value).rstrip(b'\0') == b'memory':
            memory = node
            break
        node = fdt.fdt_next_node(buffer, node, None)
    assert memory is not None
    pointer = fdt.fdt_getprop(buffer, memory, b'reg', ctypes.byref(length))
    base, size = struct.unpack('>QQ', ctypes.string_at(pointer, 16))
    assert base == 0x400000000
    assert size >= 0x100000000


def test_guest_requires_prepared_rootfs(tmp_path):
    with pytest.raises(SystemExit):
        fx30_qemu.Guest(tmp_path / 'run', tmp_path / 'missing.cpio')


def test_kemco_tokens_only_forwards_memrsv_by_default():
    if not KEMCO.is_file():
        pytest.skip('runtime not prepared')
    from pathlib import Path as _Path
    line = fx30_qemu.build_cmdline(KEMCO, 1024)
    assert 'cfg.uart=1' not in line
    assert 'mem=4G' not in line
    assert 'exception.stop=1' not in line
    included = fx30_qemu.build_cmdline(KEMCO, 1024, include=('cfg.uart=1',))
    assert 'cfg.uart=1' in included


def test_guest_releases_only_confirmed_initial_c3_gpio(tmp_path, monkeypatch):
    import shutil
    import types

    root = tmp_path / 'menu-root'
    (root / 'system').mkdir(parents=True)
    (root / 'seed-setting').mkdir()
    (root / 'system/vmlinux.bin').write_bytes(b'kernel')
    (root / 'seed-setting/kemco.txt').write_text('kemco\nmemrsv=0x1000@0x400000000\n')
    cpio = tmp_path / 'ui.cpio'
    cpio.write_bytes(b'cpio')
    qemu = tmp_path / 'qemu'
    qemu.write_bytes(b'not executed')
    monkeypatch.setattr(fx30_qemu, 'QEMU', qemu)
    monkeypatch.setattr(fx30_qemu, 'build_dtb', lambda base, output, *args, **kwargs: output)
    launched = []
    def capture(args, **kwargs):
        launched.append(args)
        return types.SimpleNamespace()
    monkeypatch.setattr(fx30_qemu.subprocess, 'Popen', capture)
    guest = fx30_qemu.Guest(tmp_path / 'run', cpio)
    try:
        devices = [launched[0][i + 1] for i, word in enumerate(launched[0][:-1]) if word == '-device']
        values = [device for device in devices if device.startswith('loader,') and ',data=' in device]
        assert values == ['loader,addr=0xf102e010,data=0x40000,data-len=4,data-be=off']
        assert int('40000', 16).bit_count() == 1
        assert any('cpu-num=0' in device for device in devices)
        assert launched[0][launched[0].index('-m') + 1] == str(fx30_qemu.RAM_MB)
    finally:
        guest._log.close()
        shutil.rmtree(guest._qmp_dir)
