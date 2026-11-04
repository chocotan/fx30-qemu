"""Host-only transaction and native-helper tests; never access USB or device paths.

The private, read-only FX30 backup is copied into temporary fixtures. The C core
is compiled for the host with a test-only syscall bridge and fixed fixture path.
"""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys

import pytest

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "apply-burst-v7.sh"
NATIVE = HERE / "fx30-burst-pwrite"
OLD = "72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883"
NEW = "ab0333be5f3b467ea80ed0b6eb1aa635b7103a10f5c18710941e5a2ff8b79886"
OFFSETS = [0x37A963C, 0x37E0CD4, 0x4315DB2, 0x4373295, 0x43732E5, 0x4373335, 0x4373385]
BACKUP = Path("analysis/output/fx30-device-20261104/original-appfw-readback/appFw-original-from-fx30.so")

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
    failure = bool(mode == "ro" and os.environ.get("FAIL_RO") and
                   (os.environ["FAIL_RO"] == "always" or not (root / "failed-ro").exists()))
    failure |= mode == "rw" and bool(os.environ.get("FAIL_RW"))
    log(event="mount", mode=mode, failure=bool(failure))
    if failure:
        (root / "failed-ro").touch()
        sys.exit(55)
    (root / "mounts").write_text(f"/dev/nflasha15 {root / 'usr'} ext2 {mode},sync,noatime 0 0\n")
elif name == "sync":
    assert not args, args
    log(event="sync")
elif name == "dd":
    # The camera's trimmed dd supports only the proven read operation here.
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
    assert path.name in ("header", "fx30-burst-pwrite", "apply-burst-v7.sh"), path
    failure = os.environ.get("FAIL_CLEANUP") == path.name
    log(event="cleanup", name=path.name, failure=failure)
    if failure:
        sys.exit(56)
    path.unlink(missing_ok=True)
else:
    raise AssertionError(name)
