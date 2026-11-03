"""Static ELF/readback and finite callback checks; never execute firmware or a VM."""
import itertools
import os
from pathlib import Path
import struct
import unittest
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))

import fx30_hevc_quality as quality
from fx30_elf import Elf, Ref, extend
from fx30_elf_edits import apply_existing


class CallbackMachine:
    """Evaluate only the emitted arithmetic/stack/branch subset with model call stubs."""

    EXIT = 0xFFFF0000
    SP = 0x7000000000
    STATE = 0x5000000000

    def __init__(self, blocks, *, mode=1, file_format=6, rate=2, declared_rate=4,
                 quality_value=14, inhibition=0, usb_streaming=1, recording_to_media=0):
        self.blocks = blocks
        self.usb_streaming, self.recording_to_media = usb_streaming, recording_to_media
        self.mode, self.file_format = mode, file_format
        self.rate, self.declared_rate = rate, declared_rate
        self.quality_value, self.inhibition = quality_value, inhibition
        self.regs = [0x60000000 + i for i in range(31)]
        self.regs[30] = self.EXIT
        self.sp, self.memory, self.locks = self.SP, {}, []
        self.zero, self.carry = False, False
        self.calls = []

    def reg(self, n, *, sp=False):
        return (self.sp if sp else 0) if n == 31 else self.regs[n]

    def setreg(self, n, value, *, sp=False, width=64):
        value &= (1 << width) - 1
        if n == 31:
            if sp:
                self.sp = value
        else:
            self.regs[n] = value

    def load(self, at, size):
        return sum(self.memory.get(at+i, 0) << (8*i) for i in range(size))

    def store(self, at, size, value):
        for i in range(size):
            self.memory[at+i] = (value >> (8*i)) & 255

    @staticmethod
    def signed(n, bits):
        return n - (1 << bits) if n & (1 << (bits-1)) else n

    def external(self, target):
        self.calls.append(target)
        if target == quality.LOCK:
            self.locks.append(self.regs[0])
        elif target == quality.UNLOCK:
            assert self.locks and self.locks.pop() == self.regs[0], "unbalanced original lock"
        else:
            assert self.locks, "model getter called without original lock"
            if target == quality.DECL_GETTER:
                self.store(self.STATE, 4, self.mode)
                self.regs[0] = self.STATE
            elif target in (0x29498DC, 0x2935E40):
                self.store(self.STATE, 4, self.usb_streaming if target == 0x29498DC else self.recording_to_media)
                self.regs[0] = self.STATE
            elif target == quality.FORMAT_GETTER:
                self.regs[0] = self.file_format
            elif target == quality.EFFECTIVE_RATE:
                self.regs[0] = self.declared_rate if self.rate == 8 else self.rate
            elif target == 0x2934B1C:
                self.regs[0] = self.STATE
                self.store(self.STATE + 0x17, 1, self.inhibition)
                self.store(self.STATE + 0x19, 1, 0xE7)  # Catch accidentally reading old model16.
            elif target == 0x2934B08:
                self.store(self.STATE, 4, self.quality_value)
                self.regs[0] = self.STATE
            else:
                raise AssertionError(f"unexpected external call {target:#x}")
        self.zero, self.carry = False, False  # External calls do not preserve NZCV.

    def run(self, pc):
        for _ in range(500):
            if pc == self.EXIT:
                assert self.sp == self.SP and not self.locks, "stack/lock leak"
                return self.regs[0]
            block = next(((a, b) for a, b in self.blocks if a <= pc < a + len(b)), None)
            assert block is not None and pc % 4 == 0, f"unsupported PC {pc:#x}"
            start, data = block
            word, = struct.unpack_from("<I", data, pc-start)
            following = pc + 4
            if word & 0xFC000000 in (0x14000000, 0x94000000):
                target = pc + self.signed(word & 0x3FFFFFF, 26) * 4
                if word & 0x80000000:
                    self.regs[30] = following
                    if any(a <= target < a + len(b) for a, b in self.blocks):
                        following = target
                    else:
                        self.external(target)
                else:
                    following = target
            elif word & 0xFFFFFC1F == 0xD63F0000:
                target = self.reg((word >> 5) & 31)
                self.regs[30] = following
                if any(a <= target < a + len(b) for a, b in self.blocks):
                    following = target
                else:
                    self.external(target)
            elif word & 0x9F000000 == 0x90000000:
                immediate = (((word >> 5) & 0x7FFFF) << 2) | ((word >> 29) & 3)
                self.setreg(word & 31, (pc & ~4095) + (self.signed(immediate, 21) << 12))
            elif word & 0x7E000000 == 0x34000000:
                value = self.reg(word & 31) & (0xFFFFFFFFFFFFFFFF if word >> 31 else 0xFFFFFFFF)
                if (value != 0) == bool(word & 0x01000000):
                    following = pc + self.signed((word >> 5) & 0x7FFFF, 19) * 4
            elif word & 0xFF000010 == 0x54000000:
                assert word & 15 in (0, 1, 8)
                condition = {0: self.zero, 1: not self.zero, 8: self.carry and not self.zero}[word & 15]
                if condition:
                    following = pc + self.signed((word >> 5) & 0x7FFFF, 19) * 4
            elif word & 0x9F000000 == 0x10000000:
                immediate = (((word >> 5) & 0x7FFFF) << 2) | ((word >> 29) & 3)
                self.setreg(word & 31, pc + self.signed(immediate, 21))
            elif word == 0x38604820:  # Original ENTER: ldrb w0,[x1,w0,uxtw].
                self.setreg(0, self.load(self.regs[1] + (self.regs[0] & 0xFFFFFFFF), 1), width=32)
            elif word == 0x38604840:  # Original file-format switch uses x2.
                self.setreg(0, self.load(self.regs[2] + (self.regs[0] & 0xFFFFFFFF), 1), width=32)
            elif word in (0x8B208820, 0x8B208840):
                base = 1 if word == 0x8B208820 else 2
                self.setreg(0, self.regs[base] + self.signed(self.regs[0] & 255, 8) * 4)
            elif word & 0xFFFFFC1F == 0xD61F0000:
                following = self.reg((word >> 5) & 31)
            elif word & 0xFFFFFC1F == 0xD65F0000:
                following = self.reg((word >> 5) & 31)
            elif word & 0x3A000000 == 0x28000000:
                assert word >> 31 == 1
                mode = (word >> 23) & 3
                first, second, base = word & 31, (word >> 10) & 31, (word >> 5) & 31
                offset = self.signed((word >> 15) & 127, 7) * 8
                at = self.reg(base, sp=True) + (offset if mode != 1 else 0)
                if word & (1 << 22):
                    self.setreg(first, self.load(at, 8))
                    self.setreg(second, self.load(at+8, 8))
                else:
                    self.store(at, 8, self.reg(first))
                    self.store(at+8, 8, self.reg(second))
                if mode in (1, 3):
                    self.setreg(base, self.reg(base, sp=True) + offset, sp=True)
            elif word & 0xFFE0FC1F == 0x6B00001F:
                left = self.reg((word >> 5) & 31) & 0xFFFFFFFF
                right = self.reg((word >> 16) & 31) & 0xFFFFFFFF
                self.zero, self.carry = left == right, left >= right
            elif word & 0xFFC0001F == 0x7100001F:
                value = self.reg((word >> 5) & 31) & 0xFFFFFFFF
                immediate = (word >> 10) & 4095
                self.zero, self.carry = value == immediate, value >= immediate
            elif word & 0xFFC00000 == 0x91000000:
                self.setreg(word & 31, self.reg((word >> 5) & 31, sp=True) +
                            ((word >> 10) & 4095), sp=True)
            elif word & 0xFFC00000 == 0x51000000:
                self.setreg(word & 31, self.reg((word >> 5) & 31) -
                            ((word >> 10) & 4095), width=32)
            elif word & 0xFFE0FFE0 in (0xAA0003E0, 0x2A0003E0):
                self.setreg(word & 31, self.reg((word >> 16) & 31),
                            width=64 if word >> 31 else 32)
            elif word & 0xFFE00000 == 0x52800000:
                self.setreg(word & 31, (word >> 5) & 0xFFFF, width=32)
            elif word & ~31 in (0x1A9F17E0, 0x1A9F87E0):
                result = self.zero if word & ~31 == 0x1A9F17E0 else (not self.carry or self.zero)
                self.setreg(word & 31, int(result), width=32)
            elif word & 0xFFC00000 in (0xB9000000, 0xB9400000, 0x39400000, 0xF9000000, 0xF9400000):
                byte = word & 0xFFC00000 == 0x39400000
                size = 1 if byte else (8 if word >> 30 == 3 else 4)
                at = self.reg((word >> 5) & 31, sp=True) + ((word >> 10) & 4095) * size
                if word & 0x00400000:
                    self.setreg(word & 31, self.load(at, size), width=64 if size == 8 else 32)
                else:
                    self.store(at, size, self.reg(word & 31))
            elif word != 0xD503201F:
                raise AssertionError(f"unsupported instruction {word:08x} at {pc:#x}")
            pc = following
        raise AssertionError("callback exceeded finite instruction bound")


class QualityComponentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        default = Path(__file__).resolve().parents[4] / "scratch/fx30-qemu-work/usr/lib/appFw.so"
        source = Path(os.environ.get("FX30_APPFW", default))
        if not source.is_file():
            raise unittest.SkipTest("set FX30_APPFW to the pinned private appFw.so")
        cls.original = source.read_bytes()
        cls.chunks, cls.relatives = quality.prepare(cls.original)
        stored, cls.layout = extend(cls.original, cls.chunks, cls.relatives)
        edits, retargets = quality.connect(cls.original, cls.layout)
        cls.candidate, cls.edits = apply_existing(cls.original, stored, cls.layout, edits, retargets)
        cls.base = cls.layout["chunks"][quality.CODE_CHUNK]["va"]
        cls.old = Elf(cls.original)
        cls.code = quality._code(cls.old, cls.base)

    def machine(self, **state):
        return CallbackMachine([(self.base, self.code)], **state)

    def test_exact_rows_relocations_and_public_registry_contract(self):
        report = quality.verify(self.original, self.candidate, self.layout)
        self.assertEqual(report["status"], "PASS")
        self.assertEqual(len(quality.EXTRA_REGISTRY), 7)
        self.assertEqual({k for k, _, _ in quality.EXTRA_REGISTRY},
                         {0x104A, *range(0xAE, 0xB4)})
        self.assertTrue(all(owner == 0x2A and isinstance(ref, Ref)
                            for _, owner, ref in quality.EXTRA_REGISTRY))
        self.assertEqual([len(c.data) for c in self.chunks], [7 * 0x98, quality.CODE_SIZE])
        self.assertEqual(len(self.relatives), 14)

    def test_new_rate_gate_is_movie_hs_only_with_original_fallback(self):
        for mode, file_format, raw, declared in itertools.product(
                (0, 1, 2, 3, 0xFFFFFFFF), (0, 6, 7, 12),
                (*range(10), 0xFFFFFFFF), (2, 3, 4, 8)):
            state = dict(mode=mode, file_format=file_format, rate=raw, declared_rate=declared)
            effective = declared if raw == 8 else raw
            expected = mode == 1 and file_format == 6 and effective in (2, 3)
            machine = self.machine(**state)
            saved = machine.regs[19:30]
            self.assertEqual(machine.run(self.base + quality.NEW_RATE), int(expected), state)
            self.assertEqual(machine.regs[19:30], saved, state)
            old_visible = self.machine(**state)
            self.assertEqual(old_visible.run(self.base + quality.OLD_VISIBLE), int(not expected), state)
            gate = self.machine(**state)
            gate.regs[0] = effective
            gate.run(self.base + quality.GATE)
            self.assertEqual(gate.zero, expected or effective == 4, state)
            self.assertEqual(gate.regs[0], effective, state)

    def test_original_enter_selector_routes_only_new_hs_rates_to_parent2a(self):
        class SelectorMachine(CallbackMachine):
            def external(self, target):
                self.calls.append(target)
                if target == quality.FORMAT_GETTER:
                    self.regs[0] = self.file_format
                elif target == quality.EFFECTIVE_RATE:
                    self.regs[0] = self.rate
                else:
                    raise AssertionError(f'unexpected original virtual accessor {target:#x}')
                self.zero, self.carry = False, False

        start, size = 0x1DC0914, 0x274
        new = Elf(self.candidate)
        for raw in (*range(10), 0x80000000, 0xFFFFFFFF):
            results = []
            for source, elf in ((self.original, self.old), (self.candidate, new)):
                at = elf.file_offset(start, size)
                machine = SelectorMachine([(start, source[at:at+size])], rate=raw)
                obj, vtable = machine.STATE + 0x1000, machine.STATE + 0x2000
                machine.regs[0] = obj
                machine.store(obj, 8, vtable)
                machine.store(vtable + 0x4D8, 8, quality.FORMAT_GETTER)
                machine.store(vtable + 0x4E8, 8, quality.EFFECTIVE_RATE)
                for table, length in ((0x3086A18, 8), (quality.ENTER_TABLE, 7)):
                    offset = elf.file_offset(table, length)
                    for index, byte in enumerate(source[offset:offset+length]):
                        machine.store(table + index, 1, byte)
                saved = machine.regs[19:30]
                results.append(machine.run(start))
                self.assertEqual(machine.regs[19:30], saved)
            before = {0: 0x29, 1: 0x29, 4: 0x2A, 5: 0x2B, 6: 0x2B}.get(raw, 0x4BA)
            after = 0x2A if raw in (2, 3) else before
            self.assertEqual(results, [before, after], raw)

    def test_declared_file_format_mode_metadata_is_not_an_inferred_exposure_mode(self):
        self.assertEqual(struct.unpack_from('<II', self.original, 0x31BC310), (0, 0x134A))
        self.assertEqual(list(struct.iter_unpack('<II', self.original[0x31B2BF0:0x31B2C08])),
                         [(0, 0xEE2), (1, 0xEE3), (2, 0xEE4)])
        self.assertEqual(quality._read(self.old, 0x40B6290, 16),
                         struct.pack('<QQ', 0x134A, 0x40F5DB8))
        self.assertEqual(quality._read(self.old, 0x40F5DB8, 16),
                         struct.pack('<QQ', 0x875BE04, 3))

    def test_original_parent_gate_preserves_flags_registers_and_nested_lock_cleanup(self):
        new = Elf(self.candidate)
        start, size = 0x1DE4FE4, 0xF0
        at = new.file_offset(start, size)
        blocks = [(self.base, self.code), (start, self.candidate[at:at+size])]
        for mode, rate, (usb, recording) in itertools.product(
                (0, 1, 2), (2, 3, 4), ((0, 1), (1, 0))):
            machine = CallbackMachine(blocks, mode=mode, rate=rate,
                                      usb_streaming=usb, recording_to_media=recording)
            saved = machine.regs[19:30]
            self.assertEqual(machine.run(start), int(rate == 4 or mode == 1),
                             (mode, rate, usb, recording))
            self.assertEqual(machine.regs[19:30], saved)
            original = CallbackMachine([(start, self.original[start:start+size])],
                                       mode=mode, rate=rate, usb_streaming=usb,
                                       recording_to_media=recording)
            self.assertEqual(original.run(start), int(rate == 4),
                             (mode, rate, usb, recording))

    def test_both_confirmation_callbacks_add_14_only_for_new_movie_rates(self):
        for mode, rate, value in itertools.product((0, 1, 2), (0, 2, 3, 4, 5, 8, 0xFFFFFFFF),
                                                 (*range(32), 0xFFFFFFFF)):
            for offset, register in ((quality.FRAME_CONFIRM, 19), (quality.FORMAT_CONFIRM, 20)):
                machine = self.machine(mode=mode, rate=rate)
                machine.regs[register] = value
                saved = machine.regs[19:30]
                machine.run(self.base + offset)
                expected = value == 16 or (value == 14 and mode == 1 and rate in (2, 3))
                self.assertEqual(machine.zero, expected, (mode, rate, value, offset))
                self.assertEqual(machine.regs[19:30], saved)

    def test_all_seven_rows_keep_only_four_new_qualities_including_invalid_state(self):
        new = Elf(self.candidate)
        rows = self.layout["chunks"][quality.ROWS_CHUNK]["va"]
        blocks = [(self.base, self.code)] + [
            (a, self.original[a:a+n]) for a, n in ((0x1DE7674, 0x40), (0x1E34708, 8))]
        for mode, raw, current in itertools.product((0, 1, 2), (2, 3, 4, 8), (14, 17, 30)):
            visible = set()
            for index, model in enumerate(quality.MODELS):
                at = new.file_offset(rows + index * quality.STRIDE + 0x38, 8)
                callback, = struct.unpack_from("<Q", self.candidate, at)
                machine = CallbackMachine(blocks, mode=mode, rate=raw, declared_rate=2,
                                          quality_value=current)
                if machine.run(callback):
                    visible.add(model)
            expected = ({14, 17, 24, 27} if mode == 1 and raw in (2, 3, 8) else
                        {16, 17, 23, 24, 27} | ({30} if current == 30 else set()))
            self.assertEqual(visible, expected, (mode, raw, current))

    def test_original_frame_screen_consumes_new_flags(self):
        new = Elf(self.candidate)
        start, size = 0x1E55C84, 0x4C
        at = new.file_offset(start, size)
        for mode, rate, value in itertools.product((0, 1, 2), (2, 3, 4), (14, 16, 17, 23, 24, 27)):
            machine = CallbackMachine([(self.base, self.code), (start, self.candidate[at:at+size])],
                                      mode=mode, rate=rate, quality_value=value)
            saved = machine.regs[19:30]
            expected = 0x3BD if value in (16, 23) or (value == 14 and mode == 1 and rate in (2, 3)) else 0x407
            self.assertEqual(machine.run(start), expected, (mode, rate, value))
            self.assertEqual(machine.regs[19:30], saved)

    def test_inhibition_reads_original_model14_byte_without_boolean_bypass(self):
        for byte in (0, 1, 2, 7, 0xFF):
            machine = self.machine(inhibition=byte)
            self.assertEqual(machine.run(self.base + quality.INHIBITION), byte)
            self.assertEqual(machine.calls, [quality.LOCK, 0x2934B1C, quality.UNLOCK])

    def test_corrupt_rows_support_code_or_parent_relocation_are_rejected(self):
        new = Elf(self.candidate)
        for va in (self.layout["chunks"][quality.ROWS_CHUNK]["va"] + 0x44,
                   self.base + quality.INHIBITION + 0x1C,
                   quality.SUPPORT + 14 * 8 + 4, quality.PARENT + 0x58,
                   quality.ENTER_TABLE + 2, 0x1DC0998):
            candidate = bytearray(self.candidate)
            candidate[new.file_offset(va)] ^= 1
            with self.assertRaises(ValueError, msg=hex(va)):
                quality.verify(self.original, bytes(candidate), self.layout)

    def test_shared_menu_registry_accepts_all_seven_rows_once(self):
        import fx30_hevc_menu as menu
        menu_chunks, menu_rels = menu.prepare(self.original, extra_registry=quality.EXTRA_REGISTRY)
        stored, layout = extend(self.original, menu_chunks + self.chunks, menu_rels + self.relatives)
        menu_edits, menu_targets = menu.connect(self.original, layout)
        quality_edits, quality_targets = quality.connect(self.original, layout)
        self.assertTrue(menu_targets.keys().isdisjoint(quality_targets))
        candidate, _ = apply_existing(self.original, stored, layout, menu_edits + quality_edits,
                                      menu_targets | quality_targets)
        self.assertEqual(quality.verify(self.original, candidate, layout)["status"], "PASS")
        self.assertEqual(menu.verify(self.original, candidate, layout,
                                     extra_registry=quality.EXTRA_REGISTRY)["status"], "PASS")

    def test_wrong_source_and_unreachable_code_are_rejected(self):
        with self.assertRaises(ValueError):
            quality.prepare(b"invalid ELF")
        layout = self.layout | {"chunks": dict(self.layout["chunks"])}
        layout["chunks"][quality.CODE_CHUNK] = layout["chunks"][quality.CODE_CHUNK] | {"va": 0x100000000}
        with self.assertRaises(ValueError):
            quality.connect(self.original, layout)


if __name__ == "__main__":
    unittest.main()
