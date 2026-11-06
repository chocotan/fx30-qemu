#!/usr/bin/env python3
"""Execute bounded FX30 CP Thumb mode methods in local Unicorn RAM only.

This is not a CP/RTOS or sensor emulator. The selector stops before its first
post-patcher business call; the movie mapper stops at its original assertion or
normal return. No MMIO, external call, or hardware result is stubbed.
An explicitly supplied derived image requires its exact expected SHA-256.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys

CP_BASE = 0x108000
CP_SIZE = 17220776
SOURCE_SHA256 = "2877ba56332e9157bfea7610b2ac8561e6edfbea9c26ff8bafa0531f8fe3a247"
LOOKUP = (0x8E99E6, 0x8E9A08)
PATCHER = (0x8E8218, 0x8E8248)
SELECTOR = (0x352C24, 0x352C78)
MOVIE_MAPPER = (0x46BC00, 0x46BDD4)
MOVIE_REJECT = 0x46BDAA
CONTROLLER_GETTER = (0x8E5838, 0x8E5842)
CAPABILITY_WRAPPER = (0x8E5978, 0x8E5982)
CAPABILITY = (0x8E8CC2, 0x8E8CF4)
CONTROLLER_SLOT = 0x13BD0D8
BLOCKED_MODE = 0x113C750
MODE_TABLE = 0xD10D68
MODE_COLUMNS = 0x1039938
PATCH_TABLE = 0x1038D1C
DESCRIPTOR_START = 0x1123DE8
DESCRIPTOR_END = 0x112420C
VTABLE = 0xD10C4C
RAM = 0x20000000
CONTROLLER = RAM + 0x1000
PARAMS = RAM + 0x2000
REQUEST = RAM + 0x2100
STACK_TOP = RAM + 0x8000
RETURN_TRAP = RAM + 0xF000


class CpExecutionError(RuntimeError):
    """The CPU left the proven local instruction/memory contract."""


def inside(address, size, ranges):
    return size > 0 and any(start <= address and address + size <= end
                            for start, end in ranges)


def require(condition, message):
    if not condition:
        raise ValueError(message)


class CpCpu:
    def __init__(self, image, *, expected_sha256=SOURCE_SHA256, instruction_limit=4096):
        self.image = bytes(image)
        self.sha256 = hashlib.sha256(self.image).hexdigest()
        require(isinstance(expected_sha256, str) and len(expected_sha256) == 64
                and all(c in "0123456789abcdef" for c in expected_sha256),
                "expected SHA-256 must be 64 lowercase hexadecimal characters")
        require(self.sha256 == expected_sha256, f"CP SHA-256 mismatch: {self.sha256}")
        require(len(self.image) == CP_SIZE and self.u32(CP_BASE + 12) == CP_BASE + 12,
                "CP size/base mismatch")
        require(type(instruction_limit) is int and 1 <= instruction_limit <= 100000,
                "instruction limit must be 1..100000")
        self.instruction_limit = instruction_limit
        self.modes = [self.u32(MODE_TABLE + i * 4) for i in range(31)]
        require(len(set(self.modes)) == 31, "unexpected mode table")
        self.main = self._pointer_array(0x1038904, 261)
        self.late = self._pointer_array(0x10388F0, 4)
        self.descriptors = self.main + self.late
        require(set(self.descriptors) == set(range(DESCRIPTOR_START, DESCRIPTOR_END, 4))
                and len(self.descriptors) == 265, "descriptor lists mismatch")
        self.patch_targets = [self.u32(PATCH_TABLE + i * 20) for i in range(154)]
        require(self.u32(PATCH_TABLE + 154 * 20) == 0
                and len(set(self.patch_targets)) == 154
                and all(target - 2 in self.descriptors for target in self.patch_targets),
                "patch table bounds/targets mismatch")
        require(all(self.u32(MODE_COLUMNS + i * 4) < 16 for i in range(31)),
                "mode column outside patch record")
        require(self.u32(VTABLE + 0xF8) == PATCHER[0] | 1,
                "patcher virtual dispatch mismatch")

    @classmethod
    def from_path(cls, path, **kwargs):
        path = Path(path)
        require(path.is_file(), "CP input must be a regular file")
        require(path.stat().st_size == CP_SIZE, "CP file size mismatch")
        return cls(path.read_bytes(), **kwargs)

    def _region(self, address, size):
        offset = address - CP_BASE
        require(0 <= offset and 0 <= size and offset + size <= len(self.image),
                f"CP image read outside bounds: {address:#x}+{size:#x}")
        return self.image[offset:offset + size]

    def u32(self, address):
        return struct.unpack("<I", self._region(address, 4))[0]

    def _pointer_array(self, address, count):
        entries = [self.u32(address + i * 4) for i in range(count)]
        require(self.u32(address + count * 4) == 0, "descriptor table terminator mismatch")
        for pointer in entries:
            self._region(pointer, 4)
        return entries

    def _execute(self, entry, r0, r1, *, selector=False, patcher=False,
                 movie=False, r2=0, r3=0, blocked_mode=None):
        try:
            import unicorn as uc
            from unicorn import arm_const as arm
        except ImportError as error:
            raise CpExecutionError("Unicorn is optional; install unicorn==2.1.4 to execute CP methods") from error

        cpu = uc.Uc(uc.UC_ARCH_ARM, uc.UC_MODE_THUMB | uc.UC_MODE_LITTLE_ENDIAN)
        cpu.mem_map(CP_BASE, (len(self.image) + 4095) & ~4095, uc.UC_PROT_READ)
        cpu.mem_write(CP_BASE, self.image)
        cpu.mem_map(RAM, 0x10000, uc.UC_PROT_READ)
        cpu.mem_protect(RETURN_TRAP, 0x1000, uc.UC_PROT_READ | uc.UC_PROT_EXEC)
        cpu.mem_write(RETURN_TRAP, b"\x00\xbe")
        cpu.mem_write(CONTROLLER, struct.pack("<I", VTABLE))
        cpu.mem_write(CONTROLLER + 0x690, struct.pack("<I", PARAMS))
        cpu.mem_write(CONTROLLER + 0x6F3, b"\x01")
        cpu.mem_write(PARAMS, struct.pack("<III", 0, len(self.modes), MODE_TABLE))
        cpu.mem_write(REQUEST, struct.pack("<I", r1))
        if movie:
            cpu.mem_map(CONTROLLER_SLOT & ~4095, 0x1000, uc.UC_PROT_READ)
            cpu.mem_write(CONTROLLER_SLOT, struct.pack("<I", CONTROLLER))
            if blocked_mode is not None:
                cpu.mem_write(BLOCKED_MODE, struct.pack("<H", blocked_mode))

        reads, writes, pcs = [], [], []
        if selector or not patcher:
            reads += [(PARAMS + 4, PARAMS + 12), (MODE_TABLE, MODE_TABLE + 31 * 4)]
            pcs += [LOOKUP]
        if patcher:
            reads += [(PATCH_TABLE, PATCH_TABLE + 154 * 20 + 4),
                      (MODE_COLUMNS, MODE_COLUMNS + 31 * 4)]
            writes += [(address + 2, address + 3) for address in self.descriptors]
            pcs += [PATCHER]
        if selector:
            stack = (STACK_TOP - 32, STACK_TOP)
            reads += [(CONTROLLER, CONTROLLER + 4),
                      (CONTROLLER + 0x690, CONTROLLER + 0x694),
                      (CONTROLLER + 0x6F3, CONTROLLER + 0x6F4),
                      (REQUEST, REQUEST + 4), (VTABLE + 0xF8, VTABLE + 0xFC), stack]
            writes += [(CONTROLLER + 0x534, CONTROLLER + 0x538),
                       (CONTROLLER + 0x540, CONTROLLER + 0x541),
                       (CONTROLLER + 0x548, CONTROLLER + 0x549), stack]
            pcs += [SELECTOR]
        if movie:
            stack = (STACK_TOP - 64, STACK_TOP)
            reads += [(CONTROLLER_SLOT, CONTROLLER_SLOT + 4),
                      (CONTROLLER, CONTROLLER + 4),
                      (CONTROLLER + 0x690, CONTROLLER + 0x694),
                      (VTABLE + 0xBC, VTABLE + 0xC0),
                      (BLOCKED_MODE, BLOCKED_MODE + 2),
                      (0x46BC8E, 0x46BC92), (0x46BD24, 0x46BD28), stack]
            writes += [stack]
            pcs += [MOVIE_MAPPER, CONTROLLER_GETTER, CAPABILITY_WRAPPER, CAPABILITY]
        # Unicorn protects pages; hooks below further restrict each access to exact byte ranges.
        for page in {address & ~4095 for start, end in pcs
                     for address in range(start & ~4095, end, 4096)}:
            cpu.mem_protect(page, 0x1000, uc.UC_PROT_READ | uc.UC_PROT_EXEC)
        for page in {address & ~4095 for start, end in writes
                     for address in range(start & ~4095, end, 4096)}:
            cpu.mem_protect(page, 0x1000, uc.UC_PROT_READ | uc.UC_PROT_WRITE)
        state = {"instructions": 0, "trap": None, "error": None, "descriptor_writes": [],
                 "capability_queries": []}
        visited = set()

        def fail(message):
            state["error"] = state["error"] or message
            cpu.emu_stop()

        def code_hook(machine, address, size, _):
            if not machine.reg_read(arm.UC_ARM_REG_CPSR) & 0x20:
                fail(f"unexpected PC/ISA at {address:#x}")
                return
            if address == RETURN_TRAP:
                state["trap"] = "method_return"
                machine.emu_stop()
                return
            if selector and address == SELECTOR[1]:
                state["trap"] = "before_post_patcher_business_call"
                machine.emu_stop()
                return
            if movie and address == MOVIE_REJECT:
                state["trap"] = "movie_mapper_rejected"
                machine.emu_stop()
                return
            if not inside(address, size, pcs):
                fail(f"unexpected PC/ISA at {address:#x}")
                return
            if state["instructions"] >= self.instruction_limit:
                fail(f"instruction budget exhausted at {address:#x}")
                return
            state["instructions"] += 1
            visited.add(address)
            if movie and address == CAPABILITY[0]:
                state["capability_queries"].append(machine.reg_read(arm.UC_ARM_REG_R1))

        def memory_hook(machine, access, address, size, value, _):
            allowed = writes if access == uc.UC_MEM_WRITE else reads
            if not inside(address, size, allowed):
                fail(f"unexpected memory {'write' if access == uc.UC_MEM_WRITE else 'read'} "
                     f"at {address:#x}+{size:#x}")
            elif access == uc.UC_MEM_WRITE and address in self.patch_targets:
                state["descriptor_writes"].append({"va": address, "value": value})

        def invalid_hook(machine, access, address, size, value, _):
            fail(f"unmapped/protected memory access {access} at {address:#x}+{size:#x}")
            return False

        cpu.hook_add(uc.UC_HOOK_CODE, code_hook)
        cpu.hook_add(uc.UC_HOOK_MEM_READ | uc.UC_HOOK_MEM_WRITE, memory_hook)
        cpu.hook_add(uc.UC_HOOK_MEM_INVALID, invalid_hook)
        cpu.reg_write(arm.UC_ARM_REG_SP, STACK_TOP)
        cpu.reg_write(arm.UC_ARM_REG_LR, RETURN_TRAP | 1)
        cpu.reg_write(arm.UC_ARM_REG_R0, r0)
        cpu.reg_write(arm.UC_ARM_REG_R1, REQUEST if selector else r1)
        cpu.reg_write(arm.UC_ARM_REG_R2, 1 if selector else r2)
        cpu.reg_write(arm.UC_ARM_REG_R3, r3)
        try:
            cpu.emu_start(entry | 1, 0, timeout=1000000,
                          count=self.instruction_limit + 1)
        except uc.UcError as error:
            state["error"] = state["error"] or str(error)
        if state["error"] or state["trap"] is None:
            raise CpExecutionError(state["error"] or "CPU stopped without a permitted trap")
        result = {"entry_va": entry, "stop_va": cpu.reg_read(arm.UC_ARM_REG_PC),
                  "trap": state["trap"], "r0": cpu.reg_read(arm.UC_ARM_REG_R0),
                  "instructions": state["instructions"], "unicorn_version": uc.__version__,
                  "executed_ranges": [list(bounds) for bounds in pcs
                                      if any(bounds[0] <= va < bounds[1] for va in visited)],
                  "descriptor_write_count": len(state["descriptor_writes"]),
                  "memory_policy": "default RO; exact PC/read/write allowlists; no MMIO"}
        if movie:
            result["capability_queries"] = state["capability_queries"]
        return cpu, result

    def movie_mapper(self, a0, a1, a2, a3, *, blocked_mode=None):
        """Run the original mapper, controller getter, capability and mode lookup.

        Only the initialized controller/params/vtable and global controller slot
        are fixtures. The optional blocked-mode fixture is read-only to the CPU;
        its default is the original image halfword. No RTOS or readout is run.
        """
        args = (a0, a1, a2, a3)
        require(all(type(value) is int and 0 <= value <= 0xFFFFFFFF for value in args),
                "movie mapper arguments must be four u32 values")
        require(blocked_mode is None or type(blocked_mode) is int and 0 <= blocked_mode <= 0xFFFF,
                "blocked mode must be a u16")
        require(self.u32(VTABLE + 0xBC) == CAPABILITY[0] | 1,
                "capability virtual dispatch mismatch")
        _, result = self._execute(MOVIE_MAPPER[0], a0, a1, movie=True, r2=a2, r3=a3,
                                  blocked_mode=blocked_mode)
        return {**result, "args": list(args),
                "blocked_mode": (struct.unpack("<H", self._region(BLOCKED_MODE, 2))[0]
                                 if blocked_mode is None else blocked_mode),
                "mode_id": result["r0"] if result["trap"] == "method_return" else None}

    def lookup_mode(self, mode):
        require(type(mode) is int and 0 <= mode <= 0xFFFFFFFF, "mode must be a u32")
        _, result = self._execute(LOOKUP[0], PARAMS, mode)
        return {**result, "mode_id": mode, "index": result["r0"]}

    def stage_mode(self, mode):
        """Run the original selector prefix, lookup and virtual patcher call.

        The original controller initialization flag, parameter-table pointer,
        vtable and request are fixtures; the CP constructor/RTOS did not run.
        """
        require(type(mode) is int and mode in self.modes, "stage mode must exist in the CP mode table")
        cpu, result = self._execute(SELECTOR[0], CONTROLLER, mode, selector=True, patcher=True)
        require(result["trap"] == "before_post_patcher_business_call",
                "selector did not reach the post-patcher boundary")
        return {**result, "mode_id": mode,
                "controller_mode": struct.unpack("<I", cpu.mem_read(CONTROLLER + 0x534, 4))[0],
                "index": bytes(cpu.mem_read(CONTROLLER + 0x540, 1))[0],
                "descriptors": self._snapshot(cpu)}

    def patch_mode_index(self, index):
        """Call the original pure patcher directly with an explicit valid index."""
        require(type(index) is int and 0 <= index < len(self.modes), "mode index outside 0..30")
        cpu, result = self._execute(PATCHER[0], CONTROLLER, index, patcher=True)
        return {**result, "index": index, "descriptors": self._snapshot(cpu)}

    def _snapshot(self, cpu):
        result = []
        for i, address in enumerate(self.descriptors):
            raw = bytes(cpu.mem_read(address, 4))
            command, data, extra = struct.unpack("<HBB", raw)
            result.append({"va": address, "list": "main" if i < len(self.main) else "late",
                           "raw": raw.hex(), "command": command, "data": data, "extra": extra})
        return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", required=True, type=Path, help="explicit original or derived CP file (read only)")
    parser.add_argument("--expected-sha256", default=SOURCE_SHA256,
                        help="exact input digest; required to opt in to a known derived image")
    parser.add_argument("--mode", type=lambda text: int(text, 0), action="append",
                        help="mode ID; repeat to compare modes (default: 0x880,0x5002,0xa000,0xa100)")
    parser.add_argument("--instruction-limit", type=int, default=4096)
    args = parser.parse_args(argv)
    harness = CpCpu.from_path(args.image, expected_sha256=args.expected_sha256,
                              instruction_limit=args.instruction_limit)
    modes = args.mode or [0x880, 0x5002, 0xA000, 0xA100]
    print(json.dumps({"evidence_type": "bounded local original/derived Thumb instruction execution",
                      "image_sha256": harness.sha256,
                      "image_kind": "original" if harness.sha256 == SOURCE_SHA256 else "explicit derived",
                      "fixture": "initialized controller, original mode table and vtable; no constructor/RTOS",
                      "modes": [{"lookup": harness.lookup_mode(mode), "staging": harness.stage_mode(mode)}
                                for mode in modes],
                      "cp_system_executed": False, "mmio_stubbed": False,
                      "continuous_readout_verified": False, "opengate_verified": False,
                      "recording_verified": False, "capture_verified": False}, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, CpExecutionError, struct.error) as error:
        sys.exit(f"CP local execution failed: {error}")