'''


@pytest.fixture(scope="module")
def firmware():
    repo = next(parent for parent in HERE.parents if (parent / "tools/patch-appfw-burst.py").is_file())
    source = next((parent / BACKUP for parent in HERE.parents if (parent / BACKUP).is_file()), None)
    if source is None:
        pytest.skip("private FX30 device backup is not present")
    original = source.read_bytes()
    assert len(original) == 79032104 and hashlib.sha256(original).hexdigest() == OLD
    spec = importlib.util.spec_from_file_location("canonical_burst", repo / "tools/patch-appfw-burst.py")
    canonical = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(canonical)
    expected, audit = canonical.patch_bytes(original)
    assert audit["output_sha256"] == NEW
    assert [int(offset, 16) for offset in audit["changed_file_offsets"]] == OFFSETS
    yield source, original, expected
    assert source.read_bytes() == original, "the source backup was changed"


def fault_environment(root, options):
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("FAIL_", "DROP_", "SHORT_", "INJECT_", "FAKE_CAMERA"))}
    return {**env, "FAKE_CAMERA": str(root), **options}


def read_events(root):
    path = root / "events.jsonl"
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


@pytest.fixture
def camera(tmp_path, firmware):
    root = tmp_path / "camera"
    app = root / "usr/lib/appFw.so"
    app.parent.mkdir(parents=True)
    shutil.copyfile(firmware[0], app)
    assert not app.samefile(firmware[0])
    (root / "version").write_text("31182_15.2025122501")
    (root / "status").write_text("Uid:\t0\t0\t0\t0\nGid:\t0\t0\t0\t0\n")
    (root / "image-mode").write_text("0\n")
    (root / "image-dev").write_text("*wbi4\n")
    (root / "header").write_bytes(bytes(512))
    (root / "mounts").write_text(f"/dev/nflasha15 {root / 'usr'} ext2 ro,sync,noatime 0 0\n")
    (root / "jiritsu").mkdir()
    helper = root / "jiritsu/fx30-burst-pwrite"
    subprocess.run(["cc", "-std=c11", "-Os", "-Wall", "-Wextra", "-Werror", "-D_GNU_SOURCE",
                    "-DFX30_BURST_TEST", f'-DAPP_PATH="{app}"', "-I", str(HERE),
                    str(HERE / "fx30-burst-pwrite.c"), "-o", str(helper)], check=True, capture_output=True)
    bin_dir = root / "bin"
    bin_dir.mkdir()
    for command in ("busybox", "mount", "dd", "sync", "rm"):
        stub = bin_dir / command
        stub.write_text(f"#!{sys.executable}\n{MOCK_COMMAND}")
        stub.chmod(0o700)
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
        "WORK=/tmp/jiritsu/fx30-burst-v7.$$": f"WORK={shlex.quote(str(root / 'jiritsu/fx30-burst-v7.'))}$$",
        "HELPER=/tmp/jiritsu/fx30-burst-pwrite": f"HELPER={shlex.quote(str(helper))}",
    }
    script = SCRIPT.read_text(encoding="ascii")
    native_pin = re.search(r"^HELPER_SHA=([0-9a-f]{64})$", script, re.M).group(0)
    replacements[native_pin] = "HELPER_SHA=" + hashlib.sha256(helper.read_bytes()).hexdigest()
    for old, new in replacements.items():
        assert script.count(old) == 1, old
        script = script.replace(old, new)
    for forbidden in ("/proc/", "/sys/power/", "/dev/cnflasha5", "APP=/usr/", 'USR=/usr\n',
                      "HELPER=/tmp/jiritsu/", "notrunc", 'of="$APP"'):
        assert forbidden not in script, forbidden
    executable = root / "jiritsu/apply-burst-v7.sh"
    executable.write_text(script, encoding="ascii")

    def run(expect_cleanup_failure=False, **options):
        result = subprocess.run(["/bin/sh", str(executable)], env=fault_environment(root, options),
                                text=True, capture_output=True, timeout=30)
        events = read_events(root)
        if not expect_cleanup_failure:
            assert not executable.exists(), result.stdout + result.stderr
            assert not list((root / "jiritsu").iterdir()), result.stdout + result.stderr
        return result, events

    yield root, app, run
    shutil.rmtree(root)


def assert_ro(root, result):
    assert (root / "mounts").read_text().split()[3].split(",")[0] == "ro", result.stdout
    assert "USR_REMOUNT_RO_RC=0\n" in result.stdout
    assert "USR_RO_VERIFY_RC=0\n" in result.stdout


def writes(events):
    return [event for event in events if event["event"] == "write"]


def test_native_build_is_small_static_and_script_pin_matches():
    result = subprocess.run(["sh", str(HERE / "build-pwrite.sh")], check=True, text=True, capture_output=True)
    native = NATIVE.read_bytes()
    assert len(native) <= 16384
    assert native[:6] == b"\x7fELF\x02\x01" and int.from_bytes(native[18:20], "little") == 183
    assert "HELPER_SHA=" + hashlib.sha256(native).hexdigest() in SCRIPT.read_text()
    assert hashlib.sha256(native).hexdigest() in result.stdout
    for args in (["-l"], ["-d"], ["-Ws"]):
        report = subprocess.run(["aarch64-linux-gnu-readelf", *args, str(NATIVE)],
                                check=True, text=True, capture_output=True).stdout
        assert not re.search(r"\b(INTERP|DYNAMIC|NEEDED|UND)\b", report)
    assert "/usr/lib/appFw.so".encode() in native
    assert "APP_PATH" not in result.stdout and "-nostdlib" in result.stdout


def test_success_exactly_matches_qemu_v7(camera, firmware):
    root, app, run = camera
    original_inode = app.stat().st_ino
    result, events = run()
    assert result.returncode == 0, result.stdout + result.stderr
    actual = app.read_bytes()
    assert actual == firmware[2] and len(actual) == 79032104
    assert app.stat().st_ino == original_inode
    assert all(firmware[1][offset] == 0 and actual[offset] == 1 for offset in OFFSETS)
    assert hashlib.sha256(actual).hexdigest() == NEW
    assert [event["offset"] for event in writes(events)] == OFFSETS
    assert "PATCH_VERIFIED=1\n" in result.stdout and "PATCH_FINAL_RC=0\n" in result.stdout
    assert_ro(root, result)


def test_fourth_write_failure_rolls_all_seven_bytes_back(camera, firmware):
    root, app, run = camera
    result, events = run(FAIL_FORWARD="4")
    assert result.returncode == 37, result.stdout + result.stderr
    assert app.read_bytes() == firmware[1]
    actual_writes = writes(events)
    assert [event["offset"] for event in actual_writes[:4]] == OFFSETS[:4]
    assert actual_writes[3]["failure"] is True
    assert [event["offset"] for event in actual_writes[4:]] == OFFSETS
    assert all(event["value"] == "00" for event in actual_writes[4:])
    assert f"APPFW_SHA_ROLLBACK={OLD}\n" in result.stdout
    assert "ROLLBACK_RC=0\n" in result.stdout and "PATCH_ORIGINAL_RC=37\n" in result.stdout
    assert "PATCH_VERIFIED=1" not in result.stdout
    helper_cleanup = next(i for i, event in enumerate(events)
                          if event["event"] == "cleanup" and event["name"] == "fx30-burst-pwrite")
    assert helper_cleanup > max(i for i, event in enumerate(events) if event["event"] == "write")
    assert_ro(root, result)


@pytest.mark.parametrize("guard,expected_rc", [
    ("bad-sha", 16), ("version", 11), ("uid", 12), ("gid", 13),
    ("mode", 17), ("wbi", 21), ("short-wbi", 21), ("symlink", 14),
    ("helper-sha", 20), ("helper-missing", 20), ("helper-symlink", 20),
    ("size", 15), ("backend", 18), ("mount", 19),
])
def test_guards_refuse_before_rw_or_target_write(camera, guard, expected_rc):
    root, app, run = camera
    helper = root / "jiritsu/fx30-burst-pwrite"
    if guard == "bad-sha":
        with app.open("r+b") as stream:
            stream.write(b"\x00")
    elif guard == "version":
        (root / "version").write_text("A7C2")
    elif guard in ("uid", "gid"):
        line = "Uid:\t1\t0\t0\t0\nGid:\t0\t0\t0\t0\n" if guard == "uid" else "Uid:\t0\t0\t0\t0\nGid:\t0\t1\t0\t0\n"
        (root / "status").write_text(line)
    elif guard == "mode":
        (root / "image-mode").write_text("2\n")
    elif guard == "backend":
        (root / "image-dev").write_text("*wbi3\n")
    elif guard in ("wbi", "short-wbi"):
        (root / "header").write_bytes(b"WBI2" + bytes(508) if guard == "wbi" else bytes(511))
    elif guard == "symlink":
        actual = app.with_name("original.so")
        app.rename(actual)
        app.symlink_to(actual.name)
    elif guard == "size":
        with app.open("r+b") as stream:
            stream.truncate(79032103)
    elif guard == "helper-sha":
        with helper.open("ab") as stream:
            stream.write(b"bad")
    elif guard == "helper-missing":
        helper.unlink()
    elif guard == "helper-symlink":
        actual = root / "helper-real"
        helper.rename(actual)
        helper.symlink_to(actual)
    elif guard == "mount":
        (root / "mounts").write_text(f"/dev/nflasha15 {root / 'usr'} ext2 rw,sync 0 0\n")
    unchanged = app.read_bytes()
    result, events = run()
    assert result.returncode == expected_rc, result.stdout + result.stderr
    assert app.read_bytes() == unchanged
    assert not [event for event in events if event["event"] == "write" or
                (event["event"] == "mount" and event["mode"] == "rw")]
    assert "PATCH_VERIFIED=1" not in result.stdout
    assert_ro(root, result)


def test_silent_lost_write_is_detected_by_full_readback_and_rolled_back(camera, firmware):
    root, app, run = camera
    result, events = run(DROP_AFTER_VERIFY="4")
    assert result.returncode == 25, result.stdout + result.stderr
    assert "ERROR=APP_POST_SHA\n" in result.stdout and "ROLLBACK_RC=0\n" in result.stdout
    assert any(event["event"] == "delayed-drop" for event in events)
    assert app.read_bytes() == firmware[1]
    assert "PATCH_VERIFIED=1" not in result.stdout
    assert_ro(root, result)


def test_ro_failure_after_valid_patch_also_rolls_back(camera, firmware):
    root, app, run = camera
    result, events = run(FAIL_RO="once")
    assert result.returncode == 92, result.stdout + result.stderr
    assert app.read_bytes() == firmware[1]
    assert "USR_REMOUNT_RO_RC=55\n" in result.stdout
    assert "ROLLBACK_RC=0\n" in result.stdout
    assert any(event["event"] == "mount" and event["mode"] == "ro" and event["failure"] for event in events)
    assert "PATCH_VERIFIED=1" not in result.stdout
    assert_ro(root, result)


def test_rollback_failure_is_reported_and_preserves_primary_error(camera):
    root, app, run = camera
    result, events = run(FAIL_FORWARD="4", FAIL_ROLLBACK="1")
    assert result.returncode == 37, result.stdout + result.stderr
    assert hashlib.sha256(app.read_bytes()).hexdigest() != OLD
    assert "PWRITE_PHASE=write OFFSET=58365500 RC=-5\n" in result.stdout
    assert "HELPER_ROLLBACK_RC=37\n" in result.stdout and "ROLLBACK_RC=1\n" in result.stdout
    assert [event["offset"] for event in writes(events)[4:]] == OFFSETS
    assert "PATCH_ORIGINAL_RC=37\n" in result.stdout and "PATCH_FINAL_RC=37\n" in result.stdout
    assert "PATCH_VERIFIED=1" not in result.stdout
    assert_ro(root, result)


def test_ro_failure_on_preimage_rejection_remains_visible(camera):
    _, app, run = camera
    with app.open("r+b") as stream:
        stream.write(b"\x00")
    result, events = run(FAIL_RO="always")
    assert result.returncode == 16, result.stdout + result.stderr
    assert "USR_REMOUNT_RO_RC=55\n" in result.stdout and "USR_RO_RESTORE_FAILED=1\n" in result.stdout
    assert not writes(events)
    assert "PATCH_VERIFIED=1" not in result.stdout


@pytest.mark.parametrize("options,expected_rc", [
    ({"DROP_FORWARD": "4"}, 39), ({"SHORT_WRITE": "4"}, 37),
    ({"FAIL_READ": "2"}, 36), ({"SHORT_READ": "2"}, 36),
    ({"FAIL_READ": "9"}, 39), ({"FAIL_FSYNC": "1"}, 38), ({"FAIL_CLOSE": "1"}, 40),
])
def test_helper_io_errors_trigger_shell_rollback(camera, firmware, options, expected_rc):
    root, app, run = camera
    result, _ = run(**options)
    assert result.returncode == expected_rc, result.stdout + result.stderr
    assert app.read_bytes() == firmware[1]
    assert f"PATCH_ORIGINAL_RC={expected_rc}\n" in result.stdout
    assert "PATCH_VERIFIED=1" not in result.stdout
    assert_ro(root, result)


def test_eintr_is_retried_without_duplicate_writes(camera, firmware):
    root, app, run = camera
    result, events = run(INJECT_EINTR="1")
    assert result.returncode == 0, result.stdout + result.stderr
    assert app.read_bytes() == firmware[2]
    assert len(writes(events)) == 7
    assert len([event for event in events if event["event"] == "eintr"]) == 5
    assert_ro(root, result)


def test_rw_remount_failure_never_invokes_helper(camera, firmware):
    root, app, run = camera
    result, events = run(FAIL_RW="1")
    assert result.returncode == 55, result.stdout + result.stderr
    assert app.read_bytes() == firmware[1] and not writes(events)
    assert not [event for event in events if event["event"] == "open"]
    assert_ro(root, result)


@pytest.mark.parametrize("name,expected_rc,tag", [
    ("header", 94, "TEMP"), ("fx30-burst-pwrite", 96, "HELPER"), ("apply-burst-v7.sh", 95, "SCRIPT"),
])
def test_cleanup_failure_cannot_report_success(camera, firmware, name, expected_rc, tag):
    root, app, run = camera
    result, events = run(expect_cleanup_failure=True, FAIL_CLEANUP=name)
    assert result.returncode == expected_rc, result.stdout + result.stderr
    assert f"{tag}_CLEANUP_FAILED=1\n" in result.stdout
    assert "PATCH_VERIFIED=1" not in result.stdout
    assert app.read_bytes() == firmware[2]
    leftovers = list((root / "jiritsu").rglob("*"))
    assert any(path.name == name for path in leftovers)
    assert_ro(root, result)


def direct_helper(camera, *args, **options):
    root, _, _ = camera
    (root / "mounts").write_text(f"/dev/nflasha15 {root / 'usr'} ext2 rw,sync 0 0\n")
    result = subprocess.run([str(root / "jiritsu/fx30-burst-pwrite"), *args],
                            env=fault_environment(root, options), text=True, capture_output=True, timeout=10)
    return result, read_events(root)


@pytest.mark.parametrize("guard,expected_rc", [
    ("last-preimage", 35), ("short", 34), ("long", 34), ("symlink", 31), ("fifo", 33),
])
def test_helper_guards_before_any_pwrite(camera, guard, expected_rc):
    _, app, _ = camera
    if guard == "last-preimage":
        with app.open("r+b") as stream:
            stream.seek(OFFSETS[-1])
            stream.write(b"\x02")
    elif guard in ("short", "long"):
        with app.open("r+b") as stream:
            stream.truncate(79032104 + (-1 if guard == "short" else 1))
    elif guard == "symlink":
        target = app.with_name("target.so")
        app.rename(target)
        app.symlink_to(target.name)
    elif guard == "fifo":
        app.unlink()
        os.mkfifo(app)
    unchanged = app.read_bytes() if guard != "fifo" else None
    result, events = direct_helper(camera)
    assert result.returncode == expected_rc, result.stdout + result.stderr
    assert not writes(events)
    if unchanged is not None:
        assert app.read_bytes() == unchanged


def test_helper_rollback_accepts_mixed_preimages_and_is_idempotent(camera, firmware):
    _, app, _ = camera
    with app.open("r+b") as stream:
        for offset in OFFSETS[::2]:
            stream.seek(offset)
            stream.write(b"\x01")
    for _ in range(2):
        result, _ = direct_helper(camera, "--rollback")
        assert result.returncode == 0, result.stdout + result.stderr
        assert app.read_bytes() == firmware[1]
        assert "PWRITE_PHASE=rollback-verified" in result.stdout


def test_helper_rollback_rejects_unknown_preimage_without_writes(camera):
    _, app, _ = camera
    with app.open("r+b") as stream:
        stream.seek(OFFSETS[-1])
        stream.write(b"\x02")
    unchanged = app.read_bytes()
    result, events = direct_helper(camera, "--rollback")
    assert result.returncode == 35, result.stdout + result.stderr
    assert not writes(events) and app.read_bytes() == unchanged


@pytest.mark.parametrize("args", [("/tmp/anything",), ("--rollback", "extra"), ("--help",)])
def test_helper_has_no_arbitrary_target_or_offset_interface(camera, args, firmware):
    _, app, _ = camera
    result, events = direct_helper(camera, *args)
    assert result.returncode == 64, result.stdout + result.stderr
    assert not events and app.read_bytes() == firmware[1]
