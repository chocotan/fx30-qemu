#!/usr/bin/env python3
"""Tests for the guest bring-up profile and evidence classification."""
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parent
sys.path.insert(0, str(KIT))

import fx30_session


def test_module_order_matches_camera_initrc_prefix():
    names = [Path(path).stem for path, _, _ in fx30_session.MODULES]
    assert names[:4] == ['devno', 'dma330', 'osal_utm', 'osal_uipc']
    assert names.index('ldec') < names.index('backup') < names.index('dmm')
    # Every module has a documented reason.
    assert all(reason for _, _, reason in fx30_session.MODULES)


def test_hardware_only_modules_are_documented_not_silently_dropped():
    for name in ('/usr/kmod/usb_buspwr.ko', '/usr/kmod/usb_current.ko',
                 '/usr/kmod/pciedma.ko', '/kmod/emmc.ko'):
        assert name in fx30_session.OMITTED
        behaviour, need = fx30_session.OMITTED[name]
        assert behaviour and need


def test_setup_commands_echo_module_result():
    commands = fx30_session.setup_commands()
    assert commands[0].startswith('insmod /kmod/devno.ko')
    assert all('MOD_OK' in command for command in commands[:len(fx30_session.MODULES)])
    assert any('/dev/uipc' in command for command in commands)


def test_evidence_flags_known_failure_markers():
    text = (b'FixedAreaTop  : 10268000\n'
            b'liro: Unknown symbol pciatu_map (err 0)\n'
            b'[K]**UIPC ERROR** osal_snd_msg: No snd_msg registered.\n'
            b'Abort (PC=0x1234)\n')
    facts = fx30_session.evidence(text)
    assert facts['has_grm_area'] is True
    assert facts['has_liro_symbol_error'] is True
    assert facts['has_uipc_warning'] is True
    assert facts['has_abort_or_fault'] is True
    assert facts['has_crash_dump'] is False
    assert facts['has_create_screen'] is False


def test_evidence_does_not_invent_success():
    facts = fx30_session.evidence(b'hello\n')
    assert facts['has_create_screen'] is False
    assert facts['has_grm_area'] is False


def test_app_command_tap_preloads_without_changing_target():
    plain = fx30_session.app_command('qemu', 3)
    tapped = fx30_session.app_command('qemu', 3, tap=True)
    assert plain.startswith('/usr/bin/bootin.elf')
    assert tapped.startswith('LD_PRELOAD=')
    assert fx30_session.TAP_PATH in tapped
    assert "'target=qemu '" in tapped and ' dmode=3 ' in tapped
