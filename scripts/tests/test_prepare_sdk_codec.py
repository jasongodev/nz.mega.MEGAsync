import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class PrepareCodecTests(unittest.TestCase):
    def test_patch_accepts_mixed_archive_and_patch_line_endings(self):
        helper = Path(__file__).resolve().parents[1] / "prepare-sdk-codec.py"
        for ending, patch_ending in (
            (b"\n", b"\n"),
            (b"\r\n", b"\n"),
            (b"\n", b"\r\n"),
            (b"\r\n", b"\r\n"),
        ):
            with (
                self.subTest(ending=ending, patch_ending=patch_ending),
                tempfile.TemporaryDirectory() as temporary,
            ):
                root = Path(temporary)
                source = root / "source"
                source.mkdir()
                (source / "example.cpp").write_bytes(b"before" + ending)
                sdk = root / "sdk"
                port = sdk / "cmake/vcpkg_overlay_ports/jxrlib"
                port.mkdir(parents=True)
                (port / "portfile.cmake").write_text(
                    "vcpkg_from_github(\nPATCHES\n    change.patch\n)\n"
                )
                (port / "change.patch").write_bytes(
                    b"--- a/example.cpp\n+++ b/example.cpp\n@@ -1 +1 @@\n"
                    + b"-before" + patch_ending + b"+after" + patch_ending
                )
                (port / "CMakeLists.txt").write_text("project(codec)\n")
                subprocess.run(
                    [sys.executable, str(helper), "jxrlib", str(source), str(sdk)],
                    check=True,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual((source / "example.cpp").read_bytes(), b"after\n")


if __name__ == "__main__":
    unittest.main()
