"""Read-only AP open-gate evidence checks; never starts a VM or loads Sony code."""
import os
import struct
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import fx30_opengate_ap_probe as P


@pytest.fixture(scope="module")
def original():
    default = Path(__file__).resolve().parents[4] / "scratch/fx30-qemu-work/usr/lib/appFw.so"
    path = Path(os.environ.get("APPFW_ORIGINAL", default))
    if not path.is_file():
        pytest.skip("pinned private FX30 sample unavailable; set APPFW_ORIGINAL")
    return path.read_bytes()


def test_original_movie_3_2_stops_at_cp_boundary(original):
    result = P.audit(original)
    assert next(x for x in result["setting_aspect_enum"] if x["raw"] == 0)["name"] \
        == "VAL_setting_aspect_ratio_ASPECT_RATIO_3_2"
    assert result["setting_to_image_aspect"] == [0, 2, 1, 4]
    movie = result["movie_aspect"]
    assert movie["initial_value"] == 1 and movie["ap_3_2_value"] == 0
    assert movie["message_bytes"] == 20 and movie["aspect_offset_in_message"] == 16
    assert movie["wire_payload_offset"] == 8
    assert movie["cp_guard_targets"]["0"] == 0x2E420A8
    assert movie["cp_guard_targets"]["1"] == 0x2E42230
    assert movie["cp_guard_targets"]["2"] == 0x2E422E8
    assert result["imager_frame_size"]["accepted_values"] == [0, 1]
    assert result["imager_frame_size"]["enum_names"] == ["FULL", "APSC"]
    assert not result["native_cmos_mode_verified"] and not result["capture_verified"]


def test_guard_decoder_handles_negative_branches_and_rejects_bad_layout():
    # The first accepted branch points backward; the second points forward.
    code = struct.pack("<5I", 0xB9401260, 0x7100041F, 0x54FFFF00,
                       0x7100081F, 0x54000080)
    assert P.movie_aspect_target(code, 1, 0x1000) == 0xFE8
    assert P.movie_aspect_target(code, 2, 0x1000) == 0x1020
    for value in (0, 3, 4, 0xFFFFFFFF):
        assert P.movie_aspect_target(code, value, 0x1000) == 0x1014
    for invalid in (-1, 0x100000000, True):
        with pytest.raises(ValueError, match="u32 aspect"):
            P.movie_aspect_target(code, invalid)
    with pytest.raises(ValueError, match="input\\+0x10"):
        P.movie_aspect_target(bytes(20), 0)


def test_probe_rejects_unknown_and_modified_original(original):
    with pytest.raises(ValueError, match="SHA-256"):
        P.audit(b"not the pinned Sony ELF")
    changed = bytearray(original)
    changed[P.ASPECT_GUARD + 4] ^= 1
    with pytest.raises(ValueError, match="SHA-256"):
        P.audit(bytes(changed))
