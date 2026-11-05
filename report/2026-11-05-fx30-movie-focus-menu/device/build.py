#!/usr/bin/env python3
"""Host-only deterministic build; never execute the camera helper."""
import hashlib
import json
from pathlib import Path
import re
import shlex
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
PROFILE = "appfw-native-burst-v7-movie-focus-mode-v3"
BURST_SHA = "ab0333be5f3b467ea80ed0b6eb1aa635b7103a10f5c18710941e5a2ff8b79886"
COMBO_SHA = "8d09a190c1eb3da9783f72fa5d1c638e5a3d5a50889b61498e56a34b8c4fe137"
SIZE = 79032104
BURST_OFFSETS = (0x37A963C, 0x37E0CD4, 0x4315DB2, 0x4373295, 0x43732E5, 0x4373335, 0x4373385)
EXPECTED_ROWS = [(0xC0DA0, 0x50, 0x68), (0x3DA7A70, 0x50, 0x68), (0x3DA7A78, 4, 1),
                 (0x43695D1, 0, 1), (0x4369669, 0, 1), (0x43698C9, 0, 1)]
CC = "aarch64-linux-gnu-gcc"
FLAGS = shlex.split(
    "-std=c11 -Os -Wall -Wextra -Werror -ffreestanding -fno-builtin "
    "-fno-stack-protector -fno-pie -fno-unwind-tables -fno-asynchronous-unwind-tables "
    "-nostdlib -nostartfiles -static -no-pie -s "
    "-Wl,-e,_start,--build-id=none,-z,max-page-size=4096"
)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def checked_rows(identity):
    if (identity["profile"] != PROFILE or identity["input_sha256"] != BURST_SHA or
            identity["restore_sha256"] != BURST_SHA or identity["output_sha256"] != COMBO_SHA or
            identity["bytes"] != SIZE or identity["changed_bytes"] != 6 or
            identity["focus_area_and_tracking_unchanged"] is not True):
        raise ValueError("unexpected mainline identity")
    rows = []
    for change in identity["changes"]:
        before, after = bytes.fromhex(change["before"]), bytes.fromhex(change["after"])
        if len(before) != 1 or len(after) != 1:
            raise ValueError("each manifest change must be one byte")
        rows.append((int(change["file_offset"], 16), before[0], after[0]))
    rows.sort()
    if rows != EXPECTED_ROWS:
        raise ValueError("manifest is outside the fixed six-byte FocusMode scope")
    return rows


def build():
    identity = json.loads((HERE / "mode-only-v3-identity.json").read_text())
    rows = checked_rows(identity)
    header = "/* Generated from mode-only-v3-identity.json; file offsets, not VAs. */\n"
    header += "static const struct patch_byte patches[] = {\n"
    header += "".join(f"    {{0x{offset:x}, 0x{old:02x}, 0x{new:02x}}},\n" for offset, old, new in rows)
    header += "};\nstatic const i64 burst_offsets[] = {\n"
    header += "".join(f"    0x{offset:x},\n" for offset in BURST_OFFSETS)
    header += "};\n"
    (HERE / "fx30-focus-bytes.h").write_text(header, encoding="ascii")

    native = HERE / "fx30-focus-pwrite"
    with tempfile.TemporaryDirectory(prefix="fx30-focus-build-") as scratch:
        candidate = Path(scratch) / native.name
        command = [CC, *FLAGS, "-I", str(HERE), "-o", str(candidate), "fx30-focus-pwrite.c"]
        subprocess.run(command, cwd=HERE, check=True)
        data = candidate.read_bytes()
        if len(data) > 16384 or data[:6] != b"\x7fELF\x02\x01" or int.from_bytes(data[18:20], "little") != 183:
            raise ValueError("helper is not a small AArch64 ELF")
        for args in (["-l"], ["-d"], ["-Ws"]):
            report = subprocess.run(["aarch64-linux-gnu-readelf", *args, str(candidate)],
                                    check=True, capture_output=True, text=True).stdout
            if re.search(r"\b(INTERP|DYNAMIC|NEEDED|UND)\b", report):
                raise ValueError("helper unexpectedly depends on a runtime loader or library")
        native.write_bytes(data)
        native.chmod(0o700)
    helper_sha = digest(native)
    template = (HERE / "transaction.sh.in").read_text(encoding="ascii")
    for filename, direction, old, new in (
        ("apply-movie-focus.sh", "apply", BURST_SHA, COMBO_SHA),
        ("restore-burst-v7.sh", "restore", COMBO_SHA, BURST_SHA),
    ):
        script = template
        for key, value in {"OLD": old, "NEW": new, "DIRECTION": direction, "HELPER_SHA": helper_sha}.items():
            token = f"@{key}@"
            if script.count(token) != 1:
                raise ValueError(f"missing or duplicated template token {token}")
            script = script.replace(token, value)
        if re.search(r"@[A-Z_]+@", script):
            raise ValueError("unexpanded template token")
        path = HERE / filename
        path.write_text(script, encoding="ascii")
        path.chmod(0o700)
        subprocess.run(["sh", "-n", str(path)], check=True)
    compiler = subprocess.run([CC, "--version"], check=True, capture_output=True, text=True).stdout.splitlines()[0]
    build_report = [
        "artifact: fx30-focus-pwrite", "profile: " + PROFILE, compiler,
        "command: " + shlex.join([CC, *FLAGS, "-o", native.name, "fx30-focus-pwrite.c"]),
        f"bytes: {len(data)}", f"{helper_sha}  {native.name}",
        f"apply: {BURST_SHA} -> {COMBO_SHA}", f"restore: {COMBO_SHA} -> {BURST_SHA}",
        "file bytes: 79032104; changed bytes: 6; burst bytes preserved: 7",
        "inputs and generated scripts:",
    ]
    for filename in ("build.py", "fx30-focus-pwrite.c", "fx30-focus-bytes.h", "transaction.sh.in",
                     "mode-only-v3-identity.json", "apply-movie-focus.sh", "restore-burst-v7.sh"):
        build_report.append(f"{digest(HERE / filename)}  {filename}")
    text = "\n".join(build_report) + "\n"
    (HERE / "BUILD.txt").write_text(text, encoding="ascii")
    print(text, end="")


if __name__ == "__main__":
    build()
