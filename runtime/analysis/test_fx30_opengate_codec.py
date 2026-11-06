"""Read-only FX30 codec inspector tests; never execute firmware or start a VM."""
import importlib.util
from pathlib import Path
import struct
import unittest

TOOLS = Path(__file__).resolve().parents[2] / "tools"
SPEC = importlib.util.spec_from_file_location("fx30_opengate_codec", TOOLS / "inspect-fx30-opengate-codec.py")
codec = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(codec)
WORK = TOOLS.parents[2] / "scratch/fx30-qemu-work"


class CodecInspectionTests(unittest.TestCase):
    @unittest.skipUnless((WORK / "fw/0700_part_image/dev/nflasha3").is_file(),
                         "privately acquired FX30 originals unavailable")
    def test_original_movie_config_backing_and_selected_cd(self):
        result = codec.inspect(WORK)
        self.assertEqual(result["createch_table"]["count"], 689)
        self.assertTrue(result["createch_table"]["all_rows_exclude_still_formats_22_23"])
        self.assertEqual(result["createch_table"]["full_picture_3_2_rows"], [])
        self.assertTrue(result["hevc_secondary_config"]["all_222_hevc_rows_have_unique_matching_config"])
        self.assertEqual([t["row"]["selected_cd_unit"] for t in result["hevc_templates_not_model_capability"]],
                         ["0x470", "0x46f", "0x46f", "0x46f"])
        backing = {record["unit"]: record for record in result["dmm_backing"]}
        self.assertEqual(backing["0x46f"]["capacity"], 0x4C0000)
        self.assertEqual(backing["0x473"]["capacity"], 0x7FD8000)
        self.assertFalse(result["capture_verified"])
        self.assertFalse(result["actual_vm_consumption_verified"])

    def test_same_source_geometry_padding_and_class_are_distinct(self):
        small = codec.candidate_math(3096, 2064, 24000, 1001)
        full = codec.candidate_math(6192, 4128, 24000, 1001)
        self.assertEqual(full["area"], small["area"] * 4)
        self.assertEqual(small["canvas_padding_arithmetic_only"]["5"]["canvas_width"], 3104)
        self.assertEqual(small["canvas_padding_arithmetic_only"]["13"]["canvas_width"], 3136)
        self.assertEqual(full["canvas_padding_arithmetic_only"]["5"]["canvas_width"], 6208)
        self.assertEqual(small["normal_hevc_usecase1_no_faster_input_rate"]["resource_class"], 2)
        self.assertEqual(full["normal_hevc_usecase1_no_faster_input_rate"]["resource_class"], 3)
        self.assertFalse(small["input_layout_accepted"])
        self.assertFalse(full["buffer_pool_sufficient_verified"])

    def test_original_numeric_rate_gate_rejects_fullheight_50(self):
        self.assertEqual(codec.normal_hevc_class(3096, 2064, 120), 2)
        self.assertEqual(codec.normal_hevc_class(6192, 4128, 30), 3)
        self.assertIsNone(codec.normal_hevc_class(6192, 4128, 50))
        self.assertEqual(codec.normal_hevc_class(7680, 4320, 30), 3)
        self.assertIsNone(codec.normal_hevc_class(7680, 4321, 30))
        self.assertIsNone(codec.candidate_math(6192, 4128, 50, 1)[
            "normal_hevc_usecase1_no_faster_input_rate"]["resource_class"])

    def test_invalid_geometry_or_rate_is_rejected(self):
        for args in [(3840, 2160, 25, 1), (0, 0, 25, 1), (98304, 65536, 25, 1),
                     (3096, 2064, 0, 1), (3096, 2064, 25, 0)]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                codec.candidate_math(*args)
        unknown = codec.candidate_math(3096, 2064, 27, 1)
        self.assertIsNone(unknown["normal_hevc_usecase1_no_faster_input_rate"]["coding_rate"])
        self.assertFalse(unknown["encoder_accepted"])

    def test_fat_bad_signature_and_cycle_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "signature"):
            codec.fat12_member(bytes(512))
        if not (WORK / "fw/0700_part_image/dev/nflasha3").is_file():
            self.skipTest("privately acquired FX30 FAT12 original unavailable")
        image = bytearray((WORK / "fw/0700_part_image/dev/nflasha3").read_bytes())
        with self.assertRaisesRegex(ValueError, "root directory"):
            codec.fat12_member(image[:512])
        # Original AV-CAM.BIN begins at cluster3; force its FAT12 successor to itself.
        offset = 32 * 512 + 3 * 3 // 2
        value = struct.unpack_from("<H", image, offset)[0]
        struct.pack_into("<H", image, offset, (value & 15) | (3 << 4))
        with self.assertRaisesRegex(ValueError, "cyclic"):
            codec.fat12_member(image)


if __name__ == "__main__":
    unittest.main()
