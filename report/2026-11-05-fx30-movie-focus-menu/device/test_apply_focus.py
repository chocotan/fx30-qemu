"""Host-only checks. Camera mounts/credentials/syscalls are redirected to tmp_path.

Private Sony bytes are read-only fixtures, never shipped or accessed as devices.
Missing fixtures skip transaction cases explicitly; skips are not passes.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import shlex
import shutil
import subprocess
import sys

import pytest

HERE = Path(__file__).resolve().parent
BURST_SHA = "ab0333be5f3b467ea80ed0b6eb1aa635b7103a10f5c18710941e5a2ff8b79886"
COMBO_SHA = "8d09a190c1eb3da9783f72fa5d1c638e5a3d5a50889b61498e56a34b8c4fe137"
WITHDRAWN_SHA = "8fcddf1a80b9facaf8c69f3281cb1f9b2fd8cd0cec72f7711dda3b54cfcb2f39"
SIZE = 79032104
BURST = (0x37A963C, 0x37E0CD4, 0x4315DB2, 0x4373295, 0x43732E5, 0x4373335, 0x4373385)
IDENTITY = json.loads((HERE / "mode-only-v3-identity.json").read_text())
ROWS = sorted((int(change["file_offset"], 16), int(change["before"], 16), int(change["after"], 16))
              for change in IDENTITY["changes"])
OFFSETS = [row[0] for row in ROWS]
SCRIPTS = {"apply": "apply-movie-focus.sh", "restore": "restore-burst-v7.sh"}
SHAS = {"apply": (BURST_SHA, COMBO_SHA), "restore": (COMBO_SHA, BURST_SHA)}

MOCK_COMMAND = r'''import json
import os
from pathlib import Path
import sys
name = Path(sys.argv[0]).name
args = sys.argv[1:]
root = Path(os.environ["FAKE_CAMERA"])
def log(**entry):
    with (root / "events.jsonl").open("a") as stream:
        stream.write(json.dumps(entry) + "\n")
if name == "busybox":
    assert args[0] == "grep", args
    os.execv("/usr/bin/grep", ["grep", *args[1:]])
elif name == "mount":
    assert len(args) == 3 and args[0] == "-o", args
    assert args[1] in ("remount,ro", "remount,rw"), args
    assert args[2] == str(root / "usr"), args
    mode = args[1].split(",")[1]
    marker = root / "failed-ro"
    failure = bool(mode == "ro" and os.environ.get("FAIL_RO") and
                   (os.environ["FAIL_RO"] == "always" or not marker.exists()))
    failure |= mode == "rw" and bool(os.environ.get("FAIL_RW"))
    silent = bool(mode == "ro" and os.environ.get("FAIL_RO_VERIFY") and
                  (os.environ["FAIL_RO_VERIFY"] == "always" or not marker.exists()))
    silent |= mode == "rw" and bool(os.environ.get("FAIL_RW_VERIFY"))
    log(event="mount", mode=mode, failure=failure, silent=silent)
    if failure:
        marker.touch()
        sys.exit(55)
    if silent:
        marker.touch()
        mode = "rw" if mode == "ro" else "ro"
    (root / "mounts").write_text(f"/dev/nflasha15 {root / 'usr'} ext2 {mode},sync,noatime 0 0\n")
elif name == "sync":
    assert not args, args
    failure = bool(os.environ.get("FAIL_SYNC"))
    log(event="sync", failure=failure)
    sys.exit(57 if failure else 0)
elif name == "dd":
    assert len(args) == 4, args
    opts = dict(item.split("=", 1) for item in args)
    assert opts.get("if") == str(root / "header"), opts
    assert Path(opts["of"]).parent.parent == root / "jiritsu", opts
    assert Path(opts["of"]).name == "header", opts
    assert opts["bs"] == "512" and opts["count"] == "1", opts
    os.execv("/usr/bin/dd", ["dd", *args])
elif name == "rm":
    assert args[0] == "-f" and len(args) == 2, args
    path = Path(args[1])
    assert path.parent == root / "jiritsu" or path.parent.parent == root / "jiritsu", path
    assert path.name in ("header", "fx30-focus-pwrite", "apply-movie-focus.sh", "restore-burst-v7.sh"), path
    failure = os.environ.get("FAIL_CLEANUP") == path.name
    log(event="cleanup", name=path.name, failure=failure)
    if failure:
        sys.exit(56)
    path.unlink(missing_ok=True)
else:
    raise AssertionError(name)
'''


def sha(data):
    return hashlib.sha256(data).hexdigest()


@pytest.fixture(scope="module")
def firmware():
    default = Path("analysis/scratch/fx30-focus-movie/burst-base-appFw.so")
    supplied = os.environ.get("FX30_FOCUS_BURST_FIXTURE")
    source = Path(supplied).resolve() if supplied else next(
        (parent / default for parent in HERE.parents if (parent / default).is_file()), None)
    if source is None or not source.is_file():
        pytest.skip("private, SHA-pinned burst-v7 fixture is absent; set FX30_FOCUS_BURST_FIXTURE")
    original = source.read_bytes()
    assert len(original) == SIZE and sha(original) == BURST_SHA
    combo = bytearray(original)
    for offset, before, after in ROWS:
        assert combo[offset] == before
        combo[offset] = after
    combo = bytes(combo)
    assert len(combo) == SIZE and sha(combo) == COMBO_SHA
    assert all(original[offset] == combo[offset] == 1 for offset in BURST)
    assert [(i, old, new) for i, (old, new) in enumerate(zip(original, combo)) if old != new] == ROWS
    yield {"apply": original, "restore": combo}
    assert source.read_bytes() == original, "private input fixture was changed"


def environment(root, options):
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("FAIL_", "DROP_", "SHORT_", "INJECT_", "CLOSE_", "UNKNOWN_", "FAKE_CAMERA"))}
    return {**env, "FAKE_CAMERA": str(root), **options}


def events(root):
    path = root / "events.jsonl"
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


def writes(log, rollback=None):
    return [entry for entry in log if entry["event"] == "write" and
            (rollback is None or entry["mode"].startswith("--rollback-") == rollback)]


@pytest.fixture(params=("apply", "restore"))
def camera(tmp_path, firmware, request):
    direction = request.param
    root = tmp_path / "camera"
    app = root / "usr/lib/appFw.so"
    app.parent.mkdir(parents=True)
    app.write_bytes(firmware[direction])
    (root / "version").write_text("31182_15.2025122501\n")
    (root / "status").write_text("Uid:\t0\t0\t0\t0\nGid:\t0\t0\t0\t0\n")
    (root / "image-mode").write_text("0\n")
    (root / "image-dev").write_text("*wbi4\n")
    (root / "header").write_bytes(bytes(512))
    (root / "mounts").write_text(f"/dev/nflasha15 {root / 'usr'} ext2 ro,sync,noatime 0 0\n")
    (root / "jiritsu").mkdir()
    helper = root / "jiritsu/fx30-focus-pwrite"
    compiled = root / "host-helper"
    subprocess.run(["cc", "-std=c11", "-Os", "-Wall", "-Wextra", "-Werror", "-D_GNU_SOURCE",
                    "-DFX30_FOCUS_TEST", f'-DAPP_PATH="{app}"', "-I", str(HERE),
                    str(HERE / "fx30-focus-pwrite.c"), "-o", str(compiled)], check=True, capture_output=True)
    bin_dir = root / "bin"
    bin_dir.mkdir()
    for command in ("busybox", "mount", "dd", "sync", "rm"):
        stub = bin_dir / command
        stub.write_text(f"#!{sys.executable}\n{MOCK_COMMAND}")
        stub.chmod(0o700)
    executable = None

    def install(mode):
        nonlocal executable
        shutil.copyfile(compiled, helper)
        helper.chmod(0o700)
        script = (HERE / SCRIPTS[mode]).read_text(encoding="ascii")
        replacements = {
            "PATH=/sbin:/bin:/usr/sbin:/usr/bin": f"PATH={shlex.quote(str(bin_dir) + ':/usr/bin:/bin')}",
            "APP=/usr/lib/appFw.so": f"APP={shlex.quote(str(app))}",
            "USR=/usr\n": f"USR={shlex.quote(str(root / 'usr'))}\n",
            "VERSION=/version.txt": f"VERSION={shlex.quote(str(root / 'version'))}",
            "STATUS=/proc/$$/status": f"STATUS={shlex.quote(str(root / 'status'))}",
            "MODE=/sys/power/image_mode": f"MODE={shlex.quote(str(root / 'image-mode'))}",
            "BACKEND=/sys/power/image_dev": f"BACKEND={shlex.quote(str(root / 'image-dev'))}",
            "HEADER=/dev/cnflasha5": f"HEADER={shlex.quote(str(root / 'header'))}",
            "MOUNTS=/proc/mounts": f"MOUNTS={shlex.quote(str(root / 'mounts'))}",
            "WORK=/tmp/jiritsu/fx30-movie-focus.$$": f"WORK={shlex.quote(str(root / 'jiritsu/fx30-movie-focus.'))}$$",
            "HELPER=/tmp/jiritsu/fx30-focus-pwrite": f"HELPER={shlex.quote(str(helper))}",
        }
        native_pin = re.search(r"^HELPER_SHA=([0-9a-f]{64})$", script, re.M).group(0)
        replacements[native_pin] = "HELPER_SHA=" + sha(compiled.read_bytes())
        for old, new in replacements.items():
            assert script.count(old) == 1, old
            script = script.replace(old, new)
        for forbidden in ("/proc/", "/sys/power/", "/dev/cnflasha5", "APP=/usr/", "USR=/usr\n",
                          "HELPER=/tmp/jiritsu/", "notrunc", 'of="$APP"'):
            assert forbidden not in script, forbidden
        executable = root / "jiritsu" / SCRIPTS[mode]
        executable.write_text(script, encoding="ascii")

    def run(expect_cleanup_failure=False, **options):
        result = subprocess.run(["/bin/sh", str(executable)], env=environment(root, options),
                                text=True, capture_output=True, timeout=30)
        if not expect_cleanup_failure:
            assert not list((root / "jiritsu").iterdir()), result.stdout + result.stderr
        return result, events(root)

    install(direction)
    yield root, app, run, install, direction


def assert_ro(root, result):
    assert (root / "mounts").read_text().split()[3].split(",")[0] == "ro", result.stdout
    assert "USR_REMOUNT_RO_RC=0\n" in result.stdout and "USR_RO_VERIFY_RC=0\n" in result.stdout


def test_rebuild_is_deterministic_small_static_and_both_pins_match():
    before = {name: (HERE / name).read_bytes() for name in
              ("fx30-focus-pwrite", "fx30-focus-bytes.h", "apply-movie-focus.sh", "restore-burst-v7.sh", "BUILD.txt")}
    result = subprocess.run([sys.executable, str(HERE / "build.py")], check=True, text=True, capture_output=True)
    assert all((HERE / name).read_bytes() == data for name, data in before.items())
    native = before["fx30-focus-pwrite"]
    assert len(native) <= 16384
    assert native[:6] == b"\x7fELF\x02\x01" and int.from_bytes(native[18:20], "little") == 183
    assert b"/usr/lib/appFw.so" in native
    assert sha(native) in result.stdout and "-nostdlib" in result.stdout
    for mode, filename in SCRIPTS.items():
        script = (HERE / filename).read_text(encoding="ascii")
        assert "HELPER_SHA=" + sha(native) in script
        assert f"OLD={SHAS[mode][0]}\n" in script and f"NEW={SHAS[mode][1]}\n" in script
        assert "72d9136f" not in script and WITHDRAWN_SHA not in script
        assert not re.search(r"\b(df|stat|id|printf|head|tail|sha256sum|kill|reboot)\b", script)
    for args in (["-l"], ["-d"], ["-Ws"]):
        report = subprocess.run(["aarch64-linux-gnu-readelf", *args, str(HERE / "fx30-focus-pwrite")],
                                check=True, text=True, capture_output=True).stdout
        assert not re.search(r"\b(INTERP|DYNAMIC|NEEDED|UND)\b", report)


def test_generated_table_matches_every_manifest_difference():
    header = (HERE / "fx30-focus-bytes.h").read_text()
    actual = [tuple(int(value, 16) for value in row) for row in
              re.findall(r"\{(0x[0-9a-f]+), (0x[0-9a-f]+), (0x[0-9a-f]+)\}", header)]
    assert actual == ROWS and len(ROWS) == 6
    assert IDENTITY["profile"] == "appfw-native-burst-v7-movie-focus-mode-v3"
    assert IDENTITY["focus_area_and_tracking_unchanged"] is True
    assert sum((old, new) == (0x50, 0x68) for _, old, new in ROWS) == 2
    assert sum((old, new) == (4, 1) for _, old, new in ROWS) == 1
    assert sum((old, new) == (1, 0) for _, old, new in ROWS) == 0
    assert sum((old, new) == (0, 1) for _, old, new in ROWS) == 3
    assert set(OFFSETS).isdisjoint(BURST)


def test_builder_refuses_non_v3_or_extra_byte_changes():
    checked_rows = runpy.run_path(str(HERE / "build.py"))["checked_rows"]
    assert checked_rows(IDENTITY) == ROWS
    for field, value in (("profile", "withdrawn"), ("output_sha256", WITHDRAWN_SHA),
                         ("changed_bytes", 23), ("focus_area_and_tracking_unchanged", False)):
        changed = json.loads(json.dumps(IDENTITY))
        changed[field] = value
        with pytest.raises(ValueError):
            checked_rows(changed)
    for mutation in ("extra", "unknown", "duplicate"):
        changed = json.loads(json.dumps(IDENTITY))
        if mutation == "extra":
            changed["changes"].append({"file_offset": "0x4317ee9", "before": "00", "after": "01"})
        elif mutation == "unknown":
            changed["changes"][0]["before"] = "ff"
        else:
            changed["changes"][-1] = changed["changes"][0]
        with pytest.raises(ValueError):
            checked_rows(changed)


def test_withdrawn_23_byte_candidate_is_rejected_before_rw(camera):
    root, app, run, _, _ = camera
    relative = Path("analysis/scratch/fx30-focus-movie/burst-focus-appFw.so")
    source = next((parent / relative for parent in HERE.parents if (parent / relative).is_file()), None)
    if source is None:
        pytest.skip("private withdrawn 23-byte candidate is absent")
    withdrawn = source.read_bytes()
    assert sha(withdrawn) == WITHDRAWN_SHA and len(withdrawn) == SIZE
    app.write_bytes(withdrawn)
    result, log = run()
    assert result.returncode == 16, result.stdout + result.stderr
    assert not writes(log) and not [entry for entry in log if entry["event"] == "mount" and entry["mode"] == "rw"]
    assert app.read_bytes() == withdrawn and source.read_bytes() == withdrawn
    assert "PATCH_VERIFIED=1" not in result.stdout
    assert_ro(root, result)


def test_apply_restore_roundtrip_exact_file_and_seven_burst_bytes(camera, firmware):
    root, app, run, install, direction = camera
    inode = app.stat().st_ino
    result, log = run()
    assert result.returncode == 0, result.stdout + result.stderr
    inverse = "restore" if direction == "apply" else "apply"
    assert app.read_bytes() == firmware[inverse] and app.stat().st_ino == inode
    assert [entry["offset"] for entry in writes(log)] == OFFSETS
    assert f"APPFW_SHA_AFTER={SHAS[direction][1]}\n" in result.stdout
    assert "PATCH_VERIFIED=1\n" in result.stdout and "PATCH_FINAL_RC=0\n" in result.stdout
    assert_ro(root, result)
    install(inverse)
    result, _ = run()
    assert result.returncode == 0, result.stdout + result.stderr
    assert app.read_bytes() == firmware[direction] and app.stat().st_ino == inode
    assert all(app.read_bytes()[offset] == 1 for offset in BURST)
    assert_ro(root, result)


@pytest.mark.parametrize("point", range(1, 7))
def test_every_write_point_failure_restores_callers_exact_version(camera, firmware, point):
    root, app, run, _, direction = camera
    result, log = run(FAIL_FORWARD=str(point))
    assert result.returncode == 37, result.stdout + result.stderr
    assert app.read_bytes() == firmware[direction]
    assert [entry["offset"] for entry in writes(log, False)] == OFFSETS[:point]
    assert writes(log, False)[-1]["failure"] is True
    assert [entry["offset"] for entry in writes(log, True)] == OFFSETS
    assert [entry["value"] for entry in writes(log, True)] == [row[1 if direction == "apply" else 2] for row in ROWS]
    assert f"APPFW_SHA_ROLLBACK={SHAS[direction][0]}\n" in result.stdout
    assert "ROLLBACK_RC=0\n" in result.stdout and "PATCH_ORIGINAL_RC=37\n" in result.stdout
    assert "PATCH_VERIFIED=1" not in result.stdout
    assert_ro(root, result)


@pytest.mark.parametrize("guard,expected_rc", [
    ("bad-sha", 16), ("other-version-sha", 16), ("version", 11), ("uid", 12), ("gid", 13),
    ("mode", 17), ("backend", 18), ("wbi", 21), ("short-wbi", 21), ("symlink", 14),
    ("size", 15), ("helper-sha", 20), ("helper-missing", 20), ("helper-symlink", 20),
    ("rw", 19), ("both-ro-rw", 19), ("wrong-device", 19), ("wrong-fs", 19), ("duplicate-mount", 19),
])
def test_preflight_refuses_before_rw_or_any_target_write(camera, firmware, guard, expected_rc):
    root, app, run, _, direction = camera
    helper = root / "jiritsu/fx30-focus-pwrite"
    if guard == "bad-sha":
        with app.open("r+b") as stream:
            stream.write(b"\x00")
    elif guard == "other-version-sha":
        app.write_bytes(firmware["restore" if direction == "apply" else "apply"])
    elif guard == "version":
        (root / "version").write_text("A7C2")
    elif guard in ("uid", "gid"):
        (root / "status").write_text("Uid:\t1\t0\t0\t0\nGid:\t0\t0\t0\t0\n" if guard == "uid" else
                                     "Uid:\t0\t0\t0\t0\nGid:\t0\t1\t0\t0\n")
    elif guard == "mode":
        (root / "image-mode").write_text("2\n")
    elif guard == "backend":
        (root / "image-dev").write_text("*wbi3\n")
    elif guard in ("wbi", "short-wbi"):
        (root / "header").write_bytes(b"WBI2" + bytes(508) if guard == "wbi" else bytes(511))
    elif guard == "symlink":
        target = app.with_name("actual.so")
        app.rename(target)
        app.symlink_to(target.name)
    elif guard == "size":
        with app.open("r+b") as stream:
            stream.truncate(SIZE - 1)
    elif guard == "helper-sha":
        with helper.open("ab") as stream:
            stream.write(b"bad")
    elif guard == "helper-missing":
        helper.unlink()
    elif guard == "helper-symlink":
        target = root / "helper-real"
        helper.rename(target)
        helper.symlink_to(target)
    else:
        mount = f"/dev/nflasha15 {root / 'usr'} ext2 ro,sync,noatime 0 0\n"
        if guard == "rw":
            mount = mount.replace(" ro,", " rw,")
        elif guard == "both-ro-rw":
            mount = mount.replace(" ro,", " ro,rw,")
        elif guard == "wrong-device":
            mount = mount.replace("nflasha15", "nflasha14")
        elif guard == "wrong-fs":
            mount = mount.replace("ext2", "vfat")
        elif guard == "duplicate-mount":
            mount += mount
        (root / "mounts").write_text(mount)
    unchanged = app.read_bytes()
    result, log = run()
    assert result.returncode == expected_rc, result.stdout + result.stderr
    assert app.read_bytes() == unchanged
    assert not writes(log) and not [entry for entry in log if entry["event"] == "mount" and entry["mode"] == "rw"]
    assert "PATCH_VERIFIED=1" not in result.stdout
    if guard not in ("both-ro-rw", "wrong-device", "wrong-fs", "duplicate-mount"):
        assert_ro(root, result)
    else:
        assert "USR_RO_UNTRUSTED_MOUNT=1\n" in result.stdout


@pytest.mark.parametrize("options,expected_rc", [
    ({"SHORT_WRITE": "4"}, 37), ({"DROP_FORWARD": "4"}, 39),
    ({"FAIL_READ": "2"}, 36), ({"SHORT_READ": "2"}, 36),
    ({"FAIL_READ": "9"}, 41), ({"FAIL_READ": "15"}, 39), ({"FAIL_READ": "21"}, 41),
    ({"FAIL_FSYNC": "1"}, 38), ({"FAIL_CLOSE": "1"}, 40), ({"CLOSE_EINTR": "1"}, 40),
    ({"FAIL_FORWARD": "4", "FAIL_FSYNC": "1", "FAIL_CLOSE": "1"}, 37),
    ({"FAIL_SYNC": "1"}, 57), ({"DROP_AFTER_VERIFY": "4"}, 25),
])
def test_io_errors_keep_primary_error_and_restore_callers_version(camera, firmware, options, expected_rc):
    root, app, run, _, direction = camera
    result, log = run(**options)
    assert result.returncode == expected_rc, result.stdout + result.stderr
    assert app.read_bytes() == firmware[direction]
    assert f"PATCH_ORIGINAL_RC={expected_rc}\n" in result.stdout
    assert "PATCH_VERIFIED=1" not in result.stdout
    if "DROP_AFTER_VERIFY" in options:
        assert any(entry["event"] == "delayed-drop" for entry in log)
        assert "ERROR=APP_POST_SHA\n" in result.stdout
    if "CLOSE_EINTR" in options:
        assert len([entry for entry in log if entry["event"] == "close"]) == 2
        assert "ROLLBACK_RC=1\n" in result.stdout
    assert_ro(root, result)


def test_eintr_retries_have_no_duplicate_writes(camera, firmware):
    root, app, run, _, direction = camera
    result, log = run(INJECT_EINTR="1")
    assert result.returncode == 0, result.stdout + result.stderr
    assert sha(app.read_bytes()) == SHAS[direction][1]
    assert len(writes(log)) == 6
    assert len([entry for entry in log if entry["event"] == "eintr"]) == 5
    assert_ro(root, result)


@pytest.mark.parametrize("options,expected_rc", [({"FAIL_RW": "1"}, 55), ({"FAIL_RW_VERIFY": "1"}, 24)])
def test_rw_failures_never_invoke_helper(camera, firmware, options, expected_rc):
    root, app, run, _, direction = camera
    result, log = run(**options)
    assert result.returncode == expected_rc, result.stdout + result.stderr
    assert app.read_bytes() == firmware[direction]
    assert not writes(log) and not [entry for entry in log if entry["event"] == "open"]
    assert_ro(root, result)


@pytest.mark.parametrize("options", [{"FAIL_RO": "once"}, {"FAIL_RO_VERIFY": "once"}, {"FAIL_RO": "always"}])
def test_ro_failure_rolls_back_and_cannot_claim_success(camera, firmware, options):
    root, app, run, _, direction = camera
    result, _ = run(**options)
    assert result.returncode == 92, result.stdout + result.stderr
    assert app.read_bytes() == firmware[direction] and "ROLLBACK_RC=0\n" in result.stdout
    assert "USR_RO_RESTORE_FAILED=1\n" in result.stdout and "PATCH_VERIFIED=1" not in result.stdout
    if options != {"FAIL_RO": "always"}:
        assert_ro(root, result)
    else:
        assert (root / "mounts").read_text().split()[3].startswith("rw,")


@pytest.mark.parametrize("kind,expected_rc,tag", [("header", 94, "TEMP"), ("script", 95, "SCRIPT"),
                                                   ("fx30-focus-pwrite", 96, "HELPER")])
def test_cleanup_failure_rolls_back_and_remains_failure(camera, firmware, kind, expected_rc, tag):
    root, app, run, _, direction = camera
    name = SCRIPTS[direction] if kind == "script" else kind
    result, _ = run(expect_cleanup_failure=True, FAIL_CLEANUP=name)
    assert result.returncode == expected_rc, result.stdout + result.stderr
    assert app.read_bytes() == firmware[direction]
    assert f"{tag}_CLEANUP_FAILED=1\n" in result.stdout and "ROLLBACK_RC=0\n" in result.stdout
    assert "PATCH_VERIFIED=1" not in result.stdout
    assert any(path.name == name for path in (root / "jiritsu").rglob("*"))
    assert_ro(root, result)


@pytest.mark.parametrize("options", [{"FAIL_ROLLBACK": "1"}, {"FAIL_ROLLBACK_FSYNC": "1"}, {"FAIL_ROLLBACK_CLOSE": "1"}])
def test_failed_rollback_preserves_original_error_and_its_own_failure(camera, firmware, options):
    root, app, run, _, direction = camera
    result, log = run(FAIL_FORWARD="4", **options)
    assert result.returncode == 37, result.stdout + result.stderr
    assert "ROLLBACK_RC=1\n" in result.stdout and "PATCH_ORIGINAL_RC=37\n" in result.stdout
    assert "PATCH_FINAL_RC=37\n" in result.stdout and "PATCH_VERIFIED=1" not in result.stdout
    assert [entry["offset"] for entry in writes(log, True)] == OFFSETS
    if "FAIL_ROLLBACK" in options:
        assert app.read_bytes() != firmware[direction]
    else:
        assert app.read_bytes() == firmware[direction]
    assert_ro(root, result)


def test_unknown_byte_during_failure_is_preserved_instead_of_blind_rollback(camera):
    root, app, run, _, _ = camera
    result, log = run(UNKNOWN_AFTER_VERIFY="1")
    assert result.returncode == 25, result.stdout + result.stderr
    assert "HELPER_ROLLBACK_RC=35\n" in result.stdout and "ROLLBACK_RC=1\n" in result.stdout
    assert not writes(log, True) and app.read_bytes()[OFFSETS[-1]] == 255
    assert "PATCH_VERIFIED=1" not in result.stdout
    assert_ro(root, result)


def direct(camera, *args, **options):
    root, _, _, _, _ = camera
    (root / "mounts").write_text(f"/dev/nflasha15 {root / 'usr'} ext2 rw,sync 0 0\n")
    result = subprocess.run([str(root / "jiritsu/fx30-focus-pwrite"), *args], env=environment(root, options),
                            text=True, capture_output=True, timeout=10)
    return result, events(root)


@pytest.mark.parametrize("guard,expected_rc", [("unknown-last", 35), ("opposite", 35), ("mixed", 35),
                                               ("short", 34), ("long", 34), ("symlink", 31), ("fifo", 33)])
def test_native_strict_preimages_and_file_guards_before_writes(camera, firmware, guard, expected_rc):
    _, app, _, _, direction = camera
    if guard == "unknown-last":
        with app.open("r+b") as stream:
            stream.seek(OFFSETS[-1]); stream.write(b"\xff")
    elif guard in ("opposite", "mixed"):
        opposite = firmware["restore" if direction == "apply" else "apply"]
        if guard == "opposite":
            app.write_bytes(opposite)
        else:
            with app.open("r+b") as stream:
                stream.seek(OFFSETS[0]); stream.write(opposite[OFFSETS[0]:OFFSETS[0] + 1])
    elif guard in ("short", "long"):
        with app.open("r+b") as stream:
            stream.truncate(SIZE + (-1 if guard == "short" else 1))
    elif guard == "symlink":
        target = app.with_name("actual.so"); app.rename(target); app.symlink_to(target.name)
    elif guard == "fifo":
        app.unlink(); os.mkfifo(app)
    unchanged = app.read_bytes() if guard != "fifo" else None
    result, log = direct(camera, "--" + direction)
    assert result.returncode == expected_rc, result.stdout + result.stderr
    assert not writes(log)
    if unchanged is not None:
        assert app.read_bytes() == unchanged


@pytest.mark.parametrize("index", range(7))
def test_native_all_burst_guards_refuse_without_writes(camera, index):
    _, app, _, _, direction = camera
    with app.open("r+b") as stream:
        stream.seek(BURST[index]); stream.write(b"\x00")
    unchanged = app.read_bytes()
    result, log = direct(camera, "--" + direction)
    assert result.returncode == 41, result.stdout + result.stderr
    assert not writes(log) and app.read_bytes() == unchanged


def test_both_mixed_rollback_directions_are_exact_and_idempotent(camera, firmware):
    _, app, _, _, direction = camera
    with app.open("r+b") as stream:
        for offset, old, new in ROWS[::2]:
            stream.seek(offset); stream.write(bytes([new if direction == "apply" else old]))
    for _ in range(2):
        result, _ = direct(camera, "--rollback-" + direction)
        assert result.returncode == 0, result.stdout + result.stderr
        assert app.read_bytes() == firmware[direction]


@pytest.mark.parametrize("mode", ("--rollback-apply", "--rollback-restore"))
def test_rollback_unknown_preimage_is_never_overwritten(camera, mode):
    _, app, _, _, _ = camera
    with app.open("r+b") as stream:
        stream.seek(OFFSETS[-1]); stream.write(b"\xff")
    unchanged = app.read_bytes()
    result, log = direct(camera, mode)
    assert result.returncode == 35, result.stdout + result.stderr
    assert not writes(log) and app.read_bytes() == unchanged


@pytest.mark.parametrize("args", [(), ("/tmp/anything",), ("--apply", "/tmp/anything"), ("--rollback",), ("--help",)])
def test_native_has_no_arbitrary_target_or_offset_interface(camera, firmware, args):
    _, app, _, _, direction = camera
    result, log = direct(camera, *args)
    assert result.returncode == 64, result.stdout + result.stderr
    assert not log and app.read_bytes() == firmware[direction]
