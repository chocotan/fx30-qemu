"""Exercise the runner's exit status and evidence retention without starting QEMU."""
import hashlib
import json
import runpy
import sys
import time
import types
from pathlib import Path

import pytest


@pytest.mark.parametrize('profile', ['stock', 'pixel', 'focus'])
@pytest.mark.parametrize("failure", [None, "Exception>", "Kernel panic", "diag-timeout", "diag-rc", "mailbox"])
def test_runner_retains_evidence_and_reports_failures(tmp_path, monkeypatch, failure, profile):
    script = Path(__file__).resolve().parents[2] / "tools/run-ui.py"
    copied = tmp_path / "tools/run-ui.py"
    copied.parent.mkdir()
    copied.write_bytes(script.read_bytes())
    kit = tmp_path / "runtime/analysis"
    kit.mkdir(parents=True)
    image=b'test cpio image'
    (kit / "ui.cpio").write_bytes(image)
    (kit / "ui-assets.json").write_text(json.dumps({"appfw_burst": {"enabled": False},
        "appfw_pixel_shift": {"enabled": profile == 'pixel'},
        "appfw_movie_focus": {"enabled": profile == 'focus'},
        "cpio": {"size": len(image), "sha256": hashlib.sha256(image).hexdigest()}}))
    closed = []

    class Guest:
        def __init__(self, run, *args, **kwargs):
            self.dir = run
            run.mkdir(parents=True)
            self.console = run / "console.log"
            self.console.write_text("guest ready\n")

        def __enter__(self):
            return self

        def __exit__(self, *args):
            closed.append(True)

        def wait_ready(self, timeout):
            pass

        def run(self, command, timeout):
            if command.startswith("echo FINAL_DIAG"):
                if failure == "diag-timeout":
                    raise TimeoutError("diagnostic timed out")
                return b"retained diagnostic\n", int(failure == "diag-rc")
            if failure == "mailbox":
                return b"request still pending\n", 1
            return b"request consumed\n", 0

        def screendump(self, path):
            path.write_bytes(b"test frame")
            if path.name == "screen.ppm" and failure in ("Exception>", "Kernel panic"):
                with self.console.open("a") as stream:
                    stream.write(failure + "\n")

    def convert(source, destination):
        destination.write_bytes(source.read_bytes())

    monkeypatch.setitem(sys.modules, "fx30_qemu", types.SimpleNamespace(Guest=Guest, ppm_to_png=convert))
    monkeypatch.setattr(sys, "path", list(sys.path))
    monkeypatch.setattr(sys, "argv", [str(copied), "--seconds", "0", "--key", "ENTER", "--name", "exit-test"]
                        + (["--pixel-shift", "--key", "EXPOSURE_MODE"] if profile == 'pixel' else
                           ["--movie-focus", "--key", "FN"] if profile == 'focus' else []))
    monkeypatch.setattr(time, "sleep", lambda seconds: None)
    if failure is None:
        runpy.run_path(str(copied), run_name="__main__")
    else:
        with pytest.raises(SystemExit) as error:
            runpy.run_path(str(copied), run_name="__main__")
        assert error.value.code == 1
    assert closed == [True]
    run = next((kit / "menu-runs").iterdir())
    assert (run / "screen.png").read_bytes() == b"test frame"
    assert (run / "ui-assets.json").is_file()
    if failure != "diag-timeout":
        assert (run / "ui-log.txt").read_bytes() == b"retained diagnostic\n"


@pytest.mark.parametrize("milliseconds", [99, 5001])
def test_runner_rejects_invalid_settle_delay_before_starting_vm(monkeypatch, milliseconds):
    script = Path(__file__).resolve().parents[2] / "tools/run-ui.py"
    def forbidden(*args, **kwargs):
        raise AssertionError("invalid timing must not start a VM")
    monkeypatch.setitem(sys.modules, "fx30_qemu", types.SimpleNamespace(Guest=forbidden, ppm_to_png=forbidden))
    monkeypatch.setattr(sys, "path", list(sys.path))
    monkeypatch.setattr(sys, "argv", [str(script), "--settle-ms", str(milliseconds)])
    with pytest.raises(SystemExit) as error:
        runpy.run_path(str(script), run_name="__main__")
    assert error.value.code == 2


