"""Compact ELF metadata and AArch64 DT_INIT execution, without camera access."""
import copy
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[2] / 'tools'
sys.path.insert(0, str(TOOLS))
import fx30_elf as elf


@pytest.fixture(scope='module')
def original(tmp_path_factory):
    compiler = shutil.which('aarch64-linux-gnu-gcc')
    if compiler is None:
        pytest.skip('AArch64 compiler unavailable')
    root = tmp_path_factory.mktemp('compact-elf')
    source = root / 'fixture.c'
    source.write_text('''
static long value = 17;
static long *volatile pointer = &value;
static long counter;
void original_init(void) { ++counter; }
__attribute__((constructor)) static void constructor(void) { ++counter; }
long get(void) { return *pointer + counter; }
''')
    path = root / 'fixture.so'
    subprocess.run([compiler, '-shared', '-fPIC', '-nostdlib', '-Wl,--hash-style=gnu,-init,original_init',
                    '-o', str(path), str(source)], check=True)
    symbols = subprocess.check_output(['aarch64-linux-gnu-nm', '-a', str(path)], text=True)
    counter = int(next(line.split()[0] for line in symbols.splitlines()
                       if line.split()[-1:] == ['counter']), 16)
    return path.read_bytes(), counter


def build(original, count=2):
    chunks = [elf.Chunk('data', struct.pack('<QQQ', 23, 0, 0), 'RW')]
    relatives = [elf.Relative('data', 8, elf.Ref('data')),
                 elf.Relative('data', 16, elf.Ref('data', 8))][:count]
    return elf.extend(original, chunks, relatives, initialize_relatives=True)


def test_original_rela_and_mappings_are_reused(original):
    source, _ = original
    candidate, layout = build(source)
    old, new = elf.Elf(source), elf.Elf(candidate)
    assert new.loads[:len(old.loads)] == old.loads
    assert new.rela_bytes == old.rela_bytes
    assert (new.rela_va, new.rela_off, new.rela_size, new.relative_count) == (
        old.rela_va, old.rela_off, old.rela_size, old.relative_count)
    assert {r['reason'] for r in layout['original_metadata_whitelist']} == {
        'e_phoff', 'e_phnum', 'dynamic:0xc'}
    assert layout['chunks'][elf.INIT_FIXUPS]['size'] == 16
    assert len(candidate) - len(source) < 256 * 1024
    pointers = elf.relative_targets(new, layout)
    data = layout['chunks']['data']['va']
    assert pointers[data + 8] == data and pointers[data + 16] == data + 8


@pytest.mark.parametrize('chunk', [elf.INIT_CODE, elf.INIT_FIXUPS])
def test_initializer_corruption_is_rejected_even_with_updated_hashes(original, chunk):
    source, _ = original
    candidate, layout = build(source)
    layout = copy.deepcopy(layout)
    changed = bytearray(candidate)
    position = layout['chunks'][chunk]
    changed[position['offset']] ^= 1
    position['sha256'] = elf.sha256(changed[position['offset']:position['offset'] + position['size']])
    layout['output_sha256'] = elf.sha256(changed)
    with pytest.raises(ValueError, match='initializer'):
        elf.verify_extension(source, bytes(changed), layout)


def test_initializer_rejects_missing_source_init_and_duplicate_slot(original):
    source, _ = original
    old = elf.Elf(source)
    missing = bytearray(source)
    struct.pack_into('<Q', missing, old.tags[elf.DT_INIT][0] + 8, 0)
    with pytest.raises(ValueError, match='original A64 DT_INIT'):
        build(bytes(missing))
    with pytest.raises(ValueError, match='overlapping'):
        elf.extend(source, [elf.Chunk('data', bytes(8), 'RW')],
                   [elf.Relative('data', 0, 0), elf.Relative('data', 0, 0)],
                   initialize_relatives=True)


@pytest.mark.parametrize('bias', [0, 0x123450000, 0x7F528CC000])
@pytest.mark.parametrize('count', [0, 2])
def test_real_initializer_preserves_abi_and_runs_original_init(original, bias, count):
    unicorn = pytest.importorskip('unicorn')
    from unicorn import arm64_const as regs
    source, counter = original
    candidate, layout = build(source, count)
    new = elf.Elf(candidate)
    uc = unicorn.Uc(unicorn.UC_ARCH_ARM64, unicorn.UC_MODE_ARM)
    size = elf.align(max(h[3] + h[6] for h in new.loads), 4096)
    uc.mem_map(bias, size)
    for load in new.loads:
        uc.mem_write(bias + load[3], candidate[load[2]:load[2] + load[5]])
    for slot, kind, target in elf.RELA.iter_unpack(new.rela_bytes):
        assert kind == new.relative_type, 'fixture must have symbol-free relocations only'
        uc.mem_write(bias + slot, struct.pack('<Q', bias + target))
    for load in new.loads:
        flags = ((unicorn.UC_PROT_READ if load[1] & 4 else 0) |
                 (unicorn.UC_PROT_WRITE if load[1] & 2 else 0) |
                 (unicorn.UC_PROT_EXEC if load[1] & 1 else 0))
        start = load[3] & -4096
        uc.mem_protect(bias + start, elf.align(load[3] + load[6], 4096) - start, flags)
    stack, stop = 0x20000000, 0x30000000
    uc.mem_map(stack, 4096)
    uc.mem_map(stop, 4096, unicorn.UC_PROT_READ | unicorn.UC_PROT_EXEC)
    saved = {getattr(regs, 'UC_ARM64_REG_X' + str(i)): 0x12340000 + i
             for i in [*range(9), *range(19, 30)]}
    old_init = bias + layout['initializer']['original_init_va']
    targets = {bias + r['va']: bias + r['target_va'] for r in layout['relative_relocations']}
    phase, writes, original_calls = ['shim'], [], []

    def instruction(cpu, address, size, _):
        if address == old_init:
            assert all(cpu.reg_read(reg) == value for reg, value in saved.items())
            assert cpu.reg_read(regs.UC_ARM64_REG_SP) == stack + 4096
            assert cpu.reg_read(regs.UC_ARM64_REG_LR) == stop
            assert all(struct.unpack('<Q', cpu.mem_read(slot, 8))[0] == target
                       for slot, target in targets.items())
            phase[0] = 'original'
            original_calls.append(address)
        if address == stop:
            cpu.emu_stop()

    def write(cpu, access, address, size, value, _):
        if phase[0] == 'shim':
            assert size == 8 and targets.get(address) == value
            writes.append(address)

    uc.hook_add(unicorn.UC_HOOK_CODE, instruction)
    uc.hook_add(unicorn.UC_HOOK_MEM_WRITE, write)
    for _ in range(2):
        phase[0] = 'shim'
        for register, value in saved.items():
            uc.reg_write(register, value)
        uc.reg_write(regs.UC_ARM64_REG_SP, stack + 4096)
        uc.reg_write(regs.UC_ARM64_REG_LR, stop)
        uc.emu_start(bias + new.tags[elf.DT_INIT][1], stop + 4, count=10000)
    assert len(original_calls) == 2
    assert sorted(writes) == sorted(list(targets) * 2)
    assert struct.unpack('<Q', uc.mem_read(bias + counter, 8))[0] == 2
