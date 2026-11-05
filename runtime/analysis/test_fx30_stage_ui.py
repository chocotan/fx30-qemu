import runpy
import sys
import types
from pathlib import Path

import pytest


@pytest.mark.parametrize('profile', ['hevc', 'compact', 'pixel', 'focus'])
@pytest.mark.parametrize('target,symlink', [('original', True), ('original', False), ('derived', False), ('guest', False)])
def test_derived_manifest_alias_is_rejected_before_firmware_write(tmp_path, monkeypatch, target, symlink, profile):
    script=Path(__file__).resolve().parents[2] / 'tools/stage-ui.py'
    tools=tmp_path / 'tools'
    tools.mkdir()
    stage=tools / 'stage-ui.py'
    stage.write_bytes(script.read_bytes())
    digest='72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883'
    (tools / 'fx30-burst-config.py').write_text('')
    (tools / 'patch-appfw-burst.py').write_text('APPFW_SHA256=' + repr(digest))
    kit=tmp_path / 'runtime/analysis'
    derived_dir={'hevc':'appfw-hevc30','compact':'appfw-hevc30-compact','pixel':'appfw-pixel-shift','focus':'appfw-movie-focus'}[profile]
    paths={'original': kit / 'ui-originals/appFw.so',
           'derived': kit / derived_dir / 'appFw.so',
           'guest': kit / 'menu-root/usr/lib/appFw.so'}
    for name,path in paths.items():
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(name.encode())
    manifest=kit / derived_dir / 'manifest.json'
    if symlink:
        manifest.symlink_to(paths[target])
    else:
        manifest.hardlink_to(paths[target])
    def forbidden(*args, **kwargs):
        raise AssertionError('alias must fail before image construction')
    monkeypatch.setitem(sys.modules,'fx30_import',types.SimpleNamespace(build_cpio=forbidden,sha256_file=lambda path:digest))
    monkeypatch.setitem(sys.modules,'fx30_session',types.SimpleNamespace(setup_commands=forbidden))
    monkeypatch.setitem(sys.modules,'fx30_ntsc',types.SimpleNamespace(make_ntsc_backup=forbidden))
    monkeypatch.setattr(sys,'path',list(sys.path))
    for name in ('FX30_BURST_CONFIG','FX30_APPFW_BURST','FX30_NTSC','FX30_HEVC30','FX30_HEVC_COMPACT','FX30_PIXEL_SHIFT','FX30_MOVIE_FOCUS'):
        monkeypatch.delenv(name,raising=False)
    monkeypatch.setenv({'pixel':'FX30_PIXEL_SHIFT','focus':'FX30_MOVIE_FOCUS'}.get(profile,'FX30_HEVC30'),'1')
    if profile=='compact':
        monkeypatch.setenv('FX30_HEVC_COMPACT','1')
    with pytest.raises(ValueError,match='manifest'):
        runpy.run_path(str(stage),run_name='__main__')
    assert all(path.read_bytes()==name.encode() for name,path in paths.items())