@pytest.mark.parametrize('image', [b'wrong size', b'bad image!'])
def test_runner_rejects_cpio_identity_mismatch_before_vm(tmp_path, monkeypatch, image):
    source=Path(__file__).resolve().parents[2] / 'tools/run-ui.py'
    script=tmp_path / 'tools/run-ui.py'
    script.parent.mkdir()
    script.write_bytes(source.read_bytes())
    kit=tmp_path / 'runtime/analysis'
    kit.mkdir(parents=True)
    original=b'good image'
    (kit / 'ui.cpio').write_bytes(image)
    (kit / 'ui-assets.json').write_text(json.dumps({'cpio': {
        'size': len(original), 'sha256': hashlib.sha256(original).hexdigest()}}))
    def forbidden(*args, **kwargs):
        raise AssertionError('wrong image must not start a VM')
    monkeypatch.setitem(sys.modules, 'fx30_qemu', types.SimpleNamespace(Guest=forbidden, ppm_to_png=forbidden))
    monkeypatch.setattr(sys, 'path', list(sys.path))
    monkeypatch.setattr(sys, 'argv', [str(script)])
    with pytest.raises(SystemExit) as error:
        runpy.run_path(str(script), run_name='__main__')
    assert error.value.code == 2


@pytest.mark.parametrize('arguments', [['--key','EXPOSURE_MODE'], ['--pixel-shift','--hevc30'],
                                      ['--movie-focus','--pixel-shift'], ['--movie-focus','--hevc30']])
def test_runner_rejects_unsupported_exposure_input_or_mixed_profiles_before_vm(monkeypatch, arguments):
    script=Path(__file__).resolve().parents[2] / 'tools/run-ui.py'
    def forbidden(*args, **kwargs):
        raise AssertionError('unsupported profile must not start QEMU')
    monkeypatch.setitem(sys.modules,'fx30_qemu',types.SimpleNamespace(Guest=forbidden,ppm_to_png=forbidden))
    monkeypatch.setattr(sys,'path',list(sys.path))
    monkeypatch.setattr(sys,'argv',[str(script),*arguments])
    with pytest.raises(SystemExit) as error:
        runpy.run_path(str(script),run_name='__main__')
    assert error.value.code==2


def test_power_save_off_prepends_validated_stock_menu_sequence(tmp_path, monkeypatch):
    source=Path(__file__).resolve().parents[2] / 'tools/run-ui.py'
    script=tmp_path / 'tools/run-ui.py'
    script.parent.mkdir()
    script.write_bytes(source.read_bytes())
    kit=tmp_path / 'runtime/analysis'
    kit.mkdir(parents=True)
    image=b'test cpio image'
    (kit/'ui.cpio').write_bytes(image)
    (kit/'ui-assets.json').write_text(json.dumps({'cpio': {
        'size': len(image), 'sha256': hashlib.sha256(image).hexdigest()}}))
    commands=[]

    class Guest:
        def __init__(self, run, *args, **kwargs):
            run.mkdir(parents=True)
            self.console=run/'console.log'
            self.console.write_text('guest ready\n')

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def wait_ready(self, timeout):
            pass

        def run(self, command, timeout):
            commands.append(command)
            return b'ok\n',0

        def screendump(self, path):
            path.write_bytes(b'frame')

    def convert(source, destination):
        destination.write_bytes(source.read_bytes())

    monkeypatch.setitem(sys.modules,'fx30_qemu',types.SimpleNamespace(Guest=Guest,ppm_to_png=convert))
    monkeypatch.setattr(sys,'path',list(sys.path))
    monkeypatch.setattr(sys,'argv',[str(script),'--seconds','0','--power-save-off','--key','MENU','--name','power-save-test'])
    monkeypatch.setattr(time,'sleep',lambda seconds: None)
    runpy.run_path(str(script),run_name='__main__')

    presses=[]
    for command in commands:
        if not command.startswith("echo '"):
            continue
        code,status=command.split("'",2)[1].split()
        if status == '1':
            presses.append(code)
    names=(['ENTER','SHUTTER_HALF','MENU','UP'] + ['DOWN']*21 +
           ['ENTER','UP','UP','ENTER','UP','ENTER'] + ['MENU'])
    key_codes={'MENU':'1ab','ENTER':'1ac','UP':'3','DOWN':'30','SHUTTER_HALF':'1f1'}
    assert presses == [key_codes[name] for name in names]
